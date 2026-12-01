#!/usr/bin/env bash
# shellcheck source-path=SCRIPTDIR
# shellcheck source=common.sh
source "$(dirname -- "${BASH_SOURCE[0]}")/common.sh"
require_root
require_environment
lock_updates
[[ $# == 1 ]] || fail "Usage: restore.sh VERIFIED_BACKUP_FILE"
# Refuse during activation, deactivation or automatic restart as well as while running.
state=$(systemctl show --property=ActiveState --value "$astra_unit")
[[ $state == inactive || $state == failed ]] || fail "Stop astra-core before restoring."
as_astra "$astra_root/current" -m astra_core.state restore "$(realpath -e -- "$1")" \
    --archive-directory "$astra_state/backups" --offline
