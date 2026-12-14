"""Persistent, private Web Push queue and incident consumer for FILES."""
import base64
from contextlib import contextmanager
from datetime import datetime
from email.utils import parsedate_to_datetime
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import threading
import time
from types import SimpleNamespace
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, Request, build_opener

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

from server import BoundedServer, Handler, Mobile, NoRedirect, ORIGIN, atomic

HOSTS = {"web.push.apple.com", "fcm.googleapis.com", "updates.push.services.mozilla.com"}
TOKEN = r"[A-Za-z0-9_-]{32}"
WINDOW = 2700
BACKOFF = (30, 120, 600, 1800)
LIVE = ("queued", "retrying")
SCHEMA = """
CREATE TABLE IF NOT EXISTS subscriptions (
  id TEXT PRIMARY KEY, endpoint TEXT UNIQUE NOT NULL, keys TEXT NOT NULL,
  expires INTEGER, status TEXT NOT NULL, last_test INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS deliveries (
  id TEXT PRIMARY KEY, subscription TEXT NOT NULL, event TEXT NOT NULL,
  incident TEXT NOT NULL, kind TEXT NOT NULL, priority INTEGER NOT NULL,
  status TEXT NOT NULL, created INTEGER NOT NULL, next INTEGER NOT NULL,
  attempts INTEGER NOT NULL DEFAULT 0, last_failure INTEGER, error INTEGER,
  accepted INTEGER, acknowledged INTEGER, UNIQUE(subscription,event));
CREATE TABLE IF NOT EXISTS state (id INTEGER PRIMARY KEY CHECK(id=1), value TEXT NOT NULL);
"""


def endpoint(value):
    if not isinstance(value, str) or not re.fullmatch(r"https://[a-z.]+/[A-Za-z0-9._/~%=-]{1,1500}", value):
        raise ValueError()
    url = urlsplit(value)
    if url.netloc not in HOSTS or any(part in ("", ".", "..") for part in url.path[1:].split("/")) or "%" in url.path:
        raise ValueError()
    return value


def unpadded(value, size):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", value) or len(value) != (size * 8 + 5) // 6:
        raise ValueError()
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def subscription(body):
    target = endpoint(body["endpoint"])
    keys = body["keys"]
    ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), unpadded(keys["p256dh"], 65))
    unpadded(keys["auth"], 16)
    expiry = body.get("expirationTime")
    if expiry is not None and (type(expiry) is not int or not 0 < expiry < 10**15):
        raise ValueError()
    return target, json.dumps({key: keys[key] for key in ("p256dh", "auth")}), expiry // 1000 if expiry else None


def keypair(path):
    if not path.exists():
        key = ec.generate_private_key(ec.SECP256R1())
        with path.with_suffix(".next").open("wb") as file:
            file.write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                         serialization.NoEncryption()))
            file.flush()
            os.fsync(file.fileno())
        path.with_suffix(".next").replace(path)
    key = serialization.load_pem_private_key(path.read_bytes(), None)
    public = key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return base64.urlsafe_b64encode(public).decode().rstrip("=")


def token():
    return secrets.token_urlsafe(24)


def rank(value):
    return {"critical": 3, "high": 2, "warning": 1, "medium": 1}.get(value, 0)


class Queue:
    def __init__(self, root):
        self.path = root / "push.sqlite3"
        self.key = root / "vapid.pem"
        self.public = keypair(self.key)
        with self.db() as db:
            db.executescript(SCHEMA)

    @contextmanager
    def db(self):
        db = sqlite3.connect(self.path, timeout=2)
        db.row_factory = sqlite3.Row
        try:
            with db:
                db.execute("BEGIN IMMEDIATE")
                yield db
        finally:
            db.close()

    @staticmethod
    def add(db, sub, event, incident, kind, priority, now):
        if db.execute("SELECT 1 FROM deliveries WHERE subscription=? AND event=?", (sub, event)).fetchone():
            return
        pending = db.execute("SELECT count(*) FROM deliveries WHERE subscription=? AND status IN (?,?)",
                             (sub, *LIVE)).fetchone()[0]
        if pending >= 256:
            oldest = db.execute("""SELECT id,priority FROM deliveries
                WHERE subscription=? AND status IN (?,?) ORDER BY priority,created LIMIT 1""", (sub, *LIVE)).fetchone()
            if oldest["priority"] > priority:
                return
            db.execute("UPDATE deliveries SET status='dropped',last_failure=? WHERE id=?", (now, oldest["id"]))
        delivery = token()
        db.execute("""INSERT OR IGNORE INTO deliveries
            (id,subscription,event,incident,kind,priority,status,created,next) VALUES(?,?,?,?,?,?,'queued',?,?)""",
                   (delivery, sub, event, incident, kind, priority, now, now))
        return delivery

    def api(self, route, body, now):
        with self.db() as db:
            if route == "/subscribe":
                target, keys, expires = subscription(body)
                if expires is not None and expires <= now:
                    return 400, {"error": "expired_subscription"}
                existing = db.execute("SELECT id,status FROM subscriptions WHERE endpoint=?", (target,)).fetchone()
                if not existing or existing["status"] != "active":
                    if db.execute("SELECT count(*) FROM subscriptions WHERE status='active'").fetchone()[0] >= 8:
                        return 409, {"error": "subscription_limit"}
                db.execute("""DELETE FROM subscriptions WHERE status='expired' AND id IN
                    (SELECT id FROM subscriptions WHERE status='expired' ORDER BY rowid DESC LIMIT -1 OFFSET 64)""")
                sub = existing["id"] if existing else token()
                db.execute("""INSERT INTO subscriptions(id,endpoint,keys,expires,status) VALUES(?,?,?,?,'active')
                    ON CONFLICT(endpoint) DO UPDATE SET keys=excluded.keys,expires=excluded.expires,status='active'""",
                           (sub, target, keys, expires))
                return 200, {"subscription_id": sub, "status": "active"}
            sub = body.get("subscription_id")
            if not isinstance(sub, str) or not re.fullmatch(TOKEN, sub):
                raise ValueError()
            row = db.execute("SELECT status,last_test FROM subscriptions WHERE id=?", (sub,)).fetchone()
            if not row:
                return 404, {"error": "subscription_not_found"}
            if route == "/subscription":
                return 200, {"subscription_id": sub, "status": row["status"]}
            if route == "/unsubscribe":
                db.execute("DELETE FROM subscriptions WHERE id=?", (sub,))
                db.execute("UPDATE deliveries SET status='dropped' WHERE subscription=? AND status IN (?,?)",
                           (sub, *LIVE))
                return 200, {"status": "unsubscribed"}
            if route in ("/ack", "/delivery"):
                delivery = body.get("delivery_id")
                if not isinstance(delivery, str) or not re.fullmatch(TOKEN, delivery):
                    raise ValueError()
                item = db.execute("""SELECT id,status,attempts,accepted,acknowledged FROM deliveries
                    WHERE id=? AND subscription=?""", (delivery, sub)).fetchone()
                if not item:
                    return 404, {"error": "delivery_not_found"}
                if route == "/ack":
                    if item["accepted"] is None:
                        return 409, {"error": "delivery_not_accepted"}
                    db.execute("UPDATE deliveries SET acknowledged=coalesce(acknowledged,?) WHERE id=?", (now, delivery))
                result = dict(db.execute("""SELECT id,status,attempts,accepted,acknowledged FROM deliveries
                    WHERE id=?""", (delivery,)).fetchone())
                if result["acknowledged"] is not None:
                    result["status"] = "confirmed_by_user"
                return 200, result
            if row["status"] != "active":
                return 409, {"error": "subscription_expired"}
            if now - row["last_test"] < 15:
                return 429, {"error": "rate_limited"}
            db.execute("UPDATE subscriptions SET last_test=? WHERE id=?", (now, sub))
            delivery = self.add(db, sub, token(), "", "test", 1, now)
            return (202, {"delivery_id": delivery, "status": "queued"}) if delivery else (503, {"error": "queue_full"})

    def consume(self, core, snapshot, now):
        with self.db() as db:
            db.execute("UPDATE subscriptions SET status='expired',keys='{}' WHERE status='active' AND expires<=?", (now,))
            db.execute("""UPDATE deliveries SET status='dropped',last_failure=? WHERE status IN (?,?)
                AND (created<=? OR NOT EXISTS (SELECT 1 FROM subscriptions s WHERE s.id=subscription AND s.status='active'))""",
                       (now, *LIVE, now - WINDOW))
            db.execute("DELETE FROM deliveries WHERE created<? AND status NOT IN (?,?)", (now - 7 * 86400, *LIVE))
            db.execute("""DELETE FROM deliveries WHERE status NOT IN (?,?) AND id IN
                (SELECT id FROM deliveries WHERE status NOT IN (?,?) ORDER BY created DESC LIMIT -1 OFFSET 8192)""",
                       (*LIVE, *LIVE))
            subs = [r[0] for r in db.execute("SELECT id FROM subscriptions WHERE status='active'")]
            row = db.execute("SELECT value FROM state WHERE id=1").fetchone()
            state = json.loads(row[0]) if row else {}
            changes = []
            if core in ("online", "offline"):
                count = state.get("checks", 0) + 1 if core == state.get("candidate") else 1
                state.update(candidate=core, checks=min(count, 2))
                if count == 2 and state.get("core") != core:
                    previous = state.get("core")
                    state["core"] = core
                    if core == "offline" or previous == "offline":
                        changes.append((token(), "core-unreachable", core, 4, False))
            if snapshot is not None:
                changes.extend(self.reconcile(state, snapshot, now))
            for event, incident, kind, priority, routine in changes:
                for sub in subs:
                    if routine and db.execute("""SELECT 1 FROM deliveries WHERE subscription=? AND incident=?
                        AND priority=? AND status!='dropped' AND created>? LIMIT 1""",
                                              (sub, incident, priority, now - 900)).fetchone():
                        continue
                    self.add(db, sub, event, incident, kind, priority, now)
            db.execute("INSERT OR REPLACE INTO state VALUES(1,?)", (json.dumps(state),))

    @staticmethod
    def reconcile(state, snapshot, now):
        epoch, high = snapshot["db_instance_id"], snapshot["max_seq"]
        low = snapshot["min_available_seq"]
        cursor = state.get("cursor", 0)
        old = state.get("known", {})
        notified = state.get("notified", {})
        dedup_count = int(state.get("deduplicated_count", 0))
        cooldown_warn = int(os.environ.get("ASTRA_PUSH_COOLDOWN_SEC", "3600"))
        cooldown_crit = int(os.environ.get("ASTRA_PUSH_CRIT_COOLDOWN_SEC", "300"))
        generation = state.get("generation")
        reset = epoch != state.get("epoch") or cursor < low - 1 or cursor > high
        if reset:
            generation = token() if epoch != state.get("epoch") or cursor > high else generation
        inc_meta = {
            item["incident_id"]: item
            for item in snapshot["incidents"]
            if re.fullmatch(r"inc-[0-9a-f]{16}", item["incident_id"])
        }
        known = {iid: [rank(item["severity"]), item["state"]] for iid, item in inc_meta.items()}

        def stable_key(incident_id, event=None):
            if (event or {}).get("dedup_key"):
                return str(event["dedup_key"])
            item = inc_meta.get(incident_id) or {}
            if item.get("dedup_key"):
                return str(item["dedup_key"])
            comp = (event or {}).get("component_id") or item.get("component_id")
            cat = (event or {}).get("category") or item.get("category")
            if comp and cat:
                return f"{comp}:{cat}"
            return incident_id

        def allow_notify(skey, priority, status, event_type):
            nonlocal dedup_count
            prev = notified.get(skey)
            cd = cooldown_crit if priority >= 3 else cooldown_warn
            if status == "resolved":
                if not prev or prev.get("state") == "resolved":
                    dedup_count += 1
                    return False
                notified[skey] = {"ts": now, "severity": priority, "state": "resolved"}
                return True
            if prev and prev.get("state") != "resolved":
                # Suppress duplicate alerts for unchanged active incidents unless severity materially escalates.
                if priority <= int(prev.get("severity", 0)):
                    dedup_count += 1
                    return False
            elif prev and prev.get("state") == "resolved":
                # Flapping suppression: enforce cooldown after recent resolution without permanently suppressing recurring criticals.
                if now - int(prev.get("ts", 0)) < cd:
                    dedup_count += 1
                    return False
            notified[skey] = {"ts": now, "severity": priority, "state": status}
            return True

        changes = []
        if reset:
            for incident, (priority, status) in known.items():
                if status != "resolved" and (priority >= 2 or status == "action_required") and (epoch != state.get("epoch") or cursor > high or old.get(incident) != [priority, status]):
                    skey = stable_key(incident)
                    if allow_notify(skey, max(priority, 2), status, "incident.opened"):
                        changes.append((f"{generation}:snapshot:{high}:{incident}", incident, "incident", max(priority, 2), False))
        else:
            backlog = high - cursor > 20
            for event in snapshot["events"]:
                if event["seq"] <= cursor or not re.fullmatch(r"inc-[0-9a-f]{16}", event["incident_id"]):
                    continue
                incident, status = event["incident_id"], event["to_state"]
                priority = rank(event["severity"])
                previous = old.get(incident, [0, ""])
                old[incident] = [priority, status]
                escalation = priority > previous[0] or (status == "action_required" and previous[1] != status)
                try:
                    age = now - datetime.fromisoformat(event["created_at"].replace("Z", "+00:00")).timestamp()
                except (ValueError, TypeError, AttributeError):
                    continue
                if age > WINDOW or (backlog and known.get(incident, [0, "resolved"])[1] == "resolved"):
                    continue
                if ((priority >= 2 or escalation) and status == "action_required"
                    or priority >= 2 and event["event_type"] in ("incident.opened", "incident.reopened")
                    or escalation and previous[1] and status != "resolved"
                    or status == "resolved"):
                    skey = stable_key(incident, event)
                    eff_prio = max(priority, 2) if escalation else priority
                    if allow_notify(skey, eff_prio, status, event["event_type"]):
                        routine = priority < 3 and not escalation and event["event_type"] in ("incident.reopened", "incident.state_changed")
                        changes.append((f"{generation}:{event['event_id']}", incident, "incident", eff_prio, routine))
        # Check for new ASTRA-KIDS messages from Jensen -> high-priority iOS Web Push!
        seen_kids = list(state.get("seen_kids_msgs", []))
        seen_set = set(seen_kids)
        kids_meta = dict(state.get("kids_meta", {}))
        for km in (snapshot.get("kids_messages") or []):
            mid = str(km.get("id") or "")
            if not re.fullmatch(r"jmsg_[a-f0-9]{14}", mid) or mid in seen_set:
                continue
            seen_set.add(mid)
            seen_kids.append(mid)
            kids_meta[mid] = {
                "sender": str(km.get("sender_name") or "Jensen")[:32],
                "text": str(km.get("text") or "Sent you a message!")[:180],
            }
            changes.append((f"kids:{mid}", f"kids:{mid}", "kids_message", 4, False))
        if len(seen_kids) > 64:
            drop = seen_kids[:-64]
            seen_kids = seen_kids[-64:]
            for d in drop:
                kids_meta.pop(d, None)
        # Prune stale resolved entries older than 7 days to keep state bounded.
        notified = {k: v for k, v in notified.items() if now - int(v.get("ts", 0)) < 7 * 86400 or v.get("state") != "resolved"}
        state.update(epoch=epoch, generation=generation, cursor=high, known=known,
                     notified=notified, deduplicated_count=dedup_count,
                     seen_kids_msgs=seen_kids, kids_meta=kids_meta)
        return changes

    def due(self, now):
        with self.db() as db:
            return db.execute("""SELECT d.*,s.endpoint,s.keys FROM deliveries d JOIN subscriptions s
                ON s.id=d.subscription WHERE d.status IN (?,?) AND d.next<=? AND d.created>?
                AND s.status='active' AND (s.expires IS NULL OR s.expires>?)
                ORDER BY d.priority DESC,d.created LIMIT 1""", (*LIVE, now, now - WINDOW, now)).fetchone()

    def finish(self, item, code, delay, now):
        with self.db() as db:
            attempts = item["attempts"] + 1
            if 200 <= code <= 202:
                db.execute("""UPDATE deliveries SET status='accepted_by_push_service',accepted=?,attempts=?
                    WHERE id=? AND status IN (?,?)""", (now, attempts, item["id"], *LIVE))
                return
            status = "dropped"
            retry = now
            if code in (404, 410):
                db.execute("UPDATE subscriptions SET status='expired',keys='{}' WHERE id=?", (item["subscription"],))
                status = "failed_expired"
            elif (code in (0, 408, 429) or 500 <= code <= 599) and attempts <= len(BACKOFF):
                retry = now + max(BACKOFF[attempts - 1], delay)
                if retry < item["created"] + WINDOW:
                    status = "retrying"
            db.execute("""UPDATE deliveries SET status=?,attempts=?,next=?,last_failure=?,error=?
                WHERE id=? AND status IN (?,?)""", (status, attempts, retry, now, code, item["id"], *LIVE))

    def health(self, now):
        with self.db() as db:
            pending, oldest = db.execute("SELECT count(*),min(created) FROM deliveries WHERE status IN (?,?)", LIVE).fetchone()
            failed, last = db.execute("SELECT count(*),max(last_failure) FROM deliveries WHERE last_failure>?", (now - 3600,)).fetchone()
            last_ok = db.execute("SELECT max(accepted) FROM deliveries WHERE accepted IS NOT NULL").fetchone()[0]
            auth_errors = db.execute("SELECT count(*) FROM deliveries WHERE error IN (401,403) AND last_failure>?",
                                     (now - 3600,)).fetchone()[0]
            totals = dict(db.execute("SELECT status,count(*) FROM subscriptions GROUP BY status"))
            row = db.execute("SELECT value FROM state WHERE id=1").fetchone()
            dedup = json.loads(row[0]).get("deduplicated_count", 0) if row else 0
            return {"queue_depth": pending, "oldest_queued_age_sec": now - oldest if oldest else None,
                    "delivery_failures_1h": failed, "last_delivery_error_at": last,
                    "last_successful_delivery_at": last_ok, "deduplicated_count": dedup,
                    "vapid_errors": auth_errors,
                    "active_subscriptions_count": totals.get("active", 0),
                    "expired_subscriptions_count": totals.get("expired", 0)}


class PushTransport:
    """Adapter for pywebpush; the only outbound POST goes to an allowlisted provider."""
    def post(self, url, *, data, headers, timeout):
        target = endpoint(url)
        opener = build_opener(ProxyHandler({}), NoRedirect())
        try:
            with opener.open(Request(target, data=data, headers=headers, method="POST"), timeout=timeout) as reply:
                return SimpleNamespace(status_code=reply.status, headers=reply.headers, text="", reason="")
        except HTTPError as exc:
            with exc:
                return SimpleNamespace(status_code=exc.code, headers=exc.headers, text="", reason="")


def send(queue, item, now):
    from pywebpush import WebPushException, webpush

    test = item["kind"] == "test"
    if item["kind"] == "kids_message":
        mid = str(item["incident"] or "").removeprefix("kids:")
        meta = {}
        try:
            with queue.db() as db:
                row = db.execute("SELECT value FROM state WHERE id=1").fetchone()
                if row:
                    meta = (json.loads(row[0]).get("kids_meta") or {}).get(mid) or {}
        except Exception:
            meta = {}
        sender = str(meta.get("sender") or "Jensen")
        msg_text = str(meta.get("text") or "Sent you a message!")
        payload = {
            "title": f"🎙 {sender} sent a message!",
            "body": f"{msg_text} — Tap to send a voice reply.",
            "delivery_id": item["id"],
            "subscription_id": item["subscription"],
        }
    else:
        payload = {"title": "ASTRA TEST — NOTIFICATION" if test else "ASTRA",
                   "body": "Push delivery check — tap to confirm in ASTRA MOBILE." if test else "Open ASTRA MOBILE for a system update.",
                   "delivery_id": item["id"], "subscription_id": item["subscription"]}
    topic = hashlib.sha256((item["incident"] or item["id"]).encode()).hexdigest()[:32]
    try:
        response = webpush({"endpoint": endpoint(item["endpoint"]), "keys": json.loads(item["keys"])},
                           data=json.dumps(payload), vapid_private_key=str(queue.key),
                           vapid_claims={"sub": ORIGIN.rsplit(":", 1)[0]}, timeout=5, ttl=max(1, item["created"] + WINDOW - now),
                           headers={"Topic": topic, "Urgency": "high" if item["priority"] >= 3 else "normal"},
                           requests_session=PushTransport())
    except WebPushException as exc:
        response = exc.response
    except OSError:
        return 0, 0
    if response is None:
        return 400, 0
    retry_after = response.headers.get("Retry-After", "")
    try:
        delay = int(retry_after) if retry_after.isdecimal() else int(parsedate_to_datetime(retry_after).timestamp()) - now
    except (ValueError, OverflowError):
        delay = 0
    return response.status_code, max(0, min(delay, WINDOW))


def session(cookie):
    opener = build_opener(ProxyHandler({}), NoRedirect())
    try:
        request = Request("http://127.0.0.1:18765/session", headers={"Cookie": cookie})
        with opener.open(request, timeout=2) as response:
            return json.loads(response.read(512)).get("csrf_token")
    except (OSError, ValueError, AttributeError):
        return None


class PushHandler(Handler):
    def target(self):
        path = urlsplit(self.path)
        route = path.path.removeprefix("/mobile-api/push")
        return route, path.query

    def do_GET(self):
        route, query = self.target()
        if query or route not in ("/health", "/vapid-public-key"):
            return self.reply(404, {"error": "not_found"})
        if not session(self.headers.get("Cookie", "")):
            return self.reply(401, {"error": "authentication_required"})
        queue = self.server.mobile
        if route == "/vapid-public-key":
            return self.reply(200, {"public_key": queue.public})
        return self.reply(200, dispatcher_health())

    def do_POST(self):
        route, query = self.target()
        if query or route not in ("/subscribe", "/unsubscribe", "/subscription", "/test", "/ack", "/delivery"):
            return self.reply(404, {"error": "not_found"})
        csrf = session(self.headers.get("Cookie", ""))
        if not csrf:
            return self.reply(401, {"error": "authentication_required"})
        supplied = self.headers.get("X-CSRF-Token", "")
        if (self.headers.get("Origin") != ORIGIN or self.headers.get("Content-Type") != "application/json"
                or not re.fullmatch(r"[A-Za-z0-9_-]{43}", supplied) or not hmac.compare_digest(csrf, supplied)):
            return self.reply(403, {"error": "invalid_origin_or_csrf"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if self.headers.get("Transfer-Encoding") or not 1 <= length <= 4096:
                return self.reply(413, {"error": "invalid_request_size"})
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise ValueError()
            result = self.server.mobile.api(route, body, int(time.time()))
        except (ValueError, TypeError, KeyError, OSError):
            return self.reply(400, {"error": "invalid_request"})
        except sqlite3.Error:
            return self.reply(503, {"error": "dispatcher_busy"})
        self.reply(*result)


STATUS = Path("/telemetry/dispatcher.json")


def publish(info):
    temporary = STATUS.with_suffix(".next")
    temporary.write_text(json.dumps(info, separators=(",", ":")))
    temporary.chmod(0o640)
    temporary.replace(STATUS)


def dispatcher_health():
    now = int(time.time())
    try:
        info = json.loads(STATUS.read_text())
        age = now - info["last_heartbeat_at"]
        return {**info, "heartbeat_age_sec": age, "status": info["status"] if 0 <= age <= 90 else "stale"}
    except (OSError, ValueError, KeyError):
        return {"status": "unknown", "last_heartbeat_at": None}


def poll(queue, mobile):
    failures = 0
    while True:
        try:
            mobile.collect()
            now = int(time.time())
            queue.consume(mobile.core, mobile.data if mobile.data_connected else None, now)
            for _ in range(4):
                now = int(time.time())
                item = queue.due(now)
                if not item:
                    break
                code, delay = send(queue, item, now)
                queue.finish(item, code, delay, int(time.time()))
            metrics = queue.health(int(time.time()))
            phase = "degraded" if (mobile.core != "online" or not mobile.data_connected or metrics["delivery_failures_1h"]) else "ok"
            publish({"status": phase, "last_heartbeat_at": int(time.time()), "core": mobile.core,
                            "feed_current": mobile.data_connected, **metrics})
            failures = 0
            time.sleep(20)
        except (OSError, sqlite3.Error, ValueError, KeyError, TypeError, RuntimeError, OverflowError):
            failures += 1
            try:
                publish({"status": "action_required" if failures >= 3 else "degraded",
                                "last_heartbeat_at": int(time.time()), "worker_failures": failures})
            except OSError:
                pass
            time.sleep(900 if failures >= 3 else 20)


def main():
    os.umask(0o077)
    state = Path("/state")
    budget = state / "starts.json"
    while True:
        now = int(time.time())
        starts = [start for start in json.loads(budget.read_text() if budget.exists() else "[]")
                  if 0 <= now - start < 900]
        if len(starts) < 3:
            atomic(budget, [*starts, now])
            break
        time.sleep(max(1, starts[0] + 900 - now))
    mobile = Mobile(json.loads(Path("/config/auth.json").read_text()))
    queue = Queue(state)
    with BoundedServer(("127.0.0.1", 18766), PushHandler, queue) as server:
        threading.Thread(target=poll, args=(queue, mobile), daemon=True).start()
        server.serve_forever()


if __name__ == "__main__":
    main()
