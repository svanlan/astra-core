import importlib.util
from pathlib import Path
import sqlite3

path = Path(__file__).resolve().parents[1] / "deployment/recovery/watchdogs/watchdog.py"
spec = importlib.util.spec_from_file_location("watchdog_observation", path)
watchdog = importlib.util.module_from_spec(spec)
spec.loader.exec_module(watchdog)


def test_threshold_maintenance_and_unconfigured(tmp_path):
    with sqlite3.connect(tmp_path / "history.sqlite3") as db:
        for step, modes in enumerate((set(), set(), {"core-service"}, set()), 1):
            watchdog.record(db, "core", {"core-service": "offline", "sonarr": "unconfigured"}, 2, modes, step)
            expected = int(step in (2, 4))
            assert db.execute("SELECT incident FROM watchdog_state WHERE service='core-service'").fetchone() == (expected,)
            assert db.execute("SELECT failures, incident FROM watchdog_state WHERE service='sonarr'").fetchone() == (0, 0)
        watchdog.record(db, "core", {"core-service": "operational"}, 2, set(), 5)
        assert db.execute("SELECT failures, incident FROM watchdog_state WHERE service='core-service'").fetchone() == (0, 0)
        assert db.execute("SELECT count(*) FROM watchdog_events WHERE service='core-service'").fetchone() == (5,)


def test_astra2_observes_local_ollama_while_core_unreachable(monkeypatch):
    monkeypatch.setattr(watchdog, "get", lambda url, *_: {"version": "fixture"} if ":11434/" in url else None)
    monkeypatch.setattr(watchdog, "unit", lambda *args, **kwargs: "active")
    values = watchdog.observe("astra-2")
    assert values["core-link"] == values["nexus-tunnel"] == "unknown"
    assert values["ollama"] == values["nexus-tunnel-unit"] == "operational"


def test_core_survives_remote_probe_failure(monkeypatch):
    monkeypatch.setattr(watchdog, "unit", lambda *args, **kwargs: "active")
    monkeypatch.setattr(watchdog, "get", lambda url, *_: {"status": "ok"} if url.endswith("/ready") else None)
    result = watchdog.observe("core")
    assert result["core-service"] == result["core-readiness"] == "operational"
    assert result["astra-2-ollama"] == "unknown"


def test_storage_pressure_and_hourly_retention(monkeypatch):
    from types import SimpleNamespace

    gib = 1024 ** 3
    free = 25
    monkeypatch.setattr(watchdog.os, "statvfs", lambda _: SimpleNamespace(
        f_blocks=100, f_bfree=free, f_bavail=free, f_frsize=gib))
    with sqlite3.connect(":memory:") as db:
        assert watchdog.storage_sample(db, "core", (80, 90, 95), 0) == "operational"
        free = 15
        assert watchdog.storage_sample(db, "core", (80, 90, 95), 3600) == "degraded"
        free = 1
        assert watchdog.storage_sample(db, "core", (80, 90, 95), 7200) == "offline"
        assert watchdog.storage_sample(db, "core", (80, 90, 95), 7500) == "offline"
        assert db.execute("SELECT count(*) FROM storage_samples").fetchone() == (3,)
        watchdog.storage_sample(db, "core", (80, 90, 95), 170 * 3600)
        assert db.execute("SELECT severity FROM storage_samples").fetchall() == [("emergency",)]
