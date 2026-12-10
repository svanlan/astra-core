"""Universal Capability Registry, Ecosystem Command Center & Global Search for NEXUS."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse

from .nexus_logs import list_log_sources, query_logs
from .nexus_plex import PlexMonitor

# Authoritative Ecosystem Service Registry (Hosts: ASTRA-CORE, ASTRA-2, FILES)
SERVICE_CATALOG: list[dict[str, Any]] = [
    {
        "id": "astra-core", "name": "ASTRA Core & NEXUS", "category": "ASTRA", "host": "ASTRA-CORE", "host_ip": "192.168.68.85",
        "type": "systemd", "port": 8765, "dependencies": ["ollama-gpu", "home-assistant", "plex"],
        "log_source": "astra-core", "recovery_procedures": ["core-service", "core-readiness"], "backup_covered": True,
        "coverage": {"discovery": "full", "live_monitoring": "full", "historical": "full", "configuration": "full", "control": "partial", "logs": "full", "diagnostics": "full", "recovery": "full", "security": "full", "backup": "full", "updates": "partial", "verification": "full"},
        "limitations": ["In-place release deployment is executed via SSH release swap rather than self-modifying from the web UI."],
    },
    {
        "id": "plex", "name": "Plex Media Server", "category": "Media & Entertainment", "host": "ASTRA-CORE", "host_ip": "192.168.68.85",
        "type": "systemd", "port": 32400, "dependencies": ["files-host"],
        "log_source": "plex", "recovery_procedures": ["plex"], "backup_covered": True,
        "coverage": {"discovery": "full", "live_monitoring": "full", "historical": "full", "configuration": "partial", "control": "full", "logs": "full", "diagnostics": "full", "recovery": "full", "security": "full", "backup": "full", "updates": "partial", "verification": "full"},
        "limitations": ["Inviting/removing Plex.tv Home/Friend sharing requires Plex.tv cloud OAuth rather than local X-Plex-Token."],
    },
    {
        "id": "home-assistant", "name": "Home Assistant", "category": "Home Assistant", "host": "ASTRA-CORE", "host_ip": "192.168.68.85",
        "type": "docker", "port": 8123, "dependencies": ["mosquitto", "matter-server", "govee2mqtt"],
        "log_source": "home-assistant", "recovery_procedures": ["home-assistant"], "backup_covered": True,
        "coverage": {"discovery": "full", "live_monitoring": "full", "historical": "partial", "configuration": "partial", "control": "full", "logs": "full", "diagnostics": "full", "recovery": "full", "security": "full", "backup": "full", "updates": "partial", "verification": "full"},
        "limitations": ["YAML/UI automation editing and HA Core container upgrades are managed in Home Assistant / Watchtower."],
    },
    {
        "id": "matter-server", "name": "Matter Server", "category": "Home Assistant", "host": "ASTRA-CORE", "host_ip": "192.168.68.85",
        "type": "docker", "port": 5580, "dependencies": [],
        "log_source": "matter-server", "recovery_procedures": ["matter-server"], "backup_covered": True,
        "coverage": {"discovery": "full", "live_monitoring": "full", "historical": "missing", "configuration": "partial", "control": "partial", "logs": "full", "diagnostics": "partial", "recovery": "full", "security": "full", "backup": "full", "updates": "partial", "verification": "full"},
        "limitations": ["Matter commissioning uses WebSocket/Home Assistant UI rather than a standalone REST admin API."],
    },
    {
        "id": "mosquitto", "name": "Mosquitto MQTT", "category": "Home Assistant", "host": "ASTRA-CORE", "host_ip": "192.168.68.85",
        "type": "docker", "port": 1883, "dependencies": [],
        "log_source": "mosquitto", "recovery_procedures": ["mosquitto"], "backup_covered": True,
        "coverage": {"discovery": "full", "live_monitoring": "full", "historical": "missing", "configuration": "partial", "control": "partial", "logs": "full", "diagnostics": "partial", "recovery": "full", "security": "full", "backup": "full", "updates": "partial", "verification": "full"},
        "limitations": ["Mosquitto has no HTTP admin API; control covers Docker lifecycle, inspect, and live broker logs."],
    },
    {
        "id": "govee2mqtt", "name": "Govee2MQTT", "category": "Home Assistant", "host": "ASTRA-CORE", "host_ip": "192.168.68.85",
        "type": "docker", "port": 8056, "dependencies": ["mosquitto"],
        "log_source": "govee2mqtt", "recovery_procedures": ["govee2mqtt"], "backup_covered": True,
        "coverage": {"discovery": "full", "live_monitoring": "full", "historical": "missing", "configuration": "partial", "control": "partial", "logs": "full", "diagnostics": "partial", "recovery": "full", "security": "full", "backup": "full", "updates": "partial", "verification": "full"},
        "limitations": ["Device commands flow through Home Assistant MQTT entities; Govee2MQTT has no REST admin API."],
    },
    {
        "id": "maintainerr", "name": "Maintainerr", "category": "Media & Entertainment", "host": "ASTRA-CORE", "host_ip": "192.168.68.85",
        "type": "docker", "port": 6246, "dependencies": ["plex", "sonarr", "radarr"],
        "log_source": "maintainerr", "recovery_procedures": ["maintainerr"], "backup_covered": True,
        "coverage": {"discovery": "full", "live_monitoring": "full", "historical": "missing", "configuration": "partial", "control": "full", "logs": "full", "diagnostics": "full", "recovery": "full", "security": "full", "backup": "full", "updates": "partial", "verification": "full"},
        "limitations": ["Creating or editing rule condition trees is done in Maintainerr's native web UI; NEXUS inspects rules/collections and triggers rule execution."],
    },
    {
        "id": "flaresolverr", "name": "FlareSolverr", "category": "Media & Entertainment", "host": "ASTRA-CORE", "host_ip": "192.168.68.85",
        "type": "docker", "port": 8191, "dependencies": ["adguard-dns"],
        "log_source": "flaresolverr", "recovery_procedures": ["flaresolverr"], "backup_covered": True,
        "coverage": {"discovery": "full", "live_monitoring": "full", "historical": "missing", "configuration": "partial", "control": "full", "logs": "full", "diagnostics": "full", "recovery": "full", "security": "full", "backup": "full", "updates": "partial", "verification": "full"},
        "limitations": ["Stateless proxy solver; no persistent user configuration or historical DB."],
    },
    {
        "id": "adguard-dns", "name": "AdGuard Home (Redundant Pair)", "category": "Network & DNS", "host": "FILES + ASTRA-CORE", "host_ip": "192.168.68.83 / .85",
        "type": "docker", "port": 53, "dependencies": [],
        "log_source": "adguard-primary", "recovery_procedures": ["adguard-secondary", "adguard-primary"], "backup_covered": True,
        "coverage": {"discovery": "full", "live_monitoring": "full", "historical": "full", "configuration": "partial", "control": "full", "logs": "full", "diagnostics": "full", "recovery": "partial", "security": "full", "backup": "full", "updates": "partial", "verification": "full"},
        "limitations": ["Simultaneous dual-DNS restart and autonomous DNS restart are intentionally blocked to protect household DNS resolution."],
    },
    {
        "id": "sonarr", "name": "Sonarr", "category": "Media & Entertainment", "host": "FILES", "host_ip": "192.168.68.83",
        "type": "docker", "port": 8989, "dependencies": ["prowlarr", "qbittorrent", "adguard-dns"],
        "log_source": "sonarr", "recovery_procedures": ["sonarr"], "backup_covered": True,
        "coverage": {"discovery": "full", "live_monitoring": "full", "historical": "partial", "configuration": "partial", "control": "full", "logs": "full", "diagnostics": "full", "recovery": "full", "security": "full", "backup": "partial", "updates": "partial", "verification": "full"},
        "limitations": ["Native /system/backup covers Sonarr config/DB; container image upgrades and /volume1/docker appdata snapshots are managed on FILES."],
    },
    {
        "id": "radarr", "name": "Radarr", "category": "Media & Entertainment", "host": "FILES", "host_ip": "192.168.68.83",
        "type": "docker", "port": 7878, "dependencies": ["prowlarr", "qbittorrent", "adguard-dns"],
        "log_source": "radarr", "recovery_procedures": ["radarr"], "backup_covered": True,
        "coverage": {"discovery": "full", "live_monitoring": "full", "historical": "partial", "configuration": "partial", "control": "full", "logs": "full", "diagnostics": "full", "recovery": "full", "security": "full", "backup": "partial", "updates": "partial", "verification": "full"},
        "limitations": ["Native /system/backup covers Radarr config/DB; container image upgrades and /volume1/docker appdata snapshots are managed on FILES."],
    },
    {
        "id": "lidarr", "name": "Lidarr", "category": "Media & Entertainment", "host": "FILES", "host_ip": "192.168.68.83",
        "type": "docker", "port": 8686, "dependencies": ["prowlarr", "qbittorrent"],
        "log_source": "lidarr", "recovery_procedures": ["lidarr"], "backup_covered": True,
        "coverage": {"discovery": "full", "live_monitoring": "full", "historical": "partial", "configuration": "partial", "control": "full", "logs": "full", "diagnostics": "full", "recovery": "full", "security": "full", "backup": "partial", "updates": "partial", "verification": "full"},
        "limitations": ["Live Lidarr API calls require storing the Lidarr API key in Credential Vault (service='lidarr'); container logs & lifecycle work via FILES broker regardless."],
    },
    {
        "id": "prowlarr", "name": "Prowlarr", "category": "Media & Entertainment", "host": "FILES", "host_ip": "192.168.68.83",
        "type": "docker", "port": 9696, "dependencies": ["flaresolverr", "adguard-dns"],
        "log_source": "prowlarr", "recovery_procedures": ["prowlarr"], "backup_covered": True,
        "coverage": {"discovery": "full", "live_monitoring": "full", "historical": "partial", "configuration": "partial", "control": "full", "logs": "full", "diagnostics": "full", "recovery": "full", "security": "full", "backup": "partial", "updates": "partial", "verification": "full"},
        "limitations": ["Native /system/backup covers Prowlarr config/DB; container image upgrades are managed on FILES."],
    },
    {
        "id": "qbittorrent", "name": "qBittorrent", "category": "Transfers & VPN", "host": "FILES", "host_ip": "192.168.68.83",
        "type": "docker", "port": 8080, "dependencies": ["gluetun"],
        "log_source": "qbittorrent", "recovery_procedures": ["qbittorrent"], "backup_covered": False,
        "coverage": {"discovery": "full", "live_monitoring": "full", "historical": "partial", "configuration": "partial", "control": "full", "logs": "full", "diagnostics": "full", "recovery": "full", "security": "full", "backup": "missing", "updates": "partial", "verification": "full"},
        "limitations": ["qBittorrent has no backup API and FILES /volume1/docker/qbittorrent is outside ASTRA-CORE's encrypted backup scope (managed via Synology DSM)."],
    },
    {
        "id": "gluetun", "name": "Gluetun (PIA VPN)", "category": "Transfers & VPN", "host": "FILES", "host_ip": "192.168.68.83",
        "type": "docker", "port": 8000, "dependencies": ["adguard-dns"],
        "log_source": "gluetun", "recovery_procedures": ["gluetun"], "backup_covered": False,
        "coverage": {"discovery": "full", "live_monitoring": "full", "historical": "partial", "configuration": "partial", "control": "partial", "logs": "full", "diagnostics": "full", "recovery": "partial", "security": "full", "backup": "missing", "updates": "partial", "verification": "full"},
        "limitations": ["Autonomous restart is intentionally disabled to protect VPN tunnel isolation; manual broker restart requires operator confirmation."],
    },
    {
        "id": "music-assistant", "name": "Music Assistant", "category": "Media & Entertainment", "host": "FILES", "host_ip": "192.168.68.83",
        "type": "docker", "port": 8095, "dependencies": ["adguard-dns"],
        "log_source": "music-assistant", "recovery_procedures": ["music-assistant"], "backup_covered": False,
        "coverage": {"discovery": "full", "live_monitoring": "full", "historical": "partial", "configuration": "partial", "control": "partial", "logs": "full", "diagnostics": "full", "recovery": "full", "security": "full", "backup": "missing", "updates": "partial", "verification": "full"},
        "limitations": ["Library/provider settings are managed in Music Assistant's native UI; /volume1/docker appdata is managed by Synology DSM."],
    },
    {
        "id": "mobile-api", "name": "ASTRA Mobile & Push", "category": "ASTRA", "host": "FILES", "host_ip": "192.168.68.83",
        "type": "docker", "port": 8443, "dependencies": ["astra-core"],
        "log_source": "mobile-api", "recovery_procedures": ["mobile-api"], "backup_covered": False,
        "coverage": {"discovery": "full", "live_monitoring": "full", "historical": "partial", "configuration": "partial", "control": "partial", "logs": "full", "diagnostics": "full", "recovery": "full", "security": "full", "backup": "missing", "updates": "partial", "verification": "full"},
        "limitations": ["Appdata lives on FILES /volume1/docker/astra-mobile outside ASTRA-CORE's encrypted backup archive."],
    },
    {
        "id": "files-host", "name": "FILES (Synology DS923+)", "category": "Infrastructure", "host": "FILES", "host_ip": "192.168.68.83",
        "type": "nas", "port": 5001, "dependencies": [],
        "log_source": "incidents", "recovery_procedures": [], "backup_covered": True,
        "coverage": {"discovery": "full", "live_monitoring": "full", "historical": "partial", "configuration": "partial", "control": "partial", "logs": "partial", "diagnostics": "full", "recovery": "partial", "security": "full", "backup": "full", "updates": "partial", "verification": "full"},
        "limitations": ["DSM OS updates, storage pool edits, and DSM system logs are intentionally read-only/excluded from the scoped FILES broker."],
    },
    {
        "id": "ollama-gpu", "name": "Ollama GPU (GTX 1060)", "category": "ASTRA", "host": "ASTRA-2", "host_ip": "192.168.68.81",
        "type": "systemd", "port": 11434, "dependencies": [],
        "log_source": "ollama-gpu", "recovery_procedures": ["ollama-gpu"], "backup_covered": True,
        "coverage": {"discovery": "full", "live_monitoring": "full", "historical": "full", "configuration": "partial", "control": "partial", "logs": "full", "diagnostics": "full", "recovery": "full", "security": "full", "backup": "full", "updates": "partial", "verification": "full"},
        "limitations": ["Model pulls/upgrades are executed via Ollama CLI on ASTRA-2; service restart and journal logs run via scoped broker."],
    },
    {
        "id": "encrypted-backup", "name": "Encrypted NAS Backup", "category": "Backup & Recovery", "host": "ASTRA-CORE -> FILES", "host_ip": "192.168.68.85",
        "type": "systemd", "port": 0, "dependencies": ["files-host"],
        "log_source": "astra-nas-backup", "recovery_procedures": ["encrypted-backup"], "backup_covered": True,
        "coverage": {"discovery": "full", "live_monitoring": "full", "historical": "full", "configuration": "partial", "control": "full", "logs": "full", "diagnostics": "full", "recovery": "full", "security": "full", "backup": "full", "updates": "partial", "verification": "full"},
        "limitations": ["Backs up ASTRA-CORE state/databases with age encryption & SHA-256 verification; remote Synology /volume1/docker appdata is excluded by host boundary."],
    },
]


def install_nexus_platform(
    app,
    store,
    router,
    headers,
    ApiError,
    check_origin,
    require_admin,
    lighting,
    terminals,
    infrastructure,
    plex_transport=None,
):
    """Install Universal Capability Registry, Command Center, Plex Analytics, Log Explorer & Global Search."""
    plex_monitor = PlexMonitor(router.config.db.with_name("plex-history.sqlite3"), transport=plex_transport)
    app.state.plex_monitor = plex_monitor

    def response(data, status_code=200):
        return JSONResponse(data, status_code=status_code, headers=headers)

    def _infra_map() -> dict[str, dict[str, Any]]:
        rows = infrastructure.snapshot() if infrastructure else []
        return {str(r.get("id")): r for r in rows if isinstance(r, dict)}

    def _enriched_registry() -> list[dict[str, Any]]:
        imap = _infra_map()
        open_incs = []
        if hasattr(app.state, "incidents"):
            try:
                open_incs = app.state.incidents.list_incidents(limit=100).get("incidents", [])
            except Exception:
                open_incs = []
        inc_by_comp: dict[str, list[dict[str, Any]]] = {}
        for inc in open_incs:
            if inc.get("state") != "resolved":
                inc_by_comp.setdefault(str(inc.get("component_id") or ""), []).append(inc)

        out = []
        for entry in SERVICE_CATALOG:
            sid = entry["id"]
            live = imap.get(sid) or {}
            status = live.get("status")
            if not status:
                if sid == "astra-core":
                    status = "operational"
                elif sid == "ollama-gpu":
                    diag = router.local.diagnostics() if hasattr(router.local, "diagnostics") else {}
                    status = "offline" if diag.get("primary_available") is False else "operational"
                else:
                    status = "discovered"
            out.append({
                **entry,
                "status": status,
                "details": live.get("details") or [],
                "checked": live.get("checked"),
                "telemetry": live.get("telemetry") or {},
                "active_incidents": inc_by_comp.get(sid, []),
            })
        return out

    _plex_bg_tasks: dict[str, asyncio.Task[Any]] = {}

    def _trigger_plex_refresh(key: str, coro_factory) -> None:
        existing = _plex_bg_tasks.get(key)
        if existing is not None and not existing.done():
            return

        async def _runner():
            try:
                await coro_factory()
            except Exception:
                pass

        _plex_bg_tasks[key] = asyncio.create_task(_runner())

    # Background Plex session collector (every 30s) + resilient periodic native history sync & cache warmer
    async def _plex_poll_loop():
        await asyncio.sleep(1)
        cycle = 0
        while True:
            try:
                await plex_monitor.fetch_live_sessions()
            except Exception:
                pass
            if cycle == 0 or (cycle % 2 == 0):
                try:
                    await plex_monitor.warm_secondary_caches()
                except Exception:
                    pass
            try:
                if cycle == 0 or not plex_monitor._history_sync_ok or (cycle % 30 == 0):
                    await plex_monitor.sync_server_history(limit=200)
            except Exception:
                pass
            cycle += 1
            await asyncio.sleep(30)

    def ensure_plex_collector() -> bool:
        task = getattr(app.state, "_plex_collector_task", None)
        if task is None or task.done():
            app.state._plex_collector_task = asyncio.create_task(_plex_poll_loop())
            return True
        return False

    app.state.ensure_plex_collector = ensure_plex_collector

    @app.on_event("startup")
    async def _start_plex_collector():
        ensure_plex_collector()

    @app.on_event("shutdown")
    async def _stop_plex_collector():
        task = getattr(app.state, "_plex_collector_task", None)
        if task is not None:
            task.cancel()

    # Register Plex library scan action in M1 ActionRegistry
    if hasattr(app.state, "nexus_actions"):
        from pydantic import BaseModel, ConfigDict, Field
        from .nexus_actions import ActionSpec

        class PlexScanParams(BaseModel):
            model_config = ConfigDict(extra="forbid")
            section_key: str = Field(pattern=r"^[0-9]{1,8}$")
            force: bool = False

        class PlexTerminateParams(BaseModel):
            model_config = ConfigDict(extra="forbid")
            session_id: str = Field(min_length=1, max_length=128)
            reason: str = Field(default="Terminated by NEXUS administrator", max_length=200)

        async def _handle_plex_scan(params, target, request):
            return await plex_monitor.scan_library(params["section_key"], force=bool(params.get("force", False)))

        async def _handle_plex_terminate(params, target, request):
            return await plex_monitor.terminate_session(params["session_id"], reason=params.get("reason") or "Terminated by NEXUS administrator")

        app.state.nexus_actions.register(ActionSpec(
            "plex.library.scan", "media", "routine", False, 15.0,
            "Trigger a Plex library section refresh/scan (optional force metadata refresh)", PlexScanParams, _handle_plex_scan,
        ))
        app.state.nexus_actions.register(ActionSpec(
            "plex.session.terminate", "media", "sensitive", True, 15.0,
            "Terminate an active Plex playback stream with an operator message", PlexTerminateParams, _handle_plex_terminate,
        ))

    # --- 1. Universal Capability Registry & Service Detail ---
    @app.get("/nexus-api/registry", include_in_schema=False)
    async def get_registry(request: Request):
        check_origin(request)
        items = _enriched_registry()
        return response({
            "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "count": len(items),
            "services": items,
        })

    @app.get("/nexus-api/service/{service_id}", include_in_schema=False)
    async def get_service_detail(request: Request, service_id: str):
        check_origin(request)
        items = {s["id"]: s for s in _enriched_registry()}
        svc = items.get(service_id)
        if svc is None:
            raise ApiError(404, "unknown_service", f"Service '{service_id}' is not in the capability registry.")
        deps = [
            {"id": d, "name": items[d]["name"], "status": items[d]["status"], "host": items[d]["host"]}
            for d in svc.get("dependencies", []) if d in items
        ]
        dependents = [
            {"id": other["id"], "name": other["name"], "status": other["status"], "host": other["host"]}
            for other in items.values() if service_id in other.get("dependencies", [])
        ]
        return response({
            "service": svc,
            "dependencies": deps,
            "dependents": dependents,
            "log_source": svc.get("log_source"),
            "recovery_procedures": svc.get("recovery_procedures") or [],
        })

    # --- 2. Ecosystem Command Center (Live Operations) ---
    @app.get("/nexus-api/command-center", include_in_schema=False)
    async def get_command_center(request: Request):
        check_origin(request)
        registry = _enriched_registry()
        plex_live = plex_monitor.get_cached_live_sessions()
        if plex_live.get("status") == "initializing":
            _trigger_plex_refresh("live", plex_monitor.fetch_live_sessions)
        home_data = await app.state.home_entities.overview() if hasattr(app.state, "home_entities") else {}
        audit_items = await asyncio.to_thread(app.state.nexus_audit.query_audit, limit=12) if hasattr(app.state, "nexus_audit") else []

        # Build actionable Requires Attention list
        attention = []
        for s in registry:
            if s["status"] in {"degraded", "offline"} or s["active_incidents"]:
                first_inc = s["active_incidents"][0] if s["active_incidents"] else {}
                attention.append({
                    "service_id": s["id"],
                    "name": s["name"],
                    "host": s["host"],
                    "severity": "critical" if s["status"] == "offline" else "warning",
                    "status": s["status"],
                    "error": "; ".join(s.get("details") or []) or first_inc.get("summary") or f"{s['name']} is {s['status']}",
                    "first_observed": first_inc.get("first_observed_at") or s.get("checked"),
                    "log_source": s.get("log_source"),
                    "recovery_procedures": s.get("recovery_procedures") or [],
                    "dependencies": s.get("dependencies") or [],
                })

        # Compact active household lights list (real light names, not generic counts)
        active_lights = []
        active_climate = []
        for rm in home_data.get("rooms", []):
            for lt in rm.get("lights", []):
                if lt.get("state") == "on":
                    active_lights.append({
                        "entity_id": lt["entity_id"], "name": lt["name"],
                        "room": rm["name"], "brightness": lt.get("brightness_percent"),
                    })
            for cl in rm.get("climate", []):
                active_climate.append({
                    "entity_id": cl["entity_id"], "name": cl["name"], "room": rm["name"],
                    "state": cl.get("state"), "current_temp": cl.get("current_temperature"),
                    "target_temp": cl.get("temperature"), "unit": cl.get("unit", "°F"),
                })

        # Compact ASTRA summary
        term_list = [
            {"name": t.name, "profile": t.profile, "online": (datetime.now(timezone.utc) - seen).total_seconds() < 45}
            for _, (t, seen) in terminals.items()
        ]
        local_diag = router.local.diagnostics() if hasattr(router.local, "diagnostics") else {}
        imap = _infra_map()
        dns_tel = (imap.get("adguard-dns") or {}).get("telemetry") or {}
        qbit_row = imap.get("qbittorrent") or {}
        gluetun_row = imap.get("gluetun") or {}

        return response({
            "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "requires_attention": attention,
            "plex": plex_live,
            "household": {
                "status": home_data.get("status", "unknown"),
                "summary": home_data.get("summary") or {},
                "active_lights": active_lights[:16],
                "climate": active_climate,
                "unavailable_count": len(home_data.get("unavailable_devices") or []),
            },
            "transfers_vpn": {
                "qbittorrent_status": qbit_row.get("status", "unknown"),
                "qbittorrent_details": qbit_row.get("details") or [],
                "gluetun_status": gluetun_row.get("status", "unknown"),
                "gluetun_details": gluetun_row.get("details") or [],
            },
            "dns": {
                "redundancy": dns_tel.get("redundancy", "unknown"),
                "blocked_pct": (dns_tel.get("combined") or {}).get("blocked_pct"),
                "total_queries": (dns_tel.get("combined") or {}).get("total_queries"),
                "sync_ok": (dns_tel.get("sync") or {}).get("ok"),
            },
            "astra_summary": {
                "terminals": term_list,
                "model": router.config.ollama_model,
                "active_node": local_diag.get("active_node"),
                "primary_available": local_diag.get("primary_available"),
            },
            "timeline": audit_items,
            "service_counts": {
                "total": len(registry),
                "operational": sum(1 for s in registry if s["status"] == "operational"),
                "degraded": sum(1 for s in registry if s["status"] == "degraded"),
                "offline": sum(1 for s in registry if s["status"] == "offline"),
            },
        })

    # --- 3. Full Home Assistant Entity Explorer & Inspector ---
    @app.get("/nexus-api/home/entities", include_in_schema=False)
    async def list_ha_entities(request: Request, q: str = "", domain: str = "", status: str = "", limit: int = 250):
        check_origin(request)
        if lighting is None or lighting.client is None:
            return response({"status": "disabled", "count": 0, "entities": [], "domains": []})
        try:
            raw_states = await lighting.client.states()
        except Exception as exc:
            return response({"status": "error", "error": str(exc)[:180], "count": 0, "entities": [], "domains": []})
        reg_areas, ent_area = {}, {}
        try:
            reg = await lighting.registry()
            if isinstance(reg, dict):
                reg_areas = dict(reg.get("areas") or {})
                ent_area = dict(reg.get("entities") or {})
        except Exception:
            pass
        domains_set = set()
        ql = q.strip().lower()
        out = []
        for st in raw_states:
            if not isinstance(st, dict):
                continue
            eid = str(st.get("entity_id") or "")
            if "." not in eid:
                continue
            dom = eid.split(".", 1)[0]
            domains_set.add(dom)
            attrs = st.get("attributes") or {}
            name = str(attrs.get("friendly_name") or eid)
            val = str(st.get("state") or "unknown")
            avail = val not in {"unavailable", "unknown"}
            aid = ent_area.get(eid) or ""
            aname = reg_areas.get(aid) or ""
            if domain and dom != domain:
                continue
            if status == "unavailable" and avail:
                continue
            if status == "active" and val not in {"on", "playing", "heating", "cooling", "open", "unlocked", "home"}:
                continue
            if ql and ql not in f"{eid} {name} {dom} {aname} {val}".lower():
                continue
            out.append({
                "entity_id": eid,
                "name": name,
                "domain": dom,
                "state": val,
                "available": avail,
                "area_id": aid,
                "area_name": aname,
                "entity_category": attrs.get("entity_category") or "",
                "last_changed": st.get("last_changed"),
                "last_updated": st.get("last_updated"),
                "attributes": attrs,
            })
        out.sort(key=lambda x: (x["domain"], x["name"].casefold()))
        lim = max(10, min(int(limit), 500))
        return response({
            "status": "connected",
            "total": len(out),
            "count": min(len(out), lim),
            "domains": sorted(domains_set),
            "entities": out[:lim],
        })

    # --- 4. Plex Monitoring, Analytics & Remote Access ---
    @app.get("/nexus-api/plex/sessions", include_in_schema=False)
    async def plex_sessions(request: Request):
        check_origin(request)
        cached = plex_monitor.get_cached_live_sessions()
        if cached.get("status") == "initializing":
            _trigger_plex_refresh("live", plex_monitor.fetch_live_sessions)
        return response(cached)

    @app.get("/nexus-api/plex/analytics", include_in_schema=False)
    async def plex_analytics(request: Request, range: str = "30d", user: str = ""):
        check_origin(request)
        data = await asyncio.to_thread(plex_monitor.analytics, range, user[:80])
        return response(data)

    @app.get("/nexus-api/plex/user-history", include_in_schema=False)
    async def plex_user_history(request: Request, user: str = "", range: str = "all", limit: int = 120):
        check_origin(request)
        if not user.strip():
            raise ApiError(422, "missing_user", "Provide a Plex username.")
        data = await asyncio.to_thread(plex_monitor.user_history, user.strip()[:80], range, limit)
        return response(data)

    @app.post("/nexus-api/plex/sync-history", include_in_schema=False)
    async def plex_sync_history(request: Request):
        check_origin(request)
        return response(await plex_monitor.sync_server_history(limit=250))

    @app.get("/nexus-api/plex/remote-access", include_in_schema=False)
    async def plex_remote(request: Request):
        check_origin(request)
        cached, stale = plex_monitor.get_cached_section("remote_access", max_age_sec=120)
        if cached is not None:
            if stale:
                _trigger_plex_refresh("remote_access", plex_monitor.remote_access_diagnostics)
            return response(cached)
        return response(await plex_monitor.remote_access_diagnostics())

    @app.get("/nexus-api/plex/libraries", include_in_schema=False)
    async def plex_libs(request: Request):
        check_origin(request)
        cached, stale = plex_monitor.get_cached_section("libraries", max_age_sec=120)
        if cached is not None:
            if stale:
                _trigger_plex_refresh("libraries", plex_monitor.libraries)
            return response(cached)
        return response(await plex_monitor.libraries())

    @app.get("/nexus-api/plex/users", include_in_schema=False)
    async def plex_users(request: Request):
        check_origin(request)
        cached, stale = plex_monitor.get_cached_section("users", max_age_sec=120)
        if cached is not None:
            if stale:
                _trigger_plex_refresh("users", plex_monitor.users)
            return response(cached)
        return response(await plex_monitor.users())

    @app.get("/nexus-api/plex/transcode-diagnostics", include_in_schema=False)
    async def plex_transcode_diag(request: Request):
        check_origin(request)
        cached, stale = plex_monitor.get_cached_section("transcode_diagnostics", max_age_sec=120)
        if cached is not None:
            if stale:
                _trigger_plex_refresh("transcode_diagnostics", plex_monitor.transcode_diagnostics)
            return response(cached)
        return response(await plex_monitor.transcode_diagnostics())

    # --- 5. Unified Secret-Redacted Log Explorer ---
    @app.get("/nexus-api/logs/sources", include_in_schema=False)
    async def log_sources(request: Request):
        check_origin(request)
        return response({"sources": list_log_sources()})

    @app.get("/nexus-api/logs", include_in_schema=False)
    async def get_logs(request: Request, source: str = "astra-core", lines: int = 150, severity: str = "", q: str = "", page: int = 1, page_size: int = 50):
        check_origin(request)
        data = await query_logs(
            source,
            lines=lines,
            severity=severity,
            q=q[:120],
            page=page,
            page_size=page_size,
            audit_store=getattr(app.state, "nexus_audit", None),
            incidents_mgr=getattr(app.state, "incidents", None),
            media_manager=getattr(app.state, "media_manager", None),
            broker_runner=getattr(app.state, "broker_runner", None),
        )
        return response(data)

    # --- 6. Global Search (Command Palette ⌘K) ---
    @app.get("/nexus-api/search", include_in_schema=False)
    async def global_search(request: Request, q: str = ""):
        check_origin(request)
        term = q.strip().lower()
        results: list[dict[str, Any]] = []
        # Search services
        for s in _enriched_registry():
            if not term or term in f"{s['id']} {s['name']} {s['host']} {s['category']}".lower():
                results.append({
                    "kind": "service",
                    "id": s["id"],
                    "label": s["name"],
                    "hint": f"{s['host']} · {s['status']}",
                    "view": "service-detail",
                    "param": s["id"],
                })
        # Search registered actions
        if hasattr(app.state, "nexus_actions"):
            for act in app.state.nexus_actions.describe():
                if not term or term in f"{act['name']} {act['description']} {act['category']}".lower():
                    results.append({
                        "kind": "action",
                        "id": act["name"],
                        "label": act["name"],
                        "hint": f"{act['risk_tier']} · {act['description']}",
                        "view": "home-command" if act["category"] == "home" else "astra-hub",
                    })
        # Search Home Assistant entities (lightweight cached overview)
        if term and hasattr(app.state, "home_entities"):
            try:
                ov = await app.state.home_entities.overview()
                for rm in ov.get("rooms", []):
                    for group in ("lights", "switches", "climate", "fans"):
                        for dev in rm.get(group, []):
                            if term in f"{dev['entity_id']} {dev['name']} {rm['name']}".lower():
                                results.append({
                                    "kind": "entity",
                                    "id": dev["entity_id"],
                                    "label": dev["name"],
                                    "hint": f"{rm['name']} · {dev['domain']} ({dev['state']})",
                                    "view": "ha-entities",
                                    "param": dev["entity_id"],
                                })
            except Exception:
                pass
        # Search Knowledge Center entries ONLY when admin session is unlocked
        if term and hasattr(app.state, "knowledge_store"):
            try:
                from .nexus_admin import terminal_unlocked
                if await terminal_unlocked(request):
                    for ke in await asyncio.to_thread(app.state.knowledge_store.list_entries, q=term[:80]):
                        results.append({
                            "kind": "knowledge",
                            "id": ke["id"],
                            "label": ke["title"],
                            "hint": f"{ke['category']} · {ke['entry_type']}",
                            "view": "knowledge-center",
                            "param": ke["id"],
                        })
            except Exception:
                pass
        return response({"query": q, "results": results[:30]})
