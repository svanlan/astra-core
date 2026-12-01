#!/usr/bin/env python3
"""Verify every bundled offline wake asset against its checked SHA-256 manifest."""
import hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parents[1]/'assets/wake'
manifest=json.loads((root/'manifest.json').read_text())
for item in manifest:
 path=root/item['file']
 if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=item['sha256']:
  raise SystemExit('Wake asset mismatch: '+item['file'])
print('Verified',len(manifest),'offline wake assets.')
