#!/usr/bin/env bash
# shellcheck source=common.sh
source "$(dirname -- "${BASH_SOURCE[0]}")/common.sh"

[[ $# == 2 && ( $1 == --check || $1 == --apply ) ]] ||
    fail "Usage: rollback-release.sh --check|--apply RELEASE_ID"
mode=$1
[[ $2 =~ ^[0-9]{8}T[0-9]{6}Z-[[:alnum:]]{6}$ ]] || fail "Invalid release ID."
target="$astra_root/releases/$2"
prior=$(readlink -e -- "$astra_root/current") || fail "Cannot resolve current release."

check_release() {
    local path=$1
    [[ ${path%/*} == "$astra_root/releases" && -d $path && ! -L $path &&
       $(stat -c '%u' "$path") == 0 && -x $path/.venv/bin/python &&
       -f $path/dependencies.txt && -f $path/dependency-profile &&
       -f $path/astra_core/__main__.py && -f $path/astra_core/nexus_web/index.html ]] ||
        fail "Incomplete or unsafe release: $path"
}

if [[ $mode == --apply ]]; then
    require_root
    lock_updates
    require_environment
    prior=$(readlink -e -- "$astra_root/current") || fail "Cannot resolve current release."
fi
check_release "$prior"
check_release "$target"
[[ $target != "$prior" ]] || fail "Target is already active."
printf 'Current: %s\nTarget: %s\n' "$prior" "$target"
if [[ $mode == --check ]]; then
    printf 'Artifact checks passed. Verify database compatibility before apply.\n'
    exit 0
fi

# The operator must verify database compatibility first. This is a code rollback.
wait_ready() {
    local attempt
    for attempt in {1..10}; do
        if curl --noproxy '*' -fsS --max-time 2 http://127.0.0.1:8765/ready >/dev/null; then
            return 0
        fi
        sleep 2
    done
    return 1
}

systemctl is-active --quiet "$astra_unit" && was_active=true || was_active=false
recover_prior() {
    local result=$?
    trap - EXIT
    systemctl stop "$astra_unit" || exit 1
    select_release "$prior" || exit 1
    if $was_active; then
        systemctl reset-failed "$astra_unit" || true
        systemctl start "$astra_unit" && wait_ready ||
            fail "Previous pointer restored, but Core did not become ready. Inspect the journal."
    fi
    printf 'Previous release pointer restored. Database files were not restored.\n' >&2
    exit "$result"
}

systemctl stop "$astra_unit"
trap recover_prior EXIT
as_astra "$prior" -m astra_core.state backup "$astra_state/backups"
as_astra "$target" -m astra_core --check-config
select_release "$target"
systemctl start "$astra_unit"
wait_ready || fail "Rollback target did not become ready."
trap - EXIT
printf 'Core ready on %s\n' "$target"
