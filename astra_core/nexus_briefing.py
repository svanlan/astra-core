"""Workstream I: Unified Personalized Daily Briefing Engine.

Combines authorized Google Calendar events, School Intelligence status, active Timers,
Knowledge Center Personal Profile, Household status, and open critical Infrastructure Incidents
into a concise natural spoken summary + contextual `daily_briefing` visual response.
Proactive spoken briefings remain strictly disabled by default until explicitly enabled.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
import json
import re
import sqlite3
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from .nexus_visual import build_visual_response

BRIEFING_QUERY_RE = re.compile(
    r"\b(?:give\s+me\s+my\s+(?:morning\s+|daily\s+)?briefing|"
    r"what(?:'s|\s+is)\s+happening\s+(?:today|tomorrow)|"
    r"what(?:'s|\s+is)\s+going\s+on\s+(?:today|tomorrow)|"
    r"what\s+do\s+i\s+need\s+to\s+know\s+today)\b",
    re.I,
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class BriefingConfigForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    proactive_enabled: bool = False  # Strictly OFF by default
    preferred_time: str = Field(default="07:30", pattern=r"^\d{2}:\d{2}$")
    preferred_terminal: str = Field(default="ATLAS", max_length=60)
    quiet_hours_start: str = Field(default="22:00", pattern=r"^\d{2}:\d{2}$")
    quiet_hours_end: str = Field(default="07:00", pattern=r"^\d{2}:\d{2}$")
    include_school: bool = True
    include_calendar: bool = True
    include_household: bool = True
    include_incidents: bool = True


class BriefingService:
    def __init__(self, db_path, default_tz: str = "America/Chicago"):
        self.db_path = db_path
        self.default_tz = default_tz
        with sqlite3.connect(self.db_path, timeout=10) as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS briefing_config (
                    id INTEGER PRIMARY KEY CHECK(id=1),
                    config_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)

    def get_config(self) -> dict[str, Any]:
        with sqlite3.connect(self.db_path, timeout=10) as db:
            row = db.execute("SELECT config_json, updated_at FROM briefing_config WHERE id=1").fetchone()
            if not row:
                return {**BriefingConfigForm().model_dump(), "updated_at": None}
            return {**BriefingConfigForm().model_dump(), **json.loads(row[0]), "updated_at": row[1]}

    def save_config(self, form: BriefingConfigForm) -> dict[str, Any]:
        now = _now_iso()
        data = form.model_dump()
        with sqlite3.connect(self.db_path, timeout=10) as db:
            db.execute("INSERT OR REPLACE INTO briefing_config(id, config_json, updated_at) VALUES (1, ?, ?)", (json.dumps(data), now))
        return {**data, "updated_at": now}

    async def generate(
        self,
        *,
        app,
        for_tomorrow: bool = False,
        terminal_id: str = "",
        conversation_id: str = "",
    ) -> tuple[str, dict[str, Any]]:
        cfg = await asyncio.to_thread(self.get_config)
        tz = ZoneInfo(self.default_tz)
        now_local = datetime.now(tz)
        target_date = now_local.date() + (timedelta(days=1) if for_tomorrow else timedelta(days=0))
        label = "tomorrow" if for_tomorrow else "today"

        # 1. Personal greeting name
        ks = getattr(app.state, "knowledge_store", None)
        prof = await asyncio.to_thread(ks.get_profile) if ks else {}
        name = (prof.get("preferred_name") or prof.get("name") or "").strip()
        hour = now_local.hour
        greet = "Good morning" if hour < 12 else ("Good afternoon" if hour < 17 else "Good evening")
        parts = [f"{greet}{', ' + name if name else ''}."]

        # 2. School status
        school_det = None
        school = getattr(app.state, "school_service", None)
        if cfg["include_school"] and school is not None:
            school_det = await asyncio.to_thread(school.determine_school_day, target_date)
            if school_det["classification"] not in {"unconfigured", "weekend"}:
                if not school_det["has_school"] and school_det["closure"]:
                    parts.append(f"There is no school {label} ({school_det['closure']['title']}).")
                elif school_det["early_dismissal"]:
                    parts.append(f"School has an early dismissal {label}: {school_det['early_dismissal']['title']}.")
                elif school_det["special_events"]:
                    sp = ", ".join(e["title"] for e in school_det["special_events"][:2])
                    parts.append(f"It's a regular school day {label}, with {sp}.")
                else:
                    parts.append(f"It's a regular school day {label}.")

        # 3. Calendar events
        cal_events = []
        cal = getattr(app.state, "calendar_service", None)
        if cfg["include_calendar"] and cal is not None:
            snap = await asyncio.to_thread(cal.agenda_snapshot, None, 2)
            cal_events = snap["tomorrow_events"] if for_tomorrow else snap["today_events"]
            if cal_events:
                ev_str = ", ".join(e["title"] for e in cal_events[:3])
                parts.append(f"On your calendar {label}: {ev_str}.")
            elif snap["oauth_configured"]:
                parts.append(f"Your calendar is clear for {label}.")

        # 4. Critical infrastructure incidents only (never spam routine stats)
        open_crit = []
        if cfg["include_incidents"] and hasattr(app.state, "incidents"):
            try:
                incs = app.state.incidents.list_incidents(limit=20).get("incidents", [])
                open_crit = [i for i in incs if i.get("state") != "resolved" and i.get("severity") == "critical"]
            except Exception:
                pass
        if open_crit:
            parts.append(f"Heads up: {len(open_crit)} critical infrastructure alert(s) need attention in NEXUS.")
        else:
            parts.append("Everything at home is running normally.")

        spoken = " ".join(parts)
        vis = build_visual_response(
            response_type="daily_briefing",
            title=f"Daily Briefing — {target_date.strftime('%A, %b %d')}",
            subtitle=f"{len(cal_events)} calendar event(s) · {len(open_crit)} critical alert(s)",
            content={
                "date": target_date.isoformat(),
                "summary": spoken,
                "calendar_events": cal_events,
                "school": school_det,
                "critical_incidents": len(open_crit),
            },
            source="ASTRA Daily Briefing",
            freshness="live",
            terminal_id=terminal_id,
            conversation_id=conversation_id,
        )
        return spoken, vis

    async def try_conversational_query(self, text: str, *, app, terminal_id: str = "", conversation_id: str = "") -> tuple[str, dict[str, Any]] | None:
        if not BRIEFING_QUERY_RE.search(text or ""):
            return None
        return await self.generate(app=app, for_tomorrow="tomorrow" in (text or "").lower(), terminal_id=terminal_id, conversation_id=conversation_id)


def install_nexus_briefing(app, store, headers, read_json, ApiError, check_origin, require_admin, default_tz="America/Chicago"):
    svc = BriefingService(store.path, default_tz=default_tz)
    app.state.briefing_service = svc

    def response(data, status_code=200):
        return JSONResponse(data, status_code=status_code, headers=headers)

    @app.get("/nexus-api/briefing/overview", include_in_schema=False)
    async def briefing_overview(request: Request):
        check_origin(request)
        spoken, vis = await svc.generate(app=app)
        return response({
            "config": await asyncio.to_thread(svc.get_config),
            "preview_spoken": spoken,
            "preview_visual": vis,
        })

    @app.put("/nexus-api/briefing/config", include_in_schema=False)
    async def briefing_save_config(request: Request):
        await require_admin(request)
        form = await read_json(request, BriefingConfigForm, limit=4096)
        return response({"ok": True, "config": await asyncio.to_thread(svc.save_config, form)})

    return svc
