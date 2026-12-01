"""Offline restore and SQLite online backup. Uses only the standard library."""

import argparse
import os
import sqlite3
import tempfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from time import monotonic


REQUIRED_TABLES = {"terminal", "preference", "conversation", "active_session", "turn", "message"}
DEFAULT_DB = Path.home() / ".local/share/astra/conversations.sqlite3"


def read_only(path):
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=5)


def verify(path):
    with closing(read_only(path)) as db:
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if (not REQUIRED_TABLES <= tables or db.execute("PRAGMA integrity_check").fetchone() != ("ok",)
                or db.execute("PRAGMA foreign_key_check").fetchone() is not None):
            raise ValueError("SQLite integrity, foreign key, or ASTRA schema verification failed.")


def sync_directory(path):
    descriptor = os.open(path, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def copy_database(source, destination, *, replace=False):
    if source.resolve() == destination.resolve():
        raise ValueError("Source and destination must differ.")
    descriptor, staging = tempfile.mkstemp(prefix=".astra-", dir=destination.parent)
    os.close(descriptor)
    staging = Path(staging)
    deadline = monotonic() + 120

    def progress(status, remaining, total):
        if monotonic() > deadline:
            raise TimeoutError("SQLite backup deadline exceeded.")

    try:
        with closing(read_only(source)) as origin, closing(sqlite3.connect(staging)) as target:
            origin.backup(target, pages=256, progress=progress, sleep=0.1)
            target.execute("PRAGMA journal_mode=DELETE")
        verify(staging)
        with staging.open("rb") as output:
            os.fsync(output.fileno())
        if replace:
            os.replace(staging, destination)
        else:
            os.link(staging, destination)  # Atomic publication which refuses overwrites.
        sync_directory(destination.parent)
    finally:
        staging.unlink(missing_ok=True)


def backup(database, destination):
    copy_database(database, destination)


def backup_name(directory, prefix="astra"):
    now = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    return directory / f"{prefix}-{now}.sqlite3"


def restore(source, database, archive_directory):
    if database.is_symlink() or any(
        os.path.lexists(str(database) + suffix) for suffix in ("-wal", "-shm", "-journal")
    ):
        raise ValueError("Refusing restore with a database symlink or SQLite sidecar. Stop Core and inspect the existing database.")
    if database.exists():
        backup(database, backup_name(archive_directory, "before-restore"))
    copy_database(source, database, replace=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=Path(os.getenv("ASTRA_MEMORY_DB", DEFAULT_DB)).expanduser())
    actions = parser.add_subparsers(dest="action", required=True)
    save = actions.add_parser("backup")
    save.add_argument("destination", type=Path)
    check = actions.add_parser("verify")
    check.add_argument("source", type=Path)
    load = actions.add_parser("restore")
    load.add_argument("source", type=Path)
    load.add_argument("--archive-directory", type=Path, required=True)
    load.add_argument("--offline", action="store_true", required=True, help="Confirm that all database writers are stopped.")
    args = parser.parse_args()
    try:
        if args.action == "backup":
            destination = args.destination
            if destination.is_dir():
                destination = backup_name(destination)
            backup(args.db, destination)
            print(f"Verified backup: {destination}")
        elif args.action == "restore":
            restore(args.source, args.db, args.archive_directory)
            print("Verified ASTRA database restored.")
        else:
            verify(args.source)
            print("ASTRA database schema and integrity verified.")
    except (OSError, sqlite3.Error, ValueError) as error:
        parser.exit(1, f"ASTRA database operation failed: {error}\n")


if __name__ == "__main__":
    main()
