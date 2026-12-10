#!/usr/bin/env bash
# Explicit one-time provisioning; no services or Android security policy changes.
set -euo pipefail
[[ $EUID == 0 && $# == 1 ]] || { echo 'Usage: sudo prepare-ota.sh VERIFIED_MANIFEST_DIRECTORY' >&2; exit 1; }
python3 - "$1" <<'PY'
import hashlib, json, pathlib, re, sys
source = pathlib.Path(sys.argv[1]); root = pathlib.Path('/opt/astra/releases/apk')
metas = [json.loads((source / f'release-{code}.json').read_text()) for code in (93,94)]
pin = metas[0].get('signer_sha256', '')
assert re.fullmatch('[0-9a-f]{64}', pin)
trusted = root / 'trusted-signer.sha256'
if trusted.exists(): assert trusted.read_text().strip() == pin, 'Refusing to replace trusted signing identity'
for code, meta in zip((93,94), metas):
    assert meta.get('package') == 'org.astra.terminal' and str(meta.get('build')) == str(code)
    assert meta.get('signature_verified') is True and meta.get('signer_sha256') == pin
    apk = root / f'build-{code}' / f'ASTRA-build-{code}.apk'
    assert not apk.is_symlink()
    digest = hashlib.file_digest(apk.open('rb'), 'sha256').hexdigest()
    assert digest == meta['sha256'], f'Retained build {code} checksum mismatch'
# Manifests come from apksigner verification on the authorized release host.
for code, meta in zip((93,94), metas):
    path = root / f'build-{code}'
    (path / 'release.json').write_text(json.dumps(meta, indent=2) + '\n')
    (path / '.recovery-pin').touch()
    (path / 'release.json').chmod(0o644)
trusted.write_text(pin+'\n'); trusted.chmod(0o644)
print('Builds 93 and 94 verified and retained; signing identity pinned.')
PY
if ! command -v adb >/dev/null; then
    DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends adb
fi
adb version
