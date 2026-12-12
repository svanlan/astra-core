#!/usr/bin/env bash
# shellcheck source-path=SCRIPTDIR
# shellcheck source=common.sh
source "$(dirname -- "${BASH_SOURCE[0]}")/common.sh"
source "$(dirname -- "${BASH_SOURCE[0]}")/prune-releases.sh"
require_root
require_environment
[[ -r /etc/os-release ]] || fail "Missing Ubuntu release information."
source /etc/os-release
validate_platform "${ID:-}" "${VERSION_ID:-}" "$(uname -m)"
validate_python
deployment_profile
lock_updates

prepare=false
if [[ ${1:-} == --prepare ]]; then
    prepare=true
    shift
fi
[[ $# == 1 || $# == 2 ]] || fail "Usage: deploy.sh [--prepare] SOURCE_DIRECTORY [GIT_REVISION]"
source_dir=$(realpath -e -- "$1")
revision=${2:-}
if $prepare && [[ -e $astra_root/current ]]; then
    fail "Preparation is only for initial installation."
fi

release=$(mktemp -d "$astra_root/releases/$(date -u +%Y%m%dT%H%M%SZ)-XXXXXX")
trap '[[ -n ${stage:-} ]] && rm -rf -- "$stage"; true' EXIT
if [[ -n $revision ]]; then
    # Git runs as the invoking user, including any repository configuration.
    stage=$(mktemp -d)
    runuser -u "${SUDO_USER:-root}" -- git -C "$source_dir" archive "${revision}^{commit}" astra_core \
        | tar -xf - -C "$stage" --no-same-owner --no-same-permissions
    source_dir=$stage
fi
[[ -f $source_dir/astra_core/__main__.py && -f $source_dir/astra_core/requirements-kokoro.txt ]] \
    || fail "Source directory must contain ASTRA Core."
# Copy runtime source only, with no working-tree environment, models, or databases.
mkdir "$release/astra_core"
(cd "$source_dir/astra_core" && find . -type f \( -name '*.py' -o -name '*.txt' \) -print0 |
    tar -cf - --null -T -) | tar -xf - -C "$release/astra_core" --no-same-owner --no-same-permissions
if [[ -f $source_dir/astra_core/nexus_web/index.html ]]; then
    install -d "$release/astra_core/nexus_web"
    for asset in index.html nexus.css nexus.js nexus_admin_views.js Rajdhani.ttf \
        nexus_actions.js nexus_home.js nexus_direct.js nexus_platform.js nexus_ops.js \
        nexus_infra.js nexus_knowledge.js nexus_exec.js nexus_life.js nexus_ioc.js \
        nexus_reliability.js nexus_junior.js nexus_challenges.js; do
        install -m 0644 "$source_dir/astra_core/nexus_web/$asset" "$release/astra_core/nexus_web/$asset"
    done
fi
if [[ -f $source_dir/astra_core/kids_web/index.html ]]; then
    install -d "$release/astra_core/kids_web"
    for asset in "$source_dir/astra_core/kids_web/"*; do
        [[ -f $asset ]] && install -m 0644 "$asset" "$release/astra_core/kids_web/$(basename "$asset")"
    done
fi
chown -R astra-build:astra-build "$release"
runuser -u astra-build -- env -i PATH=/usr/bin:/bin HOME="$release" \
    python3 -m venv "$release/.venv"
build_python() {
    runuser -u astra-build -- env -i PATH=/usr/bin:/bin HOME="$release" \
        "$release/.venv/bin/python" "$@"
}
build_python -m pip --disable-pip-version-check --no-cache-dir install 'pip>=25.3,<27'
requirements="$release/astra_core/requirements.txt"
if [[ $astra_profile == voice ]]; then
    build_python -m pip --disable-pip-version-check --no-cache-dir \
        install --only-binary=:all: --index-url https://download.pytorch.org/whl/cpu 'torch>=2.7,<3'
    requirements="$release/astra_core/requirements-kokoro.txt"
fi
# Enforce wheels for native extensions. Pure Python dependencies may have source-only releases.
build_python -m pip --disable-pip-version-check --no-cache-dir \
    install --only-binary=torch,spacy,thinc,blis,numpy,scipy,ctranslate2,av,onnxruntime,tokenizers \
    -r "$requirements"
if [[ $astra_profile == voice ]]; then
    build_python -m spacy download en_core_web_sm
fi
build_python -m pip check
# No credentials or production database are needed for dependency verification.
runuser -u astra-build -- env -i PATH=/usr/bin:/bin HOME="$release" \
    HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
    "$release/.venv/bin/python" "$release/astra_core/dependency_check.py" --profile "$astra_profile" --cpu-only
build_python -m pip freeze >"$release/dependencies.txt"
printf '%s\n' "$astra_profile" >"$release/dependency-profile"
chown -R -h root:root "$release"
chmod 0755 "$release"
chmod -R go-w "$release"

if $prepare; then
    select_release "$release"
    printf 'Initial release prepared at %s. Configure and validate before starting.\n' "$release"
    exit 0
fi

prior=$(readlink -f "$astra_root/current") || fail "No prior installed release."
[[ -x $prior/.venv/bin/python ]] || fail "No prior installed release."
was_active=false
if systemctl is-active --quiet "$astra_unit"; then
    was_active=true
fi
bash "$(dirname -- "${BASH_SOURCE[0]}")/maintenance-gate.sh"
# Stop writes before backup so rollback has a snapshot of the entire old service.
systemctl stop "$astra_unit"
if ! as_astra "$prior" -m astra_core.state backup "$astra_state/backups"; then
    if $was_active; then systemctl start "$astra_unit"; fi
    fail "Pre-deployment backup failed. Retained the prior revision."
fi
if ! as_astra "$release" -m astra_core --check-config; then
    if $was_active; then systemctl start "$astra_unit"; fi
    fail "Release preflight failed. Retained the prior revision."
fi

select_release "$release"
if systemctl start "$astra_unit"; then
    for _ in {1..10}; do
        if as_astra "$release" -m astra_core --check-ready; then
            if ! prune_releases --apply "$prior"; then
                printf 'Release retention failed. The new release is healthy.\n' >&2
            fi
            printf 'Active ASTRA Core release: %s\n' "$release"
            exit 0
        fi
        sleep 2
    done
fi
systemctl stop "$astra_unit"
select_release "$prior"
if $was_active; then
    systemctl reset-failed "$astra_unit" || true
    systemctl start "$astra_unit" || fail "Prior revision selected but restart failed. Inspect journald."
fi
fail "New revision failed readiness. Restored the prior release pointer. Database and backups were preserved."
