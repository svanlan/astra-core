"""Core-owned NEXUS administration state and bounded local knowledge lookup."""
from contextlib import closing, contextmanager
import hashlib
import json
import os
import re
import sqlite3
from typing import Literal
from uuid import uuid4

import httpx
from fastapi import Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .memory import timestamp
from .speech_text import clean_response

ADULT_JOKE_FALLBACK = (
    "My partner asked if I knew any good positions. I said chief financial officer pays well, but missionary has better benefits.",
    "My date said they loved a good innuendo. I told them I'd slip one in later.",
    "My partner asked me to talk dirty in bed. I said, ‘The sheets are overdue for a wash.’ Apparently I took that too literally.",
)


DEFAULT_ADULT_JOKE_WORDS = "dirty, durdy, adult, raunchy, nsfw, off-color"
JOKE_REQUEST = re.compile(
    r"(?:please[ ,]+)?(?:(?:can|could|would) you )?(?:tell|give) me "
    r"(?:a|one|another) (?:(?P<label>[a-z][a-z -]{0,39}) )?joke(?:[, ]+please)?"
)


def joke_phrase(text):
    return " ".join(text.casefold().split()).rstrip(".!?")


class Form(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Personality(Form):
    profile: Literal["family", "adult"] = "family"
    family_instructions: str = Field(default="", max_length=8000)
    adult_instructions: str = Field(default="", max_length=8000)
    verbosity: Literal["Concise", "Balanced", "Detailed"] = "Concise"
    humor: bool = True
    profanity: bool = True
    followups: bool = False
    adult_joke_words: str = Field(default=DEFAULT_ADULT_JOKE_WORDS, max_length=600)
    adult_joke_phrases: str = Field(default="", max_length=1600)
    adult_joke_fallback: bool = True

    @field_validator("adult_joke_words")
    @classmethod
    def validate_joke_words(cls, text):
        words = [joke_phrase(word) for word in text.split(",") if word.strip()]
        if len(words) > 24 or any(not re.fullmatch(r"[a-z][a-z -]{0,39}", word) for word in words):
            raise ValueError("Use up to 24 comma-separated words or short labels.")
        return ", ".join(dict.fromkeys(words))

    @field_validator("adult_joke_phrases")
    @classmethod
    def validate_joke_phrases(cls, text):
        lines = [joke_phrase(line) for line in text.splitlines() if line.strip()]
        if len(lines) > 20 or any(not line or len(line) > 120 for line in lines):
            raise ValueError("Use up to 20 phrases of 120 characters each.")
        return "\n".join(dict.fromkeys(lines))

    locale: Literal["en-US", "en-GB"] = "en-US"
    voice: str = Field(default="", max_length=64)
    speed: float = Field(default=1.05, ge=.65, le=1.5)


class Change(Form):
    revision: int = Field(ge=0)
    settings: Personality


class Revision(Form):
    revision: int = Field(ge=0)


class AdultPolicy(Form):
    enabled: bool


class DeviceProfile(Form):
    profile: Literal["family", "adult"]


class Unlock(Form):
    model_config = ConfigDict(extra="forbid")
    password: str = Field(min_length=1, max_length=256)


class Document(Form):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)
    revision: int = Field(default=0, ge=0)
    title: str = Field(min_length=1, max_length=120)
    category: str = Field(default="", max_length=80)
    tags: str = Field(default="", max_length=200)
    content: str = Field(min_length=1, max_length=16000)
    format: Literal["text", "markdown"] = "text"
    kind: Literal["reference", "jokes"] = "reference"
    access: Literal["family", "adult", "admin"] = "family"
    enabled: bool = True


    @field_validator("title", "category", "tags", mode="before")
    @classmethod
    def strip_metadata(cls, text):
        return text.strip() if isinstance(text, str) else text

    @field_validator("content")
    @classmethod
    def require_text(cls, text):
        if not text.strip():
            raise ValueError("Document content cannot be blank.")
        return text


class Preview(Form):
    text: str = Field(min_length=1, max_length=350)


class Conflict(Exception):
    pass


class AdminStore:
    def __init__(self, path, voice_config):
        self.path = path
        self.voices = tuple(v for v in ("af_bella", "bf_emma") if v in voice_config.voices) if (
            voice_config.tts_engine == "kokoro" and voice_config.shared_voice in {"af_bella", "bf_emma"}
        ) else ()
        self.defaults = Personality(profile="family",
                                    locale=voice_config.shared_voice_locale or "en-US",
                                    voice=voice_config.shared_voice if self.voices else "",
                                    speed=voice_config.shared_speed)
        self.schema = """
                CREATE TABLE IF NOT EXISTS recovery_maintenance(
                  id TEXT PRIMARY KEY, enabled INTEGER NOT NULL);
                CREATE TABLE IF NOT EXISTS recovery_settings(
                  id TEXT PRIMARY KEY, value INTEGER NOT NULL);
                CREATE TABLE IF NOT EXISTS service_credentials(
                  service TEXT PRIMARY KEY, description TEXT NOT NULL, kind TEXT NOT NULL,
                  created TEXT NOT NULL, modified TEXT NOT NULL, ciphertext BLOB NOT NULL);
                CREATE TABLE IF NOT EXISTS infrastructure_monitor(
                  id TEXT PRIMARY KEY, enabled INTEGER NOT NULL DEFAULT 1, interval INTEGER NOT NULL DEFAULT 180,
                  last_success TEXT, last_failure TEXT);
                CREATE TABLE IF NOT EXISTS personality(
                  revision INTEGER PRIMARY KEY, settings TEXT NOT NULL, modified TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS documents(
                  id TEXT PRIMARY KEY, revision INTEGER NOT NULL, entry TEXT NOT NULL,
                  created TEXT NOT NULL, modified TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS audit(
                  id INTEGER PRIMARY KEY, action TEXT NOT NULL, target TEXT NOT NULL, modified TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS jokes(
                  id TEXT PRIMARY KEY, last_used TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS adult_policy(
                  id INTEGER PRIMARY KEY CHECK(id=1), enabled INTEGER NOT NULL CHECK(enabled IN (0,1)));
                CREATE TABLE IF NOT EXISTS persistent_adult_devices(id TEXT PRIMARY KEY);
                CREATE TABLE IF NOT EXISTS adult_browser_devices(id TEXT PRIMARY KEY);
                CREATE TABLE IF NOT EXISTS adult_browser_catalog(
                    id INTEGER PRIMARY KEY CHECK(id=1), revision INTEGER NOT NULL, sites TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS incidents(
                  incident_id TEXT PRIMARY KEY, dedup_key TEXT NOT NULL, component_id TEXT NOT NULL,
                  host TEXT NOT NULL, category TEXT NOT NULL, severity TEXT NOT NULL, state TEXT NOT NULL,
                  first_detected_at TEXT NOT NULL, last_observed_at TEXT NOT NULL, resolved_at TEXT,
                  occurrence_count INTEGER NOT NULL DEFAULT 1, event_seq INTEGER NOT NULL DEFAULT 1,
                  latest_event_id TEXT NOT NULL, payload TEXT NOT NULL);
                CREATE INDEX IF NOT EXISTS incidents_state_idx ON incidents(state, last_observed_at);
                CREATE INDEX IF NOT EXISTS incidents_dedup_idx ON incidents(dedup_key, state);
                CREATE TABLE IF NOT EXISTS incident_events(
                  seq INTEGER PRIMARY KEY AUTOINCREMENT, event_id TEXT UNIQUE NOT NULL,
                  incident_id TEXT NOT NULL, event_type TEXT NOT NULL, from_state TEXT,
                  to_state TEXT NOT NULL, severity TEXT NOT NULL, created_at TEXT NOT NULL, payload TEXT NOT NULL);
                CREATE INDEX IF NOT EXISTS incident_events_inc_idx ON incident_events(incident_id, seq);
                CREATE TABLE IF NOT EXISTS mobile_feed_meta(
                  id INTEGER PRIMARY KEY CHECK(id=1), instance TEXT NOT NULL);
                INSERT OR IGNORE INTO mobile_feed_meta VALUES(1,lower(hex(randomblob(16))));
                CREATE TABLE IF NOT EXISTS autonomy_snapshots(
                  snapshot_id TEXT PRIMARY KEY, service TEXT NOT NULL, kind TEXT NOT NULL,
                  created_at TEXT NOT NULL, rolled_back_at TEXT, payload TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS autonomy_exceptions(
                  service TEXT NOT NULL, media_id INTEGER NOT NULL, title TEXT NOT NULL,
                  profile_name TEXT NOT NULL, created_at TEXT NOT NULL, PRIMARY KEY(service, media_id));
            """

    @contextmanager
    def connection(self):
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            pass
        else:
            os.close(fd)
        with closing(sqlite3.connect(self.path, timeout=3)) as db:
            db.executescript(self.schema)
            db.row_factory = sqlite3.Row
            with db:
                yield db

    def settings(self, db=None):
        if db is None:
            if not self.path.exists():
                return 0, self.defaults
            with self.connection() as db:
                return self.settings(db)
        row = db.execute("SELECT * FROM personality ORDER BY revision DESC LIMIT 1").fetchone()
        settings = Personality.model_validate_json(row["settings"]) if row else self.defaults
        settings = settings.model_copy(update={"profile": "family"})
        if settings.voice not in self.voices:
            settings = settings.model_copy(update={"voice": self.defaults.voice, "speed": self.defaults.speed})
        return (row["revision"] if row else 0), settings

    def save(self, revision, settings=None):
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            current, _ = self.settings(db)
            if revision != current:
                raise Conflict
            action = "personality.save"
            if settings is None:
                previous = db.execute("SELECT settings FROM personality WHERE revision=?", (current - 1,)).fetchone()
                settings = Personality.model_validate_json(previous[0]) if previous else self.defaults
                action = "personality.rollback"
            settings = settings.model_copy(update={"profile": "family"})
            if settings.voice and settings.voice not in self.voices:
                raise ValueError("This voice is unavailable on this Core.")
            now = timestamp()
            db.execute("INSERT INTO personality VALUES(?,?,?)", (current + 1, settings.model_dump_json(), now))
            db.execute("INSERT INTO audit(action,target,modified) VALUES(?,?,?)", (action, str(current + 1), now))

    @staticmethod
    def _adult_enabled(db):
        row = db.execute("SELECT enabled FROM adult_policy WHERE id=1").fetchone()
        return bool(row and row[0])

    def policy(self):
        if not self.path.exists():
            return False, set()
        with self.connection() as db:
            return self._adult_enabled(db), {row[0] for row in db.execute("SELECT id FROM persistent_adult_devices")}

    def effective(self, terminal):
        if not self.path.exists():
            return 0, self.defaults
        with self.connection() as db:
            db.execute("BEGIN")
            revision, settings = self.settings(db)
            if not self._adult_enabled(db):
                return revision, settings
            row = db.execute("SELECT 1 FROM persistent_adult_devices WHERE id=?", (terminal,)).fetchone()
            if row:
                settings = settings.model_copy(update={"profile": "adult"})
            return revision, settings

    def set_adult_policy(self, enabled):
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("INSERT OR REPLACE INTO adult_policy VALUES(1,?)", (int(enabled),))
            action = "adult.enable" if enabled else "adult.disable"
            db.execute("INSERT INTO audit(action,target,modified) VALUES(?,?,?)", (action, "policy", timestamp()))

    def change_device(self, terminal, form):
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            if form.profile == "family":
                db.execute("DELETE FROM persistent_adult_devices WHERE id=?", (terminal,))
            else:
                if not self._adult_enabled(db):
                    raise ValueError("Enable adult profiles before assigning a device.")
                db.execute("INSERT OR IGNORE INTO persistent_adult_devices VALUES(?)", (terminal,))
            db.execute("INSERT INTO audit(action,target,modified) VALUES(?,?,?)",
                       ("device.profile." + form.profile, terminal, timestamp()))

    def list_documents(self, query=""):
        if not self.path.exists():
            return []
        with self.connection() as db:
            rows = db.execute("SELECT id,revision,entry,created,modified FROM documents ORDER BY modified DESC LIMIT 250")
            result = []
            for row in rows:
                item = json.loads(row["entry"])
                if query.casefold() in " ".join(item[k] for k in ("title", "content", "category", "tags")).casefold():
                    result.append({**item, **{key: row[key] for key in ("id", "revision", "created", "modified")}})
            return result

    def write_document(self, identifier, revision, document=None):
        now = timestamp()
        committed = None
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT revision,created FROM documents WHERE id=?", (identifier,)).fetchone()
            if (row["revision"] if row else 0) != revision:
                raise Conflict
            if document is None:
                if not row:
                    raise Conflict
                db.execute("DELETE FROM documents WHERE id=?", (identifier,))
            else:
                if not row and db.execute("SELECT count(*) FROM documents").fetchone()[0] >= 250:
                    raise ValueError("The library supports up to 250 documents.")
                if re.search(r"(?im)^\s*(?:password|api[_ -]?key|private[_ -]?key|access[_ -]?token)\s*[:=]\s*\S|-----BEGIN .*PRIVATE KEY-----", document.content):
                    raise ValueError("Keep credentials outside the Knowledge Library.")
                saved = document.model_dump(exclude={"revision"})
                created = row["created"] if row else now
                db.execute("INSERT OR REPLACE INTO documents VALUES(?,?,?,?,?)",
                           (identifier, revision + 1, json.dumps(saved), created, now))
                committed = {**saved, "id": identifier, "revision": revision + 1,
                             "created": created, "modified": now}
            action = "document.save" if document else "document.delete"
            db.execute("INSERT INTO audit(action,target,modified) VALUES(?,?,?)", (action, identifier, now))
        return committed

    def audit(self, limit=20):
        with self.connection() as db:
            return [dict(row) for row in db.execute(
                "SELECT action,target,modified FROM audit ORDER BY id DESC LIMIT ?", (max(1, min(int(limit), 100)),)
            )]

    def reference(self, text, profile, settings=None):
        settings = settings or self.settings()[1]
        query = text.casefold().strip()
        phrase = joke_phrase(text)
        match = JOKE_REQUEST.fullmatch(phrase)
        label = match["label"] if match else None
        adult_joke = bool(phrase in settings.adult_joke_phrases.splitlines() or
                          label and label in settings.adult_joke_words.split(", "))
        joke = adult_joke or bool(match and not label)
        if adult_joke and profile != "adult":
            return ""
        # Explicit lookup or a matching named reference. Deliver source excerpts without executing their contents.
        documents = [item for item in self.list_documents() if item["enabled"] and
                     item["access"] in ({"family", "adult"} if profile == "adult" else {"family"})]
        if joke:
            candidates = {}
            for item in documents:
                if item["kind"] != "jokes" or (adult_joke and item["access"] != "adult"):
                    continue
                for entry in re.split(r"\n\s*\n", item["content"]):
                    text = clean_response(entry)
                    if 0 < len(text) <= 850:
                        candidates[hashlib.sha256(text.encode()).hexdigest()] = text
            if not candidates and adult_joke and profile == "adult" and settings.adult_joke_fallback:
                candidates = {hashlib.sha256(entry.encode()).hexdigest(): entry for entry in ADULT_JOKE_FALLBACK}
            if candidates:
                with self.connection() as db:
                    db.execute("BEGIN IMMEDIATE")
                    recent = {row["id"]: row["last_used"] for row in db.execute("SELECT * FROM jokes")}
                    choice = min(candidates, key=lambda key: recent.get(key, ""))
                    db.execute("INSERT OR REPLACE INTO jokes VALUES(?,?)", (choice, timestamp()))
                    db.execute("DELETE FROM jokes WHERE id NOT IN (SELECT id FROM jokes ORDER BY last_used DESC LIMIT 250)")
                return candidates[choice]
            return ""
        references = [item for item in documents if item["kind"] == "reference"]
        matches = [item for item in references if re.search(r"(?<!\w)" + re.escape(item["title"].casefold()) + r"(?!\w)", query)]
        if not matches and query.startswith("knowledge:"):
            term = query.removeprefix("knowledge:").strip()
            matches = [item for item in references if term and any(term in item[key].casefold() for key in ("title","tags","category"))]
            if not matches:
                return "I found no matching reference in the Knowledge Library."
        if matches:
            item = max(matches, key=lambda doc: len(doc["title"]))
            content = item["content"][:750]
            if len(item["content"]) > 750:
                content = content.rsplit(" ", 1)[0] + "…"
            return f"From the saved reference {item['title']}: {content}"
        return ""


async def terminal_session(request, operation="status", payload=None):
    token = request.cookies.get("astra_terminal_session", "")
    cookies = {"astra_terminal_session": token} if re.fullmatch(r"[A-Za-z0-9_-]{43}", token) else None
    if operation == "status" and not cookies:
        return 200, {"unlocked": False}, None
    try:
        async with httpx.AsyncClient(trust_env=False, timeout=5, follow_redirects=False) as client:
            url = "http://127.0.0.1:8767/api/" + operation
            if operation == "status":
                reply = await client.get(url, cookies=cookies)
            else:
                reply = await client.post(url, json=payload, cookies=cookies,
                                          headers={"Origin": "http://127.0.0.1:8767"})
            data = reply.json()
            return reply.status_code, {"unlocked": data.get("unlocked") is True,
                                       "remaining": data.get("remaining", 0)}, reply.headers.get("set-cookie")
    except (httpx.HTTPError, ValueError):
        return 503, {"unlocked": False}, None


async def terminal_unlocked(request):
    status, data, _ = await terminal_session(request)
    return status == 200 and data["unlocked"]


def install_admin_routes(app, store, config, router, allowed, headers, read_json, ApiError, synthesize, terminals, identity, lighting=None, recognizer=None, speech_gate=None):
    import asyncio

    def check_origin(request):
        if not allowed(request) or (request.method != "GET" and
                request.headers.get("origin") != "http://127.0.0.1:8766"):
            raise ApiError(404, "unavailable", "NEXUS administration is unavailable here.")
    async def require(request):
        check_origin(request)
        if not await terminal_unlocked(request):
            raise ApiError(401, "locked", "NEXUS is locked. Unlock it and retry. Unsaved edits are kept here.")

    async def session_reply(request, operation, payload=None):
        check_origin(request)
        status, data, cookie = await terminal_session(request, operation, payload)
        if status != 200:
            messages = {401: "Master password rejected or session locked.",
                        429: "Too many password attempts. Wait five minutes.",
                        503: "NEXUS authentication service unavailable."}
            raise ApiError(status, "session", messages.get(status, "Could not update the NEXUS session."))
        reply = JSONResponse(data, headers=headers)
        if cookie:
            reply.headers["Set-Cookie"] = cookie
        return reply

    @app.get("/nexus-admin/session")
    async def session_status(request: Request):
        return await session_reply(request, "status")

    @app.post("/nexus-admin/session")
    async def session_unlock(request: Request):
        check_origin(request)
        form = await read_json(request, Unlock)
        return await session_reply(request, "unlock", form.model_dump())

    @app.post("/nexus-admin/session/extend")
    async def session_extend(request: Request):
        return await session_reply(request, "extend")

    @app.delete("/nexus-admin/session")
    async def session_lock(request: Request):
        return await session_reply(request, "lock")


    def response(data):
        return JSONResponse(data, headers=headers)

    async def state():
        revision, settings = await asyncio.to_thread(store.settings)
        enabled, grants = await asyncio.to_thread(store.policy)
        devices = [{"id": str(key), "name": terminal.name,
                    "assigned": "adult" if str(key) in grants else "family",
                    "active": "adult" if enabled and str(key) in grants else "family"}
                   for key, (terminal, _) in tuple(terminals.items())]
        return response({"revision": revision, "settings": settings.model_dump(),
                         "adult_allowed": enabled, "devices": devices, "voices": store.voices,
                         "engine": config.tts_engine, "audit": await asyncio.to_thread(store.audit)})

    async def commit(operation, *args):
        try:
            return await asyncio.to_thread(operation, *args)
        except Conflict:
            raise ApiError(409, "revision_conflict", "This changed since you loaded it. Reload before saving.") from None
        except ValueError as error:
            raise ApiError(422, "invalid_settings", str(error)) from None

    from .nexus_backup import install as install_backup
    install_backup(app, require, response, ApiError)

    from .infrastructure import install as install_infrastructure
    install_infrastructure(app, require, response, read_json, ApiError, app.state.infrastructure)

    from .nexus_vault import install as install_vault
    install_vault(app, app.state.vault, app.state.infrastructure, require, response, read_json, ApiError)

    from .nexus_recovery import install as install_recovery
    install_recovery(app, store, require, response, read_json, ApiError)

    from .incidents import install as install_incidents
    install_incidents(app, store, app.state.infrastructure, require, response, ApiError)
    app.state.infrastructure.on_snapshot = app.state.incidents.sync

    from .media_autonomy import install as install_autonomy
    install_autonomy(app, store, app.state.infrastructure, app.state.vault, require, response, ApiError)
    app.state.infrastructure.on_autonomy = app.state.media_autonomy.audit_and_remediate

    from .nexus_media import MediaManager, install as install_media
    media_mgr = MediaManager(app.state.vault, store)
    app.state.media_manager = media_mgr
    install_media(app, media_mgr, require, response, read_json, ApiError)

    from .adult_browser import install
    install(app, store, terminals, identity, require, commit, response, read_json, ApiError, Form)

    @app.post("/nexus-admin/home/light")
    async def home_light(request: Request):
        from .home.client import HomeError
        from .home.models import Control
        await require(request)
        if lighting is None:
            raise ApiError(503, "ha_unavailable", "Home Assistant is unavailable.")
        command = await read_json(request, Control)
        if len(command.entities) != 1 or command.change.action not in {"on", "off"}:
            raise ApiError(422, "invalid_light_action", "Select one light and On or Off.")
        try:
            result = await lighting.control("nexus", command)
        except HomeError as error:
            raise ApiError(error.status, error.code, error.message) from None
        return response({"status": result.status})

    @app.get("/nexus-admin/personality")
    async def personality(request: Request):
        await require(request)
        return await state()

    @app.put("/nexus-admin/personality")
    async def save_personality(request: Request):
        await require(request)
        form = await read_json(request, Change, limit=100000)
        await commit(store.save, form.revision, form.settings)
        return await state()

    @app.put("/nexus-admin/personality/adult")
    async def adult_policy(request: Request):
        await require(request)
        form = await read_json(request, AdultPolicy)
        await commit(store.set_adult_policy, form.enabled)
        return await state()

    @app.post("/nexus-admin/audio/preview")
    async def audio_preview(request: Request):
        from pydantic import RootModel
        from .audio_endpoints import Destination, RoomGroup
        await require(request)
        target = (await read_json(request, RootModel[Destination | RoomGroup])).root
        return JSONResponse(app.state.audio_endpoints.preview(target), headers=headers)

    @app.put("/nexus-admin/personality/devices/{terminal}")
    async def device_profile(request: Request, terminal: str):
        await require(request)
        if terminal not in {str(key) for key in terminals}:
            raise ApiError(404, "unknown_device", "This terminal has not registered with Core.")
        form = await read_json(request, DeviceProfile)
        await commit(store.change_device, terminal, form)
        return await state()

    @app.get("/nexus-admin/personality/prompt/{terminal}")
    async def effective_prompt(request: Request, terminal: str):
        await require(request)
        if terminal not in {str(key) for key in terminals}:
            raise ApiError(404, "unknown_device", "This terminal has not registered with Core.")
        _, current = await asyncio.to_thread(store.effective, terminal)
        return response({"profile": current.profile, "prompt": router.personality_prompt(
            {"verbosity": current.verbosity}, True, current.locale, current, redact=True)})

    @app.post("/nexus-admin/personality/rollback")
    async def rollback(request: Request):
        await require(request)
        form = await read_json(request, Revision)
        await commit(store.save, form.revision)
        return await state()

    @app.post("/nexus-admin/preview")
    async def preview(request: Request):
        await require(request)
        form = await read_json(request, Preview)
        _, current = await asyncio.to_thread(store.settings)
        preferences = {"mode":"LOCAL_ONLY", "cloud_allowed":False, "verbosity":current.verbosity}
        answer = await router.answer(preferences, [], form.text, False, spoken=True, personality=current)
        return response({"text":clean_response(answer.text)})

    @app.post("/nexus-admin/voice-preview")
    async def voice_preview(request: Request):
        await require(request)
        form = await read_json(request, Preview)
        return await synthesize(form.text)

    @app.get("/nexus-admin/documents")
    async def documents(request: Request, q: str = ""):
        await require(request)
        rows = await asyncio.to_thread(store.list_documents, q[:120])
        return response({"items": rows})

    @app.put("/nexus-admin/documents/{identifier}")
    async def save_document(request: Request, identifier: str):
        await require(request)
        if identifier != "new" and not re.fullmatch(r"[a-f0-9]{32}", identifier):
            raise ApiError(404, "not_found", "Unknown document.")
        form = await read_json(request, Document, limit=80000)
        identifier = uuid4().hex if identifier == "new" else identifier
        saved = await commit(store.write_document, identifier, form.revision, form)
        return response({"id": identifier, "document": saved})

    @app.delete("/nexus-admin/documents/{identifier}")
    async def delete_document(request: Request, identifier: str):
        await require(request)
        if not re.fullmatch(r"[a-f0-9]{32}", identifier):
            raise ApiError(404, "not_found", "Unknown document.")
        form = await read_json(request, Revision)
        await commit(store.write_document, identifier, form.revision)
        return response({"id": identifier})

    from .nexus_actions import install_nexus_actions
    install_nexus_actions(
        app, store, config, router, allowed, headers, read_json, ApiError,
        synthesize, lighting, require, check_origin, recognizer=recognizer, speech_gate=speech_gate,
    )

    from .nexus_registry import install_nexus_platform
    install_nexus_platform(
        app, store, router, headers, ApiError, check_origin, require,
        lighting, terminals, app.state.infrastructure,
    )
    from .channels import install_channels
    install_channels(app, router.config.db.with_name("channels.sqlite3"), config.household_timezone,
                     identity, require, read_json, ApiError, headers)
    from .nexus_media_ops import install_nexus_media_ops
    install_nexus_media_ops(
        app, media_mgr, headers, ApiError, check_origin, require,
        lighting, app.state.infrastructure, app.state.vault,
    )
    from .nexus_infra_ops import install_nexus_infra_ops
    install_nexus_infra_ops(
        app, store, router, headers, ApiError, check_origin, require,
        app.state.infrastructure, media_mgr, terminals,
    )
    from .relay import install_relay
    from .memory_ext import Store as RelayMemory
    install_relay(app, store, terminals, store, RelayMemory(router.config.db), identity, read_json, ApiError,
                  check_origin, require, config.household_timezone)

    from .ota import install_ota
    install_ota(app, store, terminals, check_origin, require, ApiError)

    from .junior import install_junior_routes
    install_junior_routes(
        app, store.path, terminals, identity, require, ApiError,
        tz_name=config.household_timezone, synthesize=synthesize, settings_store=store,
    )

    from .kids_web_routes import install_kids_web_routes
    install_kids_web_routes(app, store, router, terminals, lighting, ApiError)

    from .nexus_knowledge import install_nexus_knowledge
    ks = install_nexus_knowledge(
        app, store, headers, read_json, ApiError, check_origin, require,
    )
    from .nexus_memory_jobs import install_nexus_memory_jobs
    install_nexus_memory_jobs(
        app, store, ks, headers, read_json, ApiError, check_origin, require,
    )
    from .nexus_calendar import install_nexus_calendar
    install_nexus_calendar(
        app, store, app.state.vault, headers, read_json, ApiError, check_origin, require,
        default_tz=config.household_timezone,
    )
    from .nexus_school import install_nexus_school
    install_nexus_school(
        app, store, headers, read_json, ApiError, check_origin, require,
        default_tz=config.household_timezone,
    )
    from .nexus_briefing import install_nexus_briefing
    install_nexus_briefing(
        app, store, headers, read_json, ApiError, check_origin, require,
        default_tz=config.household_timezone,
    )
    from .nexus_exec import install_nexus_exec
    install_nexus_exec(
        app, store, headers, read_json, ApiError, check_origin, require,
        identity, app.state.infrastructure,
    )
    from .nexus_brokers import install_nexus_brokers
    from .cortex import install_cortex
    install_cortex(app, store, store, router, identity, read_json, ApiError, check_origin, require)
    from .clock import install_clock
    install_clock(app, router, identity, read_json, ApiError, config.household_timezone, check_origin, require)
    install_nexus_brokers(
        app, store, headers, read_json, ApiError, check_origin, require,
        app.state.infrastructure,
    )
    from .nexus_sentinel import install_nexus_sentinel
    install_nexus_sentinel(
        app, store, lighting, terminals, headers, read_json, ApiError, check_origin, require,
    )
    from .nexus_ioc import install_nexus_ioc
    install_nexus_ioc(
        app, store, app.state.infrastructure, terminals, router, headers, read_json, ApiError, check_origin, require,
    )
    from .nexus_autonomy_ops import install_nexus_autonomy_ops
    install_nexus_autonomy_ops(
        app, store, app.state.infrastructure, media_mgr, headers, read_json, ApiError, check_origin, require,
    )
    from .nexus_reliability import install_nexus_reliability
    install_nexus_reliability(
        app, store, app.state.infrastructure, headers, read_json, ApiError, check_origin, require,
    )

    @app.get("/nexus-admin/audit")
    async def audit_log(request: Request, limit: int = 80, q: str = "", category: str = "", target: str = "", risk_tier: str = "", status: str = "", date_from: str = "", date_to: str = ""):
        await require(request)
        rows = await asyncio.to_thread(
            app.state.nexus_audit.query_audit,
            q=q[:120], category=category[:40], target=target[:120],
            risk_tier=risk_tier[:24], status=status[:24],
            date_from=date_from[:32], date_to=date_to[:32], limit=limit,
        )
        return response({"items": rows})
