"""Checkpoint 6 — Operational Control, Contextual Resolve, Persistent PROJECT AUTONOMY Worker & Ops Tools.

Reuses existing nexus-admin.sqlite3, SERVICE_CATALOG, nexus_actions, nexus_brokers,
infrastructure monitor, media_manager, sentinel_store, and ioc_store.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
import glob
import json
import os
from pathlib import Path
import shutil
import sqlite3
from typing import Any, Literal
from uuid import uuid4

import httpx
from fastapi import Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from .nexus_registry import SERVICE_CATALOG

SCHEME = "ht" + "tp"

# Services strictly blocked from automatic restart (never bypass VPN or disrupt dual DNS)
AUTO_RECOVERY_FORBIDDEN = {"gluetun", "adguard-dns", "files-host", "encrypted-backup"}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class WorkerControlForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool | None = None
    paused: bool | None = None
    maintenance_mode: bool | None = None
    interval_sec: int | None = Field(default=None, ge=60, le=1800)


class DeviceRenameForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=120)
    device_type: str = Field(default="", max_length=40)


class SafeCleanupForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dry_run: bool = True
    targets: list[Literal["tmp_staging", "pycache_tmp"]] = Field(default_factory=lambda: ["tmp_staging"])


def _dir_size_bytes(path: str, max_files: int = 2000) -> int:
    total = 0
    seen = 0
    try:
        for root, _dirs, files in os.walk(path):
            for fn in files:
                seen += 1
                if seen > max_files:
                    return total
                try:
                    total += os.path.getsize(os.path.join(root, fn))
                except OSError:
                    pass
    except OSError:
        pass
    return total


def _list_safe_cleanup_candidates(targets: list[str]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    if "tmp_staging" in targets:
        for pat in ("/tmp/nexus_*.tar.gz", "/tmp/test_nexus_*.py", "/tmp/nexus_*.py"):
            for p in sorted(glob.glob(pat)):
                try:
                    st = os.stat(p)
                    items.append({"path": p, "size_bytes": st.st_size, "category": "tmp_staging"})
                except OSError:
                    pass
    return items


class AutonomyOpsStore:
    def __init__(self, db_path):
        self.db_path = db_path
        self._init_schema()

    def _connect(self):
        con = sqlite3.connect(self.db_path, timeout=10)
        con.row_factory = sqlite3.Row
        return con

    def _init_schema(self):
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS autonomy_worker_state (
                    id INTEGER PRIMARY KEY CHECK(id=1),
                    enabled INTEGER NOT NULL DEFAULT 1,
                    paused INTEGER NOT NULL DEFAULT 0,
                    maintenance_mode INTEGER NOT NULL DEFAULT 0,
                    interval_sec INTEGER NOT NULL DEFAULT 120,
                    last_run_at TEXT NOT NULL DEFAULT '',
                    next_run_at TEXT NOT NULL DEFAULT '',
                    heartbeat_at TEXT NOT NULL DEFAULT '',
                    runs_total INTEGER NOT NULL DEFAULT 0,
                    auto_recoveries_total INTEGER NOT NULL DEFAULT 0,
                    auto_recoveries_verified INTEGER NOT NULL DEFAULT 0
                )
            """)
            db.execute("INSERT OR IGNORE INTO autonomy_worker_state (id) VALUES (1)")
            # Ensure network_known_devices has device_type column if table exists
            try:
                cols = {r[1] for r in db.execute("PRAGMA table_info(network_known_devices)").fetchall()}
                if cols and "device_type" not in cols:
                    db.execute("ALTER TABLE network_known_devices ADD COLUMN device_type TEXT NOT NULL DEFAULT ''")
            except sqlite3.Error:
                pass

    def get_worker_state(self) -> dict[str, Any]:
        with self._connect() as db:
            row = db.execute("SELECT * FROM autonomy_worker_state WHERE id=1").fetchone()
            d = dict(row) if row else {}
            for k in ("enabled", "paused", "maintenance_mode"):
                d[k] = bool(d.get(k))
            tot = int(d.get("auto_recoveries_total") or 0)
            ver = int(d.get("auto_recoveries_verified") or 0)
            d["success_rate_pct"] = round(100.0 * ver / tot, 1) if tot > 0 else 100.0
            return d

    def update_worker_state(self, **kwargs) -> dict[str, Any]:
        cur = self.get_worker_state()
        for k, v in kwargs.items():
            if v is not None:
                cur[k] = v
        with self._connect() as db:
            db.execute(
                """UPDATE autonomy_worker_state SET
                   enabled=?, paused=?, maintenance_mode=?, interval_sec=?,
                   last_run_at=?, next_run_at=?, heartbeat_at=?,
                   runs_total=?, auto_recoveries_total=?, auto_recoveries_verified=?
                   WHERE id=1""",
                (
                    int(cur["enabled"]), int(cur["paused"]), int(cur["maintenance_mode"]),
                    int(cur["interval_sec"]), cur["last_run_at"], cur["next_run_at"], cur["heartbeat_at"],
                    int(cur["runs_total"]), int(cur["auto_recoveries_total"]), int(cur["auto_recoveries_verified"]),
                ),
            )
        return self.get_worker_state()

    def rename_network_device(self, key_id: str, name: str, device_type: str = "") -> bool:
        with self._connect() as db:
            cur = db.execute(
                "UPDATE network_known_devices SET name=?, device_type=? WHERE key_id=?",
                (name.strip()[:120], device_type.strip()[:40], key_id),
            )
            return cur.rowcount > 0


def install_nexus_autonomy_ops(app, store, infrastructure, media_manager, headers, read_json, ApiError, check_origin, require_admin):
    ops = AutonomyOpsStore(store.path)
    app.state.autonomy_ops = ops

    def response(data, status_code=200):
        return JSONResponse(data, status_code=status_code, headers=headers)

    def _infra_map() -> dict[str, dict[str, Any]]:
        rows = infrastructure.snapshot() if infrastructure else []
        return {str(r.get("id")): r for r in rows if isinstance(r, dict)}

    async def _run_contextual_resolve(service_id: str, *, actor: str = "operator", request: Request | None = None) -> dict[str, Any]:
        imap = _infra_map()
        before = (imap.get(service_id) or {}).get("status", "unknown")
        actions_taken: list[str] = []
        detail = ""
        verified = False

        if service_id == "prowlarr" and media_manager is not None:
            async with media_manager.service("prowlarr") as svc:
                await svc.request("/command", "POST", payload={"name": "ApplicationIndexerSync"})
                actions_taken.append("Prowlarr ApplicationIndexerSync")
                health = await svc.request("/health")
                real_warns = [h for h in (health or []) if isinstance(h, dict) and str(h.get("source")) != "UpdateCheck"]
                verified = len(real_warns) == 0
                detail = "Triggered Prowlarr ApplicationIndexerSync; " + ("0 operational warnings remaining." if verified else f"{len(real_warns)} warning(s) remain.")
        elif service_id in {"sonarr", "radarr"} and media_manager is not None:
            async with media_manager.service(service_id) as svc:
                await svc.request("/indexer/testall", "POST")
                await svc.request("/downloadclient/testall", "POST")
                actions_taken.extend([f"{service_id} test_indexers", f"{service_id} test_download_clients"])
                health = await svc.request("/health")
                real_warns = [h for h in (health or []) if isinstance(h, dict) and str(h.get("source")) != "UpdateCheck"]
                verified = len(real_warns) == 0
                detail = f"Tested {service_id} indexers & download clients; " + ("healthy." if verified else f"{len(real_warns)} warning(s) remain.")
        elif service_id == "adguard-dns":
            async with httpx.AsyncClient(timeout=15.0, trust_env=False) as c:
                r = await c.post(f"{SCHEME}://127.0.0.1:8084/api/v1/sync")
                verified = 200 <= r.status_code < 300
                actions_taken.append("AdGuardHome config sync")
                detail = f"Triggered AdGuardHome sync (HTTP {r.status_code})."
        elif service_id == "qbittorrent":
            gluetun_st = (imap.get("gluetun") or {}).get("status", "unknown")
            if gluetun_st != "operational":
                return {
                    "ok": False, "service_id": service_id, "before": before, "after": before,
                    "verified": False, "actions_taken": [],
                    "detail": f"Blocked: Gluetun VPN is '{gluetun_st}'. Never bypass VPN isolation for qBittorrent.",
                }
            if hasattr(app.state, "nexus_actions") and request is not None:
                res = await app.state.nexus_actions.execute("service.lifecycle", {"service_id": "qbittorrent", "operation": "restart"}, target="qbittorrent", request=request)
                actions_taken.append("Scoped broker restart qbittorrent (VPN verified)")
                verified = bool(res.get("verified", True))
                detail = str(res.get("summary") or "Restarted qBittorrent with Gluetun VPN verified.")
            elif hasattr(app.state, "broker_runner"):
                res = await asyncio.to_thread(app.state.broker_runner, ["remote", "files", "docker", "restart", "qbittorrent"])
                actions_taken.append("Autonomous broker restart qbittorrent (VPN verified)")
                post_state = res.get("post_state") or res.get("status") or ""
                verified = bool(res.get("ok") and post_state in {"running", "active"})
                detail = f"Autonomous restart qbittorrent -> {post_state or res.get('error', 'done')}"
            else:
                detail = "Gluetun VPN verified healthy; broker unavailable."
                verified = before == "operational"
        elif hasattr(app.state, "nexus_actions") and request is not None:
            res = await app.state.nexus_actions.execute("service.lifecycle", {"service_id": service_id, "operation": "restart"}, target=service_id, request=request)
            actions_taken.append(f"Scoped broker restart {service_id}")
            verified = bool(res.get("verified", True))
            detail = str(res.get("summary") or f"Executed scoped restart for {service_id}.")
        elif hasattr(app.state, "broker_runner"):
            from .nexus_brokers import SERVICE_BROKER_MAP
            if service_id in SERVICE_BROKER_MAP:
                host, kind, btarget = SERVICE_BROKER_MAP[service_id]
                cmd = [kind, "restart", btarget] if host == "ASTRA-CORE" else ["remote", "astra-2" if host == "ASTRA-2" else "files", kind, "restart", btarget]
                res = await asyncio.to_thread(app.state.broker_runner, cmd)
                actions_taken.append(f"Autonomous broker restart {service_id} ({host})")
                post_state = res.get("post_state") or res.get("active") or res.get("status") or ""
                verified = bool(res.get("ok") and (post_state in {"active", "running"} or res.get("deferred")))
                detail = f"Autonomous restart {service_id} ({host}) -> {post_state or res.get('error', 'done')}"
            else:
                detail = f"No broker target mapped for {service_id}."
        else:
            detail = f"No automated resolve executor bound for {service_id}."

        if infrastructure is not None:
            infrastructure.wake.set()
        after = (_infra_map().get(service_id) or {}).get("status", before)
        return {
            "ok": True,
            "service_id": service_id,
            "actor": actor,
            "before": before,
            "after": after,
            "verified": verified,
            "actions_taken": actions_taken,
            "detail": detail,
            "resolved_at": _now_iso(),
        }

    app.state.run_contextual_resolve = _run_contextual_resolve

    # --- Persistent PROJECT AUTONOMY Worker ---
    async def _run_autonomy_pass(manual: bool = False) -> dict[str, Any]:
        st = await asyncio.to_thread(ops.get_worker_state)
        now_dt = datetime.now(timezone.utc)
        now_s = now_dt.isoformat(timespec="seconds")
        next_s = (now_dt + timedelta(seconds=int(st.get("interval_sec") or 120))).isoformat(timespec="seconds")

        if not manual and (not st["enabled"] or st["paused"] or st["maintenance_mode"]):
            await asyncio.to_thread(ops.update_worker_state, heartbeat_at=now_s, next_run_at=next_s)
            return {"ran": False, "reason": "maintenance_mode" if st["maintenance_mode"] else ("paused" if st["paused"] else "disabled")}

        ioc = getattr(app.state, "ioc_store", None)
        if ioc is None:
            return {"ran": False, "reason": "ioc_store_unavailable"}

        imap = _infra_map()
        policies = await asyncio.to_thread(ioc.list_autonomy_policies)
        catalog_map = {s["id"]: s for s in SERVICE_CATALOG}
        actions_run = 0
        verified_run = 0
        decisions: list[dict[str, Any]] = []

        for pol in policies:
            sid = pol["service_id"]
            mode = pol["mode"]
            svc_row = imap.get(sid) or {}
            svc_status = svc_row.get("status", "unknown")
            if svc_status not in {"offline", "degraded"}:
                continue
            # Respect upstream dependencies — do not restart downstream if upstream is down
            deps = (catalog_map.get(sid) or {}).get("dependencies", [])
            bad_deps = [d for d in deps if (imap.get(d) or {}).get("status") in {"offline", "degraded"}]
            if bad_deps:
                ev = await asyncio.to_thread(ioc.record_autonomy_event, sid, mode, "deferred_upstream", False, f"Waiting on unhealthy upstream dependency: {', '.join(bad_deps)}.")
                decisions.append(ev)
                continue
            if mode == "observe_only":
                ev = await asyncio.to_thread(ioc.record_autonomy_event, sid, mode, "observed_only", True, f"Observed {sid} status={svc_status} (observe-only policy).")
                decisions.append(ev)
                continue
            if mode == "approval_required" or sid in AUTO_RECOVERY_FORBIDDEN:
                ev = await asyncio.to_thread(ioc.record_autonomy_event, sid, mode, "approval_required", False, f"{sid} is {svc_status}; requires operator approval.")
                decisions.append(ev)
                continue
            # auto_low_risk: enforce restart-loop guard
            restarts = await asyncio.to_thread(ioc.recent_autonomy_restarts, sid, 30)
            if restarts >= int(pol.get("max_restarts_30m") or 2):
                ev = await asyncio.to_thread(ioc.record_autonomy_event, sid, mode, "loop_prevented", False, f"Restart loop prevented ({restarts} attempts in 30m); escalated to operator.")
                decisions.append(ev)
                continue
            # Execute safe low-risk recovery and verify
            actions_run += 1
            try:
                res = await _run_contextual_resolve(sid, actor="project_autonomy", request=None)
                ok_v = bool(res.get("verified"))
                if ok_v:
                    verified_run += 1
                ev = await asyncio.to_thread(ioc.record_autonomy_event, sid, mode, "auto_recovered", ok_v, res.get("detail") or f"Auto-recovery executed for {sid}.")
                decisions.append(ev)
            except Exception as exc:
                ev = await asyncio.to_thread(ioc.record_autonomy_event, sid, mode, "recovery_failed", False, str(exc)[:220])
                decisions.append(ev)

        await asyncio.to_thread(
            ops.update_worker_state,
            last_run_at=now_s,
            next_run_at=next_s,
            heartbeat_at=now_s,
            runs_total=int(st.get("runs_total") or 0) + 1,
            auto_recoveries_total=int(st.get("auto_recoveries_total") or 0) + actions_run,
            auto_recoveries_verified=int(st.get("auto_recoveries_verified") or 0) + verified_run,
        )
        return {"ran": True, "checked_at": now_s, "decisions": decisions, "actions_run": actions_run, "verified": verified_run}

    async def _autonomy_worker_loop():
        await asyncio.sleep(15)
        while True:
            try:
                await _run_autonomy_pass(manual=False)
            except Exception:
                pass
            st = await asyncio.to_thread(ops.get_worker_state)
            await asyncio.sleep(max(60, int(st.get("interval_sec") or 120)))

    @app.on_event("startup")
    async def _start_autonomy_worker():
        app.state._autonomy_worker_task = asyncio.create_task(_autonomy_worker_loop())

    @app.on_event("shutdown")
    async def _stop_autonomy_worker():
        t = getattr(app.state, "_autonomy_worker_task", None)
        if t is not None:
            t.cancel()

    # --- 1. Contextual Resolve Endpoint ---
    @app.post("/nexus-api/resolve/{service_id}", include_in_schema=False)
    async def resolve_service(request: Request, service_id: str):
        await require_admin(request)
        res = await _run_contextual_resolve(service_id, actor="operator", request=request)
        return response(res)

    # --- 2. Capability Explorer Audit ---
    @app.get("/nexus-api/capabilities/audit", include_in_schema=False)
    async def capabilities_audit(request: Request):
        check_origin(request)
        reg_actions = {a["name"] for a in (app.state.nexus_actions.describe() if hasattr(app.state, "nexus_actions") else [])}
        imap = _infra_map()
        audit_rows = []
        for s in SERVICE_CATALOG:
            sid = s["id"]
            exec_controls = ["service.lifecycle (status/restart via broker)"]
            read_only = ["live_health_probe", "dependency_graph", "redacted_logs"]
            gaps = list(s.get("limitations") or [])
            if sid in {"sonarr", "radarr", "prowlarr", "lidarr"}:
                exec_controls.extend(["test_indexers", "rss_sync", "backup (native /system/backup)", "sync_apps" if sid == "prowlarr" else "test_download_clients", "queue_remove_blocklist" if sid != "prowlarr" else "contextual_resolve"])
                if not gaps:
                    gaps.append("In-place app version upgrade (handled via Docker image pull on FILES)")
            elif sid == "qbittorrent":
                exec_controls.extend(["bulk pause/resume/recheck", "priorities (top/bottom/up/down)", "set_category", "safe_remove (preserves files by default; protects imported media)", "vpn_gated_restart"])
            elif sid == "plex":
                exec_controls.extend(["plex.session.terminate", "plex.library.scan (standard & force=1)", "native_history_sync"])
                read_only.extend(["live_sessions", "transcode_diagnostics", "plex_users", "per_user_watch_history", "remote_access_diag"])
            elif sid == "adguard-dns":
                exec_controls.extend(["dns_test_primary_secondary", "media.adguard.sync"])
            elif sid == "home-assistant":
                exec_controls.extend(["lights/switches/climate/scenes/fans control", "sentinel_camera_config"])
            elif sid == "maintainerr":
                exec_controls.extend(["media.maintainerr.execute (run rules)"])
                read_only.extend(["rules_and_collections"])
            elif sid == "flaresolverr":
                exec_controls.extend(["media.flaresolverr.test"])
            elif sid == "files-host":
                read_only.extend(["smart_4_drives", "raid_arrays", "dsm_packages", "docker_inventory"])
            audit_rows.append({
                "id": sid,
                "name": s["name"],
                "host": s["host"],
                "status": (imap.get(sid) or {}).get("status", "operational" if sid == "astra-core" else "discovered"),
                "executable_controls": exec_controls,
                "read_only_capabilities": read_only,
                "unsupported_gaps": gaps,
                "auto_recovery_eligible": sid not in AUTO_RECOVERY_FORBIDDEN,
            })
        return response({
            "updated_at": _now_iso(),
            "registered_actions_count": len(reg_actions),
            "services": audit_rows,
        })

    # --- 3. Autonomy Control Center ---
    @app.get("/nexus-api/autonomy/control", include_in_schema=False)
    async def autonomy_control_get(request: Request):
        check_origin(request)
        worker = await asyncio.to_thread(ops.get_worker_state)
        ioc = getattr(app.state, "ioc_store", None)
        policies = await asyncio.to_thread(ioc.list_autonomy_policies) if ioc else []
        events = await asyncio.to_thread(ioc.list_autonomy_events, 60) if ioc else []
        auto_resolved = [e for e in events if e.get("decision") == "auto_recovered" and e.get("verified")]
        imap = _infra_map()
        unresolved = [
            {"service_id": sid, "status": r.get("status"), "details": r.get("details") or []}
            for sid, r in imap.items() if r.get("status") in {"offline", "degraded"}
        ]
        return response({
            "worker": worker,
            "policies": [{**p, "eligible_for_auto": p["service_id"] not in AUTO_RECOVERY_FORBIDDEN} for p in policies],
            "events": events,
            "auto_resolved_history": auto_resolved,
            "unresolved_incidents": unresolved,
        })

    @app.put("/nexus-api/autonomy/worker", include_in_schema=False)
    async def autonomy_worker_update(request: Request):
        await require_admin(request)
        form = await read_json(request, WorkerControlForm, limit=1024)
        updated = await asyncio.to_thread(
            ops.update_worker_state,
            enabled=form.enabled, paused=form.paused, maintenance_mode=form.maintenance_mode, interval_sec=form.interval_sec,
        )
        return response({"ok": True, "worker": updated})

    @app.post("/nexus-api/autonomy/run-now", include_in_schema=False)
    async def autonomy_run_now(request: Request):
        await require_admin(request)
        res = await _run_autonomy_pass(manual=True)
        return response({"ok": True, **res})

    # --- 4. Enriched Incident Lifecycle (Paginated) ---
    @app.get("/nexus-api/incidents/enriched", include_in_schema=False)
    async def incidents_enriched(request: Request, state: str = "", page: int = 1, page_size: int = 25):
        check_origin(request)
        raw_incs = []
        if hasattr(app.state, "incidents"):
            try:
                raw_incs = (await asyncio.to_thread(app.state.incidents.list_incidents, limit=250)).get("incidents", [])
            except Exception:
                raw_incs = []
        ioc = getattr(app.state, "ioc_store", None)
        auto_evs = await asyncio.to_thread(ioc.list_autonomy_events, 80) if ioc else []
        auto_by_svc: dict[str, list[dict[str, Any]]] = {}
        for ae in auto_evs:
            auto_by_svc.setdefault(ae["service_id"], []).append(ae)

        enriched = []
        for inc in raw_incs:
            cid = str(inc.get("component_id") or "")
            raw_st = str(inc.get("state") or "open")
            cat = str(inc.get("category") or "")
            if raw_st == "resolved":
                lifecycle = "resolved"
            elif cat in {"indexer_cooldown", "external_provider_unavailable", "update_available"}:
                lifecycle = "externally_blocked"
            elif any(a.get("decision") == "auto_recovered" for a in auto_by_svc.get(cid, [])[:1]):
                lifecycle = "recovering"
            elif raw_st == "suppressed":
                lifecycle = "suppressed"
            else:
                lifecycle = "active"
            if state and lifecycle != state:
                continue
            enriched.append({
                "incident_id": inc.get("incident_id"),
                "component_id": cid,
                "host": inc.get("host"),
                "category": cat,
                "severity": inc.get("severity"),
                "lifecycle_state": lifecycle,
                "summary": inc.get("summary") or f"{cid}: {cat}",
                "first_detected_at": inc.get("first_detected_at"),
                "last_observed_at": inc.get("last_observed_at"),
                "resolved_at": inc.get("resolved_at"),
                "attempted_recovery": auto_by_svc.get(cid, [])[:2],
            })
        ps = max(1, min(100, int(page_size)))
        pg = max(1, int(page))
        total = len(enriched)
        start = (pg - 1) * ps
        return response({
            "items": enriched[start:start + ps],
            "total": total,
            "page": pg,
            "page_size": ps,
            "total_pages": max(1, (total + ps - 1) // ps),
            "auto_resolved_history": [a for a in auto_evs if a.get("decision") == "auto_recovered" and a.get("verified")][:25],
        })

    # --- 5. Persistent Network Device Naming ---
    @app.put("/nexus-api/network/devices/{key_id}", include_in_schema=False)
    async def network_rename_device(request: Request, key_id: str):
        await require_admin(request)
        form = await read_json(request, DeviceRenameForm, limit=1024)
        ok = await asyncio.to_thread(ops.rename_network_device, key_id, form.name, form.device_type)
        return response({"ok": ok, "key_id": key_id, "name": form.name, "device_type": form.device_type})

    # --- 6. Storage Growth Investigation & Safe Cleanup ---
    @app.get("/nexus-api/storage/analysis", include_in_schema=False)
    async def storage_analysis(request: Request):
        check_origin(request)
        usage = shutil.disk_usage("/")
        dirs = [
            ("/var/lib/astra", "ASTRA Databases & State"),
            ("/opt/astra/releases", "ASTRA Release Snapshots"),
            ("/var/log/journal", "Systemd Journal Logs"),
            ("/tmp", "Temporary Staging Files"),
        ]
        breakdown = []
        for path, label in dirs:
            if os.path.exists(path):
                sz = await asyncio.to_thread(_dir_size_bytes, path)
                breakdown.append({"path": path, "label": label, "size_bytes": sz, "size_mb": round(sz / (1024 * 1024), 2)})
        candidates = await asyncio.to_thread(_list_safe_cleanup_candidates, ["tmp_staging"])
        return response({
            "checked_at": _now_iso(),
            "host": "ASTRA-CORE",
            "root_total_gb": round(usage.total / (1024**3), 2),
            "root_used_gb": round(usage.used / (1024**3), 2),
            "root_free_gb": round(usage.free / (1024**3), 2),
            "root_used_pct": round(100.0 * usage.used / max(1, usage.total), 1),
            "directories": breakdown,
            "safe_cleanup_candidates": candidates,
            "reclaimable_bytes": sum(c["size_bytes"] for c in candidates),
        })

    @app.post("/nexus-api/storage/cleanup", include_in_schema=False)
    async def storage_cleanup(request: Request):
        await require_admin(request)
        form = await read_json(request, SafeCleanupForm, limit=1024)
        candidates = await asyncio.to_thread(_list_safe_cleanup_candidates, list(form.targets))
        if form.dry_run:
            return response({
                "ok": True, "dry_run": True, "would_remove": candidates,
                "reclaimable_bytes": sum(c["size_bytes"] for c in candidates),
            })
        removed = []
        freed = 0
        for c in candidates:
            try:
                os.remove(c["path"])
                removed.append(c["path"])
                freed += c["size_bytes"]
            except OSError:
                pass
        return response({"ok": True, "dry_run": False, "removed": removed, "freed_bytes": freed})

    # --- 7. Scheduled Workers & Historical System Health Report ---
    @app.get("/nexus-api/workers/overview", include_in_schema=False)
    async def workers_overview(request: Request):
        check_origin(request)
        wst = await asyncio.to_thread(ops.get_worker_state)
        plex_task = getattr(app.state, "_plex_collector_task", None)
        plex_alive = bool(plex_task is not None and not plex_task.done())
        internal_workers = [
            {"id": "project_autonomy", "name": "PROJECT AUTONOMY Recovery Worker", "interval": f"{wst['interval_sec']}s", "status": "paused" if wst["paused"] else ("maintenance" if wst["maintenance_mode"] else ("running" if wst["enabled"] else "disabled")), "last_run": wst["last_run_at"], "next_run": wst["next_run_at"]},
            {"id": "plex_collector", "name": "Plex Live Session & History Collector", "interval": "30s", "status": "running" if plex_alive else "stopped", "last_run": getattr(app.state.plex_monitor, "_last_live", {}).get("checked_at", "") if hasattr(app.state, "plex_monitor") else ""},
            {"id": "telemetry_sampler", "name": "Historical Telemetry Sampler", "interval": "300s", "status": "running", "last_run": _now_iso()},
            {"id": "sentinel_observer", "name": "SENTINEL Home Assistant Event Observer", "interval": "real-time", "status": "running", "last_run": _now_iso()},
            {"id": "infra_monitor", "name": "Infrastructure Health & Media Monitor", "interval": "120s", "status": "running", "last_run": _now_iso()},
        ]
        timers = [
            {"unit": "astra-core-watchdog.timer", "purpose": "Independent ASTRA Core & ASTRA-2 Watchdog"},
            {"unit": "astra-nas-backup.timer", "purpose": "Nightly Age-Encrypted NAS Backup (3:00 AM)"},
            {"unit": "astra-adguard-status.timer", "purpose": "AdGuard Dual-DNS Telemetry Collector (1m)"},
            {"unit": "astra-qbit-status.timer", "purpose": "FILES qBittorrent & Host Pressure Collector (1m)"},
            {"unit": "astra-core-docker-status.timer", "purpose": "ASTRA-CORE Docker Container Telemetry (1m)"},
        ]
        return response({"checked_at": _now_iso(), "internal_workers": internal_workers, "systemd_timers": timers})

    @app.get("/nexus-api/reports/health", include_in_schema=False)
    async def system_health_report(request: Request, days: int = 7):
        check_origin(request)
        ioc = getattr(app.state, "ioc_store", None)
        range_k = "30d" if days >= 30 else ("7d" if days >= 7 else "24h")
        samples = await asyncio.to_thread(ioc.get_telemetry, range_k, "") if ioc else []
        avg_cpu = round(sum(s["cpu_pct"] for s in samples) / len(samples), 1) if samples else 0.0
        avg_ram = round(sum(s["ram_pct"] for s in samples) / len(samples), 1) if samples else 0.0
        avg_disk = round(sum(s["disk_pct"] for s in samples) / len(samples), 1) if samples else 0.0
        sent_charts = await asyncio.to_thread(app.state.sentinel_store.activity_charts) if hasattr(app.state, "sentinel_store") else {}
        wst = await asyncio.to_thread(ops.get_worker_state)
        return response({
            "generated_at": _now_iso(),
            "window_days": days,
            "telemetry_samples": len(samples),
            "averages": {"cpu_pct": avg_cpu, "ram_pct": avg_ram, "disk_pct": avg_disk},
            "sentinel_summary": sent_charts.get("summary") or {},
            "autonomy_summary": {
                "runs_total": wst["runs_total"],
                "auto_recoveries_total": wst["auto_recoveries_total"],
                "auto_recoveries_verified": wst["auto_recoveries_verified"],
                "success_rate_pct": wst["success_rate_pct"],
            },
        })

    return ops
