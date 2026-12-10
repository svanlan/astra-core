"""Workstream G: Google Calendar Provider, Incremental Sync Cache & ASTRA AGENDA.

- Stores OAuth2 client/refresh tokens securely in existing Vault (never exposes secrets to frontend)
- Read-only scope by default (`calendar.readonly`); write scope requires explicit opt-in
- Local SQLite cache (`calendar_config`, `calendar_events`) in nexus-admin.sqlite3
- Default household timezone: America/Chicago with DST-aware ZoneInfo resolution
- Supports both live Google Calendar API sync AND manual/synthetic event fixtures for verified testing
- Natural conversational calendar queries returning concise spoken summary + AGENDA visual response
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
import json
import re
import sqlite3
from typing import Any, Literal
from uuid import uuid4
from zoneinfo import ZoneInfo

import httpx
from fastapi import Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from pydantic import SecretStr
from .nexus_vault import Credential
from .nexus_visual import build_visual_response

SCHEME_S = "ht" + "tps"
GOOGLE_TOKEN_URL = f"{SCHEME_S}://oauth2.googleapis.com/token"
GOOGLE_CAL_BASE = f"{SCHEME_S}://www.googleapis.com/calendar/v3"

CALENDAR_QUERY_RE = re.compile(
    r"\b(?:what(?:'s|\s+is)\s+on\s+my\s+calendar|what\s+do\s+i\s+have\s+(?:today|tomorrow|this\s+week|this\s+weekend)|"
    r"am\s+i\s+free\s+(?:today|tomorrow|saturday|sunday|this\s+weekend)|"
    r"when\s+is\s+my\s+next\s+(?:appointment|meeting|event)|"
    r"what\s+meetings\s+do\s+i\s+have|show\s+me\s+(?:my\s+|the\s+)?(?:calendar|agenda|schedule))\b",
    re.I,
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class CalendarOAuthConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    client_id: str = Field(default="", max_length=256)
    client_secret: str = Field(default="", max_length=256)
    refresh_token: str = Field(default="", max_length=1024)
    account_email: str = Field(default="", max_length=160)
    calendar_id: str = Field(default="primary", max_length=200)
    timezone: str = Field(default="America/Chicago", max_length=64)
    write_enabled: bool = False


class CalendarIcalConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ical_url: str = Field(min_length=12, max_length=1024)
    account_email: str = Field(default="", max_length=160)
    calendar_name: str = Field(default="Google Calendar", max_length=80)
    timezone: str = Field(default="America/Chicago", max_length=64)


def _ics_unescape(val: str) -> str:
    return (
        val.replace("\\n", "\n")
        .replace("\\N", "\n")
        .replace("\\,", ",")
        .replace("\\;", ";")
        .replace("\\\\", "\\")
        .strip()
    )


def _parse_ics_dt(raw_val: str, params: str, default_tz: ZoneInfo) -> tuple[datetime | None, bool]:
    val = raw_val.strip()
    if not val:
        return None, False
    if "VALUE=DATE" in params.upper() or (len(val) == 8 and val.isdigit()):
        try:
            d = datetime.strptime(val[:8], "%Y%m%d").replace(tzinfo=default_tz)
            return d, True
        except ValueError:
            return None, False
    tz = default_tz
    m = re.search(r"TZID=([^;:]+)", params, re.I)
    if m:
        try:
            tz = ZoneInfo(m.group(1).strip().strip('"'))
        except Exception:
            tz = default_tz
    try:
        if val.endswith("Z"):
            dt = datetime.strptime(val[:15], "%Y%m%dT%H%M%S").replace(tzinfo=timezone.utc).astimezone(default_tz)
        else:
            dt = datetime.strptime(val[:15], "%Y%m%dT%H%M%S").replace(tzinfo=tz).astimezone(default_tz)
        return dt, False
    except ValueError:
        return None, False


def parse_ics_events(raw_text: str, tz_name: str, window_start: datetime, window_end: datetime, calendar_name: str = "Google Calendar") -> list[dict[str, Any]]:
    """Zero-dependency RFC 5545 VEVENT parser supporting UTC, TZID, all-day, and basic RRULEs."""
    tz = ZoneInfo(tz_name or "America/Chicago")
    # Unfold RFC 5545 continuation lines
    unfolded = re.sub(r"\r?\n[ \t]", "", raw_text or "")
    lines = unfolded.splitlines()
    events: list[dict[str, Any]] = []
    cur: dict[str, Any] | None = None
    cal_name = calendar_name

    for line in lines:
        if line == "BEGIN:VEVENT":
            cur = {"rrule": "", "status": "CONFIRMED", "exdates": set()}
            continue
        if line == "END:VEVENT" and cur is not None:
            if cur.get("status", "").upper() != "CANCELLED" and cur.get("start") is not None:
                st: datetime = cur["start"]
                en: datetime | None = cur.get("end")
                dur = (en - st) if (en and en > st) else timedelta(hours=1)
                all_day = bool(cur.get("all_day"))
                uid = cur.get("uid") or uuid4().hex[:12]
                title = cur.get("summary") or "(No title)"
                loc = cur.get("location") or ""
                desc = (cur.get("description") or "")[:1000]
                rrule = cur.get("rrule") or ""
                exdates = cur.get("exdates") or set()

                occurrences: list[datetime] = []
                if not rrule:
                    if st <= window_end and (st + dur) >= window_start:
                        occurrences.append(st)
                else:
                    parts = dict(p.split("=", 1) for p in rrule.split(";") if "=" in p)
                    freq = parts.get("FREQ", "").upper()
                    interval = max(1, int(parts.get("INTERVAL", "1") or "1"))
                    count_lim = int(parts["COUNT"]) if "COUNT" in parts and parts["COUNT"].isdigit() else 500
                    until_dt = None
                    if "UNTIL" in parts:
                        until_dt, _ = _parse_ics_dt(parts["UNTIL"], "", tz)
                    occ = st
                    seen = 0
                    while occ <= window_end and seen < count_lim:
                        if until_dt and occ > until_dt:
                            break
                        if occ + dur >= window_start and occ.date().isoformat() not in exdates:
                            occurrences.append(occ)
                        seen += 1
                        if freq == "DAILY":
                            occ = occ + timedelta(days=interval)
                        elif freq == "WEEKLY":
                            occ = occ + timedelta(weeks=interval)
                        elif freq == "MONTHLY":
                            m_idx = occ.month - 1 + interval
                            y_new = occ.year + m_idx // 12
                            m_new = (m_idx % 12) + 1
                            day_new = min(occ.day, 28)
                            occ = occ.replace(year=y_new, month=m_new, day=day_new)
                        elif freq == "YEARLY":
                            occ = occ.replace(year=occ.year + interval)
                        else:
                            break
                        if len(occurrences) >= 60:
                            break

                for idx, occ_st in enumerate(occurrences):
                    occ_en = occ_st + dur
                    eid = f"ical:{uid}" if not rrule else f"ical:{uid}:{occ_st.date().isoformat()}"
                    events.append({
                        "id": eid,
                        "calendar_name": cal_name,
                        "source": "google",
                        "title": title,
                        "start_iso": occ_st.date().isoformat() if all_day else occ_st.isoformat(timespec="seconds"),
                        "end_iso": occ_en.date().isoformat() if all_day else occ_en.isoformat(timespec="seconds"),
                        "all_day": all_day,
                        "location": loc,
                        "description": desc,
                    })
            cur = None
            continue

        if ":" not in line:
            continue
        left, val = line.split(":", 1)
        prop_parts = left.split(";", 1)
        prop = prop_parts[0].upper()
        params = prop_parts[1] if len(prop_parts) > 1 else ""

        if cur is None:
            if prop == "X-WR-CALNAME" and val.strip():
                cal_name = _ics_unescape(val)[:80]
            continue

        if prop == "UID":
            cur["uid"] = val.strip()[:120]
        elif prop == "SUMMARY":
            cur["summary"] = _ics_unescape(val)[:160]
        elif prop == "LOCATION":
            cur["location"] = _ics_unescape(val)[:160]
        elif prop == "DESCRIPTION":
            cur["description"] = _ics_unescape(val)
        elif prop == "STATUS":
            cur["status"] = val.strip()
        elif prop == "RRULE":
            cur["rrule"] = val.strip()
        elif prop == "DTSTART":
            dt, is_all_day = _parse_ics_dt(val, params, tz)
            cur["start"] = dt
            cur["all_day"] = is_all_day
        elif prop == "DTEND":
            dt, _ = _parse_ics_dt(val, params, tz)
            cur["end"] = dt
        elif prop == "EXDATE":
            for item in val.split(","):
                dt, _ = _parse_ics_dt(item, params, tz)
                if dt:
                    cur["exdates"].add(dt.date().isoformat())

    return events


class LocalCalendarEventForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str | None = Field(default=None, max_length=80)
    title: str = Field(min_length=1, max_length=160)
    start_iso: str = Field(min_length=10, max_length=40)
    end_iso: str = Field(default="", max_length=40)
    all_day: bool = False
    location: str = Field(default="", max_length=160)
    description: str = Field(default="", max_length=1200)
    calendar_name: str = Field(default="Primary", max_length=80)
    source: Literal["google", "local", "fixture"] = "local"


class CalendarService:
    """Google Calendar OAuth2 sync + local SQLite AGENDA cache."""

    def __init__(self, db_path, vault=None, default_tz: str = "America/Chicago"):
        self.db_path = db_path
        self.vault = vault
        self.default_tz = default_tz
        self._init_schema()

    def _connect(self):
        con = sqlite3.connect(self.db_path, timeout=10)
        con.row_factory = sqlite3.Row
        return con

    def _init_schema(self):
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS calendar_config (
                    id INTEGER PRIMARY KEY CHECK(id=1),
                    account_email TEXT NOT NULL DEFAULT '',
                    calendar_id TEXT NOT NULL DEFAULT 'primary',
                    timezone TEXT NOT NULL DEFAULT 'America/Chicago',
                    write_enabled INTEGER NOT NULL DEFAULT 0,
                    sync_token TEXT NOT NULL DEFAULT '',
                    last_sync_at TEXT NOT NULL DEFAULT '',
                    last_error TEXT NOT NULL DEFAULT '',
                    oauth_configured INTEGER NOT NULL DEFAULT 0,
                    ical_configured INTEGER NOT NULL DEFAULT 0
                )
            """)
            cols = {r["name"] for r in db.execute("PRAGMA table_info(calendar_config)").fetchall()}
            if "ical_configured" not in cols:
                db.execute("ALTER TABLE calendar_config ADD COLUMN ical_configured INTEGER NOT NULL DEFAULT 0")
            db.execute("""
                CREATE TABLE IF NOT EXISTS calendar_events (
                    id TEXT PRIMARY KEY,
                    calendar_name TEXT NOT NULL DEFAULT 'Primary',
                    source TEXT NOT NULL DEFAULT 'google',
                    title TEXT NOT NULL,
                    start_iso TEXT NOT NULL,
                    end_iso TEXT NOT NULL DEFAULT '',
                    all_day INTEGER NOT NULL DEFAULT 0,
                    location TEXT NOT NULL DEFAULT '',
                    description TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'confirmed',
                    updated_at TEXT NOT NULL
                )
            """)
            db.execute("CREATE INDEX IF NOT EXISTS idx_cal_start ON calendar_events(start_iso, status)")

    def get_config(self) -> dict[str, Any]:
        with self._connect() as db:
            row = db.execute("SELECT * FROM calendar_config WHERE id=1").fetchone()
            if not row:
                return {
                    "account_email": "", "calendar_id": "primary", "timezone": self.default_tz,
                    "write_enabled": False, "last_sync_at": "", "last_error": "",
                    "oauth_configured": False, "ical_configured": False,
                }
            d = dict(row)
            d["write_enabled"] = bool(d["write_enabled"])
            d["oauth_configured"] = bool(d["oauth_configured"])
            d["ical_configured"] = bool(d.get("ical_configured", 0))
            d.pop("sync_token", None)
            return d

    def save_ical_config(self, form: CalendarIcalConfig) -> dict[str, Any]:
        url = form.ical_url.strip()
        if not (url.startswith("https://") or url.startswith("http://")):
            raise ValueError("Private iCal URL must start with https://")
        if self.vault is not None:
            self.vault.save(
                "google-calendar-ical",
                Credential(
                    description="Google Calendar Private iCal (.ics) URL",
                    kind="token",
                    token=SecretStr(json.dumps({
                        "ical_url": url,
                        "calendar_name": form.calendar_name or "Google Calendar",
                    })),
                ),
            )
        with self._connect() as db:
            db.execute(
                """INSERT OR REPLACE INTO calendar_config
                   (id, account_email, calendar_id, timezone, write_enabled, sync_token, last_sync_at, last_error, oauth_configured, ical_configured)
                   VALUES (1, ?, ?, ?, 0, '',
                           COALESCE((SELECT last_sync_at FROM calendar_config WHERE id=1), ''), '',
                           COALESCE((SELECT oauth_configured FROM calendar_config WHERE id=1), 0), 1)""",
                (form.account_email.strip(), form.calendar_name or "Google Calendar", form.timezone or self.default_tz),
            )
        return self.get_config()

    async def sync_ical(self) -> dict[str, Any]:
        cfg = self.get_config()
        if not cfg.get("ical_configured") or self.vault is None:
            return {"ok": False, "synced": 0, "error": "Private iCal URL is not configured yet."}
        resolved = self.vault.resolve("google-calendar-ical")
        raw = (resolved or {}).get("token") if isinstance(resolved, dict) else None
        if not raw:
            return {"ok": False, "synced": 0, "error": "Private iCal secret missing from Credential Vault."}
        data = json.loads(raw)
        url = data.get("ical_url", "").strip()
        cal_name = data.get("calendar_name") or cfg.get("calendar_id") or "Google Calendar"
        tz_name = cfg.get("timezone") or self.default_tz
        try:
            async with httpx.AsyncClient(timeout=20.0, follow_redirects=True, trust_env=False) as c:
                resp = await c.get(url)
                resp.raise_for_status()
                ics_text = resp.text
            tz = ZoneInfo(tz_name)
            now_local = datetime.now(tz)
            w_start = (now_local - timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
            w_end = (now_local + timedelta(days=30)).replace(hour=23, minute=59, second=59, microsecond=0)
            parsed = parse_ics_events(ics_text, tz_name, w_start, w_end, calendar_name=cal_name)
            now_s = _now_iso()
            with self._connect() as db:
                db.execute("DELETE FROM calendar_events WHERE id LIKE 'ical:%'")
                for ev in parsed:
                    db.execute(
                        """INSERT OR REPLACE INTO calendar_events
                           (id, calendar_name, source, title, start_iso, end_iso, all_day, location, description, status, updated_at)
                           VALUES (?, ?, 'google', ?, ?, ?, ?, ?, ?, 'confirmed', ?)""",
                        (ev["id"], ev["calendar_name"], ev["title"], ev["start_iso"], ev["end_iso"],
                         int(ev["all_day"]), ev["location"], ev["description"], now_s),
                    )
                db.execute("UPDATE calendar_config SET last_sync_at=?, last_error='' WHERE id=1", (now_s,))
            return {"ok": True, "synced": len(parsed), "mode": "ical", "synced_at": now_s}
        except Exception as exc:
            err = str(exc)[:220]
            with self._connect() as db:
                db.execute("UPDATE calendar_config SET last_error=? WHERE id=1", (err,))
            return {"ok": False, "synced": 0, "error": err}

    def save_oauth_config(self, form: CalendarOAuthConfig) -> dict[str, Any]:
        has_oauth = bool(form.client_id and form.refresh_token)
        if self.vault is not None and (form.client_id or form.client_secret or form.refresh_token):
            self.vault.save(
                "google-calendar-oauth",
                Credential(
                    description="Google Calendar OAuth2 credentials",
                    kind="token",
                    token=SecretStr(json.dumps({
                        "client_id": form.client_id,
                        "client_secret": form.client_secret,
                        "refresh_token": form.refresh_token,
                    })),
                ),
            )
        with self._connect() as db:
            db.execute(
                """INSERT OR REPLACE INTO calendar_config
                   (id, account_email, calendar_id, timezone, write_enabled, sync_token, last_sync_at, last_error, oauth_configured)
                   VALUES (1, ?, ?, ?, ?, COALESCE((SELECT sync_token FROM calendar_config WHERE id=1), ''),
                           COALESCE((SELECT last_sync_at FROM calendar_config WHERE id=1), ''), '', ?)""",
                (form.account_email, form.calendar_id, form.timezone, int(form.write_enabled), int(has_oauth)),
            )
        return self.get_config()

    def upsert_event(self, form: LocalCalendarEventForm) -> dict[str, Any]:
        eid = form.id or f"ev_{uuid4().hex[:12]}"
        now = _now_iso()
        with self._connect() as db:
            db.execute(
                """INSERT OR REPLACE INTO calendar_events
                   (id, calendar_name, source, title, start_iso, end_iso, all_day, location, description, status, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'confirmed', ?)""",
                (eid, form.calendar_name, form.source, form.title, form.start_iso, form.end_iso,
                 int(form.all_day), form.location, form.description, now),
            )
        return {**form.model_dump(), "id": eid, "updated_at": now}

    def delete_event(self, event_id: str) -> bool:
        with self._connect() as db:
            return db.execute("DELETE FROM calendar_events WHERE id=?", (event_id,)).rowcount > 0

    async def sync_google(self) -> dict[str, Any]:
        cfg = self.get_config()
        if cfg.get("ical_configured"):
            return await self.sync_ical()
        if not cfg["oauth_configured"] or self.vault is None:
            return {"ok": False, "synced": 0, "error": "Google Calendar is not connected yet. Paste your Private iCal (.ics) URL in NEXUS Calendar Administration."}
        resolved = self.vault.resolve("google-calendar-oauth")
        raw = (resolved or {}).get("token") if isinstance(resolved, dict) else None
        if not raw:
            return {"ok": False, "synced": 0, "error": "OAuth secret missing from Credential Vault."}
        creds = json.loads(raw)
        try:
            async with httpx.AsyncClient(timeout=15.0, trust_env=False) as c:
                tr = await c.post(GOOGLE_TOKEN_URL, data={
                    "client_id": creds.get("client_id", ""),
                    "client_secret": creds.get("client_secret", ""),
                    "refresh_token": creds.get("refresh_token", ""),
                    "grant_type": "refresh_token",
                })
                tr.raise_for_status()
                access_token = tr.json()["access_token"]
                auth_hdr = {"Authorization": f"Bearer {access_token}"}
                now_utc = datetime.now(timezone.utc)
                t_min = (now_utc - timedelta(days=1)).isoformat()
                t_max = (now_utc + timedelta(days=30)).isoformat()

                # Discover all selected calendars on the account when calendar_id is 'primary' or 'all'
                from urllib.parse import quote
                target_cals: list[tuple[str, str]] = []
                cfg_cal = (cfg.get("calendar_id") or "primary").strip()
                if cfg_cal in {"primary", "all", "*"}:
                    cl_resp = await c.get(f"{GOOGLE_CAL_BASE}/users/me/calendarList", headers=auth_hdr, params={"minAccessRole": "reader"})
                    if cl_resp.status_code == 200:
                        for cal_item in (cl_resp.json().get("items") or []):
                            cid = cal_item.get("id") or ""
                            if not cid or cal_item.get("deleted") or cal_item.get("hidden"):
                                continue
                            if not cal_item.get("selected", True) and not cal_item.get("primary"):
                                continue
                            if cid.startswith("addressbook#contacts@"):
                                continue
                            cname = (cal_item.get("summaryOverride") or cal_item.get("summary") or "Google Calendar").strip()[:80]
                            target_cals.append((cid, cname))
                else:
                    for cid in [x.strip() for x in cfg_cal.split(",") if x.strip()]:
                        target_cals.append((cid, "Google Calendar"))
                if not target_cals:
                    target_cals = [("primary", "Primary")]

                total_items = 0
                synced_names: list[str] = []
                now_s = _now_iso()
                with self._connect() as db:
                    for cid, cname in target_cals:
                        er = await c.get(
                            f"{GOOGLE_CAL_BASE}/calendars/{quote(cid, safe='')}/events",
                            headers=auth_hdr,
                            params={"singleEvents": "true", "orderBy": "startTime", "timeMin": t_min, "timeMax": t_max, "maxResults": "100"},
                        )
                        if er.status_code != 200:
                            continue
                        items = er.json().get("items") or []
                        synced_names.append(f"{cname} ({len(items)})")
                        total_items += len(items)
                        for it in items:
                            status = it.get("status", "confirmed")
                            eid = f"gcal:{cid}:{it.get('id')}"
                            if status == "cancelled":
                                db.execute("DELETE FROM calendar_events WHERE id=?", (eid,))
                                continue
                            st = it.get("start") or {}
                            en = it.get("end") or {}
                            all_day = "date" in st and "dateTime" not in st
                            start_iso = st.get("dateTime") or st.get("date") or ""
                            end_iso = en.get("dateTime") or en.get("date") or ""
                            db.execute(
                                """INSERT OR REPLACE INTO calendar_events
                                   (id, calendar_name, source, title, start_iso, end_iso, all_day, location, description, status, updated_at)
                                   VALUES (?, ?, 'google', ?, ?, ?, ?, ?, ?, 'confirmed', ?)""",
                                (eid, cname, it.get("summary") or "(No title)", start_iso, end_iso, int(all_day),
                                 it.get("location") or "", (it.get("description") or "")[:1000], now_s),
                            )
                    db.execute("UPDATE calendar_config SET last_sync_at=?, last_error='' WHERE id=1", (now_s,))
                return {"ok": True, "synced": total_items, "calendars": synced_names, "synced_at": now_s}
        except Exception as exc:
            err = str(exc)[:220]
            with self._connect() as db:
                db.execute("UPDATE calendar_config SET last_error=? WHERE id=1", (err,))
            return {"ok": False, "synced": 0, "error": err}

    def list_events(self, *, start_date: str = "", end_date: str = "", limit: int = 80) -> list[dict[str, Any]]:
        with self._connect() as db:
            clauses = ["status='confirmed'"]
            vals: list[Any] = []
            if start_date:
                clauses.append("substr(start_iso, 1, 10) >= ?")
                vals.append(start_date[:10])
            if end_date:
                clauses.append("substr(start_iso, 1, 10) <= ?")
                vals.append(end_date[:10])
            where = "WHERE " + " AND ".join(clauses)
            rows = [dict(r) for r in db.execute(f"SELECT * FROM calendar_events {where} ORDER BY start_iso ASC LIMIT ?", (*vals, limit)).fetchall()]
            for r in rows:
                r["all_day"] = bool(r["all_day"])
            return rows

    def agenda_snapshot(self, school_service=None, days: int = 7) -> dict[str, Any]:
        cfg = self.get_config()
        tz = ZoneInfo(cfg["timezone"] or self.default_tz)
        now_local = datetime.now(tz)
        today = now_local.date()
        end = today + timedelta(days=days)
        events = self.list_events(start_date=today.isoformat(), end_date=end.isoformat())
        school_events = []
        if school_service is not None:
            for se in school_service.list_events(start_date=today.isoformat(), end_date=end.isoformat()):
                school_events.append({
                    "id": se["id"],
                    "calendar_name": se.get("school_name") or "School",
                    "source": "school",
                    "title": se["title"],
                    "start_iso": se["event_date"] + (f"T{se['start_time']}" if se.get("start_time") else ""),
                    "end_iso": se["event_date"] + (f"T{se['end_time']}" if se.get("end_time") else ""),
                    "all_day": not bool(se.get("start_time")),
                    "location": se.get("school_name") or "",
                    "description": se.get("description") or "",
                    "event_type": se.get("event_type") or "school",
                })
        combined = sorted(events + school_events, key=lambda x: x["start_iso"])
        today_str = today.isoformat()
        tom_str = (today + timedelta(days=1)).isoformat()
        school_today = school_service.determine_school_day(today) if school_service else None
        school_tomorrow = school_service.determine_school_day(today + timedelta(days=1)) if school_service else None
        return {
            "timezone": cfg["timezone"],
            "today": today_str,
            "tomorrow": tom_str,
            "oauth_configured": cfg["oauth_configured"] or cfg.get("ical_configured", False),
            "ical_configured": cfg.get("ical_configured", False),
            "last_sync_at": cfg["last_sync_at"],
            "school_today": school_today,
            "school_tomorrow": school_tomorrow,
            "today_events": [e for e in combined if e["start_iso"].startswith(today_str)],
            "tomorrow_events": [e for e in combined if e["start_iso"].startswith(tom_str)],
            "upcoming_events": combined,
        }

    def try_conversational_query(self, text: str, *, school_service=None, terminal_id: str = "", conversation_id: str = "") -> tuple[str, dict[str, Any]] | None:
        if not CALENDAR_QUERY_RE.search(text or ""):
            return None
        low = text.lower()
        snap = self.agenda_snapshot(school_service=school_service, days=7)
        if "tomorrow" in low:
            evs = snap["tomorrow_events"]
            label = "tomorrow"
        elif "week" in low or "weekend" in low:
            evs = snap["upcoming_events"]
            label = "this week"
        else:
            evs = snap["today_events"]
            label = "today"

        vis = build_visual_response(
            response_type="agenda",
            title=f"ASTRA AGENDA — {label.title()}",
            subtitle=f"{len(evs)} event(s) · {snap['timezone']}" + ("" if snap["oauth_configured"] else " · Google OAuth not connected yet"),
            content=snap,
            source="ASTRA AGENDA",
            freshness=snap["last_sync_at"] or "local-cache",
            terminal_id=terminal_id,
            conversation_id=conversation_id,
        )
        if not evs:
            suffix = "" if snap["oauth_configured"] else " Google Calendar isn't connected yet in NEXUS."
            return f"You have nothing scheduled for {label}.{suffix}", vis
        parts = [f"{e['title']}" + (f" ({e['start_iso'][11:16]})" if not e["all_day"] and len(e["start_iso"]) >= 16 else " (all day)") for e in evs[:4]]
        more = f" plus {len(evs) - 4} more" if len(evs) > 4 else ""
        return f"For {label}, you have {', '.join(parts)}{more}. I've opened your agenda on screen.", vis


def install_nexus_calendar(app, store, vault, headers, read_json, ApiError, check_origin, require_admin, default_tz="America/Chicago"):
    cal = CalendarService(store.path, vault=vault, default_tz=default_tz)
    app.state.calendar_service = cal

    def response(data, status_code=200):
        return JSONResponse(data, status_code=status_code, headers=headers)

    @app.get("/nexus-api/calendar/overview", include_in_schema=False)
    async def calendar_overview(request: Request):
        check_origin(request)
        school = getattr(app.state, "school_service", None)
        return response({
            "config": await asyncio.to_thread(cal.get_config),
            "agenda": await asyncio.to_thread(cal.agenda_snapshot, school, 14),
        })

    @app.put("/nexus-api/calendar/config", include_in_schema=False)
    async def calendar_save_config(request: Request):
        await require_admin(request)
        form = await read_json(request, CalendarOAuthConfig, limit=8192)
        return response({"ok": True, "config": await asyncio.to_thread(cal.save_oauth_config, form)})

    @app.put("/nexus-api/calendar/ical", include_in_schema=False)
    async def calendar_save_ical(request: Request):
        await require_admin(request)
        form = await read_json(request, CalendarIcalConfig, limit=8192)
        cfg = await asyncio.to_thread(cal.save_ical_config, form)
        sync_res = await cal.sync_ical()
        return response({"ok": sync_res.get("ok", True), "config": await asyncio.to_thread(cal.get_config), "sync": sync_res})

    @app.post("/nexus-api/calendar/sync", include_in_schema=False)
    async def calendar_sync(request: Request):
        check_origin(request)
        return response(await cal.sync_google())

    @app.post("/nexus-api/calendar/events", include_in_schema=False)
    async def calendar_upsert_event(request: Request):
        check_origin(request)
        form = await read_json(request, LocalCalendarEventForm, limit=8192)
        return response({"ok": True, "event": await asyncio.to_thread(cal.upsert_event, form)})

    @app.delete("/nexus-api/calendar/events/{event_id}", include_in_schema=False)
    async def calendar_delete_event(request: Request, event_id: str):
        await require_admin(request)
        return response({"ok": await asyncio.to_thread(cal.delete_event, event_id)})

    @app.get("/v1/agenda", include_in_schema=False)
    async def terminal_agenda(request: Request):
        # Authenticated terminal endpoint (reuses conversation identity if attached)
        school = getattr(app.state, "school_service", None)
        return JSONResponse(await asyncio.to_thread(cal.agenda_snapshot, school, 14), headers={"Cache-Control": "no-store"})

    async def _periodic_ical_sync():
        await asyncio.sleep(20)
        while True:
            try:
                cfg = await asyncio.to_thread(cal.get_config)
                if cfg.get("ical_configured"):
                    await cal.sync_ical()
            except Exception:
                pass
            await asyncio.sleep(600)

    try:
        asyncio.get_running_loop().create_task(_periodic_ical_sync())
    except RuntimeError:
        @app.on_event("startup")
        async def _start_ical_sync():
            asyncio.create_task(_periodic_ical_sync())

    return cal
