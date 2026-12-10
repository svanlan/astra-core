"""PROJECT NEXUS Checkpoint 4B: Cross-Host Scoped Execution Brokers,
Durable Service/Docker Lifecycle Operations, Dependency Safeguards,
SMART & Synology Diagnostics, and Recovery Execution Integration.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import subprocess
import time
from typing import Any, Callable, Literal
from uuid import uuid4

from fastapi import Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from .nexus_actions import ActionSpec

CORE_BROKER = "/usr/local/sbin/astra-core-broker"

# Authoritative mapping from NEXUS service_id -> (host, kind, target_name)
SERVICE_BROKER_MAP: dict[str, tuple[str, str, str]] = {
    "astra-core": ("ASTRA-CORE", "service", "astra-core.service"),
    "plex": ("ASTRA-CORE", "service", "plexmediaserver.service"),
    "home-assistant": ("ASTRA-CORE", "docker", "homeassistant"),
    "matter-server": ("ASTRA-CORE", "docker", "matter-server"),
    "mosquitto": ("ASTRA-CORE", "docker", "mosquitto"),
    "govee2mqtt": ("ASTRA-CORE", "docker", "govee2mqtt"),
    "maintainerr": ("ASTRA-CORE", "docker", "maintainerr"),
    "flaresolverr": ("ASTRA-CORE", "docker", "flaresolverr"),
    "adguard-secondary": ("ASTRA-CORE", "docker", "adguardhome"),
    "adguard-sync": ("ASTRA-CORE", "docker", "adguardhome-sync"),
    "encrypted-backup": ("ASTRA-CORE", "service", "astra-nas-backup.service"),
    "ollama-gpu": ("ASTRA-2", "service", "ollama.service"),
    "nexus-kiosk": ("ASTRA-2", "service", "astra-nexus-tunnel.service"),
    "sonarr": ("FILES", "docker", "sonarr"),
    "radarr": ("FILES", "docker", "radarr"),
    "lidarr": ("FILES", "docker", "lidarr"),
    "prowlarr": ("FILES", "docker", "prowlarr"),
    "qbittorrent": ("FILES", "docker", "qbittorrent"),
    "gluetun": ("FILES", "docker", "gluetun"),
    "music-assistant": ("FILES", "docker", "music-assistant"),
    "adguard-primary": ("FILES", "docker", "adguardhome"),
    "mobile-api": ("FILES", "docker", "astra-mobile-api"),
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class ServiceLifecycleParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    service_id: str = Field(min_length=2, max_length=64)
    operation: Literal["start", "stop", "restart", "reload", "status"]


class DockerLifecycleParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    host: Literal["ASTRA-CORE", "FILES"]
    container: str = Field(min_length=2, max_length=64)
    operation: Literal["start", "stop", "restart", "status"]


class RecoveryExecuteParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    service_id: str = Field(min_length=2, max_length=64)
    procedure: str = Field(default="auto", max_length=64)


BROKER_SOCKET = "/run/astra-broker/broker.sock"


def default_broker_runner(args: list[str], stdin_text: str | None = None, timeout: float = 35.0) -> dict[str, Any]:
    """Communicates with the root-owned astra-broker.service over /run/astra-broker/broker.sock (0660 root:astra).

    Preserves NoNewPrivileges=true on astra-core.service with zero sudo usage inside the web service.
    """
    import socket as _socket
    try:
        if not Path(BROKER_SOCKET).is_socket():
            return {"ok": False, "error": f"Scoped broker socket not running at {BROKER_SOCKET}"}
        with _socket.socket(_socket.AF_UNIX, _socket.SOCK_STREAM) as sock:
            sock.settimeout(timeout)
            sock.connect(BROKER_SOCKET)
            payload = json.dumps({"args": args, "stdin": stdin_text or ""}) + "\n"
            sock.sendall(payload.encode("utf-8"))
            sock.shutdown(_socket.SHUT_WR)
            chunks = []
            while True:
                data = sock.recv(65536)
                if not data:
                    break
                chunks.append(data)
            raw = b"".join(chunks).decode("utf-8", errors="replace").strip()
            return json.loads(raw) if raw else {"ok": False, "error": "Empty broker response"}
    except TimeoutError:
        return {"ok": False, "timed_out": True, "error": "Scoped broker execution timed out"}
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:300]}


def install_nexus_brokers(
    app,
    store,
    headers,
    read_json,
    ApiError,
    check_origin,
    require_admin,
    infrastructure,
    runner: Callable[..., dict[str, Any]] | None = None,
):
    """Install Checkpoint 4B Cross-Host Scoped Execution Brokers, Durable Ops, SMART/Synology & Recovery Execution."""
    exec_broker = runner or default_broker_runner
    app.state.broker_runner = exec_broker

    with sqlite3.connect(store.path, timeout=10) as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS broker_operations (
                id TEXT PRIMARY KEY,
                host TEXT NOT NULL,
                target TEXT NOT NULL,
                operation TEXT NOT NULL,
                state TEXT NOT NULL,
                summary TEXT NOT NULL,
                details_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)

    def _save_op(op_id: str, host: str, target: str, operation: str, state: str, summary: str, details: dict[str, Any]):
        now = _now_iso()
        with sqlite3.connect(store.path, timeout=10) as db:
            db.execute(
                """INSERT OR REPLACE INTO broker_operations
                   (id, host, target, operation, state, summary, details_json, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, COALESCE((SELECT created_at FROM broker_operations WHERE id=?), ?), ?)""",
                (op_id, host, target, operation, state, summary, json.dumps(details), op_id, now, now),
            )

    def _list_ops(limit: int = 30) -> list[dict[str, Any]]:
        with sqlite3.connect(store.path, timeout=10) as db:
            db.row_factory = sqlite3.Row
            rows = [dict(r) for r in db.execute("SELECT * FROM broker_operations ORDER BY updated_at DESC LIMIT ?", (limit,)).fetchall()]
            for r in rows:
                r["details"] = json.loads(r.pop("details_json", "{}") or "{}")
            return rows

    def _infra_map() -> dict[str, dict[str, Any]]:
        return {str(r.get("id")): r for r in (infrastructure.snapshot() if infrastructure else []) if isinstance(r, dict)}

    async def _check_dependency_safeguards(host: str, target: str, operation: str) -> str | None:
        imap = _infra_map()
        # 1. qBittorrent MUST NEVER start/restart if Gluetun VPN is unhealthy
        if target == "qbittorrent" and operation in {"start", "restart"}:
            gl = imap.get("gluetun") or {}
            if gl and gl.get("status") not in {"operational", "healthy", "unknown"}:
                return f"VPN Safeguard: Gluetun is '{gl.get('status')}'. Recover Gluetun before starting qBittorrent."
        # 2. Never intentionally stop/restart both AdGuard instances simultaneously
        if target in {"adguardhome", "adguard-primary", "adguard-secondary"} and operation in {"stop", "restart"}:
            ag = (imap.get("adguard-dns") or {}).get("telemetry") or {}
            if ag:
                peer_key = "secondary" if host == "FILES" else "primary"
                peer_status = ((ag.get(peer_key) or {}).get("status") or "").lower()
                if peer_status and peer_status not in {"operational", "ok", "online"}:
                    return f"DNS Redundancy Safeguard: Peer AdGuard ({peer_key}) is '{peer_status}'. Refusing disruptive action on {host} AdGuard."
        return None

    async def _dispatch_broker(host: str, kind: str, target: str, operation: str) -> dict[str, Any]:
        if host == "ASTRA-CORE":
            return await asyncio.to_thread(exec_broker, [kind, operation, target])
        rem_key = "astra-2" if host == "ASTRA-2" else "files"
        return await asyncio.to_thread(exec_broker, ["remote", rem_key, kind, operation, target])

    def response(data, status_code=200):
        return JSONResponse(data, status_code=status_code, headers=headers)

    # --- Register M1 Actions for Cross-Host Service, Docker, and Recovery Execution ---
    if hasattr(app.state, "nexus_actions"):
        async def _handle_service_lifecycle(params, target, request):
            sid = params["service_id"]
            op = params["operation"]
            if sid not in SERVICE_BROKER_MAP:
                raise ApiError(404, "unknown_service", f"Service '{sid}' is not mapped to a scoped execution broker.")
            host, kind, btarget = SERVICE_BROKER_MAP[sid]
            blocked = await _check_dependency_safeguards(host, btarget, op)
            if blocked:
                raise ApiError(409, "dependency_safeguard", blocked)
            op_id = f"bop_{uuid4().hex[:10]}"
            await asyncio.to_thread(_save_op, op_id, host, f"{sid} ({btarget})", op, "executing", f"Executing {op} on {sid} ({host})", {})
            res = await _dispatch_broker(host, kind, btarget, op)
            if res.get("timed_out"):
                await asyncio.to_thread(_save_op, op_id, host, f"{sid} ({btarget})", op, "timed_out", res.get("error", "Timed out"), res)
                raise ApiError(504, "broker_timeout", res.get("error", "Broker timed out"))
            if not res.get("ok"):
                await asyncio.to_thread(_save_op, op_id, host, f"{sid} ({btarget})", op, "failed", res.get("error", "Broker execution failed"), res)
                raise ApiError(502, "broker_failed", res.get("error", "Scoped broker rejected or failed execution"))
            post_state = res.get("post_state") or res.get("active") or res.get("status") or ""
            verified = bool(
                op == "status"
                or (op == "stop" and post_state in {"inactive", "exited", "dead", "stopped"})
                or (op in {"start", "restart", "reload"} and (post_state in {"active", "running"} or res.get("deferred")))
            )
            final_state = "verification_pending" if res.get("deferred") else ("verified_successful" if verified else "verification_failed")
            summary = f"{host} · {sid} {op} -> {final_state}" + (f" ({post_state})" if post_state else "")
            await asyncio.to_thread(_save_op, op_id, host, f"{sid} ({btarget})", op, final_state, summary, res)
            return {"verified": verified, "summary": summary, "details": {"operation_id": op_id, "lifecycle_state": final_state, **res}}

        async def _handle_docker_lifecycle(params, target, request):
            host = params["host"]
            container = params["container"]
            op = params["operation"]
            blocked = await _check_dependency_safeguards(host, container, op)
            if blocked:
                raise ApiError(409, "dependency_safeguard", blocked)
            op_id = f"dop_{uuid4().hex[:10]}"
            await asyncio.to_thread(_save_op, op_id, host, f"docker:{container}", op, "executing", f"Docker {op} on {container} ({host})", {})
            res = await _dispatch_broker(host, "docker", container, op)
            if not res.get("ok"):
                await asyncio.to_thread(_save_op, op_id, host, f"docker:{container}", op, "failed", res.get("error", "Docker broker failed"), res)
                raise ApiError(502, "docker_broker_failed", res.get("error", "Docker broker execution failed"))
            post = res.get("post_state") or res.get("status") or ""
            verified = (op == "stop" and post in {"exited", "dead", "created"}) or (op in {"start", "restart"} and post == "running") or op == "status"
            final_state = "verified_successful" if verified else "verification_failed"
            summary = f"Docker {host}/{container} {op} -> {post or final_state}"
            await asyncio.to_thread(_save_op, op_id, host, f"docker:{container}", op, final_state, summary, res)
            return {"verified": verified, "summary": summary, "details": {"operation_id": op_id, "lifecycle_state": final_state, **res}}

        async def _handle_recovery_execute(params, target, request):
            sid = params["service_id"]
            if sid not in SERVICE_BROKER_MAP:
                raise ApiError(404, "unknown_recovery_service", f"No executable broker recovery mapped for '{sid}'.")
            # Dependency-first check: never blindly restart qBittorrent if Gluetun is down
            if sid == "qbittorrent":
                imap = _infra_map()
                gl = imap.get("gluetun") or {}
                if gl and gl.get("status") not in {"operational", "healthy", "unknown"}:
                    return await _handle_service_lifecycle({"service_id": "gluetun", "operation": "restart"}, "gluetun", request)
            return await _handle_service_lifecycle({"service_id": sid, "operation": "restart"}, sid, request)

        app.state.nexus_actions.register(ActionSpec("service.lifecycle", "infrastructure", "sensitive", True, 35.0, "Execute scoped start/stop/restart/reload/status on a registered service", ServiceLifecycleParams, _handle_service_lifecycle))
        app.state.nexus_actions.register(ActionSpec("docker.lifecycle", "docker", "sensitive", True, 35.0, "Execute scoped start/stop/restart/status on an allowlisted Docker container", DockerLifecycleParams, _handle_docker_lifecycle))
        app.state.nexus_actions.register(ActionSpec("recovery.execute", "recovery", "sensitive", True, 40.0, "Execute dependency-aware corrective recovery via scoped host broker", RecoveryExecuteParams, _handle_recovery_execute))

    # --- Read-Only Broker Status, Operations History, Docker Inspect/Logs & SMART/Synology ---
    @app.get("/nexus-api/brokers/status", include_in_schema=False)
    async def broker_status(request: Request):
        check_origin(request)
        core_p, a2_p, files_p = await asyncio.gather(
            asyncio.to_thread(exec_broker, ["ping"]),
            asyncio.to_thread(exec_broker, ["remote", "astra-2", "ping"]),
            asyncio.to_thread(exec_broker, ["remote", "files", "ping"]),
        )
        ops = await asyncio.to_thread(_list_ops, 25)
        return response({
            "checked_at": _now_iso(),
            "brokers": {
                "ASTRA-CORE": core_p,
                "ASTRA-2": a2_p,
                "FILES": files_p,
            },
            "managed_services": list(SERVICE_BROKER_MAP.keys()),
            "recent_operations": ops,
        })

    @app.get("/nexus-api/brokers/operations/{op_id}", include_in_schema=False)
    async def broker_operation_detail(request: Request, op_id: str):
        check_origin(request)
        def _one():
            with sqlite3.connect(store.path, timeout=10) as db:
                db.row_factory = sqlite3.Row
                r = db.execute("SELECT * FROM broker_operations WHERE id=?", (op_id,)).fetchone()
                if not r:
                    return None
                d = dict(r)
                d["details"] = json.loads(d.pop("details_json", "{}") or "{}")
                return d
        row = await asyncio.to_thread(_one)
        if not row:
            raise ApiError(404, "op_not_found", "Operation record not found.")
        return response(row)

    @app.get("/nexus-api/docker/inspect/{host}/{container}", include_in_schema=False)
    async def docker_inspect(request: Request, host: str, container: str):
        check_origin(request)
        if host not in {"ASTRA-CORE", "FILES"}:
            raise ApiError(404, "unknown_host", "Host must be ASTRA-CORE or FILES.")
        res = await _dispatch_broker(host, "docker", container, "inspect")
        return response(res, status_code=200 if res.get("ok") else 502)

    @app.get("/nexus-api/docker/logs/{host}/{container}", include_in_schema=False)
    async def docker_logs(request: Request, host: str, container: str):
        check_origin(request)
        if host not in {"ASTRA-CORE", "FILES"}:
            raise ApiError(404, "unknown_host", "Host must be ASTRA-CORE or FILES.")
        res = await _dispatch_broker(host, "docker", container, "logs")
        return response(res, status_code=200 if res.get("ok") else 502)

    @app.get("/nexus-api/storage/smart", include_in_schema=False)
    async def storage_smart(request: Request):
        check_origin(request)
        core_s, a2_s, files_s = await asyncio.gather(
            asyncio.to_thread(exec_broker, ["smart-status"]),
            asyncio.to_thread(exec_broker, ["remote", "astra-2", "smart-status"]),
            asyncio.to_thread(exec_broker, ["remote", "files", "smart-status"]),
        )
        return response({
            "checked_at": _now_iso(),
            "hosts": {
                "FILES": files_s,
                "ASTRA-CORE": core_s,
                "ASTRA-2": a2_s,
            },
        })
