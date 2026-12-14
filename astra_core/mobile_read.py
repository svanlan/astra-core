"""FILES-only, encrypted read-only incident export. No NEXUS session or write authority."""
import asyncio
import base64
import hashlib
import hmac
import json
from pathlib import Path
import re
import time

from cryptography.fernet import Fernet
from fastapi import Request
from fastapi.responses import Response

from .incidents import redact_report_text

KEY = Path("/opt/astra/mobile-read.key")
SOURCE = "192.168.68.83"
EXPORT = "/v1/mobile/snapshot"
FIELDS = ("incident_id", "component_id", "affected_component", "host", "category", "category_label",
          "severity", "state", "first_detected_at", "last_observed_at", "resolved_at",
          "observed_failure", "cause", "affected_functionality", "recommended_action")
ATTEMPT_FIELDS = ("action", "outcome", "reason", "remaining_failure", "attempts", "checked", "owner")


def project(item, fields):
    result = {}
    for field in fields:
        value = item.get(field)
        if isinstance(value, str):
            result[field] = redact_report_text(value)[:512]
        elif value is None or type(value) in (int, bool):
            result[field] = value
    return result


def snapshot(incidents):
    with incidents.store.connection() as db:
        # Read the snapshot and sequence bounds in the same SQLite transaction.
        db.execute("BEGIN")
        epoch = db.execute("SELECT instance FROM mobile_feed_meta WHERE id=1").fetchone()[0]
        last = db.execute("SELECT seq FROM sqlite_sequence WHERE name='incident_events'").fetchone()
        max_seq = last[0] if last else 0
        rows = db.execute("""SELECT payload FROM incidents
            ORDER BY state='resolved', last_observed_at DESC LIMIT 100""").fetchall()
        events = db.execute("""SELECT seq,event_id,incident_id,event_type,from_state,to_state,severity,created_at
            FROM incident_events ORDER BY seq DESC LIMIT 100""").fetchall()
    entries = []
    for row in rows:
        raw = json.loads(row["payload"])
        entry = project(raw, FIELDS)
        entry["recovery_attempts"] = [project(attempt, ATTEMPT_FIELDS)
                                      for attempt in (raw.get("recovery_attempts") or [])[-4:]
                                      if isinstance(attempt, dict)]
        entries.append(entry)
    return {"db_instance_id": epoch, "min_available_seq": events[-1]["seq"] if events else max_seq + 1,
            "max_seq": max_seq, "events": [dict(event) for event in reversed(events)], "incidents": entries}


def load_key():
    try:
        if KEY.is_symlink():
            return None
        with KEY.open("rb") as file:
            key = file.read(65).strip()
        if re.fullmatch(rb"[A-Za-z0-9_-]{43}=", key):
            return key
    except OSError:
        pass
    return None


def install(app):
    @app.get(EXPORT, include_in_schema=False)
    async def mobile_snapshot(request: Request):
        if request.client is None or request.client.host != SOURCE:
            return Response(status_code=403)
        message = request.headers.get("x-astra-mobile-proof", "")
        match = re.fullmatch(r"([0-9]{10})\.([a-f0-9]{32})\.([a-f0-9]{64})", message)
        if not match or abs(time.time() - int(match[1])) > 30:
            return Response(status_code=401)
        key = load_key()
        if key is None:
            return Response(status_code=503)
        proof = hmac.new(base64.urlsafe_b64decode(key), f"GET {EXPORT} {match[1]}.{match[2]}".encode(),
                         hashlib.sha256).hexdigest()
        if not hmac.compare_digest(proof, match[3]):
            return Response(status_code=401)
        data = await asyncio.to_thread(snapshot, app.state.incidents)
        msg_store = getattr(app.state, "junior_messages", None)
        if msg_store is not None:
            try:
                data["kids_messages"] = await asyncio.to_thread(msg_store.snapshot_for_mobile_push)
            except Exception:
                data["kids_messages"] = []
        payload = json.dumps(data, ensure_ascii=True, separators=(",", ":")).encode()
        if len(payload) > 1024 * 1024:
            return Response(status_code=503)
        return Response(Fernet(key).encrypt(payload), media_type="application/octet-stream",
                        headers={"Cache-Control": "no-store"})
