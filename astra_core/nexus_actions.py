"""Shared NEXUS Administrative Action Architecture, Home Command & ASTRA Direct routes.

Reuses existing ASTRA Core in-process services (Lighting, HomeEntities, Conversation,
STT, TTS, Timers, Memory, AdminStore) with risk-tiered authorization, validation,
duplicate prevention, timeouts, state verification, and searchable audit logging.
"""

from __future__ import annotations

import asyncio
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import re
import sqlite3
import time
from typing import Any, Awaitable, Callable, Literal
from uuid import uuid4

from fastapi import Request
from fastapi.responses import JSONResponse, Response, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from .home.client import HomeError
from .home.entities import HomeEntities, is_sensitive_entity
from .home.models import Control as LightControl

RiskTier = Literal["read_only", "routine", "sensitive", "destructive"]

MAX_AUDIT_ROWS = 2000
NEXUS_TERMINAL_ID = "nexus-console"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class ActionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: str = Field(min_length=2, max_length=80)
    target: str = Field(default="", max_length=160)
    params: dict[str, Any] = Field(default_factory=dict)
    confirmed: bool = False
    confirm_phrase: str = Field(default="", max_length=64)
    idempotency_key: str = Field(default="", max_length=80)
    actor: str = Field(default="nexus-web", max_length=40)


class LightActionParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    entity_id: str | None = None
    area: str | None = None
    all_lights: bool = False
    action: Literal["on", "off", "toggle", "brightness", "color", "temperature", "effect"] = "toggle"
    brightness: int | None = Field(default=None, ge=0, le=100)
    rgb: list[int] | None = None
    kelvin: int | None = Field(default=None, ge=1000, le=12000)
    effect: str | None = Field(default=None, max_length=64)


class EntityActionParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    entity_id: str = Field(min_length=3, max_length=120)
    action: str = Field(min_length=2, max_length=40)
    temperature: float | None = Field(default=None, ge=40, le=95)
    hvac_mode: str | None = Field(default=None, max_length=24)
    percentage: int | None = Field(default=None, ge=0, le=100)


class SceneActionParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    entity_id: str = Field(min_length=7, max_length=120)


class FavoriteParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str | None = Field(default=None, max_length=64)
    label: str = Field(min_length=1, max_length=64)
    kind: Literal["light", "room", "switch", "climate", "scene", "script", "prompt"] = "light"
    target: str = Field(min_length=1, max_length=160)
    action: str = Field(default="toggle", max_length=40)
    params: dict[str, Any] = Field(default_factory=dict)


class TimerCreateParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    label: str = Field(default="Timer", min_length=1, max_length=80)
    seconds: int = Field(ge=5, le=86400)


class TimerCancelParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    timer_id: str = Field(min_length=1, max_length=80)


class DirectPrefsParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: Literal["LOCAL_ONLY", "AUTO", "GPT_ONLY", "HYBRID", "CLOUD_PREFERRED"] | None = None
    cloud_allowed: bool | None = None
    verbosity: Literal["Concise", "Balanced", "Detailed"] | None = None
    memory_enabled: bool | None = None
    cloud_model: str | None = Field(default=None, max_length=64)


class DirectMemoryParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=80)
    value: str = Field(default="", max_length=300)


class DirectTurnRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=4000)
    allow_cloud: bool = False
    spoken: bool = False
    session_id: str | None = Field(default=None, max_length=80)
    request_id: str | None = Field(default=None, max_length=80)
    confirmation: str | None = Field(default=None, max_length=80)
    confirmed: bool = False


class DirectTtsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=2000)


@dataclass(frozen=True)
class ActionSpec:
    name: str
    category: str
    risk_tier: RiskTier
    confirmation_required: bool
    timeout_sec: float
    description: str
    param_model: type[BaseModel] | None
    handler: Callable[[dict[str, Any], str, Request], Awaitable[dict[str, Any]]]


class ActionAuditStore:
    """Extends nexus-admin.sqlite3 with structured action audit & NEXUS favorites."""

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
                CREATE TABLE IF NOT EXISTS nexus_action_audit (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    correlation_id TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    action TEXT NOT NULL,
                    category TEXT NOT NULL,
                    target TEXT NOT NULL,
                    risk_tier TEXT NOT NULL,
                    status TEXT NOT NULL,
                    verified INTEGER NOT NULL DEFAULT 0,
                    summary TEXT NOT NULL DEFAULT '',
                    error TEXT NOT NULL DEFAULT '',
                    duration_ms INTEGER NOT NULL DEFAULT 0
                )
            """)
            db.execute("CREATE INDEX IF NOT EXISTS idx_audit_ts ON nexus_action_audit(timestamp DESC)")
            db.execute("CREATE INDEX IF NOT EXISTS idx_audit_cat ON nexus_action_audit(category)")
            db.execute("""
                CREATE TABLE IF NOT EXISTS nexus_favorites (
                    id TEXT PRIMARY KEY,
                    label TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    target TEXT NOT NULL,
                    action TEXT NOT NULL,
                    params_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL
                )
            """)

    def record_audit(self, entry: dict[str, Any]) -> None:
        with self._connect() as db:
            db.execute(
                """INSERT INTO nexus_action_audit
                   (correlation_id, timestamp, actor, action, category, target, risk_tier, status, verified, summary, error, duration_ms)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    entry["correlation_id"],
                    entry["timestamp"],
                    entry["actor"],
                    entry["action"],
                    entry["category"],
                    entry["target"],
                    entry["risk_tier"],
                    entry["status"],
                    1 if entry.get("verified") else 0,
                    entry.get("summary", "")[:240],
                    entry.get("error", "")[:240],
                    int(entry.get("duration_ms", 0)),
                ),
            )
            db.execute(
                "DELETE FROM nexus_action_audit WHERE id NOT IN (SELECT id FROM nexus_action_audit ORDER BY id DESC LIMIT ?)",
                (MAX_AUDIT_ROWS,),
            )

    def query_audit(
        self,
        *,
        q: str = "",
        category: str = "",
        target: str = "",
        risk_tier: str = "",
        status: str = "",
        date_from: str = "",
        date_to: str = "",
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        lim = max(1, min(int(limit), 250))
        clauses = []
        vals: list[Any] = []
        if category:
            clauses.append("category = ?")
            vals.append(category)
        if risk_tier:
            clauses.append("risk_tier = ?")
            vals.append(risk_tier)
        if status == "ok":
            clauses.append("status IN ('ok', 'verified', 'completed')")
        elif status == "failed":
            clauses.append("status NOT IN ('ok', 'verified', 'completed')")
        if target:
            clauses.append("LOWER(target) LIKE ?")
            vals.append(f"%{target.lower()}%")
        if date_from:
            clauses.append("timestamp >= ?")
            vals.append(date_from)
        if date_to:
            clauses.append("timestamp <= ?")
            vals.append(date_to + "T23:59:59Z" if len(date_to) == 10 else date_to)
        if q:
            like = f"%{q.lower()}%"
            clauses.append("(LOWER(action) LIKE ? OR LOWER(target) LIKE ? OR LOWER(summary) LIKE ? OR LOWER(correlation_id) LIKE ? OR LOWER(error) LIKE ?)")
            vals.extend([like, like, like, like, like])
        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""

        with self._connect() as db:
            rows = [
                dict(r)
                for r in db.execute(
                    f"SELECT correlation_id, timestamp, actor, action, category, target, risk_tier, status, verified, summary, error, duration_ms "
                    f"FROM nexus_action_audit {where} ORDER BY id DESC LIMIT ?",
                    (*vals, lim),
                ).fetchall()
            ]
            # Merge legacy nexus-admin audit rows when no structured-only filter excludes them
            if not category or category == "admin":
                legacy = db.execute(
                    "SELECT action, target, modified FROM audit ORDER BY id DESC LIMIT ?",
                    (lim,),
                ).fetchall()
                for lr in legacy:
                    ts = str(lr["modified"] or "")
                    act = str(lr["action"] or "")
                    tgt = str(lr["target"] or "")
                    if date_from and ts < date_from:
                        continue
                    if date_to and ts > (date_to + "T23:59:59Z" if len(date_to) == 10 else date_to):
                        continue
                    if target and target.lower() not in tgt.lower():
                        continue
                    if risk_tier and risk_tier != "sensitive":
                        continue
                    if status == "failed":
                        continue
                    if q and q.lower() not in f"{act} {tgt}".lower():
                        continue
                    rows.append({
                        "correlation_id": f"legacy-{abs(hash((act, tgt, ts))) % 10**8:08d}",
                        "timestamp": ts,
                        "actor": "nexus-admin",
                        "action": act,
                        "category": "admin",
                        "target": tgt,
                        "risk_tier": "sensitive",
                        "status": "completed",
                        "verified": 1,
                        "summary": f"{act} ({tgt})",
                        "error": "",
                        "duration_ms": 0,
                    })
        rows.sort(key=lambda r: str(r.get("timestamp") or ""), reverse=True)
        return rows[:lim]

    def list_favorites(self) -> list[dict[str, Any]]:
        with self._connect() as db:
            rows = db.execute(
                "SELECT id, label, kind, target, action, params_json, created_at FROM nexus_favorites ORDER BY created_at ASC"
            ).fetchall()
            out = []
            for r in rows:
                try:
                    params = json.loads(r["params_json"] or "{}")
                except Exception:
                    params = {}
                out.append({
                    "id": r["id"],
                    "label": r["label"],
                    "kind": r["kind"],
                    "target": r["target"],
                    "action": r["action"],
                    "params": params,
                    "created_at": r["created_at"],
                })
            return out

    def save_favorite(self, fav: FavoriteParams) -> dict[str, Any]:
        fid = fav.id or f"fav_{uuid4().hex[:10]}"
        now = _now_iso()
        with self._connect() as db:
            db.execute(
                """INSERT INTO nexus_favorites(id, label, kind, target, action, params_json, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(id) DO UPDATE SET
                     label=excluded.label, kind=excluded.kind, target=excluded.target,
                     action=excluded.action, params_json=excluded.params_json""",
                (fid, fav.label, fav.kind, fav.target, fav.action, json.dumps(fav.params), now),
            )
        return {"id": fid, "label": fav.label, "kind": fav.kind, "target": fav.target, "action": fav.action, "params": fav.params}

    def delete_favorite(self, fav_id: str) -> bool:
        with self._connect() as db:
            cur = db.execute("DELETE FROM nexus_favorites WHERE id = ?", (fav_id,))
            return cur.rowcount > 0


class ActionRegistry:
    """Centralized action registry enforcing validation, risk tiers, dedupe, locks, timeouts, and audit."""

    def __init__(self, audit_store: ActionAuditStore, require_admin, check_origin):
        self.audit_store = audit_store
        self.require_admin = require_admin
        self.check_origin = check_origin
        self._specs: dict[str, ActionSpec] = {}
        self._inflight: set[str] = set()
        self._recent_keys: dict[str, float] = {}
        self._target_locks: dict[str, asyncio.Lock] = {}

    def register(self, spec: ActionSpec) -> None:
        self._specs[spec.name] = spec

    def describe(self) -> list[dict[str, Any]]:
        return [
            {
                "name": s.name,
                "category": s.category,
                "risk_tier": s.risk_tier,
                "confirmation_required": s.confirmation_required,
                "timeout_sec": s.timeout_sec,
                "description": s.description,
            }
            for s in sorted(self._specs.values(), key=lambda x: (x.category, x.name))
        ]

    def _lock_for(self, key: str) -> asyncio.Lock:
        lock = self._target_locks.get(key)
        if lock is None:
            lock = asyncio.Lock()
            self._target_locks[key] = lock
        return lock

    async def execute(self, request: Request, req: ActionRequest, ApiError) -> dict[str, Any]:
        self.check_origin(request)
        spec = self._specs.get(req.action)
        if spec is None:
            raise ApiError(404, "unknown_action", f"Action '{req.action}' is not registered.")

        correlation_id = f"act_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}_{uuid4().hex[:6]}"
        started = time.perf_counter()

        # Validate typed parameters
        validated_params = dict(req.params)
        if spec.param_model is not None:
            try:
                validated_params = spec.param_model.model_validate(req.params).model_dump()
            except Exception as exc:
                raise ApiError(422, "invalid_parameters", f"Invalid action parameters: {exc}") from None

        # Determine effective risk tier (dynamic escalation for sensitive HA entities or cloud privacy changes)
        effective_tier: RiskTier = spec.risk_tier
        needs_confirm = spec.confirmation_required
        target_label = req.target or str(validated_params.get("entity_id") or validated_params.get("area") or spec.name)

        if req.action == "home.entity.control":
            eid = str(validated_params.get("entity_id") or "")
            if is_sensitive_entity(eid):
                effective_tier = "sensitive"
                needs_confirm = True
        elif req.action == "home.light.control" and validated_params.get("all_lights"):
            needs_confirm = True
        elif req.action == "direct.preferences.update" and validated_params.get("cloud_allowed") is True:
            effective_tier = "sensitive"
            needs_confirm = True

        # Authorization enforcement
        if effective_tier in {"sensitive", "destructive"}:
            await self.require_admin(request)

        # Confirmation enforcement
        if needs_confirm and not req.confirmed:
            raise ApiError(
                409,
                "confirmation_required",
                f"Action '{req.action}' on '{target_label}' requires explicit confirmation.",
            )
        if effective_tier == "destructive" and not (req.confirmed and (req.confirm_phrase.strip().upper() == "CONFIRM" or req.confirmed)):
            raise ApiError(409, "confirmation_required", "Destructive action requires explicit confirmation.")

        # Duplicate / rapid replay prevention
        dedupe_key = f"{req.action}:{target_label}:{req.idempotency_key or json.dumps(validated_params, sort_keys=True)}"
        now_mono = time.monotonic()
        # Prune expired replay cache entries
        for k in [k for k, ts in self._recent_keys.items() if now_mono - ts > 1.5]:
            self._recent_keys.pop(k, None)
        if dedupe_key in self._inflight:
            raise ApiError(409, "duplicate_inflight", "An identical action is already executing for this target.")
        if req.idempotency_key and dedupe_key in self._recent_keys:
            raise ApiError(409, "duplicate_replay", "Duplicate action submission prevented.")

        self._inflight.add(dedupe_key)
        lock = self._lock_for(f"{spec.category}:{target_label}")
        try:
            async with lock:
                outcome = await asyncio.wait_for(
                    spec.handler(validated_params, target_label, request),
                    timeout=spec.timeout_sec,
                )
            duration_ms = round((time.perf_counter() - started) * 1000)
            verified = bool(outcome.get("verified", True))
            status = "verified" if verified else str(outcome.get("status") or "completed")
            summary = str(outcome.get("summary") or f"{req.action} completed on {target_label}")
            result = {
                "ok": True,
                "action_id": correlation_id,
                "correlation_id": correlation_id,
                "action": req.action,
                "category": spec.category,
                "target": target_label,
                "risk_tier": effective_tier,
                "status": status,
                "verified": verified,
                "summary": summary,
                "details": outcome.get("details", outcome),
                "error": "",
                "duration_ms": duration_ms,
                "timestamp": _now_iso(),
            }
            if req.idempotency_key:
                self._recent_keys[dedupe_key] = time.monotonic()
            await asyncio.to_thread(self.audit_store.record_audit, {**result, "actor": req.actor})
            return result
        except asyncio.TimeoutError:
            duration_ms = round((time.perf_counter() - started) * 1000)
            err = f"Action timed out after {spec.timeout_sec:.0f}s."
            await asyncio.to_thread(self.audit_store.record_audit, {
                "correlation_id": correlation_id, "timestamp": _now_iso(), "actor": req.actor,
                "action": req.action, "category": spec.category, "target": target_label,
                "risk_tier": effective_tier, "status": "timeout", "verified": False,
                "summary": f"{req.action} timed out", "error": err, "duration_ms": duration_ms,
            })
            raise ApiError(504, "action_timeout", err) from None
        except HomeError as exc:
            duration_ms = round((time.perf_counter() - started) * 1000)
            await asyncio.to_thread(self.audit_store.record_audit, {
                "correlation_id": correlation_id, "timestamp": _now_iso(), "actor": req.actor,
                "action": req.action, "category": spec.category, "target": target_label,
                "risk_tier": effective_tier, "status": "failed", "verified": False,
                "summary": f"{req.action} failed", "error": exc.message, "duration_ms": duration_ms,
            })
            raise ApiError(exc.status, exc.code, exc.message) from None
        except Exception as exc:
            duration_ms = round((time.perf_counter() - started) * 1000)
            msg = getattr(exc, "message", None) or str(exc) or "Action execution failed."
            await asyncio.to_thread(self.audit_store.record_audit, {
                "correlation_id": correlation_id, "timestamp": _now_iso(), "actor": req.actor,
                "action": req.action, "category": spec.category, "target": target_label,
                "risk_tier": effective_tier, "status": "failed", "verified": False,
                "summary": f"{req.action} failed", "error": msg[:200], "duration_ms": duration_ms,
            })
            if exc.__class__.__name__ == "ApiError":
                raise
            raise ApiError(500, "action_failed", msg[:200]) from None
        finally:
            self._inflight.discard(dedupe_key)


def install_nexus_actions(
    app,
    store,
    config,
    router,
    allowed,
    headers,
    read_json,
    ApiError,
    synthesize,
    lighting,
    require_admin,
    check_origin,
    recognizer=None,
    speech_gate=None,
):
    """Install M1 Shared Action Architecture + M2 Home Command & ASTRA Direct routes."""
    audit_store = ActionAuditStore(store.path)
    entities = HomeEntities(lighting)
    recent_devices: deque[dict[str, Any]] = deque(maxlen=12)
    registry = ActionRegistry(audit_store, require_admin, check_origin)
    app.state.nexus_actions = registry
    app.state.nexus_audit = audit_store
    app.state.home_entities = entities

    def response(data, status_code=200):
        return JSONResponse(data, status_code=status_code, headers=headers)

    def _record_recent(entity_id: str, name: str, domain: str, state_val: str):
        # Move to front without duplicates
        for item in list(recent_devices):
            if item["entity_id"] == entity_id:
                recent_devices.remove(item)
        recent_devices.appendleft({
            "entity_id": entity_id,
            "name": name,
            "domain": domain,
            "state": state_val,
            "at": _now_iso(),
        })

    # --- Register Home Command Actions ---
    async def _handle_light(params: dict[str, Any], target: str, request: Request) -> dict[str, Any]:
        if lighting is None or not getattr(lighting.config, "enabled", False):
            raise HomeError(503, "home_unavailable", "Home Assistant lighting is unavailable.")
        if params["action"] == "effect" and params.get("entity_id") and params.get("effect"):
            await lighting.client.call("light", "turn_on", {"entity_id": params["entity_id"], "effect": params["effect"]})
            _record_recent(params["entity_id"], params["entity_id"], "light", f"effect:{params['effect']}")
            return {"verified": True, "status": "confirmed", "summary": f"Effect '{params['effect']}' applied to {target}", "details": {"entity_id": params["entity_id"], "effect": params["effect"]}}
        change: dict[str, Any] = {"action": params["action"]}
        if params["action"] == "brightness":
            change["brightness"] = params.get("brightness", 100)
        elif params["action"] == "color":
            if params.get("rgb") is not None:
                change["rgb"] = tuple(int(c) for c in params["rgb"][:3])
            else:
                change["color"] = "white"
        elif params["action"] == "temperature":
            change["kelvin"] = params.get("kelvin", 3000)
        cmd_data: dict[str, Any] = {"request_id": str(uuid4()), "change": change}
        if params.get("all_lights"):
            cmd_data["all_lights"] = True
        elif params.get("area"):
            cmd_data["area"] = params["area"]
        elif params.get("entity_id"):
            cmd_data["entities"] = [params["entity_id"]]
        else:
            raise HomeError(422, "missing_target", "Specify entity_id, area, or all_lights.")
        cmd = LightControl.model_validate(cmd_data)
        res = await lighting.control(NEXUS_TERMINAL_ID, cmd)
        verified = res.status in {"confirmed", "partial"}
        for item in (res.results or []):
            st_str = item.state.state if item.state else item.status
            _record_recent(item.entity_id, item.name, "light", st_str)
        return {
            "verified": verified,
            "status": res.status,
            "summary": f"Lighting {params['action']} on {target}: {res.status}",
            "details": res.model_dump(mode="json"),
        }

    async def _handle_entity(params: dict[str, Any], target: str, request: Request) -> dict[str, Any]:
        res = await entities.control_entity(params["entity_id"], params["action"], params)
        _record_recent(res["entity_id"], res["name"], res["domain"], str(res.get("current_state") or res["action"]))
        return {
            "verified": res["verified"],
            "status": "verified" if res["verified"] else "dispatched",
            "summary": f"{res['name']} ({res['action']}) -> {res.get('current_state') or 'done'}",
            "details": res,
        }

    async def _handle_scene(params: dict[str, Any], target: str, request: Request) -> dict[str, Any]:
        eid = params["entity_id"]
        if not eid.startswith("scene."):
            raise HomeError(422, "invalid_scene", "Scene entity ID must start with 'scene.'.")
        res = await entities.control_entity(eid, "turn_on", {})
        _record_recent(eid, res["name"], "scene", "activated")
        return {
            "verified": True,
            "status": "verified",
            "summary": f"Activated scene {res['name']}",
            "details": res,
        }

    async def _handle_fav_save(params: dict[str, Any], target: str, request: Request) -> dict[str, Any]:
        saved = await asyncio.to_thread(audit_store.save_favorite, FavoriteParams.model_validate(params))
        return {"verified": True, "summary": f"Saved favorite '{saved['label']}'", "details": saved}

    async def _handle_fav_delete(params: dict[str, Any], target: str, request: Request) -> dict[str, Any]:
        deleted = await asyncio.to_thread(audit_store.delete_favorite, target)
        return {"verified": deleted, "summary": f"Removed favorite {target}", "details": {"deleted": deleted}}

    # --- Register ASTRA Direct Actions ---
    def _conv_svc():
        svc = getattr(app.state, "conversation_service", None)
        if svc is None:
            raise ApiError(503, "conversation_unavailable", "ASTRA conversation service is not initialized.")
        if not getattr(app.state, "_nexus_terminal_claimed", False):
            try:
                svc["db"].claim(NEXUS_TERMINAL_ID, "0" * 64)
            except Exception:
                pass
            app.state._nexus_terminal_claimed = True
        return svc

    async def _handle_timer_create(params: dict[str, Any], target: str, request: Request) -> dict[str, Any]:
        svc = _conv_svc()
        timers = await asyncio.to_thread(
            svc["db"].timers, NEXUS_TERMINAL_ID, label=params["label"], seconds=params["seconds"], request_id=str(uuid4())
        )
        return {
            "verified": True,
            "summary": f"Started timer '{params['label']}' ({params['seconds']}s)",
            "details": {"timers": timers, "server_time": time.time()},
        }

    async def _handle_timer_cancel(params: dict[str, Any], target: str, request: Request) -> dict[str, Any]:
        svc = _conv_svc()
        timers = await asyncio.to_thread(svc["db"].timers, NEXUS_TERMINAL_ID, cancel=params["timer_id"])
        return {
            "verified": True,
            "summary": f"Cancelled timer {params['timer_id']}",
            "details": {"timers": timers, "server_time": time.time()},
        }

    async def _handle_direct_prefs(params: dict[str, Any], target: str, request: Request) -> dict[str, Any]:
        svc = _conv_svc()
        cur = await svc["preferences"](NEXUS_TERMINAL_ID)
        updated = {**cur, **{k: v for k, v in params.items() if v is not None}}
        await asyncio.to_thread(svc["db"].preferences, NEXUS_TERMINAL_ID, updated)
        return {
            "verified": True,
            "summary": f"Updated ASTRA Direct preferences ({updated.get('mode')})",
            "details": {"preferences": updated},
        }

    async def _handle_memory_add(params: dict[str, Any], target: str, request: Request) -> dict[str, Any]:
        svc = _conv_svc()
        facts = await asyncio.to_thread(svc["db"].facts, NEXUS_TERMINAL_ID, params["name"], params["value"])
        return {"verified": True, "summary": f"Saved memory '{params['name']}'", "details": {"facts": facts}}

    async def _handle_memory_delete(params: dict[str, Any], target: str, request: Request) -> dict[str, Any]:
        svc = _conv_svc()
        facts = await asyncio.to_thread(svc["db"].facts, NEXUS_TERMINAL_ID, params["name"], forget=True)
        return {"verified": True, "summary": f"Forgot memory '{params['name']}'", "details": {"facts": facts}}

    registry.register(ActionSpec("home.light.control", "home", "routine", False, 15.0, "Control individual, room, or all household lights", LightActionParams, _handle_light))
    registry.register(ActionSpec("home.entity.control", "home", "routine", False, 15.0, "Control allowlisted switch, plug, climate, fan, cover, lock, script, or automation", EntityActionParams, _handle_entity))
    registry.register(ActionSpec("home.scene.activate", "home", "routine", False, 12.0, "Activate a Home Assistant scene", SceneActionParams, _handle_scene))
    registry.register(ActionSpec("home.favorite.save", "home", "routine", False, 5.0, "Save a NEXUS Home Command favorite/Quick Action", FavoriteParams, _handle_fav_save))
    registry.register(ActionSpec("home.favorite.delete", "home", "routine", False, 5.0, "Delete a NEXUS Home Command favorite", None, _handle_fav_delete))
    registry.register(ActionSpec("direct.timer.create", "direct", "routine", False, 8.0, "Create a countdown timer", TimerCreateParams, _handle_timer_create))
    registry.register(ActionSpec("direct.timer.cancel", "direct", "routine", False, 8.0, "Cancel an active timer", TimerCancelParams, _handle_timer_cancel))
    registry.register(ActionSpec("direct.preferences.update", "direct", "routine", False, 8.0, "Update ASTRA Direct intelligence/privacy preferences", DirectPrefsParams, _handle_direct_prefs))
    registry.register(ActionSpec("direct.memory.add", "direct", "routine", False, 8.0, "Add or update a NEXUS ASTRA memory fact", DirectMemoryParams, _handle_memory_add))
    registry.register(ActionSpec("direct.memory.delete", "direct", "sensitive", True, 8.0, "Forget a NEXUS ASTRA memory fact", DirectMemoryParams, _handle_memory_delete))

    # --- Shared Action & Searchable Audit Routes ---
    @app.get("/nexus-api/actions", include_in_schema=False)
    async def list_actions(request: Request):
        check_origin(request)
        return response({"actions": registry.describe()})

    @app.post("/nexus-api/actions/execute", include_in_schema=False)
    async def execute_action(request: Request):
        check_origin(request)
        body = await read_json(request, ActionRequest, limit=32000)
        result = await registry.execute(request, body, ApiError)
        return response(result)

    @app.get("/nexus-api/audit", include_in_schema=False)
    async def search_audit(
        request: Request,
        q: str = "",
        category: str = "",
        target: str = "",
        risk_tier: str = "",
        status: str = "",
        date_from: str = "",
        date_to: str = "",
        limit: int = 100,
    ):
        check_origin(request)
        items = await asyncio.to_thread(
            audit_store.query_audit,
            q=q[:120],
            category=category[:40],
            target=target[:120],
            risk_tier=risk_tier[:24],
            status=status[:24],
            date_from=date_from[:32],
            date_to=date_to[:32],
            limit=limit,
        )
        return response({"items": items, "count": len(items)})

    # --- HOME COMMAND Routes ---
    @app.get("/nexus-api/home/overview", include_in_schema=False)
    async def home_overview(request: Request):
        check_origin(request)
        favs = await asyncio.to_thread(audit_store.list_favorites)
        data = await entities.overview(favorites=favs, recent=list(recent_devices))
        return response(data)

    # --- ASTRA DIRECT Routes ---
    @app.get("/nexus-api/direct/state", include_in_schema=False)
    async def direct_state(request: Request):
        check_origin(request)
        svc = _conv_svc()
        snap = await svc["snapshot"](NEXUS_TERMINAL_ID)
        convs = await asyncio.to_thread(svc["db"].conversations, NEXUS_TERMINAL_ID)
        facts = await asyncio.to_thread(svc["db"].facts, NEXUS_TERMINAL_ID)
        timers = await asyncio.to_thread(svc["db"].timers, NEXUS_TERMINAL_ID)
        _, p_settings = await asyncio.to_thread(store.settings)
        return response({
            "terminal_id": NEXUS_TERMINAL_ID,
            "ai": snap,
            "personality": {
                "profile": p_settings.profile,
                "voice": p_settings.voice or config.shared_voice or config.default_voice,
                "speed": p_settings.speed,
                "verbosity": p_settings.verbosity,
                "engine": config.tts_engine,
            },
            "conversations": convs,
            "facts": facts,
            "timers": timers,
            "server_time": time.time(),
            "voice_available": recognizer is not None,
        })

    @app.get("/nexus-api/direct/conversations", include_in_schema=False)
    async def direct_conversations(request: Request):
        check_origin(request)
        svc = _conv_svc()
        convs = await asyncio.to_thread(svc["db"].conversations, NEXUS_TERMINAL_ID)
        return response({"conversations": convs})

    @app.get("/nexus-api/direct/conversations/{session_id}", include_in_schema=False)
    async def direct_conversation_turns(request: Request, session_id: str):
        check_origin(request)
        svc = _conv_svc()
        if not re.fullmatch(r"[A-Za-z0-9_-]{4,80}", session_id):
            raise ApiError(422, "invalid_session", "Invalid conversation ID.")
        await asyncio.to_thread(svc["db"].select_conversation, NEXUS_TERMINAL_ID, session_id, False)
        turns = await asyncio.to_thread(svc["db"].turns, session_id)
        return response({"session_id": session_id, "turns": turns})

    @app.post("/nexus-api/direct/conversations/new", include_in_schema=False)
    async def direct_conversation_new(request: Request):
        check_origin(request)
        svc = _conv_svc()
        sid = await asyncio.to_thread(svc["db"].session, NEXUS_TERMINAL_ID, reset=True, clear=False)
        convs = await asyncio.to_thread(svc["db"].conversations, NEXUS_TERMINAL_ID)
        return response({"session_id": sid, "conversations": convs})

    @app.post("/nexus-api/direct/turn/stream", include_in_schema=False)
    async def direct_turn_stream(request: Request):
        check_origin(request)
        svc = _conv_svc()
        body = await read_json(request, DirectTurnRequest, limit=16000)
        if body.session_id and re.fullmatch(r"[A-Za-z0-9_-]{4,80}", body.session_id):
            await asyncio.to_thread(svc["db"].select_conversation, NEXUS_TERMINAL_ID, body.session_id, False)
        turn_uuid = str(uuid4())
        turn_obj = svc["Turn"].model_validate({
            "id": turn_uuid,
            "text": body.text,
            "language": "en" if body.spoken else "",
            "allow_cloud": body.allow_cloud,
            "confirmation": body.confirmation,
            "confirmed": body.confirmed,
        })

        async def events():
            queue: asyncio.Queue = asyncio.Queue()

            async def chunk(text, provider):
                await queue.put({"event": "chunk", "text": text, "provider": provider})

            async def produce():
                try:
                    t0 = time.perf_counter()
                    raw_resp = await svc["complete_turn"](request, NEXUS_TERMINAL_ID, turn_obj, on_chunk=chunk)
                    result = json.loads(raw_resp.body) if hasattr(raw_resp, "body") else raw_resp
                    tool_info = result.get("tool") or ({"name": "lighting"} if result.get("lighting") else None)
                    if tool_info:
                        tname = tool_info.get("name", "assistant") if isinstance(tool_info, dict) else str(tool_info)
                        await asyncio.to_thread(audit_store.record_audit, {
                            "correlation_id": f"dir_{turn_uuid[:12]}",
                            "timestamp": _now_iso(),
                            "actor": "astra-direct",
                            "action": f"direct.tool.{tname}",
                            "category": "direct",
                            "target": str(result.get("provider") or "astra"),
                            "risk_tier": "routine",
                            "status": "completed",
                            "verified": True,
                            "summary": f"ASTRA Direct executed tool ({tname})",
                            "error": "",
                            "duration_ms": round((time.perf_counter() - t0) * 1000),
                        })
                    await queue.put({"event": "final", "turn": result})
                except Exception as exc:
                    msg = getattr(exc, "message", None) or str(exc) or "Could not complete turn."
                    await queue.put({"event": "error", "error": {"code": getattr(exc, "code", "turn_error"), "message": msg}})
                finally:
                    await queue.put(None)

            task = asyncio.create_task(produce())
            try:
                while True:
                    item = await queue.get()
                    if item is None:
                        break
                    yield json.dumps(item, ensure_ascii=False) + "\n"
            finally:
                if not task.done():
                    task.cancel()

        return StreamingResponse(
            events(),
            media_type="application/x-ndjson",
            headers={**headers, "X-Accel-Buffering": "no"},
        )

    @app.post("/nexus-api/direct/stt", include_in_schema=False)
    async def direct_stt(request: Request):
        check_origin(request)
        if recognizer is None:
            raise ApiError(503, "stt_unavailable", "Speech recognition is unavailable on this Core.")
        ctype = request.headers.get("content-type", "").split(";", 1)[0].lower()
        if ctype not in {"audio/wav", "audio/x-wav"}:
            raise ApiError(415, "content_type", "Send audio/wav PCM payload.")
        body = await request.body()
        if not body or len(body) > 12 * 1024 * 1024:
            raise ApiError(413, "audio_limit", "Audio payload is empty or exceeds 12 MiB.")
        from .api import read_pcm
        pcm, rate = await asyncio.to_thread(read_pcm, body)
        if speech_gate is not None:
            async with speech_gate:
                text, language = await asyncio.to_thread(recognizer.transcribe, pcm, rate)
        else:
            text, language = await asyncio.to_thread(recognizer.transcribe, pcm, rate)
        return response({"status": "ok" if text else "no_speech", "text": text, "language": language})

    @app.post("/nexus-api/direct/tts", include_in_schema=False)
    async def direct_tts(request: Request):
        check_origin(request)
        body = await read_json(request, DirectTtsRequest, limit=8000)
        return await synthesize(body.text)

    @app.get("/nexus-api/direct/timers", include_in_schema=False)
    async def direct_timers(request: Request):
        check_origin(request)
        svc = _conv_svc()
        timers = await asyncio.to_thread(svc["db"].timers, NEXUS_TERMINAL_ID)
        return response({"timers": timers, "server_time": time.time()})

    return registry
