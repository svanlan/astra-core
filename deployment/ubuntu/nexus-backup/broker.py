"""Socket-activated, fixed-operation adapter for the existing encrypted NAS job."""
import json
import re
import subprocess
import sys

UNIT = "astra-nas-backup.service"
TIMER = "astra-nas-backup.timer"
DESTINATION = "/volume2/Backup/ASTRA-Backups"
ARCHIVE = re.compile(r"astra-\d{8}T\d{6}Z\.tar\.gz\.age")
SSH = ["runuser", "-u", "dadmin", "--", "ssh", "-i",
       "/home/dadmin/.ssh/astra_backup_ed25519", "-o", "BatchMode=yes",
       "-o", "ConnectTimeout=5", "-o", "StrictHostKeyChecking=yes", "dadmin@192.168.68.83"]


def run(*args):
    return subprocess.run(args, check=True, capture_output=True, text=True, timeout=12).stdout


def properties(unit, *names):
    return dict(line.split("=", 1) for line in
                run("systemctl", "show", unit, *(f"--property={name}" for name in names)).splitlines())


def published_hashes():
    log = run("journalctl", "-q", "-u", UNIT, "-n", "500", "-o", "cat", "--no-pager")
    pattern = rf"Backup complete: {re.escape(DESTINATION)}/({ARCHIVE.pattern})\nEncrypted archive SHA256: ([a-f0-9]{{64}})"
    return dict(re.findall(pattern, log))


def handle(request):
    action = request.get("action")
    if action == "start" and set(request) == {"action"}:
        run("systemctl", "start", "--no-block", UNIT)
        return {"queued": True}
    if action == "status" and set(request) == {"action"}:
        service = properties(UNIT, "ActiveState", "Result", "ExecMainExitTimestamp")
        timer = properties(TIMER, "NextElapseUSecRealtime")
        hashes = published_hashes()
        rows = []
        available = True
        try:
            listing = run(*SSH, f"cd '{DESTINATION}' && test -w . && for f in astra-*.tar.gz.age; do "
                          'if [ -f "$f" ] && [ ! -L "$f" ]; then wc -c < "$f" | tr -d " "; printf "%s\\n" "$f"; fi; done')
            lines = listing.splitlines()
            rows = [{"name": name, "size": int(size), "receipt": name in hashes}
                    for size, name in zip(lines[::2], lines[1::2])
                    if ARCHIVE.fullmatch(name) and size.isascii() and size.isdecimal()]
        except (OSError, subprocess.SubprocessError):
            available = False
        return {"service": service, "timer": timer, "destination": "FILES " + DESTINATION,
                "available": available, "archives": sorted(rows, key=lambda row: row["name"], reverse=True)[:150],
                "last_success": max(hashes, default=None)}
    name = request.get("name")
    if action == "verify" and set(request) == {"action", "name"} and isinstance(name, str) and ARCHIVE.fullmatch(name):
        expected = published_hashes().get(name)
        if expected is None:
            return {"verified": False, "message": "No publication checksum is available for this archive."}
        target = f"{DESTINATION}/{name}"
        digest = run(*SSH, f"test -f '{target}' && test ! -L '{target}' && sha256sum '{target}'").split()[0]
        return {"verified": digest == expected, "message": "SHA-256 matches the publication receipt."
                if digest == expected else "SHA-256 differs from the publication receipt."}
    raise ValueError("Unsupported backup operation.")


def main():
    try:
        raw = sys.stdin.buffer.readline(1025)
        if len(raw) > 1024:
            raise ValueError()
        request = json.loads(raw)
        if not isinstance(request, dict):
            raise ValueError()
        result = handle(request)
    except (ValueError, OSError, subprocess.SubprocessError, IndexError):
        result = {"error": "Backup service could not complete the requested operation."}
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
