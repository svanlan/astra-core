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


CONTAINERS = ("gluetun", "qbittorrent", "sonarr", "radarr", "prowlarr", "flaresolverr", "adguardhome", "music-assistant")
HEALTH = {"healthy", "unhealthy", "starting"}


def observe_containers():
    template = '{{json .Name}} {{json .State.Running}} {{if .State.Health}}{{json .State.Health.Status}}{{else}}null{{end}}'
    try:
        reply = subprocess.run((DOCKER, "inspect", "--type=container", "--format", template, *CONTAINERS),
                               timeout=5, capture_output=True, text=True)
    except (OSError, subprocess.SubprocessError):
        return {}
    rows = {}
    for line in reply.stdout.splitlines()[:len(CONTAINERS)]:
        try:
            name, running, health = map(json.loads, line.split())
        except (ValueError, TypeError):
            continue
        key = name[1:] if isinstance(name, str) and name.startswith("/") else name
        if isinstance(key, str) and key in CONTAINERS and type(running) is bool:
            rows[key] = {"running": running, "health": health if isinstance(health, str) and health in HEALTH else None}
    return rows


FLARE_PROBE = """
import json
import urllib.error
import urllib.request
from http.client import HTTPException
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None
try:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    with opener.open("http://127.0.0.1:8191/", timeout=2) as response:
        data = json.loads(response.read(4097))
        raise SystemExit(0 if data.get("msg") == "FlareSolverr is ready!" else 21)
except urllib.error.HTTPError as error:
    raise SystemExit(20 if 500 <= error.code <= 599 else 21)
except (OSError, HTTPException):
    raise SystemExit(20)
except (ValueError, AttributeError):
    raise SystemExit(21)
"""


def flare_probe(identity):
    try:
        result = subprocess.run((DOCKER, "exec", identity, "python", "-c", FLARE_PROBE),
                                timeout=5, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {0: "healthy", 20: "local-readiness-failure"}.get(result.returncode, "unknown")
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def running_identity(service):
    try:
        identity, _, state = inspect(service)
        if (re.fullmatch(r"[a-f0-9]{64}", identity) and state.get("Running") is True
                and not state.get("Restarting") and not state.get("Paused")):
            return identity
    except (OSError, ValueError, TypeError, subprocess.SubprocessError):
        pass
    return None


def flare_identity():
    return running_identity("flaresolverr")


LOCAL_ENDPOINTS = {
    "music-assistant": ("8095/info", "server_version"),
    "prowlarr": ("9696/ping", "status"),
}


def local_probe(service, identity):
    path, field = LOCAL_ENDPOINTS[service]
    try:
        result = subprocess.run((DOCKER, "exec", identity, "curl", "--noproxy", "*", "-sS",
                                 "--max-time", "2", "--max-filesize", "4096", "-w", "\n%{http_code}",
                                 "http://127.0.0.1:" + path), timeout=4, capture_output=True)
        if result.returncode in (7, 28):
            return "local-readiness-failure"
        if result.returncode:
            return "unknown"
        body, _, status = result.stdout.rpartition(b"\n")
        if len(body) > 4096 or not status.isdigit():
            return "unknown"
        if 500 <= int(status) <= 599:
            return "local-readiness-failure"
        if status != b"200":
            return "unknown"
        value = json.loads(body).get(field)
        if field == "status":
            return "healthy" if value == "OK" else "unknown"
        return "healthy" if isinstance(value, str) and value else "unknown"
    except (OSError, ValueError, AttributeError, subprocess.SubprocessError):
        return "unknown"


def local_dependencies(service, identity):
    try:
        if service == "music-assistant":
            storage = subprocess.run((DOCKER, "exec", identity, "test", "-w", "/data"), timeout=4,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return storage.returncode == 0
        flare = flare_identity()
        if not flare or flare_probe(flare) != "healthy":
            return False
        dns = subprocess.run(("/usr/bin/nslookup", "example.com", "192.168.68.83"), timeout=4,
                             capture_output=True, text=True)
        answer = re.split(r"(?im)^Name:\s*example\.com\.?\s*$", dns.stdout, maxsplit=1)
        return dns.returncode == 0 and len(answer) == 2 and bool(
            re.search(r"(?m)^Address(?: \d+)?:\s+\d+\.\d+\.\d+\.\d+\s*$", answer[1]))
    except (OSError, subprocess.SubprocessError):
        return False


def approved(root, service):
    approval = root / ("approve-" + service)
    return (approval.is_file() and not approval.is_symlink() and approval.stat().st_uid == 0
            and not approval.stat().st_mode & 0o022 and not (root / "maintenance").exists())


def flare_approved(root):
    return approved(root, "flaresolverr")


def flare_recovery(root):
    return recover_local(root, "flaresolverr", lambda: flare_approved(root),
                         flare_identity, flare_probe, lambda _: True)


def recover_local(root, service, is_approved, identify, inspect_api, dependencies):
    if not is_approved():
        return None
    path = root / (service + "-recovery.json")
    try:
        state = json.loads(path.read_text())
    except FileNotFoundError:
        state = {}
    except (OSError, ValueError):
        return None  # A broken budget fails closed.
    if not isinstance(state, dict):
        return None
    now = int(time.time())
    identity = identify()
    probe = inspect_api(identity) if identity else "unknown"
    previous = state.get("last_attempt")
    if probe == "healthy":
        # A verified healthy sample closes the current failure episode.
        write(path, {"id": identity, "checked": now, "streak": 0, "attempts": 0,
                     "last_attempt": previous, "last_result": state.get("last_result")}, 0o600)
        return state.get("last_result")
    if identity is None:
        state.update(checked=now, streak=0)
        write(path, state, 0o600)
        return state.get("last_result")
    if identity != state.get("id"):
        state = {"id": identity, "attempts": 0, "last_attempt": previous, "last_result": state.get("last_result")}
    gap = now - state.get("checked", 0)
    if probe == "local-readiness-failure" and 0 <= gap < 30:
        return state.get("last_result")  # Repeated calls do not manufacture failures.
    streak = (min(3, state.get("streak", 0) + 1) if 30 <= gap <= 210 else 1) if probe == "local-readiness-failure" else 0
    state.update(checked=now, streak=streak)
    write(path, state, 0o600)
    if streak < 3 or state.get("attempts", 0) >= 2 or (previous is not None and now - previous < COOLDOWN):
        return state.get("last_result")
    if not dependencies(identity):
        return state.get("last_result")
    if not is_approved() or identify() != identity or inspect_api(identity) != "local-readiness-failure":
        return state.get("last_result")
    result = {"reason": probe, "action": "restart-existing-container", "outcome": "started",
              "remaining_failure": probe, "attempts": state.get("attempts", 0) + 1, "checked": now}
    state.update(attempts=result["attempts"], last_attempt=now, last_result=result)
    write(path, state, 0o600)  # Persist the budget before invoking Docker.
    try:
        subprocess.run((DOCKER, "restart", "-t", "5", identity), check=True, timeout=18,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        result["outcome"] = "operation-failed"
    for _ in range(2):
        verified = inspect_api(identity) if identify() == identity else "unknown"
        if verified == "healthy" and dependencies(identity):
            result.update(outcome="recovered", remaining_failure=None)
            state.update(streak=0, attempts=0)
            break
        result["remaining_failure"] = "dependency-unavailable" if verified == "healthy" else verified
        time.sleep(2)
    if result["outcome"] == "started":
        result["outcome"] = "verification-failed"
    write(path, state, 0o600)
    return result


def observe_host_resources():
    """Collect lightweight numeric host pressure metrics from /proc without external commands."""
    metrics = {}
    try:
        meminfo = {}
        for line in Path("/proc/meminfo").read_text().splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[1].isdigit():
                meminfo[parts[0].rstrip(":")] = int(parts[1])
        mem_total = meminfo.get("MemTotal", 0)
        mem_avail = meminfo.get("MemAvailable", meminfo.get("MemFree", 0))
        swap_total = meminfo.get("SwapTotal", 0)
        swap_free = meminfo.get("SwapFree", 0)
        if mem_total > 0:
            metrics["mem_total_mb"] = round(mem_total / 1024, 1)
            metrics["mem_available_mb"] = round(mem_avail / 1024, 1)
            metrics["mem_used_pct"] = round(max(0.0, (mem_total - mem_avail) * 100.0 / mem_total), 1)
        if swap_total > 0:
            swap_used = max(0, swap_total - swap_free)
            metrics["swap_total_mb"] = round(swap_total / 1024, 1)
            metrics["swap_used_mb"] = round(swap_used / 1024, 1)
            metrics["swap_used_pct"] = round(swap_used * 100.0 / swap_total, 1)
    except OSError:
        pass
    try:
        loads = Path("/proc/loadavg").read_text().split()
        if len(loads) >= 2:
            metrics["load_1m"] = round(float(loads[0]), 2)
            metrics["load_5m"] = round(float(loads[1]), 2)
    except (OSError, ValueError):
        pass
    try:
        def read_cpu():
            fields = [int(x) for x in Path("/proc/stat").read_text().splitlines()[0].split()[1:8]]
            return sum(fields), fields[3], fields[4]

        def read_disks():
            out = {}
            for line in Path("/proc/diskstats").read_text().splitlines():
                p = line.split()
                if len(p) >= 14 and re.fullmatch(r"(?:sata\d+|md[123]|sd[a-z]+)", p[2]):
                    out[p[2]] = (int(p[3]) + int(p[7]), int(p[6]) + int(p[10]), int(p[12]))
            return out

        def read_vmstat():
            vals = {}
            for line in Path("/proc/vmstat").read_text().splitlines():
                p = line.split()
                if len(p) == 2 and p[0] in ("pswpin", "pswpout") and p[1].isdigit():
                    vals[p[0]] = int(p[1])
            return vals.get("pswpin", 0), vals.get("pswpout", 0)

        t1, idle1, iow1 = read_cpu()
        d1 = read_disks()
        si1, so1 = read_vmstat()
        time.sleep(0.25)
        t2, idle2, iow2 = read_cpu()
        d2 = read_disks()
        si2, so2 = read_vmstat()
        metrics["swap_in_per_sec"] = round(max(0, si2 - si1) / 0.25, 1)
        metrics["swap_out_per_sec"] = round(max(0, so2 - so1) / 0.25, 1)
        dt = t2 - t1
        if dt > 0:
            metrics["cpu_pct"] = round(max(0.0, (dt - (idle2 - idle1) - (iow2 - iow1)) * 100.0 / dt), 1)
            metrics["iowait_pct"] = round(max(0.0, (iow2 - iow1) * 100.0 / dt), 1)
        max_await = 0.0
        max_util = 0.0
        for name, (ios2, ms2, busy2) in d2.items():
            if name not in d1:
                continue
            ios1, ms1, busy1 = d1[name]
            d_ios = ios2 - ios1
            d_ms = ms2 - ms1
            d_busy = busy2 - busy1
            if d_ios > 0:
                max_await = max(max_await, d_ms / d_ios)
            max_util = max(max_util, min(100.0, d_busy * 100.0 / 250.0))
        metrics["disk_await_ms"] = round(max_await, 1)
        metrics["disk_util_pct"] = round(max_util, 1)
    except (OSError, ValueError, IndexError):
        pass
    for idx, vol in enumerate(("/volume1", "/volume2"), 1):
        try:
            st = os.statvfs(vol)
            total = st.f_blocks * st.f_frsize
            avail = st.f_bavail * st.f_frsize
            if total > 0:
                metrics[f"volume{idx}_used_pct"] = round((total - avail) * 100.0 / total, 1)
                metrics[f"volume{idx}_free_gb"] = round(avail / (1024 ** 3), 1)
        except OSError:
            pass
    mem_pct = metrics.get("mem_used_pct", 0)
    swap_pct = metrics.get("swap_used_pct", 0)
    swap_rate = metrics.get("swap_in_per_sec", 0) + metrics.get("swap_out_per_sec", 0)
    metrics["memory_pressure_score"] = round(min(100.0, max(mem_pct, swap_pct) + min(25.0, swap_rate * 0.5)), 1)
    return metrics


def check(recover, root=ROOT):
    def report(status, **fields):
        row = {"status": status, "containers": observe_containers(), "host": observe_host_resources(), "checked": int(time.time()), **fields}
        try:
            prior = json.loads((root / "status.json").read_text()).get("recovery")
        except (OSError, ValueError, AttributeError):
            prior = None
        recovery = prior if isinstance(prior, dict) else {}
        if recover:
            for service in ("flaresolverr", *LOCAL_ENDPOINTS):
                try:
                    if service == "flaresolverr":
                        result = flare_recovery(root)
                    else:
                        result = recover_local(
                            root, service, lambda: approved(root, service), lambda: running_identity(service),
                            lambda identity: local_probe(service, identity),
                            lambda identity: local_dependencies(service, identity))
                except (OSError, ValueError, TypeError, AttributeError):
                    continue
                if result:
                    previous = recovery.get(service)
                    recovery[service] = result
                    # Reserve the shared watchdog lock for at most one action per pass.
                    if result != previous:
                        break
        if recovery:
            row["recovery"] = recovery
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
