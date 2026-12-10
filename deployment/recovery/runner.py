"""Local, operator-invoked recovery with a fixed registry and durable history."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import fcntl
import json
import os
import pwd
from pathlib import Path
import sqlite3
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
CORE = "http://192.168.68.85:8765"
NEXUS = "http://127.0.0.1:8766"
OLLAMA = "http://192.168.68.81:11434"
RECOVER = ("/bin/sh", str(HERE / "nexus/recover.sh"), "recover")
VERIFY = ("/bin/sh", str(HERE / "nexus/recover.sh"), "verify")


def http(url):
    return ("/usr/bin/curl", "--noproxy", "*", "-fsS", "--max-time", "3", url)


PROBES = {
    "core-ready": (http(CORE + "/ready"), None),
    "nexus-route": (VERIFY, None),
    "ollama": (http(OLLAMA + "/api/version"), None),
    "backup-status": (("/usr/bin/systemctl", "show", "astra-nas-backup.service", "-p", "Result", "--value"), "success"),
}
MEDIA = {"sonarr", "radarr", "prowlarr", "qbittorrent", "music-assistant", "flaresolverr"}
STATUS = {
    "gpu-preferred": ("intelligence", "node", "primary"),
    "atlas-online": ("terminals", "ATLAS", True),
    "sovereign-online": ("terminals", "SOVEREIGN", True),
}


def probe(key, timeout):
    command, expected = PROBES.get(key, (http(NEXUS + "/nexus-api/status"), None))
    try:
        reply = subprocess.run(command, timeout=timeout, check=True, stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, env={"PATH": "/usr/bin:/bin", **{
                                   k: os.environ[k] for k in ("XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS") if k in os.environ}})
        if key in MEDIA:
            row = next((entry for entry in json.loads(reply.stdout)["infrastructure"] if entry["id"] == key), {})
            return {"operational": "pass", "degraded": "fail", "offline": "fail"}.get(row.get("status"), "unknown")
        if key in STATUS:
            group, field, value = STATUS[key]
            data = json.loads(reply.stdout)[group]
            actual = next((x["online"] for x in data if x["name"] == field), None) if group == "terminals" else data.get(field)
            return "pass" if actual == value else "fail" if actual is not None else "unknown"
        return "pass" if expected is None or reply.stdout.decode().strip() == expected else "fail"
    except subprocess.TimeoutExpired:
        return "timeout"
    except subprocess.CalledProcessError:
        return "fail"
    except (OSError, ValueError, KeyError, TypeError):
        return "unknown"


def load(path=HERE / "procedures.json"):
    items = json.loads(path.read_text())
    fields = {"id", "name", "description", "host", "symptoms", "checks", "failure",
              "action", "permissions", "prerequisites", "timeout", "attempts", "cooldown",
              "verify", "rollback", "risk", "auto", "version", "last_verified"}
    registry = {}
    for item in items:
        checks = item.get("checks", [])
        action = item.get("action")
        if (set(item) != fields or item["id"] in registry or
                not all(key in PROBES or key in STATUS or key in MEDIA for key in checks) or
                not set(item["failure"]) <= set(checks) or
                not all(value in {"pass", "fail"} for value in item["failure"].values()) or
                action not in (None, "nexus-restart", "files-watchdog") or
                (action == "files-watchdog" and (item["id"] not in {"qbittorrent", "flaresolverr", "music-assistant", "prowlarr"} or item["verify"] != item["id"])) or
                (action == "nexus-restart" and (item["id"] != "nexus" or
                 item["failure"] != {"core-ready": "pass", "nexus-route": "fail"} or item["verify"] != "nexus-route")) or
                (action is None and (item["attempts"] != 0 or item["verify"] is not None or item["auto"])) or
                not 1 <= item["timeout"] <= 60 or not 0 <= item["attempts"] <= 2 or item["cooldown"] < 60):
            raise ValueError("Invalid recovery procedure registry.")
        registry[item["id"]] = item
    return registry


def authorized_operator():
    uid = os.getuid()
    return uid != 0 and pwd.getpwuid(uid).pw_name == "astra-2" and Path("/run/user", str(uid), "bus").exists()


def execute(item, directory, recover=False):
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (directory / "execution.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return {"result": "busy", "intervention": False}
        with closing(sqlite3.connect(directory / "recovery-history.sqlite3")) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS recovery_execution(
                started REAL NOT NULL, procedure TEXT NOT NULL, attempts INTEGER NOT NULL, report TEXT NOT NULL)""")
            start = time.time()
            checks = {key: probe(key, min(5, item["timeout"])) for key in item["checks"]}
            detected = bool(item["failure"]) and all(checks[key] == value for key, value in item["failure"].items())
            result = {"timestamp": datetime.fromtimestamp(start, timezone.utc).isoformat(),
                      "host": item["host"], "procedure": item["id"], "detected": detected,
                      "findings": checks, "result": "diagnosed", "verification": None,
                      "attempts": 0, "intervention": detected or not checks or any(x != "pass" for x in checks.values())}
            if recover:
                last = db.execute("SELECT max(started) FROM recovery_execution WHERE procedure=? AND attempts>0",
                                  (item["id"],)).fetchone()[0]
                if item["action"] is None:
                    result["result"] = "diagnostic-only"
                elif item["action"] == "files-watchdog":
                    result["result"] = "delegated-to-files"
                elif not detected:
                    result["result"] = "condition-not-met"
                elif last is not None and start - last < item["cooldown"]:
                    result["result"] = "cooldown"
                elif not authorized_operator():
                    result["result"] = "operator-session-required"
                else:
                    # Record the attempt before changing anything so a crash still enforces cooldown.
                    db.execute("INSERT INTO recovery_execution VALUES(?,?,?,?)",
                               (start, item["id"], 1, json.dumps({**result, "result": "started", "attempts": 1})))
                    db.commit()
                    for _ in range(item["attempts"]):
                        result["attempts"] += 1
                        try:
                            subprocess.run(RECOVER, check=True, timeout=item["timeout"], stdout=subprocess.DEVNULL,
                                           stderr=subprocess.DEVNULL)
                            result["result"] = "executed"
                        except subprocess.TimeoutExpired:
                            result["result"] = "timeout"
                        except (OSError, subprocess.CalledProcessError):
                            result["result"] = "operation-failed"
                        result["verification"] = probe(item["verify"], min(12, item["timeout"]))
                        if result["verification"] == "pass":
                            result["result"] = "recovered"
                            result["intervention"] = False
                            break
            result["duration_seconds"] = round(time.time() - start, 3)
            db.execute("DELETE FROM recovery_execution WHERE started=? AND procedure=?", (start, item["id"]))
            db.execute("INSERT INTO recovery_execution VALUES(?,?,?,?)",
                       (start, item["id"], result["attempts"], json.dumps(result)))
            db.commit()
            return result


def main():
    os.umask(0o077)
    registry = load()
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=("list", "diagnose", "recover"))
    parser.add_argument("procedure", choices=registry, nargs="?")
    parser.add_argument("--confirm", action="store_true")
    args = parser.parse_args()
    if args.operation == "list":
        print(json.dumps(list(registry.values()), indent=2))
        return
    if not args.procedure or (args.operation == "recover" and not args.confirm):
        parser.error("Choose a procedure. Recovery requires --confirm.")
    result = execute(registry[args.procedure], Path.home() / ".local/state/astra-recovery",
                     args.operation == "recover")
    print(json.dumps(result))
    if result["result"] not in {"diagnosed", "recovered"} or result.get("intervention"):
        sys.exit(1)


if __name__ == "__main__":
    main()
