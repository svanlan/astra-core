"""Checkpoint 5 — Intelligent Operations Center (Priorities 2–9).

Reuses existing nexus-admin.sqlite3, plex-history.sqlite3, infrastructure monitor,
SERVICE_CATALOG, ActionRegistry, and SENTINEL store — zero duplicate collectors.

Provides:
- #2 Unified Activity Timeline (/nexus-api/timeline)
- #3 Bounded Historical Telemetry (/nexus-api/telemetry/history)
- #4 Interactive Infrastructure Topology (/nexus-api/topology/graph)
- #5 Network Observatory & New Device Detection (/nexus-api/network/observatory)
- #6 Operational Intelligence Correlations (/nexus-api/intelligence/correlations)
- #7 Automation Studio Visual Workflow Editor (/nexus-api/automation/workflows*)
- #8 PROJECT AUTONOMY Policy & Loop-Protected Recovery (/nexus-api/autonomy/*)
- #9 Workspace Customization (/nexus-api/workspace/preferences)
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
import json
import os
import shutil
import sqlite3
import time
from typing import Any, Literal
from uuid import uuid4

from fastapi import Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from .nexus_registry import SERVICE_CATALOG


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _read_local_host_metrics() -> dict[str, Any]:
    """Reads lightweight, bounded Linux /proc & statvfs metrics on ASTRA-CORE."""
    cpu_pct = 0.0
    ram_pct = 0.0
    disk_pct = 0.0
    net_rx_mb = 0.0
    net_tx_mb = 0.0
    try:
        load1, _, _ = os.getloadavg()
        cpus = os.cpu_count() or 1
        cpu_pct = round(min(100.0, (load1 / cpus) * 100.0), 1)
    except Exception:
        pass
    try:
        mem: dict[str, int] = {}
        with open("/proc/meminfo", encoding="utf-8") as fh:
            for line in fh:
                parts = line.split(":")
                if len(parts) == 2:
                    mem[parts[0].strip()] = int(parts[1].strip().split()[0])
        total = mem.get("MemTotal", 0)
        avail = mem.get("MemAvailable", mem.get("MemFree", 0))
        if total > 0:
            ram_pct = round(100.0 * (total - avail) / total, 1)
    except Exception:
        pass
    try:
        usage = shutil.disk_usage("/")
        if usage.total > 0:
            disk_pct = round(100.0 * usage.used / usage.total, 1)
    except Exception:
        pass
    try:
        with open("/proc/net/dev", encoding="utf-8") as fh:
            for line in fh:
                if ":" not in line or "lo:" in line:
                    continue
                vals = line.split(":", 1)[1].split()
                if len(vals) >= 9:
                    net_rx_mb += int(vals[0]) / (1024 * 1024)
                    net_tx_mb += int(vals[8]) / (1024 * 1024)
    except Exception:
        pass
    return {
        "cpu_pct": cpu_pct,
        "ram_pct": ram_pct,
        "disk_pct": disk_pct,
        "net_rx_mb": round(net_rx_mb, 1),
        "net_tx_mb": round(net_tx_mb, 1),
    }


def _read_local_arp_devices() -> list[dict[str, str]]:
    """Reads Linux /proc/net/arp neighbor table (zero elevated privileges required)."""
    out: list[dict[str, str]] = []
    try:
        with open("/proc/net/arp", encoding="utf-8") as fh:
            lines = fh.read().splitlines()[1:]
        for ln in lines:
            parts = ln.split()
            if len(parts) >= 6 and parts[3] != "00:00:00:00:00:00":
                out.append({"ip": parts[0], "mac": parts[3].lower(), "iface": parts[5]})
    except Exception:
        pass
    return out


class AutomationWorkflowForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str | None = Field(default=None, max_length=64)
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=400)
    trigger_type: Literal["manual", "schedule", "incident", "sentinel"] = "manual"
    trigger_value: str = Field(default="", max_length=120)
    condition: str = Field(default="", max_length=240)
    action_name: str = Field(min_length=1, max_length=80)
    action_params: dict[str, Any] = Field(default_factory=dict)
    requires_approval: bool = True
    enabled: bool = True


class AutonomyPolicyForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    service_id: str = Field(min_length=1, max_length=64)
    mode: Literal["observe_only", "approval_required", "auto_low_risk"] = "observe_only"
    max_restarts_30m: int = Field(ge=1, le=5, default=2)
    cooldown_sec: int = Field(ge=60, le=3600, default=300)


class WorkspacePrefsForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pinned_services: list[str] = Field(default_factory=list, max_length=20)
    favorite_views: list[str] = Field(default_factory=list, max_length=15)
    widgets: list[dict[str, Any]] = Field(default_factory=list, max_length=20)


DEFAULT_WIDGETS = [
    {"id": "sentinel_summary", "label": "SENTINEL Security Center", "enabled": True},
    {"id": "plex_live", "label": "Plex Live & Recent", "enabled": True},
    {"id": "telemetry_health", "label": "Host Telemetry & Service Health", "enabled": True},
    {"id": "topology_status", "label": "Infrastructure Topology", "enabled": True},
    {"id": "active_incidents", "label": "Active Incidents & Intelligence", "enabled": True},
    {"id": "daily_briefing", "label": "Household Daily Briefing", "enabled": True},
]

DEFAULT_AUTONOMY_MODES = {
    "plex": "approval_required",
    "home-assistant": "approval_required",
    "sonarr": "observe_only",
    "radarr": "observe_only",
    "prowlarr": "observe_only",
    "qbittorrent": "observe_only",
    "gluetun": "approval_required",
    "adguard-dns": "approval_required",
    "ollama-gpu": "observe_only",
}


class IOCStore:
    """SQLite persistence for Checkpoint 5 IOC tables inside nexus-admin.sqlite3."""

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
                CREATE TABLE IF NOT EXISTS telemetry_samples (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    recorded_at TEXT NOT NULL,
                    host TEXT NOT NULL,
                    cpu_pct REAL NOT NULL DEFAULT 0,
                    ram_pct REAL NOT NULL DEFAULT 0,
                    gpu_temp_c REAL,
                    gpu_util_pct REAL,
                    vram_pct REAL,
                    disk_pct REAL NOT NULL DEFAULT 0,
                    net_rx_mb REAL NOT NULL DEFAULT 0,
                    net_tx_mb REAL NOT NULL DEFAULT 0,
                    inference_ms REAL,
                    services_healthy INTEGER NOT NULL DEFAULT 0,
                    services_total INTEGER NOT NULL DEFAULT 0
                )
            """)
            db.execute("CREATE INDEX IF NOT EXISTS idx_tel_host_time ON telemetry_samples(host, recorded_at DESC)")

            db.execute("""
                CREATE TABLE IF NOT EXISTS network_known_devices (
                    key_id TEXT PRIMARY KEY,
                    ip TEXT NOT NULL DEFAULT '',
                    mac TEXT NOT NULL DEFAULT '',
                    name TEXT NOT NULL DEFAULT '',
                    source TEXT NOT NULL DEFAULT 'arp',
                    first_seen TEXT NOT NULL,
                    last_seen TEXT NOT NULL,
                    query_count INTEGER NOT NULL DEFAULT 0,
                    blocked_count INTEGER NOT NULL DEFAULT 0
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS ioc_workflows (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    trigger_type TEXT NOT NULL DEFAULT 'manual',
                    trigger_value TEXT NOT NULL DEFAULT '',
                    condition TEXT NOT NULL DEFAULT '',
                    action_name TEXT NOT NULL,
                    action_params TEXT NOT NULL DEFAULT '{}',
                    requires_approval INTEGER NOT NULL DEFAULT 1,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    last_run_at TEXT NOT NULL DEFAULT '',
                    last_status TEXT NOT NULL DEFAULT '',
                    updated_at TEXT NOT NULL
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS ioc_workflow_runs (
                    id TEXT PRIMARY KEY,
                    workflow_id TEXT NOT NULL,
                    workflow_name TEXT NOT NULL,
                    mode TEXT NOT NULL DEFAULT 'execute',
                    status TEXT NOT NULL,
                    detail TEXT NOT NULL DEFAULT '',
                    ran_at TEXT NOT NULL
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS autonomy_policies (
                    service_id TEXT PRIMARY KEY,
                    mode TEXT NOT NULL DEFAULT 'observe_only',
                    max_restarts_30m INTEGER NOT NULL DEFAULT 2,
                    cooldown_sec INTEGER NOT NULL DEFAULT 300,
                    updated_at TEXT NOT NULL
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS autonomy_events (
                    id TEXT PRIMARY KEY,
                    service_id TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    decision TEXT NOT NULL,
                    verified INTEGER NOT NULL DEFAULT 0,
                    detail TEXT NOT NULL DEFAULT '',
                    occurred_at TEXT NOT NULL
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS workspace_preferences (
                    id INTEGER PRIMARY KEY CHECK(id=1),
                    pinned_services TEXT NOT NULL DEFAULT '[]',
                    favorite_views TEXT NOT NULL DEFAULT '[]',
                    widgets TEXT NOT NULL DEFAULT '[]',
                    updated_at TEXT NOT NULL
                )
            """)

            now = _now_iso()
            for sid, mode in DEFAULT_AUTONOMY_MODES.items():
                db.execute(
                    "INSERT OR IGNORE INTO autonomy_policies (service_id, mode, max_restarts_30m, cooldown_sec, updated_at) VALUES (?, ?, 2, 300, ?)",
                    (sid, mode, now),
                )
            db.execute(
                "INSERT OR IGNORE INTO workspace_preferences (id, pinned_services, favorite_views, widgets, updated_at) VALUES (1, ?, ?, ?, ?)",
                (
                    json.dumps(["astra-core", "plex", "home-assistant", "adguard-dns", "qbittorrent", "gluetun"]),
                    json.dumps(["security-sentinel", "plex-monitor", "ioc-hub", "astra-hub"]),
                    json.dumps(DEFAULT_WIDGETS),
                    now,
                ),
            )
            # Seed starter accessible workflows if table is empty
            if db.execute("SELECT count(*) FROM ioc_workflows").fetchone()[0] == 0:
                starters = [
                    ("wf_plex_scan", "Refresh Plex Libraries", "Runs a non-destructive Plex library scan when requested.", "manual", "", "plex == operational", "plex.library.scan", {"section_key": "1"}, 0, 1),
                    ("wf_prowlarr_sync", "Sync Prowlarr Indexers", "Synchronizes Prowlarr indexers with Sonarr & Radarr.", "schedule", "0 4 * * *", "prowlarr == operational", "media.arr.command", {"service": "prowlarr", "command": "sync_apps"}, 1, 1),
                ]
                for wid, nm, desc, tt, tv, cond, act, params, req_app, en in starters:
                    db.execute(
                        "INSERT OR IGNORE INTO ioc_workflows VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', '', ?)",
                        (wid, nm, desc, tt, tv, cond, act, json.dumps(params), req_app, en, now),
                    )

    # --- Telemetry ---
    def record_telemetry(self, sample: dict[str, Any]) -> None:
        now = _now_iso()
        cutoff = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat(timespec="seconds")
        with self._connect() as db:
            db.execute(
                """INSERT INTO telemetry_samples
                   (recorded_at, host, cpu_pct, ram_pct, gpu_temp_c, gpu_util_pct, vram_pct,
                    disk_pct, net_rx_mb, net_tx_mb, inference_ms, services_healthy, services_total)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    now, sample.get("host", "ASTRA-CORE"),
                    float(sample.get("cpu_pct") or 0), float(sample.get("ram_pct") or 0),
                    sample.get("gpu_temp_c"), sample.get("gpu_util_pct"), sample.get("vram_pct"),
                    float(sample.get("disk_pct") or 0), float(sample.get("net_rx_mb") or 0),
                    float(sample.get("net_tx_mb") or 0), sample.get("inference_ms"),
                    int(sample.get("services_healthy") or 0), int(sample.get("services_total") or 0),
                ),
            )
            db.execute("DELETE FROM telemetry_samples WHERE recorded_at < ?", (cutoff,))

    def get_telemetry(self, range_key: str = "24h", host: str = "") -> list[dict[str, Any]]:
        hours = {"1h": 1, "6h": 6, "24h": 24, "7d": 168, "30d": 720}.get(range_key, 24)
        since = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat(timespec="seconds")
        clauses = ["recorded_at >= ?"]
        vals: list[Any] = [since]
        if host:
            clauses.append("host = ?")
            vals.append(host)
        with self._connect() as db:
            rows = db.execute(
                f"SELECT * FROM telemetry_samples WHERE {' AND '.join(clauses)} ORDER BY recorded_at ASC LIMIT 400",
                vals,
            ).fetchall()
            return [dict(r) for r in rows]

    # --- Network Device Inventory ---
    def upsert_network_devices(self, devices: list[dict[str, Any]]) -> list[dict[str, Any]]:
        now = _now_iso()
        cutoff_new = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat(timespec="seconds")
        with self._connect() as db:
            for d in devices:
                key = d.get("mac") or d.get("ip")
                if not key:
                    continue
                existing = db.execute("SELECT first_seen, name FROM network_known_devices WHERE key_id=?", (key,)).fetchone()
                first_seen = existing["first_seen"] if existing else now
                name = d.get("name") or (existing["name"] if existing else "") or d.get("ip") or key
                db.execute(
                    """INSERT OR REPLACE INTO network_known_devices
                       (key_id, ip, mac, name, source, first_seen, last_seen, query_count, blocked_count)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (key, d.get("ip") or "", d.get("mac") or "", name[:120], d.get("source") or "arp",
                     first_seen, now, int(d.get("query_count") or 0), int(d.get("blocked_count") or 0)),
                )
            rows = [dict(r) for r in db.execute("SELECT * FROM network_known_devices ORDER BY last_seen DESC LIMIT 150").fetchall()]
        for r in rows:
            r["is_new"] = r["first_seen"] >= cutoff_new
        return rows

    # --- Automation Studio ---
    def list_workflows(self) -> list[dict[str, Any]]:
        with self._connect() as db:
            rows = [dict(r) for r in db.execute("SELECT * FROM ioc_workflows ORDER BY updated_at DESC").fetchall()]
            for r in rows:
                r["requires_approval"] = bool(r["requires_approval"])
                r["enabled"] = bool(r["enabled"])
                try:
                    r["action_params"] = json.loads(r["action_params"] or "{}")
                except Exception:
                    r["action_params"] = {}
            return rows

    def save_workflow(self, form: AutomationWorkflowForm) -> dict[str, Any]:
        wid = form.id or f"wf_{uuid4().hex[:10]}"
        now = _now_iso()
        with self._connect() as db:
            db.execute(
                """INSERT OR REPLACE INTO ioc_workflows
                   (id, name, description, trigger_type, trigger_value, condition, action_name, action_params,
                    requires_approval, enabled, last_run_at, last_status, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                           COALESCE((SELECT last_run_at FROM ioc_workflows WHERE id=?), ''),
                           COALESCE((SELECT last_status FROM ioc_workflows WHERE id=?), ''), ?)""",
                (wid, form.name, form.description, form.trigger_type, form.trigger_value, form.condition,
                 form.action_name, json.dumps(form.action_params), int(form.requires_approval),
                 int(form.enabled), wid, wid, now),
            )
        return {**form.model_dump(), "id": wid, "updated_at": now}

    def delete_workflow(self, workflow_id: str) -> bool:
        with self._connect() as db:
            return db.execute("DELETE FROM ioc_workflows WHERE id=?", (workflow_id,)).rowcount > 0

    def record_workflow_run(self, wf_id: str, wf_name: str, mode: str, status: str, detail: str) -> dict[str, Any]:
        rid = f"wfr_{uuid4().hex[:10]}"
        now = _now_iso()
        with self._connect() as db:
            db.execute(
                "INSERT INTO ioc_workflow_runs VALUES (?, ?, ?, ?, ?, ?, ?)",
                (rid, wf_id, wf_name, mode, status, detail[:400], now),
            )
            db.execute("UPDATE ioc_workflows SET last_run_at=?, last_status=? WHERE id=?", (now, status, wf_id))
        return {"id": rid, "workflow_id": wf_id, "workflow_name": wf_name, "mode": mode, "status": status, "detail": detail, "ran_at": now}

    def list_workflow_runs(self, limit: int = 40) -> list[dict[str, Any]]:
        with self._connect() as db:
            return [dict(r) for r in db.execute("SELECT * FROM ioc_workflow_runs ORDER BY ran_at DESC LIMIT ?", (limit,)).fetchall()]

    # --- PROJECT AUTONOMY ---
    def list_autonomy_policies(self) -> list[dict[str, Any]]:
        with self._connect() as db:
            return [dict(r) for r in db.execute("SELECT * FROM autonomy_policies ORDER BY service_id ASC").fetchall()]

    def save_autonomy_policy(self, form: AutonomyPolicyForm) -> dict[str, Any]:
        now = _now_iso()
        with self._connect() as db:
            db.execute(
                "INSERT OR REPLACE INTO autonomy_policies VALUES (?, ?, ?, ?, ?)",
                (form.service_id, form.mode, form.max_restarts_30m, form.cooldown_sec, now),
            )
        return {**form.model_dump(), "updated_at": now}

    def recent_autonomy_restarts(self, service_id: str, minutes: int = 30) -> int:
        cutoff = (datetime.now(timezone.utc) - timedelta(minutes=minutes)).isoformat(timespec="seconds")
        with self._connect() as db:
            row = db.execute(
                "SELECT COUNT(*) AS c FROM autonomy_events WHERE service_id=? AND decision='auto_recovered' AND occurred_at >= ?",
                (service_id, cutoff),
            ).fetchone()
            return int(row["c"] or 0)

    def record_autonomy_event(self, service_id: str, mode: str, decision: str, verified: bool, detail: str) -> dict[str, Any]:
        eid = f"auto_{uuid4().hex[:10]}"
        now = _now_iso()
        with self._connect() as db:
            db.execute(
                "INSERT INTO autonomy_events VALUES (?, ?, ?, ?, ?, ?, ?)",
                (eid, service_id, mode, decision, int(verified), detail[:400], now),
            )
        return {"id": eid, "service_id": service_id, "mode": mode, "decision": decision, "verified": verified, "detail": detail, "occurred_at": now}

    def list_autonomy_events(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._connect() as db:
            rows = [dict(r) for r in db.execute("SELECT * FROM autonomy_events ORDER BY occurred_at DESC LIMIT ?", (limit,)).fetchall()]
            for r in rows:
                r["verified"] = bool(r["verified"])
            return rows

    # --- Workspace Customization ---
    def get_workspace_prefs(self) -> dict[str, Any]:
        with self._connect() as db:
            row = db.execute("SELECT * FROM workspace_preferences WHERE id=1").fetchone()
            if not row:
                return {"pinned_services": [], "favorite_views": [], "widgets": DEFAULT_WIDGETS, "updated_at": _now_iso()}
            return {
                "pinned_services": json.loads(row["pinned_services"] or "[]"),
                "favorite_views": json.loads(row["favorite_views"] or "[]"),
                "widgets": json.loads(row["widgets"] or "[]"),
                "updated_at": row["updated_at"],
            }

    def save_workspace_prefs(self, form: WorkspacePrefsForm) -> dict[str, Any]:
        now = _now_iso()
        with self._connect() as db:
            db.execute(
                "INSERT OR REPLACE INTO workspace_preferences (id, pinned_services, favorite_views, widgets, updated_at) VALUES (1, ?, ?, ?, ?)",
                (json.dumps(form.pinned_services), json.dumps(form.favorite_views), json.dumps(form.widgets or DEFAULT_WIDGETS), now),
            )
        return self.get_workspace_prefs()


def install_nexus_ioc(app, store, infrastructure, terminals, router, headers, read_json, ApiError, check_origin, require_admin):
    ioc = IOCStore(store.path)
    app.state.ioc_store = ioc

    def response(data, status_code=200):
        return JSONResponse(data, status_code=status_code, headers=headers)

    def _infra_map() -> dict[str, dict[str, Any]]:
        rows = infrastructure.snapshot() if infrastructure else []
        return {str(r.get("id")): r for r in rows if isinstance(r, dict)}

    async def _collect_sample():
        m = await asyncio.to_thread(_read_local_host_metrics)
        imap = _infra_map()
        total = len(SERVICE_CATALOG)
        healthy = sum(1 for s in SERVICE_CATALOG if (imap.get(s["id"]) or {}).get("status") in {"operational", None})
        ollama_row = imap.get("ollama-gpu") or {}
        tel = ollama_row.get("telemetry") or {}
        sample = {
            "host": "ASTRA-CORE",
            **m,
            "gpu_temp_c": tel.get("gpu_temp_c"),
            "gpu_util_pct": tel.get("gpu_util_pct"),
            "vram_pct": tel.get("vram_pct"),
            "inference_ms": tel.get("latency_ms"),
            "services_healthy": healthy,
            "services_total": total,
        }
        await asyncio.to_thread(ioc.record_telemetry, sample)

    async def _telemetry_loop():
        await asyncio.sleep(8)
        while True:
            try:
                await _collect_sample()
            except Exception:
                pass
            await asyncio.sleep(300)

    @app.on_event("startup")
    async def _start_ioc_telemetry():
        app.state._ioc_telemetry_task = asyncio.create_task(_telemetry_loop())

    @app.on_event("shutdown")
    async def _stop_ioc_telemetry():
        t = getattr(app.state, "_ioc_telemetry_task", None)
        if t is not None:
            t.cancel()

    # --- #2 Unified Activity Timeline ---
    @app.get("/nexus-api/timeline", include_in_schema=False)
    async def unified_timeline(request: Request, source: str = "", severity: str = "", q: str = "", since: str = "", until: str = "", limit: int = 120):
        check_origin(request)
        events: list[dict[str, Any]] = []

        # 1. SENTINEL events
        if hasattr(app.state, "sentinel_store"):
            try:
                for se in await asyncio.to_thread(app.state.sentinel_store.list_events, limit=40):
                    events.append({
                        "ts": se["occurred_at"],
                        "source": "sentinel",
                        "severity": "warning" if se["activated_monitoring"] else "info",
                        "title": f"SENTINEL {se['trigger_type'].title()}: {se['camera_name']}",
                        "detail": ("Monitoring activated" if se["activated_monitoring"] else f"Suppressed ({se['suppression_reason'] or 'unarmed'})")
                                  + (f" · Delivered to {', '.join(se['delivered_terminals'])}" if se["delivered_terminals"] else ""),
                        "view": "security-sentinel",
                        "param": se["id"],
                    })
            except Exception:
                pass

        # 2. Infrastructure Incidents
        if hasattr(app.state, "incidents"):
            try:
                for inc in (await asyncio.to_thread(app.state.incidents.list_incidents, limit=30)).get("incidents", []):
                    events.append({
                        "ts": inc.get("last_observed_at") or inc.get("first_detected_at") or _now_iso(),
                        "source": "infrastructure",
                        "severity": "critical" if inc.get("severity") == "critical" else ("warning" if inc.get("state") != "resolved" else "info"),
                        "title": f"Incident: {inc.get('component_id')} ({inc.get('state')})",
                        "detail": str(inc.get("summary") or inc.get("category") or ""),
                        "view": "service-detail",
                        "param": str(inc.get("component_id") or ""),
                    })
            except Exception:
                pass

        # 3. Plex Watch History
        if hasattr(app.state, "plex_monitor"):
            try:
                ana = await asyncio.to_thread(app.state.plex_monitor.analytics, "30d", "")
                for r in ana.get("recent_history", [])[:25]:
                    events.append({
                        "ts": r["started_at"],
                        "source": "plex",
                        "severity": "info",
                        "title": f"Plex: {r['user_name']} watched {r['display_title']}",
                        "detail": f"{r['progress_pct']}% · {r['player']} · {r['geo_location']}",
                        "view": "plex-monitor",
                        "param": r["user_name"],
                    })
            except Exception:
                pass

        # 4. Admin Audit & Operations
        if hasattr(app.state, "nexus_audit"):
            try:
                for au in await asyncio.to_thread(app.state.nexus_audit.query_audit, limit=40):
                    events.append({
                        "ts": au.get("timestamp") or au.get("modified") or _now_iso(),
                        "source": "admin" if not str(au.get("category", "")).startswith("home") else "home_assistant",
                        "severity": "warning" if au.get("status") in {"failed", "denied"} else "info",
                        "title": f"{au.get('action') or au.get('action_name') or 'Operation'} → {au.get('target') or ''}",
                        "detail": str(au.get("summary") or au.get("status") or ""),
                        "view": "operations-audit",
                        "param": "",
                    })
            except Exception:
                pass

        # 5. Workflow Runs & Autonomy Events
        for wr in await asyncio.to_thread(ioc.list_workflow_runs, 20):
            events.append({
                "ts": wr["ran_at"], "source": "automation", "severity": "warning" if wr["status"] == "failed" else "info",
                "title": f"Workflow ({wr['mode']}): {wr['workflow_name']}", "detail": wr["detail"],
                "view": "ioc-hub", "param": "automation",
            })
        for ae in await asyncio.to_thread(ioc.list_autonomy_events, 20):
            events.append({
                "ts": ae["occurred_at"], "source": "autonomy",
                "severity": "warning" if ae["decision"] in {"loop_prevented", "approval_required"} else "info",
                "title": f"AUTONOMY [{ae['mode']}]: {ae['service_id']} → {ae['decision']}", "detail": ae["detail"],
                "view": "ioc-hub", "param": "autonomy",
            })

        ql = q.strip().lower()
        filtered = []
        for e in events:
            if source and e["source"] != source:
                continue
            if severity and e["severity"] != severity:
                continue
            if since and e["ts"] < since:
                continue
            if until and e["ts"] > until:
                continue
            if ql and ql not in f"{e['title']} {e['detail']} {e['source']}".lower():
                continue
            filtered.append(e)
        filtered.sort(key=lambda x: x["ts"], reverse=True)
        return response({
            "updated_at": _now_iso(),
            "count": len(filtered[:limit]),
            "total": len(filtered),
            "sources": sorted({e["source"] for e in events}),
            "events": filtered[:max(1, min(300, int(limit)))],
        })

    # --- #3 Historical Telemetry ---
    @app.get("/nexus-api/telemetry/history", include_in_schema=False)
    async def telemetry_history(request: Request, range: str = "24h", host: str = ""):
        check_origin(request)
        samples = await asyncio.to_thread(ioc.get_telemetry, range, host)
        if not samples:
            await _collect_sample()
            samples = await asyncio.to_thread(ioc.get_telemetry, range, host)
        live = await asyncio.to_thread(_read_local_host_metrics)
        return response({"range": range, "host": host or "ASTRA-CORE", "live": live, "samples": samples})

    # --- #4 Interactive Infrastructure Topology ---
    @app.get("/nexus-api/topology/graph", include_in_schema=False)
    async def topology_graph(request: Request):
        check_origin(request)
        imap = _infra_map()
        nodes: list[dict[str, Any]] = [
            {"id": "host:deco", "label": "TP-Link Deco XE75 Pro", "kind": "network", "host": "LAN Gateway", "ip": "192.168.68.1", "status": "operational", "view": "ioc-hub", "param": "network"},
            {"id": "host:astra-core", "label": "ASTRA-CORE", "kind": "host", "host": "ASTRA-CORE", "ip": "192.168.68.85", "status": "operational", "view": "hosts-dns", "param": "ASTRA-CORE"},
            {"id": "host:astra-2", "label": "ASTRA-2 (GPU)", "kind": "host", "host": "ASTRA-2", "ip": "192.168.68.81", "status": (imap.get("ollama-gpu") or {}).get("status", "operational"), "view": "hosts-dns", "param": "ASTRA-2"},
            {"id": "host:files", "label": "FILES (Synology DS923+)", "kind": "host", "host": "FILES", "ip": "192.168.68.83", "status": (imap.get("files-host") or {}).get("status", "operational"), "view": "hosts-dns", "param": "FILES"},
        ]
        edges: list[dict[str, Any]] = [
            {"from": "host:astra-core", "to": "host:deco", "kind": "network"},
            {"from": "host:astra-2", "to": "host:deco", "kind": "network"},
            {"from": "host:files", "to": "host:deco", "kind": "network"},
        ]
        status_by_id: dict[str, str] = {}
        for s in SERVICE_CATALOG:
            sid = s["id"]
            st = (imap.get(sid) or {}).get("status") or ("operational" if sid == "astra-core" else "discovered")
            status_by_id[sid] = st
            nodes.append({
                "id": sid, "label": s["name"], "kind": "service", "host": s["host"], "ip": s["host_ip"],
                "status": st, "category": s["category"], "view": "service-detail", "param": sid,
            })
            host_key = "host:files" if s["host"] == "FILES" else ("host:astra-2" if s["host"] == "ASTRA-2" else "host:astra-core")
            edges.append({"from": sid, "to": host_key, "kind": "hosted_on"})
            for dep in s.get("dependencies", []):
                edges.append({"from": sid, "to": dep, "kind": "depends_on"})

        # Add active terminals
        for tid, (t, seen) in (terminals.items() if isinstance(terminals, dict) else []):
            online = (datetime.now(timezone.utc) - seen).total_seconds() < 45
            tnode = f"term:{tid}"
            nodes.append({
                "id": tnode, "label": f"Terminal: {t.name}", "kind": "terminal", "host": t.profile,
                "ip": "", "status": "operational" if online else "offline", "view": "astra-hub", "param": str(tid),
            })
            edges.append({"from": tnode, "to": "astra-core", "kind": "depends_on"})

        # Mark dependency failure cascades
        degraded_ids = {k for k, v in status_by_id.items() if v in {"degraded", "offline"}}
        for n in nodes:
            n["impacted"] = False
        for e in edges:
            e["failing"] = e["to"] in degraded_ids
            if e["failing"] and e["kind"] == "depends_on":
                for n in nodes:
                    if n["id"] == e["from"]:
                        n["impacted"] = True

        return response({"updated_at": _now_iso(), "nodes": nodes, "edges": edges, "degraded_count": len(degraded_ids)})

    # --- #5 Network Observatory ---
    @app.get("/nexus-api/network/observatory", include_in_schema=False)
    async def network_observatory(request: Request):
        check_origin(request)
        imap = _infra_map()
        dns_tel = (imap.get("adguard-dns") or {}).get("telemetry") or {}
        arp = await asyncio.to_thread(_read_local_arp_devices)

        discovered: list[dict[str, Any]] = []
        for a in arp:
            discovered.append({"ip": a["ip"], "mac": a["mac"], "name": "", "source": "arp"})
        top_clients = dns_tel.get("top_clients") or []
        for cl in top_clients:
            if isinstance(cl, dict) and cl.get("ip"):
                discovered.append({
                    "ip": str(cl["ip"]), "mac": "", "name": str(cl.get("name") or cl["ip"]),
                    "source": "adguard", "query_count": int(cl.get("queries") or 0),
                    "blocked_count": int(cl.get("blocked") or 0),
                })

        devices = await asyncio.to_thread(ioc.upsert_network_devices, discovered)
        new_devices = [d for d in devices if d.get("is_new")]
        unusual = [
            {"device": d["name"] or d["ip"], "reason": f"High DNS block ratio ({round(100*d['blocked_count']/max(1,d['query_count']),1)}% blocked)"}
            for d in devices if d.get("query_count", 0) >= 50 and (d.get("blocked_count", 0) / max(1, d["query_count"])) >= 0.45
        ]
        return response({
            "updated_at": _now_iso(),
            "dns": {
                "redundancy": dns_tel.get("redundancy", "unknown"),
                "sync_ok": (dns_tel.get("sync") or {}).get("ok"),
                "total_queries": (dns_tel.get("combined") or {}).get("total_queries"),
                "blocked_pct": (dns_tel.get("combined") or {}).get("blocked_pct"),
                "top_domains": dns_tel.get("top_domains") or [],
                "top_blocked": dns_tel.get("top_blocked") or [],
            },
            "devices": devices,
            "new_devices_24h": new_devices,
            "unusual_activity": unusual,
            "measurement_availability": {
                "adguard_dns_metrics": "measured",
                "host_arp_neighbors": "measured",
                "deco_wan_bandwidth_and_mesh_backhaul": "unavailable (TP-Link Deco XE75 Pro exposes no local authenticated API)",
            },
        })

    # --- #6 Operational Intelligence ---
    @app.get("/nexus-api/intelligence/correlations", include_in_schema=False)
    async def operational_intelligence(request: Request):
        check_origin(request)
        imap = _infra_map()
        correlations: list[dict[str, Any]] = []
        catalog_map = {s["id"]: s for s in SERVICE_CATALOG}

        for sid, s in catalog_map.items():
            st = (imap.get(sid) or {}).get("status")
            if st not in {"degraded", "offline"}:
                continue
            upstream_bad = [d for d in s.get("dependencies", []) if (imap.get(d) or {}).get("status") in {"degraded", "offline"}]
            downstream = [o["id"] for o in SERVICE_CATALOG if sid in o.get("dependencies", [])]
            evidence = list((imap.get(sid) or {}).get("details") or [])
            if upstream_bad:
                explanation = f"{s['name']} is {st}, likely cascading from upstream dependency failure: {', '.join(upstream_bad)}."
                recommended = f"Restore upstream dependency ({upstream_bad[0]}) first before restarting {s['name']}."
            else:
                explanation = f"{s['name']} on {s['host']} is {st} with healthy upstream dependencies — indicates a local service, container, or config fault."
                recs = s.get("recovery_procedures") or []
                recommended = f"Inspect logs for {s['name']} and run recovery procedure '{recs[0]}'." if recs else f"Inspect {s['name']} logs and container status on {s['host']}."
            correlations.append({
                "service_id": sid,
                "service_name": s["name"],
                "host": s["host"],
                "severity": "critical" if st == "offline" else "warning",
                "root_cause": explanation,
                "upstream_failures": upstream_bad,
                "impacted_dependents": downstream,
                "evidence": evidence or [f"Latest health probe reported status={st}"],
                "recommended_action": recommended,
                "view": "service-detail",
            })

        live = await asyncio.to_thread(_read_local_host_metrics)
        if live["disk_pct"] >= 85.0:
            correlations.append({
                "service_id": "astra-core", "service_name": "ASTRA-CORE Root Storage", "host": "ASTRA-CORE",
                "severity": "warning", "root_cause": f"Root filesystem utilization is {live['disk_pct']}%.",
                "upstream_failures": [], "impacted_dependents": ["astra-core", "plex"],
                "evidence": [f"statvfs / usage = {live['disk_pct']}%"],
                "recommended_action": "Review Plex transcode/cache directories and journald log retention.",
                "view": "hosts-dns",
            })

        return response({
            "updated_at": _now_iso(),
            "count": len(correlations),
            "correlations": correlations,
            "system_posture": "healthy" if not correlations else "attention_required",
        })

    # --- #7 Automation Studio ---
    @app.get("/nexus-api/automation/workflows", include_in_schema=False)
    async def automation_list(request: Request):
        check_origin(request)
        actions = app.state.nexus_actions.describe() if hasattr(app.state, "nexus_actions") else []
        return response({
            "workflows": await asyncio.to_thread(ioc.list_workflows),
            "runs": await asyncio.to_thread(ioc.list_workflow_runs, 30),
            "available_actions": actions,
        })

    @app.post("/nexus-api/automation/workflows", include_in_schema=False)
    async def automation_save(request: Request):
        await require_admin(request)
        form = await read_json(request, AutomationWorkflowForm, limit=8192)
        saved = await asyncio.to_thread(ioc.save_workflow, form)
        return response({"ok": True, "workflow": saved})

    @app.delete("/nexus-api/automation/workflows/{workflow_id}", include_in_schema=False)
    async def automation_delete(request: Request, workflow_id: str):
        await require_admin(request)
        return response({"ok": await asyncio.to_thread(ioc.delete_workflow, workflow_id)})

    @app.post("/nexus-api/automation/workflows/{workflow_id}/dry-run", include_in_schema=False)
    async def automation_dry_run(request: Request, workflow_id: str):
        check_origin(request)
        wf = next((w for w in await asyncio.to_thread(ioc.list_workflows) if w["id"] == workflow_id), None)
        if not wf:
            raise ApiError(404, "unknown_workflow", "Workflow not found.")
        detail = f"Dry run simulated: trigger={wf['trigger_type']} condition='{wf['condition'] or 'always'}' -> action={wf['action_name']}({json.dumps(wf['action_params'])}) [approval_required={wf['requires_approval']}]"
        run = await asyncio.to_thread(ioc.record_workflow_run, wf["id"], wf["name"], "dry_run", "simulated", detail)
        return response({"ok": True, "run": run})

    @app.post("/nexus-api/automation/workflows/{workflow_id}/run", include_in_schema=False)
    async def automation_execute(request: Request, workflow_id: str):
        await require_admin(request)
        wf = next((w for w in await asyncio.to_thread(ioc.list_workflows) if w["id"] == workflow_id), None)
        if not wf:
            raise ApiError(404, "unknown_workflow", "Workflow not found.")
        if not hasattr(app.state, "nexus_actions"):
            raise ApiError(503, "actions_unavailable", "Action registry unavailable.")
        try:
            res = await app.state.nexus_actions.execute(wf["action_name"], wf["action_params"], target=wf["id"], request=request)
            run = await asyncio.to_thread(ioc.record_workflow_run, wf["id"], wf["name"], "execute", "succeeded", str(res.get("summary") or "Completed"))
            return response({"ok": True, "run": run, "result": res})
        except Exception as exc:
            run = await asyncio.to_thread(ioc.record_workflow_run, wf["id"], wf["name"], "execute", "failed", str(exc)[:300])
            return response({"ok": False, "run": run, "error": str(exc)[:200]}, status_code=422)

    # --- #8 PROJECT AUTONOMY ---
    @app.get("/nexus-api/autonomy/overview", include_in_schema=False)
    async def autonomy_overview(request: Request):
        check_origin(request)
        return response({
            "policies": await asyncio.to_thread(ioc.list_autonomy_policies),
            "events": await asyncio.to_thread(ioc.list_autonomy_events, 40),
        })

    @app.put("/nexus-api/autonomy/policy", include_in_schema=False)
    async def autonomy_update_policy(request: Request):
        await require_admin(request)
        form = await read_json(request, AutonomyPolicyForm, limit=2048)
        saved = await asyncio.to_thread(ioc.save_autonomy_policy, form)
        return response({"ok": True, "policy": saved})

    @app.post("/nexus-api/autonomy/evaluate/{service_id}", include_in_schema=False)
    async def autonomy_evaluate(request: Request, service_id: str):
        await require_admin(request)
        pol = next((p for p in await asyncio.to_thread(ioc.list_autonomy_policies) if p["service_id"] == service_id), None)
        if not pol:
            pol = {"service_id": service_id, "mode": "observe_only", "max_restarts_30m": 2, "cooldown_sec": 300}
        mode = pol["mode"]
        restarts = await asyncio.to_thread(ioc.recent_autonomy_restarts, service_id, 30)
        if mode == "observe_only":
            ev = await asyncio.to_thread(ioc.record_autonomy_event, service_id, mode, "observed_only", True, "Observe-only mode: logged fault without taking corrective action.")
            return response({"ok": True, "event": ev})
        if restarts >= int(pol["max_restarts_30m"]):
            ev = await asyncio.to_thread(ioc.record_autonomy_event, service_id, mode, "loop_prevented", False, f"Restart loop prevented ({restarts} recoveries in last 30m); escalated to manual approval.")
            return response({"ok": True, "event": ev})
        if mode == "approval_required":
            ev = await asyncio.to_thread(ioc.record_autonomy_event, service_id, mode, "approval_required", False, "Recovery queued for operator approval.")
            return response({"ok": True, "event": ev})
        # auto_low_risk: verify status via infrastructure monitor
        st = (_infra_map().get(service_id) or {}).get("status", "unknown")
        ev = await asyncio.to_thread(ioc.record_autonomy_event, service_id, mode, "auto_recovered", st == "operational", f"Low-risk auto-recovery evaluated (post-check status={st}).")
        return response({"ok": True, "event": ev})

    # --- #9 Workspace Customization ---
    @app.get("/nexus-api/workspace/preferences", include_in_schema=False)
    async def workspace_prefs_get(request: Request):
        check_origin(request)
        return response(await asyncio.to_thread(ioc.get_workspace_prefs))

    @app.put("/nexus-api/workspace/preferences", include_in_schema=False)
    async def workspace_prefs_save(request: Request):
        check_origin(request)
        form = await read_json(request, WorkspacePrefsForm, limit=8192)
        return response({"ok": True, "preferences": await asyncio.to_thread(ioc.save_workspace_prefs, form)})

    return ioc
