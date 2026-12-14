"""FILES session-checked gateway for the three encrypted TERMINAL operations."""
import hmac
import json
import re
import time
from threading import BoundedSemaphore, Lock
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import unquote, urlsplit
from urllib.request import ProxyHandler, Request, build_opener
from uuid import uuid4

from cryptography.fernet import Fernet, InvalidToken

from server import CORE, ORIGIN, BoundedServer, Handler, NoRedirect

OPERATIONS = {
    "/home": "home",
    "/light": "light",
    "/command": "command",
    "/cameras": "cameras",
    "/camera/play": "camera_play",
    "/camera/listen": "camera_listen",
    "/downloads": "downloads_status",
    "/downloads/control": "downloads_control",
    "/downloads/options": "downloads_options",
    "/downloads/lookup": "downloads_lookup",
    "/downloads/add": "downloads_add",
}
MEDIA = re.compile(r"/camera/hls/([A-Za-z0-9_-]{32})([a-f0-9]{32})/"
                   r"(playlist\.m3u8|master_playlist\.m3u8|init\.mp4|segment-[0-9]{1,12}\.ts|segment/[0-9]{1,12}(?:\.[0-9]{1,12})?\.m4s)")
CORE_TICKET = re.compile(r"/v1/cameras/hls/([A-Za-z0-9_-]{32})/(playlist\.m3u8|master_playlist\.m3u8)")
MEDIA_LIMIT = 17 * 1024 * 1024
MEDIA_SLOTS = BoundedSemaphore(6)
BRIDGE_PREFIXES = (
    "v1/media/plex",
    "v1/media/audio/",
    "v1/music/",
    "v1/relay/",
    "v1/observatory/",
)
DIAGNOSTIC_EVENTS = {"startup", "playing", "waiting", "stalled", "media_error", "autoplay_blocked",
                     "reload_same", "renew_ticket", "open_failed", "offline", "foreground"}
DIAGNOSTIC_LOCK = Lock()
DIAGNOSTIC_BUDGET = {}


def media_range(value, length):
    match = re.fullmatch(r"bytes=([0-9]{0,12})-([0-9]{0,12})", value)
    if not match or not any(match.groups()) or length == 0:
        return None
    if not match[1]:
        size = int(match[2])
        return (max(0, length - size), length - 1) if size else None
    lower = int(match[1])
    upper = min(int(match[2]), length - 1) if match[2] else length - 1
    return (lower, upper) if lower <= upper else None


def diagnostic_budget(kind, amount, window):
    now = time.monotonic()
    with DIAGNOSTIC_LOCK:
        start, count = DIAGNOSTIC_BUDGET.get(kind, (now, 0))
        if now - start >= window:
            start, count = now, 0
        if count >= amount:
            return False
        DIAGNOSTIC_BUDGET[kind] = (start, count + 1)
        return True



class TerminalHandler(Handler):
    def reply(self, code, data, cookie=None):
        if self.command != "HEAD":
            return super().reply(code, data, cookie)
        self.send_response(code)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def operation(self, method):
        url = urlsplit(self.path)
        route = url.path.removeprefix("/mobile-api/terminal")
        if route.startswith("/bridge/"):
            return self.handle_bridge(method, route.removeprefix("/bridge/"), url.query)
        media = MEDIA.fullmatch(route) if method in {"GET", "HEAD"} else None
        diagnostic = method == "POST" and route == "/camera/diagnostics"
        if url.query or (not media and not diagnostic and (method == "HEAD" or route not in OPERATIONS
                or (method == "GET") != (route in {"/home", "/cameras", "/downloads"}))):
            return self.reply(404, {"error": "not_found"})
        opener = build_opener(ProxyHandler({}), NoRedirect())
        try:
            check = Request("http://127.0.0.1:18765/session",
                            headers={"Cookie": self.headers.get("Cookie", "")})
            with opener.open(check, timeout=2) as session:
                csrf = json.loads(session.read(256))["csrf_token"]
        except (OSError, ValueError, KeyError):
            return self.reply(401, {"error": "authentication_required"})
        cookie = self.token()
        arguments = {}
        action = "camera_hls" if media else OPERATIONS.get(route)
        if media:
            ticket, signature, resource = media.groups()
            if not hmac.compare_digest(self.ticket_signature(cookie, ticket), signature):
                return self.reply(404, {"error": "not_found"})
            arguments = {"ticket": ticket, "resource": resource}
        if method == "POST":
            supplied = self.headers.get("X-CSRF-Token", "").encode()
            if (self.headers.get("Origin") != ORIGIN or self.headers.get("Content-Type") != "application/json"
                    or not hmac.compare_digest(supplied, csrf.encode())):
                return self.reply(403, {"error": "invalid_origin_or_csrf"})
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if self.headers.get("Transfer-Encoding") or not 1 <= length <= 4096:
                    return self.reply(413, {"error": "request_too_large"})
                arguments = json.loads(self.rfile.read(length))
                if not isinstance(arguments, dict):
                    raise ValueError()
            except (OSError, ValueError):
                return self.reply(400, {"error": "invalid_request"})
        if diagnostic:
            return self.diagnostics(arguments)
        if action == "camera_play":
            if set(arguments) != {"entity", "device"} or not isinstance(arguments["device"], str) or not re.fullmatch(
                    r"[a-f0-9]{32}", arguments["device"]):
                return self.reply(400, {"error": "invalid_request"})
            device = arguments.pop("device")
            arguments["owner"] = "mobile-camera-" + self.ticket_signature(cookie, device)
        if action == "camera_listen":
            if (set(arguments) != {"entity", "device", "arm", "core_session", "ack"}
                    or not isinstance(arguments["device"], str) or not re.fullmatch(r"[a-f0-9]{32}", arguments["device"])):
                return self.reply(400, {"error": "invalid_request"})
            device = arguments.pop("device")
            arguments["owner"] = "mobile-camera-" + self.ticket_signature(cookie, device)
        if media:
            if not MEDIA_SLOTS.acquire(timeout=0.75):
                return self.reply(503, {"error": "camera_busy"})
            try:
                return self.forward(opener, action, arguments, cookie, resource)
            finally:
                MEDIA_SLOTS.release()
        self.forward(opener, action, arguments, cookie)

    @staticmethod
    def ticket_signature(cookie, ticket):
        return hmac.digest(cookie.encode(), ("astra-mobile-camera:" + ticket).encode(), "sha256").hex()[:32]

    def exchange(self, opener, action, arguments, *, media=False, timeout=22):
        request_id = uuid4()
        cipher = self.server.mobile
        body = cipher.encrypt(json.dumps({"id": str(request_id), "action": action,
                                          "arguments": arguments}, ensure_ascii=False).encode())
        upstream = Request(CORE + "/v1/mobile/terminal", data=body, method="POST",
                           headers={"Content-Type": "application/octet-stream"})
        try:
            response = opener.open(upstream, timeout=timeout)
        except HTTPError as exc:
            response = exc
        limit = MEDIA_LIMIT if media else 750000
        with response:
            status = response.code
            data = response.read(limit + 1)
        if len(data) > limit:
            raise ValueError()
        decrypted = cipher.decrypt(data, ttl=65)
        if media and status == 200:
            if not decrypted.startswith(request_id.bytes):
                raise ValueError()
            return status, decrypted[len(request_id.bytes):]
        decoded = json.loads(decrypted)
        if decoded["id"] != str(request_id):
            raise ValueError()
        return status, decoded["data"]

    def wait_for_local_window(self, opener, ticket, playlist):
        # A cold direct relay issues its ticket as soon as the first segment
        # exists. Native HLS needs more runway than the Android live-edge player.
        if playlist != "playlist.m3u8":
            return
        deadline = time.monotonic() + 7
        while time.monotonic() < deadline:
            try:
                status, data = self.exchange(opener, "camera_hls", {"ticket": ticket, "resource": playlist},
                                             media=True, timeout=1.5)
            except (OSError, InvalidToken, ValueError, KeyError):
                return
            if status != 200 or not re.search(rb"^segment-[0-9]+\.ts$", data, re.M):
                return
            if len(re.findall(rb"^#EXTINF:", data, re.M)) >= 2:
                return
            time.sleep(0.5)

    def forward(self, opener, action, arguments, cookie, resource=None):
        try:
            status, result = self.exchange(opener, action, arguments, media=resource is not None,
                                           timeout=62 if action == "command" else 22)
            if resource and status == 200:
                payload = result
                mime = {"m3u8": "application/vnd.apple.mpegurl", "ts": "video/mp2t",
                        "mp4": "video/mp4", "m4s": "video/iso.segment"}[resource.rsplit(".", 1)[1]]
                if resource.endswith(".m3u8") and not self.valid_playlist(payload):
                    raise ValueError()
                return self.media_reply(payload, mime)
        except (BrokenPipeError, ConnectionResetError):
            return
        except (OSError, InvalidToken, ValueError, KeyError):
            if resource and diagnostic_budget("gateway", 30, 60):
                print(json.dumps({"camera_gateway": "upstream_failed", "kind": resource.rsplit(".", 1)[1]}), flush=True)
            return self.reply(503, {"error": "terminal_service_unavailable"})
        if resource and diagnostic_budget("gateway", 30, 60):
            print(json.dumps({"camera_gateway": "upstream_status", "status": status,
                              "kind": resource.rsplit(".", 1)[1]}), flush=True)
        if action == "camera_play" and status == 200:
            match = CORE_TICKET.fullmatch(result.get("path", ""))
            if not match:
                return self.reply(502, {"error": "invalid_camera_ticket"})
            ticket, playlist = match.groups()
            self.wait_for_local_window(opener, ticket, playlist)
            result = {"path": "/mobile-api/terminal/camera/hls/" + ticket
                      + self.ticket_signature(cookie, ticket) + "/" + playlist}
        self.reply(status, result)

    def diagnostics(self, data):
        event, code, elapsed = data.get("event"), data.get("code"), data.get("elapsed_ms")
        if (set(data) != {"event", "code", "elapsed_ms"} or not isinstance(event, str)
                or event not in DIAGNOSTIC_EVENTS or type(code) is not int or not 0 <= code <= 599
                or type(elapsed) is not int or not 0 <= elapsed <= 120000):
            return self.reply(400, {"error": "invalid_diagnostic"})
        if not diagnostic_budget("browser", 30, 60):
            return self.reply(429, {"error": "rate_limited"})
        print(json.dumps({"camera_browser": event, "code": code, "elapsed_ms": elapsed}), flush=True)
        return self.reply(200, {"status": "recorded"})

    def media_reply(self, payload, mime):
        length = len(payload)
        value = self.headers.get("Range")
        selected = media_range(value, length) if value else None
        self.send_response(206 if selected else 416 if value else 200)
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", "private, no-store")
        self.send_header("Accept-Ranges", "bytes")
        if selected:
            lower, upper = selected
            self.send_header("Content-Range", f"bytes {lower}-{upper}/{length}")
            payload = payload[lower:upper + 1]
        elif value:
            self.send_header("Content-Range", f"bytes */{length}")
            payload = b""
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(payload)

    def handle_bridge(self, method, subpath, query):
        clean = unquote(subpath).lstrip("/")
        if ".." in clean or not any(clean == p or clean.startswith(p) for p in BRIDGE_PREFIXES):
            return self.reply(404, {"error": "not_found"})
        opener = build_opener(ProxyHandler({}), NoRedirect())
        try:
            check = Request("http://127.0.0.1:18765/session",
                            headers={"Cookie": self.headers.get("Cookie", "")})
            with opener.open(check, timeout=2) as session:
                csrf = json.loads(session.read(256))["csrf_token"]
        except (OSError, ValueError, KeyError):
            return self.reply(401, {"error": "authentication_required"})

        body = None
        if method == "POST":
            supplied = self.headers.get("X-CSRF-Token", "").encode()
            if self.headers.get("Origin") != ORIGIN or not hmac.compare_digest(supplied, csrf.encode()):
                return self.reply(403, {"error": "invalid_origin_or_csrf"})
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length < 0 or length > 3 * 1024 * 1024:
                    return self.reply(413, {"error": "request_too_large"})
                body = self.rfile.read(length) if length else b""
            except (OSError, ValueError):
                return self.reply(400, {"error": "invalid_request"})

        cipher = self.server.mobile
        tname = (self.headers.get("X-Astra-Device-Name") or "VANGUARD")[:32]
        token = cipher.encrypt(json.dumps({"path": clean, "tid": "mobile-terminal", "tname": tname}).encode()).decode("ascii")
        target = f"{CORE}/v1/mobile/bridge/{clean}" + (f"?{query}" if query else "")
        headers = {"X-Astra-Mobile-Bridge": token}
        for hdr in ("Range", "Content-Type", "Accept"):
            val = self.headers.get(hdr)
            if val:
                headers[hdr] = val
        req = Request(target, data=body, method=method, headers=headers)
        try:
            resp = opener.open(req, timeout=30)
        except HTTPError as exc:
            resp = exc
        except OSError:
            return self.reply(502, {"error": "bridge_unavailable"})

        with resp:
            self.send_response(resp.code)
            for hdr in ("Content-Type", "Content-Length", "Content-Range", "Accept-Ranges", "X-Relay-Sequence", "X-Relay-Talker"):
                val = resp.headers.get(hdr)
                if val:
                    self.send_header(hdr, val)
            self.send_header("Cache-Control", "private, no-store")
            self.end_headers()
            if method != "HEAD":
                while True:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    self.wfile.write(chunk)

    def do_HEAD(self):
        self.operation("HEAD")

    @staticmethod
    def valid_playlist(payload):
        lines = payload.decode("utf-8").splitlines()
        if not lines or lines[0] != "#EXTM3U":
            return False
        prefix = "/camera/hls/" + "a" * 64 + "/"
        for line in lines:
            references = re.findall(r'URI="([^"]*)"', line) if line.startswith("#") else [line] if line else []
            if line.count("URI=") > len(references) or any(not MEDIA.fullmatch(prefix + ref.removeprefix("./"))
                                                           for ref in references):
                return False
        return True

    def do_GET(self):
        self.operation("GET")

    def do_POST(self):
        self.operation("POST")


if __name__ == "__main__":
    key = Fernet(Path("/config/terminal.key").read_bytes().strip())
    with BoundedServer(("127.0.0.1", 18769), TerminalHandler, key) as server:
        server.serve_forever()
