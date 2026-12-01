"""Read one sanitized FILES report for Core. This observer never starts services."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

result = subprocess.run(
    ["runuser", "-u", "dadmin", "--", "ssh", "-i", "/home/dadmin/.ssh/astra_backup_ed25519",
     "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes", "-o", "ConnectTimeout=5",
     "dadmin@192.168.68.83", "/bin/cat /usr/local/etc/astra-qbit-recovery/status.json"],
    timeout=10, capture_output=True, check=True,
)
if len(result.stdout) > 1024:
    raise SystemExit("Invalid FILES status report.")
data = json.loads(result.stdout)
if not isinstance(data, dict) or type(data.get("checked")) is not int or not isinstance(data.get("status"), str):
    raise SystemExit("Invalid FILES status report.")
with tempfile.NamedTemporaryFile(dir="/run", mode="w", delete=False) as stream:
    stage = Path(stream.name)
    json.dump({key: data[key] for key in ("checked", "status")}, stream)
try:
    stage.chmod(0o644)
    os.replace(stage, "/run/astra-qbit-status.json")
finally:
    stage.unlink(missing_ok=True)
