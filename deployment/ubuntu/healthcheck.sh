#!/usr/bin/env bash
# shellcheck source-path=SCRIPTDIR
# shellcheck source=common.sh
source "$(dirname -- "${BASH_SOURCE[0]}")/common.sh"
require_root
require_environment
case "${1:-}" in
    --config) option=--check-config ;;
    --dependencies)
        profile=$(cat "$astra_root/current/dependency-profile")
        as_astra "$astra_root/current" -m astra_core.dependency_check --profile "$profile" --cpu-only
        exit
        ;;
    '') option=--diagnostics ;;
    *) fail "Usage: healthcheck.sh [--config|--dependencies]" ;;
esac
[[ $# -le 1 ]] || fail "Usage: healthcheck.sh [--config|--dependencies]"
as_astra "$astra_root/current" -m astra_core "$option"
