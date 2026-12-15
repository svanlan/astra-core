"""ASTRA-KIDS <-> Dad (ATLAS & VANGUARD) two-way messaging & voice notes."""
from __future__ import annotations

import base64
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import time
from uuid import uuid4, uuid5, NAMESPACE_DNS

from fastapi import Request
from fastapi.responses import FileResponse, JSONResponse


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class JuniorMessageStore:
    def __init__(self, junior):
        self.junior = junior
        self.audio_dir = Path(junior.storage_dir) / "messages"
        self.audio_dir.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _init_schema(self):
        with self.junior._db() as db:
            db.execute(
                """CREATE TABLE IF NOT EXISTS junior_messages (
                    id TEXT PRIMARY KEY,
                    sender TEXT NOT NULL,
                    sender_name TEXT NOT NULL,
                    text TEXT NOT NULL DEFAULT '',
                    audio_file TEXT NOT NULL DEFAULT '',
                    audio_mime TEXT NOT NULL DEFAULT 'audio/wav',
                    duration_ms INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    seen_by_parent INTEGER NOT NULL DEFAULT 0,
                    seen_by_kid INTEGER NOT NULL DEFAULT 0
                )"""
            )

    def create(
        self,
        *,
        sender: str,
        sender_name: str,
        text: str = "",
        audio_bytes: bytes | None = None,
        audio_mime: str = "audio/wav",
        duration_ms: int = 0,
    ) -> dict:
        mid = "jmsg_" + uuid4().hex[:14]
        clean_sender = "dad" if str(sender).lower() == "dad" else "kid"
        clean_name = str(sender_name or ("Dad" if clean_sender == "dad" else "Jensen")).strip()[:48]
        clean_text = str(text or "").strip()[:320]
        audio_file = ""
        clean_mime = "audio/wav"
        if audio_bytes:
            if len(audio_bytes) > 2 * 1024 * 1024:
                raise ValueError("Voice message exceeds 2 MB limit.")
            ext = ".wav"
            m = str(audio_mime or "").lower()
            if "mp4" in m or "m4a" in m:
                ext, clean_mime = ".m4a", "audio/mp4"
            elif "webm" in m:
                ext, clean_mime = ".webm", "audio/webm"
            elif "mpeg" in m or "mp3" in m:
                ext, clean_mime = ".mp3", "audio/mpeg"
            audio_file = f"{mid}{ext}"
            (self.audio_dir / audio_file).write_bytes(audio_bytes)
        stamp = _now_iso()
        seen_parent = 1 if clean_sender == "dad" else 0
        seen_kid = 1 if clean_sender == "kid" else 0
        with self.junior._db() as db:
            db.execute(
                """INSERT INTO junior_messages
                   (id, sender, sender_name, text, audio_file, audio_mime, duration_ms, created_at, seen_by_parent, seen_by_kid)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (
                    mid, clean_sender, clean_name, clean_text, audio_file,
                    clean_mime, max(0, min(120000, int(duration_ms or 0))),
                    stamp, seen_parent, seen_kid,
                ),
            )
            # Prune old messages beyond 60
            old = db.execute(
                "SELECT id, audio_file FROM junior_messages ORDER BY created_at DESC LIMIT -1 OFFSET 60"
            ).fetchall()
            for r in old:
                if r["audio_file"]:
                    (self.audio_dir / r["audio_file"]).unlink(missing_ok=True)
                db.execute("DELETE FROM junior_messages WHERE id=?", (r["id"],))
        return self.get(mid)

    def _serialize(self, row) -> dict:
        has_audio = bool(row["audio_file"] and (self.audio_dir / row["audio_file"]).is_file())
        mid = row["id"]
        return {
            "id": mid,
            "sender": row["sender"],
            "sender_name": row["sender_name"],
            "text": row["text"],
            "has_audio": has_audio,
            "audio_mime": row["audio_mime"] if has_audio else "",
            "duration_ms": int(row["duration_ms"] or 0),
            "kids_audio_url": f"/kids-api/messages/{mid}/audio" if has_audio else "",
            "relay_audio_url": f"/v1/relay/kids-audio/{mid}" if has_audio else "",
            "created_at": row["created_at"],
            "seen_by_parent": bool(row["seen_by_parent"]),
            "seen_by_kid": bool(row["seen_by_kid"]),
        }

    def get(self, msg_id: str) -> dict | None:
        with self.junior._db() as db:
            row = db.execute("SELECT * FROM junior_messages WHERE id=?", (str(msg_id),)).fetchone()
        return self._serialize(row) if row else None

    def list_messages(self, limit: int = 25) -> list[dict]:
        with self.junior._db() as db:
            rows = db.execute(
                "SELECT * FROM junior_messages ORDER BY created_at DESC LIMIT ?",
                (max(1, min(60, int(limit))),),
            ).fetchall()
        return [self._serialize(r) for r in rows]

    def latest_unseen_for_parent(self) -> dict | None:
        with self.junior._db() as db:
            row = db.execute(
                "SELECT * FROM junior_messages WHERE sender='kid' AND seen_by_parent=0 ORDER BY created_at DESC LIMIT 1"
            ).fetchone()
        return self._serialize(row) if row else None

    def latest_unseen_for_kid(self) -> dict | None:
        with self.junior._db() as db:
            row = db.execute(
                "SELECT * FROM junior_messages WHERE sender='dad' AND seen_by_kid=0 ORDER BY created_at DESC LIMIT 1"
            ).fetchone()
        return self._serialize(row) if row else None

    def unseen_counts(self) -> tuple[int, int]:
        with self.junior._db() as db:
            p = db.execute("SELECT count(*) FROM junior_messages WHERE sender='kid' AND seen_by_parent=0").fetchone()[0]
            k = db.execute("SELECT count(*) FROM junior_messages WHERE sender='dad' AND seen_by_kid=0").fetchone()[0]
        return int(p), int(k)

    def mark_seen(self, role: str, msg_id: str | None = None):
        col = "seen_by_parent" if role == "parent" else "seen_by_kid"
        sender = "kid" if role == "parent" else "dad"
        with self.junior._db() as db:
            if msg_id:
                db.execute(f"UPDATE junior_messages SET {col}=1 WHERE id=?", (str(msg_id),))
            else:
                db.execute(f"UPDATE junior_messages SET {col}=1 WHERE sender=? AND {col}=0", (sender,))

    def audio_path(self, msg_id: str) -> tuple[Path, str] | None:
        if not re.fullmatch(r"jmsg_[a-f0-9]{14}", str(msg_id or "")):
            return None
        with self.junior._db() as db:
            row = db.execute("SELECT audio_file, audio_mime FROM junior_messages WHERE id=?", (msg_id,)).fetchone()
        if not row or not row["audio_file"]:
            return None
        p = self.audio_dir / row["audio_file"]
        return (p, row["audio_mime"] or "audio/wav") if p.is_file() else None

    def snapshot_for_mobile_push(self) -> list[dict]:
        """Compact recent kid messages exported to FILES Web Push dispatcher."""
        with self.junior._db() as db:
            rows = db.execute(
                "SELECT id, sender_name, text, audio_file, created_at FROM junior_messages WHERE sender='kid' ORDER BY created_at DESC LIMIT 10"
            ).fetchall()
        out = []
        for r in rows:
            out.append({
                "id": r["id"],
                "sender_name": r["sender_name"],
                "text": (r["text"] or "")[:200],
                "has_audio": bool(r["audio_file"]),
                "created_at": r["created_at"],
            })
        return out


def _decode_audio_b64(raw: str | None) -> bytes | None:
    if not raw:
        return None
    s = str(raw).strip()
    if "," in s and s.lower().startswith("data:"):
        s = s.split(",", 1)[1]
    try:
        return base64.b64decode(s, validate=False)
    except Exception:
        return None


def _queue_terminal_notification(junior, terminals: dict, command: str, payload: dict, *, target_kids_mode: bool) -> list[str]:
    delivered = []
    stamp = _now_iso()
    expiry = datetime.fromtimestamp(time.time() + 300, timezone.utc).isoformat(timespec="seconds")
    modes = junior.all_modes()
    for tid, (term, _) in list(terminals.items()):
        tname = str(getattr(term, "name", tid) or tid).strip()
        if str(tid) == "mobile-terminal" or tname.upper() == "VANGUARD":
            continue
        if command == "kids_message" and tname.upper() != "ATLAS":
            continue
        is_kids = (modes.get(str(tid), {}).get("mode") == "kids")
        if is_kids != target_kids_mode:
            continue
        with junior._db() as db:
            db.execute(
                "INSERT INTO terminal_commands(id, terminal_id, command, args_json, status, created_at, expires_at) VALUES(?,?,?,?, 'queued', ?, ?)",
                ("tcmd_" + uuid4().hex[:12], str(tid), command, json.dumps(payload), stamp, expiry),
            )
        delivered.append(tname)
    return delivered


def dispatch_kid_message(
    msg_store: JuniorMessageStore,
    junior,
    terminals: dict,
    *,
    text: str = "",
    audio_bytes: bytes | None = None,
    audio_mime: str = "audio/wav",
    duration_ms: int = 0,
    source_label: str = "iPad",
) -> dict:
    prof = junior.get_profile(include_pin=False)
    child = str(prof.get("child_name") or "Jensen").strip() or "Jensen"
    clean = str(text or "").strip()[:240]
    if not clean:
        clean = f"{child} sent you a voice message!" if audio_bytes else f"{child} wants to talk to you from {source_label}!"
    saved = msg_store.create(
        sender="kid",
        sender_name=child,
        text=clean,
        audio_bytes=audio_bytes,
        audio_mime=audio_mime,
        duration_ms=duration_ms,
    )
    payload = {
        "id": saved["id"],
        "child_name": child,
        "text": saved["text"],
        "has_audio": saved["has_audio"],
        "audio_url": saved["relay_audio_url"],
        "source": source_label,
        "created_at": saved["created_at"],
    }
    atlas_targets = _queue_terminal_notification(junior, terminals, "kids_message", payload, target_kids_mode=False)
    delivered = list(dict.fromkeys([*atlas_targets, "VANGUARD"]))
    return {
        "ok": True,
        "item": saved,
        "delivered_to": delivered,
        "message": "Message sent to Dad.",
    }


def dispatch_dad_reply(
    msg_store: JuniorMessageStore,
    junior,
    terminals: dict,
    *,
    sender_name: str = "Dad",
    text: str = "",
    audio_bytes: bytes | None = None,
    audio_mime: str = "audio/wav",
    duration_ms: int = 0,
) -> dict:
    clean = str(text or "").strip()[:240]
    if not clean and not audio_bytes:
        raise ValueError("Please record a voice message or type a reply.")
    if not clean:
        clean = "Voice message from Dad!"
    msg_store.mark_seen("parent")
    saved = msg_store.create(
        sender="dad",
        sender_name=sender_name or "Dad",
        text=clean,
        audio_bytes=audio_bytes,
        audio_mime=audio_mime,
        duration_ms=duration_ms,
    )
    payload = {
        "id": saved["id"],
        "sender_name": saved["sender_name"],
        "text": saved["text"],
        "has_audio": saved["has_audio"],
        "audio_url": saved["relay_audio_url"],
        "created_at": saved["created_at"],
    }
    kids_targets = _queue_terminal_notification(junior, terminals, "kids_dad_reply", payload, target_kids_mode=True)
    return {
        "ok": True,
        "item": saved,
        "delivered_to": list(dict.fromkeys(["iPad", *kids_targets])),
        "message": "Voice reply sent to Jensen!",
    }


def install_junior_message_routes(app, junior, terminals: dict, identity, require_lan, ApiError):
    msg_store = JuniorMessageStore(junior)
    app.state.junior_messages = msg_store

    # ---- Parent / Terminal / Vanguard Bridge endpoints (under /v1/relay/ so Vanguard bridge already allows them!) ----
    def parent_recipient(tid):
        tid = tid[0] if isinstance(tid, tuple) else tid
        if str(tid) == str(uuid5(NAMESPACE_DNS, "astra-mobile-terminal.local")):
            return True
        term = terminals.get(tid, (None, None))[0]
        return str(getattr(term, "name", "")).strip().upper() == "ATLAS" and junior.get_mode(tid) != "kids"

    @app.get("/v1/relay/kids-messages", include_in_schema=False)
    async def relay_kids_messages(request: Request):
        parent = parent_recipient(await identity(request))
        unseen_p, unseen_k = msg_store.unseen_counts()
        return JSONResponse({
            "ok": True,
            "unseen_from_kid": unseen_p if parent else 0,
            "unseen_from_dad": unseen_k,
            "latest_unseen": msg_store.latest_unseen_for_parent() if parent else None,
            "latest_from_dad": msg_store.latest_unseen_for_kid(),
            "messages": [m for m in msg_store.list_messages(25) if parent or m["sender"] == "dad"],
        }, headers={"Cache-Control": "no-store"})

    @app.post("/v1/junior/messages/ack", include_in_schema=False)
    async def junior_terminal_messages_ack(request: Request):
        await identity(request)
        try:
            body = await request.json()
        except Exception:
            body = {}
        msg_store.mark_seen("kid", body.get("id"))
        return JSONResponse({"ok": True}, headers={"Cache-Control": "no-store"})

    @app.post("/v1/relay/kids-messages/ack", include_in_schema=False)
    async def relay_kids_messages_ack(request: Request):
        if not parent_recipient(await identity(request)):
            raise ApiError(403, "wrong_recipient", "Not a parent inbox.")
        try:
            body = await request.json()
        except Exception:
            body = {}
        msg_store.mark_seen("parent", body.get("id"))
        return JSONResponse({"ok": True}, headers={"Cache-Control": "no-store"})

    @app.post("/v1/relay/kids-reply", include_in_schema=False)
    async def relay_kids_reply(request: Request):
        tid = await identity(request)
        if isinstance(tid, tuple):
            tid = tid[0]
        term = terminals.get(tid, (None, None))[0]
        tname = str(getattr(term, "name", "") or tid).strip()
        try:
            body = await request.json()
        except Exception:
            raise ApiError(400, "invalid_json", "Invalid JSON payload.")
        audio_bytes = _decode_audio_b64(body.get("audio_b64"))
        sender_name = str(body.get("sender_name") or (f"Dad ({tname})" if tname else "Dad")).strip()[:48]
        try:
            res = dispatch_dad_reply(
                msg_store, junior, terminals,
                sender_name=sender_name,
                text=str(body.get("message") or body.get("text") or ""),
                audio_bytes=audio_bytes,
                audio_mime=str(body.get("audio_mime") or "audio/wav"),
                duration_ms=int(body.get("duration_ms") or 0),
            )
        except ValueError as exc:
            raise ApiError(400, "invalid_reply", str(exc))
        return JSONResponse(res, headers={"Cache-Control": "no-store"})

    @app.get("/v1/relay/kids-audio/{msg_id}", include_in_schema=False)
    async def relay_kids_audio(request: Request, msg_id: str):
        parent = parent_recipient(await identity(request))
        if not parent and (msg_store.get(msg_id) or {}).get("sender") != "dad":
            raise ApiError(404, "not_found", "Audio not found.")
        found = msg_store.audio_path(msg_id)
        if not found:
            raise ApiError(404, "not_found", "Audio not found.")
        path, mime = found
        return FileResponse(path, media_type=mime, headers={"Cache-Control": "private, max-age=3600"})

    # ---- Android Kids Mode Terminal -> Send Message to Dad ----
    @app.post("/v1/junior/talk-to-dad", include_in_schema=False)
    async def junior_terminal_talk_to_dad(request: Request):
        tid = await identity(request)
        if isinstance(tid, tuple):
            tid = tid[0]
        term = terminals.get(tid, (None, None))[0]
        tname = str(getattr(term, "name", "") or "Tablet").strip()
        try:
            body = await request.json()
        except Exception:
            body = {}
        audio_bytes = _decode_audio_b64(body.get("audio_b64"))
        res = dispatch_kid_message(
            msg_store, junior, terminals,
            text=str(body.get("message") or ""),
            audio_bytes=audio_bytes,
            audio_mime=str(body.get("audio_mime") or "audio/wav"),
            duration_ms=int(body.get("duration_ms") or 0),
            source_label=tname,
        )
        return JSONResponse(res, headers={"Cache-Control": "no-store"})

    # ---- iPad LAN Web App endpoints (/kids-api/...) ----
    @app.get("/kids-api/messages", include_in_schema=False)
    async def kids_web_messages(request: Request):
        require_lan(request)
        _, unseen_k = msg_store.unseen_counts()
        return JSONResponse({
            "ok": True,
            "unseen_from_dad": unseen_k,
            "latest_from_dad": msg_store.latest_unseen_for_kid(),
            "messages": msg_store.list_messages(25),
        }, headers={"Cache-Control": "no-store"})

    @app.post("/kids-api/messages/ack", include_in_schema=False)
    async def kids_web_messages_ack(request: Request):
        require_lan(request)
        try:
            body = await request.json()
        except Exception:
            body = {}
        msg_store.mark_seen("kid", body.get("id"))
        return JSONResponse({"ok": True}, headers={"Cache-Control": "no-store"})

    @app.get("/kids-api/messages/{msg_id}/audio", include_in_schema=False)
    async def kids_web_message_audio(request: Request, msg_id: str):
        require_lan(request)
        found = msg_store.audio_path(msg_id)
        if not found:
            raise ApiError(404, "not_found", "Audio not found.")
        path, mime = found
        return FileResponse(path, media_type=mime, headers={"Cache-Control": "private, max-age=3600"})

    return msg_store
