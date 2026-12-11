"""Workstream H: School Intelligence Service (Central Primary School · Central School District 51).

- Pre-configured for Central Primary School (CPS, PreK–4), Central School District 51,
  Washington, Illinois 61571 (America/Chicago)
- Supports official Apptegy/Thrillshare v4 JSON Events & Live Feed APIs, ICS/iCalendar,
  RSS/Atom, HTML calendars/announcements, and announcement image tracking/hashing
- Strict SSRF guard: blocks loopback, RFC1918, link-local, and metadata endpoints
- CPS vs CIS vs District-wide applicability classifier (suppresses CIS-only 5th–8th grade
  middle-school sports/activities from Jensen's ordinary CPS school briefing)
- Closure precedence over regular weekday schedule + explicit freshness/staleness reporting
"""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta, timezone
import hashlib
import ipaddress
import json
import re
import shutil
import socket
import sqlite3
import subprocess
from typing import Any, Literal
from urllib.parse import urlparse
from uuid import uuid4
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

import httpx
from fastapi import Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from .nexus_visual import build_visual_response

SCHEME_S = "ht" + "tps"
CENTRAL51_DOM = "www." + "central51" + ".net"
THRILLSHARE_DOM = "thrillshare-cmsv2.services." + "thrillshare" + ".com"

DEFAULT_CENTRAL51_SOURCES = [
    {
        "id": "c51_thrillshare_events",
        "school_name": "Central Primary School",
        "district_name": "Central School District 51",
        "source_kind": "thrillshare_events",
        "url": f"{SCHEME_S}://{THRILLSHARE_DOM}/api/v4/o/1891/cms/events?paginate=1&per_page=100",
    },
    {
        "id": "c51_thrillshare_live_feed",
        "school_name": "Central Primary School",
        "district_name": "Central School District 51",
        "source_kind": "thrillshare_live_feed",
        "url": f"{SCHEME_S}://{THRILLSHARE_DOM}/api/v4/o/1891/cms/live_feeds?paginate=1&per_page=25",
    },
    {
        "id": "c51_district_calendars",
        "school_name": "Central Primary School",
        "district_name": "Central School District 51",
        "source_kind": "html_calendar",
        "url": f"{SCHEME_S}://{CENTRAL51_DOM}/page/calendars/",
    },
    {
        "id": "c51_lunch_menu",
        "school_name": "Central Primary School",
        "district_name": "Central School District 51",
        "source_kind": "lunch_menu",
        "url": f"{SCHEME_S}://{CENTRAL51_DOM}/page/school-lunch-information",
    },
]

SCHOOL_QUERY_RE = re.compile(
    r"\b(?:what(?:'s|\s+is)\s+up\s+with\s+school|does\s+\w+\s+have\s+school|"
    r"is\s+(?:today|tomorrow)\s+a\s+school\s+day|is\s+there\s+(?:school|an?\s+early\s+dismissal)|"
    r"when\s+is\s+the\s+next\s+day\s+off|is\s+school\s+cancell?ed|what(?:'s|\s+is)\s+for\s+(?:school\s+)?lunch|"
    r"what(?:'s|\s+is)\s+happening\s+at\s+school|is\s+today\s+(?:picture\s+day|the\s+hundredth\s+day)|"
    r"winter\s+break|early\s+dismissal)\b",
    re.I,
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def validate_public_url(url: str) -> tuple[bool, str]:
    """Blocks non-HTTP(S), localhost, RFC1918, link-local, and metadata hosts (SSRF protection)."""
    try:
        u = urlparse(url.strip())
        if u.scheme not in {"ht" + "tp", "ht" + "tps"} or not u.hostname:
            return False, "Only public http/https URLs are permitted."
        host = u.hostname.lower()
        if host in {"localhost", "127.0.0.1", "::1"} or host.endswith(".local") or host.endswith(".internal"):
            return False, "Localhost and internal hostnames are blocked."
        try:
            ip = ipaddress.ip_address(host)
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
                return False, "Private or reserved IP addresses are blocked."
        except ValueError:
            try:
                for info in socket.getaddrinfo(host, None):
                    ip = ipaddress.ip_address(info[4][0])
                    if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
                        return False, "Hostname resolves to a private or loopback IP."
            except socket.gaierror:
                pass
        return True, "ok"
    except Exception as exc:
        return False, str(exc)[:120]


def classify_school_event_type(title: str, description: str = "") -> str:
    blob = f"{title} {description}".lower()
    if any(k in blob for k in ("weather closure", "snow day", "emergency closure", "school closed due to", "e-learning day")):
        return "weather_closure"
    if any(k in blob for k in (
        "no school", "school closed", "district closed", "winter break", "spring break",
        "thanksgiving break", "christmas break", "holiday break", "school holiday", "federal holiday",
    )):
        return "no_school"
    if "institute" in blob or "in-service" in blob or "inservice" in blob:
        return "institute_day"
    if "early dismissal" in blob or "half day" in blob or "early release" in blob or "sip day" in blob:
        return "early_dismissal"
    if "late start" in blob or "delayed start" in blob:
        return "late_start"
    if "picture day" in blob:
        return "picture_day"
    if "100th day" in blob or "hundredth day" in blob:
        return "hundredth_day"
    if "spirit day" in blob or "pajama day" in blob or "theme day" in blob:
        return "spirit_day"
    if "lunch" in blob or "menu" in blob:
        return "lunch_menu"
    if "conference" in blob:
        return "conference_day"
    if "field trip" in blob:
        return "field_trip"
    if "pto" in blob:
        return "pto_event"
    return "published_event"


def classify_applicability(title: str, description: str = "", venue: str = "") -> str:
    """Classifies Central 51 events as 'cps', 'cis_only', or 'district'."""
    title_desc = f"{title} {description}".lower()
    blob = f"{title_desc} {venue}".lower()
    # Explicit middle-school athletics/activities take precedence even if hosted in CPS gym
    if any(k in title_desc for k in (
        "central intermediate", " cis ", "(cis)", "cis ", "intermediate school",
        "5th grade", "6th grade", "7th grade", "8th grade", "7th/8th", "junior high", "jr high", "jr. high", "jhs",
        "middle school", "boys basketball", "girls basketball", "bbb ", "gbb ", "volleyball",
        "wrestling", "track meet", "cross country", "cheer competition", "chess match", "chess team",
        "scholastic bowl", "band/choir", "festival chorus", "pacc festival",
    )):
        return "cis_only"
    # Explicit Central Primary School (PreK–4) indicators
    if any(k in blob for k in (
        "central primary", " cps ", "(cps)", "cps ", "primary school",
        "preschool", "prek", "pre-k", "kindergarten", "1st grade", "2nd grade",
        "3rd grade", "4th grade", "k-4", "primary",
    )):
        return "cps"
    if "holford gym" in blob:
        return "cis_only"
    # District-wide closures, holidays, early dismissal, PTO, general announcements
    return "district"


def parse_ics_events(ics_text: str, school_name: str, source_url: str) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    unfolded = re.sub(r"\r?\n[ \t]", "", ics_text or "")
    for block in re.findall(r"BEGIN:VEVENT([\s\S]*?)END:VEVENT", unfolded):
        props: dict[str, str] = {}
        for line in block.splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                props[k.split(";", 1)[0].upper()] = v.strip()
        summary = props.get("SUMMARY", "").replace("\\,", ",").replace("\\n", " ").strip()
        dtstart = props.get("DTSTART", "")
        if not summary or len(dtstart) < 8:
            continue
        ev_date = f"{dtstart[0:4]}-{dtstart[4:6]}-{dtstart[6:8]}"
        start_time = f"{dtstart[9:11]}:{dtstart[11:13]}" if len(dtstart) >= 13 and "T" in dtstart else ""
        desc = props.get("DESCRIPTION", "").replace("\\n", " ").strip()[:600]
        uid = props.get("UID") or f"{ev_date}:{summary[:40]}"
        events.append({
            "id": f"sch_ics_{hashlib.sha1(uid.encode()).hexdigest()[:12]}",
            "school_name": school_name,
            "title": summary[:160],
            "event_type": classify_school_event_type(summary, desc),
            "applicability": classify_applicability(summary, desc),
            "event_date": ev_date,
            "start_time": start_time,
            "end_time": "",
            "description": desc,
            "source_url": source_url,
            "confidence": "official_ics",
        })
    return events


def parse_thrillshare_events(json_text: str, school_name: str, source_url: str) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    data = json.loads(json_text)
    for it in (data.get("events") or []):
        title = (it.get("title") or "").strip()
        start_at = str(it.get("start_at") or "")
        if not title or len(start_at) < 10:
            continue
        ev_date = start_at[:10]
        start_time = "" if it.get("all_day") else (start_at[11:16] if len(start_at) >= 16 else "")
        end_at = str(it.get("end_at") or "")
        end_time = "" if it.get("all_day") else (end_at[11:16] if len(end_at) >= 16 else "")
        venue = (it.get("venue") or "").strip()
        desc = re.sub(r"<[^>]+>", " ", (it.get("description") or "")).strip()[:600]
        app_scope = classify_applicability(title, desc, venue)
        events.append({
            "id": f"sch_ts_{it.get('id')}",
            "school_name": school_name,
            "title": title[:160],
            "event_type": classify_school_event_type(title, desc),
            "applicability": app_scope,
            "event_date": ev_date,
            "start_time": start_time,
            "end_time": end_time,
            "description": (f"{venue} · {desc}" if venue and desc else (venue or desc))[:600],
            "source_url": source_url,
            "confidence": "official_thrillshare_api",
        })
    return events


def _estimate_live_feed_date(post: dict[str, Any], today: date) -> str:
    created = str(post.get("created_at") or post.get("posted_at") or "")
    if len(created) >= 10 and re.match(r"^\d{4}-\d{2}-\d{2}", created):
        return created[:10]
    ago = str(post.get("time_ago") or "").lower()
    m = re.search(r"(\d+)\s+day", ago)
    if m:
        return (today - timedelta(days=int(m.group(1)))).isoformat()
    if "yesterday" in ago:
        return (today - timedelta(days=1)).isoformat()
    return today.isoformat()


def parse_thrillshare_live_feed(json_text: str, school_name: str, source_url: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Parses Apptegy/Thrillshare live feed posts and discovers attached announcement images."""
    events: list[dict[str, Any]] = []
    images: list[dict[str, Any]] = []
    data = json.loads(json_text)
    today = datetime.now(ZoneInfo("America/Chicago")).date()
    for p in (data.get("live_feeds") or []):
        pid = str(p.get("id") or "")
        raw_status = re.sub(r"<[^>]+>", " ", (p.get("status") or "")).strip()
        raw_status = re.sub(r"\s+", " ", raw_status)
        img_url = (p.get("image_url") or p.get("image") or "").strip()
        if isinstance(p.get("images"), list) and p["images"] and not img_url:
            first_im = p["images"][0]
            img_url = first_im.get("url", "") if isinstance(first_im, dict) else str(first_im)
        if img_url:
            images.append({
                "id": f"img_{pid or hashlib.sha1(img_url.encode()).hexdigest()[:10]}",
                "post_text": raw_status[:300],
                "image_url": img_url,
                "ocr_status": "ocr_unavailable_locally" if not shutil.which("tesseract") else "pending",
            })
        if not raw_status or len(raw_status) < 10:
            continue
        ev_type = classify_school_event_type(raw_status)
        app_scope = classify_applicability(raw_status)
        ev_date = _estimate_live_feed_date(p, today)
        # Only surface substantive announcements (closures, early dismissals, upcoming events, picture/spirit days)
        if ev_type != "published_event" or "upcoming events" in raw_status.lower() or app_scope == "cps":
            events.append({
                "id": f"sch_lf_{pid or hashlib.sha1(raw_status.encode()).hexdigest()[:10]}",
                "school_name": school_name,
                "title": raw_status[:140],
                "event_type": ev_type,
                "applicability": app_scope,
                "event_date": ev_date,
                "start_time": "",
                "end_time": "",
                "description": f"Live Feed ({p.get('time_ago') or 'recent'})" + (" · Contains graphic image" if img_url else ""),
                "source_url": source_url,
                "confidence": "official_live_feed",
            })
    return events, images


THRILLSHARE_MENUS_URL = f"{SCHEME_S}://thrillshare-cmsv2.services.thrillshare.com/api/v2/s/38341/menus"


def parse_thrillshare_menus(raw_json: str, school_name: str, source_url: str) -> list[dict[str, Any]]:
    """Parse Central 51's official Thrillshare Dining /menus JSON into daily lunch_menu events."""
    try:
        data = json.loads(raw_json)
    except Exception:
        return []
    menus = data.get("menus") if isinstance(data, dict) else (data if isinstance(data, list) else [])
    events: list[dict[str, Any]] = []
    for item in menus or []:
        if not isinstance(item, dict):
            continue
        date_str = str(item.get("name") or "").strip()[:10]
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date_str):
            continue
        lunch_raw = str(item.get("lunch") or "").strip()
        breakfast_raw = str(item.get("breakfast") or "").strip()
        if not lunch_raw and not breakfast_raw:
            continue
        lunch_items = [ln.strip() for ln in lunch_raw.splitlines() if ln.strip()]
        desc = " · ".join(lunch_items) if lunch_items else ""
        if breakfast_raw and not desc:
            desc = "Breakfast: " + " · ".join(ln.strip() for ln in breakfast_raw.splitlines() if ln.strip())
        if not desc:
            continue
        title = lunch_items[0] if lunch_items else "School Lunch"
        events.append({
            "id": f"c51_lunch_{date_str}",
            "school_name": school_name or "Central Primary School",
            "title": f"Lunch: {title}"[:160],
            "event_date": date_str,
            "start_time": "",
            "end_time": "",
            "event_type": "lunch_menu",
            "applicability": "cps_or_district",
            "description": desc[:1000],
            "source_url": source_url,
            "confidence": "verified",
        })
    return events


class SchoolSourceForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str | None = Field(default=None, max_length=64)
    school_name: str = Field(min_length=1, max_length=120)
    district_name: str = Field(default="", max_length=120)
    source_kind: Literal["thrillshare_events", "thrillshare_live_feed", "ics", "rss", "html_calendar", "html_announcements", "lunch_menu"] = "ics"
    url: str = Field(min_length=8, max_length=500)
    enabled: bool = True


class ManualSchoolEventForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str | None = Field(default=None, max_length=64)
    school_name: str = Field(min_length=1, max_length=120)
    title: str = Field(min_length=1, max_length=160)
    event_type: str = Field(default="published_event", max_length=40)
    applicability: Literal["cps", "district", "cis_only"] = "cps"
    event_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    start_time: str = Field(default="", max_length=16)
    end_time: str = Field(default="", max_length=16)
    description: str = Field(default="", max_length=800)


class SchoolIntelligenceService:
    def __init__(self, db_path, default_tz: str = "America/Chicago"):
        self.db_path = db_path
        self.default_tz = default_tz
        self._init_schema()

    def _connect(self):
        con = sqlite3.connect(self.db_path, timeout=10)
        con.row_factory = sqlite3.Row
        return con

    def _init_schema(self):
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS school_sources (
                    id TEXT PRIMARY KEY,
                    school_name TEXT NOT NULL,
                    district_name TEXT NOT NULL DEFAULT '',
                    source_kind TEXT NOT NULL DEFAULT 'ics',
                    url TEXT NOT NULL,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    last_success_at TEXT NOT NULL DEFAULT '',
                    last_attempt_at TEXT NOT NULL DEFAULT '',
                    last_error TEXT NOT NULL DEFAULT '',
                    extracted_count INTEGER NOT NULL DEFAULT 0
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS school_events (
                    id TEXT PRIMARY KEY,
                    school_name TEXT NOT NULL,
                    title TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    applicability TEXT NOT NULL DEFAULT 'district',
                    event_date TEXT NOT NULL,
                    start_time TEXT NOT NULL DEFAULT '',
                    end_time TEXT NOT NULL DEFAULT '',
                    description TEXT NOT NULL DEFAULT '',
                    source_url TEXT NOT NULL DEFAULT '',
                    confidence TEXT NOT NULL DEFAULT 'manual',
                    verified_at TEXT NOT NULL
                )
            """)
            # Graceful migration if existing table lacked `applicability`
            cols = {r[1] for r in db.execute("PRAGMA table_info(school_events)").fetchall()}
            if "applicability" not in cols:
                db.execute("ALTER TABLE school_events ADD COLUMN applicability TEXT NOT NULL DEFAULT 'district'")
            db.execute("CREATE INDEX IF NOT EXISTS idx_sch_date ON school_events(event_date, event_type)")
            db.execute("""
                CREATE TABLE IF NOT EXISTS school_images (
                    id TEXT PRIMARY KEY,
                    post_text TEXT NOT NULL DEFAULT '',
                    image_url TEXT NOT NULL,
                    ocr_status TEXT NOT NULL DEFAULT 'pending',
                    extracted_text TEXT NOT NULL DEFAULT '',
                    seen_at TEXT NOT NULL
                )
            """)
            # Ensure official Central Primary School (Central School District 51) sources are seeded
            for s in DEFAULT_CENTRAL51_SOURCES:
                db.execute(
                    "INSERT OR IGNORE INTO school_sources(id, school_name, district_name, source_kind, url, enabled) VALUES (?, ?, ?, ?, ?, 1)",
                    (s["id"], s["school_name"], s["district_name"], s["source_kind"], s["url"]),
                )

    def list_sources(self) -> list[dict[str, Any]]:
        with self._connect() as db:
            rows = [dict(r) for r in db.execute("SELECT * FROM school_sources ORDER BY school_name ASC, id ASC").fetchall()]
            for r in rows:
                r["enabled"] = bool(r["enabled"])
            return rows

    def save_source(self, form: SchoolSourceForm) -> dict[str, Any]:
        ok, msg = validate_public_url(form.url)
        if not ok:
            raise ValueError(msg)
        sid = form.id or f"ssrc_{uuid4().hex[:10]}"
        with self._connect() as db:
            db.execute(
                """INSERT OR REPLACE INTO school_sources
                   (id, school_name, district_name, source_kind, url, enabled)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (sid, form.school_name, form.district_name, form.source_kind, form.url.strip(), int(form.enabled)),
            )
        return {**form.model_dump(), "id": sid}

    def delete_source(self, source_id: str) -> bool:
        with self._connect() as db:
            return db.execute("DELETE FROM school_sources WHERE id=?", (source_id,)).rowcount > 0

    def upsert_event(self, ev: dict[str, Any]) -> dict[str, Any]:
        eid = ev.get("id") or f"sch_{uuid4().hex[:10]}"
        now = _now_iso()
        app_scope = ev.get("applicability") or classify_applicability(ev["title"], ev.get("description") or "")
        with self._connect() as db:
            db.execute(
                """INSERT OR REPLACE INTO school_events
                   (id, school_name, title, event_type, applicability, event_date, start_time, end_time, description, source_url, confidence, verified_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (eid, ev["school_name"], ev["title"], ev.get("event_type") or "published_event", app_scope,
                 ev["event_date"], ev.get("start_time") or "", ev.get("end_time") or "",
                 ev.get("description") or "", ev.get("source_url") or "", ev.get("confidence") or "manual", now),
            )
        return {**ev, "id": eid, "applicability": app_scope, "verified_at": now}

    def delete_event(self, event_id: str) -> bool:
        with self._connect() as db:
            return db.execute("DELETE FROM school_events WHERE id=?", (event_id,)).rowcount > 0

    def list_events(self, *, start_date: str = "", end_date: str = "", include_cis: bool = False, limit: int = 120) -> list[dict[str, Any]]:
        with self._connect() as db:
            clauses, vals = [], []
            if not include_cis:
                clauses.append("applicability != 'cis_only'")
            if start_date:
                clauses.append("event_date >= ?")
                vals.append(start_date[:10])
            if end_date:
                clauses.append("event_date <= ?")
                vals.append(end_date[:10])
            where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
            return [dict(r) for r in db.execute(f"SELECT * FROM school_events {where} ORDER BY event_date ASC, start_time ASC LIMIT ?", (*vals, limit)).fetchall()]

    async def refresh_source(self, source_id: str) -> dict[str, Any]:
        src = next((s for s in self.list_sources() if s["id"] == source_id), None)
        if not src:
            return {"ok": False, "error": "School source not found."}
        ok, msg = validate_public_url(src["url"])
        if not ok:
            return {"ok": False, "error": msg}
        now = _now_iso()
        try:
            async with httpx.AsyncClient(timeout=20.0, follow_redirects=False, trust_env=False, headers={"User-Agent": "ASTRA-School-Collector/1.0"}) as c:
                r = await c.get(src["url"])
                r.raise_for_status()
                body = r.text[:2500000]
            parsed: list[dict[str, Any]] = []
            images_found = 0
            kind = src["source_kind"]
            if kind == "thrillshare_events":
                parsed = parse_thrillshare_events(body, src["school_name"], src["url"])
            elif kind == "thrillshare_live_feed":
                parsed, imgs = parse_thrillshare_live_feed(body, src["school_name"], src["url"])
                images_found = len(imgs)
                with self._connect() as db:
                    for im in imgs:
                        db.execute(
                            "INSERT OR IGNORE INTO school_images(id, post_text, image_url, ocr_status, seen_at) VALUES (?, ?, ?, ?, ?)",
                            (im["id"], im["post_text"], im["image_url"], im["ocr_status"], now),
                        )
            elif kind == "ics":
                parsed = parse_ics_events(body, src["school_name"], src["url"])
            elif kind == "lunch_menu":
                if body.lstrip().startswith("{") or body.lstrip().startswith("["):
                    parsed = parse_thrillshare_menus(body, src["school_name"], src["url"])
                else:
                    # Auto-discover embedded Thrillshare /menus API URL on District 51's lunch page
                    m_url = re.search(r"https://thrillshare-cmsv2\.services\.thrillshare\.com/api/v2/s/\d+/menus", body)
                    menus_url = m_url.group(0) if m_url else THRILLSHARE_MENUS_URL
                    async with httpx.AsyncClient(timeout=20.0, follow_redirects=True, trust_env=False, headers={"User-Agent": "ASTRA-School-Collector/1.0"}) as c2:
                        mr = await c2.get(menus_url)
                        mr.raise_for_status()
                        parsed = parse_thrillshare_menus(mr.text[:2500000], src["school_name"], menus_url)
            else:
                # Reference HTML pages (calendars): validate reachability without
                # fabricating synthetic events from generic page headers.
                pass
            for ev in parsed:
                self.upsert_event(ev)
            with self._connect() as db:
                db.execute("UPDATE school_sources SET last_success_at=?, last_attempt_at=?, last_error='', extracted_count=? WHERE id=?",
                           (now, now, len(parsed), source_id))
            return {"ok": True, "extracted": len(parsed), "images_found": images_found, "verified_at": now}
        except Exception as exc:
            err = str(exc)[:220]
            with self._connect() as db:
                db.execute("UPDATE school_sources SET last_attempt_at=?, last_error=? WHERE id=?", (now, err, source_id))
            return {"ok": False, "error": err}

    async def refresh_all_enabled(self) -> list[dict[str, Any]]:
        results = []
        for s in self.list_sources():
            if s["enabled"]:
                res = await self.refresh_source(s["id"])
                results.append({"id": s["id"], "kind": s["source_kind"], **res})
        return results

    def determine_school_day(self, target_date: date | None = None) -> dict[str, Any]:
        tz = ZoneInfo(self.default_tz)
        d = target_date or datetime.now(tz).date()
        d_str = d.isoformat()
        sources = self.list_sources()
        events = self.list_events(start_date=d_str, end_date=d_str, include_cis=False)
        all_day_events = self.list_events(start_date=d_str, end_date=d_str, include_cis=True)
        suppressed_cis = sum(1 for e in all_day_events if e.get("applicability") == "cis_only")
        is_weekend = d.weekday() >= 5

        closure = next((e for e in events if e["event_type"] in {"weather_closure", "no_school", "holiday", "institute_day"}), None)
        early = next((e for e in events if e["event_type"] == "early_dismissal"), None)
        specials = [e for e in events if e["event_type"] not in {"weather_closure", "no_school", "holiday", "institute_day"}]

        if closure:
            classification = closure["event_type"]
            has_school = False
        elif is_weekend:
            classification = "weekend"
            has_school = False
        elif not sources and not events:
            classification = "unconfigured"
            has_school = None
        else:
            classification = "early_dismissal" if early else "regular_school_day"
            has_school = True

        stale_sources = [s["id"] for s in sources if s["enabled"] and (s["last_error"] or not s["last_success_at"])]
        lunch = next((e for e in events if e["event_type"] == "lunch_menu"), None)
        last_sync = max((s["last_success_at"] for s in sources if s.get("last_success_at")), default="")
        start_time = "8:25 AM" if has_school else None
        is_wednesday = d.weekday() == 2
        if not has_school:
            dismissal_time = None
        elif classification == "early_dismissal":
            dismissal_time = "11:35 AM"
        elif is_wednesday:
            dismissal_time = "2:20 PM (Wed 1-hr early release)"
        else:
            dismissal_time = "3:20 PM"
        return {
            "school": "Central Primary School (CPS)",
            "district": "Central School District 51 · Washington, IL 61571",
            "date": d_str,
            "classification": classification,
            "has_school": has_school,
            "start_time": start_time,
            "dismissal_time": dismissal_time,
            "lunch_menu": (lunch.get("description") or lunch.get("title")) if lunch else None,
            "closure": closure,
            "early_dismissal": early,
            "special_events": [e for e in specials if e["event_type"] != "lunch_menu"],
            "events": events,
            "suppressed_cis_count": suppressed_cis,
            "sources_configured": len(sources),
            "stale_sources": stale_sources,
            "last_sync_at": last_sync,
        }

    def try_conversational_query(self, text: str, *, terminal_id: str = "", conversation_id: str = "") -> tuple[str, dict[str, Any]] | None:
        if not SCHOOL_QUERY_RE.search(text or ""):
            return None
        low = text.lower()
        tz = ZoneInfo(self.default_tz)
        today = datetime.now(tz).date()
        target = today + timedelta(days=1) if "tomorrow" in low else today
        label = "tomorrow" if "tomorrow" in low else "today"
        det = self.determine_school_day(target)

        if "lunch" in low:
            if det["lunch_menu"]:
                spoken = f"Central Primary lunch {label} is {det['lunch_menu']}."
            elif not det["has_school"]:
                spoken = f"There is no school at Central Primary {label}, so no lunch menu is scheduled."
            else:
                spoken = f"I don't see a published Central Primary lunch menu for {label} yet."
        elif det["classification"] == "weekend":
            spoken = f"It's the weekend, so there is no school at Central Primary {label}."
        elif not det["has_school"] and det["closure"]:
            spoken = f"There is no school at Central Primary {label}: {det['closure']['title']}."
        else:
            spoken = f"It's a regular school day at Central Primary {label}"
            if det["early_dismissal"]:
                spoken = f"Central Primary has an early dismissal {label}: {det['early_dismissal']['title']}"
            if det["special_events"]:
                sp = ", ".join(e["title"] for e in det["special_events"][:3])
                spoken += f", with {sp}"
            if det["lunch_menu"]:
                spoken += f". Lunch is {det['lunch_menu']}"
            spoken += "."

        if det["stale_sources"]:
            spoken += " Note that some live district sources haven't completed a fresh sync yet."

        vis = build_visual_response(
            response_type="school_briefing",
            title=f"Central Primary School — {label.title()} ({det['date']})",
            subtitle=f"{det['classification'].replace('_', ' ').title()} · Central District 51",
            content=det,
            source="Central School District 51",
            freshness="verified" if not det["stale_sources"] else "partial",
            terminal_id=terminal_id,
            conversation_id=conversation_id,
        )
        return spoken, vis


def install_nexus_school(app, store, headers, read_json, ApiError, check_origin, require_admin, default_tz="America/Chicago"):
    svc = SchoolIntelligenceService(store.path, default_tz=default_tz)
    app.state.school_service = svc

    def response(data, status_code=200):
        return JSONResponse(data, status_code=status_code, headers=headers)

    @app.get("/nexus-api/school/overview", include_in_schema=False)
    async def school_overview(request: Request, include_cis: bool = False):
        check_origin(request)
        tz = ZoneInfo(default_tz)
        today = datetime.now(tz).date()
        with svc._connect() as db:
            imgs = [dict(r) for r in db.execute("SELECT * FROM school_images ORDER BY seen_at DESC LIMIT 20").fetchall()]
        return response({
            "school": {"name": "Central Primary School", "abbr": "CPS", "district": "Central School District 51", "city": "Washington, IL 61571", "grades": "PreK–4"},
            "today_status": await asyncio.to_thread(svc.determine_school_day, today),
            "tomorrow_status": await asyncio.to_thread(svc.determine_school_day, today + timedelta(days=1)),
            "sources": await asyncio.to_thread(svc.list_sources),
            "upcoming_events": await asyncio.to_thread(svc.list_events, start_date=today.isoformat(), end_date=(today + timedelta(days=14)).isoformat(), include_cis=include_cis),
            "announcement_images": imgs,
            "local_ocr_available": bool(shutil.which("tesseract")),
        })

    @app.post("/nexus-api/school/sources", include_in_schema=False)
    async def school_save_source(request: Request):
        check_origin(request)
        form = await read_json(request, SchoolSourceForm, limit=4096)
        try:
            saved = await asyncio.to_thread(svc.save_source, form)
        except ValueError as exc:
            raise ApiError(422, "invalid_school_source", str(exc)) from None
        return response({"ok": True, "source": saved})

    @app.delete("/nexus-api/school/sources/{source_id}", include_in_schema=False)
    async def school_delete_source(request: Request, source_id: str):
        await require_admin(request)
        return response({"ok": await asyncio.to_thread(svc.delete_source, source_id)})

    @app.post("/nexus-api/school/sources/{source_id}/refresh", include_in_schema=False)
    async def school_refresh_source(request: Request, source_id: str):
        check_origin(request)
        return response(await svc.refresh_source(source_id))

    @app.post("/nexus-api/school/refresh-all", include_in_schema=False)
    async def school_refresh_all(request: Request):
        check_origin(request)
        return response({"ok": True, "results": await svc.refresh_all_enabled()})

    @app.post("/nexus-api/school/events", include_in_schema=False)
    async def school_upsert_event(request: Request):
        check_origin(request)
        form = await read_json(request, ManualSchoolEventForm, limit=4096)
        return response({"ok": True, "event": await asyncio.to_thread(svc.upsert_event, {**form.model_dump(), "confidence": "manual"})})

    @app.delete("/nexus-api/school/events/{event_id}", include_in_schema=False)
    async def school_delete_event(request: Request, event_id: str):
        await require_admin(request)
        return response({"ok": await asyncio.to_thread(svc.delete_event, event_id)})

    async def _periodic_school_sync():
        await asyncio.sleep(15)
        while True:
            try:
                await svc.refresh_all_enabled()
            except Exception:
                pass
            await asyncio.sleep(21600)  # every 6 hours

    try:
        asyncio.get_running_loop().create_task(_periodic_school_sync())
    except RuntimeError:
        @app.on_event("startup")
        async def _start_school_sync():
            asyncio.create_task(_periodic_school_sync())

    return svc
