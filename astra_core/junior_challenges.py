"""PROJECT JUNIOR — ASTRA-KIDS Challenges Engine, Star Ledger, Achievements, Rewards & APIs."""
from __future__ import annotations

import base64
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import random
import re
import sqlite3
import time
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi import Request
from fastapi.responses import FileResponse, JSONResponse

from .junior_challenges_catalog import (
    ASTRA_SUGGESTION_TEMPLATES,
    CATEGORY_COLORS,
    CHALLENGE_CATEGORIES,
    INITIAL_ACHIEVEMENTS,
    INITIAL_REWARDS,
    PREDEFINED_CHALLENGES,
)

DEFAULT_CHALLENGE_CONFIG = {
    "daily_schedule_mode": "auto",  # auto | pinned
    "pinned_daily_id": "",
    "daily_override_date": "",
    "daily_override_id": "",
    "disabled_categories": [],
    "allow_astra_generated": True,
    "default_approval_required": False,
    "speak_dad_announcements": True,
    "reduced_motion": False,
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _day_key(tz_name: str = "America/Chicago") -> str:
    try:
        tz = ZoneInfo(tz_name)
    except Exception:
        tz = timezone.utc
    return datetime.now(tz).strftime("%Y-%m-%d")


def _child_key(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", str(name or "jensen").strip().lower()).strip("_")
    return slug or "jensen"


class ChallengesStore:
    """Centralized, child-profile-scoped persistence for ASTRA-KIDS Challenges."""

    def __init__(self, db_path: Path, junior_store, tz_name: str = "America/Chicago"):
        self.db_path = Path(db_path)
        self.junior = junior_store
        self.tz_name = tz_name
        self.artwork_dir = self.db_path.parent / "kids-art" / "challenges"
        self.artwork_dir.mkdir(parents=True, exist_ok=True)
        self._init_schema()
        self._seed_defaults()

    def _db(self) -> sqlite3.Connection:
        con = sqlite3.connect(self.db_path, timeout=15.0)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("PRAGMA foreign_keys=ON")
        return con

    def _init_schema(self) -> None:
        with self._db() as db:
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS junior_challenges (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    activity TEXT NOT NULL,
                    instructions TEXT NOT NULL,
                    steps_json TEXT NOT NULL DEFAULT '[]',
                    hints_json TEXT NOT NULL DEFAULT '[]',
                    category TEXT NOT NULL DEFAULT 'Adventure',
                    challenge_type TEXT NOT NULL DEFAULT 'quick',
                    icon TEXT NOT NULL DEFAULT 'star',
                    artwork_file TEXT NOT NULL DEFAULT '',
                    color1 TEXT NOT NULL DEFAULT '#3B82F6',
                    color2 TEXT NOT NULL DEFAULT '#1E3A8A',
                    stars INTEGER NOT NULL DEFAULT 10,
                    difficulty TEXT NOT NULL DEFAULT 'easy',
                    duration_min INTEGER NOT NULL DEFAULT 5,
                    timer_seconds INTEGER NOT NULL DEFAULT 0,
                    age_min INTEGER NOT NULL DEFAULT 4,
                    age_max INTEGER NOT NULL DEFAULT 8,
                    materials_json TEXT NOT NULL DEFAULT '[]',
                    supervision_required INTEGER NOT NULL DEFAULT 0,
                    with_dad INTEGER NOT NULL DEFAULT 0,
                    approval_required INTEGER NOT NULL DEFAULT 0,
                    repeatable INTEGER NOT NULL DEFAULT 1,
                    tags_json TEXT NOT NULL DEFAULT '[]',
                    assigned_child TEXT NOT NULL DEFAULT '',
                    announce_spoken INTEGER NOT NULL DEFAULT 1,
                    announced_at TEXT NOT NULL DEFAULT '',
                    published INTEGER NOT NULL DEFAULT 1,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    is_custom INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS junior_challenge_sessions (
                    id TEXT PRIMARY KEY,
                    child_key TEXT NOT NULL,
                    challenge_id TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'active',
                    step_index INTEGER NOT NULL DEFAULT 0,
                    elapsed_seconds INTEGER NOT NULL DEFAULT 0,
                    hint_index INTEGER NOT NULL DEFAULT 0,
                    stars_awarded INTEGER NOT NULL DEFAULT 0,
                    awarded_at TEXT NOT NULL DEFAULT '',
                    day_key TEXT NOT NULL,
                    note TEXT NOT NULL DEFAULT '',
                    started_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    completed_at TEXT NOT NULL DEFAULT '',
                    reviewed_by TEXT NOT NULL DEFAULT ''
                );
                CREATE INDEX IF NOT EXISTS idx_jcs_child_status ON junior_challenge_sessions(child_key, status);
                CREATE INDEX IF NOT EXISTS idx_jcs_child_ch_day ON junior_challenge_sessions(child_key, challenge_id, day_key);
                CREATE TABLE IF NOT EXISTS junior_star_ledger (
                    id TEXT PRIMARY KEY,
                    child_key TEXT NOT NULL,
                    delta INTEGER NOT NULL,
                    balance_after INTEGER NOT NULL,
                    reason TEXT NOT NULL,
                    source_type TEXT NOT NULL,
                    source_id TEXT NOT NULL DEFAULT '',
                    actor TEXT NOT NULL DEFAULT 'system',
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_jsl_child ON junior_star_ledger(child_key, created_at);
                CREATE TABLE IF NOT EXISTS junior_achievements (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    icon TEXT NOT NULL DEFAULT 'star',
                    color TEXT NOT NULL DEFAULT '#FACC15',
                    metric TEXT NOT NULL DEFAULT 'total',
                    target INTEGER NOT NULL DEFAULT 5,
                    bonus_stars INTEGER NOT NULL DEFAULT 0,
                    enabled INTEGER NOT NULL DEFAULT 1
                );
                CREATE TABLE IF NOT EXISTS junior_achievement_unlocks (
                    child_key TEXT NOT NULL,
                    achievement_id TEXT NOT NULL,
                    unlocked_at TEXT NOT NULL,
                    PRIMARY KEY (child_key, achievement_id)
                );
                CREATE TABLE IF NOT EXISTS junior_rewards (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    reward_type TEXT NOT NULL DEFAULT 'cosmetic',
                    slot TEXT NOT NULL DEFAULT 'orb',
                    icon TEXT NOT NULL DEFAULT 'star',
                    preview_json TEXT NOT NULL DEFAULT '{}',
                    cost_stars INTEGER NOT NULL DEFAULT 25,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS junior_reward_redemptions (
                    id TEXT PRIMARY KEY,
                    child_key TEXT NOT NULL,
                    reward_id TEXT NOT NULL,
                    reward_title TEXT NOT NULL,
                    reward_type TEXT NOT NULL,
                    slot TEXT NOT NULL,
                    cost_stars INTEGER NOT NULL,
                    status TEXT NOT NULL DEFAULT 'unlocked',
                    equipped INTEGER NOT NULL DEFAULT 0,
                    redeemed_at TEXT NOT NULL,
                    fulfilled_at TEXT NOT NULL DEFAULT '',
                    fulfilled_by TEXT NOT NULL DEFAULT ''
                );
                CREATE TABLE IF NOT EXISTS junior_challenge_config (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    payload_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )

    def _seed_defaults(self) -> None:
        now = _now_iso()
        with self._db() as db:
            if not db.execute("SELECT 1 FROM junior_challenge_config WHERE id = 1").fetchone():
                db.execute(
                    "INSERT INTO junior_challenge_config(id, payload_json, updated_at) VALUES(1, ?, ?)",
                    (json.dumps(DEFAULT_CHALLENGE_CONFIG), now),
                )
            existing_ids = {r["id"] for r in db.execute("SELECT id FROM junior_challenges").fetchall()}
            for ch in PREDEFINED_CHALLENGES:
                if ch["id"] in existing_ids:
                    continue
                db.execute(
                    """
                    INSERT INTO junior_challenges(
                        id, title, activity, instructions, steps_json, hints_json,
                        category, challenge_type, icon, artwork_file, color1, color2,
                        stars, difficulty, duration_min, timer_seconds, age_min, age_max,
                        materials_json, supervision_required, with_dad, approval_required,
                        repeatable, tags_json, assigned_child, announce_spoken, announced_at,
                        published, enabled, is_custom, created_at, updated_at
                    ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                    """,
                    (
                        ch["id"], ch["title"], ch["activity"], ch["instructions"],
                        json.dumps(ch["steps"]), json.dumps(ch["hints"]),
                        ch["category"], ch["challenge_type"], ch["icon"], "",
                        ch["color1"], ch["color2"], int(ch["stars"]), ch["difficulty"],
                        int(ch["duration_min"]), int(ch["timer_seconds"]),
                        int(ch["age_min"]), int(ch["age_max"]),
                        json.dumps(ch["materials"]),
                        1 if ch["supervision_required"] else 0,
                        1 if ch["with_dad"] else 0,
                        1 if ch["approval_required"] else 0,
                        1 if ch["repeatable"] else 0,
                        json.dumps(ch["tags"]), "", 0, "", 1, 1, 0, now, now,
                    ),
                )
            existing_ach = {r["id"] for r in db.execute("SELECT id FROM junior_achievements").fetchall()}
            for a in INITIAL_ACHIEVEMENTS:
                if a["id"] in existing_ach:
                    continue
                db.execute(
                    "INSERT INTO junior_achievements(id, title, description, icon, color, metric, target, bonus_stars, enabled) VALUES(?,?,?,?,?,?,?,?,1)",
                    (a["id"], a["title"], a["description"], a["icon"], a["color"], a["metric"], int(a["target"]), int(a["bonus_stars"])),
                )
            existing_rew = {r["id"] for r in db.execute("SELECT id FROM junior_rewards").fetchall()}
            for r in INITIAL_REWARDS:
                if r["id"] in existing_rew:
                    continue
                db.execute(
                    "INSERT INTO junior_rewards(id, title, description, reward_type, slot, icon, preview_json, cost_stars, enabled, created_at) VALUES(?,?,?,?,?,?,?,?,1,?)",
                    (r["id"], r["title"], r["description"], r["reward_type"], r["slot"], r["icon"],
                     json.dumps(r.get("preview") or {}), int(r["cost_stars"]), now),
                )

    def current_child_key(self) -> tuple[str, str]:
        prof = self.junior.get_profile() if self.junior else {"child_name": "Jensen"}
        child_name = str(prof.get("child_name") or "Jensen").strip() or "Jensen"
        return _child_key(child_name), child_name

    # ---- Config ----
    def get_config(self) -> dict:
        with self._db() as db:
            row = db.execute("SELECT payload_json FROM junior_challenge_config WHERE id = 1").fetchone()
        merged = dict(DEFAULT_CHALLENGE_CONFIG)
        if row:
            try:
                merged.update(json.loads(row["payload_json"]))
            except Exception:
                pass
        return merged

    def update_config(self, patch: dict) -> dict:
        cur = self.get_config()
        for key in DEFAULT_CHALLENGE_CONFIG:
            if key in patch:
                cur[key] = patch[key]
        cur["disabled_categories"] = [str(c) for c in (cur.get("disabled_categories") or []) if str(c).strip()]
        cur["allow_astra_generated"] = bool(cur.get("allow_astra_generated", True))
        cur["default_approval_required"] = bool(cur.get("default_approval_required", False))
        cur["speak_dad_announcements"] = bool(cur.get("speak_dad_announcements", True))
        cur["reduced_motion"] = bool(cur.get("reduced_motion", False))
        with self._db() as db:
            db.execute(
                "UPDATE junior_challenge_config SET payload_json = ?, updated_at = ? WHERE id = 1",
                (json.dumps(cur), _now_iso()),
            )
        return cur

    # ---- Challenge Serialization & CRUD ----
    def _row_to_challenge(self, row: sqlite3.Row) -> dict:
        d = dict(row)
        d["steps"] = json.loads(d.pop("steps_json") or "[]")
        d["hints"] = json.loads(d.pop("hints_json") or "[]")
        d["materials"] = json.loads(d.pop("materials_json") or "[]")
        d["tags"] = json.loads(d.pop("tags_json") or "[]")
        d["supervision_required"] = bool(d["supervision_required"])
        d["with_dad"] = bool(d["with_dad"])
        d["approval_required"] = bool(d["approval_required"])
        d["repeatable"] = bool(d["repeatable"])
        d["announce_spoken"] = bool(d["announce_spoken"])
        d["published"] = bool(d["published"])
        d["enabled"] = bool(d["enabled"])
        d["is_custom"] = bool(d["is_custom"])
        d["artwork_url"] = f"/v1/junior/challenges/artwork/{d['id']}" if d.get("artwork_file") else ""
        return d

    def list_challenges(self, include_unpublished: bool = False, include_disabled: bool = False) -> list[dict]:
        cfg = self.get_config()
        disabled_cats = set(cfg.get("disabled_categories") or [])
        with self._db() as db:
            rows = db.execute("SELECT * FROM junior_challenges ORDER BY is_custom DESC, CASE challenge_type WHEN 'dad' THEN 0 WHEN 'daily' THEN 1 WHEN 'epic' THEN 2 ELSE 3 END, title ASC").fetchall()
        out = []
        for r in rows:
            ch = self._row_to_challenge(r)
            if not include_unpublished and not ch["published"]:
                continue
            if not include_disabled:
                if not ch["enabled"]:
                    continue
                if ch["category"] in disabled_cats and ch["challenge_type"] != "dad":
                    continue
            out.append(ch)
        return out

    def get_challenge(self, challenge_id: str) -> dict | None:
        with self._db() as db:
            row = db.execute("SELECT * FROM junior_challenges WHERE id = ?", (str(challenge_id),)).fetchone()
        return self._row_to_challenge(row) if row else None

    def create_challenge(self, data: dict) -> dict:
        cid = "ch_" + uuid4().hex[:10]
        title = str(data.get("title") or "").strip()[:80]
        activity = str(data.get("activity") or "").strip()[:240]
        if not title or not activity:
            raise ValueError("Challenge title and activity are required.")
        category = str(data.get("category") or "Adventure").strip() or "Adventure"
        ctype = str(data.get("challenge_type") or "dad").strip().lower()
        if ctype not in ("daily", "quick", "epic", "dad"):
            ctype = "dad"
        c1, c2 = CATEGORY_COLORS.get(category, ("#3B82F6", "#1E3A8A"))
        color1 = str(data.get("color1") or c1).strip()
        color2 = str(data.get("color2") or c2).strip()
        materials = [str(m).strip() for m in (data.get("materials") or []) if str(m).strip()]
        steps = [str(s).strip() for s in (data.get("steps") or []) if str(s).strip()]
        if not steps:
            steps = [activity, "Tell Dad or ASTRA when you finish, then tap Complete Challenge!"]
        hints = [str(h).strip() for h in (data.get("hints") or []) if str(h).strip()]
        if not hints:
            hints = [f"Take your time and have fun with {title}!"]
        tags = [str(t).strip().lower() for t in (data.get("tags") or []) if str(t).strip()]
        with_dad = bool(data.get("with_dad", ctype == "dad"))
        if with_dad and "with_dad" not in tags:
            tags.append("with_dad")
        now = _now_iso()
        assigned_child = _child_key(data["assigned_child"]) if str(data.get("assigned_child") or "").strip() else ""
        with self._db() as db:
            db.execute(
                """
                INSERT INTO junior_challenges(
                    id, title, activity, instructions, steps_json, hints_json,
                    category, challenge_type, icon, artwork_file, color1, color2,
                    stars, difficulty, duration_min, timer_seconds, age_min, age_max,
                    materials_json, supervision_required, with_dad, approval_required,
                    repeatable, tags_json, assigned_child, announce_spoken, announced_at,
                    published, enabled, is_custom, created_at, updated_at
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    cid, title, activity,
                    str(data.get("instructions") or f"{activity} Have fun and stay safe!").strip()[:600],
                    json.dumps(steps), json.dumps(hints), category, ctype,
                    str(data.get("icon") or "star").strip(), "",
                    color1, color2,
                    max(1, min(500, int(data.get("stars", 20)))),
                    str(data.get("difficulty") or "easy").strip().lower(),
                    max(1, min(240, int(data.get("duration_min", 10)))),
                    max(0, min(3600, int(data.get("timer_seconds", 0)))),
                    max(3, min(14, int(data.get("age_min", 4)))),
                    max(4, min(16, int(data.get("age_max", 8)))),
                    json.dumps(materials),
                    1 if data.get("supervision_required") else 0,
                    1 if with_dad else 0,
                    1 if data.get("approval_required") else 0,
                    1 if data.get("repeatable", True) else 0,
                    json.dumps(tags),
                    assigned_child,
                    1 if data.get("announce_spoken", ctype == "dad") else 0,
                    "",
                    1 if data.get("published", True) else 0,
                    1 if data.get("enabled", True) else 0,
                    1, now, now,
                ),
            )
        return self.get_challenge(cid)

    def update_challenge(self, challenge_id: str, patch: dict) -> dict | None:
        cur = self.get_challenge(challenge_id)
        if not cur:
            return None
        fields = {}
        for k in ("title", "activity", "instructions", "category", "challenge_type", "icon", "color1", "color2", "difficulty"):
            if k in patch:
                fields[k] = str(patch[k]).strip()
        for k in ("stars", "duration_min", "timer_seconds", "age_min", "age_max"):
            if k in patch:
                fields[k] = max(0, int(patch[k]))
        for k in ("supervision_required", "with_dad", "approval_required", "repeatable", "announce_spoken", "published", "enabled"):
            if k in patch:
                fields[k] = 1 if patch[k] else 0
        if "materials" in patch:
            fields["materials_json"] = json.dumps([str(m).strip() for m in (patch["materials"] or []) if str(m).strip()])
        if "steps" in patch:
            fields["steps_json"] = json.dumps([str(s).strip() for s in (patch["steps"] or []) if str(s).strip()])
        if "hints" in patch:
            fields["hints_json"] = json.dumps([str(h).strip() for h in (patch["hints"] or []) if str(h).strip()])
        if "tags" in patch:
            fields["tags_json"] = json.dumps([str(t).strip().lower() for t in (patch["tags"] or []) if str(t).strip()])
        if "assigned_child" in patch:
            raw = str(patch["assigned_child"] or "").strip()
            fields["assigned_child"] = _child_key(raw) if raw else ""
        if not fields:
            return cur
        fields["updated_at"] = _now_iso()
        cols = ", ".join(f"{k} = ?" for k in fields)
        with self._db() as db:
            db.execute(f"UPDATE junior_challenges SET {cols} WHERE id = ?", (*fields.values(), challenge_id))
        return self.get_challenge(challenge_id)

    def duplicate_challenge(self, challenge_id: str) -> dict | None:
        orig = self.get_challenge(challenge_id)
        if not orig:
            return None
        copy = dict(orig)
        copy["title"] = f"{orig['title']} (Copy)"[:80]
        return self.create_challenge(copy)

    def delete_challenge(self, challenge_id: str) -> bool:
        cur = self.get_challenge(challenge_id)
        if not cur:
            return False
        if cur.get("artwork_file"):
            (self.artwork_dir / cur["artwork_file"]).unlink(missing_ok=True)
        with self._db() as db:
            db.execute("DELETE FROM junior_challenges WHERE id = ?", (challenge_id,))
        return True

    def save_challenge_artwork(self, challenge_id: str, img_bytes: bytes, ext: str = ".png") -> dict | None:
        cur = self.get_challenge(challenge_id)
        if not cur:
            return None
        ext = ext.lower() if ext.lower() in (".png", ".jpg", ".jpeg", ".webp") else ".png"
        fname = f"ch_{uuid4().hex[:12]}{ext}"
        (self.artwork_dir / fname).write_bytes(img_bytes)
        if cur.get("artwork_file"):
            (self.artwork_dir / cur["artwork_file"]).unlink(missing_ok=True)
        with self._db() as db:
            db.execute("UPDATE junior_challenges SET artwork_file = ?, updated_at = ? WHERE id = ?", (fname, _now_iso(), challenge_id))
        return self.get_challenge(challenge_id)

    # ---- Daily Featured Challenge ----
    def featured_daily(self, child_key: str) -> dict | None:
        cfg = self.get_config()
        today = _day_key(self.tz_name)
        all_enabled = self.list_challenges(include_unpublished=False, include_disabled=False)
        by_id = {c["id"]: c for c in all_enabled}
        if cfg.get("daily_override_date") == today and cfg.get("daily_override_id") in by_id:
            return by_id[cfg["daily_override_id"]]
        if cfg.get("daily_schedule_mode") == "pinned" and cfg.get("pinned_daily_id") in by_id:
            return by_id[cfg["pinned_daily_id"]]
        pool = [c for c in all_enabled if c["challenge_type"] in ("daily", "quick", "epic")]
        if not pool:
            pool = all_enabled
        if not pool:
            return None
        digest = int(hashlib.sha256(f"{today}:{child_key}".encode("utf-8")).hexdigest()[:8], 16)
        return pool[digest % len(pool)]

    # ---- Star Ledger (Deterministic Accounting) ----
    def star_balance(self, child_key: str) -> int:
        with self._db() as db:
            row = db.execute("SELECT COALESCE(SUM(delta), 0) AS bal FROM junior_star_ledger WHERE child_key = ?", (child_key,)).fetchone()
        return max(0, int(row["bal"] if row else 0))

    def _add_stars(self, db: sqlite3.Connection, child_key: str, delta: int, reason: str, source_type: str, source_id: str = "", actor: str = "system") -> int:
        row = db.execute("SELECT COALESCE(SUM(delta), 0) AS bal FROM junior_star_ledger WHERE child_key = ?", (child_key,)).fetchone()
        cur = int(row["bal"] if row else 0)
        new_bal = max(0, cur + int(delta))
        actual_delta = new_bal - cur
        db.execute(
            "INSERT INTO junior_star_ledger(id, child_key, delta, balance_after, reason, source_type, source_id, actor, created_at) VALUES(?,?,?,?,?,?,?,?,?)",
            ("star_" + uuid4().hex[:12], child_key, actual_delta, new_bal, reason[:180], source_type, source_id, actor, _now_iso()),
        )
        return new_bal

    def adjust_stars(self, child_key: str, delta: int, reason: str, actor: str = "admin") -> dict:
        if delta == 0:
            raise ValueError("Star adjustment cannot be zero.")
        with self._db() as db:
            bal = self._add_stars(db, child_key, int(delta), reason.strip() or "Admin adjustment", "admin", "", actor)
        return {"balance": bal, "delta": int(delta)}

    def star_history(self, child_key: str, limit: int = 40) -> list[dict]:
        with self._db() as db:
            rows = db.execute(
                "SELECT * FROM junior_star_ledger WHERE child_key = ? ORDER BY created_at DESC LIMIT ?",
                (child_key, limit),
            ).fetchall()
        return [dict(r) for r in rows]

    # ---- Interactive Challenge Sessions ----
    def _session_dict(self, row: sqlite3.Row) -> dict:
        d = dict(row)
        ch = self.get_challenge(d["challenge_id"])
        d["challenge"] = ch
        return d

    def get_active_session(self, child_key: str) -> dict | None:
        with self._db() as db:
            row = db.execute(
                "SELECT * FROM junior_challenge_sessions WHERE child_key = ? AND status IN ('active', 'paused') ORDER BY updated_at DESC LIMIT 1",
                (child_key,),
            ).fetchone()
        return self._session_dict(row) if row else None

    def start_challenge(self, child_key: str, challenge_id: str) -> dict:
        ch = self.get_challenge(challenge_id)
        if not ch or not ch["enabled"] or not ch["published"]:
            raise ValueError("That challenge is not currently available.")
        cfg = self.get_config()
        if ch["category"] in set(cfg.get("disabled_categories") or []) and ch["challenge_type"] != "dad":
            raise ValueError("That challenge category is disabled by a parent.")
        now = _now_iso()
        today = _day_key(self.tz_name)
        with self._db() as db:
            # If already active/paused on this exact challenge, resume it
            existing = db.execute(
                "SELECT * FROM junior_challenge_sessions WHERE child_key = ? AND challenge_id = ? AND status IN ('active', 'paused') ORDER BY updated_at DESC LIMIT 1",
                (child_key, challenge_id),
            ).fetchone()
            if existing:
                db.execute("UPDATE junior_challenge_sessions SET status = 'active', updated_at = ? WHERE id = ?", (now, existing["id"]))
                row = db.execute("SELECT * FROM junior_challenge_sessions WHERE id = ?", (existing["id"],)).fetchone()
                return self._session_dict(row)
            # Pause any other active session so child can switch smoothly without losing progress
            db.execute(
                "UPDATE junior_challenge_sessions SET status = 'paused', updated_at = ? WHERE child_key = ? AND status = 'active'",
                (now, child_key),
            )
            sid = "sess_" + uuid4().hex[:12]
            db.execute(
                """
                INSERT INTO junior_challenge_sessions(
                    id, child_key, challenge_id, status, step_index, elapsed_seconds,
                    hint_index, stars_awarded, awarded_at, day_key, note, started_at, updated_at, completed_at, reviewed_by
                ) VALUES(?,?,?,'active',0,0,0,0,'',?,'',?,?,'','')
                """,
                (sid, child_key, challenge_id, today, now, now),
            )
            row = db.execute("SELECT * FROM junior_challenge_sessions WHERE id = ?", (sid,)).fetchone()
        return self._session_dict(row)

    def update_session(self, child_key: str, session_id: str, action: str, step_index: int | None = None, elapsed_seconds: int | None = None) -> dict:
        now = _now_iso()
        with self._db() as db:
            row = db.execute("SELECT * FROM junior_challenge_sessions WHERE id = ? AND child_key = ?", (session_id, child_key)).fetchone()
            if not row:
                raise ValueError("Challenge session not found.")
            status = row["status"]
            if status in ("completed", "pending_approval", "abandoned"):
                return self._session_dict(row)
            new_status = status
            new_step = row["step_index"] if step_index is None else max(0, int(step_index))
            new_elapsed = row["elapsed_seconds"] if elapsed_seconds is None else max(0, int(elapsed_seconds))
            new_hint = row["hint_index"]
            if action == "pause":
                new_status = "paused"
            elif action == "resume":
                db.execute("UPDATE junior_challenge_sessions SET status = 'paused', updated_at = ? WHERE child_key = ? AND status = 'active' AND id != ?", (now, child_key, session_id))
                new_status = "active"
            elif action == "abandon":
                new_status = "abandoned"
            elif action == "hint":
                new_hint = int(row["hint_index"]) + 1
            elif action == "step" and step_index is None:
                new_step = int(row["step_index"]) + 1
            db.execute(
                "UPDATE junior_challenge_sessions SET status = ?, step_index = ?, elapsed_seconds = ?, hint_index = ?, updated_at = ? WHERE id = ?",
                (new_status, new_step, new_elapsed, new_hint, now, session_id),
            )
            updated = db.execute("SELECT * FROM junior_challenge_sessions WHERE id = ?", (session_id,)).fetchone()
        return self._session_dict(updated)

    def _eligible_for_stars(self, db: sqlite3.Connection, child_key: str, ch: dict, today: str, session_id: str) -> bool:
        # Strict single-award rule: never award twice for the same session, never twice on a non-repeatable challenge,
        # and at most once per day on repeatable challenges to prevent accidental double-tap farming.
        row = db.execute("SELECT stars_awarded FROM junior_challenge_sessions WHERE id = ?", (session_id,)).fetchone()
        if row and int(row["stars_awarded"]) > 0:
            return False
        if not ch["repeatable"]:
            prev = db.execute(
                "SELECT 1 FROM junior_challenge_sessions WHERE child_key = ? AND challenge_id = ? AND status = 'completed' AND stars_awarded > 0 AND id != ?",
                (child_key, ch["id"], session_id),
            ).fetchone()
            return prev is None
        prev_today = db.execute(
            "SELECT 1 FROM junior_challenge_sessions WHERE child_key = ? AND challenge_id = ? AND day_key = ? AND status = 'completed' AND stars_awarded > 0 AND id != ?",
            (child_key, ch["id"], today, session_id),
        ).fetchone()
        return prev_today is None

    @staticmethod
    def _universe_metric_counts(db: sqlite3.Connection, child_key: str) -> dict[str, int]:
        out = {
            "vehicle_creations": 0, "total_creations": 0,
            "galactic_discoveries": 0, "jurassic_discoveries": 0,
            "deep_sea_discoveries": 0, "extreme_terrain_discoveries": 0,
            "crystal_discoveries": 0, "explore_missions_completed": 0,
        }
        try:
            tables = {r["name"] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
            if "junior_creations" in tables:
                out["total_creations"] = int(db.execute("SELECT count(*) FROM junior_creations WHERE child_key=?", (child_key,)).fetchone()[0])
                out["vehicle_creations"] = int(db.execute("SELECT count(*) FROM junior_creations WHERE child_key=? AND kind IN ('supercar','monster_truck')", (child_key,)).fetchone()[0])
            if "junior_discoveries" in tables:
                for r in db.execute("SELECT world, count(*) AS cnt FROM junior_discoveries WHERE child_key=? GROUP BY world", (child_key,)).fetchall():
                    w = str(r["world"])
                    if w == "galactic": out["galactic_discoveries"] = int(r["cnt"])
                    elif w == "jurassic": out["jurassic_discoveries"] = int(r["cnt"])
                    elif w == "deep_sea": out["deep_sea_discoveries"] = int(r["cnt"])
                    elif w == "extreme_terrain": out["extreme_terrain_discoveries"] = int(r["cnt"])
                    elif w == "crystal_caverns": out["crystal_discoveries"] = int(r["cnt"])
            if "junior_explore_progress" in tables:
                mcount = 0
                for r in db.execute("SELECT completed_missions_json FROM junior_explore_progress WHERE child_key=?", (child_key,)).fetchall():
                    try:
                        mcount += len(json.loads(r["completed_missions_json"] or "[]"))
                    except Exception:
                        pass
                out["explore_missions_completed"] = mcount
        except Exception:
            pass
        return out

    def _evaluate_achievements(self, db: sqlite3.Connection, child_key: str) -> list[dict]:
        rows = db.execute(
            """
            SELECT s.id, c.category, c.tags_json, c.with_dad
            FROM junior_challenge_sessions s
            JOIN junior_challenges c ON c.id = s.challenge_id
            WHERE s.child_key = ? AND s.status = 'completed'
            """,
            (child_key,),
        ).fetchall()
        counts = {
            "total": len(rows), "building": 0, "science": 0, "vehicles": 0,
            "scavenger": 0, "kindness": 0, "physical": 0, "creativity": 0, "with_dad": 0,
        }
        for r in rows:
            tags = set(json.loads(r["tags_json"] or "[]"))
            cat = str(r["category"] or "")
            if "building" in tags or cat == "Building":
                counts["building"] += 1
            if "science" in tags or cat == "Science":
                counts["science"] += 1
            if "vehicles" in tags:
                counts["vehicles"] += 1
            if "scavenger" in tags:
                counts["scavenger"] += 1
            if "kindness" in tags or cat == "Kindness":
                counts["kindness"] += 1
            if "physical" in tags or cat == "Physical activity":
                counts["physical"] += 1
            if "creativity" in tags or cat == "Creativity":
                counts["creativity"] += 1
            if r["with_dad"] or "with_dad" in tags:
                counts["with_dad"] += 1
        counts.update(self._universe_metric_counts(db, child_key))

        unlocked_ids = {
            r["achievement_id"]
            for r in db.execute("SELECT achievement_id FROM junior_achievement_unlocks WHERE child_key = ?", (child_key,)).fetchall()
        }
        newly = []
        now = _now_iso()
        for a in db.execute("SELECT * FROM junior_achievements WHERE enabled = 1").fetchall():
            metric = a["metric"]
            progress = counts.get(metric, 0)
            if a["id"] not in unlocked_ids and progress >= int(a["target"]):
                db.execute(
                    "INSERT OR IGNORE INTO junior_achievement_unlocks(child_key, achievement_id, unlocked_at) VALUES(?,?,?)",
                    (child_key, a["id"], now),
                )
                if int(a["bonus_stars"]) > 0:
                    self._add_stars(db, child_key, int(a["bonus_stars"]), f"Achievement unlocked: {a['title']}", "achievement", a["id"], "system")
                newly.append(dict(a))
        return newly

    def complete_challenge(self, child_key: str, session_id: str | None = None, challenge_id: str | None = None, note: str = "") -> dict:
        cfg = self.get_config()
        now = _now_iso()
        today = _day_key(self.tz_name)
        with self._db() as db:
            row = None
            if session_id:
                row = db.execute("SELECT * FROM junior_challenge_sessions WHERE id = ? AND child_key = ?", (session_id, child_key)).fetchone()
            elif challenge_id:
                row = db.execute(
                    "SELECT * FROM junior_challenge_sessions WHERE child_key = ? AND challenge_id = ? AND status IN ('active', 'paused') ORDER BY updated_at DESC LIMIT 1",
                    (child_key, challenge_id),
                ).fetchone()
            if not row and challenge_id:
                # Start + immediately complete seamlessly if child tapped Complete directly
                ch_obj = self.get_challenge(challenge_id)
                if not ch_obj:
                    raise ValueError("Challenge not found.")
                sid = "sess_" + uuid4().hex[:12]
                db.execute(
                    "INSERT INTO junior_challenge_sessions(id, child_key, challenge_id, status, step_index, elapsed_seconds, hint_index, stars_awarded, awarded_at, day_key, note, started_at, updated_at, completed_at, reviewed_by) VALUES(?,?,?,'active',0,0,0,0,'',?,'',?,?,'','')",
                    (sid, child_key, challenge_id, today, now, now),
                )
                row = db.execute("SELECT * FROM junior_challenge_sessions WHERE id = ?", (sid,)).fetchone()
            if not row:
                raise ValueError("No active challenge to complete.")
            if row["status"] in ("completed", "pending_approval"):
                return {
                    "session": self._session_dict(row),
                    "stars_awarded": 0,
                    "pending_approval": row["status"] == "pending_approval",
                    "already_completed": True,
                    "new_achievements": [],
                    "star_balance": self.star_balance(child_key),
                }
            ch = self.get_challenge(row["challenge_id"])
            if not ch:
                raise ValueError("Challenge definition not found.")
            needs_approval = bool(ch["approval_required"] or cfg.get("default_approval_required"))
            if needs_approval:
                db.execute(
                    "UPDATE junior_challenge_sessions SET status = 'pending_approval', note = ?, updated_at = ?, completed_at = ? WHERE id = ?",
                    (str(note or "")[:240], now, now, row["id"]),
                )
                updated = db.execute("SELECT * FROM junior_challenge_sessions WHERE id = ?", (row["id"],)).fetchone()
                return {
                    "session": self._session_dict(updated),
                    "stars_awarded": 0,
                    "pending_approval": True,
                    "already_completed": False,
                    "new_achievements": [],
                    "star_balance": self.star_balance(child_key),
                }

            eligible = self._eligible_for_stars(db, child_key, ch, today, row["id"])
            awarded = int(ch["stars"]) if eligible else 0
            db.execute(
                "UPDATE junior_challenge_sessions SET status = 'completed', stars_awarded = ?, awarded_at = ?, note = ?, updated_at = ?, completed_at = ? WHERE id = ?",
                (awarded, now if awarded > 0 else "", str(note or "")[:240], now, now, row["id"]),
            )
            if awarded > 0:
                self._add_stars(db, child_key, awarded, f"Completed: {ch['title']}", "challenge", row["id"], "child")
            newly = self._evaluate_achievements(db, child_key)
            updated = db.execute("SELECT * FROM junior_challenge_sessions WHERE id = ?", (row["id"],)).fetchone()
            bal = self.star_balance(child_key)
        return {
            "session": self._session_dict(updated),
            "stars_awarded": awarded,
            "pending_approval": False,
            "already_completed": False,
            "new_achievements": newly,
            "star_balance": bal,
        }

    def review_submission(self, session_id: str, approve: bool, actor: str = "admin") -> dict:
        now = _now_iso()
        with self._db() as db:
            row = db.execute("SELECT * FROM junior_challenge_sessions WHERE id = ?", (session_id,)).fetchone()
            if not row:
                raise ValueError("Submission not found.")
            if row["status"] != "pending_approval":
                raise ValueError("Submission is not pending approval.")
            child_key = row["child_key"]
            ch = self.get_challenge(row["challenge_id"])
            if not approve:
                db.execute(
                    "UPDATE junior_challenge_sessions SET status = 'rejected', updated_at = ?, reviewed_by = ? WHERE id = ?",
                    (now, actor, session_id),
                )
                updated = db.execute("SELECT * FROM junior_challenge_sessions WHERE id = ?", (session_id,)).fetchone()
                return {"session": self._session_dict(updated), "stars_awarded": 0, "new_achievements": [], "star_balance": self.star_balance(child_key)}
            eligible = self._eligible_for_stars(db, child_key, ch, row["day_key"], session_id) if ch else False
            awarded = int(ch["stars"]) if (ch and eligible) else 0
            db.execute(
                "UPDATE junior_challenge_sessions SET status = 'completed', stars_awarded = ?, awarded_at = ?, updated_at = ?, reviewed_by = ? WHERE id = ?",
                (awarded, now if awarded > 0 else "", now, actor, session_id),
            )
            if awarded > 0 and ch:
                self._add_stars(db, child_key, awarded, f"Approved: {ch['title']}", "challenge", session_id, actor)
            newly = self._evaluate_achievements(db, child_key)
            updated = db.execute("SELECT * FROM junior_challenge_sessions WHERE id = ?", (session_id,)).fetchone()
        return {
            "session": self._session_dict(updated),
            "stars_awarded": awarded,
            "new_achievements": newly,
            "star_balance": self.star_balance(child_key),
        }

    # ---- Achievements Progress & Admin ----
    def list_achievements(self, child_key: str, include_disabled: bool = False) -> list[dict]:
        with self._db() as db:
            comp_rows = db.execute(
                """
                SELECT c.category, c.tags_json, c.with_dad
                FROM junior_challenge_sessions s
                JOIN junior_challenges c ON c.id = s.challenge_id
                WHERE s.child_key = ? AND s.status = 'completed'
                """,
                (child_key,),
            ).fetchall()
            counts = {
                "total": len(comp_rows), "building": 0, "science": 0, "vehicles": 0,
                "scavenger": 0, "kindness": 0, "physical": 0, "creativity": 0, "with_dad": 0,
            }
            for r in comp_rows:
                tags = set(json.loads(r["tags_json"] or "[]"))
                cat = str(r["category"] or "")
                if "building" in tags or cat == "Building":
                    counts["building"] += 1
                if "science" in tags or cat == "Science":
                    counts["science"] += 1
                if "vehicles" in tags:
                    counts["vehicles"] += 1
                if "scavenger" in tags:
                    counts["scavenger"] += 1
                if "kindness" in tags or cat == "Kindness":
                    counts["kindness"] += 1
                if "physical" in tags or cat == "Physical activity":
                    counts["physical"] += 1
                if "creativity" in tags or cat == "Creativity":
                    counts["creativity"] += 1
                if r["with_dad"] or "with_dad" in tags:
                    counts["with_dad"] += 1
            counts.update(self._universe_metric_counts(db, child_key))
            unlock_map = {
                r["achievement_id"]: r["unlocked_at"]
                for r in db.execute("SELECT achievement_id, unlocked_at FROM junior_achievement_unlocks WHERE child_key = ?", (child_key,)).fetchall()
            }
            q = "SELECT * FROM junior_achievements ORDER BY target ASC, title ASC" if include_disabled else "SELECT * FROM junior_achievements WHERE enabled = 1 ORDER BY target ASC, title ASC"
            achs = db.execute(q).fetchall()
        out = []
        for a in achs:
            d = dict(a)
            d["enabled"] = bool(d["enabled"])
            d["progress"] = min(int(d["target"]), counts.get(d["metric"], 0))
            d["unlocked"] = d["id"] in unlock_map
            d["unlocked_at"] = unlock_map.get(d["id"], "")
            out.append(d)
        return out

    def upsert_achievement(self, data: dict) -> dict:
        aid = str(data.get("id") or ("ach_" + uuid4().hex[:10])).strip()
        title = str(data.get("title") or "").strip()[:80]
        if not title:
            raise ValueError("Achievement title is required.")
        with self._db() as db:
            db.execute(
                """
                INSERT INTO junior_achievements(id, title, description, icon, color, metric, target, bonus_stars, enabled)
                VALUES(?,?,?,?,?,?,?,?,?)
                ON CONFLICT(id) DO UPDATE SET
                  title=excluded.title, description=excluded.description, icon=excluded.icon,
                  color=excluded.color, metric=excluded.metric, target=excluded.target,
                  bonus_stars=excluded.bonus_stars, enabled=excluded.enabled
                """,
                (
                    aid, title, str(data.get("description") or "").strip()[:200],
                    str(data.get("icon") or "star").strip(), str(data.get("color") or "#FACC15").strip(),
                    str(data.get("metric") or "total").strip(), max(1, int(data.get("target", 5))),
                    max(0, int(data.get("bonus_stars", 0))), 1 if data.get("enabled", True) else 0,
                ),
            )
            row = db.execute("SELECT * FROM junior_achievements WHERE id = ?", (aid,)).fetchone()
        return dict(row)

    # ---- Rewards, Cosmetic Equip & Real-World Fulfillment ----
    def list_rewards(self, child_key: str, include_disabled: bool = False) -> list[dict]:
        with self._db() as db:
            q = "SELECT * FROM junior_rewards ORDER BY reward_type ASC, slot ASC, cost_stars ASC" if include_disabled else "SELECT * FROM junior_rewards WHERE enabled = 1 ORDER BY reward_type ASC, slot ASC, cost_stars ASC"
            rewards = db.execute(q).fetchall()
            reds = db.execute("SELECT * FROM junior_reward_redemptions WHERE child_key = ? ORDER BY redeemed_at DESC", (child_key,)).fetchall()
        owned_cosmetics = {}
        pending_rw = {}
        fulfilled_rw = {}
        for rd in reds:
            if rd["reward_type"] == "cosmetic":
                owned_cosmetics[rd["reward_id"]] = dict(rd)
            elif rd["status"] == "pending_fulfillment":
                pending_rw[rd["reward_id"]] = pending_rw.get(rd["reward_id"], 0) + 1
            elif rd["status"] == "fulfilled":
                fulfilled_rw[rd["reward_id"]] = fulfilled_rw.get(rd["reward_id"], 0) + 1
        out = []
        for r in rewards:
            d = dict(r)
            d["preview"] = json.loads(d.pop("preview_json") or "{}")
            d["enabled"] = bool(d["enabled"])
            owned = owned_cosmetics.get(d["id"])
            d["owned"] = bool(owned)
            d["equipped"] = bool(owned and owned["equipped"])
            d["pending_count"] = pending_rw.get(d["id"], 0)
            d["fulfilled_count"] = fulfilled_rw.get(d["id"], 0)
            out.append(d)
        return out

    def equipped_cosmetics(self, child_key: str) -> dict:
        with self._db() as db:
            rows = db.execute(
                """
                SELECT rr.slot, r.id, r.title, r.icon, r.preview_json
                FROM junior_reward_redemptions rr
                JOIN junior_rewards r ON r.id = rr.reward_id
                WHERE rr.child_key = ? AND rr.reward_type = 'cosmetic' AND rr.equipped = 1
                """,
                (child_key,),
            ).fetchall()
        eq = {}
        for r in rows:
            eq[r["slot"]] = {
                "id": r["id"], "title": r["title"], "icon": r["icon"],
                "preview": json.loads(r["preview_json"] or "{}"),
            }
        return eq

    def redeem_reward(self, child_key: str, reward_id: str) -> dict:
        now = _now_iso()
        with self._db() as db:
            r = db.execute("SELECT * FROM junior_rewards WHERE id = ? AND enabled = 1", (reward_id,)).fetchone()
            if not r:
                raise ValueError("Reward is not available.")
            cost = int(r["cost_stars"])
            if r["reward_type"] == "cosmetic":
                already = db.execute(
                    "SELECT 1 FROM junior_reward_redemptions WHERE child_key = ? AND reward_id = ?",
                    (child_key, reward_id),
                ).fetchone()
                if already:
                    raise ValueError("You already unlocked this reward!")
            bal = self.star_balance(child_key)
            if bal < cost:
                raise ValueError(f"You need {cost - bal} more stars to unlock {r['title']}.")
            rid = "red_" + uuid4().hex[:12]
            status = "unlocked" if r["reward_type"] == "cosmetic" else "pending_fulfillment"
            equipped = 1 if r["reward_type"] == "cosmetic" else 0
            if equipped:
                db.execute(
                    "UPDATE junior_reward_redemptions SET equipped = 0 WHERE child_key = ? AND slot = ?",
                    (child_key, r["slot"]),
                )
            db.execute(
                "INSERT INTO junior_reward_redemptions(id, child_key, reward_id, reward_title, reward_type, slot, cost_stars, status, equipped, redeemed_at, fulfilled_at, fulfilled_by) VALUES(?,?,?,?,?,?,?,?,?,?,'','')",
                (rid, child_key, r["id"], r["title"], r["reward_type"], r["slot"], cost, status, equipped, now),
            )
            new_bal = self._add_stars(db, child_key, -cost, f"Unlocked reward: {r['title']}", "reward", rid, "child")
        return {
            "redemption_id": rid,
            "reward_title": r["title"],
            "reward_type": r["reward_type"],
            "slot": r["slot"],
            "status": status,
            "star_balance": new_bal,
        }

    def equip_reward(self, child_key: str, reward_id: str, equip: bool = True) -> dict:
        with self._db() as db:
            row = db.execute(
                "SELECT * FROM junior_reward_redemptions WHERE child_key = ? AND reward_id = ? AND reward_type = 'cosmetic'",
                (child_key, reward_id),
            ).fetchone()
            if not row:
                raise ValueError("Unlock this cosmetic first.")
            db.execute("UPDATE junior_reward_redemptions SET equipped = 0 WHERE child_key = ? AND slot = ?", (child_key, row["slot"]))
            if equip:
                db.execute("UPDATE junior_reward_redemptions SET equipped = 1 WHERE id = ?", (row["id"],))
        return {"equipped": self.equipped_cosmetics(child_key)}

    def upsert_reward(self, data: dict) -> dict:
        rid = str(data.get("id") or ("rew_" + uuid4().hex[:10])).strip()
        title = str(data.get("title") or "").strip()[:80]
        if not title:
            raise ValueError("Reward title is required.")
        rtype = str(data.get("reward_type") or "real_world").strip()
        if rtype not in ("cosmetic", "real_world"):
            rtype = "real_world"
        slot = "real_world" if rtype == "real_world" else str(data.get("slot") or "accessory").strip()
        preview = data.get("preview") if isinstance(data.get("preview"), dict) else {}
        now = _now_iso()
        with self._db() as db:
            db.execute(
                """
                INSERT INTO junior_rewards(id, title, description, reward_type, slot, icon, preview_json, cost_stars, enabled, created_at)
                VALUES(?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(id) DO UPDATE SET
                  title=excluded.title, description=excluded.description, reward_type=excluded.reward_type,
                  slot=excluded.slot, icon=excluded.icon, preview_json=excluded.preview_json,
                  cost_stars=excluded.cost_stars, enabled=excluded.enabled
                """,
                (rid, title, str(data.get("description") or "").strip()[:220], rtype, slot,
                 str(data.get("icon") or "star").strip(), json.dumps(preview),
                 max(1, int(data.get("cost_stars", 30))), 1 if data.get("enabled", True) else 0, now),
            )
            row = db.execute("SELECT * FROM junior_rewards WHERE id = ?", (rid,)).fetchone()
        d = dict(row)
        d["preview"] = json.loads(d.pop("preview_json") or "{}")
        d["enabled"] = bool(d["enabled"])
        return d

    def delete_reward(self, reward_id: str) -> bool:
        with self._db() as db:
            cur = db.execute("DELETE FROM junior_rewards WHERE id = ?", (reward_id,))
        return cur.rowcount > 0

    def fulfill_redemption(self, redemption_id: str, actor: str = "admin") -> dict:
        now = _now_iso()
        with self._db() as db:
            row = db.execute("SELECT * FROM junior_reward_redemptions WHERE id = ?", (redemption_id,)).fetchone()
            if not row:
                raise ValueError("Redemption not found.")
            db.execute(
                "UPDATE junior_reward_redemptions SET status = 'fulfilled', fulfilled_at = ?, fulfilled_by = ? WHERE id = ?",
                (now, actor, redemption_id),
            )
            updated = db.execute("SELECT * FROM junior_reward_redemptions WHERE id = ?", (redemption_id,)).fetchone()
        return dict(updated)

    # ---- Controlled ASTRA-Generated Challenge Suggestion ----
    def suggest_astra_challenge(self, child_key: str, category_hint: str = "") -> dict:
        cfg = self.get_config()
        if not cfg.get("allow_astra_generated", True):
            raise ValueError("ASTRA-generated challenges are currently disabled by a parent.")
        disabled = set(cfg.get("disabled_categories") or [])
        pool = [t for t in ASTRA_SUGGESTION_TEMPLATES if t["category"] not in disabled]
        if category_hint:
            hint_l = category_hint.strip().lower()
            matched = [t for t in pool if hint_l in t["category"].lower() or hint_l in t["title"].lower() or any(hint_l in tg for tg in t.get("tags", []))]
            if matched:
                pool = matched
        if not pool:
            # Fall back to enabled predefined challenges
            enabled = self.list_challenges()
            if not enabled:
                raise ValueError("No enabled challenges are available right now.")
            return random.choice(enabled)
        tpl = random.choice(pool)
        return self.create_challenge({
            **tpl,
            "challenge_type": "quick",
            "assigned_child": child_key,
            "announce_spoken": False,
        })

    # ---- Dad Spoken Announcement Helper ----
    def pending_dad_announcement(self, child_key: str, mark_seen: bool = False) -> dict | None:
        cfg = self.get_config()
        if not cfg.get("speak_dad_announcements", True):
            return None
        with self._db() as db:
            row = db.execute(
                """
                SELECT * FROM junior_challenges
                WHERE challenge_type = 'dad' AND enabled = 1 AND published = 1
                  AND announce_spoken = 1 AND announced_at = ''
                  AND (assigned_child = '' OR assigned_child = ?)
                ORDER BY created_at DESC LIMIT 1
                """,
                (child_key,),
            ).fetchone()
            if not row:
                return None
            if mark_seen:
                db.execute("UPDATE junior_challenges SET announced_at = ? WHERE id = ?", (_now_iso(), row["id"]))
        return self._row_to_challenge(row)

    # ---- Full Payloads for Child Devices & NEXUS Admin ----
    def child_payload(self, mark_dad_announced: bool = False) -> dict:
        child_key, child_name = self.current_child_key()
        cfg = self.get_config()
        all_ch = self.list_challenges(include_unpublished=False, include_disabled=False)
        visible_ch = [c for c in all_ch if not c["assigned_child"] or c["assigned_child"] == child_key]
        dad_ch = [c for c in visible_ch if c["challenge_type"] == "dad"]
        daily = self.featured_daily(child_key)
        today = _day_key(self.tz_name)
        with self._db() as db:
            sess_rows = db.execute(
                "SELECT * FROM junior_challenge_sessions WHERE child_key = ? ORDER BY updated_at DESC LIMIT 60",
                (child_key,),
            ).fetchall()
        sessions = [self._session_dict(r) for r in sess_rows]
        active = next((s for s in sessions if s["status"] == "active"), None) or next((s for s in sessions if s["status"] == "paused"), None)
        pending = [s for s in sessions if s["status"] == "pending_approval"]
        completed = [s for s in sessions if s["status"] == "completed"]
        completed_today_ids = list({s["challenge_id"] for s in completed if s["day_key"] == today})
        dad_announce = self.pending_dad_announcement(child_key, mark_seen=mark_dad_announced)
        enabled_categories = [c for c in CHALLENGE_CATEGORIES if c not in set(cfg.get("disabled_categories") or [])]

        return {
            "child_key": child_key,
            "child_name": child_name,
            "star_balance": self.star_balance(child_key),
            "featured_daily": daily,
            "dad_challenges": dad_ch,
            "dad_announcement": dad_announce,
            "challenges": visible_ch,
            "categories": enabled_categories,
            "active_session": active,
            "pending_approvals": pending,
            "completed_sessions": completed[:25],
            "completed_today_ids": completed_today_ids,
            "achievements": self.list_achievements(child_key),
            "rewards": self.list_rewards(child_key),
            "equipped": self.equipped_cosmetics(child_key),
            "star_history": self.star_history(child_key, limit=20),
            "config": {
                "allow_astra_generated": bool(cfg.get("allow_astra_generated", True)),
                "reduced_motion": bool(cfg.get("reduced_motion", False)),
            },
        }

    def admin_overview(self) -> dict:
        child_key, child_name = self.current_child_key()
        cfg = self.get_config()
        all_ch = self.list_challenges(include_unpublished=True, include_disabled=True)
        with self._db() as db:
            sess_rows = db.execute("SELECT * FROM junior_challenge_sessions ORDER BY updated_at DESC LIMIT 100").fetchall()
            red_rows = db.execute("SELECT * FROM junior_reward_redemptions ORDER BY redeemed_at DESC LIMIT 80").fetchall()
        sessions = [self._session_dict(r) for r in sess_rows]
        pending_approvals = [s for s in sessions if s["status"] == "pending_approval"]
        active_sessions = [s for s in sessions if s["status"] in ("active", "paused")]
        completed_sessions = [s for s in sessions if s["status"] == "completed"]
        redemptions = [dict(r) for r in red_rows]
        pending_fulfillments = [r for r in redemptions if r["reward_type"] == "real_world" and r["status"] == "pending_fulfillment"]
        return {
            "child_key": child_key,
            "child_name": child_name,
            "star_balance": self.star_balance(child_key),
            "featured_daily": self.featured_daily(child_key),
            "config": cfg,
            "all_categories": CHALLENGE_CATEGORIES,
            "challenges": all_ch,
            "pending_approvals": pending_approvals,
            "active_sessions": active_sessions,
            "completed_sessions": completed_sessions[:40],
            "achievements": self.list_achievements(child_key, include_disabled=True),
            "rewards": self.list_rewards(child_key, include_disabled=True),
            "redemptions": redemptions,
            "pending_fulfillments": pending_fulfillments,
            "star_history": self.star_history(child_key, limit=40),
            "summary": {
                "total_challenges": len(all_ch),
                "enabled_challenges": sum(1 for c in all_ch if c["enabled"] and c["published"]),
                "dad_challenges": sum(1 for c in all_ch if c["challenge_type"] == "dad" and c["enabled"]),
                "completed_count": len(completed_sessions),
                "pending_approvals_count": len(pending_approvals),
                "pending_fulfillments_count": len(pending_fulfillments),
            },
        }

    # ---- Deterministic Voice Command Handler ----
    def handle_voice_command(self, text: str) -> dict | None:
        raw = str(text or "").strip()
        if not raw:
            return None
        low = raw.lower()
        child_key, child_name = self.current_child_key()

        # 1. "How many stars do I have?"
        if re.search(r"\bhow many stars\b|\bmy star(?:s|\s+balance|\s+count)\b", low):
            bal = self.star_balance(child_key)
            return {
                "handled": True,
                "response": f"You have {bal} {'star' if bal == 1 else 'stars'}, {child_name}! Awesome job!",
                "action": {"type": "open_challenges", "tab": "rewards"},
            }

        # 2. "What achievements have I unlocked?"
        if re.search(r"\b(?:what|which|my)\s+achievements?\b|\bmy badges?\b", low):
            achs = self.list_achievements(child_key)
            unlocked = [a["title"] for a in achs if a["unlocked"]]
            if unlocked:
                msg = f"You have unlocked {len(unlocked)} achievements: {', '.join(unlocked)}!"
            else:
                nxt = max(achs, key=lambda a: a["progress"] / max(1, a["target"])) if achs else None
                msg = (
                    f"You haven't unlocked a badge yet, {child_name}, and you're closest to {nxt['title']} ({nxt['progress']} of {nxt['target']})!"
                    if nxt else "Complete challenges to unlock your first shiny badge!"
                )
            return {"handled": True, "response": msg, "action": {"type": "open_challenges", "tab": "achievements"}}

        # 3. "What challenges did Dad give me?"
        if re.search(r"\b(?:challenges?\s+(?:did|from)\s+dad|dad(?:'s)?\s+challenges?|(?:what|any|show).*\bdad\b.*challenges?)\b", low):
            dad = [c for c in self.list_challenges() if c["challenge_type"] == "dad" and (not c["assigned_child"] or c["assigned_child"] == child_key)]
            if dad:
                titles = ", ".join(c["title"] for c in dad[:4])
                return {
                    "handled": True,
                    "response": f"Dad gave you {len(dad)} special {'challenge' if len(dad) == 1 else 'challenges'}: {titles}!",
                    "action": {"type": "open_challenges", "challenge_id": dad[0]["id"]},
                }
            return {
                "handled": True,
                "response": f"Dad hasn't assigned a custom challenge yet today, {child_name}, but you have lots of awesome adventures ready!",
                "action": {"type": "open_challenges"},
            }

        # 4. "What's my challenge today?"
        if re.search(r"\b(?:what(?:'s| is)|show|tell me)\s+(?:my|today(?:'s)?)\s+(?:daily\s+)?challenge\b", low):
            daily = self.featured_daily(child_key)
            if not daily:
                return {"handled": True, "response": "No challenges are enabled right now."}
            sup = " Ask Dad to help you with this one!" if daily["supervision_required"] else ""
            return {
                "handled": True,
                "response": f"Today's featured challenge is {daily['title']}! {daily['activity']} It is worth {daily['stars']} stars.{sup}",
                "action": {"type": "open_challenges", "challenge_id": daily["id"]},
            }

        # 5. "Give me a hint"
        if re.search(r"\bgive me a hint\b|\bneed a hint\b|\bgive me a clue\b|\bnext clue\b", low):
            active = self.get_active_session(child_key)
            if active and active.get("challenge"):
                ch = active["challenge"]
                hints = ch.get("hints") or [ch["instructions"]]
                idx = int(active.get("hint_index", 0)) % len(hints)
                self.update_session(child_key, active["id"], "hint")
                return {
                    "handled": True,
                    "response": f"Here is a hint for {ch['title']}: {hints[idx]}",
                    "action": {"type": "open_challenges", "challenge_id": ch["id"]},
                }
            return {"handled": True, "response": "Start a challenge first, and then ask me for a hint anytime!"}

        # 6. "Read me the instructions"
        if re.search(r"\bread (?:me )?(?:the )?instructions?\b|\bhow do i do (?:this|my) challenge\b", low):
            active = self.get_active_session(child_key)
            ch = active["challenge"] if (active and active.get("challenge")) else self.featured_daily(child_key)
            if not ch:
                return {"handled": True, "response": "Pick a challenge on the adventure board and I will read it right to you!"}
            mats = f" You will need: {', '.join(ch['materials'])}." if ch.get("materials") else ""
            sup = " Remember, this one needs Dad or a grown-up with you!" if ch["supervision_required"] else ""
            return {
                "handled": True,
                "response": f"{ch['title']}. {ch['instructions']}{mats}{sup}",
                "action": {"type": "open_challenges", "challenge_id": ch["id"]},
            }

        # 7. "I finished my challenge" (deterministic — respects parental approval & single-award!)
        if re.search(r"\b(?:i\s+)?(?:finished|completed|done with)\s+(?:my\s+)?challenge\b", low):
            active = self.get_active_session(child_key)
            if not active or not active.get("challenge"):
                return {"handled": True, "response": "You don't have an active challenge started yet. Open Challenges to pick one!"}
            res = self.complete_challenge(child_key, session_id=active["id"])
            ch = active["challenge"]
            if res["pending_approval"]:
                msg = f"Way to go on {ch['title']}, {child_name}! I sent it to Dad to approve so you can collect your {ch['stars']} stars!"
            elif res["stars_awarded"] > 0:
                msg = f"Woohoo! You finished {ch['title']} and earned {res['stars_awarded']} stars! You now have {res['star_balance']} stars!"
            else:
                msg = f"Awesome job doing {ch['title']} again, {child_name}! You already earned its stars today."
            return {"handled": True, "response": msg, "action": {"type": "challenge_completed", "result": res}}

        # 8. "Give me a mystery mission"
        if re.search(r"\bmystery mission\b|\bsurprise challenge\b|\brandom challenge\b", low):
            enabled = self.list_challenges()
            if not enabled:
                return {"handled": True, "response": "No challenges are enabled right now."}
            pick = random.choice(enabled)
            sup = " Remember to do this one with Dad!" if pick["supervision_required"] else ""
            return {
                "handled": True,
                "response": f"Mystery Mission unlocked: {pick['title']}! {pick['activity']} Worth {pick['stars']} stars.{sup}",
                "action": {"type": "open_challenges", "challenge_id": pick["id"]},
            }

        # 9. "Give me a <topic> challenge" (e.g. "Give me a monster truck challenge")
        m_topic = re.search(r"\bgive me (?:a|an|another)\s+([a-z0-9\s-]{2,28}?)\s+challenge\b", low)
        if m_topic:
            topic = m_topic.group(1).strip()
            enabled = self.list_challenges()
            matches = [
                c for c in enabled
                if topic in c["title"].lower()
                or topic in c["activity"].lower()
                or topic in c["category"].lower()
                or any(topic in t for t in c.get("tags", []))
            ]
            if not matches and ("truck" in topic or "car" in topic or "lambo" in topic):
                matches = [c for c in enabled if "vehicles" in c.get("tags", [])]
            if not matches and ("dino" in topic or "space" in topic or "planet" in topic):
                matches = [c for c in enabled if "science" in c.get("tags", [])]
            if matches:
                pick = random.choice(matches)
                sup = " Ask Dad to supervise this one!" if pick["supervision_required"] else ""
                return {
                    "handled": True,
                    "response": f"Here is an awesome {topic} challenge: {pick['title']}! {pick['activity']} Worth {pick['stars']} stars.{sup}",
                    "action": {"type": "open_challenges", "challenge_id": pick["id"]},
                }
            # Controlled template suggestion if enabled
            cfg = self.get_config()
            if cfg.get("allow_astra_generated", True):
                pick = self.suggest_astra_challenge(child_key, topic)
                return {
                    "handled": True,
                    "response": f"I made a special challenge for you: {pick['title']}! {pick['activity']} Worth {pick['stars']} stars.",
                    "action": {"type": "open_challenges", "challenge_id": pick["id"]},
                }
            return {"handled": True, "response": f"I couldn't find an enabled {topic} challenge right now, {child_name}."}

        return None


def install_challenge_routes(app, junior_store, identity, require_admin, require_lan, ApiError, tz_name: str = "America/Chicago") -> ChallengesStore:
    """Mounts terminal-authenticated, iPad LAN, and NEXUS admin endpoints for ASTRA-KIDS Challenges."""
    store = ChallengesStore(junior_store.db_path, junior_store, tz_name=tz_name)
    app.state.junior_challenges = store

    def _serve_artwork(challenge_id: str):
        ch = store.get_challenge(challenge_id)
        if not ch or not ch.get("artwork_file"):
            raise ApiError(404, "not_found", "Artwork not found.")
        fpath = (store.artwork_dir / ch["artwork_file"]).resolve()
        if not str(fpath).startswith(str(store.artwork_dir.resolve())) or not fpath.is_file():
            raise ApiError(404, "not_found", "Artwork file missing.")
        return FileResponse(fpath, headers={"Cache-Control": "private, max-age=300"})

    # ---- Shared Child Action Helpers (enforce server-side JUNIOR restrictions) ----
    def _do_action(payload: dict, mark_dad: bool = False) -> dict:
        action = str(payload.get("action") or "state").strip().lower()
        child_key, _ = store.current_child_key()
        if action == "start":
            sess = store.start_challenge(child_key, str(payload.get("challenge_id") or ""))
            return {"ok": True, "session": sess, "state": store.child_payload()}
        if action in ("pause", "resume", "abandon", "hint", "step"):
            sess = store.update_session(
                child_key,
                str(payload.get("session_id") or ""),
                action,
                step_index=payload.get("step_index"),
                elapsed_seconds=payload.get("elapsed_seconds"),
            )
            return {"ok": True, "session": sess, "state": store.child_payload()}
        if action == "complete":
            res = store.complete_challenge(
                child_key,
                session_id=payload.get("session_id"),
                challenge_id=payload.get("challenge_id"),
                note=str(payload.get("note") or ""),
            )
            return {"ok": True, "result": res, "state": store.child_payload()}
        if action == "redeem":
            res = store.redeem_reward(child_key, str(payload.get("reward_id") or ""))
            return {"ok": True, "result": res, "state": store.child_payload()}
        if action == "equip":
            res = store.equip_reward(child_key, str(payload.get("reward_id") or ""), bool(payload.get("equip", True)))
            return {"ok": True, "result": res, "state": store.child_payload()}
        if action == "suggest":
            ch = store.suggest_astra_challenge(child_key, str(payload.get("category") or ""))
            return {"ok": True, "challenge": ch, "state": store.child_payload()}
        return {"ok": True, "state": store.child_payload(mark_dad_announced=mark_dad)}

    # ---- Terminal-Authenticated Endpoints (Android Tablets) ----
    @app.get("/v1/junior/challenges/state", include_in_schema=False)
    async def terminal_challenges_state(request: Request, mark_dad: int = 0):
        await identity(request)
        return JSONResponse(store.child_payload(mark_dad_announced=bool(mark_dad)), headers={"Cache-Control": "no-store"})

    @app.post("/v1/junior/challenges/action", include_in_schema=False)
    async def terminal_challenges_action(request: Request):
        await identity(request)
        body = await request.json()
        try:
            return JSONResponse(_do_action(body), headers={"Cache-Control": "no-store"})
        except ValueError as exc:
            raise ApiError(400, "challenge_error", str(exc))

    @app.get("/v1/junior/challenges/artwork/{challenge_id}", include_in_schema=False)
    async def terminal_challenges_artwork(request: Request, challenge_id: str):
        # Allow terminal auth OR LAN access (same as bedtime cover artwork)
        return _serve_artwork(challenge_id)

    # ---- iPad Web Endpoints (LAN-restricted) ----
    @app.get("/kids-api/challenges/state", include_in_schema=False)
    async def kids_web_challenges_state(request: Request, mark_dad: int = 0):
        require_lan(request)
        return JSONResponse(store.child_payload(mark_dad_announced=bool(mark_dad)), headers={"Cache-Control": "no-store"})

    @app.post("/kids-api/challenges/action", include_in_schema=False)
    async def kids_web_challenges_action(request: Request):
        require_lan(request)
        body = await request.json()
        try:
            return JSONResponse(_do_action(body), headers={"Cache-Control": "no-store"})
        except ValueError as exc:
            raise ApiError(400, "challenge_error", str(exc))

    # ---- NEXUS Admin Endpoints (Authorized Adults ONLY — enforced server-side!) ----
    @app.get("/nexus-api/junior/challenges/overview", include_in_schema=False)
    async def nexus_challenges_overview(request: Request):
        await require_admin(request)
        return JSONResponse(store.admin_overview(), headers={"Cache-Control": "no-store"})

    @app.post("/nexus-api/junior/challenges/config", include_in_schema=False)
    async def nexus_challenges_config(request: Request):
        await require_admin(request)
        body = await request.json()
        cfg = store.update_config(body)
        return JSONResponse({"ok": True, "config": cfg, "overview": store.admin_overview()}, headers={"Cache-Control": "no-store"})

    @app.post("/nexus-api/junior/challenges/create", include_in_schema=False)
    async def nexus_challenges_create(request: Request):
        await require_admin(request)
        body = await request.json()
        try:
            ch = store.create_challenge(body)
        except ValueError as exc:
            raise ApiError(400, "invalid_challenge", str(exc))
        return JSONResponse({"ok": True, "challenge": ch, "overview": store.admin_overview()}, headers={"Cache-Control": "no-store"})

    @app.post("/nexus-api/junior/challenges/{challenge_id}/update", include_in_schema=False)
    async def nexus_challenges_update(request: Request, challenge_id: str):
        await require_admin(request)
        body = await request.json()
        ch = store.update_challenge(challenge_id, body)
        if not ch:
            raise ApiError(404, "not_found", "Challenge not found.")
        return JSONResponse({"ok": True, "challenge": ch, "overview": store.admin_overview()}, headers={"Cache-Control": "no-store"})

    @app.post("/nexus-api/junior/challenges/{challenge_id}/duplicate", include_in_schema=False)
    async def nexus_challenges_duplicate(request: Request, challenge_id: str):
        await require_admin(request)
        ch = store.duplicate_challenge(challenge_id)
        if not ch:
            raise ApiError(404, "not_found", "Challenge not found.")
        return JSONResponse({"ok": True, "challenge": ch, "overview": store.admin_overview()}, headers={"Cache-Control": "no-store"})

    @app.post("/nexus-api/junior/challenges/{challenge_id}/delete", include_in_schema=False)
    async def nexus_challenges_delete(request: Request, challenge_id: str):
        await require_admin(request)
        if not store.delete_challenge(challenge_id):
            raise ApiError(404, "not_found", "Challenge not found.")
        return JSONResponse({"ok": True, "overview": store.admin_overview()}, headers={"Cache-Control": "no-store"})

    @app.post("/nexus-api/junior/challenges/{challenge_id}/artwork", include_in_schema=False)
    async def nexus_challenges_artwork_upload(request: Request, challenge_id: str):
        await require_admin(request)
        body = await request.json()
        b64 = str(body.get("image_base64") or "").strip()
        if "," in b64:
            b64 = b64.split(",", 1)[1]
        try:
            raw = base64.b64decode(b64)
        except Exception:
            raise ApiError(400, "invalid_image", "Invalid image encoding.")
        if len(raw) < 32 or len(raw) > 8 * 1024 * 1024:
            raise ApiError(400, "invalid_image", "Image must be between 32B and 8MB.")
        ext = str(body.get("ext") or ".png").strip().lower()
        ch = store.save_challenge_artwork(challenge_id, raw, ext=ext)
        if not ch:
            raise ApiError(404, "not_found", "Challenge not found.")
        return JSONResponse({"ok": True, "challenge": ch, "overview": store.admin_overview()}, headers={"Cache-Control": "no-store"})

    @app.post("/nexus-api/junior/challenges/submissions/{session_id}/review", include_in_schema=False)
    async def nexus_challenges_review(request: Request, session_id: str):
        await require_admin(request)
        body = await request.json()
        try:
            res = store.review_submission(session_id, bool(body.get("approve", True)), actor="nexus-admin")
        except ValueError as exc:
            raise ApiError(400, "review_error", str(exc))
        return JSONResponse({"ok": True, "result": res, "overview": store.admin_overview()}, headers={"Cache-Control": "no-store"})

    @app.post("/nexus-api/junior/challenges/stars/adjust", include_in_schema=False)
    async def nexus_challenges_adjust_stars(request: Request):
        await require_admin(request)
        body = await request.json()
        child_key, _ = store.current_child_key()
        try:
            res = store.adjust_stars(child_key, int(body.get("delta", 0)), str(body.get("reason") or "Parent adjustment"), actor="nexus-admin")
        except ValueError as exc:
            raise ApiError(400, "invalid_adjustment", str(exc))
        return JSONResponse({"ok": True, "result": res, "overview": store.admin_overview()}, headers={"Cache-Control": "no-store"})

    @app.post("/nexus-api/junior/challenges/achievements/save", include_in_schema=False)
    async def nexus_challenges_save_achievement(request: Request):
        await require_admin(request)
        body = await request.json()
        try:
            ach = store.upsert_achievement(body)
        except ValueError as exc:
            raise ApiError(400, "invalid_achievement", str(exc))
        return JSONResponse({"ok": True, "achievement": ach, "overview": store.admin_overview()}, headers={"Cache-Control": "no-store"})

    @app.post("/nexus-api/junior/challenges/rewards/save", include_in_schema=False)
    async def nexus_challenges_save_reward(request: Request):
        await require_admin(request)
        body = await request.json()
        try:
            rew = store.upsert_reward(body)
        except ValueError as exc:
            raise ApiError(400, "invalid_reward", str(exc))
        return JSONResponse({"ok": True, "reward": rew, "overview": store.admin_overview()}, headers={"Cache-Control": "no-store"})

    @app.post("/nexus-api/junior/challenges/rewards/{reward_id}/delete", include_in_schema=False)
    async def nexus_challenges_delete_reward(request: Request, reward_id: str):
        await require_admin(request)
        if not store.delete_reward(reward_id):
            raise ApiError(404, "not_found", "Reward not found.")
        return JSONResponse({"ok": True, "overview": store.admin_overview()}, headers={"Cache-Control": "no-store"})

    @app.post("/nexus-api/junior/challenges/redemptions/{redemption_id}/fulfill", include_in_schema=False)
    async def nexus_challenges_fulfill_redemption(request: Request, redemption_id: str):
        await require_admin(request)
        try:
            red = store.fulfill_redemption(redemption_id, actor="nexus-admin")
        except ValueError as exc:
            raise ApiError(400, "fulfill_error", str(exc))
        return JSONResponse({"ok": True, "redemption": red, "overview": store.admin_overview()}, headers={"Cache-Control": "no-store"})

    return store
