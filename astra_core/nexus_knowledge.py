"""NEXUS Knowledge Center & Personalized Conversational Intelligence.

Restores and expands the existing Knowledge Library (preserving all legacy `documents`
in nexus-admin.sqlite3) into a structured, privacy-aware personal knowledge system:
- Categorized knowledge entries (facts, preferences, recipes, projects, routines, documents)
- Personal Profile editor
- People & Relationships profiles (with child/private access scopes)
- Revision history & rollback
- Bulk import & assisted text-to-entries organizer
- Relevance-ranked, privacy-scoped conversational retrieval & Retrieval Inspector
- Explicit conversational teaching ("Remember that ...")
"""

from __future__ import annotations

import asyncio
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

DEFAULT_CATEGORIES = [
    "Personal Profile", "Family", "Preferences", "Food & Recipes",
    "Entertainment", "Interests & Hobbies", "Household", "Home Automation",
    "Technology & Infrastructure", "Work & Professional Knowledge", "Projects",
    "Goals", "Routines", "Important Dates", "Contacts", "Reference Documents",
]

SECRET_RE = re.compile(
    r"(?im)^\s*(?:password|api[_ -]?key|private[_ -]?key|access[_ -]?token)\s*[:=]\s*\S|-----BEGIN .*PRIVATE KEY-----"
)

STOPWORDS = {
    "the", "and", "for", "that", "this", "with", "from", "have", "what", "when", "where",
    "which", "who", "how", "about", "into", "your", "you", "are", "was", "were", "can",
    "could", "would", "should", "tell", "give", "show", "please", "astra", "like", "know",
    "does", "did", "not", "but", "all", "any", "some", "my", "our", "his", "her", "their",
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _tokenize(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]{2,}", (text or "").lower())
    return {w for w in words if w not in STOPWORDS}


class KnowledgeEntryForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str | None = Field(default=None, max_length=64)
    title: str = Field(min_length=1, max_length=140)
    entry_type: Literal["fact", "preference", "person", "recipe", "project", "routine", "document"] = "fact"
    category: str = Field(default="Preferences", min_length=1, max_length=80)
    tags: str = Field(default="", max_length=240)
    content: str = Field(min_length=1, max_length=16000)
    person_name: str = Field(default="", max_length=80)
    access_scope: Literal["household", "personal", "adult", "admin"] = "household"
    local_only: bool = True
    archived: bool = False
    source: str = Field(default="nexus", max_length=40)


class ProfileForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(default="", max_length=120)
    preferred_name: str = Field(default="", max_length=80)
    birthday: str = Field(default="", max_length=40)
    location: str = Field(default="", max_length=120)
    occupation: str = Field(default="", max_length=120)
    background: str = Field(default="", max_length=1200)
    interests: str = Field(default="", max_length=800)
    hobbies: str = Field(default="", max_length=800)
    favorite_foods: str = Field(default="", max_length=600)
    disliked_foods: str = Field(default="", max_length=600)
    entertainment_prefs: str = Field(default="", max_length=800)
    communication_prefs: str = Field(default="", max_length=600)
    household_info: str = Field(default="", max_length=800)
    goals: str = Field(default="", max_length=800)


class PersonForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str | None = Field(default=None, max_length=64)
    name: str = Field(min_length=1, max_length=100)
    relationship: str = Field(default="", max_length=80)
    birthday: str = Field(default="", max_length=40)
    interests: str = Field(default="", max_length=800)
    preferences: str = Field(default="", max_length=800)
    notes: str = Field(default="", max_length=1600)
    access_scope: Literal["household", "personal", "adult"] = "household"
    local_only: bool = True


class BulkImportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=32000)
    default_category: str = Field(default="Personal Profile", max_length=80)
    access_scope: Literal["household", "personal", "adult"] = "household"
    local_only: bool = True
    commit: bool = False


class RetrievalTestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=1, max_length=500)
    profile: Literal["family", "adult"] = "family"
    allow_cloud: bool = False
    budget_chars: int = Field(default=1200, ge=200, le=4000)


class KnowledgeStore:
    """Extends nexus-admin.sqlite3 with structured personal knowledge while preserving legacy `documents`."""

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
                CREATE TABLE IF NOT EXISTS knowledge_entries (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    entry_type TEXT NOT NULL DEFAULT 'fact',
                    category TEXT NOT NULL DEFAULT 'Preferences',
                    tags TEXT NOT NULL DEFAULT '',
                    content TEXT NOT NULL,
                    person_name TEXT NOT NULL DEFAULT '',
                    access_scope TEXT NOT NULL DEFAULT 'household',
                    local_only INTEGER NOT NULL DEFAULT 1,
                    archived INTEGER NOT NULL DEFAULT 0,
                    revision INTEGER NOT NULL DEFAULT 1,
                    source TEXT NOT NULL DEFAULT 'nexus',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)
            db.execute("CREATE INDEX IF NOT EXISTS idx_ke_cat ON knowledge_entries(category, archived)")
            db.execute("""
                CREATE TABLE IF NOT EXISTS knowledge_revisions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    entry_id TEXT NOT NULL,
                    revision INTEGER NOT NULL,
                    title TEXT NOT NULL,
                    category TEXT NOT NULL,
                    content TEXT NOT NULL,
                    saved_at TEXT NOT NULL
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS personal_profile (
                    id INTEGER PRIMARY KEY CHECK(id=1),
                    data_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS knowledge_people (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    relationship TEXT NOT NULL DEFAULT '',
                    birthday TEXT NOT NULL DEFAULT '',
                    interests TEXT NOT NULL DEFAULT '',
                    preferences TEXT NOT NULL DEFAULT '',
                    notes TEXT NOT NULL DEFAULT '',
                    access_scope TEXT NOT NULL DEFAULT 'household',
                    local_only INTEGER NOT NULL DEFAULT 1,
                    updated_at TEXT NOT NULL
                )
            """)

    def list_entries(self, *, q: str = "", category: str = "", include_archived: bool = False) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        ql = q.strip().lower()
        with self._connect() as db:
            clauses = []
            vals: list[Any] = []
            if not include_archived:
                clauses.append("archived = 0")
            if category:
                clauses.append("category = ?")
                vals.append(category)
            where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
            for r in db.execute(f"SELECT * FROM knowledge_entries {where} ORDER BY updated_at DESC LIMIT 300", vals).fetchall():
                item = dict(r)
                item["local_only"] = bool(item["local_only"])
                item["archived"] = bool(item["archived"])
                item["legacy"] = False
                if ql and ql not in f"{item['title']} {item['category']} {item['tags']} {item['content']} {item['person_name']}".lower():
                    continue
                out.append(item)

            # Seamlessly include preserved legacy `documents` table rows
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='documents'").fetchone():
                for r in db.execute("SELECT id, revision, entry, created, modified FROM documents ORDER BY modified DESC LIMIT 250").fetchall():
                    try:
                        doc = json.loads(r["entry"])
                    except Exception:
                        continue
                    cat = doc.get("category") or "Reference Documents"
                    if category and cat != category:
                        continue
                    title = doc.get("title") or "Untitled Document"
                    content = doc.get("content") or ""
                    tags = doc.get("tags") or ""
                    if ql and ql not in f"{title} {cat} {tags} {content}".lower():
                        continue
                    scope = "adult" if doc.get("access") == "adult" else ("admin" if doc.get("access") == "admin" else "household")
                    out.append({
                        "id": f"legacy:{r['id']}",
                        "title": title,
                        "entry_type": "document",
                        "category": cat,
                        "tags": tags,
                        "content": content,
                        "person_name": "",
                        "access_scope": scope,
                        "local_only": True,
                        "archived": not bool(doc.get("enabled", True)),
                        "revision": r["revision"],
                        "source": "legacy-documents",
                        "created_at": r["created"],
                        "updated_at": r["modified"],
                        "legacy": True,
                    })
        return out

    def save_entry(self, form: KnowledgeEntryForm) -> dict[str, Any]:
        if SECRET_RE.search(form.content):
            raise ValueError("Keep passwords, API keys, and private keys in Credential Vault, not Knowledge Center.")
        now = _now_iso()
        eid = form.id or f"ke_{uuid4().hex[:12]}"
        with self._connect() as db:
            prev = db.execute("SELECT * FROM knowledge_entries WHERE id = ?", (eid,)).fetchone()
            if prev:
                rev = prev["revision"] + 1
                db.execute(
                    "INSERT INTO knowledge_revisions(entry_id, revision, title, category, content, saved_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (eid, prev["revision"], prev["title"], prev["category"], prev["content"], prev["updated_at"]),
                )
                db.execute(
                    """UPDATE knowledge_entries
                       SET title=?, entry_type=?, category=?, tags=?, content=?, person_name=?,
                           access_scope=?, local_only=?, archived=?, revision=?, source=?, updated_at=?
                       WHERE id=?""",
                    (form.title, form.entry_type, form.category, form.tags, form.content, form.person_name,
                     form.access_scope, int(form.local_only), int(form.archived), rev, form.source, now, eid),
                )
                created = prev["created_at"]
            else:
                rev = 1
                created = now
                db.execute(
                    """INSERT INTO knowledge_entries
                       (id, title, entry_type, category, tags, content, person_name, access_scope, local_only, archived, revision, source, created_at, updated_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?)""",
                    (eid, form.title, form.entry_type, form.category, form.tags, form.content, form.person_name,
                     form.access_scope, int(form.local_only), int(form.archived), form.source, created, now),
                )
        return {**form.model_dump(), "id": eid, "revision": rev, "created_at": created, "updated_at": now}

    def archive_memory(self, entry):
        with self._connect() as db:
            return db.execute("""UPDATE knowledge_entries SET archived=1, updated_at=?
                WHERE id=? AND revision=? AND source='conversation-async' AND access_scope=? AND archived=0""",
                (_now_iso(), entry["id"], entry["revision"], entry["access_scope"])).rowcount == 1

    def delete_entry(self, entry_id: str) -> bool:
        with self._connect() as db:
            cur = db.execute("DELETE FROM knowledge_entries WHERE id = ?", (entry_id,))
            return cur.rowcount > 0

    def rollback_entry(self, entry_id: str) -> dict[str, Any] | None:
        with self._connect() as db:
            rev = db.execute(
                "SELECT * FROM knowledge_revisions WHERE entry_id = ? ORDER BY id DESC LIMIT 1",
                (entry_id,),
            ).fetchone()
            if not rev:
                return None
            now = _now_iso()
            db.execute(
                "UPDATE knowledge_entries SET title=?, category=?, content=?, revision=revision+1, updated_at=? WHERE id=?",
                (rev["title"], rev["category"], rev["content"], now, entry_id),
            )
            row = db.execute("SELECT * FROM knowledge_entries WHERE id = ?", (entry_id,)).fetchone()
            return dict(row) if row else None

    def get_profile(self) -> dict[str, Any]:
        with self._connect() as db:
            row = db.execute("SELECT data_json, updated_at FROM personal_profile WHERE id = 1").fetchone()
            if not row:
                return {**ProfileForm().model_dump(), "updated_at": None}
            data = json.loads(row["data_json"])
            return {**ProfileForm().model_dump(), **data, "updated_at": row["updated_at"]}

    def save_profile(self, form: ProfileForm) -> dict[str, Any]:
        now = _now_iso()
        data = form.model_dump()
        with self._connect() as db:
            db.execute("INSERT OR REPLACE INTO personal_profile(id, data_json, updated_at) VALUES (1, ?, ?)", (json.dumps(data), now))
        return {**data, "updated_at": now}

    def list_people(self) -> list[dict[str, Any]]:
        with self._connect() as db:
            rows = [dict(r) for r in db.execute("SELECT * FROM knowledge_people ORDER BY name ASC").fetchall()]
            for r in rows:
                r["local_only"] = bool(r["local_only"])
            return rows

    def save_person(self, form: PersonForm) -> dict[str, Any]:
        now = _now_iso()
        pid = form.id or f"per_{uuid4().hex[:10]}"
        with self._connect() as db:
            db.execute(
                """INSERT OR REPLACE INTO knowledge_people
                   (id, name, relationship, birthday, interests, preferences, notes, access_scope, local_only, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (pid, form.name, form.relationship, form.birthday, form.interests, form.preferences,
                 form.notes, form.access_scope, int(form.local_only), now),
            )
        return {**form.model_dump(), "id": pid, "updated_at": now}

    def delete_person(self, person_id: str) -> bool:
        with self._connect() as db:
            return db.execute("DELETE FROM knowledge_people WHERE id = ?", (person_id,)).rowcount > 0

    def parse_bulk_text(self, req: BulkImportRequest) -> list[dict[str, Any]]:
        """Organizes a pasted block of paragraphs/bullets into proposed categorized knowledge entries."""
        blocks = [b.strip() for b in re.split(r"\n\s*\n+", req.text.strip()) if b.strip()]
        proposed = []
        cat_hints = [
            ("Food & Recipes", ("food", "recipe", "eat", "dinner", "coffee", "cook", "allergy", "favorite meal")),
            ("Entertainment", ("movie", "show", "horror", "music", "plex", "game", "band", "book")),
            ("Family", ("son", "daughter", "wife", "husband", "child", "kid", "family", "mom", "dad")),
            ("Technology & Infrastructure", ("server", "docker", "linux", "network", "synology", "nas", "gpu", "router", "astra")),
            ("Home Automation", ("home assistant", "light", "thermostat", "mqtt", "matter", "camera", "sensor")),
            ("Routines", ("morning", "night", "bedtime", "routine", "every day", "schedule")),
        ]
        for idx, blk in enumerate(blocks[:30], 1):
            lines = [ln.strip(" -•*\t") for ln in blk.splitlines() if ln.strip()]
            first = lines[0] if lines else blk[:80]
            title = first.split(":", 1)[0][:72] if ":" in first else first[:72]
            low = blk.lower()
            cat = req.default_category
            for cname, kws in cat_hints:
                if any(k in low for k in kws):
                    cat = cname
                    break
            etype = "preference" if any(k in low for k in ("prefer", "favorite", "like", "dislike", "hate", "love")) else "fact"
            proposed.append({
                "title": title or f"Knowledge Entry {idx}",
                "entry_type": etype,
                "category": cat,
                "tags": "",
                "content": blk[:4000],
                "access_scope": req.access_scope,
                "local_only": req.local_only,
            })
        return proposed

    def retrieve_for_turn(self, query: str, *, profile: str = "family", allow_cloud: bool = False, budget_chars: int = 1200) -> dict[str, Any]:
        """Relevance-ranked, privacy-scoped knowledge retrieval for ASTRA conversations."""
        t0 = time.perf_counter()
        q_tokens = _tokenize(query) - {"is","do","in","it","me","of","to","on","remember","favorite","favourite"}
        def mentioned(name):
            return bool(name and re.search(r"(?<!\w)" + re.escape(name.casefold()) + r"(?!\w)", query.casefold()))
        q_low = query.lower()
        allowed_scopes = {"household", "personal", "adult"} if profile == "adult" else {"household", "personal"}
        candidates: list[dict[str, Any]] = []
        excluded_count = 0

        # 1. Check Personal Profile
        prof = self.get_profile()
        prof_lines = []
        for k, label in (
            ("preferred_name", "Preferred name"), ("name", "Name"), ("occupation", "Occupation"),
            ("location", "Location"), ("interests", "Interests"), ("hobbies", "Hobbies"),
            ("favorite_foods", "Favorite foods"), ("disliked_foods", "Disliked foods"),
            ("entertainment_prefs", "Entertainment preferences"), ("communication_prefs", "Communication preferences"),
            ("household_info", "Household"), ("goals", "Goals"),
        ):
            val = str(prof.get(k) or "").strip()
            if val:
                prof_lines.append(f"{label}: {val}")
        from .adaptive_context import select_facts
        prof_lines = [f['value'] for f in select_facts(query, [{'name':'', 'value':line} for line in prof_lines], budget=1200)]
        if prof_lines:
            ptok = _tokenize(" ".join(prof_lines))
            overlap = len(q_tokens & ptok)
            self_ref = any(w in q_low for w in ("about me", "my ", "i like", "i prefer", "recommend", "suggest", "for me", "dinner", "movie", "watch"))
            score = overlap * 2.5 + (2.0 if self_ref else 0.0)
            if score > 0:
                if allow_cloud:
                    excluded_count += 1  # Personal profile stays local-only by default
                else:
                    candidates.append({
                        "id": "profile:self", "title": "Personal Profile", "category": "Personal Profile",
                        "entry_type": "profile", "score": round(score, 2),
                        "text": "; ".join(prof_lines)[:500], "source": "personal_profile",
                    })

        # 2. Check People & Relationships
        for per in self.list_people():
            if per["access_scope"] not in allowed_scopes or (allow_cloud and per["local_only"]):
                excluded_count += 1
                continue
            blob = f"{per['name']} {per['relationship']} {per['interests']} {per['preferences']} {per['notes']}"
            overlap = len(q_tokens & _tokenize(blob))
            name_hit = mentioned(per["name"]) or mentioned(per["relationship"])
            score = overlap * 2.0 + (5.0 if name_hit else 0.0)
            if name_hit or overlap >= 2:
                candidates.append({
                    "id": per["id"], "title": f"{per['name']} ({per['relationship'] or 'Person'})",
                    "category": "Family", "entry_type": "person", "score": round(score, 2),
                    "text": f"{per['name']} ({per['relationship']}): interests={per['interests']}; preferences={per['preferences']}; notes={per['notes']}"[:400],
                    "source": "knowledge_people",
                })

        # 3. Check Knowledge Entries + Preserved Legacy Documents
        for entry in self.list_entries(include_archived=False):
            if entry["access_scope"] not in allowed_scopes or (allow_cloud and entry["local_only"]):
                excluded_count += 1
                continue
            title_toks = _tokenize(f"{entry['title']} {entry['category']} {entry['tags']} {entry['person_name']}")
            body_toks = _tokenize(entry["content"])
            score = len(q_tokens & title_toks) * 3.0 + len(q_tokens & body_toks) * 1.2
            if mentioned(entry["title"]):
                score += 6.0
            if score >= 2.0:
                candidates.append({
                    "id": entry["id"], "title": entry["title"], "category": entry["category"],
                    "entry_type": entry["entry_type"], "score": round(score, 2),
                    "text": f"[{entry['category']} / {entry['title']}] {entry['content'][:420]}",
                    "source": entry["source"],
                    "private_slot": entry["access_scope"]=="adult" and entry["source"]=="conversation-async" and entry["title"].startswith("My Favorite "),
                })

        private_slots = {c["title"].casefold() for c in candidates if c.get("private_slot")}
        candidates = [c for c in candidates if c.get("private_slot") or c["title"].casefold() not in private_slots]
        candidates.sort(key=lambda x: x["score"], reverse=True)
        selected = []
        used = 0
        for c in candidates:
            if len(selected) >= 6:
                break
            cost = len(c["text"]) + 2
            if used + cost > budget_chars and selected:
                continue
            c.pop("private_slot",None)
            selected.append(c)
            used += cost

        context_block = "\n".join(f"- {c['text']}" for c in selected) if selected else ""
        return {
            "query": query,
            "retrieved": selected,
            "excluded_by_policy": excluded_count,
            "context_chars": used,
            "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
            "context_block": context_block,
        }

    def try_conversational_teach(self, text: str) -> str | None:
        """Handles explicit 'Remember that ...' or 'Save preference: ...' conversational teaching."""
        clean = (text or "").strip()
        m = re.match(r"^(?:please\s+)?(?:remember\s+that|remember:|save\s+(?:this\s+)?(?:preference|fact|knowledge)[:\s]+)(.+)$", clean, re.I)
        if not m:
            return None
        fact_text = m.group(1).strip().rstrip(".")
        if len(fact_text) < 4 or SECRET_RE.search(fact_text):
            return None
        parsed = self.parse_bulk_text(BulkImportRequest(text=fact_text, default_category="Preferences"))
        if not parsed:
            return None
        item = parsed[0]
        # Update existing entry with matching title to avoid duplicates
        existing = next((e for e in self.list_entries() if not e.get("legacy") and e["title"].lower() == item["title"].lower()), None)
        form = KnowledgeEntryForm(
            id=existing["id"] if existing else None,
            title=item["title"],
            entry_type=item["entry_type"],
            category=item["category"],
            content=fact_text,
            source="conversation",
        )
        saved = self.save_entry(form)
        return f"Saved to Knowledge Center ({saved['category']} · '{saved['title']}'): {fact_text}."


def install_nexus_knowledge(app, store, headers, read_json, ApiError, check_origin, require_admin):
    ks = KnowledgeStore(store.path)
    app.state.knowledge_store = ks

    def response(data, status_code=200):
        return JSONResponse(data, status_code=status_code, headers=headers)

    @app.get("/nexus-api/knowledge/overview", include_in_schema=False)
    async def knowledge_overview(request: Request, q: str = "", category: str = "", archived: bool = False):
        await require_admin(request)
        entries = await asyncio.to_thread(ks.list_entries, q=q[:120], category=category[:80], include_archived=archived)
        profile = await asyncio.to_thread(ks.get_profile)
        people = await asyncio.to_thread(ks.list_people)
        cats = sorted(set(DEFAULT_CATEGORIES) | {e["category"] for e in entries if e.get("category")})
        return response({
            "categories": cats,
            "stats": {
                "total_entries": len(entries),
                "people_count": len(people),
                "legacy_preserved": sum(1 for e in entries if e.get("legacy")),
            },
            "entries": entries,
            "profile": profile,
            "people": people,
        })

    @app.post("/nexus-api/knowledge/entries", include_in_schema=False)
    async def save_knowledge_entry(request: Request):
        await require_admin(request)
        form = await read_json(request, KnowledgeEntryForm, limit=32000)
        try:
            saved = await asyncio.to_thread(ks.save_entry, form)
        except ValueError as exc:
            raise ApiError(422, "invalid_knowledge", str(exc)) from None
        return response({"ok": True, "entry": saved})

    @app.delete("/nexus-api/knowledge/entries/{entry_id}", include_in_schema=False)
    async def delete_knowledge_entry(request: Request, entry_id: str):
        await require_admin(request)
        ok = await asyncio.to_thread(ks.delete_entry, entry_id)
        return response({"ok": ok, "deleted": ok})

    @app.post("/nexus-api/knowledge/entries/{entry_id}/rollback", include_in_schema=False)
    async def rollback_knowledge_entry(request: Request, entry_id: str):
        await require_admin(request)
        restored = await asyncio.to_thread(ks.rollback_entry, entry_id)
        if not restored:
            raise ApiError(404, "no_revision", "No previous revision available to roll back.")
        return response({"ok": True, "entry": restored})

    @app.put("/nexus-api/knowledge/profile", include_in_schema=False)
    async def save_knowledge_profile(request: Request):
        await require_admin(request)
        form = await read_json(request, ProfileForm, limit=16000)
        saved = await asyncio.to_thread(ks.save_profile, form)
        return response({"ok": True, "profile": saved})

    @app.post("/nexus-api/knowledge/people", include_in_schema=False)
    async def save_knowledge_person(request: Request):
        await require_admin(request)
        form = await read_json(request, PersonForm, limit=16000)
        saved = await asyncio.to_thread(ks.save_person, form)
        return response({"ok": True, "person": saved})

    @app.delete("/nexus-api/knowledge/people/{person_id}", include_in_schema=False)
    async def delete_knowledge_person(request: Request, person_id: str):
        await require_admin(request)
        ok = await asyncio.to_thread(ks.delete_person, person_id)
        return response({"ok": ok, "deleted": ok})

    @app.post("/nexus-api/knowledge/bulk-import", include_in_schema=False)
    async def bulk_import(request: Request):
        await require_admin(request)
        req = await read_json(request, BulkImportRequest, limit=64000)
        proposed = await asyncio.to_thread(ks.parse_bulk_text, req)
        if not req.commit:
            return response({"ok": True, "preview": True, "proposed": proposed})
        saved = []
        for item in proposed:
            saved.append(await asyncio.to_thread(ks.save_entry, KnowledgeEntryForm.model_validate({**item, "source": "bulk-import"})))
        return response({"ok": True, "preview": False, "saved_count": len(saved), "entries": saved})

    @app.post("/nexus-api/knowledge/test-retrieval", include_in_schema=False)
    async def test_retrieval(request: Request):
        await require_admin(request)
        req = await read_json(request, RetrievalTestRequest, limit=4000)
        res = await asyncio.to_thread(
            ks.retrieve_for_turn, req.query,
            profile=req.profile, allow_cloud=req.allow_cloud, budget_chars=req.budget_chars,
        )
        return response(res)

    return ks
