#!/usr/bin/env bash
# Publish an APK only after the caller has verified Core readiness.
set -euo pipefail
umask 022
input=$1
build=$2
digest=$3
[[ $build =~ ^[1-9][0-9]{0,8}$ && $digest =~ ^[0-9a-f]{64}$ ]]
root=/opt/astra/releases/apk
install -d -m 0755 "$root"
exec 9>"$root/.publish-lock"
flock 9
current=$(readlink "$root/latest" || true)
if [[ $current =~ ^build-([0-9]+)$ ]] && (( build < BASH_REMATCH[1] )); then
    printf 'Latest build %s is newer than %s.\n' "${BASH_REMATCH[1]}" "$build" >&2
    exit 1
fi
stage=$(mktemp -d "$root/.staging.XXXXXX")
trap 'rm -rf -- "$stage"' EXIT
apk="ASTRA-build-$build.apk"
install -m 0644 "$input.apk" "$stage/$apk"
install -m 0644 "$input.json" "$stage/release.json"
printf '%s  %s\n' "$digest" "$apk" > "$stage/SHA256SUMS"
(cd "$stage" && sha256sum --check --status SHA256SUMS)
ln -s "$apk" "$stage/ASTRA.apk"
if [[ -d $root/build-$build ]]; then
    cmp -s "$stage/$apk" "$root/build-$build/$apk" || {
        printf 'Build %s already exists with a different checksum. Increment the build number.\n' "$build" >&2
        exit 1
    }
else
    chmod 0755 "$stage"
    mv -T "$stage" "$root/build-$build"
fi
ln -sfn latest/ASTRA.apk "$root/ASTRA-latest.apk"
ln -sfn latest/release.json "$root/ASTRA-latest.json"
ln -sfn latest/SHA256SUMS "$root/ASTRA-latest.sha256"
# Swap the pointer only after the artifact and sidecars are complete.
ln -s "build-$build" "$stage.link"
mv -Tf "$stage.link" "$root/latest"
mapfile -t builds < <(find "$root" -maxdepth 1 -type d -name 'build-*' -printf '%f\n' | sort -Vr)
for old in "${builds[@]:5}"; do
    [[ $old =~ ^build-[1-9][0-9]{0,8}$ && $old != build-"$build" ]] || continue
    rm -rf -- "$root/$old"
done
printf 'Published %s/%s/%s\n' "$root" "build-$build" "$apk"
