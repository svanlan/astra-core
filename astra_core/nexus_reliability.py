"""Centralized NEXUS Reliability Guardian: Surface Registry, E2E Health Verification,
Bounded Dependency-Aware Self-Healing, Frontend Telemetry & Incident Integration.
"""
from __future__ import annotations

import asyncio
from contextlib import closing, contextmanager
from datetime import datetime, timezone
import json
import sqlite3
import time
from typing import Any
from uuid import uuid4

from fastapi import Request
from pydantic import BaseModel, ConfigDict, Field

GUARDIAN_INTERVAL_SECONDS = 60
REPAIR_COOLDOWN_SECONDS = 300
REPAIR_WINDOW_SECONDS = 1800
MAX_REPAIRS_PER_WINDOW = 3
FRONTEND_ERROR_TTL_SECONDS = 600
MAX_EVENTS = 500
MAX_REPAIRS = 300
MAX_FRONTEND_REPORTS = 200

# Services that must NEVER be automatically restarted without explicit operator approval
AUTO_RECOVERY_FORBIDDEN = frozenset({
    "gluetun",
    "astra-core",
    "core-service",
    "nexus-backend",
    "home-assistant",
    "adguard-dns",
    "encrypted-backup",
    "vault",
})


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _parse_ts(value: Any) -> float | None:
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str) and value:
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
        except ValueError:
            return None
    return None


# =========================================================================
# COMPREHENSIVE NEXUS SURFACE & DEPENDENCY REGISTRY
# =========================================================================
NEXUS_SURFACE_REGISTRY: list[dict[str, Any]] = [
    {
        "id": "command-center",
        "label": "Live Operations (Command Center)",
        "group": "COMMAND CENTER",
        "tabs": ["overview"],
        "widgets": ["requires-attention", "plex-card", "household-card", "transfers-vpn-dns", "astra-summary", "timeline"],
        "endpoints": ["/nexus-api/command-center", "/nexus-api/status"],
        "collectors": ["infrastructure_monitor", "plex_poll_loop"],
        "dependencies": ["core-db", "infrastructure", "plex_monitor", "home-assistant"],
        "freshness_sec": 120,
        "admin_only": False,
        "critical": True,
    },
    {
        "id": "ioc-hub",
        "label": "Intelligent Ops (IOC)",
        "group": "COMMAND CENTER",
        "tabs": ["overview", "actions", "incidents", "autonomy"],
        "widgets": ["ioc-summary", "action-queue", "incident-feed", "autonomy-status"],
        "endpoints": ["/nexus-api/ioc/overview"],
        "collectors": ["infrastructure_monitor", "autonomy_worker"],
        "dependencies": ["core-db", "incidents", "autonomy_ops"],
        "freshness_sec": 180,
        "admin_only": False,
        "critical": True,
    },
    {
        "id": "overview",
        "label": "System Topology",
        "group": "COMMAND CENTER",
        "tabs": ["topology", "utilization", "pipeline", "music"],
        "widgets": ["kpi-grid", "topology-svg", "priority-alerts", "recent-activity", "performance-trends", "workload-donut"],
        "endpoints": ["/nexus-api/status", "/nexus-api/aegis"],
        "collectors": ["infrastructure_monitor"],
        "dependencies": ["core-db", "infrastructure"],
        "freshness_sec": 120,
        "admin_only": False,
        "critical": True,
    },
    {
        "id": "home-command",
        "label": "Home Command",
        "group": "HOME ASSISTANT",
        "tabs": ["rooms", "climate", "scenes"],
        "widgets": ["climate-strip", "room-controls"],
        "endpoints": ["/nexus-api/home/overview"],
        "collectors": ["infrastructure_monitor"],
        "dependencies": ["home-assistant"],
        "freshness_sec": 180,
        "admin_only": False,
        "critical": False,
    },
    {
        "id": "ha-entities",
        "label": "All Entities",
        "group": "HOME ASSISTANT",
        "tabs": ["entities"],
        "widgets": ["entity-table", "attribute-inspector"],
        "endpoints": ["/nexus-api/home/entities"],
        "collectors": [],
        "dependencies": ["home-assistant"],
        "freshness_sec": 300,
        "admin_only": False,
        "critical": False,
    },
    {
        "id": "plex-monitor",
        "label": "Plex & Analytics",
        "group": "MEDIA & TRANSFERS",
        "tabs": ["live-sessions", "remote-access", "libraries", "viewer-analytics", "transcode-diagnostics", "accounts", "user-history"],
        "widgets": ["plex-kpis", "live-sessions", "remote-access", "libraries", "viewer-analytics", "transcode-hw", "plex-accounts", "user-history-table"],
        "endpoints": [
            "/nexus-api/plex/sessions",
            "/nexus-api/plex/remote-access",
            "/nexus-api/plex/analytics",
            "/nexus-api/plex/libraries",
            "/nexus-api/plex/transcode-diagnostics",
            "/nexus-api/plex/users",
            "/nexus-api/plex/user-history",
        ],
        "collectors": ["plex_poll_loop"],
        "dependencies": ["core-db", "plex_monitor"],
        "freshness_sec": 90,
        "admin_only": False,
        "critical": True,
    },
    {
        "id": "media-hub",
        "label": "Media & Transfers",
        "group": "MEDIA & TRANSFERS",
        "tabs": ["queue", "calendar", "services"],
        "widgets": ["sonarr", "radarr", "prowlarr", "qbittorrent", "gluetun", "music-assistant"],
        "endpoints": ["/nexus-api/media/overview"],
        "collectors": ["infrastructure_monitor"],
        "dependencies": ["infrastructure", "sonarr", "radarr", "prowlarr", "qbittorrent", "gluetun"],
        "freshness_sec": 240,
        "admin_only": False,
        "critical": True,
    },
    {
        "id": "security-sentinel",
        "label": "Security & SENTINEL",
        "group": "SECURITY & SENTINEL",
        "tabs": ["sentinel", "audit"],
        "widgets": ["sentinel-status", "camera-zones"],
        "endpoints": ["/nexus-api/sentinel/overview"],
        "collectors": [],
        "dependencies": ["core-db", "home-assistant"],
        "freshness_sec": 300,
        "admin_only": False,
        "critical": False,
    },
    {
        "id": "astra-hub",
        "label": "ASTRA Workspace",
        "group": "ASTRA MANAGEMENT",
        "tabs": ["direct", "devices", "deployment", "relay", "cortex", "clock", "intelligence", "personality", "knowledge", "life"],
        "widgets": ["astra-direct", "terminal-fleet", "deployment-center", "relay-admin", "cortex-admin", "clock-admin"],
        "endpoints": ["/nexus-api/terminals/manage", "/nexus-api/relay", "/nexus-api/cortex", "/nexus-api/clock"],
        "collectors": [],
        "dependencies": ["core-db"],
        "freshness_sec": 300,
        "admin_only": False,
        "critical": True,
    },
    {
        "id": "knowledge-center",
        "label": "Knowledge Center",
        "group": "ASTRA MANAGEMENT",
        "tabs": ["documents", "memory-jobs"],
        "widgets": ["knowledge-table"],
        "endpoints": ["/nexus-admin/documents"],
        "collectors": [],
        "dependencies": ["core-db"],
        "freshness_sec": 600,
        "admin_only": True,
        "critical": False,
    },
    {
        "id": "infrastructure",
        "label": "Hosts & DNS",
        "group": "INFRASTRUCTURE & NET",
        "tabs": ["core", "astra2", "files", "dns"],
        "widgets": ["core-compute", "astra2-gpu", "files-nas", "adguard-dns"],
        "endpoints": ["/nexus-api/status"],
        "collectors": ["infrastructure_monitor"],
        "dependencies": ["infrastructure", "adguard-dns"],
        "freshness_sec": 240,
        "admin_only": False,
        "critical": True,
    },
    {
        "id": "infra-ops",
        "label": "Host, Docker & Net",
        "group": "INFRASTRUCTURE & NET",
        "tabs": ["hosts", "docker", "network"],
        "widgets": ["docker-containers", "host-metrics"],
        "endpoints": ["/nexus-api/infra/overview"],
        "collectors": ["infrastructure_monitor"],
        "dependencies": ["infrastructure"],
        "freshness_sec": 240,
        "admin_only": False,
        "critical": False,
    },
    {
        "id": "service-registry",
        "label": "Capability Registry",
        "group": "INFRASTRUCTURE & NET",
        "tabs": ["matrix"],
        "widgets": ["capability-matrix"],
        "endpoints": ["/nexus-api/registry", "/nexus-api/capabilities/audit"],
        "collectors": ["infrastructure_monitor"],
        "dependencies": ["infrastructure"],
        "freshness_sec": 240,
        "admin_only": False,
        "critical": False,
    },
    {
        "id": "ops-automation",
        "label": "Ops Automation & Config",
        "group": "OPERATIONS & LOGS",
        "tabs": ["autonomy", "config"],
        "widgets": ["autonomy-ops", "config-editor"],
        "endpoints": ["/nexus-api/autonomy/overview"],
        "collectors": ["autonomy_worker"],
        "dependencies": ["core-db", "autonomy_ops"],
        "freshness_sec": 300,
        "admin_only": False,
        "critical": False,
    },
    {
        "id": "logs",
        "label": "Unified Logs",
        "group": "OPERATIONS & LOGS",
        "tabs": ["explorer"],
        "widgets": ["log-viewer"],
        "endpoints": ["/nexus-api/logs/sources", "/nexus-api/logs"],
        "collectors": [],
        "dependencies": ["core-db"],
        "freshness_sec": 600,
        "admin_only": False,
        "critical": False,
    },
    {
        "id": "incidents",
        "label": "Incident Center",
        "group": "OPERATIONS & LOGS",
        "tabs": ["active", "history", "events"],
        "widgets": ["incident-list", "incident-detail", "diagnostic-reports"],
        "endpoints": ["/nexus-admin/incidents", "/nexus-admin/incidents/history"],
        "collectors": ["infrastructure_monitor"],
        "dependencies": ["core-db", "incidents"],
        "freshness_sec": 180,
        "admin_only": True,
        "critical": True,
    },
    {
        "id": "recovery",
        "label": "Recovery Library",
        "group": "OPERATIONS & LOGS",
        "tabs": ["procedures", "history"],
        "widgets": ["recovery-procedures", "watchdog-hosts"],
        "endpoints": ["/nexus-admin/recovery"],
        "collectors": [],
        "dependencies": ["core-db"],
        "freshness_sec": 300,
        "admin_only": True,
        "critical": False,
    },
    {
        "id": "backup",
        "label": "Backup & Recovery",
        "group": "OPERATIONS & LOGS",
        "tabs": ["snapshots"],
        "widgets": ["backup-status"],
        "endpoints": ["/nexus-admin/backup"],
        "collectors": [],
        "dependencies": ["core-db"],
        "freshness_sec": 600,
        "admin_only": True,
        "critical": False,
    },
    {
        "id": "reliability",
        "label": "NEXUS Reliability",
        "group": "OPERATIONS & LOGS",
        "tabs": ["surfaces", "collectors", "repairs", "frontend"],
        "widgets": ["reliability-score", "surface-health-table", "repair-history", "frontend-errors"],
        "endpoints": ["/nexus-api/reliability/overview"],
        "collectors": ["reliability_guardian"],
        "dependencies": ["core-db"],
        "freshness_sec": 120,
        "admin_only": False,
        "critical": True,
    },
    {
        "id": "integrations",
        "label": "System Integrations",
        "group": "ADMINISTRATION",
        "tabs": ["home", "media"],
        "widgets": ["aegis-integrations"],
        "endpoints": ["/nexus-api/aegis"],
        "collectors": [],
        "dependencies": ["core-db"],
        "freshness_sec": 300,
        "admin_only": False,
        "critical": False,
    },
    {
        "id": "vault",
        "label": "Credential Vault",
        "group": "ADMINISTRATION",
        "tabs": ["credentials"],
        "widgets": ["vault-list"],
        "endpoints": ["/nexus-admin/vault"],
        "collectors": [],
        "dependencies": ["core-db"],
        "freshness_sec": 600,
        "admin_only": True,
        "critical": False,
    },
    {
        "id": "activity",
        "label": "Audit Log",
        "group": "ADMINISTRATION",
        "tabs": ["audit"],
        "widgets": ["audit-table"],
        "endpoints": ["/nexus-api/audit"],
        "collectors": [],
        "dependencies": ["core-db"],
        "freshness_sec": 600,
        "admin_only": False,
        "critical": False,
    },
    {
        "id": "updates-center",
        "label": "Updates & Maintenance",
        "group": "ADMINISTRATION",
        "tabs": ["updates"],
        "widgets": ["updates-status"],
        "endpoints": ["/nexus-api/updates/overview"],
        "collectors": [],
        "dependencies": ["core-db"],
        "freshness_sec": 600,
        "admin_only": False,
        "critical": False,
    },
    {
        "id": "settings",
        "label": "Settings",
        "group": "ADMINISTRATION",
        "tabs": ["preferences"],
        "widgets": ["nexus-prefs"],
        "endpoints": ["/nexus-api/status"],
        "collectors": [],
        "dependencies": ["core-db"],
        "freshness_sec": 600,
        "admin_only": False,
        "critical": False,
    },
]


class FrontendReportForm(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)
    surface_id: str = Field(min_length=1, max_length=64)
    widget_id: str = Field(default="view", max_length=64)
    kind: str = Field(default="widget_health", max_length=32)  # widget_health | api_error | js_error
    ok: bool = True
    status: str = Field(default="ok", max_length=32)
    message: str = Field(default="", max_length=500)
    endpoint: str = Field(default="", max_length=200)
    last_good_at: str | None = Field(default=None, max_length=64)


class RegisterSurfaceForm(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)
    id: str = Field(min_length=1, max_length=64)
    label: str = Field(default="", max_length=120)
    group: str = Field(default="EXTENSIONS", max_length=64)
    endpoints: list[str] = Field(default_factory=list)
    dependencies: list[str] = Field(default_factory=lambda: ["core-db"])
    freshness_sec: int = Field(default=300, ge=30, le=86400)


class ReliabilityGuardian:
    """Centralized reliability monitor, E2E verifier, and bounded self-healing engine."""

    def __init__(self, app, store, infrastructure=None):
        self.app = app
        self.store = store
        self.infrastructure = infrastructure
        self.surfaces: dict[str, dict[str, Any]] = {
            s["id"]: dict(s) for s in NEXUS_SURFACE_REGISTRY
        }
        self._lock: asyncio.Lock | None = None
        self._last_check_at: str | None = None
        self._init_db()

    @contextmanager
    def _connect(self):
        self.store.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.store.path, timeout=5)) as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("PRAGMA busy_timeout=5000")
            db.row_factory = sqlite3.Row
            with db:
                yield db

    def _init_db(self) -> None:
        with self._connect() as db:
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS reliability_surfaces (
                    surface_id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    last_checked_at TEXT NOT NULL,
                    last_healthy_at TEXT,
                    last_good_at TEXT,
                    consecutive_failures INTEGER NOT NULL DEFAULT 0,
                    freshness_seconds REAL,
                    failure_summary TEXT,
                    details_json TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS reliability_repairs (
                    repair_id TEXT PRIMARY KEY,
                    surface_id TEXT NOT NULL,
                    target TEXT NOT NULL,
                    action TEXT NOT NULL,
                    status TEXT NOT NULL,
                    verified INTEGER NOT NULL DEFAULT 0,
                    summary TEXT NOT NULL,
                    actor TEXT NOT NULL DEFAULT 'guardian',
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_rel_repairs_target
                    ON reliability_repairs(target, created_at DESC);
                CREATE TABLE IF NOT EXISTS reliability_frontend_reports (
                    report_id TEXT PRIMARY KEY,
                    surface_id TEXT NOT NULL,
                    widget_id TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    ok INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    message TEXT,
                    endpoint TEXT,
                    reported_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_rel_fe_surface
                    ON reliability_frontend_reports(surface_id, reported_at DESC);
                """
            )

    def register_surface(self, spec: dict[str, Any]) -> dict[str, Any]:
        sid = str(spec.get("id", "")).strip()
        if not sid:
            raise ValueError("surface id required")
        existing = self.surfaces.get(sid)
        if existing:
            return existing
        entry = {
            "id": sid,
            "label": spec.get("label") or sid.replace("-", " ").title(),
            "group": spec.get("group") or "EXTENSIONS",
            "tabs": list(spec.get("tabs") or []),
            "widgets": list(spec.get("widgets") or ["main"]),
            "endpoints": list(spec.get("endpoints") or []),
            "collectors": list(spec.get("collectors") or []),
            "dependencies": list(spec.get("dependencies") or ["core-db"]),
            "freshness_sec": int(spec.get("freshness_sec") or 300),
            "admin_only": bool(spec.get("admin_only", False)),
            "critical": bool(spec.get("critical", False)),
        }
        self.surfaces[sid] = entry
        return entry

    def record_frontend_report(self, form: FrontendReportForm) -> dict[str, Any]:
        if form.surface_id not in self.surfaces:
            self.register_surface({"id": form.surface_id, "label": form.surface_id.replace("-", " ").title()})
        now_iso = _utc_now()
        rid = "fe-" + uuid4().hex[:12]
        with self._connect() as db:
            db.execute(
                """INSERT INTO reliability_frontend_reports(
                    report_id, surface_id, widget_id, kind, ok, status, message, endpoint, reported_at
                ) VALUES(?,?,?,?,?,?,?,?,?)""",
                (
                    rid,
                    form.surface_id,
                    form.widget_id,
                    form.kind,
                    1 if form.ok else 0,
                    form.status,
                    form.message[:500],
                    form.endpoint[:200],
                    now_iso,
                ),
            )
            db.execute(
                """DELETE FROM reliability_frontend_reports WHERE report_id NOT IN (
                    SELECT report_id FROM reliability_frontend_reports ORDER BY reported_at DESC LIMIT ?
                )""",
                (MAX_FRONTEND_REPORTS,),
            )
        return {"ok": True, "report_id": rid, "reported_at": now_iso}

    def _recent_frontend_issues(self) -> dict[str, list[dict[str, Any]]]:
        cutoff = time.time() - FRONTEND_ERROR_TTL_SECONDS
        out: dict[str, list[dict[str, Any]]] = {}
        with self._connect() as db:
            rows = db.execute(
                "SELECT * FROM reliability_frontend_reports WHERE ok=0 ORDER BY reported_at DESC LIMIT 100"
            ).fetchall()
        for r in rows:
            ts = _parse_ts(r["reported_at"])
            if ts is not None and ts >= cutoff:
                out.setdefault(r["surface_id"], []).append(dict(r))
        return out

    def _can_attempt_repair(self, target: str) -> tuple[bool, str]:
        now = time.time()
        with self._connect() as db:
            rows = db.execute(
                "SELECT created_at, status FROM reliability_repairs WHERE target=? AND actor='guardian' ORDER BY created_at DESC LIMIT 10",
                (target,),
            ).fetchall()
        if not rows:
            return True, "eligible"
        latest_ts = _parse_ts(rows[0]["created_at"])
        if latest_ts is not None and (now - latest_ts) < REPAIR_COOLDOWN_SECONDS:
            rem = int(REPAIR_COOLDOWN_SECONDS - (now - latest_ts))
            return False, f"cooldown ({rem}s remaining)"
        window_count = sum(
            1 for r in rows
            if (_parse_ts(r["created_at"]) or 0) >= (now - REPAIR_WINDOW_SECONDS)
        )
        if window_count >= MAX_REPAIRS_PER_WINDOW:
            return False, f"retry cap reached ({MAX_REPAIRS_PER_WINDOW} in {REPAIR_WINDOW_SECONDS // 60}m)"
        return True, "eligible"

    def _record_repair(
        self,
        surface_id: str,
        target: str,
        action: str,
        status: str,
        verified: bool,
        summary: str,
        actor: str = "guardian",
    ) -> dict[str, Any]:
        now_iso = _utc_now()
        rid = "rep-" + uuid4().hex[:12]
        with self._connect() as db:
            db.execute(
                """INSERT INTO reliability_repairs(
                    repair_id, surface_id, target, action, status, verified, summary, actor, created_at
                ) VALUES(?,?,?,?,?,?,?,?,?)""",
                (rid, surface_id, target, action, status, 1 if verified else 0, summary[:400], actor, now_iso),
            )
            db.execute(
                """DELETE FROM reliability_repairs WHERE repair_id NOT IN (
                    SELECT repair_id FROM reliability_repairs ORDER BY created_at DESC LIMIT ?
                )""",
                (MAX_REPAIRS,),
            )
        return {
            "repair_id": rid,
            "surface_id": surface_id,
            "target": target,
            "action": action,
            "status": status,
            "verified": verified,
            "summary": summary,
            "actor": actor,
            "created_at": now_iso,
        }

    async def _check_surface_e2e(
        self,
        surface: dict[str, Any],
        infra_by_id: dict[str, dict[str, Any]],
        fe_issues: dict[str, list[dict[str, Any]]],
    ) -> dict[str, Any]:
        """Run an end-to-end data & rendering health check for one NEXUS surface."""
        sid = surface["id"]
        now_iso = _utc_now()
        now_ep = time.time()
        checks: list[dict[str, Any]] = []
        status = "healthy"
        failure_reasons: list[str] = []
        freshness_sec: float | None = None
        last_good_at: str | None = None
        collector_status: dict[str, Any] | None = None

        # 1. Core SQLite DB check
        if "core-db" in surface.get("dependencies", []):
            try:
                await asyncio.to_thread(self.store.settings)
                checks.append({"check": "core-db", "ok": True, "detail": "SQLite readable"})
            except Exception as exc:
                checks.append({"check": "core-db", "ok": False, "detail": str(exc)})
                status = "failed"
                failure_reasons.append(f"Core SQLite error: {exc}")

        # 2. Plex E2E check (live sessions, analytics DB, libraries, collector liveness)
        if sid in {"plex-monitor", "command-center"}:
            pm = getattr(self.app.state, "plex_monitor", None)
            if pm is None:
                checks.append({"check": "plex_monitor", "ok": False, "detail": "PlexMonitor not initialized"})
                status = "failed"
                failure_reasons.append("PlexMonitor not initialized")
            else:
                try:
                    ch = await asyncio.to_thread(pm.collector_health)
                    collector_status = ch
                    c_ok = ch.get("status") == "healthy" and ch.get("db_ok", True)
                    checks.append({
                        "check": "plex_collector",
                        "ok": c_ok,
                        "detail": f"status={ch.get('status')}, sessions_recorded={ch.get('total_recorded_sessions')}, failures={ch.get('consecutive_failures')}",
                    })
                    if not c_ok:
                        status = "degraded" if ch.get("status") in {"stale", "degraded"} else "failed"
                        failure_reasons.append(f"Plex collector {ch.get('status')}: {ch.get('last_error') or 'stalled'}")

                    sess = await pm.fetch_live_sessions()
                    s_stale = bool(sess.get("stale") or sess.get("cached"))
                    s_err = sess.get("status") in {"error", "not_configured"}
                    last_good_at = sess.get("last_good_at") or last_good_at
                    if s_err:
                        checks.append({"check": "plex_sessions", "ok": False, "detail": sess.get("error") or "session error"})
                        status = "failed"
                        failure_reasons.append(f"Plex sessions error: {sess.get('error')}")
                    elif s_stale:
                        checks.append({"check": "plex_sessions", "ok": False, "detail": f"serving cached sessions ({sess.get('error') or 'stale'})"})
                        if status == "healthy":
                            status = "stale"
                        failure_reasons.append(f"Plex sessions stale: {sess.get('error') or 'upstream unreachable'}")
                    else:
                        checks.append({"check": "plex_sessions", "ok": True, "detail": f"{len(sess.get('sessions', []))} active"})

                    if sid == "plex-monitor":
                        ana = await asyncio.to_thread(pm.analytics, "30d")
                        ana_ok = ana.get("status") != "error"
                        checks.append({"check": "plex_analytics", "ok": ana_ok, "detail": f"plays={ana.get('summary', {}).get('plays', 0)}, db={ana.get('status')}"})
                        if not ana_ok:
                            status = "failed"
                            failure_reasons.append(f"Plex analytics DB error: {ana.get('error')}")
                except Exception as exc:
                    checks.append({"check": "plex_e2e", "ok": False, "detail": str(exc)})
                    status = "failed"
                    failure_reasons.append(f"Plex E2E check exception: {exc}")

        # 3. Infrastructure & dependent service checks
        if "infrastructure" in surface.get("dependencies", []) or any(d in infra_by_id for d in surface.get("dependencies", [])):
            if not infra_by_id:
                checks.append({"check": "infrastructure_snapshot", "ok": False, "detail": "No infrastructure snapshot available"})
                if status == "healthy":
                    status = "stale"
                failure_reasons.append("Infrastructure snapshot empty")
            else:
                for dep in surface.get("dependencies", []):
                    if dep in {"core-db", "infrastructure", "plex_monitor", "incidents", "autonomy_ops"}:
                        continue
                    row = infra_by_id.get(dep)
                    if not row:
                        continue
                    row_status = row.get("status", "unknown")
                    row_fresh = row.get("freshness", "unknown")
                    checked_ts = _parse_ts(row.get("checked"))
                    if checked_ts is not None:
                        age = max(0.0, now_ep - checked_ts)
                        freshness_sec = age if freshness_sec is None else max(freshness_sec, age)
                    if row_status in {"offline", "critical", "error"}:
                        checks.append({"check": dep, "ok": False, "detail": f"status={row_status}"})
                        status = "failed"
                        failure_reasons.append(f"{dep} is {row_status}")
                    elif row_status == "degraded" or row_fresh != "current":
                        checks.append({"check": dep, "ok": False, "detail": f"status={row_status}, freshness={row_fresh}"})
                        if status == "healthy":
                            status = "stale" if row_fresh != "current" else "degraded"
                        failure_reasons.append(f"{dep} is {row_status} ({row_fresh})")
                    else:
                        checks.append({"check": dep, "ok": True, "detail": "operational"})

        # 4. Incident Store & Autonomy Ops checks
        if "incidents" in surface.get("dependencies", []):
            inc_store = getattr(self.app.state, "incidents", None)
            if inc_store is None:
                checks.append({"check": "incidents_store", "ok": False, "detail": "IncidentStore missing"})
                status = "failed"
                failure_reasons.append("IncidentStore not initialized")
            else:
                try:
                    data = await asyncio.to_thread(inc_store.list_incidents, limit=5)
                    checks.append({"check": "incidents_store", "ok": True, "detail": f"open={data.get('summary', {}).get('open', 0)}"})
                except Exception as exc:
                    checks.append({"check": "incidents_store", "ok": False, "detail": str(exc)})
                    status = "failed"
                    failure_reasons.append(f"IncidentStore error: {exc}")

        if "autonomy_ops" in surface.get("dependencies", []):
            aops = getattr(self.app.state, "autonomy_ops", None)
            if aops is None:
                checks.append({"check": "autonomy_ops", "ok": False, "detail": "AutonomyOpsStore missing"})
                if status == "healthy":
                    status = "degraded"
                failure_reasons.append("AutonomyOpsStore not initialized")
            else:
                checks.append({"check": "autonomy_ops", "ok": True, "detail": "active"})

        # 5. Frontend runtime exceptions / widget failures
        fe_list = fe_issues.get(sid, [])
        if fe_list:
            latest_fe = fe_list[0]
            checks.append({
                "check": f"frontend:{latest_fe['widget_id']}",
                "ok": False,
                "detail": f"{latest_fe['kind']}: {latest_fe['message'] or latest_fe['status']}",
            })
            if status == "healthy":
                status = "degraded" if latest_fe["status"] == "stale" else "failed"
            failure_reasons.append(f"Frontend {latest_fe['widget_id']}: {latest_fe['message'] or latest_fe['status']}")

        return {
            "surface_id": sid,
            "status": status,
            "last_checked_at": now_iso,
            "last_good_at": last_good_at or (now_iso if status == "healthy" else None),
            "freshness_seconds": round(freshness_sec, 1) if freshness_sec is not None else 0.0,
            "failure_summary": "; ".join(failure_reasons),
            "checks": checks,
            "collector_status": collector_status,
        }

    async def _attempt_repair(self, surface_id: str, result: dict[str, Any], force: bool = False, actor: str = "guardian") -> dict[str, Any] | None:
        """Execute targeted, bounded, dependency-aware non-destructive self-healing."""
        if result["status"] == "healthy":
            return None

        # 1. Plex Collector restart / history sync
        if surface_id in {"plex-monitor", "command-center"}:
            pm = getattr(self.app.state, "plex_monitor", None)
            ch = result.get("collector_status") or {}
            if ch.get("status") in {"stopped", "stale", "degraded"}:
                target = "plex_collector"
                allowed, reason = (True, "forced") if force else self._can_attempt_repair(target)
                if not allowed:
                    return None
                ensure_fn = getattr(self.app.state, "ensure_plex_collector", None)
                if callable(ensure_fn):
                    try:
                        ensure_fn()
                        await asyncio.sleep(0.2)
                        post = await asyncio.to_thread(pm.collector_health) if pm else {}
                        verified = post.get("status") == "healthy"
                        return self._record_repair(
                            surface_id, target, "restart_collector",
                            "verified" if verified else "attempted",
                            verified,
                            f"Ensured Plex collector loop; post-status={post.get('status', 'unknown')}",
                            actor=actor,
                        )
                    except Exception as exc:
                        return self._record_repair(
                            surface_id, target, "restart_collector", "failed", False,
                            f"Collector restart failed: {exc}", actor=actor,
                        )

            if pm is not None and ch.get("history_synced") is False:
                target = "plex_history_sync"
                allowed, _ = (True, "forced") if force else self._can_attempt_repair(target)
                if allowed:
                    try:
                        res = await pm.sync_server_history(limit=200)
                        verified = res.get("status") == "ok"
                        return self._record_repair(
                            surface_id, target, "sync_history",
                            "verified" if verified else "failed",
                            verified,
                            f"Synced Plex history: {res.get('status')} (inserted={res.get('inserted', 0)})",
                            actor=actor,
                        )
                    except Exception as exc:
                        return self._record_repair(
                            surface_id, target, "sync_history", "failed", False,
                            f"Plex history sync failed: {exc}", actor=actor,
                        )

        # 2. Stale infrastructure snapshot -> trigger bounded poll
        if self.infrastructure is not None and any(
            not c.get("ok") and "stale" in str(c.get("detail", "")).lower()
            for c in result.get("checks", [])
        ):
            target = "infrastructure_poll"
            allowed, _ = (True, "forced") if force else self._can_attempt_repair(target)
            if allowed:
                try:
                    await self.infrastructure.poll()
                    return self._record_repair(
                        surface_id, target, "refresh_snapshot", "verified", True,
                        "Triggered infrastructure.poll() to refresh stale telemetry.", actor=actor,
                    )
                except Exception as exc:
                    return self._record_repair(
                        surface_id, target, "refresh_snapshot", "failed", False,
                        f"Infrastructure poll failed: {exc}", actor=actor,
                    )

        # 3. Safe service recovery (only if NOT in AUTO_RECOVERY_FORBIDDEN and runner exists)
        runner = getattr(self.app.state, "run_contextual_resolve", None)
        if callable(runner):
            for c in result.get("checks", []):
                dep = c.get("check", "")
                if c.get("ok") or dep in AUTO_RECOVERY_FORBIDDEN or dep.startswith(("core-", "frontend:", "plex_", "incidents", "autonomy")):
                    continue
                allowed, _ = (True, "forced") if force else self._can_attempt_repair(dep)
                if not allowed:
                    continue
                try:
                    res = await runner(dep)
                    verified = bool(isinstance(res, dict) and res.get("verified"))
                    return self._record_repair(
                        surface_id, dep, "contextual_resolve",
                        "verified" if verified else "attempted",
                        verified,
                        str((res or {}).get("summary") or f"Triggered recovery for {dep}"),
                        actor=actor,
                    )
                except Exception as exc:
                    return self._record_repair(
                        surface_id, dep, "contextual_resolve", "failed", False,
                        f"Recovery failed for {dep}: {exc}", actor=actor,
                    )
        return None

    def _sync_incidents(self, surface_results: list[dict[str, Any]]) -> None:
        """Integrate unresolved reliability failures into Incident Center without storms."""
        inc_store = getattr(self.app.state, "incidents", None)
        if inc_store is None:
            return
        now_iso = _utc_now()
        try:
            with self.store.connection() as db:
                db.execute("BEGIN IMMEDIATE")
                open_rows = {
                    r["dedup_key"]: dict(r)
                    for r in db.execute(
                        "SELECT * FROM incidents WHERE dedup_key LIKE 'NEXUS:%' AND state != 'resolved'"
                    ).fetchall()
                }
                seen_keys: set[str] = set()
                for res in surface_results:
                    sid = res["surface_id"]
                    if res["status"] == "healthy":
                        continue
                    # Only escalate to Incident Center if failed or degraded on a critical surface or after >=2 consecutive failures
                    surf_meta = self.surfaces.get(sid, {})
                    if res["status"] == "stale" and not surf_meta.get("critical") and res.get("consecutive_failures", 0) < 2:
                        continue
                    dkey = f"NEXUS:{sid}:reliability"
                    seen_keys.add(dkey)
                    sev = "critical" if (res["status"] == "failed" and surf_meta.get("critical")) else "warning"
                    state = "action_required" if res["status"] == "failed" else "active"
                    existing = open_rows.get(dkey)
                    if existing is None:
                        iid = "inc-" + uuid4().hex[:16]
                        eid = f"{iid}:1"
                        record = {
                            "incident_id": iid,
                            "dedup_key": dkey,
                            "component_id": f"nexus-{sid}",
                            "affected_component": f"NEXUS: {surf_meta.get('label', sid)}",
                            "host": "CORE",
                            "category": "nexus_reliability_failure",
                            "category_label": "NEXUS Reliability",
                            "severity": sev,
                            "state": state,
                            "first_detected_at": now_iso,
                            "last_observed_at": now_iso,
                            "last_successful_observation": res.get("last_healthy_at"),
                            "observed_failure": res.get("failure_summary") or f"NEXUS {sid} is {res['status']}",
                            "cause": "Detected by NEXUS Reliability Guardian E2E verification.",
                            "affected_functionality": f"NEXUS {surf_meta.get('label', sid)} screen",
                            "related_dependencies": surf_meta.get("dependencies", []),
                            "related_dependency_incidents": [],
                            "recovery_eligible": True,
                            "recovery_attempts": [],
                            "recommended_action": "Open NEXUS Reliability or click Retry Recovery.",
                            "supporting_evidence": [f"{c['check']}: {c['detail']}" for c in res.get("checks", []) if not c.get("ok")][:5],
                            "resolved_at": None,
                            "occurrence_count": 1,
                            "event_seq": 1,
                            "latest_event_id": eid,
                        }
                        db.execute(
                            """INSERT INTO incidents(
                                incident_id, dedup_key, component_id, host, category, severity, state,
                                first_detected_at, last_observed_at, resolved_at, occurrence_count,
                                event_seq, latest_event_id, payload
                            ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                            (
                                iid, dkey, record["component_id"], "CORE", "nexus_reliability_failure",
                                sev, state, now_iso, now_iso, None, 1, 1, eid, json.dumps(record, sort_keys=True),
                            ),
                        )
                        inc_store._append_event(db, eid, iid, "incident.opened", None, state, record, now_iso)
                    else:
                        payload = json.loads(existing["payload"])
                        occ = int(existing["occurrence_count"]) + 1
                        payload.update({
                            "severity": sev,
                            "state": state,
                            "last_observed_at": now_iso,
                            "observed_failure": res.get("failure_summary") or payload.get("observed_failure"),
                            "occurrence_count": occ,
                        })
                        db.execute(
                            "UPDATE incidents SET severity=?, state=?, last_observed_at=?, occurrence_count=?, payload=? WHERE incident_id=?",
                            (sev, state, now_iso, occ, json.dumps(payload, sort_keys=True), existing["incident_id"]),
                        )

                # Resolve any NEXUS:* incidents whose surface is now healthy
                healthy_ids = {r["surface_id"] for r in surface_results if r["status"] == "healthy"}
                for dkey, existing in open_rows.items():
                    if dkey in seen_keys:
                        continue
                    parts = dkey.split(":", 2)
                    if len(parts) >= 2 and parts[1] in healthy_ids:
                        payload = json.loads(existing["payload"])
                        seq = int(existing["event_seq"]) + 1
                        eid = f"{existing['incident_id']}:{seq}"
                        payload.update({
                            "state": "resolved",
                            "resolved_at": now_iso,
                            "last_observed_at": now_iso,
                            "last_successful_observation": now_iso,
                            "event_seq": seq,
                            "latest_event_id": eid,
                        })
                        db.execute(
                            "UPDATE incidents SET state='resolved', resolved_at=?, last_observed_at=?, event_seq=?, latest_event_id=?, payload=? WHERE incident_id=?",
                            (now_iso, now_iso, seq, eid, json.dumps(payload, sort_keys=True), existing["incident_id"]),
                        )
                        inc_store._append_event(db, eid, existing["incident_id"], "incident.resolved", existing["state"], "resolved", payload, now_iso)
        except Exception:
            pass

    async def run_check(self, surface_id: str | None = None, auto_repair: bool = True) -> dict[str, Any]:
        """Execute E2E verification across all (or one) NEXUS surfaces and run bounded self-healing."""
        if self._lock is None:
            self._lock = asyncio.Lock()
        async with self._lock:
            infra_rows = self.infrastructure.snapshot() if self.infrastructure else []
            infra_by_id = {r.get("id"): r for r in infra_rows if isinstance(r, dict) and r.get("id")}
            fe_issues = await asyncio.to_thread(self._recent_frontend_issues)

            targets = [self.surfaces[surface_id]] if (surface_id and surface_id in self.surfaces) else list(self.surfaces.values())
            prev_rows: dict[str, dict[str, Any]] = {}
            with self._connect() as db:
                for r in db.execute("SELECT * FROM reliability_surfaces").fetchall():
                    prev_rows[r["surface_id"]] = dict(r)

            results: list[dict[str, Any]] = []
            repairs_triggered: list[dict[str, Any]] = []
            for surf in targets:
                res = await self._check_surface_e2e(surf, infra_by_id, fe_issues)
                prev = prev_rows.get(surf["id"], {})
                consec = 0 if res["status"] == "healthy" else int(prev.get("consecutive_failures", 0)) + 1
                last_healthy = res["last_checked_at"] if res["status"] == "healthy" else prev.get("last_healthy_at")
                last_good = res.get("last_good_at") or prev.get("last_good_at")
                res["consecutive_failures"] = consec
                res["last_healthy_at"] = last_healthy
                res["last_good_at"] = last_good

                if auto_repair and res["status"] != "healthy":
                    rep = await self._attempt_repair(surf["id"], res, force=False, actor="guardian")
                    if rep:
                        repairs_triggered.append(rep)
                        if rep.get("verified"):
                            # Re-verify after successful repair
                            res = await self._check_surface_e2e(surf, infra_by_id, fe_issues)
                            res["consecutive_failures"] = 0 if res["status"] == "healthy" else consec
                            res["last_healthy_at"] = res["last_checked_at"] if res["status"] == "healthy" else last_healthy
                            res["last_good_at"] = res.get("last_good_at") or last_good

                with self._connect() as db:
                    db.execute(
                        """INSERT OR REPLACE INTO reliability_surfaces(
                            surface_id, status, last_checked_at, last_healthy_at, last_good_at,
                            consecutive_failures, freshness_seconds, failure_summary, details_json
                        ) VALUES(?,?,?,?,?,?,?,?,?)""",
                        (
                            surf["id"],
                            res["status"],
                            res["last_checked_at"],
                            res["last_healthy_at"],
                            res["last_good_at"],
                            res["consecutive_failures"],
                            res["freshness_seconds"],
                            res["failure_summary"],
                            json.dumps({"checks": res["checks"], "collector_status": res.get("collector_status")}),
                        ),
                    )
                results.append(res)

            await asyncio.to_thread(self._sync_incidents, results)
            self._last_check_at = _utc_now()
            return {"checked_at": self._last_check_at, "results": results, "repairs": repairs_triggered}

    def overview(self) -> dict[str, Any]:
        with self._connect() as db:
            surf_rows = {
                r["surface_id"]: dict(r)
                for r in db.execute("SELECT * FROM reliability_surfaces").fetchall()
            }
            repairs = [
                {**dict(r), "verified": bool(r["verified"])}
                for r in db.execute("SELECT * FROM reliability_repairs ORDER BY created_at DESC LIMIT 40").fetchall()
            ]
            fe_reports = [
                {**dict(r), "ok": bool(r["ok"])}
                for r in db.execute("SELECT * FROM reliability_frontend_reports ORDER BY reported_at DESC LIMIT 40").fetchall()
            ]

        surfaces_out: list[dict[str, Any]] = []
        counts = {"healthy": 0, "degraded": 0, "stale": 0, "failed": 0, "unknown": 0}
        for sid, meta in self.surfaces.items():
            row = surf_rows.get(sid)
            st = row["status"] if row else "unknown"
            counts[st if st in counts else "unknown"] += 1
            details = {}
            if row and row.get("details_json"):
                try:
                    details = json.loads(row["details_json"])
                except Exception:
                    details = {}
            surfaces_out.append({
                **meta,
                "status": st,
                "last_checked_at": row["last_checked_at"] if row else None,
                "last_healthy_at": row["last_healthy_at"] if row else None,
                "last_good_at": row["last_good_at"] if row else None,
                "consecutive_failures": row["consecutive_failures"] if row else 0,
                "freshness_seconds": row["freshness_seconds"] if row else None,
                "failure_summary": row["failure_summary"] if row else "",
                "checks": details.get("checks", []),
                "collector_status": details.get("collector_status"),
            })

        total = max(1, len(surfaces_out))
        score = round(100.0 * (counts["healthy"] + 0.5 * (counts["degraded"] + counts["stale"])) / total, 1)
        pm = getattr(self.app.state, "plex_monitor", None)
        plex_collector = pm.collector_health() if pm is not None else None
        return {
            "checked_at": self._last_check_at,
            "score_pct": score,
            "counts": counts,
            "total_surfaces": len(surfaces_out),
            "surfaces": surfaces_out,
            "repairs": repairs,
            "frontend_reports": fe_reports,
            "collectors": {
                "plex": plex_collector,
                "guardian_active": bool(
                    getattr(self.app.state, "reliability_task", None)
                    and not self.app.state.reliability_task.done()
                ),
            },
        }


def install_nexus_reliability(app, store, infrastructure, headers, read_json, ApiError, check_origin, require):
    from fastapi.responses import JSONResponse

    guardian = ReliabilityGuardian(app, store, infrastructure)
    app.state.reliability_guardian = guardian

    def response(data):
        return JSONResponse(data, headers=headers)

    async def _guardian_loop():
        await asyncio.sleep(5)
        while True:
            try:
                await guardian.run_check(auto_repair=True)
            except asyncio.CancelledError:
                raise
            except Exception:
                pass
            await asyncio.sleep(GUARDIAN_INTERVAL_SECONDS)

    def ensure_guardian_loop():
        task = getattr(app.state, "reliability_task", None)
        if task is None or task.done():
            app.state.reliability_task = asyncio.create_task(_guardian_loop())
        return app.state.reliability_task

    app.state.ensure_reliability_guardian = ensure_guardian_loop

    @app.on_event("startup")
    async def _start_guardian():
        ensure_guardian_loop()

    @app.on_event("shutdown")
    async def _stop_guardian():
        task = getattr(app.state, "reliability_task", None)
        if task and not task.done():
            task.cancel()

    @app.get("/nexus-api/reliability/overview")
    async def reliability_overview(request: Request):
        check_origin(request)
        data = await asyncio.to_thread(guardian.overview)
        if data["checked_at"] is None:
            await guardian.run_check(auto_repair=False)
            data = await asyncio.to_thread(guardian.overview)
        return response(data)

    @app.post("/nexus-api/reliability/frontend-report")
    async def reliability_frontend_report(request: Request):
        check_origin(request)
        form = await read_json(request, FrontendReportForm, limit=8192)
        res = await asyncio.to_thread(guardian.record_frontend_report, form)
        return response(res)

    @app.post("/nexus-api/reliability/register-surface")
    async def reliability_register_surface(request: Request):
        check_origin(request)
        form = await read_json(request, RegisterSurfaceForm, limit=8192)
        entry = guardian.register_surface(form.model_dump())
        return response({"ok": True, "surface": entry})

    @app.post("/nexus-admin/reliability/check")
    async def reliability_run_check(request: Request, surface_id: str = "", auto_repair: bool = True):
        await require(request)
        res = await guardian.run_check(surface_id=surface_id or None, auto_repair=auto_repair)
        return response({"ok": True, **res})

    @app.post("/nexus-admin/reliability/repair/{surface_id}")
    async def reliability_repair_surface(request: Request, surface_id: str):
        await require(request)
        if surface_id not in guardian.surfaces:
            raise ApiError(404, "unknown_surface", "Unknown NEXUS surface.")
        check_res = await guardian.run_check(surface_id=surface_id, auto_repair=False)
        surf_res = check_res["results"][0]
        rep = await guardian._attempt_repair(surface_id, surf_res, force=True, actor="operator")
        post = await guardian.run_check(surface_id=surface_id, auto_repair=False)
        return response({"ok": True, "repair": rep, "surface": post["results"][0]})
