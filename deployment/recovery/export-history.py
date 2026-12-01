"""Fixed read-only command for the Core backup key. Output is a SQLite snapshot."""
from contextlib import closing
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
from time import monotonic


def export(source, stream):
    with tempfile.TemporaryDirectory(prefix="astra-recovery-export-") as directory:
        target = Path(directory) / "history.sqlite3"
        deadline = monotonic() + 10

        def progress(*_):
            if monotonic() > deadline:
                raise TimeoutError("Recovery history snapshot timed out.")

        with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True, timeout=5)) as live:
            with closing(sqlite3.connect(target)) as copy:
                live.backup(copy, pages=128, progress=progress, sleep=0.1)
                copy.execute("PRAGMA journal_mode=DELETE")
                copy.execute("SELECT started, procedure, attempts, report FROM recovery_execution LIMIT 0")
                if copy.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                    raise ValueError("Recovery history failed integrity check.")
        with target.open("rb") as data:
            shutil.copyfileobj(data, stream)


if __name__ == "__main__":
    export(Path.home() / ".local/state/astra-recovery/recovery-history.sqlite3", sys.stdout.buffer)
