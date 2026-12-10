#!/usr/bin/env bash
# shellcheck source=common.sh
source "$(dirname -- "${BASH_SOURCE[0]}")/common.sh"

prune_releases() {
    local mode=$1 prior=${2:-} root="$astra_root/releases"
    local active name path keep=${ASTRA_RELEASES_KEEP:-5} recent=0
    local -a candidates=()
    [[ $keep =~ ^([3-9]|[1-4][0-9]|50)$ ]] || { echo "Release retention must be between 3 and 50." >&2; return 1; }
    [[ -d $root && ! -L $root && $(stat -c '%u' "$root") == 0 ]] || { echo "Unsafe releases directory." >&2; return 1; }
    active=$(readlink -e -- "$astra_root/current") || return 1
    [[ ${active%/*} == "$root" && -x $active/.venv/bin/python ]] || return 1

    # Keep the newest releases, plus the active and explicitly protected rollback
    # release even if either is older. APKs and custom directories are excluded.
    local entries
    entries=$(find "$root" -mindepth 1 -maxdepth 1 -type d -uid 0 -printf '%f\n' | LC_ALL=C sort -r) || return 1
    while IFS= read -r name; do
        [[ $name =~ ^[0-9]{8}T[0-9]{6}Z-[[:alnum:]]{6}$ ]] || continue
        path="$root/$name"
        [[ -f $path/dependency-profile && -f $path/dependencies.txt && -x $path/.venv/bin/python ]] || continue
        recent=$((recent + 1))
        if (( recent > keep )) && [[ $path != "$active" && $path != "$prior" && ! -e $path/.recovery-pin ]]; then
            candidates+=("$path")
        fi
    done <<< "$entries"
    local mounts
    mounts=$(findmnt -rn -o TARGET) || return 1
    for path in "${candidates[@]}"; do
        # Include mounts below the release, including same-filesystem bind mounts.
        if awk -v path="$path" '$0 == path || index($0, path "/") == 1 {found=1} END {exit !found}' <<< "$mounts"; then
            printf 'Skipping mounted release: %s\n' "$path" >&2
            continue
        fi
        if [[ $mode == --apply ]]; then
            rm -rf --one-file-system -- "$path" || return 1
            printf 'Removed release: %s\n' "$path"
        else
            du -sh -- "$path" || return 1
        fi
    done
}

if [[ ${BASH_SOURCE[0]} == "$0" ]]; then
    require_root
    [[ $# == 1 && ( $1 == --preview || $1 == --apply ) ]] || fail "Usage: prune-releases.sh --preview|--apply"
    lock_updates
    prune_releases "$1"
fi
