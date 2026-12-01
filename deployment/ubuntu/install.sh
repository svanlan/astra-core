#!/usr/bin/env bash
# shellcheck source-path=SCRIPTDIR
# shellcheck source=common.sh
source "$(dirname -- "${BASH_SOURCE[0]}")/common.sh"
require_root
[[ $# == 0 ]] || fail "Usage: install.sh"
[[ -r /etc/os-release ]] || fail "Missing Ubuntu release information."
source /etc/os-release
validate_platform "${ID:-}" "${VERSION_ID:-}" "$(uname -m)"
deployment_profile

apt-get update
apt-get install -y python3 python3-venv ca-certificates git libgomp1 espeak-ng
validate_python
for account in astra astra-build; do
    if ! getent passwd "$account" >/dev/null; then
        useradd --system --user-group --no-create-home --home-dir "$astra_state" \
            --shell /usr/sbin/nologin "$account"
    fi
    [[ $(id -u "$account") != 0 && $(id -gn "$account") == "$account" ]] \
        || fail "Existing account $account does not match the dedicated service layout."
done

install -d -o root -g root -m 0755 "$astra_root" "$astra_root/releases"
install -d -o root -g root -m 0700 /etc/astra
install -d -o astra -g astra -m 0700 "$astra_state" "$astra_state/backups" "$astra_state/model-cache"
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
if [[ ! -e $astra_env && ! -L $astra_env ]]; then
    (umask 077; set -o noclobber; cat "$script_dir/astra-core.env.example" >"$astra_env")
fi
require_environment
install -o root -g root -m 0644 "$script_dir/astra-core.service" /etc/systemd/system/astra-core.service
systemctl daemon-reload
if [[ ! -e $astra_root/current ]]; then
    ASTRA_DEPLOY_PROFILE="$astra_profile" "$script_dir/deploy.sh" --prepare "$(cd -- "$script_dir/../.." && pwd)"
fi
printf 'Edit %s with sudoedit, then run healthcheck.sh --config before enabling the service.\n' "$astra_env"
