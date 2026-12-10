import importlib.util
from pathlib import Path
import sqlite3
import subprocess

import pytest

path = Path(__file__).resolve().parents[1] / "deployment/recovery/runner.py"
spec = importlib.util.spec_from_file_location("recovery_runner", path)
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


def test_registry_and_diagnostic(tmp_path, monkeypatch):
    procedures = runner.load()
    assert procedures["flaresolverr"]["action"] == "files-watchdog"
    monkeypatch.setattr(runner, "probe", lambda *_: "fail")
    assert runner.execute(procedures["plex"], tmp_path, True)["result"] == "diagnostic-only"
    bad = tmp_path / "bad.json"
    bad.write_text('[{"id":"nexus","action":"other"}]')
    with pytest.raises(ValueError):
        runner.load(bad)


@pytest.mark.parametrize("verified", [True, False])
def test_controlled_outage(tmp_path, monkeypatch, verified):
    item = runner.load()["nexus"]
    state = {"fixed": False}
    monkeypatch.setattr(runner, "probe", lambda key, _: "pass" if key == "core-ready" or state["fixed"] else "fail")
    monkeypatch.setattr(runner, "authorized_operator", lambda: False)
    assert runner.execute(item, tmp_path, True)["result"] == "operator-session-required"
    monkeypatch.setattr(runner, "authorized_operator", lambda: True)

    def correction(command, **kwargs):
        assert command == runner.RECOVER and kwargs["timeout"] == 55
        if not verified:
            raise subprocess.TimeoutExpired(command, kwargs["timeout"])
        state["fixed"] = True

    monkeypatch.setattr(runner.subprocess, "run", correction)
    result = runner.execute(item, tmp_path, True)
    assert result["result"] == ("recovered" if verified else "timeout")
    assert result["verification"] == ("pass" if verified else "fail")
    state["fixed"] = False
    assert runner.execute(item, tmp_path, True)["result"] == "cooldown"
    with sqlite3.connect(tmp_path / "recovery-history.sqlite3") as db:
        assert db.execute("SELECT count(*) FROM recovery_execution").fetchone() == (3,)
    with (tmp_path / "execution.lock").open("a") as lock:
        runner.fcntl.flock(lock, runner.fcntl.LOCK_EX | runner.fcntl.LOCK_NB)
        assert runner.execute(item, tmp_path, True)["result"] == "busy"


def test_does_not_restart_when_core_is_unhealthy(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "probe", lambda *_: "fail")
    assert runner.execute(runner.load()["nexus"], tmp_path, True)["result"] == "condition-not-met"
