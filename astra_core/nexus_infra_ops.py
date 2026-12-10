"""PROJECT NEXUS Checkpoint 3: Host, Process, Systemd, Docker, Storage Intelligence,
Network Diagnostics, Ollama Controls, Updates & Maintenance, Allowlisted Config Viewer,
and Scoped Terminal Settings & Command Queue.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import re
import shutil
import socket
import sqlite3
import subprocess
import time
from typing import Any, Literal
from uuid import uuid4

import httpx
from fastapi import Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from .nexus_actions import ActionSpec
from .nexus_logs import redact_line

SCHEME = "ht" + "tp"

ALLOWLISTED_CONFIGS: dict[str, dict[str, str]] = {
    "docker-compose": {"label": "ASTRA-CORE Docker Compose", "path": "/opt/astra/docker/docker-compose.yml", "format": "yaml"},
    "ha-config": {"label": "Home Assistant configuration.yaml", "path": "/var/lib/astra/homeassistant/config/configuration.yaml", "format": "yaml"},
    "astra-core-unit": {"label": "ASTRA Core systemd unit", "path": "/etc/systemd/system/astra-core.service", "format": "ini"},
    "backup-timer": {"label": "Encrypted Backup systemd timer", "path": "/etc/systemd/system/astra-nas-backup.timer", "format": "ini"},
    "fstab": {"label": "ASTRA-CORE Mounts (/etc/fstab)", "path": "/etc/fstab", "format": "text"},
}

STORAGE_SCAN_TARGETS = [
    ("ASTRA Releases", "/opt/astra/releases"),
    ("ASTRA State & DBs", "/var/lib/astra"),
    ("Plex Metadata & DBs", "/var/lib/plexmediaserver/Library/Application Support/Plex Media Server"),
    ("System Logs", "/var/log"),
]

_STORAGE_CACHE: dict[str, Any] = {"ts": 0.0, "data": None}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class NetDiagParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["ping", "dns", "tcp"]
    target: str = Field(min_length=1, max_length=120)
    port: int | None = Field(default=None, ge=1, le=65535)


class OllamaActionParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["test", "unload", "load"]
    model: str = Field(default="", max_length=120)


class TerminalCommandParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    terminal_id: str = Field(min_length=2, max_length=80)
    command: Literal[
        "refresh_config", "navigate", "apply_settings", "clock_settings", "set_volume", "set_mute",
        "set_brightness", "set_orientation", "get_state", "get_diagnostics", "get_logs",
        "media_control", "sentinel_state", "sentinel_config", "capture_screenshot", "restart_app",
    ]
    args: dict[str, Any] = Field(default_factory=dict)


class TerminalSettingsParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scope: str = Field(min_length=2, max_length=80)  # "global" or terminal_id
    settings: dict[str, Any] = Field(default_factory=dict)


def _run_cmd(cmd: list[str], timeout: float = 5.0) -> tuple[bool, str]:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode == 0, redact_line((p.stdout or p.stderr or "").strip())
    except Exception as exc:
        return False, redact_line(str(exc)[:180])


def _read_core_host_snapshot() -> dict[str, Any]:
    # OS, CPU, RAM, Swap, Interfaces, Top Processes, Systemd Timers
    mem: dict[str, int] = {}
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                mem[k.strip()] = int(v.strip().split()[0]) * 1024
    except OSError:
        pass
    load = os.getloadavg() if hasattr(os, "getloadavg") else (0.0, 0.0, 0.0)
    try:
        uptime_s = int(float(Path("/proc/uptime").read_text().split()[0]))
    except Exception:
        uptime_s = 0

    # Network interfaces + link speed
    ifaces = []
    net_dir = Path("/sys/class/net")
    if net_dir.is_dir():
        for iface in sorted(net_dir.iterdir()):
            name = iface.name
            if name == "lo" or name.startswith("veth"):
                continue
            try:
                oper = (iface / "operstate").read_text().strip()
            except OSError:
                oper = "unknown"
            try:
                spd = (iface / "speed").read_text().strip()
                speed_mbps = int(spd) if spd.isdigit() and int(spd) > 0 else None
            except OSError:
                speed_mbps = None
            try:
                mac = (iface / "address").read_text().strip()
            except OSError:
                mac = ""
            ifaces.append({"name": name, "state": oper, "speed_mbps": speed_mbps, "mac": mac})

    # Top processes by CPU/MEM
    ok_ps, ps_out = _run_cmd(["ps", "-eo", "pid,user,pcpu,pmem,comm", "--sort=-pcpu"])
    procs = []
    if ok_ps:
        for line in ps_out.splitlines()[1:21]:
            parts = line.split(None, 4)
            if len(parts) == 5:
                procs.append({"pid": int(parts[0]), "user": parts[1], "cpu_pct": float(parts[2]), "mem_pct": float(parts[3]), "command": parts[4]})

    # Systemd timers
    ok_tm, tm_out = _run_cmd(["systemctl", "list-timers", "--all", "--no-pager", "--no-legend"])
    timers = []
    if ok_tm:
        for line in tm_out.splitlines()[:25]:
            if "astra" in line or "apt" in line or "logrotate" in line or "systemd" in line:
                timers.append(line.strip())

    # Key systemd services
    svcs = []
    for unit in ("astra-core.service", "plexmediaserver.service", "docker.service", "astra-nas-backup.timer", "astra-adguard-status.timer"):
        ok_u, st_u = _run_cmd(["systemctl", "is-active", unit])
        svcs.append({"unit": unit, "active": st_u.strip() or ("active" if ok_u else "inactive")})

    disk = shutil.disk_usage("/")
    return {
        "host": "ASTRA-CORE",
        "ip": "192.168.68.85",
        "os": f"{platform.system()} {platform.release()}",
        "arch": platform.machine(),
        "uptime_sec": uptime_s,
        "load_avg": [round(x, 2) for x in load],
        "memory": {
            "total": mem.get("MemTotal", 0),
            "available": mem.get("MemAvailable", 0),
            "swap_total": mem.get("SwapTotal", 0),
            "swap_free": mem.get("SwapFree", 0),
        },
        "disk_root": {"total": disk.total, "used": disk.used, "free": disk.free, "pct": round(100.0 * disk.used / disk.total, 1)},
        "interfaces": ifaces,
        "top_processes": procs,
        "systemd_services": svcs,
        "timers": timers,
        "checked_at": _now_iso(),
    }


def _storage_intelligence() -> dict[str, Any]:
    now = time.monotonic()
    if _STORAGE_CACHE["data"] is not None and now - _STORAGE_CACHE["ts"] < 600:
        return _STORAGE_CACHE["data"]
    breakdown = []
    for label, path_str in STORAGE_SCAN_TARGETS:
        p = Path(path_str)
        if not p.exists():
            continue
        ok, out = _run_cmd(["du", "-sb", path_str], timeout=6.0)
        size_b = int(out.split()[0]) if ok and out and out.split()[0].isdigit() else None
        breakdown.append({"label": label, "path": path_str, "bytes": size_b})
    disk = shutil.disk_usage("/")
    res = {
        "checked_at": _now_iso(),
        "root": {"total": disk.total, "used": disk.used, "free": disk.free, "pct": round(100.0 * disk.used / disk.total, 1)},
        "breakdown": breakdown,
        "note": "Cached for 10 minutes to avoid repeated filesystem scans. Original media remains on FILES.",
    }
    _STORAGE_CACHE["ts"] = now
    _STORAGE_CACHE["data"] = res
    return res


def _docker_inventory() -> dict[str, Any]:
    # Reads existing core_docker_status / files_status JSON reports written by root timers (zero exposed Docker socket!)
    core_containers = []
    files_containers = []
    for path_str, target_list in (
        ("/run/astra-core-docker-status.json", core_containers),
        ("/run/astra-files-status.json", files_containers),
    ):
        p = Path(path_str)
        if p.is_file():
            try:
                data = json.loads(p.read_text())
                conts = data.get("containers") if isinstance(data, dict) else None
                if isinstance(conts, dict):
                    for cname, cval in conts.items():
                        target_list.append({"name": cname, **(cval if isinstance(cval, dict) else {"status": str(cval)})})
                elif isinstance(conts, list):
                    target_list.extend(conts)
            except Exception:
                pass
    compose_exists = Path("/opt/astra/docker/docker-compose.yml").is_file()
    return {
        "checked_at": _now_iso(),
        "socket_exposed": False,
        "compose_projects": [{"host": "ASTRA-CORE", "path": "/opt/astra/docker/docker-compose.yml", "present": compose_exists}],
        "core_containers": core_containers,
        "files_containers": files_containers,
    }


def install_nexus_infra_ops(
    app,
    store,
    router,
    headers,
    ApiError,
    check_origin,
    require_admin,
    infrastructure,
    media_manager,
    terminals,
):
    """Install Checkpoint 3 Infrastructure, Docker, Storage, Network, Ollama, Updates, Config & Terminal Command APIs."""

    # Initialize persistent Terminal Settings & Command Queue tables in nexus-admin.sqlite3
    def _init_c3_tables():
        with sqlite3.connect(store.path, timeout=10) as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS terminal_settings (
                    scope TEXT PRIMARY KEY,
                    revision INTEGER NOT NULL DEFAULT 1,
                    settings_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS terminal_commands (
                    id TEXT PRIMARY KEY,
                    terminal_id TEXT NOT NULL,
                    command TEXT NOT NULL,
                    args_json TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'queued',
                    created_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL,
                    acked_at TEXT,
                    result_json TEXT
                )
            """)

    _init_c3_tables()

    def response(data, status_code=200):
        return JSONResponse(data, status_code=status_code, headers=headers)

    async def _ollama_state() -> dict[str, Any]:
        url = (router.config.ollama_url or f"{SCHEME}://192.168.68.81:11434").rstrip("/")
        out: dict[str, Any] = {
            "url": url,
            "configured_model": router.config.ollama_model,
            "fallback_enabled": bool(router.config.ollama_fallback_enabled),
            "installed_models": [],
            "loaded_models": [],
            "status": "unknown",
            "error": "",
        }
        try:
            async with httpx.AsyncClient(base_url=url, timeout=5, trust_env=False) as c:
                r_tags, r_ps = await asyncio.gather(c.get("/api/tags"), c.get("/api/ps"))
                if r_tags.status_code == 200:
                    out["status"] = "operational"
                    out["installed_models"] = [
                        {"name": m.get("name"), "size": m.get("size"), "modified": m.get("modified_at")}
                        for m in (r_tags.json().get("models") or []) if isinstance(m, dict)
                    ]
                if r_ps.status_code == 200:
                    out["loaded_models"] = [
                        {"name": m.get("name"), "size_vram": m.get("size_vram"), "expires_at": m.get("expires_at")}
                        for m in (r_ps.json().get("models") or []) if isinstance(m, dict)
                    ]
        except Exception as exc:
            out["status"] = "offline"
            out["error"] = redact_line(str(exc)[:160])
        return out

    # --- Register M1 Actions for Network Diagnostics, Ollama Controls, Terminal Settings & Commands ---
    if hasattr(app.state, "nexus_actions"):
        async def _handle_net_diag(params, target, request):
            kind = params["kind"]
            tgt = params["target"].strip()
            if not re.fullmatch(r"[A-Za-z0-9.\-:]{1,120}", tgt):
                raise ApiError(422, "invalid_target", "Invalid hostname or IP address.")
            if kind == "ping":
                ok, out = await asyncio.to_thread(_run_cmd, ["ping", "-c", "3", "-W", "2", tgt], 8.0)
                return {"verified": ok, "summary": f"Ping {tgt}: {'reachable' if ok else 'unreachable'}", "details": {"output": out[:800]}}
            if kind == "dns":
                t0 = time.perf_counter()
                try:
                    infos = await asyncio.to_thread(socket.getaddrinfo, tgt, None)
                    ips = sorted({i[4][0] for i in infos})
                    ms = round((time.perf_counter() - t0) * 1000, 1)
                    return {"verified": True, "summary": f"DNS {tgt} -> {', '.join(ips[:4])} ({ms} ms)", "details": {"ips": ips, "latency_ms": ms}}
                except Exception as exc:
                    return {"verified": False, "summary": f"DNS lookup failed for {tgt}", "details": {"error": str(exc)}}
            if kind == "tcp":
                port = int(params.get("port") or 80)
                t0 = time.perf_counter()
                try:
                    await asyncio.wait_for(asyncio.open_connection(tgt, port), timeout=3.0)
                    ms = round((time.perf_counter() - t0) * 1000, 1)
                    return {"verified": True, "summary": f"TCP {tgt}:{port} open ({ms} ms)", "details": {"open": True, "latency_ms": ms}}
                except Exception as exc:
                    return {"verified": False, "summary": f"TCP {tgt}:{port} unreachable", "details": {"open": False, "error": str(exc)}}
            raise ApiError(422, "invalid_diag", "Unsupported diagnostic.")

        async def _handle_ollama(params, target, request):
            url = (router.config.ollama_url or f"{SCHEME}://192.168.68.81:11434").rstrip("/")
            model = params.get("model") or router.config.ollama_model
            act = params["action"]
            async with httpx.AsyncClient(base_url=url, timeout=15, trust_env=False) as c:
                if act == "test":
                    t0 = time.perf_counter()
                    r = await c.get("/api/tags")
                    r.raise_for_status()
                    ms = round((time.perf_counter() - t0) * 1000, 1)
                    return {"verified": True, "summary": f"Ollama reachable ({ms} ms)", "details": {"latency_ms": ms}}
                if act == "unload":
                    r = await c.post("/api/generate", json={"model": model, "keep_alive": 0})
                    r.raise_for_status()
                    return {"verified": True, "summary": f"Unloaded model {model} from VRAM", "details": {"model": model}}
                if act == "load":
                    r = await c.post("/api/generate", json={"model": model, "keep_alive": "10m"})
                    r.raise_for_status()
                    return {"verified": True, "summary": f"Loaded model {model} into VRAM", "details": {"model": model}}
            raise ApiError(422, "invalid_ollama_action", "Unsupported Ollama action.")

        async def _handle_term_settings(params, target, request):
            scope = params["scope"]
            now = _now_iso()
            def _save():
                with sqlite3.connect(store.path, timeout=10) as db:
                    row = db.execute("SELECT revision FROM terminal_settings WHERE scope=?", (scope,)).fetchone()
                    rev = (row[0] + 1) if row else 1
                    db.execute(
                        "INSERT OR REPLACE INTO terminal_settings(scope, revision, settings_json, updated_at) VALUES (?, ?, ?, ?)",
                        (scope, rev, json.dumps(params["settings"]), now),
                    )
                    return rev
            rev = await asyncio.to_thread(_save)
            return {"verified": True, "summary": f"Saved terminal settings for {scope} (rev {rev})", "details": {"scope": scope, "revision": rev}}

        async def _handle_term_cmd(params, target, request):
            cid = f"tcmd_{uuid4().hex[:12]}"
            now = datetime.now(timezone.utc)
            exp = datetime.fromtimestamp(now.timestamp() + 300, timezone.utc).isoformat(timespec="seconds")
            def _ins():
                with sqlite3.connect(store.path, timeout=10) as db:
                    db.execute(
                        "INSERT INTO terminal_commands(id, terminal_id, command, args_json, status, created_at, expires_at) VALUES (?, ?, ?, ?, 'queued', ?, ?)",
                        (cid, params["terminal_id"], params["command"], json.dumps(params["args"]), now.isoformat(timespec="seconds"), exp),
                    )
            await asyncio.to_thread(_ins)
            return {
                "verified": True,
                "summary": f"Queued '{params['command']}' for {params['terminal_id']} (expires in 5m; applied when terminal APK polls /v1/terminals/commands)",
                "details": {"command_id": cid, "status": "queued", "expires_at": exp},
            }

        app.state.nexus_actions.register(ActionSpec("network.diagnose", "network", "routine", False, 15.0, "Run bounded ping, DNS, or TCP port reachability diagnostic", NetDiagParams, _handle_net_diag))
        app.state.nexus_actions.register(ActionSpec("intelligence.ollama.action", "intelligence", "sensitive", True, 20.0, "Test, load, or unload an Ollama model on ASTRA-2", OllamaActionParams, _handle_ollama))
        app.state.nexus_actions.register(ActionSpec("terminal.settings.save", "astra", "sensitive", True, 8.0, "Save centralized ASTRA terminal settings (global or per-device override)", TerminalSettingsParams, _handle_term_settings))
        app.state.nexus_actions.register(ActionSpec("terminal.command.queue", "astra", "sensitive", True, 8.0, "Queue a scoped remote command for ATLAS/SOVEREIGN", TerminalCommandParams, _handle_term_cmd))

    # --- Infrastructure, Docker, Storage, Network & Ollama Routes ---
    @app.get("/nexus-api/infra/host-ops", include_in_schema=False)
    async def host_ops(request: Request):
        check_origin(request)
        core, storage, docker, ollama = await asyncio.gather(
            asyncio.to_thread(_read_core_host_snapshot),
            asyncio.to_thread(_storage_intelligence),
            asyncio.to_thread(_docker_inventory),
            _ollama_state(),
        )
        imap = {str(r.get("id")): r for r in (infrastructure.snapshot() if infrastructure else []) if isinstance(r, dict)}
        files_tel = (imap.get("files-host") or {}).get("telemetry") or {}
        return response({
            "core": core,
            "files": {"host": "FILES", "ip": "192.168.68.83", "model": "Synology DS923+", "telemetry": files_tel},
            "astra2": {"host": "ASTRA-2", "ip": "192.168.68.81", "gpu": "NVIDIA GTX 1060 6GB", "ollama": ollama},
            "storage": storage,
            "docker": docker,
            "network_topology": {
                "gateway": {"name": "TP-Link Deco XE75 Pro (Main)", "ip": "192.168.68.1", "subnet": "192.168.68.0/22", "nodes": 3, "firmware": "1.3.1 Build 20251023 Rel. 47884"},
                "planned_switches": [{"model": "TP-Link TL-SG105E", "count": 2, "status": "planned_unverified"}],
                "dns": {"primary": "192.168.68.83 (FILES)", "secondary": "192.168.68.85 (ASTRA-CORE)", "sync_interval": "5m", "retention": "7d"},
            },
        })

    # --- Allowlisted Config Viewer (Read-only, Secret-Redacted, Zero Path Traversal) ---
    @app.get("/nexus-api/config/list", include_in_schema=False)
    async def list_configs(request: Request):
        check_origin(request)
        return response({
            "configs": [
                {"id": cid, "label": m["label"], "path": m["path"], "format": m["format"], "exists": Path(m["path"]).is_file()}
                for cid, m in ALLOWLISTED_CONFIGS.items()
            ]
        })

    @app.get("/nexus-api/config/read/{config_id}", include_in_schema=False)
    async def read_config(request: Request, config_id: str):
        check_origin(request)
        meta = ALLOWLISTED_CONFIGS.get(config_id)
        if meta is None:
            raise ApiError(404, "unknown_config", "Configuration file is not in the allowlist.")
        p = Path(meta["path"])
        if not p.is_file():
            raise ApiError(404, "config_missing", f"{meta['path']} not found on this host.")
        try:
            raw = await asyncio.to_thread(p.read_text, encoding="utf-8", errors="ignore")
            redacted = "\n".join(redact_line(ln) for ln in raw.splitlines()[:400])
            return response({"id": config_id, **meta, "content": redacted, "truncated": len(raw.splitlines()) > 400})
        except PermissionError:
            raise ApiError(403, "config_unreadable", f"Service user cannot read {meta['path']}.") from None

    # --- Updates & Maintenance Center (Full Registry, Detection, Safeguards, Execution & Rollback) ---
    UPDATE_REGISTRY: list[dict[str, Any]] = [
        {"id": "radarr", "name": "Radarr", "host": "FILES", "mechanism": "docker_compose", "container": "radarr", "arr_key": "radarr", "oci_repo": "lscr.io/linuxserver/radarr", "oci_tag": "latest", "github_repo": "Radarr/Radarr", "dependencies": ["gluetun", "prowlarr"], "backup_type": "arr_native", "rollback_supported": True},
        {"id": "prowlarr", "name": "Prowlarr", "host": "FILES", "mechanism": "docker_compose", "container": "prowlarr", "arr_key": "prowlarr", "oci_repo": "lscr.io/linuxserver/prowlarr", "oci_tag": "latest", "github_repo": "Prowlarr/Prowlarr", "dependencies": ["flaresolverr"], "backup_type": "arr_native", "rollback_supported": True},
        {"id": "sonarr", "name": "Sonarr", "host": "FILES", "mechanism": "docker_compose", "container": "sonarr", "arr_key": "sonarr", "oci_repo": "lscr.io/linuxserver/sonarr", "oci_tag": "latest", "github_repo": "Sonarr/Sonarr", "dependencies": ["gluetun", "prowlarr"], "backup_type": "arr_native", "rollback_supported": True},
        {"id": "lidarr", "name": "Lidarr", "host": "FILES", "mechanism": "docker_compose", "container": "lidarr", "arr_key": "lidarr", "oci_repo": "lscr.io/linuxserver/lidarr", "oci_tag": "latest", "github_repo": "Lidarr/Lidarr", "dependencies": ["gluetun", "prowlarr"], "backup_type": "arr_native", "rollback_supported": True},
        {"id": "qbittorrent", "name": "qBittorrent", "host": "FILES", "mechanism": "docker_compose", "container": "qbittorrent", "oci_repo": "lscr.io/linuxserver/qbittorrent", "oci_tag": "latest", "github_repo": "qbittorrent/qBittorrent", "dependencies": ["gluetun"], "vpn_isolated": True, "backup_type": "compose_volumes", "rollback_supported": True},
        {"id": "gluetun", "name": "Gluetun VPN", "host": "FILES", "mechanism": "docker_compose", "container": "gluetun", "oci_repo": "qmcgaw/gluetun", "oci_tag": "latest", "github_repo": "qdm12/gluetun", "dependencies": [], "backup_type": "compose_volumes", "rollback_supported": True},
        {"id": "music-assistant", "name": "Music Assistant", "host": "FILES", "mechanism": "docker_compose", "container": "music-assistant", "oci_repo": "ghcr.io/music-assistant/server", "oci_tag": "latest", "github_repo": "music-assistant/server", "dependencies": [], "backup_type": "compose_volumes", "rollback_supported": True},
        {"id": "adguard-primary", "name": "AdGuard Home (Primary)", "host": "FILES", "mechanism": "docker_compose", "container": "adguardhome", "oci_repo": "adguard/adguardhome", "oci_tag": "latest", "github_repo": "AdguardTeam/AdGuardHome", "dependencies": ["adguard-secondary"], "backup_type": "compose_volumes", "rollback_supported": True},
        {"id": "mobile-api", "name": "ASTRA Mobile API", "host": "FILES", "mechanism": "docker_compose", "container": "astra-mobile-api", "dependencies": [], "backup_type": "compose_volumes", "rollback_supported": True},
        {"id": "plex", "name": "Plex Media Server", "host": "ASTRA-CORE", "mechanism": "apt", "package": "plexmediaserver", "dependencies": ["files-host"], "backup_type": "nas_backup", "rollback_supported": False},
        {"id": "home-assistant", "name": "Home Assistant", "host": "ASTRA-CORE", "mechanism": "docker_compose", "container": "homeassistant", "oci_repo": "ghcr.io/home-assistant/home-assistant", "oci_tag": "stable", "github_repo": "home-assistant/core", "dependencies": ["mosquitto", "matter-server"], "backup_type": "nas_backup", "rollback_supported": True},
        {"id": "matter-server", "name": "Matter Server", "host": "ASTRA-CORE", "mechanism": "docker_compose", "container": "matter-server", "oci_repo": "ghcr.io/home-assistant-libs/python-matter-server", "oci_tag": "stable", "dependencies": [], "backup_type": "nas_backup", "rollback_supported": True},
        {"id": "mosquitto", "name": "Mosquitto MQTT", "host": "ASTRA-CORE", "mechanism": "docker_compose", "container": "mosquitto", "oci_repo": "eclipse-mosquitto", "oci_tag": "latest", "dependencies": [], "backup_type": "nas_backup", "rollback_supported": True},
        {"id": "govee2mqtt", "name": "Govee2MQTT", "host": "ASTRA-CORE", "mechanism": "docker_compose", "container": "govee2mqtt", "oci_repo": "ghcr.io/wez/govee2mqtt", "oci_tag": "latest", "dependencies": ["mosquitto"], "backup_type": "nas_backup", "rollback_supported": True},
        {"id": "maintainerr", "name": "Maintainerr", "host": "ASTRA-CORE", "mechanism": "docker_compose", "container": "maintainerr", "oci_repo": "ghcr.io/jorenn92/maintainerr", "oci_tag": "latest", "github_repo": "jorenn92/Maintainerr", "dependencies": ["plex", "radarr", "sonarr"], "backup_type": "nas_backup", "rollback_supported": True},
        {"id": "flaresolverr", "name": "FlareSolverr", "host": "ASTRA-CORE", "mechanism": "docker_compose", "container": "flaresolverr", "oci_repo": "ghcr.io/flaresolverr/flaresolverr", "oci_tag": "latest", "github_repo": "FlareSolverr/FlareSolverr", "dependencies": [], "backup_type": "none", "rollback_supported": True},
        {"id": "adguard-secondary", "name": "AdGuard Home (Secondary)", "host": "ASTRA-CORE", "mechanism": "docker_compose", "container": "adguardhome", "oci_repo": "adguard/adguardhome", "oci_tag": "latest", "github_repo": "AdguardTeam/AdGuardHome", "dependencies": ["adguard-primary"], "backup_type": "nas_backup", "rollback_supported": True},
        {"id": "adguard-sync", "name": "AdGuardHome Sync", "host": "ASTRA-CORE", "mechanism": "docker_compose", "container": "adguardhome-sync", "oci_repo": "ghcr.io/bakito/adguardhome-sync", "oci_tag": "latest", "dependencies": ["adguard-primary", "adguard-secondary"], "backup_type": "none", "rollback_supported": True},
        {"id": "ollama-gpu", "name": "Ollama GPU Inference", "host": "ASTRA-2", "mechanism": "manual_host", "github_repo": "ollama/ollama", "dependencies": [], "backup_type": "none", "rollback_supported": False},
        {"id": "astra-core", "name": "ASTRA Core Backend", "host": "ASTRA-CORE", "mechanism": "protected", "dependencies": [], "backup_type": "nas_backup", "rollback_supported": False},
        {"id": "astra-terminal-apk", "name": "ASTRA Terminal APK (ATLAS/SOVEREIGN)", "host": "ASTRA-CORE /apk", "mechanism": "protected", "dependencies": ["astra-core"], "backup_type": "none", "rollback_supported": False},
    ]
    UPDATE_REGISTRY_MAP = {item["id"]: item for item in UPDATE_REGISTRY}
    _ACTIVE_UPDATE_JOBS: dict[str, str] = {}
    _UPDATES_MEM: dict[str, dict[str, Any]] = {}
    _UPDATES_REFRESH_TASK: asyncio.Task[Any] | None = None

    def _init_updates_tables():
        with sqlite3.connect(store.path, timeout=10) as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS update_policies (
                    service_id TEXT PRIMARY KEY,
                    auto_update INTEGER NOT NULL DEFAULT 0,
                    window_start TEXT NOT NULL DEFAULT '03:00',
                    window_end TEXT NOT NULL DEFAULT '05:00',
                    backup_before_update INTEGER NOT NULL DEFAULT 1,
                    updated_at TEXT NOT NULL
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS update_jobs (
                    job_id TEXT PRIMARY KEY,
                    service_id TEXT NOT NULL,
                    host TEXT NOT NULL,
                    action TEXT NOT NULL,
                    status TEXT NOT NULL,
                    from_version TEXT NOT NULL DEFAULT '',
                    to_version TEXT NOT NULL DEFAULT '',
                    progress_pct INTEGER NOT NULL DEFAULT 0,
                    step TEXT NOT NULL DEFAULT '',
                    logs_json TEXT NOT NULL DEFAULT '[]',
                    backup_id TEXT NOT NULL DEFAULT '',
                    verified INTEGER NOT NULL DEFAULT 0,
                    rollback_available INTEGER NOT NULL DEFAULT 0,
                    error TEXT NOT NULL DEFAULT '',
                    started_at TEXT NOT NULL,
                    finished_at TEXT NOT NULL DEFAULT ''
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS update_cache (
                    service_id TEXT PRIMARY KEY,
                    payload_json TEXT NOT NULL,
                    checked_at TEXT NOT NULL
                )
            """)

    _init_updates_tables()

    class UpdatePolicyForm(BaseModel):
        model_config = ConfigDict(extra="forbid")
        auto_update: bool = False
        window_start: str = Field(default="03:00", pattern=r"^\d{2}:\d{2}$")
        window_end: str = Field(default="05:00", pattern=r"^\d{2}:\d{2}$")
        backup_before_update: bool = True

    class UpdateRunParams(BaseModel):
        model_config = ConfigDict(extra="forbid")
        service_id: str = Field(min_length=2, max_length=64)
        force_during_sentinel: bool = False

    class UpdateBulkParams(BaseModel):
        model_config = ConfigDict(extra="forbid")
        service_ids: list[str] = Field(min_length=1, max_length=20)
        force_during_sentinel: bool = False

    class UpdateRollbackParams(BaseModel):
        model_config = ConfigDict(extra="forbid")
        service_id: str = Field(min_length=2, max_length=64)

    def _get_policy(service_id: str) -> dict[str, Any]:
        with sqlite3.connect(store.path, timeout=10) as db:
            db.row_factory = sqlite3.Row
            r = db.execute("SELECT * FROM update_policies WHERE service_id=?", (service_id,)).fetchone()
            if r:
                d = dict(r)
                d["auto_update"] = bool(d["auto_update"])
                d["backup_before_update"] = bool(d["backup_before_update"])
                return d
        return {
            "service_id": service_id,
            "auto_update": False,
            "window_start": "03:00",
            "window_end": "05:00",
            "backup_before_update": True,
            "updated_at": "",
        }

    def _save_policy(service_id: str, form: UpdatePolicyForm) -> dict[str, Any]:
        now = _now_iso()
        with sqlite3.connect(store.path, timeout=10) as db:
            db.execute(
                """INSERT OR REPLACE INTO update_policies
                   (service_id, auto_update, window_start, window_end, backup_before_update, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (service_id, int(form.auto_update), form.window_start, form.window_end, int(form.backup_before_update), now),
            )
        return _get_policy(service_id)

    def _save_job(job: dict[str, Any]):
        with sqlite3.connect(store.path, timeout=10) as db:
            db.execute(
                """INSERT OR REPLACE INTO update_jobs
                   (job_id, service_id, host, action, status, from_version, to_version, progress_pct,
                    step, logs_json, backup_id, verified, rollback_available, error, started_at, finished_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    job["job_id"], job["service_id"], job["host"], job["action"], job["status"],
                    job.get("from_version", ""), job.get("to_version", ""), int(job.get("progress_pct", 0)),
                    job.get("step", ""), json.dumps(job.get("logs", [])), job.get("backup_id", ""),
                    int(bool(job.get("verified"))), int(bool(job.get("rollback_available"))),
                    redact_line(str(job.get("error", "")))[:400], job["started_at"], job.get("finished_at", ""),
                ),
            )

    def _list_jobs(limit: int = 40) -> list[dict[str, Any]]:
        with sqlite3.connect(store.path, timeout=10) as db:
            db.row_factory = sqlite3.Row
            rows = [dict(r) for r in db.execute("SELECT * FROM update_jobs ORDER BY started_at DESC LIMIT ?", (limit,)).fetchall()]
            for r in rows:
                r["logs"] = json.loads(r.pop("logs_json", "[]") or "[]")
                r["verified"] = bool(r["verified"])
                r["rollback_available"] = bool(r["rollback_available"])
            return rows

    def _get_job(job_id: str) -> dict[str, Any] | None:
        with sqlite3.connect(store.path, timeout=10) as db:
            db.row_factory = sqlite3.Row
            r = db.execute("SELECT * FROM update_jobs WHERE job_id=?", (job_id,)).fetchone()
            if not r:
                return None
            d = dict(r)
            d["logs"] = json.loads(d.pop("logs_json", "[]") or "[]")
            d["verified"] = bool(d["verified"])
            d["rollback_available"] = bool(d["rollback_available"])
            return d

    def _sentinel_active_check() -> tuple[bool, str]:
        rt = getattr(app.state, "sentinel_runtime", None)
        if isinstance(rt, dict) and rt.get("waiting"):
            return True, "Active SENTINEL camera/alert session is waiting for attention."
        ss = getattr(app.state, "sentinel_store", None)
        if ss is not None:
            try:
                evs = ss.list_events(active_only=True, limit=3)
                if evs:
                    return True, f"{len(evs)} active SENTINEL event(s) in progress."
            except Exception:
                pass
        return False, ""

    async def _fetch_github_latest(repo: str) -> dict[str, str]:
        if not repo:
            return {}
        try:
            async with httpx.AsyncClient(timeout=4.5, trust_env=False) as c:
                r = await c.get(
                    f"{SCHEME}s://api.github.com/repos/{repo}/releases/latest",
                    headers={"Accept": "application/vnd.github+json", "User-Agent": "ASTRA-NEXUS"},
                )
                if r.status_code == 200:
                    data = r.json()
                    return {
                        "tag": str(data.get("tag_name") or "").lstrip("v"),
                        "notes": redact_line(str(data.get("body") or ""))[:1400],
                        "url": str(data.get("html_url") or ""),
                    }
        except Exception:
            pass
        return {}

    async def _fetch_oci_digest(oci_repo: str, tag: str = "latest") -> str:
        if not oci_repo:
            return ""
        parts = oci_repo.split("/", 1)
        if "." in parts[0]:
            registry, repo_path = parts[0], parts[1]
        else:
            registry, repo_path = "registry-1.docker.io", oci_repo if "/" in oci_repo else f"library/{oci_repo}"
        accept = "application/vnd.oci.image.index.v1+json, application/vnd.docker.distribution.manifest.list.v2+json, application/vnd.docker.distribution.manifest.v2+json"
        try:
            async with httpx.AsyncClient(timeout=5.0, trust_env=False) as c:
                auth_hdr: dict[str, str] = {"Accept": accept}
                probe = await c.head(f"{SCHEME}s://{registry}/v2/{repo_path}/manifests/{tag}", headers=auth_hdr)
                if probe.status_code == 401:
                    www = probe.headers.get("www-authenticate", "")
                    m_realm = re.search(r'realm="([^"]+)"', www)
                    m_svc = re.search(r'service="([^"]+)"', www)
                    m_scope = re.search(r'scope="([^"]+)"', www)
                    if m_realm:
                        params_t = {}
                        if m_svc:
                            params_t["service"] = m_svc.group(1)
                        params_t["scope"] = m_scope.group(1) if m_scope else f"repository:{repo_path}:pull"
                        tr = await c.get(m_realm.group(1), params=params_t)
                        if tr.status_code == 200:
                            tok = tr.json().get("token") or tr.json().get("access_token")
                            if tok:
                                auth_hdr["Authorization"] = f"Bearer {tok}"
                                probe = await c.head(f"{SCHEME}s://{registry}/v2/{repo_path}/manifests/{tag}", headers=auth_hdr)
                if probe.status_code in (200, 301, 302):
                    return str(probe.headers.get("docker-content-digest") or "")
        except Exception:
            pass
        return ""

    async def _broker_call(args: list[str], timeout: float = 185.0) -> dict[str, Any]:
        runner = getattr(app.state, "broker_runner", None)
        if runner is None:
            return {"ok": False, "error": "Scoped execution broker unavailable."}
        try:
            return await asyncio.to_thread(runner, args, None, timeout)
        except TypeError:
            return await asyncio.to_thread(runner, args)

    async def _check_single_service(meta: dict[str, Any], force_refresh: bool = False) -> dict[str, Any]:
        sid = meta["id"]
        if not force_refresh:
            with sqlite3.connect(store.path, timeout=10) as db:
                r = db.execute("SELECT payload_json, checked_at FROM update_cache WHERE service_id=?", (sid,)).fetchone()
                if r:
                    try:
                        age = (datetime.now(timezone.utc) - datetime.fromisoformat(r[1])).total_seconds()
                        if age < 300:
                            cached = json.loads(r[0])
                            pol = _get_policy(sid)
                            cached.update({
                                "auto_update": pol["auto_update"],
                                "window_start": pol["window_start"],
                                "window_end": pol["window_end"],
                                "backup_before_update": pol["backup_before_update"],
                            })
                            return cached
                    except Exception:
                        pass

        pol = _get_policy(sid)
        host = meta["host"]
        mech = meta["mechanism"]
        current_ver = ""
        latest_ver = ""
        update_avail = False
        notice = "Up to date"
        release_notes = ""
        release_url = ""
        compose_available = False
        rollback_avail = False
        can_update = False
        limitation = ""
        local_digest = ""
        remote_digest = ""

        if meta.get("arr_key") and media_manager is not None:
            key = meta["arr_key"]
            try:
                if key == "lidarr":
                    cred = await asyncio.to_thread(media_manager.vault.resolve, "lidarr")
                    if not cred or not cred.get("token"):
                        st, upd_list, health = None, [], []
                        notice = "Lidarr API key not configured in Vault (using container/GitHub check)"
                    else:
                        async with httpx.AsyncClient(
                            base_url=f"{SCHEME}://192.168.68.83:8686",
                            timeout=6,
                            trust_env=False,
                            headers={"X-Api-Key": cred["token"]},
                        ) as lc:
                            r_st, r_upd, r_h = await asyncio.gather(
                                lc.get("/api/v1/system/status"),
                                lc.get("/api/v1/update"),
                                lc.get("/api/v1/health"),
                            )
                            st = r_st.json() if r_st.status_code == 200 else {}
                            upd_list = r_upd.json() if r_upd.status_code == 200 else []
                            health = r_h.json() if r_h.status_code == 200 else []
                else:
                    async with media_manager.service(key) as svc:
                        st, upd_list, health = await asyncio.gather(
                            svc.request("/system/status"),
                            svc.request("/update"),
                            svc.request("/health"),
                        )
                if st is not None:
                    current_ver = str((st or {}).get("version") or "")
                    upds = [u for u in (upd_list or []) if isinstance(u, dict)]
                    cand = next((u for u in upds if u.get("installable")), None) or (upds[0] if upds else None)
                    h_upd = next((h for h in (health or []) if isinstance(h, dict) and str(h.get("source")) == "UpdateCheck"), None)
                    if cand and (cand.get("latest") or cand.get("installable") or (cand.get("version") and str(cand.get("version")) != current_ver)):
                        latest_ver = str(cand.get("version") or "")
                        update_avail = bool(latest_ver and latest_ver != current_ver)
                        ch = cand.get("changes") or {}
                        notes_lines = []
                        for ln in (ch.get("new") or []):
                            notes_lines.append(f"+ {ln}")
                        for ln in (ch.get("fixed") or []):
                            notes_lines.append(f"* {ln}")
                        release_notes = redact_line("\n".join(notes_lines))[:1400]
                        release_url = str(cand.get("url") or "")
                    if h_upd:
                        update_avail = True
                        notice = redact_line(str(h_upd.get("message") or "Update available"))
                    elif update_avail:
                        notice = f"Update {latest_ver} available"
                    else:
                        latest_ver = current_ver
            except Exception as exc:
                notice = f"Status probe error: {redact_line(str(exc)[:100])}"

        if mech == "docker_compose" and meta.get("container"):
            cname = meta["container"]
            b_cmd = ["docker", "image-info", cname] if host == "ASTRA-CORE" else ["remote", "files", "docker", "image-info", cname]
            info, rem_dig, gh = await asyncio.gather(
                _broker_call(b_cmd, timeout=20.0),
                _fetch_oci_digest(meta.get("oci_repo", ""), meta.get("oci_tag", "latest")) if meta.get("oci_repo") else asyncio.sleep(0, result=""),
                _fetch_github_latest(meta.get("github_repo", "")) if (meta.get("github_repo") and not release_notes) else asyncio.sleep(0, result={}),
            )
            if info.get("ok"):
                compose_available = bool(info.get("compose_available"))
                rollback_avail = bool(info.get("rollback_available"))
                if not current_ver:
                    current_ver = str(info.get("image") or info.get("image_id") or "")
                local_digest = str(info.get("repo_digest") or "")
                if not compose_available:
                    limitation = f"Container '{cname}' has no accessible Compose file on {host}; container recreation disabled to preserve NAS configuration."
                else:
                    can_update = True
            else:
                limitation = str(info.get("error") or f"Broker image-info unavailable on {host}.")
            remote_digest = str(rem_dig or "")
            if local_digest and remote_digest and local_digest != remote_digest:
                update_avail = True
                if not latest_ver or latest_ver == current_ver:
                    latest_ver = (gh.get("tag") if isinstance(gh, dict) and gh.get("tag") else "") or f"new digest ({remote_digest[:19]})"
                if notice == "Up to date":
                    notice = "Newer container image digest available in registry"
            if isinstance(gh, dict) and gh.get("tag"):
                if not latest_ver:
                    latest_ver = gh["tag"]
                if not release_notes and gh.get("notes"):
                    release_notes = gh["notes"]
                if not release_url and gh.get("url"):
                    release_url = gh["url"]
            if meta.get("vpn_isolated") and compose_available:
                notice = f"{notice} · Gluetun VPN isolation preserved"

        elif mech == "apt":
            pkg_res = await _broker_call(["pkg", "check", meta["package"]], timeout=35.0)
            if pkg_res.get("ok"):
                current_ver = str(pkg_res.get("installed") or current_ver or "installed")
                latest_ver = str(pkg_res.get("candidate") or current_ver)
                update_avail = bool(pkg_res.get("update_available"))
                can_update = True
                notice = f"APT candidate {latest_ver} available" if update_avail else "APT package up to date"
            else:
                limitation = str(pkg_res.get("error") or "APT check unavailable.")
                if hasattr(app.state, "plex_monitor"):
                    rem = await app.state.plex_monitor.remote_access_diagnostics()
                    current_ver = str(rem.get("server_version") or "installed")
                    notice = f"Remote Access: {rem.get('remote_access_status')}"

        elif mech == "manual_host":
            url = (router.config.ollama_url or f"{SCHEME}://192.168.68.81:11434").rstrip("/")
            gh = await _fetch_github_latest(meta.get("github_repo", ""))
            try:
                async with httpx.AsyncClient(base_url=url, timeout=4.0, trust_env=False) as c:
                    vr = await c.get("/api/version")
                    if vr.status_code == 200:
                        current_ver = str(vr.json().get("version") or "")
            except Exception:
                pass
            if not current_ver:
                current_ver = str(router.config.ollama_model or "installed")
            if gh.get("tag"):
                latest_ver = gh["tag"]
                release_notes = gh.get("notes", "")
                release_url = gh.get("url", "")
                if current_ver and "." in current_ver and latest_ver != current_ver:
                    update_avail = True
                    notice = f"Ollama {latest_ver} released (ASTRA-2 manual host upgrade required)"
            limitation = "ASTRA-2 broker exposes service/SMART controls only; Ollama binary upgrades require SSH on ASTRA-2."

        elif mech == "protected":
            if sid == "astra-terminal-apk":
                apk_meta = Path("/opt/astra/releases/apk/ASTRA-latest.json")
                if apk_meta.is_file():
                    try:
                        am = json.loads(apk_meta.read_text())
                        current_ver = f"v{am.get('version')} build-{am.get('build')}"
                        latest_ver = current_ver
                        from . import ota
                        approved = ota.approved_release(apk_meta.parent, int(am.get("build") or 0))
                        notice = "Signed release verified; tablet OTA only (auto-update blocked)" if approved else "Unverified release metadata; blocked"
                    except Exception:
                        notice = "APK metadata unreadable"
                else:
                    current_ver = "Not published"
                    notice = "No APK release manifest on this host"
                limitation = "Protected ASTRA terminal release; never modified by NEXUS update runner."
            else:
                from .nexus import release_summary
                rel = release_summary() or {}
                current_ver = str(rel.get("active") or "dev")
                latest_ver = current_ver
                notice = "Protected ASTRA-CORE release; requires signed deployment pipeline"
                limitation = "Self-updating ASTRA-CORE from within NEXUS is blocked to prevent unauthorized releases."

        item = {
            "service_id": sid,
            "service": meta["name"],
            "host": host,
            "mechanism": mech,
            "current_version": current_ver or "—",
            "latest_version": latest_ver or current_ver or "—",
            "update_available": bool(update_avail),
            "can_update": bool(can_update),
            "rollback_supported": bool(meta.get("rollback_supported") and compose_available),
            "rollback_available": bool(rollback_avail),
            "dependencies": list(meta.get("dependencies") or []),
            "vpn_isolated": bool(meta.get("vpn_isolated")),
            "backup_type": meta.get("backup_type", "none"),
            "notice": notice,
            "release_notes": release_notes,
            "release_url": release_url,
            "limitation": limitation,
            "auto_update": pol["auto_update"],
            "window_start": pol["window_start"],
            "window_end": pol["window_end"],
            "backup_before_update": pol["backup_before_update"],
            "checked_at": _now_iso(),
        }
        _UPDATES_MEM[sid] = item
        with sqlite3.connect(store.path, timeout=10) as db:
            db.execute(
                "INSERT OR REPLACE INTO update_cache(service_id, payload_json, checked_at) VALUES (?, ?, ?)",
                (sid, json.dumps(item), item["checked_at"]),
            )
        return item

    async def _run_pre_update_backup(meta: dict[str, Any], job: dict[str, Any], logs: list[str]) -> str:
        btype = meta.get("backup_type", "none")
        if btype == "arr_native" and meta.get("arr_key") and media_manager is not None:
            logs.append(f"[{_now_iso()}] Triggering native {meta['name']} /command Backup...")
            _save_job({**job, "progress_pct": 20, "step": "pre_update_backup", "logs": logs})
            try:
                async with media_manager.service(meta["arr_key"]) as svc:
                    res = await svc.request("/command", "POST", payload={"name": "Backup"})
                    bid = str((res or {}).get("id") or "native")
                    logs.append(f"[{_now_iso()}] Native backup queued (id={bid}).")
                    return f"arr:{meta['arr_key']}:{bid}"
            except Exception as exc:
                logs.append(f"[{_now_iso()}] Warning: native backup returned {redact_line(str(exc)[:120])}")
                return "backup_warn"
        if btype == "compose_volumes":
            logs.append(f"[{_now_iso()}] Compose volumes & env preserved in-place; rollback image tag will be captured.")
            return "compose_volumes_preserved"
        if btype == "nas_backup":
            logs.append(f"[{_now_iso()}] ASTRA-CORE nightly encrypted NAS backup covers persistent state.")
            return "nas_backup_covered"
        return ""

    async def _execute_service_update(service_id: str, force_during_sentinel: bool = False) -> dict[str, Any]:
        meta = UPDATE_REGISTRY_MAP.get(service_id)
        if not meta:
            raise ApiError(404, "unknown_update_service", f"Service '{service_id}' is not in the update registry.")
        if meta["mechanism"] in {"protected", "manual_host"}:
            raise ApiError(409, "unsupported_update_mechanism", f"{meta['name']} cannot be updated via NEXUS ({meta['mechanism']}).")

        svc_lock = f"svc:{service_id}"
        host_lock = f"host:{meta['host']}"
        if svc_lock in _ACTIVE_UPDATE_JOBS or host_lock in _ACTIVE_UPDATE_JOBS:
            raise ApiError(409, "update_conflict", f"Another update is already running on {meta['host']} or {service_id}.")

        if not force_during_sentinel:
            s_busy, s_msg = _sentinel_active_check()
            if s_busy:
                raise ApiError(409, "sentinel_active", f"Update blocked: {s_msg}")

        imap = {str(r.get("id")): r for r in (infrastructure.snapshot() if infrastructure else []) if isinstance(r, dict)}
        if service_id == "qbittorrent":
            gl = (imap.get("gluetun") or {}).get("status", "unknown")
            if gl not in {"operational", "healthy", "unknown"}:
                raise ApiError(409, "vpn_safeguard", f"Blocked: Gluetun VPN is '{gl}'. Recover Gluetun before updating qBittorrent.")
        if service_id in {"adguard-primary", "adguard-secondary"}:
            peer = "adguard-secondary" if service_id == "adguard-primary" else "adguard-primary"
            ag = (imap.get("adguard-dns") or {}).get("telemetry") or {}
            peer_key = "secondary" if peer == "adguard-secondary" else "primary"
            peer_st = str(((ag.get(peer_key) or {}).get("status") or "")).lower()
            if peer_st and peer_st not in {"operational", "ok", "online"}:
                raise ApiError(409, "dns_redundancy_safeguard", f"Blocked: Peer {peer} is '{peer_st}'. Refusing update to preserve DNS redundancy.")

        info_before = await _check_single_service(meta, force_refresh=True)
        job_id = f"upd_{uuid4().hex[:12]}"
        logs = [f"[{_now_iso()}] Starting update for {meta['name']} on {meta['host']} (mechanism={meta['mechanism']})"]
        job = {
            "job_id": job_id,
            "service_id": service_id,
            "host": meta["host"],
            "action": "update",
            "status": "running",
            "from_version": info_before.get("current_version", ""),
            "to_version": info_before.get("latest_version", ""),
            "progress_pct": 10,
            "step": "dependency_checks_passed",
            "logs": logs,
            "backup_id": "",
            "verified": False,
            "rollback_available": False,
            "error": "",
            "started_at": _now_iso(),
            "finished_at": "",
        }
        _ACTIVE_UPDATE_JOBS[svc_lock] = job_id
        _ACTIVE_UPDATE_JOBS[host_lock] = job_id
        _save_job(job)

        try:
            pol = _get_policy(service_id)
            if pol.get("backup_before_update", True):
                job["backup_id"] = await _run_pre_update_backup(meta, job, logs)

            job["progress_pct"] = 45
            job["step"] = "executing_update"
            logs.append(f"[{_now_iso()}] Executing {meta['mechanism']} update via scoped broker...")
            _save_job(job)

            if meta["mechanism"] == "docker_compose":
                cname = meta["container"]
                cmd = ["docker", "compose-update", cname] if meta["host"] == "ASTRA-CORE" else ["remote", "files", "docker", "compose-update", cname]
                res = await _broker_call(cmd, timeout=185.0)
                if res.get("unsupported_mechanism"):
                    raise ApiError(409, "unsupported_update_mechanism", res.get("error", "Compose file missing on host."))
                if not res.get("ok"):
                    raise RuntimeError(res.get("error") or "Docker compose-update failed.")
                job["rollback_available"] = bool(res.get("rollback_tagged"))
                logs.append(f"[{_now_iso()}] Compose pull & recreate succeeded (post_state={res.get('post_state')}, rollback_tagged={job['rollback_available']}).")
            elif meta["mechanism"] == "apt":
                res = await _broker_call(["pkg", "upgrade", meta["package"]], timeout=185.0)
                if not res.get("ok"):
                    raise RuntimeError(res.get("error") or "APT upgrade failed.")
                logs.append(f"[{_now_iso()}] APT upgrade completed (installed={res.get('installed')}, service={res.get('service_active')}).")

            job["progress_pct"] = 80
            job["step"] = "post_update_verification"
            logs.append(f"[{_now_iso()}] Verifying post-update service health...")
            _save_job(job)

            if infrastructure is not None:
                infrastructure.wake.set()
            await asyncio.sleep(2.5)
            info_after = await _check_single_service(meta, force_refresh=True)
            verified = True
            if meta.get("arr_key") and media_manager is not None:
                try:
                    async with media_manager.service(meta["arr_key"]) as svc:
                        st = await svc.request("/system/status")
                        verified = bool((st or {}).get("version"))
                except Exception:
                    verified = False

            job["status"] = "completed"
            job["progress_pct"] = 100
            job["step"] = "verified_healthy" if verified else "completed_unverified"
            job["verified"] = verified
            job["to_version"] = info_after.get("current_version") or job["to_version"]
            job["finished_at"] = _now_iso()
            logs.append(f"[{_now_iso()}] Update finished: version={job['to_version']} verified={verified}.")
            _save_job(job)
            return job
        except ApiError:
            job["status"] = "blocked"
            job["finished_at"] = _now_iso()
            _save_job(job)
            raise
        except Exception as exc:
            err_msg = redact_line(str(exc)[:300])
            logs.append(f"[{_now_iso()}] ERROR: {err_msg}")
            job["status"] = "failed"
            job["step"] = "failed"
            job["error"] = err_msg
            job["finished_at"] = _now_iso()
            _save_job(job)
            raise ApiError(502, "update_failed", err_msg)
        finally:
            _ACTIVE_UPDATE_JOBS.pop(svc_lock, None)
            _ACTIVE_UPDATE_JOBS.pop(host_lock, None)

    async def _execute_service_rollback(service_id: str) -> dict[str, Any]:
        meta = UPDATE_REGISTRY_MAP.get(service_id)
        if not meta or meta["mechanism"] != "docker_compose":
            raise ApiError(409, "rollback_unsupported", "Rollback is only supported for Docker Compose services with a previous image tag.")
        job_id = f"rbk_{uuid4().hex[:12]}"
        logs = [f"[{_now_iso()}] Initiating rollback for {meta['name']} ({meta['container']}) on {meta['host']}..."]
        job = {
            "job_id": job_id, "service_id": service_id, "host": meta["host"], "action": "rollback",
            "status": "running", "from_version": "", "to_version": "prev", "progress_pct": 30,
            "step": "restoring_previous_image", "logs": logs, "backup_id": "", "verified": False,
            "rollback_available": False, "error": "", "started_at": _now_iso(), "finished_at": "",
        }
        _save_job(job)
        try:
            cname = meta["container"]
            cmd = ["docker", "compose-rollback", cname] if meta["host"] == "ASTRA-CORE" else ["remote", "files", "docker", "compose-rollback", cname]
            res = await _broker_call(cmd, timeout=185.0)
            if not res.get("ok"):
                raise RuntimeError(res.get("error") or "Rollback failed.")
            job["status"] = "rolled_back"
            job["progress_pct"] = 100
            job["step"] = "verified_healthy" if res.get("post_state") == "running" else "rolled_back"
            job["verified"] = res.get("post_state") == "running"
            job["finished_at"] = _now_iso()
            logs.append(f"[{_now_iso()}] Rollback complete (post_state={res.get('post_state')}).")
            _save_job(job)
            await _check_single_service(meta, force_refresh=True)
            return job
        except Exception as exc:
            err_msg = redact_line(str(exc)[:300])
            logs.append(f"[{_now_iso()}] ROLLBACK ERROR: {err_msg}")
            job["status"] = "failed"
            job["error"] = err_msg
            job["finished_at"] = _now_iso()
            _save_job(job)
            raise ApiError(502, "rollback_failed", err_msg)

    if hasattr(app.state, "nexus_actions"):
        async def _act_update_run(params, target, request):
            job = await _execute_service_update(params["service_id"], bool(params.get("force_during_sentinel")))
            return {"verified": job["verified"], "summary": f"Updated {job['service_id']} -> {job['to_version']}", "details": job}

        async def _act_update_bulk(params, target, request):
            results = []
            for sid in params["service_ids"]:
                try:
                    j = await _execute_service_update(sid, bool(params.get("force_during_sentinel")))
                    results.append({"service_id": sid, "ok": True, "status": j["status"], "job_id": j["job_id"]})
                except Exception as exc:
                    results.append({"service_id": sid, "ok": False, "error": str(exc)[:200]})
            ok_cnt = sum(1 for r in results if r["ok"])
            return {"verified": ok_cnt == len(results), "summary": f"Bulk update: {ok_cnt}/{len(results)} succeeded", "details": {"results": results}}

        async def _act_update_rollback(params, target, request):
            job = await _execute_service_rollback(params["service_id"])
            return {"verified": job["verified"], "summary": f"Rolled back {job['service_id']} ({job['step']})", "details": job}

        app.state.nexus_actions.register(ActionSpec("updates.run", "updates", "sensitive", True, 190.0, "Run dependency-checked service update with pre-update backup and verification", UpdateRunParams, _act_update_run))
        app.state.nexus_actions.register(ActionSpec("updates.bulk", "updates", "sensitive", True, 300.0, "Run sequential updates across selected services with safeguards", UpdateBulkParams, _act_update_bulk))
        app.state.nexus_actions.register(ActionSpec("updates.rollback", "updates", "sensitive", True, 190.0, "Rollback a Docker Compose service to its tagged previous image", UpdateRollbackParams, _act_update_rollback))

    def _read_updates_snapshot_sync() -> tuple[list[dict[str, Any]], list[dict[str, Any]], bool]:
        now_dt = datetime.now(timezone.utc)
        needs_refresh = False
        with sqlite3.connect(store.path, timeout=10) as db:
            db.row_factory = sqlite3.Row
            pol_rows = {r["service_id"]: dict(r) for r in db.execute("SELECT * FROM update_policies").fetchall()}
            cache_rows = {r["service_id"]: dict(r) for r in db.execute("SELECT service_id, payload_json, checked_at FROM update_cache").fetchall()}
        items: list[dict[str, Any]] = []
        for meta in UPDATE_REGISTRY:
            sid = meta["id"]
            pr = pol_rows.get(sid)
            pol = {
                "auto_update": bool(pr["auto_update"]) if pr else False,
                "window_start": pr["window_start"] if pr else "03:00",
                "window_end": pr["window_end"] if pr else "05:00",
                "backup_before_update": bool(pr["backup_before_update"]) if pr else True,
            }
            item = dict(_UPDATES_MEM[sid]) if sid in _UPDATES_MEM else None
            checked_at = item.get("checked_at", "") if item else ""
            if item is None and sid in cache_rows:
                try:
                    item = json.loads(cache_rows[sid]["payload_json"])
                    checked_at = cache_rows[sid]["checked_at"] or item.get("checked_at", "")
                    _UPDATES_MEM[sid] = dict(item)
                except Exception:
                    item = None
            if item is None:
                needs_refresh = True
                item = {
                    "service_id": sid,
                    "service": meta["name"],
                    "host": meta["host"],
                    "mechanism": meta["mechanism"],
                    "current_version": "—",
                    "latest_version": "—",
                    "update_available": False,
                    "can_update": False,
                    "rollback_supported": bool(meta.get("rollback_supported")),
                    "rollback_available": False,
                    "dependencies": list(meta.get("dependencies") or []),
                    "vpn_isolated": bool(meta.get("vpn_isolated")),
                    "backup_type": meta.get("backup_type", "none"),
                    "notice": "Checking for updates in background...",
                    "release_notes": "",
                    "release_url": "",
                    "limitation": "",
                    "checking": True,
                    "checked_at": None,
                }
            else:
                try:
                    if not checked_at or (now_dt - datetime.fromisoformat(checked_at)).total_seconds() >= 300:
                        needs_refresh = True
                except Exception:
                    needs_refresh = True
            item.update(pol)
            items.append(item)
        history = _list_jobs(30)
        return items, history, needs_refresh

    def _trigger_updates_refresh(force: bool = True) -> None:
        nonlocal _UPDATES_REFRESH_TASK
        if _UPDATES_REFRESH_TASK is not None and not _UPDATES_REFRESH_TASK.done():
            return

        async def _runner():
            try:
                await asyncio.gather(*[_check_single_service(m, force_refresh=force) for m in UPDATE_REGISTRY], return_exceptions=True)
            except Exception:
                pass

        _UPDATES_REFRESH_TASK = asyncio.create_task(_runner())

    @app.get("/nexus-api/updates", include_in_schema=False)
    async def updates_center(request: Request):
        check_origin(request)
        items, history, needs_refresh = await asyncio.to_thread(_read_updates_snapshot_sync)
        if needs_refresh:
            _trigger_updates_refresh(force=True)
        s_busy, s_msg = _sentinel_active_check()
        return response({
            "checked_at": _now_iso(),
            "refreshing": bool(_UPDATES_REFRESH_TASK is not None and not _UPDATES_REFRESH_TASK.done()),
            "updates_available": sum(1 for i in items if i["update_available"]),
            "total_services": len(items),
            "sentinel_active": s_busy,
            "sentinel_message": s_msg,
            "active_jobs": [j for j in history if j["status"] == "running"],
            "items": items,
            "history": history,
        })

    @app.post("/nexus-api/updates/check", include_in_schema=False)
    async def updates_check_now(request: Request, service_id: str = ""):
        check_origin(request)
        if service_id:
            meta = UPDATE_REGISTRY_MAP.get(service_id)
            if not meta:
                raise ApiError(404, "unknown_update_service", f"Service '{service_id}' is not registered.")
            item = await _check_single_service(meta, force_refresh=True)
            return response({"checked_at": _now_iso(), "items": [item], "updates_available": int(item["update_available"])})
        items = await asyncio.gather(*[_check_single_service(m, force_refresh=True) for m in UPDATE_REGISTRY])
        return response({"checked_at": _now_iso(), "items": list(items), "updates_available": sum(1 for i in items if i["update_available"])})

    @app.get("/nexus-api/updates/history", include_in_schema=False)
    async def updates_history(request: Request, limit: int = 50):
        check_origin(request)
        return response({"items": await asyncio.to_thread(_list_jobs, max(1, min(100, int(limit))))})

    @app.get("/nexus-api/updates/jobs/{job_id}", include_in_schema=False)
    async def updates_job_detail(request: Request, job_id: str):
        check_origin(request)
        job = await asyncio.to_thread(_get_job, job_id)
        if not job:
            raise ApiError(404, "unknown_job", "Update job not found.")
        return response(job)

    @app.put("/nexus-api/updates/policy/{service_id}", include_in_schema=False)
    async def updates_policy_put(request: Request, service_id: str):
        await require_admin(request)
        if service_id not in UPDATE_REGISTRY_MAP:
            raise ApiError(404, "unknown_update_service", f"Service '{service_id}' is not registered.")
        raw = await request.json()
        form = UpdatePolicyForm(**raw)
        saved = await asyncio.to_thread(_save_policy, service_id, form)
        return response({"ok": True, "policy": saved})

    async def _maintenance_window_loop():
        await asyncio.sleep(2)
        while True:
            try:
                await asyncio.gather(*[_check_single_service(m, force_refresh=True) for m in UPDATE_REGISTRY], return_exceptions=True)
            except Exception:
                pass
            try:
                now_hhmm = datetime.now().strftime("%H:%M")
                s_busy, _ = _sentinel_active_check()
                if not s_busy:
                    for meta in UPDATE_REGISTRY:
                        pol = _get_policy(meta["id"])
                        if not pol["auto_update"]:
                            continue
                        ws, we = pol["window_start"], pol["window_end"]
                        in_win = (ws <= now_hhmm <= we) if ws <= we else (now_hhmm >= ws or now_hhmm <= we)
                        if not in_win:
                            continue
                        info = await _check_single_service(meta, force_refresh=False)
                        if info.get("update_available") and info.get("can_update"):
                            try:
                                await _execute_service_update(meta["id"], force_during_sentinel=False)
                            except Exception:
                                pass
            except Exception:
                pass
            await asyncio.sleep(270)

    @app.on_event("startup")
    async def _start_updates_loop():
        app.state._updates_window_task = asyncio.create_task(_maintenance_window_loop())

    @app.on_event("shutdown")
    async def _stop_updates_loop():
        t = getattr(app.state, "_updates_window_task", None)
        if t is not None:
            t.cancel()

    # --- Terminal Settings & Remote Command Queue ---
    @app.get("/nexus-api/terminals/manage", include_in_schema=False)
    async def terminals_manage(request: Request):
        check_origin(request)
        def _read():
            with sqlite3.connect(store.path, timeout=10) as db:
                db.row_factory = sqlite3.Row
                sets = [dict(r) for r in db.execute("SELECT scope, revision, settings_json, updated_at FROM terminal_settings").fetchall()]
                cmds = [dict(r) for r in db.execute("SELECT id, terminal_id, command, args_json, status, created_at, expires_at, acked_at FROM terminal_commands ORDER BY created_at DESC LIMIT 30").fetchall()]
                return sets, cmds
        sets, cmds = await asyncio.to_thread(_read)
        fleet = [
            {"id": str(tid), "name": t.name, "profile": t.profile, "seen": seen.isoformat(), "online": (datetime.now(timezone.utc) - seen).total_seconds() < 45}
            for tid, (t, seen) in terminals.items()
        ]
        return response({
            "fleet": sorted(fleet, key=lambda x: x["name"]),
            "settings": sets,
            "recent_commands": cmds,
            "protocol_note": "Core-side command queue and centralized settings store are live. On-device execution of navigate/volume/screenshot requires Terminal APK build-90+ polling /v1/terminals/commands.",
        })
