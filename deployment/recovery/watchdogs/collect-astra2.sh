#!/bin/sh
set -eu
umask 077
stage=$(mktemp /run/.astra-recovery.XXXXXX)
trap 'rm -f -- "$stage"' EXIT
(
    ulimit -f 65536
    timeout 20s runuser -u dadmin -- ssh -T -F /dev/null -i /home/dadmin/.ssh/astra_recovery_history \
       -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes \
       -o UserKnownHostsFile=/home/dadmin/.ssh/astra_recovery_known_hosts -o ConnectTimeout=5 astra-2@192.168.68.81 >"$stage"
)
/usr/bin/python3 - "$stage" <<'PY'
from pathlib import Path
import sqlite3
import sys
with sqlite3.connect(Path(sys.argv[1]).as_uri() + "?mode=ro", uri=True) as db:
    db.execute("SELECT host, service, checked FROM watchdog_state LIMIT 0")
    if db.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
        raise SystemExit("Invalid ASTRA-2 watchdog snapshot.")
PY
chown root:astra "$stage"
chmod 0640 "$stage"
mv -f -- "$stage" /run/astra-recovery-astra2.sqlite3
