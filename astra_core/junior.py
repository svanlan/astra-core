"""PROJECT JUNIOR — ASTRA-KIDS Operating Mode, Parental Controls & Bedtime Story Library."""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone, timedelta
import hashlib
import hmac
import io
import json
from pathlib import Path
import re
import secrets
import sqlite3
import time
from uuid import uuid4
import wave
from zoneinfo import ZoneInfo

from fastapi import Request
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse

CALMING_SOUNDS = [
    {"id": "rain", "title": "Gentle Rain", "subtitle": "Soft night rainfall", "icon": "🌧", "category": "nature", "video_id": "jX6kn9_U8qk", "c1": "#1D4ED8", "c2": "#1E3A8A"},
    {"id": "thunderstorm", "title": "Thunderstorm", "subtitle": "Distant rolling thunder", "icon": "⛈", "category": "nature", "video_id": "mq_PpN3-kn4", "c1": "#4338CA", "c2": "#1E1B4B"},
    {"id": "white_noise", "title": "White Noise", "subtitle": "Steady soothing hush", "icon": "☁", "category": "noise", "video_id": "5dden6Vqj4A", "c1": "#0369A1", "c2": "#0C4A6E"},
    {"id": "brown_noise", "title": "Brown Noise", "subtitle": "Deep warm rumble", "icon": "〰", "category": "noise", "video_id": "o1N_QQY_PzA", "c1": "#7C2D12", "c2": "#431407"},
    {"id": "forest", "title": "Night Forest", "subtitle": "Crickets & night breeze", "icon": "🌲", "category": "nature", "video_id": "0aay6rLcEdU", "c1": "#15803D", "c2": "#14532D"},
    {"id": "jungle", "title": "Jungle Rain", "subtitle": "Tropical treehouse night", "icon": "🌴", "category": "nature", "video_id": "FUQEecZ0HG0", "c1": "#0F766E", "c2": "#134E4A"},
    {"id": "ocean", "title": "Ocean Waves", "subtitle": "Gentle midnight surf", "icon": "🌊", "category": "nature", "video_id": "PfQWMrLO3hQ", "c1": "#0284C7", "c2": "#0C4A6E"},
    {"id": "campfire", "title": "Campfire", "subtitle": "Crackling embers by river", "icon": "🔥", "category": "nature", "video_id": "yBlPHvfP8_E", "c1": "#C2410C", "c2": "#7C2D12"},
    {"id": "lullaby", "title": "Bedtime Lullaby", "subtitle": "Soft dreamy sleep melody", "icon": "🎵", "category": "music", "video_id": "kYIvOekwXFw", "c1": "#9333EA", "c2": "#581C87"},
    {"id": "space", "title": "Deep Space", "subtitle": "Ambient starlight drift", "icon": "🌌", "category": "music", "video_id": "pLBda_P7leU", "c1": "#3730A3", "c2": "#1E1B4B"},
    {"id": "kids_story_space", "title": "Sleepy Astronaut", "subtitle": "Kids bedtime space story", "icon": "🚀", "category": "stories", "video_id": "9RTX2CuNJNE", "c1": "#6D28D9", "c2": "#3B0764"},
    {"id": "kids_story_animals", "title": "Sleepy Forest Tales", "subtitle": "Cozy animal bedtime stories", "icon": "🐻", "category": "stories", "video_id": "1YyHFd0I8js", "c1": "#BE185D", "c2": "#831843"},
]
CALMING_BY_ID = {item["id"]: item for item in CALMING_SOUNDS}


def _extract_calming_youtube_audio(video_id: str) -> tuple[str, dict, str]:
    import yt_dlp

    opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "format": "bestaudio[ext=m4a]/bestaudio[ext=webm]/bestaudio/best",
        "extractor_args": {"youtube": {"player_client": ["tv_embedded"]}},
    }
    url = f"https://www.youtube.com/watch?v={video_id}"
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)
    if not isinstance(info, dict):
        raise ValueError("No YouTube info returned")
    stream_url = info.get("url")
    ext = str(info.get("ext") or "m4a").lower()
    headers = {str(k): str(v) for k, v in (info.get("http_headers") or {}).items()}
    if not stream_url:
        for fmt in reversed(info.get("formats") or []):
            if fmt.get("acodec") not in (None, "none") and fmt.get("url"):
                stream_url = fmt["url"]
                ext = str(fmt.get("ext") or "m4a").lower()
                headers = {str(k): str(v) for k, v in (fmt.get("http_headers") or headers).items()}
                break
    if not stream_url:
        raise ValueError("No playable audio stream found")
    mime_map = {
        "m4a": "audio/mp4",
        "mp4": "audio/mp4",
        "webm": "audio/webm",
        "opus": "audio/opus",
        "ogg": "audio/ogg",
        "mp3": "audio/mpeg",
    }
    return stream_url, headers, mime_map.get(ext, "audio/mp4")

AUDIO_EXTS = {".mp3": "audio/mpeg", ".wav": "audio/wav", ".m4a": "audio/mp4"}
VIDEO_EXTS = {".mp4": "video/mp4", ".m4v": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm"}
MEDIA_EXTS = {**AUDIO_EXTS, **VIDEO_EXTS}
VALID_MEDIA_TYPES = {"bedtime", "music", "video"}
COVER_EXTS = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
MAX_AUDIO_BYTES = 120 * 1024 * 1024           # 120 MB (JSON base64)
MAX_MEDIA_STREAM_BYTES = 2 * 1024 * 1024 * 1024  # 2 GB (streaming binary upload)
MAX_COVER_BYTES = 8 * 1024 * 1024             # 8 MB

ALL_KIDS_APPS = [
    "games", "watch", "listen", "learn", "create",
    "explore", "challenges", "bedtime", "build", "discover",
]

DEFAULT_JUNIOR_PROFILE = {
    "child_name": "Jensen",
    "greeting_subtitle": "What do you want to do tonight?",
    "talk_label": "Talk to Dad",
    "talk_target": "ATLAS",
    "quick_messages": [
        "I LOVE YOU! ❤️",
        "Come see what I'm doing!",
        "Can you come help me please?",
        "Goodnight Dad! 🌙",
        "Can I have a snack please?",
    ],
    "enabled_apps": list(ALL_KIDS_APPS),
    "approved_plex_libraries": [],
    "approved_plex_ids": [],
    "approved_plex_items": [],
    "approved_music": [],
    "permitted_devices": [],
    "intercom_targets": ["ATLAS", "SOVEREIGN"],
    "screen_time_limit_min": 0,
    "bedtime_start": "20:30",
    "bedtime_end": "07:00",
    "memory_private": True,
    "night_brightness": 20,
    "entertainment_locked": False,
    "parent_pin": "1234",
    "personality_instructions": (
        "You are ASTRA-KIDS (JUNIOR), a warm, encouraging, playful, and safe companion for a young child. "
        "Speak clearly in short, friendly, age-appropriate sentences. Encourage curiosity, kindness, and good bedtime habits. "
        "Never discuss adult topics, never make purchases, and never disable parental restrictions."
    ),
    "routines": [
        {"id": "rtn_teeth", "title": "Brush Teeth", "icon": "sparkle", "done": False},
        {"id": "rtn_pajamas", "title": "Put On Pajamas", "icon": "moon", "done": False},
        {"id": "rtn_tidy", "title": "Tidy Up Room", "icon": "star", "done": False},
        {"id": "rtn_story", "title": "Bedtime Story", "icon": "book", "done": False},
    ],
    "my_stuff": [],
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _normalize_title(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(text or "").casefold()).strip()


def detect_audio_duration(path: Path) -> float:
    """Detect duration in seconds for WAV, MP3, or M4A using stdlib wave or PyAV."""
    suffix = path.suffix.lower()
    if suffix == ".wav":
        try:
            with wave.open(str(path), "rb") as wf:
                rate = wf.getframerate()
                if rate > 0:
                    return round(wf.getnframes() / float(rate), 1)
        except Exception:
            pass
    try:
        import av  # PyAV is installed in Core venv alongside faster-whisper
        with av.open(str(path)) as container:
            if container.duration:
                return round(float(container.duration) / 1_000_000.0, 1)
            for stream in container.streams.audio:
                if stream.duration and stream.time_base:
                    return round(float(stream.duration * stream.time_base), 1)
    except Exception:
        pass
    return 0.0


def _in_bedtime_window(start_hhmm: str, end_hhmm: str, tz_name: str = "America/Chicago") -> bool:
    try:
        sh, sm = (int(x) for x in start_hhmm.split(":", 1))
        eh, em = (int(x) for x in end_hhmm.split(":", 1))
        now = datetime.now(ZoneInfo(tz_name))
        cur = now.hour * 60 + now.minute
        start_m = sh * 60 + sm
        end_m = eh * 60 + em
        if start_m == end_m:
            return False
        if start_m < end_m:
            return start_m <= cur < end_m
        return cur >= start_m or cur < end_m
    except Exception:
        return False


class JuniorStore:
    def __init__(self, db_path: Path, storage_dir: Path | None = None, tz_name: str = "America/Chicago"):
        self.db_path = Path(db_path)
        self.storage_dir = Path(storage_dir) if storage_dir else (self.db_path.parent / "bedtime-stories")
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.art_dir = self.db_path.parent / "kids-art"
        self.art_dir.mkdir(parents=True, exist_ok=True)
        self.tz_name = tz_name
        with self._db() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS junior_terminal_modes (
                    terminal_id TEXT PRIMARY KEY,
                    mode TEXT NOT NULL DEFAULT 'standard',
                    updated_at TEXT NOT NULL,
                    updated_by TEXT NOT NULL DEFAULT 'nexus'
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS junior_profiles (
                    id TEXT PRIMARY KEY,
                    config_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS bedtime_stories (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    audio_file TEXT NOT NULL,
                    cover_file TEXT NOT NULL DEFAULT '',
                    duration_sec REAL NOT NULL DEFAULT 0,
                    sort_order INTEGER NOT NULL DEFAULT 0,
                    published INTEGER NOT NULL DEFAULT 1,
                    assigned_terminals_json TEXT NOT NULL DEFAULT '[]',
                    media_type TEXT NOT NULL DEFAULT 'bedtime',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)
            cols = {r[1] for r in db.execute("PRAGMA table_info(bedtime_stories)").fetchall()}
            if "media_type" not in cols:
                db.execute("ALTER TABLE bedtime_stories ADD COLUMN media_type TEXT NOT NULL DEFAULT 'bedtime'")
            db.execute("""
                CREATE TABLE IF NOT EXISTS kids_artworks (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    terminal_id TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                )
            """)
            if not db.execute("SELECT 1 FROM junior_profiles WHERE id='default'").fetchone():
                db.execute(
                    "INSERT INTO junior_profiles(id, config_json, updated_at) VALUES('default', ?, ?)",
                    (json.dumps(DEFAULT_JUNIOR_PROFILE), _now_iso()),
                )

    def _db(self):
        con = sqlite3.connect(self.db_path, timeout=10)
        con.row_factory = sqlite3.Row
        return con

    def _routine_clock(self):
        return datetime.now(ZoneInfo(self.tz_name))

    def _profile_for_day(self, db):
        row = db.execute("SELECT config_json, updated_at FROM junior_profiles WHERE id='default'").fetchone()
        profile = {**DEFAULT_JUNIOR_PROFILE, **(json.loads(row["config_json"]) if row else {})}
        now = self._routine_clock()
        today = now.date().isoformat()
        day = profile.get("_routine_day")
        if day is None and row:
            day = datetime.fromisoformat(row["updated_at"]).astimezone(now.tzinfo).date().isoformat()
        if day != today:
            profile["routines"] = [dict(r, done=False) for r in profile["routines"]]
        profile["_routine_day"] = today
        return profile, now

    def get_profile(self, include_pin: bool = False) -> dict:
        with self._db() as db:
            profile, now = self._profile_for_day(db)
        profile.pop("_routine_day")
        if not include_pin:
            profile.pop("parent_pin", None)
        tomorrow = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        profile["routine_reset_ms"] = int(tomorrow.timestamp() * 1000)
        return profile

    def toggle_routine(self, rid):
        self._write_profile({}, toggle=rid)

    def save_profile(self, updates: dict) -> dict:
        self._write_profile(updates)
        return self.get_profile()

    def _write_profile(self, updates, toggle=None):
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            current, _ = self._profile_for_day(db)
            if toggle is not None:
                for routine in current["routines"]:
                    if routine["id"] == toggle:
                        routine["done"] = not routine.get("done", False)
                        break
            self._apply_profile(current, updates)
            db.execute(
                "INSERT OR REPLACE INTO junior_profiles(id, config_json, updated_at) VALUES('default', ?, ?)",
                (json.dumps(current), _now_iso()),
            )

    @staticmethod
    def _apply_profile(current, updates):
        allowed_keys = set(DEFAULT_JUNIOR_PROFILE.keys())
        for k, v in (updates or {}).items():
            if k not in allowed_keys:
                continue
            if k == "parent_pin":
                pin = str(v or "").strip()
                if re.fullmatch(r"[0-9]{4,8}", pin):
                    current[k] = pin
            elif k == "enabled_apps" and isinstance(v, list):
                current[k] = [str(a) for a in v if str(a) in ALL_KIDS_APPS]
            elif k == "quick_messages" and isinstance(v, list):
                cleaned = [str(x).strip()[:120] for x in v if str(x).strip()][:12]
                if cleaned:
                    current[k] = cleaned
            elif k == "routines":
                if not isinstance(v, list):
                    continue
                existing = {r["id"]: r for r in current[k]}
                rows = []
                for entry in v:
                    if not isinstance(entry, dict):
                        continue
                    title = str(entry.get("title") or "").strip()[:80]
                    if not title:
                        continue
                    old = existing.pop(str(entry.get("id") or ""), None)
                    rows.append({**(old or {"id": "rtn_" + uuid4().hex[:12], "icon": "star", "done": False}),
                                 "title": title})
                current[k] = rows
            elif k == "night_brightness":
                current[k] = max(5, min(100, int(v)))
            elif k == "screen_time_limit_min":
                current[k] = max(0, min(720, int(v)))
            else:
                current[k] = v

    def verify_pin(self, pin: str) -> bool:
        expected = str(self.get_profile(include_pin=True).get("parent_pin") or "1234")
        return hmac.compare_digest(str(pin or "").strip(), expected)

    def get_mode(self, terminal_id: str) -> str:
        with self._db() as db:
            row = db.execute("SELECT mode FROM junior_terminal_modes WHERE terminal_id=?", (str(terminal_id),)).fetchone()
        return row["mode"] if row and row["mode"] in ("standard", "kids") else "standard"

    def all_modes(self) -> dict[str, dict]:
        with self._db() as db:
            rows = db.execute("SELECT terminal_id, mode, updated_at, updated_by FROM junior_terminal_modes").fetchall()
        return {r["terminal_id"]: dict(r) for r in rows}

    def set_mode(self, terminal_id: str, mode: str, updated_by: str = "nexus") -> dict:
        if mode not in ("standard", "kids"):
            raise ValueError("Mode must be 'standard' or 'kids'.")
        stamp = _now_iso()
        with self._db() as db:
            db.execute(
                "INSERT OR REPLACE INTO junior_terminal_modes(terminal_id, mode, updated_at, updated_by) VALUES(?,?,?,?)",
                (str(terminal_id), mode, stamp, updated_by),
            )
        return {"terminal_id": str(terminal_id), "mode": mode, "updated_at": stamp, "updated_by": updated_by}

    def _sign_media(self, story_id: str, kind: str) -> str:
        secret_src = (str(self.db_path) + "::junior-media-v1").encode("utf-8")
        return hmac.new(secret_src, f"{story_id}:{kind}".encode("utf-8"), hashlib.sha256).hexdigest()[:24]

    def verify_media_sig(self, story_id: str, kind: str, sig: str) -> bool:
        return bool(sig) and hmac.compare_digest(self._sign_media(story_id, kind), str(sig))

    def list_stories(self, terminal_id: str | None = None, published_only: bool = False, terminal_name: str | None = None) -> list[dict]:
        with self._db() as db:
            rows = db.execute("SELECT * FROM bedtime_stories ORDER BY sort_order ASC, created_at ASC").fetchall()
        items = []
        tid_cf = str(terminal_id or "").casefold()
        tname_cf = str(terminal_name or "").casefold()
        for r in rows:
            assigned = json.loads(r["assigned_terminals_json"] or "[]")
            if published_only and not r["published"]:
                continue
            if (tid_cf or tname_cf) and assigned:
                assigned_cf = {str(a).casefold() for a in assigned}
                if tid_cf not in assigned_cf and (not tname_cf or tname_cf not in assigned_cf):
                    continue
            asig = self._sign_media(r["id"], "audio")
            csig = self._sign_media(r["id"], "cover")
            mtype = str(r["media_type"] if "media_type" in r.keys() else "bedtime").strip().lower()
            if mtype not in VALID_MEDIA_TYPES:
                mtype = "bedtime"
            is_video = Path(str(r["audio_file"] or "")).suffix.lower() in VIDEO_EXTS
            items.append({
                "id": r["id"],
                "title": r["title"],
                "description": r["description"],
                "media_type": mtype,
                "is_video": is_video,
                "audio_file": r["audio_file"],
                "cover_file": r["cover_file"],
                "duration_sec": float(r["duration_sec"] or 0),
                "sort_order": int(r["sort_order"] or 0),
                "published": bool(r["published"]),
                "assigned_terminals": assigned,
                "created_at": r["created_at"],
                "updated_at": r["updated_at"],
                "audio_url": f"/v1/junior/stories/{r['id']}/audio?sig={asig}",
                "media_url": f"/v1/junior/stories/{r['id']}/audio?sig={asig}",
                "cover_url": f"/v1/junior/stories/{r['id']}/cover?sig={csig}" if r["cover_file"] else "",
                "nexus_audio_url": f"/nexus-api/junior/stories/{r['id']}/audio",
                "nexus_media_url": f"/nexus-api/junior/stories/{r['id']}/audio",
                "nexus_cover_url": f"/nexus-api/junior/stories/{r['id']}/cover" if r["cover_file"] else "",
            })
        return items

    def get_story(self, story_id: str) -> dict | None:
        return next((s for s in self.list_stories() if s["id"] == story_id), None)

    def create_story(self, title: str, description: str, audio_bytes: bytes, audio_ext: str,
                     cover_bytes: bytes | None = None, cover_ext: str = "",
                     published: bool = True, assigned_terminals: list[str] | None = None,
                     media_type: str = "bedtime") -> dict:
        sid = "story_" + uuid4().hex[:12]
        audio_name = f"{sid}{audio_ext}"
        audio_path = self.storage_dir / audio_name
        audio_path.write_bytes(audio_bytes)
        return self._finalize_media_record(
            sid=sid,
            title=title,
            description=description,
            audio_name=audio_name,
            audio_path=audio_path,
            cover_bytes=cover_bytes,
            cover_ext=cover_ext,
            published=published,
            assigned_terminals=assigned_terminals,
            media_type=media_type,
        )

    def create_story_from_staged(self, sid: str, title: str, description: str,
                                 audio_name: str, audio_path: Path,
                                 published: bool = True, assigned_terminals: list[str] | None = None,
                                 media_type: str = "bedtime") -> dict:
        return self._finalize_media_record(
            sid=sid,
            title=title,
            description=description,
            audio_name=audio_name,
            audio_path=audio_path,
            cover_bytes=None,
            cover_ext="",
            published=published,
            assigned_terminals=assigned_terminals,
            media_type=media_type,
        )

    def _finalize_media_record(self, sid: str, title: str, description: str,
                               audio_name: str, audio_path: Path,
                               cover_bytes: bytes | None = None, cover_ext: str = "",
                               published: bool = True, assigned_terminals: list[str] | None = None,
                               media_type: str = "bedtime") -> dict:
        mtype = str(media_type or "bedtime").strip().lower()
        if mtype not in VALID_MEDIA_TYPES:
            mtype = "bedtime"
        duration = detect_audio_duration(audio_path)

        cover_name = ""
        if cover_bytes and cover_ext in COVER_EXTS:
            cover_name = f"{sid}_cover{cover_ext}"
            (self.storage_dir / cover_name).write_bytes(cover_bytes)

        stamp = _now_iso()
        with self._db() as db:
            max_order = db.execute("SELECT COALESCE(MAX(sort_order), -1) FROM bedtime_stories").fetchone()[0]
            db.execute(
                """INSERT INTO bedtime_stories
                   (id, title, description, audio_file, cover_file, duration_sec, sort_order, published, assigned_terminals_json, media_type, created_at, updated_at)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                (sid, title.strip()[:120], description.strip()[:500], audio_name, cover_name,
                 duration, int(max_order) + 1, 1 if published else 0,
                 json.dumps(assigned_terminals or []), mtype, stamp, stamp),
            )
        return self.get_story(sid)

    def update_story(self, story_id: str, title: str | None = None, description: str | None = None,
                     published: bool | None = None, assigned_terminals: list[str] | None = None,
                     audio_bytes: bytes | None = None, audio_ext: str = "",
                     cover_bytes: bytes | None = None, cover_ext: str = "",
                     media_type: str | None = None) -> dict | None:
        existing = self.get_story(story_id)
        if not existing:
            return None
        audio_name = existing["audio_file"]
        duration = existing["duration_sec"]
        if audio_bytes and audio_ext in MEDIA_EXTS:
            old_p = self.storage_dir / audio_name
            audio_name = f"{story_id}_{secrets.token_hex(4)}{audio_ext}"
            new_p = self.storage_dir / audio_name
            new_p.write_bytes(audio_bytes)
            duration = detect_audio_duration(new_p)
            if old_p.is_file() and old_p != new_p:
                old_p.unlink(missing_ok=True)
        cover_name = existing["cover_file"]
        if cover_bytes and cover_ext in COVER_EXTS:
            if cover_name:
                (self.storage_dir / cover_name).unlink(missing_ok=True)
            cover_name = f"{story_id}_cover_{secrets.token_hex(4)}{cover_ext}"
            (self.storage_dir / cover_name).write_bytes(cover_bytes)
        next_type = existing.get("media_type", "bedtime")
        if media_type is not None:
            cand = str(media_type).strip().lower()
            if cand in VALID_MEDIA_TYPES:
                next_type = cand
        with self._db() as db:
            db.execute(
                """UPDATE bedtime_stories
                   SET title=?, description=?, audio_file=?, cover_file=?, duration_sec=?, published=?, assigned_terminals_json=?, media_type=?, updated_at=?
                   WHERE id=?""",
                (
                    (title.strip()[:120] if title is not None else existing["title"]),
                    (description.strip()[:500] if description is not None else existing["description"]),
                    audio_name, cover_name, duration,
                    1 if (existing["published"] if published is None else published) else 0,
                    json.dumps(existing["assigned_terminals"] if assigned_terminals is None else assigned_terminals),
                    next_type,
                    _now_iso(), story_id,
                ),
            )
        return self.get_story(story_id)

    def reorder_stories(self, ids: list[str]) -> list[dict]:
        with self._db() as db:
            for idx, sid in enumerate(ids):
                db.execute("UPDATE bedtime_stories SET sort_order=?, updated_at=? WHERE id=?", (idx, _now_iso(), str(sid)))
        return self.list_stories()

    def delete_story(self, story_id: str) -> bool:
        existing = self.get_story(story_id)
        if not existing:
            return False
        for fname in (existing["audio_file"], existing["cover_file"]):
            if fname:
                (self.storage_dir / fname).unlink(missing_ok=True)
        with self._db() as db:
            db.execute("DELETE FROM bedtime_stories WHERE id=?", (story_id,))
        return True

    def find_story_by_voice(self, query: str, terminal_id: str | None = None) -> dict | None:
        norm_q = _normalize_title(query)
        if not norm_q:
            return None
        stories = self.list_stories(terminal_id=terminal_id, published_only=True)
        best, best_score = None, 0.0
        q_words = set(norm_q.split())
        for s in stories:
            norm_t = _normalize_title(s["title"])
            if not norm_t:
                continue
            if norm_t in norm_q or norm_q in norm_t:
                return s
            t_words = set(norm_t.split())
            overlap = len(q_words & t_words) / max(1, len(t_words))
            if overlap >= 0.6 and overlap > best_score:
                best, best_score = s, overlap
        return best

    def calming_catalog(self) -> list[dict]:
        out = []
        for item in CALMING_SOUNDS:
            sig = self._sign_media(item["id"], "calming")
            out.append({
                "id": item["id"],
                "title": item["title"],
                "subtitle": item["subtitle"],
                "icon": item["icon"],
                "category": item["category"],
                "c1": item["c1"],
                "c2": item["c2"],
                "stream_url": f"/v1/junior/calming/{item['id']}/stream?sig={sig}",
            })
        return out

    def enriched_approved_plex(self, for_nexus: bool = False) -> list[dict]:
        prof = self.get_profile(include_pin=False)
        raw = prof.get("approved_plex_items") or []
        out = []
        for item in raw:
            if not isinstance(item, dict) or not item.get("id"):
                continue
            ref = str(item.get("artwork_ref") or "").lstrip("/")
            row = {
                "id": str(item.get("id")),
                "title": str(item.get("title") or item.get("name") or "Plex Title")[:140],
                "year": item.get("year") or "",
                "kind": str(item.get("kind") or item.get("type") or "movie"),
                "library": str(item.get("library") or ""),
                "artwork_ref": ref,
                "poster_url": "",
                "nexus_poster_url": "",
            }
            if ref:
                sig = self._sign_media(ref, "plexart")
                row["poster_url"] = f"/v1/junior/plex-art/{ref}?sig={sig}"
                row["nexus_poster_url"] = f"/nexus-api/junior/plex-art/{ref}"
            out.append(row)
        return out

    def list_artworks(self) -> list[dict]:
        with self._db() as db:
            rows = db.execute("SELECT * FROM kids_artworks ORDER BY created_at DESC LIMIT 60").fetchall()
        items = []
        for r in rows:
            sig = self._sign_media(r["id"], "artwork")
            items.append({
                "id": r["id"],
                "title": r["title"],
                "filename": r["filename"],
                "terminal_id": r["terminal_id"],
                "created_at": r["created_at"],
                "image_url": f"/v1/junior/artwork/{r['id']}?sig={sig}",
                "nexus_image_url": f"/nexus-api/junior/artwork/{r['id']}",
            })
        return items

    def save_artwork(self, title: str, png_bytes: bytes, terminal_id: str = "") -> dict:
        aid = "art_" + uuid4().hex[:12]
        fname = f"{aid}.png"
        (self.art_dir / fname).write_bytes(png_bytes)
        stamp = _now_iso()
        clean_title = (title or "My Drawing").strip()[:100] or "My Drawing"
        with self._db() as db:
            db.execute(
                "INSERT INTO kids_artworks(id, title, filename, terminal_id, created_at) VALUES(?,?,?,?,?)",
                (aid, clean_title, fname, str(terminal_id or ""), stamp),
            )
        return next(a for a in self.list_artworks() if a["id"] == aid)

    def delete_artwork(self, art_id: str) -> bool:
        with self._db() as db:
            row = db.execute("SELECT filename FROM kids_artworks WHERE id=?", (str(art_id),)).fetchone()
            if not row:
                return False
            db.execute("DELETE FROM kids_artworks WHERE id=?", (str(art_id),))
        (self.art_dir / row["filename"]).unlink(missing_ok=True)
        return True

    def terminal_payload(self, terminal_id: str, terminal_name: str | None = None) -> dict:
        profile = self.get_profile(include_pin=False)
        mode = self.get_mode(terminal_id)
        in_bedtime = _in_bedtime_window(profile.get("bedtime_start", "20:30"), profile.get("bedtime_end", "07:00"), self.tz_name)
        stories = self.list_stories(terminal_id=terminal_id, published_only=True, terminal_name=terminal_name)
        return {
            "terminal_id": str(terminal_id),
            "mode": mode,
            "profile": profile,
            "in_bedtime_window": in_bedtime,
            "entertainment_locked": bool(profile.get("entertainment_locked")) or in_bedtime,
            "forge": self.forge(terminal_id) if hasattr(self, "forge") else {},
            "stories": stories,
            "calming_sounds": self.calming_catalog(),
            "approved_plex": self.enriched_approved_plex(),
            "artworks": self.list_artworks(),
        }


def install_junior_routes(
    app,
    store_path: Path,
    terminals: dict,
    identity,
    require_admin,
    ApiError,
    tz_name: str = "America/Chicago",
    synthesize=None,
    settings_store=None,
):
    junior = JuniorStore(store_path, tz_name=tz_name)
    app.state.junior = junior
    tts_cache_dir = Path(store_path).parent / "junior_tts_cache"
    tts_cache_dir.mkdir(parents=True, exist_ok=True)
    tts_inflight: dict[str, asyncio.Lock] = {}

    async def kids_tts_response(text: str):
        clean = " ".join(str(text or "").strip().split())
        if not clean:
            raise ApiError(400, "empty_text", "Text is required.")
        if len(clean) > 6000:
            raise ApiError(413, "speech_request", "Split long narration into smaller requests.")
        if synthesize is None:
            raise ApiError(503, "tts_unavailable", "Voice synthesis is unavailable.")
        voice_sig = "default"
        if settings_store is not None:
            try:
                _, cur = await asyncio.to_thread(settings_store.settings)
                voice_sig = f"{getattr(cur, 'voice', '')}:{getattr(cur, 'speed', 1.0)}"
            except Exception:
                voice_sig = "default"
        key = hashlib.sha256(f"{voice_sig}|{clean}".encode("utf-8")).hexdigest()[:32]
        cache_path = tts_cache_dir / f"{key}.wav"
        if cache_path.is_file() and cache_path.stat().st_size > 64:
            wav = await asyncio.to_thread(cache_path.read_bytes)
            return Response(wav, media_type="audio/wav", headers={
                "Cache-Control": "public, max-age=86400",
                "X-Kids-TTS-Cache": "hit",
            })
        lock = tts_inflight.setdefault(key, asyncio.Lock())
        async with lock:
            if cache_path.is_file() and cache_path.stat().st_size > 64:
                wav = await asyncio.to_thread(cache_path.read_bytes)
                return Response(wav, media_type="audio/wav", headers={
                    "Cache-Control": "public, max-age=86400",
                    "X-Kids-TTS-Cache": "hit",
                })
            # Keep each model call small. Concatenate PCM frames, never WAV headers.
            parts = []
            rest = clean
            while len(rest) > 480:
                cut = max(rest.rfind(mark, 0, 480) for mark in (". ", "! ", "? ")) + 1
                if cut < 180:
                    cut = rest.rfind(" ", 0, 480)
                if cut <= 0:
                    cut = 480
                parts.append(rest[:cut])
                rest = rest[cut:].lstrip()
            parts.append(rest)
            resp = await synthesize(parts[0])
            wav = bytes(getattr(resp, "body", b"") or b"")
            if len(parts) > 1:
                output = io.BytesIO()
                with wave.open(output, "wb") as dst:
                    for index, part in enumerate(parts):
                        raw = wav if not index else bytes((await synthesize(part)).body)
                        with wave.open(io.BytesIO(raw), "rb") as src:
                            fmt = src.getparams()[:3]
                            if not index:
                                dst.setparams(src.getparams())
                            if dst.getparams()[:3] != fmt:
                                raise ApiError(502, "tts_format", "Voice format changed during speech.")
                            dst.writeframes(src.readframes(src.getnframes()))
                wav = output.getvalue()
            if len(wav) < 64:
                raise ApiError(502, "tts_empty", "Synthesizer returned empty audio.")
            tmp = tts_cache_dir / f".{key}.{uuid4().hex[:6]}.tmp"
            await asyncio.to_thread(tmp.write_bytes, wav)
            await asyncio.to_thread(tmp.replace, cache_path)
            return Response(wav, media_type="audio/wav", headers={
                "Cache-Control": "public, max-age=86400",
                "X-Kids-TTS-Cache": "miss",
                "X-Astra-Voice": str(getattr(resp, "headers", {}).get("X-Astra-Voice", "")),
            })

    app.state.kids_tts = kids_tts_response

    def _terminal_name(terminal_id: str) -> str:
        entry = terminals.get(terminal_id)
        if entry and entry[0]:
            return str(getattr(entry[0], "name", "") or "")
        return ""

    def queue_mode_command(terminal_id: str, mode: str):
        stamp = _now_iso()
        expiry = datetime.fromtimestamp(time.time() + 180, timezone.utc).isoformat(timespec="seconds")
        payload = junior.terminal_payload(terminal_id, terminal_name=_terminal_name(terminal_id))
        with junior._db() as db:
            db.execute(
                "INSERT INTO terminal_commands(id, terminal_id, command, args_json, status, created_at, expires_at) VALUES(?,?,?,?, 'queued', ?, ?)",
                ("tcmd_" + uuid4().hex[:12], str(terminal_id), "set_operating_mode",
                 json.dumps({"mode": mode, "junior": payload}), stamp, expiry),
            )

    def push_kids_terminals():
        for key in list(terminals):
            tid = str(key)
            if junior.get_mode(tid) == "kids":
                queue_mode_command(tid, "kids")

    def handle_voice_command(text: str, caller_tid: str, caller_profile: str = "family") -> dict | None:
        """Handles adult voice commands for Kids Mode switching AND bedtime story playback."""
        raw = str(text or "").strip()
        if not raw:
            return None
        # 1. Authorized adult mode switch: "put SOVEREIGN in Kids Mode" / "take ATLAS out of Kids Mode"
        m_on = re.search(r"\b(?:put|switch|set|turn)\s+([a-z0-9_-]{2,32})\s+(?:in|into|to)\s+(?:kids?|astra[\s-]?kids|junior)\s*mode\b", raw, re.I)
        m_off = re.search(r"\b(?:take|remove|switch|put|set)\s+([a-z0-9_-]{2,32})\s+(?:out of\s+(?:kids?|astra[\s-]?kids|junior)\s*mode|(?:in|into|to)\s+standard(?:\s+astra)?\s*mode)\b", raw, re.I)
        if m_on or m_off:
            if junior.get_mode(caller_tid) == "kids" or str(caller_profile).lower() != "adult":
                return {
                    "handled": True,
                    "response": "Changing Kids Mode requires an authorized adult profile or NEXUS.",
                }
            target_name = (m_on or m_off).group(1).strip().casefold()
            new_mode = "kids" if m_on else "standard"
            matched_tid, matched_label = None, ""
            for key, (term, _) in terminals.items():
                if term.name.strip().casefold() == target_name or str(key).casefold() == target_name:
                    matched_tid, matched_label = str(key), term.name
                    break
            if not matched_tid:
                return {"handled": True, "response": f"I could not find a registered terminal named {target_name.upper()}."}
            junior.set_mode(matched_tid, new_mode, updated_by=f"voice:{caller_tid}")
            queue_mode_command(matched_tid, new_mode)
            label = "ASTRA-KIDS mode" if new_mode == "kids" else "Standard ASTRA mode"
            return {"handled": True, "response": f"Switched {matched_label} to {label}."}

        # 2. Bedtime story playback: "play <story title>"
        m_play = re.search(r"\b(?:play|read|start)\s+(?:the\s+)?(?:bedtime\s+story\s+)?(.+?)(?:\s+bedtime\s+story)?$", raw, re.I)
        if m_play:
            story = junior.find_story_by_voice(m_play.group(1), terminal_id=caller_tid)
            if story:
                return {
                    "handled": True,
                    "response": f"Playing {story['title']}.",
                    "action": {
                        "type": "play_bedtime_story",
                        "story": story,
                    },
                }

        # 3. Deterministic ASTRA-KIDS Challenges voice commands (stars, daily, hints, completion, Dad challenges)
        ch_store = getattr(app.state, "junior_challenges", None)
        if ch_store is not None:
            ch_res = ch_store.handle_voice_command(raw)
            if ch_res:
                return ch_res

        if caller_tid == "IPAD-KIDS" or junior.get_mode(caller_tid) == "kids":
            guide = getattr(app.state, "explore", None)
            if guide and (match := guide.voice(raw)):
                return match

        # 4. Deterministic Connected Universe voice commands (creations, Explore worlds, discoveries, gallery)
        uni_store = getattr(app.state, "junior_universe", None)
        if uni_store is not None and caller_tid == "IPAD-KIDS":
            uni_res = uni_store.handle_voice_command(raw)
            if uni_res:
                return uni_res
        return None

    app.state.junior_voice_handler = handle_voice_command

    # ---- Terminal-Authenticated Endpoints ----
    @app.post("/v1/junior/voice-command", include_in_schema=False)
    async def junior_voice_command(request: Request):
        tid = await identity(request)
        body = await request.json()
        text = str(body.get("text") or "").strip()
        caller_profile = str(body.get("profile") or "family").strip().lower()
        res = handle_voice_command(text, tid, caller_profile=caller_profile)
        if not res:
            return JSONResponse({"handled": False}, headers={"Cache-Control": "no-store"})
        return JSONResponse(res, headers={"Cache-Control": "no-store"})

    plex_tag_cache: dict[str, tuple[float, list[dict]]] = {}

    async def resolve_all_approved_plex(force: bool = False) -> list[dict]:
        manual = junior.enriched_approved_plex()
        prof = junior.get_profile(include_pin=False)
        tags = [str(t).strip().lstrip("#") for t in (prof.get("approved_plex_libraries") or []) if str(t).strip().lstrip("#")]
        if not tags:
            return manual
        cache_key = "|".join(t.casefold() for t in tags)
        now_t = time.time()
        cached = plex_tag_cache.get(cache_key)
        resolved: list[dict] = []
        if not force and cached and cached[0] > now_t:
            resolved = cached[1]
        else:
            fetched_ok = False
            try:
                from .plex import media_item, plex_client, plex_playback_config
                origin, token = plex_playback_config()
                if origin and token:
                    async with asyncio.timeout(12), plex_client(origin, token) as client:
                        sec_resp = await client.get("/library/sections")
                        sec_resp.raise_for_status()
                        sections = [
                            s for s in (sec_resp.json().get("MediaContainer", {}).get("Directory") or [])
                            if s.get("type") in {"movie", "show"}
                        ]
                        fetched_ok = True
                        seen_ids: set[str] = set()
                        tag_cf_list = [t.casefold() for t in tags]

                        def _add_rows(rows, lib_name):
                            for row in rows:
                                item = media_item(row, token)
                                if not item or item["id"] in seen_ids:
                                    continue
                                seen_ids.add(item["id"])
                                art_url = str(item.get("artwork_url") or "")
                                art_ref = art_url.removeprefix("/v1/media/plex/artwork/").lstrip("/") if art_url else ""
                                entry = {
                                    "id": item["id"],
                                    "title": item["name"],
                                    "year": item.get("year") or "",
                                    "kind": item.get("type") or "movie",
                                    "library": lib_name,
                                    "artwork_ref": art_ref,
                                    "poster_url": "",
                                    "nexus_poster_url": "",
                                }
                                if art_ref:
                                    sig = junior._sign_media(art_ref, "plexart")
                                    entry["poster_url"] = f"/v1/junior/plex-art/{art_ref}?sig={sig}"
                                    entry["nexus_poster_url"] = f"/nexus-api/junior/plex-art/{art_ref}"
                                resolved.append(entry)

                        matched_tags: set[str] = set()

                        async def _fetch_json(path: str, params=None, size: int | None = None):
                            try:
                                hdrs = {"X-Plex-Container-Start": "0", "X-Plex-Container-Size": str(size)} if size else None
                                r = await client.get(path, params=params, headers=hdrs)
                                if r.status_code == 200:
                                    return r.json().get("MediaContainer") or {}
                            except Exception:
                                pass
                            return {}

                        # Query matching sections & all facet lists in parallel (fast < 1s!)
                        facet_tasks = []
                        facet_meta = []
                        lib_tasks = []
                        lib_names = []
                        for sec in sections:
                            skey = str(sec.get("key") or "")
                            sname = str(sec.get("title") or "")
                            if not skey:
                                continue
                            if any(t == sname.casefold() or t in sname.casefold() for t in tag_cf_list):
                                for t in tag_cf_list:
                                    if t == sname.casefold() or t in sname.casefold():
                                        matched_tags.add(t)
                                lib_tasks.append(_fetch_json(f"/library/sections/{skey}/all", size=48))
                                lib_names.append(sname)
                            else:
                                for facet in ("label", "collection", "genre", "contentRating"):
                                    facet_tasks.append(_fetch_json(f"/library/sections/{skey}/{facet}"))
                                    facet_meta.append((skey, sname, facet))

                        all_res = await asyncio.gather(*(lib_tasks + facet_tasks))
                        for idx, mc in enumerate(all_res[:len(lib_tasks)]):
                            _add_rows(mc.get("Metadata") or [], lib_names[idx])

                        item_tasks = []
                        item_libs = []
                        for idx, mc in enumerate(all_res[len(lib_tasks):]):
                            skey, sname, facet = facet_meta[idx]
                            for d in (mc.get("Directory") or []):
                                dtitle = str(d.get("title") or "").strip().casefold()
                                dkey = str(d.get("key") or "").strip()
                                if not dtitle or not dkey:
                                    continue
                                if any(t == dtitle or t in dtitle for t in tag_cf_list):
                                    for t in tag_cf_list:
                                        if t == dtitle or t in dtitle:
                                            matched_tags.add(t)
                                    item_tasks.append(_fetch_json(f"/library/sections/{skey}/all", params={facet: dkey}, size=48))
                                    item_libs.append(sname)

                        if item_tasks:
                            for idx, mc in enumerate(await asyncio.gather(*item_tasks)):
                                _add_rows(mc.get("Metadata") or [], item_libs[idx])

                        # Title search fallback in parallel for any unmatched tag
                        fallback_tasks = []
                        fallback_libs = []
                        for orig_tag in tags:
                            if orig_tag.casefold() in matched_tags:
                                continue
                            for sec in sections:
                                skey = str(sec.get("key") or "")
                                sname = str(sec.get("title") or "")
                                if skey:
                                    fallback_tasks.append(_fetch_json(f"/library/sections/{skey}/all", params={"title": orig_tag}, size=24))
                                    fallback_libs.append(sname)
                        if fallback_tasks:
                            for idx, mc in enumerate(await asyncio.gather(*fallback_tasks)):
                                _add_rows(mc.get("Metadata") or [], fallback_libs[idx])
            except Exception:
                fetched_ok = False
                resolved = []
            # Only cache successful non-empty lookups (or cache empty briefly for 10s)
            if fetched_ok:
                ttl = 60.0 if resolved else 10.0
                plex_tag_cache[cache_key] = (now_t + ttl, resolved[:120])

        merged = list(manual)
        have = {str(x.get("id")) for x in merged}
        for item in resolved:
            if str(item.get("id")) not in have:
                have.add(str(item.get("id")))
                merged.append(item)
        return merged[:120]

    app.state.junior_resolve_plex = resolve_all_approved_plex

    @app.get("/v1/junior/state", include_in_schema=False)
    async def junior_terminal_state(request: Request, force: int = 0):
        tid = await identity(request)
        payload = junior.terminal_payload(tid, terminal_name=_terminal_name(tid))
        payload["approved_plex"] = await resolve_all_approved_plex(force=bool(force))
        return JSONResponse(payload, headers={"Cache-Control": "no-store"})

    @app.post("/v1/junior/verify-pin", include_in_schema=False)
    async def junior_verify_pin(request: Request):
        await identity(request)
        body = await request.json()
        ok = junior.verify_pin(str(body.get("pin") or ""))
        return JSONResponse({"ok": ok}, status_code=200 if ok else 403, headers={"Cache-Control": "no-store"})

    @app.post("/v1/junior/routine/{rid}/toggle", include_in_schema=False)
    async def junior_toggle_routine(request: Request, rid: str):
        tid = await identity(request)
        junior.toggle_routine(rid)
        return JSONResponse(junior.terminal_payload(tid), headers={"Cache-Control": "no-store"})

    @app.post("/v1/junior/artwork", include_in_schema=False)
    async def junior_save_artwork(request: Request):
        tid = await identity(request)
        import base64
        body = await request.json()
        title = str(body.get("title") or "My Drawing").strip()[:100]
        raw_b64 = str(body.get("image_base64") or "")
        if "," in raw_b64:
            raw_b64 = raw_b64.split(",", 1)[1]
        try:
            png_bytes = base64.b64decode(raw_b64) if raw_b64 else b""
        except Exception:
            raise ApiError(422, "invalid_artwork", "Invalid drawing image data.") from None
        if not png_bytes or len(png_bytes) > MAX_COVER_BYTES:
            raise ApiError(413, "artwork_too_large", "Drawing must be under 8 MB.")
        art = await asyncio.to_thread(junior.save_artwork, title, png_bytes, tid)
        payload = junior.terminal_payload(tid, terminal_name=_terminal_name(tid))
        payload["approved_plex"] = await resolve_all_approved_plex()
        return JSONResponse({"ok": True, "artwork": art, "junior": payload}, headers={"Cache-Control": "no-store"})

    @app.get("/v1/junior/artwork/{art_id}", include_in_schema=False)
    async def terminal_junior_artwork(request: Request, art_id: str, sig: str = ""):
        if not junior.verify_media_sig(art_id, "artwork", sig):
            await identity(request)
        art = next((a for a in junior.list_artworks() if a["id"] == art_id), None)
        if not art:
            return Response(status_code=404)
        fpath = (junior.art_dir / art["filename"]).resolve()
        if not str(fpath).startswith(str(junior.art_dir.resolve())) or not fpath.is_file():
            return Response(status_code=404)
        head = fpath.read_bytes()[:4]
        mime = "image/jpeg" if head.startswith(b"\xff\xd8") else "image/png"
        return FileResponse(fpath, media_type=mime, headers={"Cache-Control": "private, max-age=300"})

    @app.post("/v1/junior/artwork/magic", include_in_schema=False)
    async def terminal_magic_artwork(request: Request):
        tid = await identity(request)
        import base64
        from .junior_magic_art import bring_drawing_to_life
        body = await request.json()
        title = str(body.get("title") or "My Drawing").strip()[:90] or "My Drawing"
        style = str(body.get("style") or "pixar").strip().lower()
        raw_b64 = str(body.get("png_base64") or "")
        if "," in raw_b64:
            raw_b64 = raw_b64.split(",", 1)[1]
        try:
            png_bytes = base64.b64decode(raw_b64) if raw_b64 else b""
        except Exception:
            raise ApiError(422, "invalid_artwork", "Invalid drawing image data.") from None
        if not png_bytes or len(png_bytes) > 6 * 1024 * 1024:
            raise ApiError(413, "artwork_too_large", "Drawing must be under 6 MB.")
        vault = getattr(app.state, "vault", None)
        try:
            magic_bytes, _mime = await bring_drawing_to_life(png_bytes, style=style, title=title, vault=vault)
        except ValueError as exc:
            raise ApiError(422, "magic_art_config", str(exc)) from None
        except Exception as exc:
            raise ApiError(502, "magic_art_failed", str(exc)) from None
        orig_art = await asyncio.to_thread(junior.save_artwork, title, png_bytes, tid)
        magic_art = await asyncio.to_thread(junior.save_artwork, f"✨ {title} (Magic!)", magic_bytes, tid)
        payload = junior.terminal_payload(tid, terminal_name=_terminal_name(tid))
        payload["approved_plex"] = await resolve_all_approved_plex()
        return JSONResponse({"ok": True, "original": orig_art, "magic": magic_art, "state": payload}, headers={"Cache-Control": "no-store"})

    @app.post("/v1/junior/artwork/{art_id}/delete", include_in_schema=False)
    @app.delete("/v1/junior/artwork/{art_id}", include_in_schema=False)
    async def terminal_delete_artwork(request: Request, art_id: str):
        tid = await identity(request)
        junior.delete_artwork(art_id)
        payload = junior.terminal_payload(tid, terminal_name=_terminal_name(tid))
        payload["approved_plex"] = await resolve_all_approved_plex()
        return JSONResponse(payload, headers={"Cache-Control": "no-store"})

    @app.get("/nexus-api/junior/artwork/{art_id}", include_in_schema=False)
    async def nexus_junior_artwork(request: Request, art_id: str):
        await require_admin(request)
        art = next((a for a in junior.list_artworks() if a["id"] == art_id), None)
        if not art:
            return Response(status_code=404)
        fpath = (junior.art_dir / art["filename"]).resolve()
        if not str(fpath).startswith(str(junior.art_dir.resolve())) or not fpath.is_file():
            return Response(status_code=404)
        return FileResponse(fpath, media_type="image/png", headers={"Cache-Control": "private, max-age=300"})

    @app.delete("/nexus-api/junior/artwork/{art_id}", include_in_schema=False)
    async def nexus_delete_artwork(request: Request, art_id: str):
        await require_admin(request)
        if not junior.delete_artwork(art_id):
            raise ApiError(404, "artwork_not_found", "Artwork not found.")
        push_kids_terminals()
        return JSONResponse({"ok": True}, headers={"Cache-Control": "no-store"})

    @app.post("/v1/junior/favorites/toggle", include_in_schema=False)
    async def junior_toggle_favorite(request: Request):
        tid = await identity(request)
        body = await request.json()
        item_id = str(body.get("id") or "").strip()[:80]
        title = str(body.get("title") or "").strip()[:120]
        kind = str(body.get("kind") or "story").strip()[:32]
        if not item_id or not title:
            raise ApiError(422, "invalid_favorite", "Favorite id and title are required.")
        prof = junior.get_profile(include_pin=True)
        favs = list(prof.get("my_stuff") or [])
        if any(f.get("id") == item_id for f in favs):
            favs = [f for f in favs if f.get("id") != item_id]
        else:
            favs.append({"id": item_id, "title": title, "kind": kind, "cover_url": str(body.get("cover_url") or "")[:200]})
        junior.save_profile({"my_stuff": favs[:40]})
        return JSONResponse(junior.terminal_payload(tid), headers={"Cache-Control": "no-store"})

    @app.api_route("/v1/junior/stories/{story_id}/audio", methods=["GET", "HEAD"], include_in_schema=False)
    async def terminal_story_audio(request: Request, story_id: str, sig: str = ""):
        if not junior.verify_media_sig(story_id, "audio", sig):
            tid = await identity(request)
        else:
            tid = None
        story = junior.get_story(story_id)
        if not story or not story["published"] or (tid and story["assigned_terminals"] and tid not in story["assigned_terminals"]):
            return Response(status_code=404)
        fpath = (junior.storage_dir / story["audio_file"]).resolve()
        if not str(fpath).startswith(str(junior.storage_dir.resolve())) or not fpath.is_file():
            return Response(status_code=404)
        return FileResponse(fpath, media_type=MEDIA_EXTS.get(fpath.suffix.lower(), "audio/mpeg"), headers={"Cache-Control": "private, no-store"})

    @app.get("/v1/junior/stories/{story_id}/cover", include_in_schema=False)
    async def terminal_story_cover(request: Request, story_id: str, sig: str = ""):
        if not junior.verify_media_sig(story_id, "cover", sig):
            await identity(request)
        story = junior.get_story(story_id)
        if not story or not story["cover_file"]:
            return Response(status_code=404)
        fpath = (junior.storage_dir / story["cover_file"]).resolve()
        if not str(fpath).startswith(str(junior.storage_dir.resolve())) or not fpath.is_file():
            return Response(status_code=404)
        return FileResponse(fpath, media_type=COVER_EXTS.get(fpath.suffix.lower(), "image/jpeg"), headers={"Cache-Control": "private, max-age=300"})

    calming_cache: dict[str, tuple[float, str, dict, str]] = {}
    calming_locks: dict[str, asyncio.Lock] = {}

    @app.api_route("/v1/junior/calming/{sound_id}/stream", methods=["GET", "HEAD"], include_in_schema=False)
    async def terminal_calming_stream(request: Request, sound_id: str, sig: str = ""):
        if not junior.verify_media_sig(sound_id, "calming", sig):
            await identity(request)
        item = CALMING_BY_ID.get(sound_id)
        if not item:
            return Response(status_code=404)
        import httpx

        async def _resolve(force: bool = False):
            now_t = time.time()
            cached = calming_cache.get(sound_id)
            if not force and cached and cached[0] > now_t:
                return cached[1], cached[2], cached[3]
            lock = calming_locks.setdefault(sound_id, asyncio.Lock())
            async with lock:
                cached = calming_cache.get(sound_id)
                if not force and cached and cached[0] > time.time():
                    return cached[1], cached[2], cached[3]
                stream_url, hdrs, mime = await asyncio.to_thread(_extract_calming_youtube_audio, item["video_id"])
                calming_cache[sound_id] = (time.time() + 3 * 3600, stream_url, hdrs, mime)
                return stream_url, hdrs, mime

        try:
            stream_url, up_headers, mime = await _resolve(False)
        except Exception:
            return Response(status_code=502)

        req_headers = dict(up_headers)
        if request.headers.get("range"):
            req_headers["Range"] = request.headers["range"]

        if request.method == "HEAD":
            try:
                async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as cli:
                    r = await cli.head(stream_url, headers=req_headers)
                    if r.status_code in (403, 410):
                        stream_url, up_headers, mime = await _resolve(True)
                        req_headers = dict(up_headers)
                        r = await cli.head(stream_url, headers=req_headers)
                out_h = {"Accept-Ranges": "bytes", "Cache-Control": "no-store"}
                if r.headers.get("content-length"):
                    out_h["Content-Length"] = r.headers["content-length"]
                return Response(status_code=200, media_type=mime, headers=out_h)
            except Exception:
                return Response(status_code=502)

        client = httpx.AsyncClient(timeout=httpx.Timeout(20.0, read=60.0), follow_redirects=True)
        try:
            upstream_cm = client.stream("GET", stream_url, headers=req_headers)
            upstream = await upstream_cm.__aenter__()
            if upstream.status_code in (403, 410):
                await upstream_cm.__aexit__(None, None, None)
                stream_url, up_headers, mime = await _resolve(True)
                req_headers = dict(up_headers)
                if request.headers.get("range"):
                    req_headers["Range"] = request.headers["range"]
                upstream_cm = client.stream("GET", stream_url, headers=req_headers)
                upstream = await upstream_cm.__aenter__()
        except Exception:
            await client.aclose()
            return Response(status_code=502)

        resp_headers = {"Accept-Ranges": "bytes", "Cache-Control": "no-store"}
        for h in ("content-length", "content-range"):
            if upstream.headers.get(h):
                resp_headers[h.title()] = upstream.headers[h]
        status_code = upstream.status_code if upstream.status_code in (200, 206) else 200

        async def _iter_chunks():
            try:
                async for chunk in upstream.aiter_bytes(chunk_size=65536):
                    yield chunk
            finally:
                try:
                    await upstream_cm.__aexit__(None, None, None)
                finally:
                    await client.aclose()

        return StreamingResponse(_iter_chunks(), status_code=status_code, media_type=mime, headers=resp_headers)

    # ---- NEXUS Admin Endpoints ----
    @app.get("/nexus-api/junior/overview", include_in_schema=False)
    async def nexus_junior_overview(request: Request):
        await require_admin(request)
        modes = junior.all_modes()
        fleet = []
        for key, (term, seen) in terminals.items():
            tid = str(key)
            fleet.append({
                "id": tid,
                "name": term.name,
                "profile": term.profile,
                "mode": junior.get_mode(tid),
                "mode_updated_at": (modes.get(tid) or {}).get("updated_at", ""),
                "seen": seen.isoformat(),
                "online": (datetime.now(timezone.utc) - seen).total_seconds() < 60,
            })
        from .junior_magic_art import magic_art_status
        vault = getattr(app.state, "vault", None)
        return JSONResponse({
            "terminals": fleet,
            "profile": junior.get_profile(include_pin=False),
            "forge": junior.forge(),
            "stories": junior.list_stories(),
            "approved_plex": junior.enriched_approved_plex(for_nexus=True),
            "artworks": junior.list_artworks(),
            "magic_art": magic_art_status(vault),
            "all_apps": ALL_KIDS_APPS,
        }, headers={"Cache-Control": "no-store"})

    @app.post("/nexus-api/junior/magic-art/key", include_in_schema=False)
    async def nexus_save_magic_art_key(request: Request):
        await require_admin(request)
        from .junior_magic_art import magic_art_status, save_gemini_key
        body = await request.json()
        key = str(body.get("api_key") or "").strip()
        vault = getattr(app.state, "vault", None)
        try:
            await asyncio.to_thread(save_gemini_key, vault, key)
        except ValueError as exc:
            raise ApiError(422, "invalid_key", str(exc)) from None
        except Exception as exc:
            raise ApiError(503, "vault_error", str(exc)) from None
        return JSONResponse({"ok": True, "magic_art": magic_art_status(vault)}, headers={"Cache-Control": "no-store"})

    @app.get("/v1/junior/plex-art/{reference:path}", include_in_schema=False)
    async def terminal_junior_plex_art(request: Request, reference: str, sig: str = ""):
        clean_ref = reference.lstrip("/")
        if not junior.verify_media_sig(clean_ref, "plexart", sig):
            await identity(request)
        from .plex import plex_artwork
        image = await plex_artwork(clean_ref)
        if not image:
            return Response(status_code=404)
        return Response(content=image[0], media_type=image[1], headers={"Cache-Control": "private, max-age=3600"})

    @app.get("/nexus-api/junior/plex-art/{reference:path}", include_in_schema=False)
    async def nexus_junior_plex_art(request: Request, reference: str):
        await require_admin(request)
        from .plex import plex_artwork
        image = await plex_artwork(reference.lstrip("/"))
        if not image:
            return Response(status_code=404)
        return Response(content=image[0], media_type=image[1], headers={"Cache-Control": "private, max-age=3600"})

    @app.get("/nexus-api/junior/plex-search", include_in_schema=False)
    async def nexus_junior_plex_search(request: Request, q: str = ""):
        await require_admin(request)
        from .plex import browse_plex, discover_plex, search_plex
        term = q.strip()
        raw_items = []
        status = "connected"
        try:
            if term:
                res = await search_plex(term, 0)
                status = res.get("status", "connected")
                raw_items = res.get("items") or []
            else:
                disc = await discover_plex()
                status = disc.get("status", "connected")
                for lib in (disc.get("libraries") or [])[:4]:
                    page = await browse_plex("library", str(lib.get("id") or ""), 0)
                    for it in (page.get("items") or [])[:12]:
                        it.setdefault("library", lib.get("name") or "")
                        raw_items.append(it)
        except Exception:
            status = "unavailable"
            raw_items = []

        approved_ids = {str(x.get("id")) for x in (junior.get_profile().get("approved_plex_items") or []) if isinstance(x, dict)}
        results = []
        seen = set()
        for it in raw_items:
            rid = str(it.get("id") or it.get("ratingKey") or "")
            if not rid or rid in seen:
                continue
            seen.add(rid)
            art_url = str(it.get("artwork_url") or "")
            art_ref = art_url.removeprefix("/v1/media/plex/artwork/").lstrip("/") if art_url else ""
            results.append({
                "id": rid,
                "title": str(it.get("title") or it.get("name") or "Untitled")[:140],
                "year": it.get("year") or "",
                "kind": str(it.get("kind") or it.get("type") or "movie"),
                "library": str(it.get("library") or it.get("section") or ""),
                "artwork_ref": art_ref,
                "nexus_poster_url": f"/nexus-api/junior/plex-art/{art_ref}" if art_ref else "",
                "approved": rid in approved_ids,
            })
        return JSONResponse({"status": status, "items": results[:40]}, headers={"Cache-Control": "no-store"})

    @app.post("/nexus-api/junior/approved-plex", include_in_schema=False)
    async def nexus_junior_approved_plex(request: Request):
        await require_admin(request)
        body = await request.json()
        action = str(body.get("action") or "add").strip().lower()
        item = body.get("item") if isinstance(body.get("item"), dict) else body
        rid = str(item.get("id") or "").strip()
        if not rid:
            raise ApiError(422, "invalid_plex_id", "Plex item id is required.")
        prof = junior.get_profile(include_pin=True)
        items = [x for x in (prof.get("approved_plex_items") or []) if isinstance(x, dict) and str(x.get("id")) != rid]
        if action != "remove":
            items.append({
                "id": rid,
                "title": str(item.get("title") or item.get("name") or "Plex Title")[:140],
                "year": item.get("year") or "",
                "kind": str(item.get("kind") or "movie"),
                "library": str(item.get("library") or ""),
                "artwork_ref": str(item.get("artwork_ref") or "").lstrip("/"),
            })
        junior.save_profile({
            "approved_plex_items": items[:120],
            "approved_plex_ids": [x["id"] for x in items[:120]],
        })
        plex_tag_cache.clear()
        push_kids_terminals()
        return JSONResponse({"ok": True, "approved_plex": junior.enriched_approved_plex(for_nexus=True)}, headers={"Cache-Control": "no-store"})

    @app.post("/nexus-api/junior/mode", include_in_schema=False)
    async def nexus_set_mode(request: Request):
        await require_admin(request)
        body = await request.json()
        tid = str(body.get("terminal_id") or "").strip()
        mode = str(body.get("mode") or "").strip().lower()
        if not tid or mode not in ("standard", "kids"):
            raise ApiError(422, "invalid_mode", "Valid terminal_id and mode ('standard' or 'kids') are required.")
        rec = junior.set_mode(tid, mode, updated_by="nexus")
        queue_mode_command(tid, mode)
        return JSONResponse({"ok": True, **rec}, headers={"Cache-Control": "no-store"})

    @app.post("/nexus-api/junior/profile", include_in_schema=False)
    async def nexus_save_profile(request: Request):
        await require_admin(request)
        body = await request.json()
        updated = junior.save_profile(body if isinstance(body, dict) else {})
        plex_tag_cache.clear()
        # Push updated JUNIOR config immediately to any terminals currently in Kids Mode
        push_kids_terminals()
        return JSONResponse({"ok": True, "profile": updated}, headers={"Cache-Control": "no-store"})

    @app.post("/nexus-api/junior/media/upload", include_in_schema=False)
    async def nexus_upload_media_stream(
        request: Request,
        title: str = "",
        description: str = "",
        filename: str = "media.mp3",
        media_type: str = "bedtime",
        published: str = "1",
    ):
        await require_admin(request)
        clean_title = str(title or "").strip()
        if not clean_title:
            raise ApiError(422, "invalid_title", "Media title is required.")
        ext = Path(str(filename or "media.mp3")).suffix.lower()
        if ext not in MEDIA_EXTS:
            raise ApiError(422, "invalid_media", "Supported formats: MP3, WAV, M4A, MP4, M4V, MOV, WEBM.")
        mtype = str(media_type or "bedtime").strip().lower()
        if mtype not in VALID_MEDIA_TYPES:
            mtype = "video" if ext in VIDEO_EXTS else "bedtime"
        pub = str(published or "1").strip().lower() not in ("0", "false", "no")

        sid = "story_" + uuid4().hex[:12]
        media_name = f"{sid}{ext}"
        dest = junior.storage_dir / media_name
        total = 0
        try:
            with dest.open("wb") as fh:
                async for chunk in request.stream():
                    if not chunk:
                        continue
                    total += len(chunk)
                    if total > MAX_MEDIA_STREAM_BYTES:
                        raise ApiError(413, "media_too_large", "Media file exceeds 2 GB limit.")
                    fh.write(chunk)
        except Exception:
            dest.unlink(missing_ok=True)
            raise
        if total == 0:
            dest.unlink(missing_ok=True)
            raise ApiError(422, "invalid_media", "Uploaded media file is empty.")

        story = await asyncio.to_thread(
            junior.create_story_from_staged,
            sid, clean_title, str(description or "").strip(), media_name, dest, pub, [], mtype,
        )
        push_kids_terminals()
        return JSONResponse({"ok": True, "story": story}, headers={"Cache-Control": "no-store"})

    @app.post("/nexus-api/junior/stories", include_in_schema=False)
    async def nexus_create_story(request: Request):
        await require_admin(request)
        import base64
        body = await request.json()
        title = str(body.get("title") or "").strip()
        if not title:
            raise ApiError(422, "invalid_title", "Media title is required.")
        description = str(body.get("description") or "").strip()
        published = bool(body.get("published", True))
        assigned = [str(x) for x in (body.get("assigned_terminals") or [])]
        audio_b64 = str(body.get("audio_base64") or "")
        audio_name = str(body.get("audio_filename") or "story.mp3")
        ext = Path(audio_name).suffix.lower()
        if ext not in MEDIA_EXTS:
            raise ApiError(422, "invalid_audio", "Media must be MP3, WAV, M4A, MP4, M4V, MOV, or WEBM.")
        mtype = str(body.get("media_type") or ("video" if ext in VIDEO_EXTS else "bedtime")).strip().lower()
        if mtype not in VALID_MEDIA_TYPES:
            mtype = "bedtime"
        try:
            audio_bytes = base64.b64decode(audio_b64) if audio_b64 else b""
        except Exception:
            raise ApiError(422, "invalid_audio", "Invalid media data.") from None
        if not audio_bytes or len(audio_bytes) > MAX_AUDIO_BYTES:
            raise ApiError(413, "audio_too_large", "Media file must be between 1 byte and 120 MB (use streaming upload for larger movies).")
        cover_bytes, cover_ext = None, ""
        cover_b64 = str(body.get("cover_base64") or "")
        if cover_b64:
            cover_ext = Path(str(body.get("cover_filename") or "cover.jpg")).suffix.lower()
            if cover_ext not in COVER_EXTS:
                raise ApiError(422, "invalid_cover", "Cover artwork must be JPG, PNG, or WEBP.")
            try:
                cover_bytes = base64.b64decode(cover_b64)
            except Exception:
                raise ApiError(422, "invalid_cover", "Invalid cover data.") from None
            if len(cover_bytes) > MAX_COVER_BYTES:
                raise ApiError(413, "cover_too_large", "Cover artwork exceeds 8 MB.")
        story = await asyncio.to_thread(
            junior.create_story,
            title, description, audio_bytes, ext, cover_bytes, cover_ext, published, assigned, mtype,
        )
        push_kids_terminals()
        return JSONResponse({"ok": True, "story": story}, headers={"Cache-Control": "no-store"})

    @app.post("/nexus-api/junior/stories/reorder", include_in_schema=False)
    async def nexus_reorder_stories(request: Request):
        await require_admin(request)
        body = await request.json()
        ids = body.get("ids") if isinstance(body, dict) else []
        stories = junior.reorder_stories([str(x) for x in (ids or [])])
        push_kids_terminals()
        return JSONResponse({"ok": True, "stories": stories}, headers={"Cache-Control": "no-store"})

    @app.post("/nexus-api/junior/stories/{story_id}", include_in_schema=False)
    async def nexus_update_story(request: Request, story_id: str):
        await require_admin(request)
        import base64
        body = await request.json()
        audio_bytes, audio_ext = None, ""
        if body.get("audio_base64"):
            audio_ext = Path(str(body.get("audio_filename") or "story.mp3")).suffix.lower()
            if audio_ext not in MEDIA_EXTS:
                raise ApiError(422, "invalid_audio", "Media must be MP3, WAV, M4A, MP4, M4V, MOV, or WEBM.")
            audio_bytes = base64.b64decode(str(body["audio_base64"]))
            if len(audio_bytes) > MAX_AUDIO_BYTES:
                raise ApiError(413, "audio_too_large", "Media file exceeds 120 MB.")
        cover_bytes, cover_ext = None, ""
        if body.get("cover_base64"):
            cover_ext = Path(str(body.get("cover_filename") or "cover.jpg")).suffix.lower()
            if cover_ext not in COVER_EXTS:
                raise ApiError(422, "invalid_cover", "Cover artwork must be JPG, PNG, or WEBP.")
            cover_bytes = base64.b64decode(str(body["cover_base64"]))
            if len(cover_bytes) > MAX_COVER_BYTES:
                raise ApiError(413, "cover_too_large", "Cover artwork exceeds 8 MB.")
        story = await asyncio.to_thread(
            junior.update_story, story_id,
            title=body.get("title"),
            description=body.get("description"),
            published=body.get("published"),
            assigned_terminals=body.get("assigned_terminals"),
            audio_bytes=audio_bytes, audio_ext=audio_ext,
            cover_bytes=cover_bytes, cover_ext=cover_ext,
            media_type=body.get("media_type"),
        )
        if not story:
            raise ApiError(404, "story_not_found", "Story not found.")
        push_kids_terminals()
        return JSONResponse({"ok": True, "story": story}, headers={"Cache-Control": "no-store"})

    @app.delete("/nexus-api/junior/stories/{story_id}", include_in_schema=False)
    async def nexus_delete_story(request: Request, story_id: str):
        await require_admin(request)
        if not junior.delete_story(story_id):
            raise ApiError(404, "story_not_found", "Story not found.")
        push_kids_terminals()
        return JSONResponse({"ok": True}, headers={"Cache-Control": "no-store"})

    @app.api_route("/nexus-api/junior/stories/{story_id}/audio", methods=["GET", "HEAD"], include_in_schema=False)
    async def nexus_story_audio(request: Request, story_id: str):
        await require_admin(request)
        story = junior.get_story(story_id)
        if not story:
            return Response(status_code=404)
        fpath = (junior.storage_dir / story["audio_file"]).resolve()
        if not str(fpath).startswith(str(junior.storage_dir.resolve())) or not fpath.is_file():
            return Response(status_code=404)
        return FileResponse(fpath, media_type=MEDIA_EXTS.get(fpath.suffix.lower(), "audio/mpeg"), headers={"Cache-Control": "private, no-store"})

    @app.get("/nexus-api/junior/stories/{story_id}/cover", include_in_schema=False)
    async def nexus_story_cover(request: Request, story_id: str):
        await require_admin(request)
        story = junior.get_story(story_id)
        if not story or not story["cover_file"]:
            return Response(status_code=404)
        fpath = (junior.storage_dir / story["cover_file"]).resolve()
        if not str(fpath).startswith(str(junior.storage_dir.resolve())) or not fpath.is_file():
            return Response(status_code=404)
        return FileResponse(fpath, media_type=COVER_EXTS.get(fpath.suffix.lower(), "image/jpeg"), headers={"Cache-Control": "private, max-age=300"})

    calming_cache: dict[str, tuple[float, str, dict, str]] = {}
    calming_locks: dict[str, asyncio.Lock] = {}

    @app.api_route("/v1/junior/calming/{sound_id}/stream", methods=["GET", "HEAD"], include_in_schema=False)
    async def terminal_calming_stream(request: Request, sound_id: str, sig: str = ""):
        if not junior.verify_media_sig(sound_id, "calming", sig):
            await identity(request)
        item = CALMING_BY_ID.get(sound_id)
        if not item:
            return Response(status_code=404)
        import httpx

        async def _resolve(force: bool = False):
            now_t = time.time()
            cached = calming_cache.get(sound_id)
            if not force and cached and cached[0] > now_t:
                return cached[1], cached[2], cached[3]
            lock = calming_locks.setdefault(sound_id, asyncio.Lock())
            async with lock:
                cached = calming_cache.get(sound_id)
                if not force and cached and cached[0] > time.time():
                    return cached[1], cached[2], cached[3]
                stream_url, hdrs, mime = await asyncio.to_thread(_extract_calming_youtube_audio, item["video_id"])
                calming_cache[sound_id] = (time.time() + 3 * 3600, stream_url, hdrs, mime)
                return stream_url, hdrs, mime

        try:
            stream_url, up_headers, mime = await _resolve(False)
        except Exception:
            return Response(status_code=502)

        req_headers = dict(up_headers)
        if request.headers.get("range"):
            req_headers["Range"] = request.headers["range"]

        if request.method == "HEAD":
            try:
                async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as cli:
                    r = await cli.head(stream_url, headers=req_headers)
                    if r.status_code in (403, 410):
                        stream_url, up_headers, mime = await _resolve(True)
                        req_headers = dict(up_headers)
                        r = await cli.head(stream_url, headers=req_headers)
                out_h = {"Accept-Ranges": "bytes", "Cache-Control": "no-store"}
                if r.headers.get("content-length"):
                    out_h["Content-Length"] = r.headers["content-length"]
                return Response(status_code=200, media_type=mime, headers=out_h)
            except Exception:
                return Response(status_code=502)

        client = httpx.AsyncClient(timeout=httpx.Timeout(20.0, read=60.0), follow_redirects=True)
        try:
            upstream_cm = client.stream("GET", stream_url, headers=req_headers)
            upstream = await upstream_cm.__aenter__()
            if upstream.status_code in (403, 410):
                await upstream_cm.__aexit__(None, None, None)
                stream_url, up_headers, mime = await _resolve(True)
                req_headers = dict(up_headers)
                if request.headers.get("range"):
                    req_headers["Range"] = request.headers["range"]
                upstream_cm = client.stream("GET", stream_url, headers=req_headers)
                upstream = await upstream_cm.__aenter__()
        except Exception:
            await client.aclose()
            return Response(status_code=502)

        resp_headers = {"Accept-Ranges": "bytes", "Cache-Control": "no-store"}
        for h in ("content-length", "content-range"):
            if upstream.headers.get(h):
                resp_headers[h.title()] = upstream.headers[h]
        status_code = upstream.status_code if upstream.status_code in (200, 206) else 200

        async def _iter_chunks():
            try:
                async for chunk in upstream.aiter_bytes(chunk_size=65536):
                    yield chunk
            finally:
                try:
                    await upstream_cm.__aexit__(None, None, None)
                finally:
                    await client.aclose()

        return StreamingResponse(_iter_chunks(), status_code=status_code, media_type=mime, headers=resp_headers)

    @app.get("/v1/junior/tts")
    async def junior_tts(request: Request, text: str = ""):
        await identity(request)
        return await kids_tts_response(text)

    from .junior_challenges import install_challenge_routes
    import ipaddress

    def _require_lan(request: Request):
        host = getattr(getattr(request, "client", None), "host", "") or ""
        try:
            ip = ipaddress.ip_address(host.split("%")[0])
            if ip.is_private or ip.is_loopback or ip.is_link_local:
                return
        except Exception:
            pass
        raise ApiError(403, "lan_only", "ASTRA-KIDS Web is only available on the local home network.")

    ch_store = install_challenge_routes(app, junior, identity, require_admin, _require_lan, ApiError, tz_name=tz_name)
    from .forge import install_forge
    install_forge(app, junior, ch_store, identity, require_admin, push_kids_terminals, ApiError)
    from .junior_messages import install_junior_message_routes
    install_junior_message_routes(app, junior, terminals, identity, _require_lan, ApiError)
    from .junior_universe import install_junior_universe_routes
    install_junior_universe_routes(app, junior, ch_store, terminals, identity, require_admin, _require_lan, ApiError)
    from .junior_explore import install_explore
    install_explore(app, junior, app.state.junior_universe, identity, require_admin, _require_lan, ApiError)

    return junior
