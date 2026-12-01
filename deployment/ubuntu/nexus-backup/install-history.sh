#!/bin/bash
set -euo pipefail
umask 077
[[ $EUID == 0 ]]
cd "$(dirname -- "${BASH_SOURCE[0]}")"
job=/usr/local/sbin/astra-nas-backup
[[ -f $job && ! -L $job && $(stat -c %u "$job") == 0 ]]
[[ $(systemctl show -p ActiveState --value astra-nas-backup.service) != activating ]]
install -o root -g root -m 0644 coverage.py /usr/local/lib/astra/backup-coverage.py
cp -a recovery /usr/local/lib/astra/backup-assets/
python3 - "$job" <<'PY'
import os
from pathlib import Path
import subprocess
import sys
import tempfile

job = Path(sys.argv[1])
original = job.read_text()
if "# ASTRA-2 history export v1" in original:
    sys.exit(0)
anchor = 'python3 "$HELPER" manifest'
if "# NEXUS backup coverage v1" not in original or original.count(anchor) != 1:
    sys.exit("Install and verify the existing backup coverage update first.")
block = '''# ASTRA-2 history export v1
HISTORY="$COVERAGE/recovery-history.sqlite3"
if (ulimit -f 65536; timeout 20s runuser -u dadmin -- ssh -T -F /dev/null \\
    -i /home/dadmin/.ssh/astra_recovery_history -o IdentitiesOnly=yes -o BatchMode=yes \\
    -o StrictHostKeyChecking=yes -o UserKnownHostsFile=/home/dadmin/.ssh/astra_recovery_known_hosts \\
    -o ConnectTimeout=5 astra-2@192.168.68.81 > "$HISTORY") &&
    python3 "$HELPER" verify-history "$HISTORY"; then
    EXTRA_DATABASES+=(recovery-history.sqlite3)
    echo 'Verified ASTRA-2 recovery history snapshot.'
else
    rm -f -- "$HISTORY"
    echo 'ASTRA-2 recovery history unavailable; continuing with Core coverage.' >&2
fi
'''
previous = job.with_name(job.name + ".before-recovery-history")
if not previous.exists():
    with previous.open("x") as copy:
        copy.write(original)
with tempfile.NamedTemporaryFile(dir=job.parent, delete=False, mode="w") as stream:
    stage = Path(stream.name)
    stream.write(original.replace(anchor, block + anchor))
try:
    subprocess.run(["bash", "-n", stage], check=True)
    stage.chmod(0o700)
    os.replace(stage, job)
finally:
    stage.unlink(missing_ok=True)
PY
