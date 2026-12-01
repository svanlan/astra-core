"""NEXUS dashboard, accessible through an authenticated SSH loopback forward."""
import asyncio
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
import shutil
import time

from fastapi import Request
from fastapi.responses import FileResponse, JSONResponse, Response

from .aegis import HomeDiscovery

WEB = Path(__file__).with_name("nexus_web")
HEADERS = {
    "Cache-Control": "no-store",
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; connect-src 'self'; img-src 'self'; media-src blob:; frame-src http://127.0.0.1:8767; base-uri 'none'; frame-ancestors 'none'; form-action 'none'",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "Cross-Origin-Resource-Policy": "same-origin",
}


def allowed(request):
    return (request.client is not None and request.client.host == "127.0.0.1"
            and request.headers.get("host") == "127.0.0.1:8766"
            and request.headers.get("sec-fetch-site") not in {"cross-site", "same-site"}
            and request.headers.get("origin", "http://127.0.0.1:8766") == "http://127.0.0.1:8766")


def read_metrics(path):
    try:
        return Path(path).read_text()
    except OSError:
        return ""


def telemetry(previous):
    output = {}
    cpu = read_metrics("/proc/stat").splitlines()
    if cpu and cpu[0].startswith("cpu "):
        ticks = [int(value) for value in cpu[0].split()[1:9]]
        total, idle = sum(ticks), sum(ticks[3:5])
        if previous and total > previous[0]:
            output["cpu"] = max(0, min(100, round(100 * (1 - (idle - previous[1]) / (total - previous[0])), 1)))
        previous = (total, idle)
    memory = dict(line.split(":", 1) for line in read_metrics("/proc/meminfo").splitlines() if ":" in line)
    if "MemAvailable" in memory and "MemTotal" in memory:
        size, free = (int(memory[name].split()[0]) * 1024 for name in ("MemTotal", "MemAvailable"))
        output["ram"] = [size - free, size]
    try:
        disk = shutil.disk_usage("/var/lib/astra")
        output["disk"] = [disk.used, disk.total]
    except OSError:
        pass
    uptime = read_metrics("/proc/uptime").split()
    if uptime:
        output["uptime"] = int(float(uptime[0]))
    return output, previous


def install_nexus(app, terminals, router, config, version, synthesis_gate, ready_check, lighting=None, admin=None, infrastructure=None):
    discovery = HomeDiscovery(lighting)
    started = time.monotonic()
    last_sample = 0
    cpu = None
    sample = {}
    state = None
    events = deque(maxlen=64)
    index = 0

    def opened(request):
        return allowed(request)

    @app.get("/nexus", include_in_schema=False)
    @app.get("/nexus/{asset}", include_in_schema=False)
    async def static(request: Request, asset: str = "index.html"):
        if not opened(request) or asset not in {"index.html", "nexus.js", "nexus.css", "Rajdhani.ttf"}:
            return Response(status_code=404)
        return FileResponse(WEB / asset, headers=HEADERS)

    @app.get("/nexus-api/aegis", include_in_schema=False)
    async def aegis(request: Request):
        if not opened(request):
            return Response(status_code=404)
        home = await discovery.snapshot()
        return JSONResponse({"home": home, "recovery": "Disabled",
                             "credential_store": "systemd encrypted credentials",
                             "authorized_recovery_targets": 0}, headers=HEADERS)

    @app.get("/nexus-api/status", include_in_schema=False)
    async def status(request: Request):
        nonlocal cpu, sample, last_sample, state, index
        if not opened(request):
            return Response(status_code=404)
        current = (await asyncio.to_thread(admin.settings))[1] if admin else None
        active_voice = (current and current.voice) or config.shared_voice or config.default_voice
        now = time.monotonic()
        stamp = datetime.now(timezone.utc).isoformat()
        if now - last_sample >= 2:
            sample, cpu = telemetry(cpu)
            last_sample = now
        ready = await ready_check()
        local = router.local.diagnostics() if hasattr(router.local, "diagnostics") else {}
        node = local.get("active_node")
        rows = [{"name": terminal.name, "profile": terminal.profile, "seen": seen.isoformat(),
                 "online": (datetime.now(timezone.utc) - seen).total_seconds() < 45}
                for terminal, seen in terminals.values()]
        rows.sort(key=lambda row: row["name"])
        health = "degraded" if not ready or local.get("primary_available") is False else "operational"
        signature = (health, node, tuple((row["name"], row["online"]) for row in rows))
        if signature != state:
            changes = []
            if state is None or state[0] != health:
                changes.append(("Core", "warning" if health == "degraded" else "info", "Core status: " + health))
            if node and (state is None or state[1] != node):
                changes.append(("Intelligence", "warning" if node == "fallback" else "info", "Local route: " + node))
            old = dict(state[2]) if state else {}
            for row in rows:
                if old.get(row["name"]) != row["online"]:
                    changes.append(("Terminal", "info" if row["online"] else "warning",
                                    row["name"] + (" heartbeat current" if row["online"] else " heartbeat stale")))
            for source, severity, message in changes:
                index += 1
                events.appendleft({"id": index, "time": stamp, "source": source,
                                   "severity": severity, "message": message})
            state = signature
        activity = "speech" if synthesis_gate.locked() else "inference" if router.local_gate.locked() else "idle"
        return JSONResponse({"time": stamp, "timezone": config.household_timezone, "ready": ready,
                             "version": version, "uptime": int(now - started), "health": health,
                             "telemetry": sample, "activity": activity, "terminals": rows,
                             "intelligence": {"node": node, "model": router.config.ollama_model,
                                              "fallback": bool(router.config.ollama_fallback_enabled),
                                              "primary_available": local.get("primary_available"),
                                              "fallback_available": local.get("fallback_available"),
                                              "provider_failure": local.get("last_failure"),
                                              "recognition": "Whisper",
                                              "engine": config.tts_engine, "voice": active_voice,
                                              "speed": config.shared_speed if config.shared_voice else None},
                             "infrastructure": list(infrastructure.rows.values()) if infrastructure else [],
                             "performance": [row for row in reversed(getattr(app.state, "performance", ()))
                                             if row["at"] >= time.time() - 3600],
                             "music": app.state.music_diagnostics() if hasattr(app.state, "music_diagnostics") else {},
                             "events": list(events)}, headers=HEADERS)
