"""Recover the known Docker namespace startup failure on FILES."""
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time

ROOT = Path("/usr/local/etc/astra-qbit-recovery")
DOCKER = "/usr/local/bin/docker"
COOLDOWN = 300
MAX_ATTEMPTS = 2
STARTUP_ERROR = "cannot join network of a non running container"


def inspect(name):
    format_string = '{{json .Id}}\n{{json .HostConfig.NetworkMode}}\n{{json .State}}'
    reply = subprocess.run((DOCKER, "inspect", "--type=container", "--format", format_string, name),
                           timeout=5, capture_output=True, text=True, check=True)
    identity, network, state = map(json.loads, reply.stdout.splitlines())
    return identity, network, state


def identity_matches(network, identity):
    reference = network[len("container:"):]
    return (network.startswith("container:") and re.fullmatch(r"[a-f0-9]{12,64}", reference)
            and identity.startswith(reference))


def webui():
    result = subprocess.run(("/usr/bin/curl", "--noproxy", "*", "-sS", "--max-time", "3", "-o", "/dev/null",
                             "-w", "%{http_code}", "http://127.0.0.1:8080/api/v2/app/version"),
                            timeout=4, capture_output=True, text=True, check=False)
    return int(result.stdout) if result.returncode == 0 and result.stdout.isdecimal() else 0


def write(path, data, mode):
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as output:
        name = Path(output.name)
        json.dump(data, output)
    try:
        name.chmod(mode)
        name.replace(path)
    finally:
        name.unlink(missing_ok=True)


def check(recover, root=ROOT):
    def report(status, **fields):
        row = {"status": status, "checked": int(time.time()), **fields}
        write(root / "status.json", row, 0o644)
        return row

    with (root / "watchdog.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return {"status": "busy"}
        try:
            vpn_id, _, vpn = inspect("gluetun")
        except (OSError, ValueError, subprocess.SubprocessError):
            return report("gluetun-unavailable")
        if vpn.get("Running") is not True:
            return report("gluetun-unavailable")
        if vpn.get("Health", {}).get("Status") != "healthy":
            return report("vpn-unhealthy")
        try:
            qbit_id, network, state = inspect("qbittorrent")
        except (OSError, ValueError, subprocess.SubprocessError):
            return report("qbittorrent-unavailable")
        if not identity_matches(network, vpn_id):
            return report("dependency-mismatch")
        if (root / "maintenance").exists():
            return report("maintenance")
        attempts_file = root / "attempts.json"
        if state.get("Running") is True:
            code = webui()
            if code in (200, 401, 403):
                attempts_file.unlink(missing_ok=True)
            return report({200: "operational", 401: "authentication-required", 403: "authentication-required"}
                          .get(code, "webui-unavailable"), http=code)
        if (state.get("Status") != "exited" or state.get("ExitCode") != 128 or
                STARTUP_ERROR not in str(state.get("Error", "")).lower()):
            return report("stopped", exit_code=state.get("ExitCode"))
        if not recover:
            return report("stopped", exit_code=128, known_startup_failure=True)
        try:
            recent = json.loads(attempts_file.read_text())
        except FileNotFoundError:
            recent = {}
        except (OSError, ValueError):
            return report("attempt-state-invalid")
        now = int(time.time())
        if recent.get("id") != qbit_id:
            recent = {}
        count = recent.get("count", 0)
        if count >= MAX_ATTEMPTS:
            return report("retry-limit", attempts=count)
        if now - recent.get("last", 0) < COOLDOWN:
            return report("cooldown", attempts=count)
        # Recheck the exact two identities and health immediately before starting.
        try:
            current_id, _, current = inspect("gluetun")
            same_id, same_network, current_qbit = inspect("qbittorrent")
        except (OSError, ValueError, subprocess.SubprocessError):
            return report("dependency-recheck-failed")
        if (current_id != vpn_id or same_id != qbit_id or not identity_matches(same_network, current_id) or
                current.get("Running") is not True or current.get("Health", {}).get("Status") != "healthy" or
                current_qbit.get("Status") != "exited" or current_qbit.get("ExitCode") != 128 or
                STARTUP_ERROR not in str(current_qbit.get("Error", "")).lower() or (root / "maintenance").exists()):
            return report("dependency-recheck-failed")
        write(attempts_file, {"id": qbit_id, "count": count + 1, "last": now}, 0o600)
        try:
            subprocess.run((DOCKER, "start", qbit_id), timeout=12, check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            for _ in range(3):
                current_id, _, current = inspect("gluetun")
                same_id, same_network, running = inspect("qbittorrent")
                if (current_id != vpn_id or same_id != qbit_id or not identity_matches(same_network, current_id)
                        or current.get("Running") is not True or current.get("Health", {}).get("Status") != "healthy"):
                    return report("dependency-recheck-failed", attempts=count + 1)
                code = webui() if running.get("Running") is True else 0
                if code in (200, 401, 403):
                    attempts_file.unlink(missing_ok=True)
                    return report("recovered", http=code, attempts=count + 1)
                time.sleep(2)
        except (OSError, ValueError, subprocess.SubprocessError):
            return report("start-failed", attempts=count + 1)
        return report("verification-failed", attempts=count + 1)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=("diagnose", "recover"))
    operation = parser.parse_args().operation
    if os.geteuid() != 0:
        parser.error("Run as a FILES administrator.")
    os.umask(0o077)
    print(json.dumps(check(operation == "recover")))
