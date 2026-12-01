#!/usr/bin/env bash
# shellcheck source-path=SCRIPTDIR
# shellcheck source=common.sh
source "$(dirname -- "${BASH_SOURCE[0]}")/common.sh"
require_root
require_environment
[[ $# -le 1 ]] || fail "Usage: backup.sh [EXISTING_BACKUP_DIRECTORY_OR_NEW_FILE]"
as_astra "$astra_root/current" -m astra_core.state backup "${1:-$astra_state/backups}"
