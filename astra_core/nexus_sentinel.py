"""Checkpoint 5 — Priority 1: SENTINEL Security Center Persistent Event History & Analytics.

- Persists ALL received camera sound and motion detections into nexus-admin.sqlite3
  (including events that did NOT activate monitoring, with exact suppression reasons)
- Tracks timestamps, camera, sensor, trigger type, armed state, suppression reason,
  terminal delivery/ack, and playback result
- Separates active incidents from historical events (events remain available after
  monitoring/incident ends)
- Configurable retention defaulting to 90 days (bounded pruning; never records audio/video)
- Preserves existing SENTINEL wake/listen/volume behavior in home/cameras.py
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
import json
import sqlite3
from typing import Any
from uuid import uuid4

from fastapi import Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from .home.cameras import BEDROOM, SOUND_TRIGGERS

SENSOR_TO_CAMERA = {sensor: cam for cam, sensor in SOUND_TRIGGERS.items()}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def classify_trigger_type(entity_id: str, device_class: str = "", friendly_name: str = "") -> str:
    blob = f"{entity_id} {device_class} {friendly_name}".lower()
    if any(k in blob for k in ("sound", "noise", "cry", "audio", "bark")):
        return "sound"
    if any(k in blob for k in ("person", "human", "face")):
        return "person"
    if any(k in blob for k in ("motion", "movement")):
        return "motion"
    if "occupancy" in blob or "presence" in blob:
        return "occupancy"
    if any(k in blob for k in ("door", "window", "opening", "garage")):
        return "door"
    return "other"


def is_camera_or_security_sensor(entity_id: str, device_class: str = "", friendly_name: str = "") -> bool:
    if not isinstance(entity_id, str) or not entity_id.startswith("binary_sensor."):
        return False
    if entity_id in SENSOR_TO_CAMERA:
        return True
    dc = str(device_class or "").lower()
    if dc in {"sound", "motion", "occupancy", "door", "window", "opening", "tamper", "vibration"}:
        return True
    low = f"{entity_id} {friendly_name}".lower()
    return any(k in low for k in ("noise", "sound", "motion", "camera", "cam_", "person", "cry", "jensen", "doorbell", "porch", "driveway"))


class SentinelConfigForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    retention_days: int = Field(ge=7, le=365, default=90)


class SentinelCamerasConfigForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    monitored_cameras: list[str] = Field(default_factory=list, max_length=24)
    terminal_assignments: dict[str, dict[str, Any]] = Field(default_factory=dict)


class FeaturedCameraForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    camera_entity: str = Field(min_length=8, max_length=160)


class SentinelStore:
    """Persistent SENTINEL event & incident ledger backed by nexus-admin.sqlite3."""

    def __init__(self, db_path):
        self.db_path = db_path
        self._last_prune_ts = 0.0
        self._init_schema()

    def _connect(self):
        con = sqlite3.connect(self.db_path, timeout=10)
        con.row_factory = sqlite3.Row
        return con

    def _init_schema(self):
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS sentinel_config (
                    id INTEGER PRIMARY KEY CHECK(id=1),
                    retention_days INTEGER NOT NULL DEFAULT 90,
                    updated_at TEXT NOT NULL
                )
            """)
            db.execute(
                "INSERT OR IGNORE INTO sentinel_config (id, retention_days, updated_at) VALUES (1, 90, ?)",
                (_now_iso(),),
            )
            db.execute("""
                CREATE TABLE IF NOT EXISTS sentinel_events (
                    id TEXT PRIMARY KEY,
                    occurred_at TEXT NOT NULL,
                    camera_entity TEXT NOT NULL DEFAULT '',
                    camera_name TEXT NOT NULL DEFAULT '',
                    sensor_entity TEXT NOT NULL,
                    trigger_type TEXT NOT NULL DEFAULT 'motion',
                    old_state TEXT NOT NULL DEFAULT '',
                    new_state TEXT NOT NULL DEFAULT '',
                    armed INTEGER NOT NULL DEFAULT 0,
                    armed_terminals TEXT NOT NULL DEFAULT '[]',
                    activated_monitoring INTEGER NOT NULL DEFAULT 0,
                    suppression_reason TEXT NOT NULL DEFAULT '',
                    terminal_delivered INTEGER NOT NULL DEFAULT 0,
                    delivered_terminals TEXT NOT NULL DEFAULT '[]',
                    playback_result TEXT NOT NULL DEFAULT 'not_requested',
                    active INTEGER NOT NULL DEFAULT 0,
                    resolved_at TEXT NOT NULL DEFAULT '',
                    source TEXT NOT NULL DEFAULT 'home_assistant'
                )
            """)
            db.execute("CREATE INDEX IF NOT EXISTS idx_sent_occ ON sentinel_events(occurred_at DESC)")
            db.execute("CREATE INDEX IF NOT EXISTS idx_sent_active ON sentinel_events(active, occurred_at DESC)")
            db.execute("CREATE INDEX IF NOT EXISTS idx_sent_sensor ON sentinel_events(sensor_entity, occurred_at DESC)")
            db.execute("""
                CREATE TABLE IF NOT EXISTS sentinel_cameras_config (
                    id INTEGER PRIMARY KEY CHECK(id=1),
                    monitored_cameras TEXT NOT NULL DEFAULT '[]',
                    terminal_assignments TEXT NOT NULL DEFAULT '{}',
                    updated_at TEXT NOT NULL
                )
            """)
            db.execute(
                "INSERT OR IGNORE INTO sentinel_cameras_config (id, monitored_cameras, terminal_assignments, updated_at) VALUES (1, ?, '{}', ?)",
                (json.dumps([BEDROOM]), _now_iso()),
            )

    def get_cameras_config(self) -> dict[str, Any]:
        with self._connect() as db:
            row = db.execute("SELECT monitored_cameras, terminal_assignments, updated_at FROM sentinel_cameras_config WHERE id=1").fetchone()
            if not row:
                return {"monitored_cameras": [BEDROOM], "terminal_assignments": {}, "updated_at": _now_iso()}
            return {
                "monitored_cameras": json.loads(row["monitored_cameras"] or "[]"),
                "terminal_assignments": json.loads(row["terminal_assignments"] or "{}"),
                "updated_at": row["updated_at"],
            }

    def save_cameras_config(self, monitored: list[str], assignments: dict[str, dict[str, Any]]) -> dict[str, Any]:
        now = _now_iso()
        clean_mon = [c.strip() for c in monitored if isinstance(c, str) and c.strip().startswith("camera.")]
        clean_asg: dict[str, dict[str, Any]] = {}
        for tid, val in (assignments or {}).items():
            if not isinstance(val, dict):
                continue
            alerts = [c.strip() for c in (val.get("alert_cameras") or []) if isinstance(c, str) and c.strip().startswith("camera.")]
            feat = str(val.get("featured_camera") or "").strip()
            clean_asg[str(tid)] = {
                "alert_cameras": alerts,
                "featured_camera": feat if feat.startswith("camera.") else "",
            }
        with self._connect() as db:
            db.execute(
                "INSERT OR REPLACE INTO sentinel_cameras_config (id, monitored_cameras, terminal_assignments, updated_at) VALUES (1, ?, ?, ?)",
                (json.dumps(clean_mon), json.dumps(clean_asg), now),
            )
        return self.get_cameras_config()

    def set_terminal_featured_camera(self, terminal_id: str, camera_entity: str) -> dict[str, Any]:
        cfg = self.get_cameras_config()
        asg = cfg.get("terminal_assignments") or {}
        cur = asg.get(terminal_id) or {"alert_cameras": cfg.get("monitored_cameras") or [BEDROOM]}
        cur["featured_camera"] = camera_entity
        asg[terminal_id] = cur
        return self.save_cameras_config(cfg.get("monitored_cameras") or [BEDROOM], asg)

    def get_config(self) -> dict[str, Any]:
        with self._connect() as db:
            row = db.execute("SELECT retention_days, updated_at FROM sentinel_config WHERE id=1").fetchone()
            return dict(row) if row else {"retention_days": 90, "updated_at": _now_iso()}

    def set_retention_days(self, days: int) -> dict[str, Any]:
        days = max(7, min(365, int(days)))
        now = _now_iso()
        with self._connect() as db:
            db.execute(
                "INSERT OR REPLACE INTO sentinel_config (id, retention_days, updated_at) VALUES (1, ?, ?)",
                (days, now),
            )
        pruned = self.prune_expired(force=True)
        return {"retention_days": days, "updated_at": now, "pruned_count": pruned}

    def prune_expired(self, *, force: bool = False) -> int:
        import time
        now_m = time.monotonic()
        if not force and now_m - self._last_prune_ts < 1800:
            return 0
        self._last_prune_ts = now_m
        days = self.get_config().get("retention_days", 90)
        cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")
        with self._connect() as db:
            cur = db.execute("DELETE FROM sentinel_events WHERE active = 0 AND occurred_at < ?", (cutoff,))
            return cur.rowcount

    def record_event(
        self,
        *,
        sensor_entity: str,
        camera_entity: str = "",
        camera_name: str = "",
        trigger_type: str = "motion",
        old_state: str = "",
        new_state: str = "on",
        armed: bool = False,
        armed_terminals: list[str] | None = None,
        activated_monitoring: bool = False,
        suppression_reason: str = "",
        terminal_delivered: bool = False,
        delivered_terminals: list[str] | None = None,
        playback_result: str = "not_requested",
        active: bool | None = None,
        source: str = "home_assistant",
    ) -> dict[str, Any]:
        now = _now_iso()
        eid = f"sent_{uuid4().hex[:12]}"
        is_active = bool(activated_monitoring) if active is None else bool(active)
        cam_ent = camera_entity or SENSOR_TO_CAMERA.get(sensor_entity, "")
        cam_nm = camera_name or ("Jensen's Bedroom Camera" if cam_ent == BEDROOM else (cam_ent or sensor_entity))
        with self._connect() as db:
            db.execute(
                """INSERT INTO sentinel_events
                   (id, occurred_at, camera_entity, camera_name, sensor_entity, trigger_type,
                    old_state, new_state, armed, armed_terminals, activated_monitoring,
                    suppression_reason, terminal_delivered, delivered_terminals,
                    playback_result, active, resolved_at, source)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    eid, now, cam_ent, cam_nm[:140], sensor_entity[:160], trigger_type[:32],
                    str(old_state)[:40], str(new_state)[:40], int(armed),
                    json.dumps(armed_terminals or []), int(activated_monitoring),
                    suppression_reason[:120], int(terminal_delivered),
                    json.dumps(delivered_terminals or []), playback_result[:64],
                    int(is_active), "" if is_active else now, source[:40],
                ),
            )
        self.prune_expired(force=False)
        return self.get_event(eid) or {"id": eid, "occurred_at": now}

    def resolve_sensor_incidents(self, sensor_entity: str) -> int:
        """Marks active incidents for a sensor as resolved when the sensor returns to off/clear."""
        now = _now_iso()
        with self._connect() as db:
            cur = db.execute(
                "UPDATE sentinel_events SET active = 0, resolved_at = ? WHERE sensor_entity = ? AND active = 1",
                (now, sensor_entity),
            )
            return cur.rowcount

    def resolve_event(self, event_id: str) -> bool:
        now = _now_iso()
        with self._connect() as db:
            cur = db.execute(
                "UPDATE sentinel_events SET active = 0, resolved_at = ? WHERE id = ?",
                (now, event_id),
            )
            return cur.rowcount > 0

    def record_terminal_delivery(self, sensor_entity: str, terminal_name: str) -> None:
        """Updates the most recent event for a sensor to record terminal delivery/ack."""
        with self._connect() as db:
            row = db.execute(
                "SELECT id, delivered_terminals FROM sentinel_events WHERE sensor_entity = ? ORDER BY occurred_at DESC, rowid DESC LIMIT 1",
                (sensor_entity,),
            ).fetchone()
            if not row:
                return
            try:
                terms = json.loads(row["delivered_terminals"] or "[]")
            except Exception:
                terms = []
            if terminal_name and terminal_name not in terms:
                terms.append(terminal_name)
            db.execute(
                "UPDATE sentinel_events SET terminal_delivered = 1, delivered_terminals = ? WHERE id = ?",
                (json.dumps(terms), row["id"]),
            )

    def record_playback_result(self, camera_entity: str, result: str, terminal_name: str = "") -> None:
        """Records playback ticket/relay outcome on the most recent event for this camera (within 5 min)."""
        cutoff = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat(timespec="seconds")
        with self._connect() as db:
            row = db.execute(
                "SELECT id, delivered_terminals FROM sentinel_events WHERE camera_entity = ? AND occurred_at >= ? ORDER BY occurred_at DESC, rowid DESC LIMIT 1",
                (camera_entity, cutoff),
            ).fetchone()
            if not row:
                return
            try:
                terms = json.loads(row["delivered_terminals"] or "[]")
            except Exception:
                terms = []
            if terminal_name and terminal_name not in terms:
                terms.append(terminal_name)
            db.execute(
                "UPDATE sentinel_events SET playback_result = ?, terminal_delivered = CASE WHEN ? != '' THEN 1 ELSE terminal_delivered END, delivered_terminals = ? WHERE id = ?",
                (result[:64], terminal_name, json.dumps(terms), row["id"]),
            )

    def _hydrate(self, row: sqlite3.Row) -> dict[str, Any]:
        d = dict(row)
        d["armed"] = bool(d["armed"])
        d["activated_monitoring"] = bool(d["activated_monitoring"])
        d["terminal_delivered"] = bool(d["terminal_delivered"])
        d["active"] = bool(d["active"])
        for k in ("armed_terminals", "delivered_terminals"):
            try:
                d[k] = json.loads(d[k] or "[]")
            except Exception:
                d[k] = []
        return d

    def get_event(self, event_id: str) -> dict[str, Any] | None:
        with self._connect() as db:
            row = db.execute("SELECT * FROM sentinel_events WHERE id = ?", (event_id,)).fetchone()
            return self._hydrate(row) if row else None

    def list_filter_sources(self) -> list[dict[str, str]]:
        """Return distinct sensor/camera sources for the SENTINEL history filter dropdown."""
        by_sensor: dict[str, dict[str, str]] = {}
        with self._connect() as db:
            rows = db.execute(
                "SELECT sensor_entity, camera_entity, camera_name, COUNT(*) AS cnt "
                "FROM sentinel_events WHERE sensor_entity != '' "
                "GROUP BY sensor_entity, camera_entity, camera_name "
                "ORDER BY cnt DESC"
            ).fetchall()
        for r in rows:
            sen = str(r["sensor_entity"] or "").strip()
            if not sen:
                continue
            cam = str(r["camera_entity"] or "").strip()
            cname = str(r["camera_name"] or "").strip()
            existing = by_sensor.get(sen)
            is_friendly = bool(cname) and not cname.startswith(("camera.", "binary_sensor."))
            if existing is None or (is_friendly and existing["label"].startswith(("camera.", "binary_sensor."))):
                label = cname if is_friendly else sen.split(".", 1)[-1].replace("_", " ").strip().title()
                by_sensor[sen] = {"value": sen, "label": label, "camera_entity": cam, "sensor_entity": sen}
        for cam_ent, sen_ent in SOUND_TRIGGERS.items():
            if sen_ent not in by_sensor:
                default_lbl = "Jensen's bed noise" if "jensens_bed_noise" in sen_ent else sen_ent.split(".", 1)[-1].replace("_", " ").strip().title()
                by_sensor[sen_ent] = {"value": sen_ent, "label": default_lbl, "camera_entity": cam_ent, "sensor_entity": sen_ent}
        return sorted(by_sensor.values(), key=lambda x: x["label"].casefold())

    def list_events_paginated(
        self,
        *,
        camera: str = "",
        camera_entities: list[str] | None = None,
        sensor_entities: list[str] | None = None,
        trigger_type: str = "",
        armed: str = "",
        activated: str = "",
        active_only: bool = False,
        q: str = "",
        since: str = "",
        until: str = "",
        page: int = 1,
        page_size: int = 25,
    ) -> dict[str, Any]:
        clauses: list[str] = []
        vals: list[Any] = []
        if camera or camera_entities or sensor_entities:
            cam_list = [c for c in (camera_entities or []) if c]
            sen_list = [s for s in (sensor_entities or []) if s]
            sub: list[str] = []
            if cam_list:
                ph = ",".join("?" for _ in cam_list)
                sub.append(f"camera_entity IN ({ph})")
                vals.extend(cam_list)
            if sen_list:
                ph = ",".join("?" for _ in sen_list)
                sub.append(f"sensor_entity IN ({ph})")
                vals.extend(sen_list)
            if camera and not cam_list and not sen_list:
                sub.append("(camera_entity = ? OR sensor_entity = ? OR camera_name LIKE ?)")
                vals.extend([camera, camera, f"%{camera}%"])
            elif camera and not camera.startswith(("camera.", "binary_sensor.")):
                sub.append("camera_name LIKE ?")
                vals.append(f"%{camera}%")
            if sub:
                clauses.append("(" + " OR ".join(sub) + ")")
        if trigger_type:
            clauses.append("LOWER(trigger_type) = LOWER(?)")
            vals.append(trigger_type)
        if armed in {"true", "1", "yes"}:
            clauses.append("armed = 1")
        elif armed in {"false", "0", "no"}:
            clauses.append("armed = 0")
        if activated in {"true", "1", "yes"}:
            clauses.append("activated_monitoring = 1")
        elif activated in {"false", "0", "no"}:
            clauses.append("activated_monitoring = 0")
        if active_only:
            clauses.append("active = 1")
        if since:
            clauses.append("occurred_at >= ?")
            vals.append(since)
        if until:
            clauses.append("occurred_at <= ?")
            vals.append(until)
        if q:
            clauses.append("(camera_name LIKE ? OR sensor_entity LIKE ? OR suppression_reason LIKE ? OR trigger_type LIKE ?)")
            like = f"%{q}%"
            vals.extend([like, like, like, like])
        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        ps = max(1, min(100, int(page_size)))
        pg = max(1, int(page))
        offset = (pg - 1) * ps
        with self._connect() as db:
            total = int(db.execute(f"SELECT COUNT(*) FROM sentinel_events {where}", vals).fetchone()[0] or 0)
            rows = db.execute(f"SELECT * FROM sentinel_events {where} ORDER BY occurred_at DESC, rowid DESC LIMIT ? OFFSET ?", (*vals, ps, offset)).fetchall()
        total_pages = max(1, (total + ps - 1) // ps)
        return {
            "items": [self._hydrate(r) for r in rows],
            "sources": self.list_filter_sources(),
            "total": total,
            "count": len(rows),
            "page": pg,
            "page_size": ps,
            "total_pages": total_pages,
        }

    def list_events(self, **kwargs) -> list[dict[str, Any]]:
        lim = kwargs.pop("limit", 100)
        return self.list_events_paginated(**kwargs, page=1, page_size=min(100, int(lim)))["items"]

    def activity_charts(self) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        since_24h = (now - timedelta(hours=24)).isoformat(timespec="seconds")
        since_14d = (now - timedelta(days=14)).isoformat(timespec="seconds")
        with self._connect() as db:
            rows_24h = db.execute(
                "SELECT substr(occurred_at, 1, 13) AS bucket, trigger_type, activated_monitoring, COUNT(*) AS cnt "
                "FROM sentinel_events WHERE occurred_at >= ? GROUP BY bucket, trigger_type, activated_monitoring ORDER BY bucket ASC",
                (since_24h,),
            ).fetchall()
            rows_14d = db.execute(
                "SELECT substr(occurred_at, 1, 10) AS day, trigger_type, activated_monitoring, COUNT(*) AS cnt "
                "FROM sentinel_events WHERE occurred_at >= ? GROUP BY day, trigger_type, activated_monitoring ORDER BY day ASC",
                (since_14d,),
            ).fetchall()
            totals = db.execute(
                "SELECT COUNT(*) AS total, SUM(active) AS active_cnt, SUM(activated_monitoring) AS activated_cnt, "
                "SUM(CASE WHEN activated_monitoring = 0 THEN 1 ELSE 0 END) AS suppressed_cnt, "
                "SUM(terminal_delivered) AS delivered_cnt FROM sentinel_events"
            ).fetchone()
            by_trigger = db.execute(
                "SELECT trigger_type, COUNT(*) AS cnt FROM sentinel_events GROUP BY trigger_type ORDER BY cnt DESC"
            ).fetchall()

        hourly_map: dict[str, dict[str, int]] = {}
        for h in range(23, -1, -1):
            b = (now - timedelta(hours=h)).strftime("%Y-%m-%dT%H")
            hourly_map[b] = {"bucket": b, "label": b[11:13] + ":00", "total": 0, "activated": 0, "suppressed": 0}
        for r in rows_24h:
            b = r["bucket"]
            if b in hourly_map:
                hourly_map[b]["total"] += r["cnt"]
                if r["activated_monitoring"]:
                    hourly_map[b]["activated"] += r["cnt"]
                else:
                    hourly_map[b]["suppressed"] += r["cnt"]

        daily_map: dict[str, dict[str, Any]] = {}
        for d in range(13, -1, -1):
            day = (now - timedelta(days=d)).strftime("%Y-%m-%d")
            daily_map[day] = {"day": day, "total": 0, "activated": 0, "suppressed": 0}
        for r in rows_14d:
            day = r["day"]
            if day in daily_map:
                daily_map[day]["total"] += r["cnt"]
                if r["activated_monitoring"]:
                    daily_map[day]["activated"] += r["cnt"]
                else:
                    daily_map[day]["suppressed"] += r["cnt"]

        return {
            "summary": {
                "total_events": int(totals["total"] or 0),
                "active_incidents": int(totals["active_cnt"] or 0),
                "activated_monitoring": int(totals["activated_cnt"] or 0),
                "suppressed_events": int(totals["suppressed_cnt"] or 0),
                "terminal_delivered": int(totals["delivered_cnt"] or 0),
            },
            "by_trigger": [{"trigger_type": r["trigger_type"], "count": r["cnt"]} for r in by_trigger],
            "hourly_24h": list(hourly_map.values()),
            "daily_14d": list(daily_map.values()),
        }


def install_nexus_sentinel(app, store, lighting, terminals, headers, read_json, ApiError, check_origin, require_admin):
    sentinel = SentinelStore(store.path)
    app.state.sentinel_store = sentinel

    def _terminal_label(tid: str) -> str:
        entry = terminals.get(tid) if isinstance(terminals, dict) else None
        if entry is None:
            for k, v in (terminals.items() if isinstance(terminals, dict) else []):
                if str(k) == str(tid):
                    entry = v
                    break
        if entry is not None:
            term = entry[0] if isinstance(entry, tuple) else entry
            return getattr(term, "name", str(tid))
        return str(tid)[:16]

    def _armed_terminals_for(sensor: str) -> list[str]:
        runtime = getattr(app.state, "sentinel_runtime", None)
        if not isinstance(runtime, dict):
            return []
        waiting = runtime.get("waiting") or {}
        cursors = (runtime.get("events").cursors if runtime.get("events") else {}) or {}
        found: set[str] = set()
        for tid, pair in list(waiting.items()):
            if isinstance(pair, tuple) and pair[0] == sensor:
                found.add(_terminal_label(str(tid)))
        for (tid, _tok, c_sensor) in list(cursors.keys()):
            if c_sensor == sensor:
                found.add(_terminal_label(str(tid)))
        return sorted(found)

    def _resolve_camera_for_sensor(sensor_entity: str) -> tuple[str, str]:
        if sensor_entity in SENSOR_TO_CAMERA:
            cam = SENSOR_TO_CAMERA[sensor_entity]
            return cam, "Jensen's Bedroom Camera" if cam == BEDROOM else cam
        if lighting is not None and hasattr(lighting, "entities"):
            meta = lighting.entities.get(sensor_entity) or {}
            dev_id = meta.get("device_id")
            if dev_id:
                for eid, emeta in lighting.entities.items():
                    if eid.startswith("camera.") and emeta.get("device_id") == dev_id:
                        dev = lighting.devices.get(dev_id) or {}
                        name = str(emeta.get("name") or dev.get("name_by_user") or dev.get("name") or eid)
                        return eid, name
        return "", sensor_entity

    def _ha_state_observer(data: dict[str, Any]) -> None:
        """Captures ALL camera sound & motion detections from Home Assistant (even if unarmed/suppressed)."""
        entity_id = data.get("entity_id")
        old_s = data.get("old_state") or {}
        new_s = data.get("new_state") or {}
        if not isinstance(entity_id, str) or not isinstance(new_s, dict):
            return
        attrs = new_s.get("attributes") or {}
        dc = str(attrs.get("device_class") or "")
        fname = str(attrs.get("friendly_name") or "")
        if not is_camera_or_security_sensor(entity_id, dc, fname):
            return

        old_val = str(old_s.get("state") or "") if isinstance(old_s, dict) else ""
        new_val = str(new_s.get("state") or "")
        if old_val == new_val:
            return

        # When a sensor clears (on -> off), resolve active incidents while keeping historical records!
        if old_val == "on" and new_val == "off":
            try:
                sentinel.resolve_sensor_incidents(entity_id)
            except Exception:
                pass
            return

        # Record every detection activation (anything -> on)
        if new_val != "on":
            return

        cam_ent, cam_name = _resolve_camera_for_sensor(entity_id)
        trig = classify_trigger_type(entity_id, dc, fname)
        is_trigger_sensor = entity_id in SENSOR_TO_CAMERA
        armed_terms = _armed_terminals_for(entity_id) if is_trigger_sensor else []
        armed = bool(armed_terms)

        if not is_trigger_sensor:
            activated = False
            suppression = "non_trigger_sensor"
        elif not armed:
            activated = False
            suppression = "no_armed_terminal"
        else:
            activated = True
            suppression = ""

        try:
            sentinel.record_event(
                sensor_entity=entity_id,
                camera_entity=cam_ent,
                camera_name=fname or cam_name,
                trigger_type=trig,
                old_state=old_val or "off",
                new_state=new_val,
                armed=armed,
                armed_terminals=armed_terms,
                activated_monitoring=activated,
                suppression_reason=suppression,
                active=activated,
                source="home_assistant",
            )
        except Exception:
            pass

    # Attach non-intrusively to Home Assistant live state stream
    if lighting is not None and hasattr(lighting, "state_observers"):
        if _ha_state_observer not in lighting.state_observers:
            lighting.state_observers.append(_ha_state_observer)

    # Expose helper callbacks for home/cameras.py (delivery, duplicate suppression, playback)
    app.state.sentinel_hooks = {
        "on_delivery": lambda sensor, tid: sentinel.record_terminal_delivery(sensor, _terminal_label(str(tid))),
        "on_playback": lambda cam, res, tid="": sentinel.record_playback_result(cam, res, _terminal_label(str(tid)) if tid else ""),
        "on_duplicate": lambda sensor: sentinel.record_event(
            sensor_entity=sensor,
            trigger_type="sound",
            old_state="off",
            new_state="on",
            armed=bool(_armed_terminals_for(sensor)),
            armed_terminals=_armed_terminals_for(sensor),
            activated_monitoring=False,
            suppression_reason="duplicate",
            active=False,
            source="home_assistant",
        ),
        "armed_terminals": lambda: {
            cam: _armed_terminals_for(sensor) for cam, sensor in SOUND_TRIGGERS.items()
        },
        "observer": _ha_state_observer,
    }

    def response(data, status_code=200):
        return JSONResponse(data, status_code=status_code, headers=headers)

    @app.get("/nexus-api/sentinel/overview", include_in_schema=False)
    async def sentinel_overview(request: Request):
        check_origin(request)
        runtime = getattr(app.state, "sentinel_runtime", None) or {}
        ev_mgr = runtime.get("events")
        armed_map = app.state.sentinel_hooks["armed_terminals"]()
        charts = await asyncio.to_thread(sentinel.activity_charts)
        active = await asyncio.to_thread(sentinel.list_events, active_only=True, limit=50)
        recent = await asyncio.to_thread(sentinel.list_events, limit=80)
        cfg = await asyncio.to_thread(sentinel.get_config)
        return response({
            "checked_at": _now_iso(),
            "config": cfg,
            "armed_cameras": armed_map,
            "delivery_counters": ev_mgr.counts.copy() if ev_mgr else {},
            "active_incidents": active,
            "recent_events": recent,
            "charts": charts,
            "recording_policy": "Metadata-only persistence (no automatic audio or video recording).",
        })

    def _expand_camera_filter(camera: str) -> tuple[list[str], list[str]]:
        """Resolve a selected camera or sensor filter to all matching sibling camera & sensor entities."""
        raw = (camera or "").strip()
        if not raw:
            return [], []
        if raw.startswith("binary_sensor."):
            return [], [raw]
        if not raw.startswith("camera."):
            return [], []
        cam_set: set[str] = {raw}
        sen_set: set[str] = set()
        if raw in SOUND_TRIGGERS:
            sen_set.add(SOUND_TRIGGERS[raw])
        def _base_stem(ent: str) -> str:
            s = ent.removeprefix("camera.")
            for suf in ("_live_view", "_hd_stream", "_sd_stream", "_main_stream", "_sub_stream"):
                if s.endswith(suf):
                    s = s[: -len(suf)]
            return s
        raw_stem = _base_stem(raw)
        for trig_cam, trig_sen in SOUND_TRIGGERS.items():
            if _base_stem(trig_cam) == raw_stem or ("jensen" in raw.lower() and "jensen" in trig_cam.lower()):
                cam_set.add(trig_cam)
                sen_set.add(trig_sen)
        if lighting is not None and hasattr(lighting, "entities"):
            dev_id = (lighting.entities.get(raw) or {}).get("device_id")
            if dev_id:
                for eid, emeta in lighting.entities.items():
                    if emeta.get("device_id") == dev_id:
                        if eid.startswith("camera."):
                            cam_set.add(eid)
                            if eid in SOUND_TRIGGERS:
                                sen_set.add(SOUND_TRIGGERS[eid])
                        elif eid.startswith("binary_sensor."):
                            sen_set.add(eid)
            else:
                for eid in lighting.entities.keys():
                    if eid.startswith("camera.") and _base_stem(eid) == raw_stem:
                        cam_set.add(eid)
                        if eid in SOUND_TRIGGERS:
                            sen_set.add(SOUND_TRIGGERS[eid])
        return sorted(cam_set), sorted(sen_set)

    @app.get("/nexus-api/sentinel/events", include_in_schema=False)
    async def sentinel_events(
        request: Request,
        camera: str = "",
        trigger_type: str = "",
        armed: str = "",
        activated: str = "",
        active_only: bool = False,
        q: str = "",
        since: str = "",
        until: str = "",
        page: int = 1,
        page_size: int = 25,
        limit: int | None = None,
    ):
        check_origin(request)
        eff_size = limit if limit is not None else page_size
        cam_ents, sen_ents = _expand_camera_filter(camera)
        data = await asyncio.to_thread(
            sentinel.list_events_paginated,
            camera=camera, camera_entities=cam_ents, sensor_entities=sen_ents,
            trigger_type=trigger_type, armed=armed, activated=activated,
            active_only=active_only, q=q, since=since, until=until, page=page, page_size=eff_size,
        )
        return response(data)

    @app.get("/nexus-api/sentinel/cameras-config", include_in_schema=False)
    async def sentinel_cameras_config_get(request: Request):
        check_origin(request)
        cfg = await asyncio.to_thread(sentinel.get_cameras_config)
        term_list = [
            {"id": str(k), "name": t.name, "profile": t.profile}
            for k, (t, _seen) in (terminals.items() if isinstance(terminals, dict) else [])
        ]
        return response({**cfg, "terminals": term_list})

    @app.put("/nexus-api/sentinel/cameras-config", include_in_schema=False)
    async def sentinel_cameras_config_put(request: Request):
        await require_admin(request)
        form = await read_json(request, SentinelCamerasConfigForm, limit=8192)
        saved = await asyncio.to_thread(sentinel.save_cameras_config, form.monitored_cameras, form.terminal_assignments)
        pushed = []
        for tid, asg in (saved.get("terminal_assignments") or {}).items():
            if hasattr(app.state, "terminal_settings_store"):
                try:
                    await asyncio.to_thread(
                        app.state.terminal_settings_store.update_settings,
                        tid,
                        {"sentinel_alert_cameras": asg.get("alert_cameras", []), "featured_camera": asg.get("featured_camera", "")},
                    )
                    pushed.append(tid)
                except Exception:
                    pass
        return response({"ok": True, **saved, "pushed_terminals": pushed})

    @app.post("/v1/cameras/featured", include_in_schema=False)
    async def terminal_set_featured_camera(request: Request):
        tid = request.headers.get("x-astra-terminal", "").strip() or "default"
        form = await read_json(request, FeaturedCameraForm, limit=1024)
        saved = await asyncio.to_thread(sentinel.set_terminal_featured_camera, tid, form.camera_entity)
        return JSONResponse({"ok": True, "terminal_id": tid, "featured_camera": form.camera_entity, "config": saved}, headers={"Cache-Control": "no-store"})

    @app.put("/nexus-api/sentinel/config", include_in_schema=False)
    async def sentinel_update_config(request: Request):
        await require_admin(request)
        form = await read_json(request, SentinelConfigForm, limit=1024)
        res = await asyncio.to_thread(sentinel.set_retention_days, form.retention_days)
        return response({"ok": True, **res})

    @app.post("/nexus-api/sentinel/events/{event_id}/resolve", include_in_schema=False)
    async def sentinel_resolve_event(request: Request, event_id: str):
        await require_admin(request)
        ok = await asyncio.to_thread(sentinel.resolve_event, event_id)
        return response({"ok": ok})

    return sentinel
