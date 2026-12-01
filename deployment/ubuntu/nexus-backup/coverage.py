"""Prepare extra members for the existing age-encrypted backup."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
from time import monotonic

# Register independent databases here. Credential Vault data needs its own
# explicit encryption and recovery policy before registration.
OPTIONAL_DATABASES = {"core-recovery-history.sqlite3"}
DATABASES = {
    "core-recovery-history.sqlite3": {"watchdog_configuration", "watchdog_state", "watchdog_events"},
    "nexus-admin.sqlite3": {
        "personality", "documents", "audit", "adult_policy",
        "persistent_adult_devices", "adult_browser_devices", "adult_browser_catalog",
    },
}
CATEGORIES = {
    "core-recovery-history.sqlite3": ["Core watchdog settings and incident history"],
    "recovery-history.sqlite3": ["ASTRA-2 recovery execution history"],
    "conversations.sqlite3": ["conversations", "terminal registrations", "user preferences"],
    "astra-core.env": ["Core service configuration and credentials"],
    "nexus-admin.sqlite3": ["Knowledge Library and metadata", "Personality Lab and revision history",
                          "device assignments", "administrative settings and audit"],
}


def validate(database, tables):
    actual = {row[0] for row in database.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if not tables <= actual or database.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("Backup database schema or integrity validation failed.")
    if database.execute("PRAGMA foreign_key_check").fetchone() is not None:
        raise ValueError("Backup database foreign key validation failed.")


def snapshot(source, destination, tables):
    deadline = monotonic() + 90

    def progress(status, remaining, total):
        if monotonic() > deadline:
            raise TimeoutError("SQLite snapshot deadline exceeded.")

    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True, timeout=5)) as origin:
        with closing(sqlite3.connect(destination)) as target:
            origin.backup(target, pages=128, progress=progress, sleep=0.1)
            target.execute("PRAGMA journal_mode=DELETE")
            validate(target, tables)


def manifest(original, extra, version):
    files = []
    for directory in (original, extra):
        for path in sorted(directory.rglob("*")):
            if not path.is_file():
                continue
            name = path.relative_to(directory).as_posix()
            with path.open("rb") as contents:
                digest = hashlib.file_digest(contents, "sha256").hexdigest()
            categories = CATEGORIES.get(name, ["Recovery Library"] if name.startswith("recovery/") else ["restore instructions"])
            files.append({"path": name, "bytes": path.stat().st_size, "sha256": digest, "categories": categories})
    return {"format": 1, "created_at": datetime.now(timezone.utc).isoformat(), "release": version, "files": files}


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("list")
    check = sub.add_parser("verify-history")
    check.add_argument("file", type=Path)
    copy = sub.add_parser("snapshot")
    copy.add_argument("state", type=Path)
    copy.add_argument("name", choices=DATABASES)
    make = sub.add_parser("manifest")
    make.add_argument("original", type=Path)
    make.add_argument("extra", type=Path)
    make.add_argument("release")
    args = parser.parse_args()
    if args.action == "list":
        print(*(name for name in DATABASES if name not in OPTIONAL_DATABASES or
                (Path("/var/lib/astra") / name).is_file()), sep="\n")
    elif args.action == "verify-history":
        with closing(sqlite3.connect(args.file.resolve().as_uri() + "?mode=ro", uri=True, timeout=5)) as history:
            validate(history, {"recovery_execution"})
            history.execute("SELECT started, procedure, attempts, report FROM recovery_execution LIMIT 0")
    elif args.action == "snapshot":
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / args.name
            snapshot(args.state / args.name, output, DATABASES[args.name])
            with output.open("rb") as contents:
                shutil.copyfileobj(contents, sys.stdout.buffer)
    else:
        print(json.dumps(manifest(args.original, args.extra, args.release), indent=2))


if __name__ == "__main__":
    main()
