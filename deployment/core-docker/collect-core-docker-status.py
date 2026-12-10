#!/usr/bin/env python3
"""Collect non-secret uptime, status, and memory stats for ASTRA-CORE Docker containers."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import time

OUT = Path("/run/astra-core-docker-status.json")
TARGETS = ("homeassistant", "matter-server", "mosquitto", "govee2mqtt", "flaresolverr", "maintainerr", "adguardhome")


def parse_mem_mb(raw):
    part = (raw or "").split("/")[0].strip()
    for unit, mult in (("GiB", 1024.0), ("MiB", 1.0), ("KiB", 1.0 / 1024.0), ("GB", 953.67), ("MB", 0.95367), ("kB", 1.0 / 1024.0)):
        if part.endswith(unit):
            try:
                return round(float(part[:-len(unit)].strip()) * mult, 1)
            except ValueError:
                return None
    return None


def main():
    now = int(time.time())
    containers = {}
    try:
        insp = subprocess.run(
            ["/usr/bin/docker", "inspect", *TARGETS],
            capture_output=True, text=True, timeout=10, check=False,
        )
        if insp.stdout.strip().startswith("["):
            for item in json.loads(insp.stdout):
                name = item.get("Name", "").lstrip("/")
                st = item.get("State", {})
                started = st.get("StartedAt", "")
                uptime = None
                if st.get("Running") and started and not started.startswith("0001-"):
                    try:
                        ts = datetime.fromisoformat(started.replace("Z", "+00:00").split(".")[0] + "+00:00").timestamp()
                        uptime = max(0, int(now - ts))
                    except ValueError:
                        uptime = None
                containers[name] = {
                    "running": bool(st.get("Running")),
                    "status": st.get("Status", "unknown"),
                    "health": (st.get("Health") or {}).get("Status"),
                    "uptime_sec": uptime,
                    "mem_mb": None,
                }
    except (OSError, subprocess.SubprocessError, ValueError):
        pass

    try:
        stats = subprocess.run(
            ["/usr/bin/docker", "stats", "--no-stream", "--format", "{{.Name}}\t{{.MemUsage}}", *TARGETS],
            capture_output=True, text=True, timeout=15, check=False,
        )
        for line in stats.stdout.splitlines():
            parts = line.split("\t")
            if len(parts) == 2 and parts[0] in containers:
                containers[parts[0]]["mem_mb"] = parse_mem_mb(parts[1])
    except (OSError, subprocess.SubprocessError):
        pass

    payload = {"checked": now, "containers": containers}
    tmp = OUT.with_suffix(".next")
    tmp.write_text(json.dumps(payload, separators=(",", ":")))
    os.chmod(tmp, 0o644)
    tmp.replace(OUT)


if __name__ == "__main__":
    main()
