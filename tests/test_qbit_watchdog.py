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
    monkeypatch.setattr(wd, "observe_containers", dict)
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


def test_files_observation_contains_only_allowlisted_container_signals(monkeypatch):
    output = '\n'.join((
        '"/gluetun" true "healthy"', '"/sonarr" true null',
        '"/qbittorrent" false "unhealthy"', '"/unrelated" true "healthy"',
    ))
    monkeypatch.setattr(wd.subprocess, "run", lambda arguments, **options:
                        subprocess.CompletedProcess(arguments, 1, stdout=output))
    assert wd.observe_containers() == {
        "gluetun": {"running": True, "health": "healthy"},
        "sonarr": {"running": True, "health": None},
        "qbittorrent": {"running": False, "health": "unhealthy"},
    }


def test_flaresolverr_confirmation_budget_and_recovery_validation(tmp_path, docker, monkeypatch):
    docker["qbit"]["Running"] = True
    now = [1000]
    status = ["healthy"]
    identity = "f" * 64
    monkeypatch.setattr(wd, "flare_approved", lambda root: True)
    monkeypatch.setattr(wd, "flare_identity", lambda: identity)
    monkeypatch.setattr(wd, "flare_probe", lambda _: status[0])
    monkeypatch.setattr(wd.time, "time", lambda: now[0])
    monkeypatch.setattr(wd.time, "sleep", lambda _: None)
    commands = []
    succeeds = [False]

    def execute(args, **kwargs):
        commands.append(args)
        if succeeds[0]:
            status[0] = "healthy"

    monkeypatch.setattr(wd.subprocess, "run", execute)

    def cycle(signal, count):
        status[0] = signal
        for _ in range(count):
            now[0] += 60
            row = wd.check(True, tmp_path)
        return row.get("recovery", {}).get("flaresolverr")

    assert cycle("healthy", 3) is None  # Provider trouble cannot change local readiness.
    assert cycle("unknown", 3) is None  # Auth rejection/unverified probe cannot restart.
    assert cycle("local-readiness-failure", 2) is None
    assert not commands
    with (tmp_path / "watchdog.lock").open("a") as lock:
        wd.fcntl.flock(lock, wd.fcntl.LOCK_EX | wd.fcntl.LOCK_NB)
        assert wd.check(True, tmp_path) == {"status": "busy"}
    assert not commands
    first = cycle("local-readiness-failure", 1)
    assert first["outcome"] == "verification-failed" and first["remaining_failure"] == "local-readiness-failure"
    assert len(commands) == 1
    assert cycle("local-readiness-failure", 4) == first
    assert len(commands) == 1
    second = cycle("local-readiness-failure", 1)
    assert second["attempts"] == 2 and len(commands) == 2
    assert cycle("local-readiness-failure", 12) == second
    assert len(commands) == 2
    cycle("healthy", 1)
    succeeds[0] = True
    recovered = cycle("local-readiness-failure", 3)
    assert recovered["outcome"] == "recovered" and recovered["remaining_failure"] is None
    assert commands == [(wd.DOCKER, "restart", "-t", "5", identity)] * 3


def test_new_targets_block_restart_when_local_dependencies_fail(tmp_path, monkeypatch):
    now = [1000]
    identity = "a" * 64
    probe = ["healthy"]
    dependency = [False]
    commands = []
    monkeypatch.setattr(wd.time, "time", lambda: now[0])
    monkeypatch.setattr(wd.time, "sleep", lambda _: None)

    def restart(args, **kwargs):
        commands.append(args)
        probe[0] = "healthy"

    monkeypatch.setattr(wd.subprocess, "run", restart)

    def pass_once():
        now[0] += 60
        return wd.recover_local(tmp_path, "prowlarr", lambda: True, lambda: identity,
                                lambda _: probe[0], lambda _: dependency[0])

    for _ in range(4):
        assert pass_once() is None  # A healthy local endpoint never restarts.
    probe[0] = "unknown"  # Includes credential rejection and other inconclusive responses.
    for _ in range(4):
        assert pass_once() is None
    probe[0] = "local-readiness-failure"
    for _ in range(4):
        assert pass_once() is None
    assert not commands
    dependency[0] = True
    result = pass_once()
    assert result["outcome"] == "recovered"
    assert commands == [(wd.DOCKER, "restart", "-t", "5", identity)]


@pytest.mark.parametrize("code,body,expected", [
    (0, b'{"status":"OK"}\n200', "healthy"),
    (0, b'{}\n401', "unknown"),
    (0, b'{}\n403', "unknown"),
    (0, b'{}\n503', "local-readiness-failure"),
    (7, b'', "local-readiness-failure"),
    (127, b'', "unknown"),
])
def test_prowlarr_local_probe_fails_closed(monkeypatch, code, body, expected):
    monkeypatch.setattr(wd.subprocess, "run", lambda args, **kw:
                        subprocess.CompletedProcess(args, code, stdout=body))
    assert wd.local_probe("prowlarr", "a" * 64) == expected
