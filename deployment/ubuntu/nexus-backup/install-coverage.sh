#!/bin/bash
set -euo pipefail
umask 077
[[ $EUID == 0 ]]
cd "$(dirname -- "${BASH_SOURCE[0]}")"
job=/usr/local/sbin/astra-nas-backup
[[ -f $job && ! -L $job && $(stat -c %u "$job") == 0 ]]
[[ $(systemctl show -p ActiveState --value astra-nas-backup.service) != activating ]]
install -d -o root -g root -m 0755 /usr/local/lib/astra
install -o root -g root -m 0644 coverage.py /usr/local/lib/astra/backup-coverage.py
install -d -o root -g root -m 0700 /usr/local/lib/astra/backup-assets
cp -a recovery /usr/local/lib/astra/backup-assets/
python3 - "$job" <<'PY'
import os
from pathlib import Path
import subprocess
import sys
import tempfile

job = Path(sys.argv[1])
original = job.read_text()
if "# NEXUS backup coverage v1" in original:
    sys.exit(0)
anchors = {
    'cleanup() { rm -rf -- "$STAGING"; }':
        'COVERAGE=""\ncleanup() { rm -rf -- "$STAGING"; [[ -z $COVERAGE ]] || rm -rf -- "$COVERAGE"; }',
    'tar -C "$STAGING" -czf - conversations.sqlite3 astra-core.env RESTORE.txt':
        '''# NEXUS backup coverage v1
COVERAGE="$(mktemp -d /var/tmp/astra-backup-coverage.XXXXXXXX)"
cp -a /usr/local/lib/astra/backup-assets/recovery "$COVERAGE/"
cp -a /etc/systemd/system/astra-nas-backup.timer "$COVERAGE/recovery/"
HELPER=/usr/local/lib/astra/backup-coverage.py
mapfile -t EXTRA_DATABASES < <(python3 "$HELPER" list)
[[ ${#EXTRA_DATABASES[@]} -gt 0 ]]
for db in "${EXTRA_DATABASES[@]}"; do
    runuser -u astra -- python3 "$HELPER" snapshot /var/lib/astra "$db" > "$COVERAGE/$db"
done
python3 "$HELPER" manifest "$STAGING" "$COVERAGE" "$(basename "$(readlink -f /opt/astra/current)")" > "$COVERAGE/manifest.json"
tar -C "$STAGING" -czf - conversations.sqlite3 astra-core.env RESTORE.txt -C "$COVERAGE" "${EXTRA_DATABASES[@]}" recovery manifest.json''',
    "- conversations.sqlite3: verified SQLite online snapshot":
        "- conversations.sqlite3: verified SQLite online snapshot\n- nexus-admin.sqlite3: verified NEXUS online snapshot\n- recovery/: recovery procedures and backup timer\n- manifest.json: file coverage and SHA-256 digests",
}
updated = original
for before, after in anchors.items():
    if updated.count(before) != 1:
        sys.exit("Installed backup job differs from the audited version.")
    updated = updated.replace(before, after)
previous = job.with_name(job.name + ".before-nexus-coverage")
if not previous.exists():
    with previous.open("x") as output:
        output.write(original)
with tempfile.NamedTemporaryFile(dir=job.parent, delete=False, mode="w") as output:
    stage = Path(output.name)
    output.write(updated)
try:
    subprocess.run(["bash", "-n", stage], check=True)
    stage.chmod(0o700)
    os.replace(stage, job)
finally:
    stage.unlink(missing_ok=True)
PY
