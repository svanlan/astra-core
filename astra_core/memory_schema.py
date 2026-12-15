"""Additive, idempotent tables. Existing message/terminal schema is never rewritten."""
EXTENSIONS = """
CREATE TABLE IF NOT EXISTS turn_meta (
 conversation_id TEXT NOT NULL, turn_id TEXT NOT NULL, data TEXT NOT NULL,
 PRIMARY KEY(conversation_id,turn_id),
 FOREIGN KEY(conversation_id,turn_id) REFERENCES turn(conversation_id,id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS action_receipt (
 terminal_id TEXT NOT NULL REFERENCES terminal(id), request_id TEXT NOT NULL,
 fingerprint TEXT NOT NULL, state TEXT NOT NULL, result TEXT, created TEXT NOT NULL,
 PRIMARY KEY(terminal_id,request_id)
);
CREATE TABLE IF NOT EXISTS pending_action (
 id TEXT PRIMARY KEY, terminal_id TEXT NOT NULL REFERENCES terminal(id),
 command TEXT NOT NULL, expires REAL NOT NULL, state TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS user_fact (
 terminal_id TEXT NOT NULL REFERENCES terminal(id), name TEXT NOT NULL, value TEXT NOT NULL,
 PRIMARY KEY(terminal_id,name)
);
CREATE TABLE IF NOT EXISTS profile_fact (
 terminal_id TEXT NOT NULL REFERENCES terminal(id), profile TEXT NOT NULL, name TEXT NOT NULL, value TEXT NOT NULL,
 PRIMARY KEY(terminal_id,profile,name)
);
CREATE TABLE IF NOT EXISTS assistant_timer (
 id TEXT PRIMARY KEY, terminal_id TEXT NOT NULL REFERENCES terminal(id),
 label TEXT NOT NULL, due REAL NOT NULL, state TEXT NOT NULL, request_id TEXT NOT NULL,
 UNIQUE(terminal_id,request_id)
);
"""
