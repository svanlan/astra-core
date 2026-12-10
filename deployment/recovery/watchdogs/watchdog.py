"""Independent local observation. Existing native services own remediation."""
import argparse
from contextlib import closing
import fcntl
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import time

FAILURES = {"degraded", "offline"}


def get(url, host=None):
    command = ["/usr/bin/curl", "--noproxy", "*", "-fsS", "--max-time", "4", "--max-filesize", "1048576"]
    if host:
        command += ["-H", "Host: " + host]
    try:
        reply = subprocess.run(command + [url], check=True, timeout=5, capture_output=True)
        return json.loads(reply.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def unit(name, user=False, property_name="ActiveState"):
    command = ["/usr/bin/systemctl"] + (["--user"] if user else [])
    try:
        reply = subprocess.run(command + ["show", "-p", property_name, "--value", name],
                               check=True, timeout=4, capture_output=True, text=True)
        return reply.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def activity(state):
    return {"active": "operational", "inactive": "offline", "failed": "offline",
            "activating": "degraded", "deactivating": "degraded"}.get(state, "unknown")


def observe(role):
    if role == "core":
        local = "http://127.0.0.1:8765"
        core = get(local + "/ready")
        result = {"core-service": activity(unit("astra-core.service")),
                  "core-readiness": "operational" if core and core.get("status") == "ok" else "degraded",
                  "core-database": "operational" if core and core.get("status") == "ok" else "unknown",
                  "astra-2-ollama": "operational" if get("http://192.168.68.81:11434/api/version") else "unknown",
                  "encrypted-backup": "operational" if unit("astra-nas-backup.service", property_name="Result") == "success" else "degraded"}
        status = get(local + "/nexus-api/status", "127.0.0.1:8766")
        result["nexus-backend"] = "operational" if status else "offline"
        result["plex"] = "unknown"
        result["speech"] = activity(unit("astra-kokoro.service"))
        if status:
            for row in status.get("infrastructure", []):
                if row["id"] in {"sonarr", "radarr", "prowlarr", "qbittorrent", "music-assistant", "plex", "flaresolverr", "adguard-dns", "gluetun"}:
                    result[row["id"]] = row["status"]
            for row in status.get("terminals", []):
                if row["name"] in {"ATLAS", "SOVEREIGN"}:
                    result[row["name"]] = "operational" if row["online"] else "unknown"
        home = get(local + "/nexus-api/aegis", "127.0.0.1:8766") if status else None
        result["home-assistant"] = {"connected": "operational", "disabled": "unconfigured",
                                    "stale": "degraded"}.get((home or {}).get("home", {}).get("status"), "unknown")
        for expected in ("sonarr", "radarr", "prowlarr", "qbittorrent", "music-assistant", "ATLAS", "SOVEREIGN"):
            result.setdefault(expected, "unknown")
        return result

    core = get("http://192.168.68.85:8765/ready")
    ollama = get("http://192.168.68.81:11434/api/version")
    # The existing authenticated SSH tunnel carries the NEXUS probe.
    routed = get("http://127.0.0.1:8766/nexus-api/status")
    node = (routed or {}).get("intelligence", {}).get("node")
    tunnel_unit = activity(unit("astra-nexus-tunnel.service", user=True))
    return {"core-link": "operational" if core and core.get("status") == "ok" else "unknown",
            "ollama": "operational" if ollama else "offline",
            "gpu-route": "operational" if node == "primary" else "unknown",
            "nexus-tunnel-unit": tunnel_unit,
            "nexus-tunnel": "operational" if routed else "degraded" if core else "unknown",
            "nexus-kiosk": activity(unit("nexus-kiosk.service", user=True)),
            "recovery-library": "operational" if (Path(__file__).parent.parent / "procedures.json").is_file() else "unknown"}


def storage_policy(path, admin=None):
    try:
        values = json.loads(path.read_text()).get("storage_thresholds", {})
    except FileNotFoundError:
        values = {}
    if admin and admin.is_file():
        try:
            with closing(sqlite3.connect(admin.resolve().as_uri() + "?mode=ro", uri=True, timeout=2)) as db:
                override = db.execute("SELECT value FROM recovery_settings WHERE id='storage_thresholds'").fetchone()
        except sqlite3.OperationalError as error:
            if "no such table" not in str(error):
                raise
        else:
            if override:
                values = json.loads(override[0])
    warning, critical, emergency = (values.get(key, default) for key, default in
                                    (("warning", 80), ("critical", 90), ("emergency", 95)))
    if any(type(value) is not int for value in (warning, critical, emergency)) or not 0 < warning < critical < emergency < 100:
        raise ValueError("Invalid storage thresholds.")
    return warning, critical, emergency


def storage_sample(db, host, thresholds, now):
    fs = os.statvfs("/")
    total = fs.f_blocks * fs.f_frsize
    used = total - fs.f_bfree * fs.f_frsize
    available = fs.f_bavail * fs.f_frsize
    percent = 100 * used / (used + available) if used + available else 100
    gib = 1024 ** 3
    severity = "normal"
    for label, limit, floor in zip(("warning", "critical", "emergency"), thresholds, (10, 5, 2)):
        if percent >= limit or available <= floor * gib:
            severity = label
    db.execute("""CREATE TABLE IF NOT EXISTS storage_samples(
      host TEXT NOT NULL, hour INTEGER NOT NULL, checked REAL NOT NULL, total INTEGER NOT NULL,
      used INTEGER NOT NULL, available INTEGER NOT NULL, percent REAL NOT NULL, severity TEXT NOT NULL,
      PRIMARY KEY(host, hour))""")
    with db:
        db.execute("INSERT OR REPLACE INTO storage_samples VALUES(?,?,?,?,?,?,?,?)",
                   (host, int(now // 3600), now, total, used, available, percent, severity))
        db.execute("DELETE FROM storage_samples WHERE hour<?", (int(now // 3600) - 167,))
    return {"normal": "operational", "warning": "degraded", "critical": "offline", "emergency": "offline"}[severity]


def hardware_sample(db, host, now):
    db.execute("""CREATE TABLE IF NOT EXISTS hardware_latest(
      host TEXT PRIMARY KEY, checked REAL NOT NULL, payload TEXT NOT NULL)""")
    row = db.execute("SELECT payload FROM hardware_latest WHERE host=?", (host,)).fetchone()
    previous = json.loads(row[0]) if row else {}
    ticks = [int(value) for value in Path("/proc/stat").read_text().splitlines()[0].split()[1:9]]
    cpu = [sum(ticks), sum(ticks[3:5])]
    before = previous.get("cpu_ticks")
    load = None
    if before and cpu[0] > before[0] and cpu[1] >= before[1]:
        load = round(max(0, min(100, 100 * (1 - (cpu[1] - before[1]) / (cpu[0] - before[0])))), 1)
    memory = dict(line.split(":", 1) for line in Path("/proc/meminfo").read_text().splitlines())
    def capacity(total, free):
        size, available = (int(memory[key].split()[0]) * 1024 for key in (total, free))
        return [size - available, size]

    payload = {"cpu": load, "cpu_ticks": cpu, "uptime": int(float(Path("/proc/uptime").read_text().split()[0])),
               "ram": capacity("MemTotal", "MemAvailable"), "swap": capacity("SwapTotal", "SwapFree"),
               "load": list(os.getloadavg())}
    if host == "astra-2":
        fields = "name,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw"
        try:
            command = ["/usr/bin/nvidia-smi", "--query-gpu=" + fields, "--format=csv,noheader,nounits"]
            result = subprocess.run(command, check=True, timeout=4, capture_output=True, text=True)
            payload["gpus"] = [list(map(str.strip, line.split(","))) for line in result.stdout.splitlines()
                               if len(line.split(",")) == 6][:8]
        except (OSError, subprocess.SubprocessError):
            payload["gpus"] = None
        residency = get("http://192.168.68.81:11434/api/ps")
        payload["models"] = [{"name": model.get("name"), "vram": model.get("size_vram"), "size": model.get("size")}
                             for model in residency.get("models", [])[:12]] if residency else None
    with db:
        db.execute("INSERT OR REPLACE INTO hardware_latest VALUES(?,?,?)", (host, now, json.dumps(payload)))


def record(db, host, observations, threshold, maintenance, timestamp=None):
    now = time.time() if timestamp is None else timestamp
    db.executescript("""
    CREATE TABLE IF NOT EXISTS watchdog_configuration(
      host TEXT PRIMARY KEY, threshold INTEGER NOT NULL, maintenance TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS watchdog_state(
      host TEXT NOT NULL, service TEXT NOT NULL, checked REAL NOT NULL, state TEXT NOT NULL,
      failures INTEGER NOT NULL, incident INTEGER NOT NULL, maintenance INTEGER NOT NULL,
      PRIMARY KEY(host,service));
    CREATE TABLE IF NOT EXISTS watchdog_events(
      checked REAL NOT NULL, host TEXT NOT NULL, service TEXT NOT NULL,
      state TEXT NOT NULL, incident INTEGER NOT NULL, maintenance INTEGER NOT NULL);
    """)
    with db:
        db.execute("INSERT OR REPLACE INTO watchdog_configuration VALUES(?,?,?)",
                   (host, threshold, json.dumps(sorted(maintenance))))
        for service, state in observations.items():
            previous = db.execute("""SELECT state,failures,incident,maintenance FROM watchdog_state
                                     WHERE host=? AND service=?""", (host, service)).fetchone()
            if state not in {"operational", "maintenance", "unconfigured", "unknown", "degraded", "offline"}:
                state = "unknown"
            maintained = service in maintenance or "*" in maintenance
            failures = ((previous[1] if previous else 0) + 1) if state in FAILURES else 0
            incident = failures >= threshold and not maintained
            if previous is None or (previous[0], previous[2], previous[3]) != (state, incident, maintained):
                db.execute("INSERT INTO watchdog_events VALUES(?,?,?,?,?,?)",
                           (now, host, service, state, incident, maintained))
            db.execute("INSERT OR REPLACE INTO watchdog_state VALUES(?,?,?,?,?,?,?)",
                       (host, service, now, state, failures, incident, maintained))
        db.execute("DELETE FROM watchdog_events WHERE checked<?", (now - 90 * 86400,))


def configuration(path):
    try:
        data = json.loads(path.read_text())
    except FileNotFoundError:
        return 3, set(), set()
    threshold, maintenance = data.get("failure_threshold", 3), data.get("maintenance", [])
    approvals = data.get("approved_automation", [])
    if (type(threshold) is not int or not 2 <= threshold <= 10 or
            not isinstance(maintenance, list) or not all(isinstance(item, str) for item in maintenance) or
            not isinstance(approvals, list) or not all(isinstance(item, str) and 0 < len(item) <= 80 for item in approvals)):
        raise ValueError("Invalid watchdog configuration.")
    return threshold, set(maintenance), set(approvals)


def nexus_policy(history, threshold, maintenance):
    path = history.with_name("nexus-admin.sqlite3")
    if not path.is_file():
        return threshold, maintenance
    try:
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=2)) as db:
            setting = db.execute("SELECT value FROM recovery_settings WHERE id='failure_threshold'").fetchone()
            selected = {row[0] for row in db.execute("SELECT id FROM recovery_maintenance WHERE enabled=1")}
    except sqlite3.OperationalError as error:
        if "no such table" not in str(error):
            raise
        return threshold, maintenance
    return setting[0] if setting else threshold, maintenance | selected


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("role", choices=("core", "astra-2"))
    parser.add_argument("--history", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    args = parser.parse_args()
    args.history.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    threshold, maintenance, approvals = configuration(args.config)
    if args.role == "core":
        threshold, maintenance = nexus_policy(args.history, threshold, maintenance)
    with args.history.with_suffix(".watchdog.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        observations = observe(args.role)
        with closing(sqlite3.connect(args.history, timeout=5)) as db:
            admin = args.history.with_name("nexus-admin.sqlite3") if args.role == "core" else None
            observations["disk-capacity"] = storage_sample(db, args.role, storage_policy(args.config, admin), time.time())
            try:
                hardware_sample(db, args.role, time.time())
            except (OSError, ValueError, KeyError) as error:
                print("Hardware sample unavailable:", type(error).__name__)
            record(db, args.role, observations, threshold, maintenance)
            from escalation import update
            with db:
                update(db, args.role, time.time(), approvals)
        print(json.dumps({"host": args.role, "services": observations, "maintenance": sorted(maintenance)}))


if __name__ == "__main__":
    main()
