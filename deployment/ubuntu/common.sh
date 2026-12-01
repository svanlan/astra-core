# shellcheck shell=bash
# Sourced by the Ubuntu administration scripts.
set -euo pipefail

astra_root=/opt/astra
astra_state=/var/lib/astra
astra_env=/etc/astra/astra-core.env
astra_launcher=/opt/astra/runtime/with-ai-voice
# Used by the scripts that source this file.
# shellcheck disable=SC2034
astra_unit=astra-core.service

fail() {
    printf 'ASTRA: %s\n' "$*" >&2
    exit 1
}

# This validator has no host-side effects and is shared by install and deploy.
validate_platform() {
    local os_id=$1 os_version=$2 architecture=$3
    [[ $os_id == ubuntu && $architecture == x86_64 ]] \
        || fail "Supported targets are Ubuntu 24.04 or 26.04, x86_64."
    case "$os_version" in
        24.04) astra_python_minor=3.12 ;;
        26.04) astra_python_minor=3.14 ;;
        *) fail "Supported Ubuntu releases are 24.04 and 26.04 (Desktop or Server)." ;;
    esac
}

validate_python() {
    local version
    version=$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
    [[ $version == "$astra_python_minor" ]] \
        || fail "Ubuntu $VERSION_ID requires Python $astra_python_minor; found Python $version."
}

deployment_profile() {
    astra_profile=${ASTRA_DEPLOY_PROFILE:-voice}
    case "$astra_profile" in
        core|voice) ;;
        *) fail "ASTRA_DEPLOY_PROFILE must be core or voice." ;;
    esac
    if [[ $astra_profile == voice && $astra_python_minor == 3.14 ]]; then
        fail "Kokoro 0.9.4 and Misaki 0.9.4 require Python <3.13. Python 3.14 supports ASTRA_DEPLOY_PROFILE=core. Use Ubuntu 24.04/Python 3.12 for this Kokoro voice stack."
    fi
}

require_root() {
    [[ $EUID == 0 ]] || fail "Run this Ubuntu administration command with sudo."
}

lock_updates() {
    exec 9>/run/lock/astra-core-update.lock
    flock -n 9 || fail "Another ASTRA deployment or restore is in progress."
}

require_environment() {
    [[ -f $astra_env && ! -L $astra_env ]] || fail "Create $astra_env first."
    [[ $(stat -c '%u:%a' "$astra_env") == 0:600 ]] || fail "$astra_env must be root-owned with mode 0600."
}

as_astra() {
    local release=$1
    shift
    local command=("$release/.venv/bin/python" "$@")
    if [[ -e $astra_launcher || -L $astra_launcher ]]; then
        [[ -f $astra_launcher && ! -L $astra_launcher && $(stat -c '%u:%a' "$astra_launcher") == 0:755 ]] \
            || fail "Runtime launcher must be a root-owned regular file with mode 0755."
        command=("$astra_launcher" "${command[@]}")
    fi
    systemd-run --quiet --wait --pipe --collect \
        --property=User=astra --property=Group=astra --property=UMask=0077 \
        --property="WorkingDirectory=$release" --property="EnvironmentFile=$astra_env" \
        --setenv="ASTRA_MEMORY_DB=$astra_state/conversations.sqlite3" \
        --setenv="HF_HOME=$astra_state/model-cache" --setenv=PYTHONDONTWRITEBYTECODE=1 \
        "${command[@]}"
}

select_release() {
    ln -s -- "$1" "$astra_root/.current-$$"
    mv -Tf -- "$astra_root/.current-$$" "$astra_root/current"
}
