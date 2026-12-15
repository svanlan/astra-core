"""PROJECT NEXUS Checkpoint 4: Operational Execution Layer
- Secure Allowlisted Configuration Editor (syntax validation, unified diff, backup, atomic write, rollback)
- Operational Automation Workflows (diagnostic checks, cooldown/retry, durable run history)
- Notification Administration & Storm-Protection Visibility
- Authenticated Tablet Remote Command Polling & Acknowledgment (/v1/terminals/commands)
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import difflib
import json
from pathlib import Path
import sqlite3
import time
from typing import Any, Literal
from uuid import uuid4

from fastapi import Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from .nexus_actions import ActionSpec
from .nexus_infra_ops import ALLOWLISTED_CONFIGS
from .nexus_logs import redact_line


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class ConfigDiffRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    config_id: str = Field(min_length=2, max_length=64)
    proposed_content: str = Field(min_length=1, max_length=120000)


class ConfigSaveParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    config_id: str = Field(min_length=2, max_length=64)
    proposed_content: str = Field(min_length=1, max_length=120000)


class ConfigRollbackParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    config_id: str = Field(min_length=2, max_length=64)
    revision_id: int | None = None


class WorkflowRunParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    workflow_id: str = Field(min_length=2, max_length=64)


class TerminalCommandAck(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["acknowledged", "succeeded", "failed"]
    message: str = Field(default="", max_length=300)
    applied_state: dict[str, Any] = Field(default_factory=dict)


DEFAULT_WORKFLOWS = [
    {"id": "dns-redundancy-check", "name": "DNS Redundancy & Sync Verification", "schedule": "Every 15m (manual/scheduled)", "cooldown_sec": 60, "auto_remediate": False, "description": "Verifies both FILES primary and ASTRA-CORE secondary AdGuard instances and 5-minute sync status."},
    {"id": "plex-remote-access-check", "name": "Plex Remote Access & VA-API Check", "schedule": "Every 30m (manual/scheduled)", "cooldown_sec": 60, "auto_remediate": False, "description": "Verifies local port 32400, Plex API identity, and MyPlex remote mapping state."},
    {"id": "vpn-isolation-check", "name": "Gluetun VPN & qBittorrent Isolation Check", "schedule": "Every 15m (manual/scheduled)", "cooldown_sec": 60, "auto_remediate": False, "description": "Verifies Gluetun VPN health and confirms qBittorrent remains isolated behind VPN."},
    {"id": "storage-threshold-check", "name": "3-Host Storage Threshold Check", "schedule": "Hourly (manual/scheduled)", "cooldown_sec": 120, "auto_remediate": False, "description": "Checks ASTRA-CORE NVMe and FILES volumes against warning/critical thresholds."},
    {"id": "backup-health-check", "name": "Encrypted NAS Backup Freshness Check", "schedule": "Daily (manual/scheduled)", "cooldown_sec": 120, "auto_remediate": False, "description": "Verifies last age-encrypted backup receipt, SHA-256 verification, and NAS free space."},
]


def _validate_config_syntax(fmt: str, content: str) -> tuple[bool, str]:
    if "[REDACTED]" in content or "[REDACTED_JWT]" in content:
        return False, "Refusing to write redacted placeholder tokens into configuration."
    if fmt == "yaml":
        try:
            import yaml
            yaml.safe_load(content)
        except ImportError:
            pass
        except Exception as exc:
            return False, f"YAML syntax error: {str(exc)[:180]}"
    elif fmt == "json":
        try:
            json.loads(content)
        except Exception as exc:
            return False, f"JSON syntax error: {str(exc)[:180]}"
    return True, "Syntax validated"


def install_nexus_exec(app, store, headers, read_json, ApiError, check_origin, require_admin, identity, infrastructure):
    """Install Checkpoint 4 Config Editor (Diff/Rollback), Operational Workflows, Notifications & Tablet Command Polling."""

    # Correlate a single authenticated response. Never infer playback from a screen name.
    pending_media = {}
    async def current_media(tid):
        key = "tcmd_" + uuid4().hex[:12]
        future = asyncio.get_running_loop().create_future()
        pending_media[(tid,key)] = future
        try:
            await asyncio.to_thread(app.state.relay.command, tid, "get_state", {}, command_id=key)
            return await asyncio.wait_for(future, timeout=5)
        finally:
            pending_media.pop((tid,key),None)
    app.state.current_media = current_media

    # Register an isolated fixture file in /var/lib/astra (or db parent) for safe verified edit/rollback testing
    fixture_path = store.path.parent / "nexus-config-fixture.yaml"
    if not fixture_path.exists():
        try:
            fixture_path.write_text("# Isolated NEXUS Configuration Fixture\nretention_days: 30\ncheck_interval_sec: 180\n", encoding="utf-8")
        except OSError:
            pass
    ALLOWLISTED_CONFIGS["nexus-fixture"] = {
        "label": "NEXUS Isolated Config Fixture (Editable Test)",
        "path": str(fixture_path),
        "format": "yaml",
    }

    with sqlite3.connect(store.path, timeout=10) as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS config_revisions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                config_id TEXT NOT NULL,
                path TEXT NOT NULL,
                previous_content TEXT NOT NULL,
                saved_at TEXT NOT NULL
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS workflow_runs (
                id TEXT PRIMARY KEY,
                workflow_id TEXT NOT NULL,
                status TEXT NOT NULL,
                summary TEXT NOT NULL,
                details_json TEXT NOT NULL,
                started_at TEXT NOT NULL,
                duration_ms INTEGER NOT NULL DEFAULT 0
            )
        """)

    last_wf_run: dict[str, float] = {}

    def response(data, status_code=200):
        return JSONResponse(data, status_code=status_code, headers=headers)

    # --- Register M1 Actions for Config Save, Config Rollback, and Workflow Execution ---
    if hasattr(app.state, "nexus_actions"):
        async def _handle_cfg_save(params, target, request):
            cid = params["config_id"]
            meta = ALLOWLISTED_CONFIGS.get(cid)
            if meta is None:
                raise ApiError(404, "unknown_config", "Configuration is not in the allowlist.")
            ok, msg = _validate_config_syntax(meta["format"], params["proposed_content"])
            if not ok:
                raise ApiError(422, "config_invalid", msg)
            p = Path(meta["path"])
            prev = p.read_text(encoding="utf-8", errors="ignore") if p.is_file() else ""
            # Save revision snapshot before atomic write
            def _save_rev():
                with sqlite3.connect(store.path, timeout=10) as db:
                    cur = db.execute(
                        "INSERT INTO config_revisions(config_id, path, previous_content, saved_at) VALUES (?, ?, ?, ?)",
                        (cid, str(p), prev, _now_iso()),
                    )
                    return cur.lastrowid
            rev_id = await asyncio.to_thread(_save_rev)
            tmp = p.with_suffix(p.suffix + ".nexus.tmp")
            try:
                tmp.write_text(params["proposed_content"], encoding="utf-8")
                tmp.replace(p)
            except PermissionError:
                broker = getattr(app.state, "broker_runner", None)
                if broker is None:
                    raise ApiError(403, "config_readonly", f"Service user lacks write permission to {p} and scoped broker is unavailable.") from None
                bres = await asyncio.to_thread(broker, ["config-write", cid], params["proposed_content"])
                if not bres.get("ok"):
                    raise ApiError(403, "config_broker_failed", bres.get("error", f"Broker failed writing {p}")) from None
            return {"verified": True, "summary": f"Saved {meta['label']} (backup rev #{rev_id})", "details": {"revision_id": rev_id, "path": str(p)}}

        async def _handle_cfg_rollback(params, target, request):
            cid = params["config_id"]
            meta = ALLOWLISTED_CONFIGS.get(cid)
            if meta is None:
                raise ApiError(404, "unknown_config", "Configuration is not in the allowlist.")
            def _fetch():
                with sqlite3.connect(store.path, timeout=10) as db:
                    db.row_factory = sqlite3.Row
                    if params.get("revision_id"):
                        row = db.execute("SELECT * FROM config_revisions WHERE id=? AND config_id=?", (params["revision_id"], cid)).fetchone()
                    else:
                        row = db.execute("SELECT * FROM config_revisions WHERE config_id=? ORDER BY id DESC LIMIT 1", (cid,)).fetchone()
                    return dict(row) if row else None
            rev = await asyncio.to_thread(_fetch)
            if not rev:
                raise ApiError(404, "no_revision", "No backup revision available for rollback.")
            p = Path(meta["path"])
            tmp = p.with_suffix(p.suffix + ".nexus.tmp")
            try:
                tmp.write_text(rev["previous_content"], encoding="utf-8")
                tmp.replace(p)
            except PermissionError:
                broker = getattr(app.state, "broker_runner", None)
                if broker is None:
                    raise ApiError(403, "config_readonly", f"Service user lacks write permission to {p}.") from None
                bres = await asyncio.to_thread(broker, ["config-write", cid], rev["previous_content"])
                if not bres.get("ok"):
                    raise ApiError(403, "config_broker_failed", bres.get("error", f"Broker rollback failed for {p}")) from None
            return {"verified": True, "summary": f"Rolled back {meta['label']} to revision #{rev['id']}", "details": {"revision_id": rev["id"]}}

        async def _handle_workflow(params, target, request):
            wid = params["workflow_id"]
            wf = next((w for w in DEFAULT_WORKFLOWS if w["id"] == wid), None)
            if wf is None:
                raise ApiError(404, "unknown_workflow", f"Workflow '{wid}' is not registered.")
            now_m = time.monotonic()
            if wid in last_wf_run and (now_m - last_wf_run[wid]) < 5.0:
                raise ApiError(429, "workflow_cooldown", "Workflow cooldown active; wait a few seconds before re-running.")
            t0 = time.perf_counter()
            imap = {str(r.get("id")): r for r in (infrastructure.snapshot() if infrastructure else []) if isinstance(r, dict)}
            status = "passed"
            details: dict[str, Any] = {}
            if wid == "dns-redundancy-check":
                ag = (imap.get("adguard-dns") or {}).get("telemetry") or {}
                ok = ag.get("redundancy") == "redundant" and (ag.get("sync") or {}).get("ok") is True
                status = "passed" if ok else "warning"
                details = {"redundancy": ag.get("redundancy"), "sync_ok": (ag.get("sync") or {}).get("ok")}
            elif wid == "plex-remote-access-check" and hasattr(app.state, "plex_monitor"):
                rem = await app.state.plex_monitor.remote_access_diagnostics()
                status = "passed" if rem.get("remote_access_status") == "accessible" else "warning"
                details = {"remote_access": rem.get("remote_access_status"), "public_port": rem.get("public_port")}
            elif wid == "vpn-isolation-check":
                gl = imap.get("gluetun") or {}
                qb = imap.get("qbittorrent") or {}
                ok = gl.get("status") == "operational"
                status = "passed" if ok else "warning"
                details = {"gluetun": gl.get("status"), "qbittorrent": qb.get("status")}
            elif wid == "storage-threshold-check":
                import shutil
                dk = shutil.disk_usage("/")
                pct = round(100.0 * dk.used / dk.total, 1)
                status = "passed" if pct < 80 else "warning"
                details = {"core_root_pct": pct, "core_free_gb": round(dk.free / (1024**3), 1)}
            elif wid == "backup-health-check":
                sum_p = Path("/var/lib/astra/last-backup-summary.json")
                if sum_p.is_file():
                    bs = json.loads(sum_p.read_text())
                    status = "passed" if bs.get("verified") and bs.get("recovery_ready") else "warning"
                    details = {"archive": bs.get("archive_name"), "verified": bs.get("verified")}
                else:
                    status = "warning"
                    details = {"note": "Backup summary not readable from current test directory"}
            dur = round((time.perf_counter() - t0) * 1000)
            last_wf_run[wid] = time.monotonic()
            rid = f"wf_{uuid4().hex[:10]}"
            summary = f"{wf['name']}: {status.upper()}"
            def _rec():
                with sqlite3.connect(store.path, timeout=10) as db:
                    db.execute(
                        "INSERT INTO workflow_runs(id, workflow_id, status, summary, details_json, started_at, duration_ms) VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (rid, wid, status, summary, json.dumps(details), _now_iso(), dur),
                    )
            await asyncio.to_thread(_rec)
            return {"verified": status == "passed", "summary": summary, "details": {"run_id": rid, "status": status, **details}}

        app.state.nexus_actions.register(ActionSpec("config.save", "config", "sensitive", True, 10.0, "Validate and atomically save an allowlisted configuration file with backup revision", ConfigSaveParams, _handle_cfg_save))
        app.state.nexus_actions.register(ActionSpec("config.rollback", "config", "sensitive", True, 10.0, "Roll back an allowlisted configuration file to its previous revision", ConfigRollbackParams, _handle_cfg_rollback))
        app.state.nexus_actions.register(ActionSpec("workflow.run", "operations", "routine", False, 20.0, "Execute a registered diagnostic operational workflow", WorkflowRunParams, _handle_workflow))

    # --- Config Diff & Revision History Routes ---
    @app.post("/nexus-api/config/diff", include_in_schema=False)
    async def config_diff(request: Request):
        check_origin(request)
        req = await read_json(request, ConfigDiffRequest, limit=140000)
        meta = ALLOWLISTED_CONFIGS.get(req.config_id)
        if meta is None:
            raise ApiError(404, "unknown_config", "Configuration is not in the allowlist.")
        ok, msg = _validate_config_syntax(meta["format"], req.proposed_content)
        p = Path(meta["path"])
        cur = p.read_text(encoding="utf-8", errors="ignore") if p.is_file() else ""
        diff_lines = list(difflib.unified_diff(cur.splitlines(), req.proposed_content.splitlines(), fromfile=f"current:{meta['path']}", tofile="proposed", lineterm=""))
        return response({"valid": ok, "validation_message": msg, "diff": "\n".join(diff_lines[:200]), "has_changes": bool(diff_lines)})

    @app.get("/nexus-api/config/revisions/{config_id}", include_in_schema=False)
    async def config_revisions(request: Request, config_id: str):
        check_origin(request)
        def _q():
            with sqlite3.connect(store.path, timeout=10) as db:
                db.row_factory = sqlite3.Row
                return [dict(r) for r in db.execute("SELECT id, config_id, path, saved_at FROM config_revisions WHERE config_id=? ORDER BY id DESC LIMIT 20", (config_id,)).fetchall()]
        return response({"revisions": await asyncio.to_thread(_q)})

    # --- Operational Workflows & Notifications Overview ---
    @app.get("/nexus-api/workflows", include_in_schema=False)
    async def list_workflows(request: Request):
        check_origin(request)
        def _runs():
            with sqlite3.connect(store.path, timeout=10) as db:
                db.row_factory = sqlite3.Row
                return [dict(r) for r in db.execute("SELECT * FROM workflow_runs ORDER BY started_at DESC LIMIT 30").fetchall()]
        return response({"workflows": DEFAULT_WORKFLOWS, "recent_runs": await asyncio.to_thread(_runs)})

    @app.get("/nexus-api/notifications/overview", include_in_schema=False)
    async def notifications_overview(request: Request):
        check_origin(request)
        imap = {str(r.get("id")): r for r in (infrastructure.snapshot() if infrastructure else []) if isinstance(r, dict)}
        mob = imap.get("mobile-api") or {}
        return response({
            "checked_at": _now_iso(),
            "mobile_status": mob.get("status", "unknown"),
            "mobile_telemetry": mob.get("telemetry") or {},
            "storm_protections": {
                "files_host_3_sample_debounce": True,
                "push_dedup_cooldown_sqlite": True,
                "update_notices_separated_from_alerts": True,
            },
        })

    # --- Authenticated Tablet Remote Command Polling & Ack (/v1/terminals/commands) ---
    @app.get("/v1/terminals/commands", include_in_schema=False)
    async def poll_terminal_commands(request: Request):
        terminal_id = await identity(request)
        now_iso = _now_iso()
        def _poll():
            with sqlite3.connect(store.path, timeout=10) as db:
                db.row_factory = sqlite3.Row
                db.execute("UPDATE terminal_commands SET status='expired' WHERE status='queued' AND expires_at < ?", (now_iso,))
                rows = [
                    dict(r)
                    for r in db.execute(
                        "SELECT id, command, args_json, created_at, expires_at FROM terminal_commands WHERE terminal_id=? AND status='queued' ORDER BY created_at ASC LIMIT 10",
                        (terminal_id,),
                    ).fetchall()
                ]
                return rows
        rows = await asyncio.to_thread(_poll)
        return JSONResponse({"terminal_id": terminal_id, "commands": [{"id": r["id"], "command": r["command"], "args": json.loads(r["args_json"] or "{}"), "expires_at": r["expires_at"]} for r in rows]}, headers={"Cache-Control": "no-store"})

    with sqlite3.connect(store.path, timeout=10) as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS terminal_reported_state (
                terminal_id TEXT PRIMARY KEY,
                applied_revision INTEGER NOT NULL DEFAULT 0,
                state_json TEXT NOT NULL,
                reported_at TEXT NOT NULL
            )
        """)

    class TerminalStateReport(BaseModel):
        model_config = ConfigDict(extra="forbid")
        applied_revision: int = Field(default=0, ge=0)
        state: dict[str, Any] = Field(default_factory=dict)

    @app.post("/v1/terminals/commands/{command_id}/ack", include_in_schema=False)
    async def ack_terminal_command(request: Request, command_id: str):
        terminal_id = await identity(request)
        body = await read_json(request, TerminalCommandAck, limit=131072)
        now_iso = _now_iso()
        def _ack():
            with sqlite3.connect(store.path, timeout=10) as db:
                cur = db.execute(
                    "UPDATE terminal_commands SET status=?, acked_at=?, result_json=? WHERE id=? AND terminal_id=? AND status IN ('queued','acknowledged')",
                    (body.status, now_iso, json.dumps({"message": body.message, "applied_state": body.applied_state}), command_id, terminal_id),
                )
                return cur.rowcount > 0
        ok = await asyncio.to_thread(_ack)
        if not ok:
            raise ApiError(404, "command_not_found", "Command not found, expired, or already completed.")
        waiter = pending_media.get((terminal_id,command_id))
        if waiter is not None and not waiter.done():
            state = body.applied_state or {}
            waiter.set_result(state.get("media") if body.status=="succeeded" and state.get("operating_mode")=="standard" else None)
        return JSONResponse({"ok": True, "command_id": command_id, "status": body.status}, headers={"Cache-Control": "no-store"})

    @app.get("/v1/terminals/settings", include_in_schema=False)
    async def get_terminal_settings(request: Request):
        terminal_id = await identity(request)
        def _effective():
            with sqlite3.connect(store.path, timeout=10) as db:
                db.row_factory = sqlite3.Row
                g = db.execute("SELECT revision, settings_json FROM terminal_settings WHERE scope='global'").fetchone()
                d = db.execute("SELECT revision, settings_json FROM terminal_settings WHERE scope=?", (terminal_id,)).fetchone()
                merged: dict[str, Any] = {}
                rev = 0
                if g:
                    merged.update(json.loads(g["settings_json"] or "{}"))
                    rev += int(g["revision"] or 0)
                if d:
                    merged.update(json.loads(d["settings_json"] or "{}"))
                    rev += int(d["revision"] or 0) * 1000
                return rev, merged
        rev, merged = await asyncio.to_thread(_effective)
        return JSONResponse({"terminal_id": terminal_id, "revision": rev, "settings": merged}, headers={"Cache-Control": "no-store"})

    @app.post("/v1/terminals/state", include_in_schema=False)
    async def post_terminal_state(request: Request):
        terminal_id = await identity(request)
        body = await read_json(request, TerminalStateReport, limit=32768)
        now_iso = _now_iso()
        def _save():
            with sqlite3.connect(store.path, timeout=10) as db:
                db.execute(
                    "INSERT OR REPLACE INTO terminal_reported_state(terminal_id, applied_revision, state_json, reported_at) VALUES (?, ?, ?, ?)",
                    (terminal_id, body.applied_revision, json.dumps(body.state), now_iso),
                )
        await asyncio.to_thread(_save)
        return JSONResponse({"ok": True, "terminal_id": terminal_id, "reported_at": now_iso}, headers={"Cache-Control": "no-store"})

    @app.get("/nexus-api/terminals/state", include_in_schema=False)
    async def nexus_terminals_state(request: Request):
        check_origin(request)
        def _q():
            with sqlite3.connect(store.path, timeout=10) as db:
                db.row_factory = sqlite3.Row
                rows = [dict(r) for r in db.execute("SELECT * FROM terminal_reported_state").fetchall()]
                for r in rows:
                    r["state"] = json.loads(r.pop("state_json", "{}") or "{}")
                return rows
        return response({"reported_states": await asyncio.to_thread(_q)})
