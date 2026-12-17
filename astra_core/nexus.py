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
from .audio_endpoints import terminal_online
from .infrastructure import classify_infrastructure

WEB = Path(__file__).with_name("nexus_web")
HEADERS = {
    "Cache-Control": "no-store",
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; connect-src 'self'; img-src 'self'; media-src 'self' blob:; frame-src http://127.0.0.1:8767; base-uri 'none'; frame-ancestors 'none'; form-action 'none'",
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


def release_summary():
    root = Path("/opt/astra")
    releases_dir = root / "releases"
    if not releases_dir.is_dir():
        return None
    active = None
    current_link = root / "current"
    try:
        if current_link.is_symlink():
            active = current_link.resolve().name
    except OSError:
        active = None
    try:
        entries = sorted(
            [p.name for p in releases_dir.iterdir() if p.is_dir()],
            reverse=True,
        )[:12]
    except OSError:
        entries = []
    return {"active": active, "retained": entries, "count": len(entries)}


def install_nexus(app, terminals, router, config, version, synthesis_gate, ready_check, lighting=None, admin=None, infrastructure=None):
    discovery = HomeDiscovery(lighting)
    started = time.monotonic()
    last_sample = 0
    last_history_sample = 0
    cpu = None
    sample = {}
    telemetry_history = deque(maxlen=2016)
    state = None
    events = deque(maxlen=64)
    index = 0

    def opened(request):
        return allowed(request)

    asset_version = str(int(time.time()))

    @app.get("/nexus", include_in_schema=False)
    @app.get("/nexus/{asset}", include_in_schema=False)
    async def static(request: Request, asset: str = "index.html"):
        if not opened(request) or asset not in {
            "index.html", "nexus.js", "nexus_admin_views.js", "nexus_actions.js",
            "nexus_home.js", "nexus_direct.js", "nexus_platform.js", "nexus_ops.js", "nexus_infra.js",
            "nexus_knowledge.js", "nexus_exec.js", "nexus_life.js", "nexus_ioc.js", "nexus_reliability.js",
            "nexus_junior.js", "nexus_challenges.js", "nexus.css", "Rajdhani.ttf",
        }:
            return Response(status_code=404)
        if asset == "index.html":
            html = (WEB / "index.html").read_text(encoding="utf-8")
            html = html.replace(".css\"", f".css?v={asset_version}\"").replace(".js\"", f".js?v={asset_version}\"")
            return Response(html, media_type="text/html; charset=utf-8", headers=HEADERS)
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
        nonlocal cpu, sample, last_sample, last_history_sample, state, index
        if not opened(request):
            return Response(status_code=404)
        current = (await asyncio.to_thread(admin.settings))[1] if admin else None
        active_voice = (current and current.voice) or config.shared_voice or config.default_voice
        now = time.monotonic()
        stamp = datetime.now(timezone.utc).isoformat()
        if now - last_sample >= 2:
            sample, cpu = telemetry(cpu)
            last_sample = now
            if now - last_history_sample >= 60 or not telemetry_history:
                ram = sample.get("ram")
                disk = sample.get("disk")
                telemetry_history.append({
                    "at": time.time(),
                    "cpu": sample.get("cpu"),
                    "ram_pct": round(100 * ram[0] / ram[1], 1) if ram and ram[1] else None,
                    "disk_pct": round(100 * disk[0] / disk[1], 1) if disk and disk[1] else None,
                })
                last_history_sample = now
        ready = await ready_check()
        local = router.local.diagnostics() if hasattr(router.local, "diagnostics") else {}
        node = local.get("active_node")
        rows = [{"id": str(tid), "name": terminal.name, "profile": terminal.profile, "seen": seen.isoformat(),
                 "online": terminal_online(seen, datetime.now(timezone.utc))}
                for tid, (terminal, seen) in terminals.items()]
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
        cutoff = time.time() - 604800
        infra_rows = infrastructure.snapshot() if infrastructure else []
        return JSONResponse({"time": stamp, "timezone": config.household_timezone, "ready": ready,
                             "version": version, "uptime": int(now - started), "health": health,
                             "telemetry": sample, "telemetry_history": list(telemetry_history),
                             "activity": activity, "terminals": rows,
                             "intelligence": {"node": node, "model": router.config.ollama_model,
                                              "fallback": bool(router.config.ollama_fallback_enabled),
                                              "primary_available": local.get("primary_available"),
                                              "fallback_available": local.get("fallback_available"),
                                              "provider_failure": local.get("last_failure"),
                                              "recognition": "Whisper",
                                              "engine": config.tts_engine, "voice": active_voice,
                                              "speed": config.shared_speed if config.shared_voice else None},
                             "infrastructure": infra_rows,
                             "infrastructure_incidents": classify_infrastructure(infra_rows) if infra_rows else [],
                             "incident_summary": (
                                 app.state.incidents.list_incidents()["summary"]
                                 if hasattr(app.state, "incidents") else None
                             ),
                             "releases": release_summary(),
                             "performance": [row for row in reversed(getattr(app.state, "performance", ()))
                                             if row["at"] >= cutoff],
                             "music": app.state.music_diagnostics() if hasattr(app.state, "music_diagnostics") else {},
                             "events": list(events)}, headers=HEADERS)
