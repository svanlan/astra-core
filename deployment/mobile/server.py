"""Private FILES mobile API. Run behind the verified Tailscale Serve listener."""
import base64
from collections import deque
import hashlib
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import secrets
import threading
import time
from urllib.parse import parse_qs, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from cryptography.fernet import Fernet, InvalidToken

CORE = "http://192.168.68.85:8765"
EXPORT = "/v1/mobile/snapshot"
ORIGIN = "https://astra-mobile-check.tail20dd8b.ts.net:8443"
COOKIE = "__Host-astra-mobile"
TTL = 1800
MAX_DATA = 1024 * 1024
STATE = Path("/state")
HEARTBEAT = Path("/telemetry/status.json")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def fetch(path, limit, headers=None):
    opener = build_opener(ProxyHandler({}), NoRedirect())
    with opener.open(Request(CORE + path, headers=headers or {}), timeout=3) as reply:
        data = reply.read(limit + 1)
        if len(data) > limit:
            raise ValueError("Response too large")
        return data


def atomic(path, value):
    temporary = path.with_suffix(".next")
    temporary.write_text(json.dumps(value, ensure_ascii=True, separators=(",", ":")))
    temporary.replace(path)


class Mobile:
    def __init__(self, config, cache_path=None):
        self.key = config["core_key"].encode()
        self.cipher = Fernet(self.key)
        self.salt = bytes.fromhex(config["salt"])
        self.digest = bytes.fromhex(config["password"])
        self.auth_lock = threading.Lock()
        self.attempts = deque(maxlen=5)
        self.sessions = {}
        self.cache_path = cache_path
        self.data = None
        self.checked = None
        self.core = "unknown"
        self.data_connected = False
        if cache_path:
            try:
                with cache_path.open() as file:
                    saved = json.loads(file.read(MAX_DATA + 200))
                self.data, self.checked = saved["data"], saved["checked"]
            except (OSError, ValueError, KeyError, TypeError):
                pass

    def login(self, password, now=None):
        now = time.monotonic() if now is None else now
        with self.auth_lock:
            while self.attempts and now - self.attempts[0] >= 60:
                self.attempts.popleft()
            if len(self.attempts) >= 5:
                return 429, None, None
            self.attempts.append(now)
            actual = hashlib.scrypt(password.encode(), salt=self.salt, n=16384, r=8, p=1)
            if not hmac.compare_digest(actual, self.digest):
                return 401, None, None
            self.sessions = {k: v for k, v in self.sessions.items() if now < v[0]}
            if len(self.sessions) >= 16:
                self.sessions.pop(next(iter(self.sessions)))
            token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
            self.sessions[hashlib.sha256(token.encode()).digest()] = (now + TTL, csrf)
            return 200, token, csrf

    def session(self, token, remove=False, csrf=None):
        if not re.fullmatch(r"[A-Za-z0-9_-]{43}", token):
            return None
        key = hashlib.sha256(token.encode()).digest()
        with self.auth_lock:
            value = self.sessions.get(key)
            if not value or time.monotonic() >= value[0]:
                self.sessions.pop(key, None)
                return None
            if remove:
                if not hmac.compare_digest(value[1], csrf or ""):
                    return None
                del self.sessions[key]
            return value[1]

    def collect(self):
        try:
            if json.loads(fetch("/ready", 256)).get("status") != "ok":
                raise ValueError()
            self.core = "online"
        except (OSError, ValueError, AttributeError):
            self.core = "offline"
            self.data_connected = False
            return
        stamp = "{}.{}".format(int(time.time()), secrets.token_hex(16))
        digest = hmac.new(base64.urlsafe_b64decode(self.key), f"GET {EXPORT} {stamp}".encode(), hashlib.sha256).hexdigest()
        try:
            data = json.loads(self.cipher.decrypt(fetch(EXPORT, MAX_DATA * 2,
                              {"X-Astra-Mobile-Proof": stamp + "." + digest}), ttl=60))
            if not isinstance(data.get("incidents"), list) or not isinstance(data.get("events"), list):
                raise ValueError()
            checked = int(time.time())
            if self.cache_path:
                atomic(self.cache_path, {"checked": checked, "data": data})
            self.data, self.checked, self.data_connected = data, checked, True
        except (OSError, ValueError, AttributeError, InvalidToken):
            self.data_connected = False

    def health(self):
        checked = self.checked
        fresh = checked is not None and 0 <= time.time() - checked <= 60 and self.data_connected
        return {"status": "ok", "core": self.core, "data_state": "current" if fresh else
                "stale" if checked is not None else "disconnected", "observed_at": checked}

    def serve_data(self, route, query):
        health = self.health()
        data = self.data
        if route == "/health":
            return 200, health
        if not data:
            return 503, health
        entries = data["incidents"]
        if route == "/incidents":
            return 200, {**health, "incidents": [row for row in entries if row["state"] != "resolved"],
                         "db_instance_id": data["db_instance_id"], "snapshot_cursor": data["max_seq"]}
        if route == "/incidents/history":
            return 200, {**health, "incidents": [row for row in entries if row["state"] == "resolved"]}
        if route == "/incidents/events":
            params = parse_qs(query, max_num_fields=4)
            seq = params.get("since_seq", ["0"])[0]
            epoch = params.get("db_instance_id", [""])[0]
            if not re.fullmatch(r"[0-9]{1,19}", seq) or (epoch and not re.fullmatch("[a-f0-9]{32}", epoch)):
                return 400, {"error": "invalid_cursor"}
            since = int(seq)
            lo, hi = data["min_available_seq"], data["max_seq"]
            stale_cursor = since < lo - 1 or since > hi
            reset = bool(epoch and epoch != data["db_instance_id"]) or stale_cursor
            events = [] if reset else [event for event in data["events"] if event["seq"] > since]
            return 200, {**health, "db_instance_id": data["db_instance_id"], "min_available_seq": lo,
                         "max_seq": hi, "cursor_expired": stale_cursor, "resync_required": reset,
                         "next_seq": events[-1]["seq"] if events else since, "events": events}
        incident_id = route.removeprefix("/incidents/")
        entry = next((row for row in entries if row["incident_id"] == incident_id), None)
        return (200, {**health, "incident": entry}) if entry else (404, {"error": "not_found"})


class BoundedServer(ThreadingHTTPServer):
    request_queue_size = 8
    daemon_threads = True

    def __init__(self, address, handler, mobile):
        self.mobile = mobile
        self.slots = threading.BoundedSemaphore(8)
        super().__init__(address, handler)

    def process_request(self, request, address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.slots.release()


class Handler(BaseHTTPRequestHandler):
    routes = {"/session", "/health", "/incidents", "/incidents/history", "/incidents/events"}

    def setup(self):
        self.request.settimeout(4)
        super().setup()

    def log_message(self, *_):
        pass

    def reply(self, code, data, cookie=None):
        payload = json.dumps(data, ensure_ascii=True).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
        if cookie is not None:
            self.send_header("Set-Cookie", f"{COOKIE}={cookie}; Path=/; Max-Age={TTL if cookie else 0}; Secure; HttpOnly; SameSite=Strict")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def route(self):
        target = urlsplit(self.path)
        return target.path.removeprefix("/mobile-api"), target.query

    def token(self):
        for item in self.headers.get("Cookie", "").split(";"):
            key, _, value = item.strip().partition("=")
            if key == COOKIE:
                return value
        return ""

    def do_GET(self):
        route, query = self.route()
        if route not in self.routes and not re.fullmatch(r"/incidents/inc-[a-f0-9]{16}", route):
            return self.reply(404, {"error": "not_found"})
        mobile = self.server.mobile
        csrf = mobile.session(self.token())
        if not csrf:
            return self.reply(401, {"error": "authentication_required"})
        if route == "/session":
            return self.reply(200, {"csrf_token": csrf})
        try:
            return self.reply(*mobile.serve_data(route, query))
        except (ValueError, TypeError, KeyError):
            return self.reply(400, {"error": "invalid_request"})

    def do_POST(self):
        route, query = self.route()
        if route not in {"/login", "/logout"} or query:
            return self.reply(404, {"error": "not_found"})
        if self.headers.get("Origin") != ORIGIN or self.headers.get("Content-Type") != "application/json":
            return self.reply(403, {"error": "invalid_origin_or_content_type"})
        if self.headers.get("Transfer-Encoding"):
            return self.reply(400, {"error": "invalid_request"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 <= length <= 1024:
                return self.reply(413, {"error": "request_too_large"})
            body = json.loads(self.rfile.read(length)) if length else {}
        except (ValueError, OSError):
            return self.reply(400, {"error": "invalid_request"})
        if not isinstance(body, dict):
            return self.reply(400, {"error": "invalid_request"})
        mobile = self.server.mobile
        if route == "/logout":
            if not mobile.session(self.token(), remove=True, csrf=self.headers.get("X-CSRF-Token")):
                return self.reply(403, {"error": "invalid_session_or_csrf"})
            return self.reply(200, {"status": "ok"}, "")
        password = body.get("password")
        if not isinstance(password, str) or not 1 <= len(password) <= 128:
            return self.reply(400, {"error": "invalid_request"})
        code, token, csrf = mobile.login(password)
        return self.reply(code, {"csrf_token": csrf} if token else
                          {"error": "rate_limited" if code == 429 else "authentication_failed"}, token)


def main():
    mobile = Mobile(json.loads(Path("/config/auth.json").read_text()), STATE / "snapshot.json")
    def poll():
        while True:
            mobile.collect()
            try:
                atomic(HEARTBEAT, {**mobile.health(), "checked": int(time.time())})
            except OSError:
                pass
            time.sleep(20)
    with BoundedServer(("127.0.0.1", 18765), Handler, mobile) as server:
        threading.Thread(target=poll, daemon=True).start()
        server.serve_forever()


if __name__ == "__main__":
    main()
