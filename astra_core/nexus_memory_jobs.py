"""Workstream D: Asynchronous Persistent Conversational Memory Engine.

- Non-blocking durable SQLite job queue (`memory_jobs`, `memory_config`) in nexus-admin.sqlite3
- Natural memory instruction recognition ("Remember that...", "Don't forget...",
  "Keep in mind...", "Save this recipe", "Update what you know", "Forget that...")
- Resolves references to prior conversational turns (e.g., "Remember this recipe")
- Immediate synchronous forgetting so forgotten entries never return in subsequent turns
- Deterministic structured extraction, deduplication, conflict resolution & revision updates
- Configurable modes: explicit (ON by default), intelligent (OFF by default), suggested (review queue)
- Background asyncio worker with restart recovery and zero blocking of interactive voice turns
"""

from __future__ import annotations

import asyncio
import threading
from datetime import datetime, timezone
import json
import re
import sqlite3
import time
from typing import Any, Literal
from uuid import uuid4

from fastapi import Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from .nexus_knowledge import KnowledgeEntryForm, SECRET_RE

REMEMBER_RE = re.compile(
    r"^(?:hey\s+astra[, ]+|astra[, ]+)?(?:please\s+)?"
    r"(?:remember\s+that|remember\s+this|remember:|don'?t\s+forget\s+(?:that\s+)?|"
    r"keep\s+in\s+mind\s+(?:that\s+)?|from\s+now\s+on[, ]+remember\s+(?:that\s+)?|"
    r"save\s+(?:this\s+)?(?:recipe|preference|fact|knowledge|note)(?:\s+as\s+[^:]+)?[:\s]*|"
    r"make\s+a\s+note\s+(?:of\s+that|that)\s*|update\s+what\s+you\s+know\s+about\s+me[:\s]*)(.*)$",
    re.I,
)

FORGET_RE = re.compile(
    r"^(?:hey\s+astra[, ]+|astra[, ]+)?(?:please\s+)?"
    r"(?:forget\s+(?:what\s+i\s+told\s+you\s+about\s+|that\s+|about\s+|my\s+)?|remove\s+(?:from\s+memory|that\s+preference)\s*)(.+)$",
    re.I,
)

TIMER_GUARD_RE = re.compile(r"\b(?:remind\s+me\s+(?:in|at|to)|timer\s+for|alarm\s+for)\b", re.I)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class MemoryConfigForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    explicit_enabled: bool = True
    intelligent_enabled: bool = False
    suggested_enabled: bool = True
    local_only_default: bool = True
    failure_notifications: bool = True
    retrieval_budget_chars: int = Field(default=1200, ge=300, le=4000)


class MemoryJobAction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["approve", "reject", "retry", "cancel"]
    title: str | None = Field(default=None, max_length=140)
    category: str | None = Field(default=None, max_length=80)
    content: str | None = Field(default=None, max_length=16000)


class MemoryJobEngine:
    """Durable non-blocking memory job queue + deterministic structured extractor."""

    def __init__(self, db_path, knowledge_store):
        self.db_path = db_path
        self.ks = knowledge_store
        self._writes = threading.Lock()
        self._wake = asyncio.Event()
        self._worker_task: asyncio.Task | None = None
        self._init_schema()

    def _connect(self):
        con = sqlite3.connect(self.db_path, timeout=10)
        con.row_factory = sqlite3.Row
        return con

    def _init_schema(self):
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS memory_jobs (
                    id TEXT PRIMARY KEY,
                    kind TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    raw_text TEXT NOT NULL,
                    resolved_text TEXT NOT NULL,
                    terminal_id TEXT NOT NULL DEFAULT '',
                    profile TEXT NOT NULL DEFAULT 'family',
                    conversation_id TEXT NOT NULL DEFAULT '',
                    proposed_json TEXT NOT NULL DEFAULT '{}',
                    result_entry_id TEXT NOT NULL DEFAULT '',
                    error TEXT NOT NULL DEFAULT '',
                    attempts INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    processed_at TEXT NOT NULL DEFAULT '',
                    duration_ms INTEGER NOT NULL DEFAULT 0
                )
            """)
            db.execute("CREATE INDEX IF NOT EXISTS idx_mj_status ON memory_jobs(status, created_at)")
            db.execute("""
                CREATE TABLE IF NOT EXISTS memory_config (
                    id INTEGER PRIMARY KEY CHECK(id=1),
                    config_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)

    def get_config(self) -> dict[str, Any]:
        with self._connect() as db:
            row = db.execute("SELECT config_json, updated_at FROM memory_config WHERE id=1").fetchone()
            if not row:
                return {**MemoryConfigForm().model_dump(), "updated_at": None}
            return {**MemoryConfigForm().model_dump(), **json.loads(row["config_json"]), "updated_at": row["updated_at"]}

    def save_config(self, form: MemoryConfigForm) -> dict[str, Any]:
        now = _now_iso()
        data = form.model_dump()
        with self._connect() as db:
            db.execute("INSERT OR REPLACE INTO memory_config(id, config_json, updated_at) VALUES (1, ?, ?)", (json.dumps(data), now))
        return {**data, "updated_at": now}

    def detect_and_enqueue(
        self,
        text: str,
        *,
        terminal_id: str = "",
        profile: str = "family",
        conversation_id: str = "",
        recent_turns: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any] | None:
        """Fast (<1ms) synchronous check. Enqueues durable job or executes immediate forget.

        Returns {"ack": "<natural spoken reply>", "job_id": ..., "kind": ...} or None if ordinary turn.
        """
        clean = (text or "").strip().replace("’", "'")
        if not clean or TIMER_GUARD_RE.search(clean):
            return None
        cfg = self.get_config()

        # 1. Explicit Forgetting — takes effect IMMEDIATELY so subsequent turns never retrieve it
        correction = re.fullmatch(r"actually[, ]+(my (?:favorite|favourite) [\w -]{1,40} is (?:now )?.+)", clean, re.I)
        if correction:
            clean = "Remember that " + correction[1]
        if re.fullmatch(r"(?:actually[, ]+)?that(?:'s| is) (?:changed|not true anymore)[.!]?", clean, re.I):
            return {"ack":"Which saved fact should I change, and what should it say?", "kind":"clarify", "job_id":""}
        mf = FORGET_RE.match(clean)
        if (mf or REMEMBER_RE.match(clean)) and (profile not in ("adult","family") or not cfg.get("explicit_enabled", True)):
            return {"ack":"Memory changes are unavailable here.", "kind":"rejected", "job_id":""}
        if mf and re.fullmatch(r"(?:it|this|that|everything|all|all of it|that stuff)[.!]?", mf[1].strip(), re.I):
            return {"ack":"Which specific saved fact should I forget?", "kind":"clarify", "job_id":""}
        if mf:
            target = mf.group(1).strip().rstrip(".!?")
            if len(target) >= 3:
                with self._writes:
                    removed = self._forget_immediately(target, profile)
                if removed is None:
                    return {"ack":"Which specific saved fact should I forget?", "kind":"clarify", "job_id":""}
                jid = f"mjob_{uuid4().hex[:10]}"
                now = _now_iso()
                with self._connect() as db:
                    db.execute(
                        """INSERT INTO memory_jobs
                           (id, kind, status, raw_text, resolved_text, terminal_id, profile, conversation_id, proposed_json, result_entry_id, created_at, processed_at, duration_ms)
                           VALUES (?, 'forget', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)""",
                        (jid, "saved" if removed else "duplicate", clean, target, terminal_id, profile, conversation_id,
                         json.dumps({"removed_ids": removed}), ",".join(removed), now, now),
                    )
                if removed:
                    return {"ack": f"Got it — I've removed that from what I remember about {target}.", "job_id": jid, "kind": "forget"}
                return {"ack": f"I didn't find any saved preference matching {target}.", "job_id": jid, "kind": "forget"}

        # 2. Explicit Memory Instruction — durable non-blocking enqueue
        mr = REMEMBER_RE.match(clean)
        if not mr:
            return None
        body = (mr.group(1) or "").strip().rstrip(".")
        resolved = body
        is_recipe_ref = bool(re.fullmatch(r"(?:(?:hey )?astra[, ]+)?(?:please )?(?:save|remember) (?:this|that) recipe[.!]?", clean, re.I))
        if is_recipe_ref:
            resolved = ""
            # Resolve reference to the most recent substantive assistant/user turn
            for prev in reversed((recent_turns or [])[-4:]):
                cand = (prev.get("response") or prev.get("heard") or "").strip()
                if len(cand) > 30 and re.search(r"\b(?:recipe|ingredients|tablespoons?)\b", cand, re.I):
                    resolved = cand[:4000]
                    break
        if len(resolved) < 2 or resolved.casefold() in {"that","this","it"}:
            return {"ack":"What exactly should I remember?", "kind":"clarify", "job_id":""}
        if SECRET_RE.search(resolved):
            return {"ack": "I can't save passwords, API keys, or tokens in Knowledge Center — please store credentials in Credential Vault.", "job_id": "", "kind": "rejected"}

        jid = f"mjob_{uuid4().hex[:10]}"
        now = _now_iso()
        kind = "recipe_save" if (is_recipe_ref or "recipe" in clean.lower()) else "remember"
        with self._connect() as db:
            db.execute(
                """INSERT INTO memory_jobs
                   (id, kind, status, raw_text, resolved_text, terminal_id, profile, conversation_id, created_at)
                   VALUES (?, ?, 'pending', ?, ?, ?, ?, ?, ?)""",
                (jid, kind, clean, resolved, terminal_id, profile, conversation_id, now),
            )
        try:
            self._wake.set()
        except Exception:
            pass

        ack = (
            "I'll save that recipe to your Knowledge Center."
            if kind == "recipe_save"
            else "I'll keep that in mind."
        )
        return {"ack": ack, "job_id": jid, "kind": kind}

    def _forget_immediately(self, target, profile):
        scope = "adult" if profile == "adult" else "household"
        def terms(value):
            return set(re.findall(r"[\w]+", value.casefold())) - {"my","the","that","this","about","i","a","is","like","preference"}
        wanted = terms(target)
        if not wanted:
            return None
        matches = [e for e in self.ks.list_entries(include_archived=False)
                   if e.get("source") == "conversation-async" and e["access_scope"] == scope
                   and wanted <= terms(e["title"] + " " + e["content"])]
        with self._connect() as db:
            queued = [r["id"] for r in db.execute(
                "SELECT id,resolved_text FROM memory_jobs WHERE profile=? AND kind='remember' AND status IN ('pending','retrying')",
                (profile,)) if wanted <= terms(r["resolved_text"])]
            if queued:
                if matches or len(queued)>1:
                    return None
                changed = db.execute("UPDATE memory_jobs SET status='cancelled' WHERE id=? AND status IN ('pending','retrying')",
                                     (queued[0],)).rowcount
                return queued if changed else None
        if len(matches) > 1:
            return None
        if not matches:
            return []
        entry = matches[0]
        return [entry["id"]] if self.ks.archive_memory(entry) else []

    def _extract_structured(self, job: dict[str, Any]) -> dict[str, Any]:
        text = job["resolved_text"].strip()
        raw = job["raw_text"].strip()
        low = (text + " " + raw).lower()
        kind = job["kind"]
        cat = "Preferences"
        etype = "preference"
        tags = []

        if kind == "recipe_save" or any(w in low for w in ("recipe", "ingredients", "tablespoon", "simmer", "bake", "chili")):
            cat, etype = "Food & Recipes", "recipe"
            tags.append("recipe")
        elif any(w in low for w in ("movie", "western", "horror", "show", "plex", "music", "band", "book")):
            cat, etype = "Entertainment", "preference"
            tags.append("entertainment")
        elif any(w in low for w in ("food", "eat", "dinner", "onion", "coffee", "pasta", "allergy")):
            cat, etype = "Food & Recipes", "preference"
            tags.append("food")
        elif any(w in low for w in ("nas", "synology", "docker", "server", "network", "gpu", "router", "astra")):
            cat, etype = "Technology & Infrastructure", "fact"
            tags.append("infrastructure")
        elif any(w in low for w in ("son", "daughter", "family", "jensen", "school")):
            cat, etype = "Family", "fact"
            tags.append("family")
        elif any(w in low for w in ("light", "home assistant", "thermostat", "camera", "sentinel")):
            cat, etype = "Home Automation", "fact"
            tags.append("home")
        elif any(w in low for w in ("morning", "bedtime", "routine", "every day", "shorter answers")):
            cat, etype = "Routines", "preference"
            tags.append("routine")

        # Derive concise title
        m_as = re.search(r"save\s+(?:this\s+)?recipe\s+as\s+(?:my\s+)?([A-Za-z0-9 ' -]{2,60})", raw, re.I)
        if m_as:
            title = m_as.group(1).strip().title()
        else:
            first_line = text.splitlines()[0].strip(" -#*•")
            cleaned = re.sub(r"^(?:that\s+)?(?:i\s+(?:really\s+)?(?:like|love|enjoy|prefer|hate|dislike)\s+)", "", first_line, flags=re.I)
            title = (cleaned[:56].strip().title() or first_line[:56])

        slot = re.fullmatch(r"my favou?rite ([\w -]{1,40}?) is .+", text, re.I)
        if slot:
            title = "My Favorite " + slot[1].strip().title()

        # Extract meaningful tags
        for kw in ("western", "horror", "chili", "chicken", "pasta", "coffee", "onions", "movies", "synology", "plex"):
            if kw in low and kw not in tags:
                tags.append(kw)

        return {
            "title": title,
            "entry_type": etype,
            "category": cat,
            "tags": ", ".join(tags),
            "content": text[:8000],
            "access_scope": "adult" if job["profile"] == "adult" else "household",
            "local_only": True,
            "source": "conversation-async",
        }

    def process_one_job(self, job_id: str | None = None) -> dict[str, Any] | None:
        with self._writes:
            return self._process_locked(job_id)

    def _process_locked(self, job_id):
        t0 = time.perf_counter()
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if job_id:
                row = db.execute("SELECT * FROM memory_jobs WHERE status IN ('pending','retrying') AND id=?", (job_id,)).fetchone()
            else:
                row = db.execute("SELECT * FROM memory_jobs WHERE status IN ('pending','retrying') ORDER BY created_at ASC, rowid ASC LIMIT 1").fetchone()
            if not row:
                return None
            job = dict(row)
            db.execute("UPDATE memory_jobs SET status='processing', attempts=attempts+1 WHERE id=?", (job["id"],))

        try:
            if SECRET_RE.search(job["resolved_text"]):
                raise ValueError("Credentials cannot be saved to Knowledge Center.")
            proposed = self._extract_structured(job)
            # Duplicate / conflict detection against existing non-legacy entries
            existing_match = None
            p_title_low = proposed["title"].lower()
            for en in self.ks.list_entries(include_archived=False):
                if (en.get("source") == "conversation-async" and en["access_scope"] == proposed["access_scope"]
                        and en["title"].lower() == p_title_low
                        and (en["content"].casefold() == proposed["content"].casefold()
                             or (p_title_low.startswith("my favorite ") and
                                 re.match(r"my favou?rite [\w -]{1,40}? is ", proposed["content"], re.I)))):
                    existing_match = en
                    break

            final_status = "saved"
            if existing_match:
                if existing_match["content"].strip().lower() == proposed["content"].strip().lower():
                    final_status = "duplicate"
                    result_id = existing_match["id"]
                else:
                    saved = self.ks.save_entry(KnowledgeEntryForm(id=existing_match["id"], **proposed))
                    final_status = "updated"
                    result_id = saved["id"]
            else:
                saved = self.ks.save_entry(KnowledgeEntryForm(**proposed))
                final_status = "saved"
                result_id = saved["id"]

            dur = round((time.perf_counter() - t0) * 1000)
            now = _now_iso()
            with self._connect() as db:
                db.execute(
                    "UPDATE memory_jobs SET status=?, proposed_json=?, result_entry_id=?, processed_at=?, duration_ms=?, error='' WHERE id=?",
                    (final_status, json.dumps(proposed), result_id, now, dur, job["id"]),
                )
            return {"id": job["id"], "status": final_status, "entry_id": result_id, "duration_ms": dur}
        except Exception as exc:
            dur = round((time.perf_counter() - t0) * 1000)
            attempts = int(job["attempts"]) + 1
            next_status = "failed" if attempts >= 3 or isinstance(exc, ValueError) else "retrying"
            with self._connect() as db:
                db.execute(
                    "UPDATE memory_jobs SET status=?, error=?, processed_at=?, duration_ms=? WHERE id=?",
                    (next_status, str(exc)[:300], _now_iso(), dur, job["id"]),
                )
            return {"id": job["id"], "status": next_status, "error": str(exc)[:300]}

    def list_jobs(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._connect() as db:
            rows = [dict(r) for r in db.execute("SELECT * FROM memory_jobs ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()]
            for r in rows:
                r["proposed"] = json.loads(r.pop("proposed_json", "{}") or "{}")
            return rows

    def stats(self) -> dict[str, Any]:
        with self._connect() as db:
            counts = {r["status"]: r["c"] for r in db.execute("SELECT status, count(*) as c FROM memory_jobs GROUP BY status").fetchall()}
            avg = db.execute("SELECT avg(duration_ms) FROM memory_jobs WHERE status IN ('saved','updated')").fetchone()[0]
        return {
            "counts": counts,
            "pending": counts.get("pending", 0) + counts.get("retrying", 0),
            "saved": counts.get("saved", 0) + counts.get("updated", 0),
            "failed": counts.get("failed", 0),
            "avg_processing_ms": round(avg, 1) if avg is not None else 0.0,
        }

    async def worker_loop(self):
        # Recover any jobs interrupted by a Core restart
        with self._connect() as db:
            db.execute("UPDATE memory_jobs SET status='pending' WHERE status='processing'")
        while True:
            try:
                res = await asyncio.to_thread(self.process_one_job)
                if res is not None:
                    await asyncio.sleep(0.05)
                    continue
                self._wake.clear()
                try:
                    await asyncio.wait_for(self._wake.wait(), timeout=3.0)
                except asyncio.TimeoutError:
                    pass
            except asyncio.CancelledError:
                break
            except Exception:
                await asyncio.sleep(2.0)


def install_nexus_memory_jobs(app, store, knowledge_store, headers, read_json, ApiError, check_origin, require_admin):
    engine = MemoryJobEngine(store.path, knowledge_store)
    app.state.memory_jobs = engine

    @app.on_event("startup")
    async def _start_mem_worker():
        engine._worker_task = asyncio.create_task(engine.worker_loop())

    @app.on_event("shutdown")
    async def _stop_mem_worker():
        if engine._worker_task is not None:
            engine._worker_task.cancel()

    def response(data, status_code=200):
        return JSONResponse(data, status_code=status_code, headers=headers)

    @app.get("/nexus-api/memory/activity", include_in_schema=False)
    async def memory_activity(request: Request, limit: int = 40):
        await require_admin(request)
        return response({
            "config": await asyncio.to_thread(engine.get_config),
            "stats": await asyncio.to_thread(engine.stats),
            "jobs": await asyncio.to_thread(engine.list_jobs, max(5, min(limit, 100))),
        })

    @app.put("/nexus-api/memory/config", include_in_schema=False)
    async def save_memory_config(request: Request):
        await require_admin(request)
        form = await read_json(request, MemoryConfigForm, limit=4096)
        return response({"ok": True, "config": await asyncio.to_thread(engine.save_config, form)})

    @app.post("/nexus-api/memory/jobs/{job_id}/action", include_in_schema=False)
    async def memory_job_action(request: Request, job_id: str):
        await require_admin(request)
        body = await read_json(request, MemoryJobAction, limit=24000)
        def _act():
            with engine._connect() as db:
                row = db.execute("SELECT * FROM memory_jobs WHERE id=?", (job_id,)).fetchone()
                if not row:
                    return None
                if body.action == "retry":
                    db.execute("UPDATE memory_jobs SET status='pending', error='' WHERE id=?", (job_id,))
                    return {"ok": True, "status": "pending"}
                if body.action in {"reject", "cancel"}:
                    db.execute("UPDATE memory_jobs SET status=? WHERE id=?", ("rejected" if body.action == "reject" else "canceled", job_id))
                    return {"ok": True, "status": body.action}
                if body.action == "approve":
                    prop = json.loads(row["proposed_json"] or "{}")
                    title = body.title or prop.get("title") or "Saved Knowledge"
                    cat = body.category or prop.get("category") or "Preferences"
                    content = body.content or prop.get("content") or row["resolved_text"]
                    saved = knowledge_store.save_entry(KnowledgeEntryForm(title=title, category=cat, content=content, source="memory-review"))
                    db.execute("UPDATE memory_jobs SET status='saved', result_entry_id=?, processed_at=? WHERE id=?", (saved["id"], _now_iso(), job_id))
                    return {"ok": True, "status": "saved", "entry_id": saved["id"]}
            return None
        res = await asyncio.to_thread(_act)
        if not res:
            raise ApiError(404, "job_not_found", "Memory job not found.")
        if body.action == "retry":
            engine._wake.set()
        return response(res)

    return engine
