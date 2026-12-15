import hashlib
import hmac
import json
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from uuid import uuid4
from .memory_schema import EXTENSIONS


class OwnershipError(Exception):
    pass


SCHEMA = """
CREATE TABLE IF NOT EXISTS terminal (
    id TEXT PRIMARY KEY, proof TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS preference (
    terminal_id TEXT PRIMARY KEY REFERENCES terminal(id), settings TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS conversation (
    id TEXT PRIMARY KEY, terminal_id TEXT NOT NULL REFERENCES terminal(id), started TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS active_session (
    terminal_id TEXT PRIMARY KEY REFERENCES terminal(id), conversation_id TEXT NOT NULL REFERENCES conversation(id)
);
CREATE TABLE IF NOT EXISTS turn (
    conversation_id TEXT NOT NULL REFERENCES conversation(id) ON DELETE CASCADE,
    id TEXT NOT NULL, position INTEGER NOT NULL, cloud_consent INTEGER NOT NULL,
    PRIMARY KEY (conversation_id, id), UNIQUE (conversation_id, position)
);
CREATE TABLE IF NOT EXISTS message (
    conversation_id TEXT NOT NULL, turn_id TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('user', 'assistant')), content TEXT NOT NULL,
    timestamp TEXT NOT NULL, provider TEXT, model TEXT, input_tokens INTEGER,
    output_tokens INTEGER, estimated_usd REAL, language TEXT,
    PRIMARY KEY (conversation_id, turn_id, role),
    FOREIGN KEY (conversation_id, turn_id) REFERENCES turn(conversation_id, id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS lighting_context (
    conversation_id TEXT NOT NULL, turn_id TEXT NOT NULL, data TEXT NOT NULL,
    PRIMARY KEY (conversation_id, turn_id),
    FOREIGN KEY (conversation_id, turn_id) REFERENCES turn(conversation_id, id) ON DELETE CASCADE
);
"""


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


SCHEMA += EXTENSIONS


class Memory:
    def __init__(self, path):
        self.path = path

    def connect(self):
        self.path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        fd = os.open(self.path, os.O_WRONLY | os.O_CREAT, 0o600)
        os.close(fd)
        db = sqlite3.connect(self.path, timeout=5)
        try:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys = ON")
            db.executescript(SCHEMA)
            if 'remaining' not in {r[1] for r in db.execute('PRAGMA table_info(assistant_timer)')}:
                db.execute('ALTER TABLE assistant_timer ADD COLUMN remaining REAL NOT NULL DEFAULT 0')
            return db
        except BaseException:
            db.close()
            raise

    @staticmethod
    def digest(secret):
        return hashlib.sha256(secret.encode("ascii")).hexdigest()

    def claim(self, terminal, secret):
        proof = self.digest(secret)
        with closing(self.connect()) as db, db:
            db.execute("INSERT OR IGNORE INTO terminal VALUES (?, ?)", (terminal, proof))
            self.verify(db, terminal, proof)

    def authenticate(self, terminal, secret):
        if not self.path.is_file():
            raise OwnershipError
        with closing(self.connect()) as db:
            self.verify(db, terminal, self.digest(secret))

    @staticmethod
    def verify(db, terminal, proof):
        row = db.execute("SELECT proof FROM terminal WHERE id = ?", (terminal,)).fetchone()
        if row is None or not hmac.compare_digest(row["proof"], proof):
            raise OwnershipError

    def preferences(self, terminal, new=None, clear=False):
        with closing(self.connect()) as db, db:
            if clear:
                db.execute("DELETE FROM preference WHERE terminal_id = ?", (terminal,))
            elif new is not None:
                db.execute("INSERT OR REPLACE INTO preference VALUES (?, ?)", (terminal, json.dumps(new)))
            row = db.execute("SELECT settings FROM preference WHERE terminal_id = ?", (terminal,)).fetchone()
            return json.loads(row["settings"]) if row else {}

    def session(self, terminal, reset=False, clear=False):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if reset or clear:
                db.execute("DELETE FROM active_session WHERE terminal_id = ?", (terminal,))
            if clear:
                db.execute("UPDATE action_receipt SET state='forgotten',result=NULL WHERE terminal_id=?", (terminal,))
                db.execute("DELETE FROM pending_action WHERE terminal_id=?", (terminal,))
                db.execute("DELETE FROM conversation WHERE terminal_id = ?", (terminal,))
            row = db.execute("SELECT conversation_id FROM active_session WHERE terminal_id = ?", (terminal,)).fetchone()
            if row:
                return row["conversation_id"]
            session = str(uuid4())
            db.execute("INSERT INTO conversation VALUES (?, ?, ?)", (session, terminal, timestamp()))
            db.execute("INSERT INTO active_session VALUES (?, ?)", (terminal, session))
            return session

    @staticmethod
    def select_turns(db, session, request_id=None):
        query = """SELECT t.id, t.cloud_consent, u.content AS heard, u.language, a.content AS response,
                          a.provider, a.model, a.input_tokens, a.output_tokens, a.estimated_usd, a.timestamp, l.data AS lighting, x.data AS meta
                   FROM turn t
                   JOIN message u ON (u.conversation_id, u.turn_id, u.role) = (t.conversation_id, t.id, 'user')
                   JOIN message a ON (a.conversation_id, a.turn_id, a.role) = (t.conversation_id, t.id, 'assistant')
                   LEFT JOIN lighting_context l ON (l.conversation_id, l.turn_id) = (t.conversation_id, t.id)
                   LEFT JOIN turn_meta x ON (x.conversation_id,x.turn_id)=(t.conversation_id,t.id)
                   WHERE t.conversation_id = ?"""
        args = (session,)
        if request_id is not None:
            query += " AND t.id = ?"
            args += (request_id,)
        result = []
        for row in db.execute(query + " ORDER BY t.position DESC LIMIT 40", args):
            record = dict(row)
            metadata = record.pop("meta")
            if metadata:
                record.update(json.loads(metadata))
            payload = record.pop("lighting")
            if payload:
                record["lighting"] = json.loads(payload)
            result.append(record)
        return result

    def turns(self, session, request_id=None):
        with closing(self.connect()) as db:
            return list(reversed(self.select_turns(db, session, request_id)))

    def append(self, session, turn):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            existing = self.select_turns(db, session, turn["id"])
            if existing:
                return existing[0]
            db.execute("""INSERT INTO turn SELECT ?, ?, COALESCE(MAX(position), 0) + 1, ?
                          FROM turn WHERE conversation_id = ?""",
                       (session, turn["id"], turn["cloud_consent"], session))
            db.execute("""INSERT INTO message (conversation_id, turn_id, role, content, timestamp, language)
                          VALUES (?, ?, 'user', ?, ?, ?)""",
                       (session, turn["id"], turn["heard"], turn["timestamp"], turn["language"]))
            db.execute("""INSERT INTO message (conversation_id, turn_id, role, content, timestamp, provider,
                                               model, input_tokens, output_tokens, estimated_usd)
                          VALUES (?, ?, 'assistant', ?, ?, ?, ?, ?, ?, ?)""",
                       (session, turn["id"], turn["response"], turn["timestamp"], turn["provider"], turn["model"],
                        turn["input_tokens"], turn["output_tokens"], turn["estimated_usd"]))
            if turn.get("lighting"):
                db.execute("INSERT INTO lighting_context VALUES (?, ?, ?)",
                           (session, turn["id"], json.dumps(turn["lighting"])))
            metadata = {key:turn[key] for key in ("context_profile","tool","route_reason","duration_ms","local_only","timings") if key in turn}
            if metadata:
                db.execute("INSERT INTO turn_meta VALUES (?,?,?)", (session,turn["id"],json.dumps(metadata)))
            return turn
