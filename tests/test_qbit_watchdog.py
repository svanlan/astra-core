import importlib.util
from pathlib import Path
import subprocess

import pytest

spec = importlib.util.spec_from_file_location(
    "watchdog", Path(__file__).resolve().parents[1] / "deployment/recovery/qbittorrent/watchdog.py")
wd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wd)
VPN = "a" * 64
QBIT = "b" * 64


@pytest.fixture
def docker(monkeypatch):
    state = {"vpn": {"Running": True, "Health": {"Status": "healthy"}},
             "qbit": {"Running": False, "Status": "exited", "ExitCode": 128, "Error": wd.STARTUP_ERROR},
             "network": "container:" + VPN, "commands": []}

    def inspect(name):
        return (VPN, "bridge", state["vpn"]) if name == "gluetun" else (QBIT, state["network"], state["qbit"])

    def start(args, **kwargs):
        state["commands"].append(args)
        if state.get("fail"):
            raise subprocess.CalledProcessError(1, args)
        state["qbit"]["Running"] = True

    monkeypatch.setattr(wd, "inspect", inspect)
    monkeypatch.setattr(wd, "webui", lambda: 403)
    monkeypatch.setattr(wd.subprocess, "run", start)
    return state


def test_known_failure_recovers_only_exact_container(tmp_path, docker):
    assert wd.check(False, tmp_path)["known_startup_failure"]
    assert wd.check(True, tmp_path)["status"] == "recovered"
    assert wd.check(True, tmp_path)["status"] == "authentication-required"
    assert docker["commands"] == [(wd.DOCKER, "start", QBIT)]


def test_maintenance_dependency_and_unrelated_exit_are_never_started(tmp_path, docker):
    marker = tmp_path / "maintenance"
    marker.touch()
    assert wd.check(True, tmp_path)["status"] == "maintenance"
    marker.unlink()
    docker["vpn"]["Health"]["Status"] = "starting"
    assert wd.check(True, tmp_path)["status"] == "vpn-unhealthy"
    docker["vpn"]["Health"]["Status"] = "healthy"
    docker["network"] = "container:" + "c" * 64
    assert wd.check(True, tmp_path)["status"] == "dependency-mismatch"
    docker["network"] = "container:" + VPN
    docker["qbit"]["ExitCode"] = 0
    assert wd.check(True, tmp_path)["status"] == "stopped"
    assert not docker["commands"]


def test_bounded_retry_and_lock(tmp_path, docker, monkeypatch):
    now = [1000]
    monkeypatch.setattr(wd.time, "time", lambda: now[0])
    docker["fail"] = True
    assert wd.check(True, tmp_path)["status"] == "start-failed"
    assert wd.check(True, tmp_path)["status"] == "cooldown"
    now[0] += wd.COOLDOWN
    assert wd.check(True, tmp_path)["status"] == "start-failed"
    now[0] += wd.COOLDOWN
    assert wd.check(True, tmp_path)["status"] == "retry-limit"
    with (tmp_path / "watchdog.lock").open("a") as lock:
        wd.fcntl.flock(lock, wd.fcntl.LOCK_EX | wd.fcntl.LOCK_NB)
        assert wd.check(True, tmp_path)["status"] == "busy"
    assert len(docker["commands"]) == 2
