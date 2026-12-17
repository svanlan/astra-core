"""Private iPad gateway behind FILES Tailscale Serve. No general Core proxy."""
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ipaddress import ip_address
import os
import re

CORE = ("192.168.68.85", 8765)
MAX_BODY = 10 * 1024 * 1024
# No path decoding or redirects. Signed media URLs retain Core's own checks.
READ = re.compile(
    r"/kids(?:/[\w.-]*)?"
    r"|/kids-api/(?:state|nasa|tts|challenges/state|universe/state|messages"
    r"|messages/[\w-]+/audio|universe/creations/[\w-]+/thumb|plex/(?:episodes/\d+|stream/[\w-]+))"
    r"|/v1/junior/(?:stories/[\w-]+/(?:audio|cover)|artwork/[\w-]+|calming/[\w-]+/stream"
    r"|challenges/artwork/[\w-]+|plex-art/[\w./=-]+)"
)
WRITE = re.compile(
    r"/kids-api/(?:routines/toggle|artwork(?:/magic)?|lights/toggle|plex/play/\d+|chat"
    r"|talk-to-dad|verify-pin|messages/ack|challenges/action"
    r"|universe/(?:creations(?:/[\w-]+/duplicate)?|discover|mission/complete|progress|send-artwork-to-dad))"
)
DELETE = re.compile(r"/kids-api/universe/creations/jcr_[0-9a-f]{12}")


def allowed(method, path):
    if path == "/kids-api/explore":
        return method in ("GET", "POST")
    rule = {"GET": READ, "HEAD": READ, "POST": WRITE, "DELETE": DELETE}.get(method)
    return bool(rule and ".." not in path and "//" not in path and rule.fullmatch(path))


class KidsHandler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass  # Query strings may contain signed media references.

    def route(self):
        h = self.headers
        host = self.server.kids_host
        origin = "https://" + host
        if (h.get_all("X-Forwarded-Host") != [host] or
                h.get_all("X-Forwarded-Proto") != ["https"] or
                len(h.get_all("X-Forwarded-For", [])) != 1 or
                h["X-Forwarded-For"] not in self.server.ipad or
                not h.get("Tailscale-User-Login")):
            return self.send_error(403)
        if h.get("Origin", origin) != origin:
            return self.send_error(403)
        if self.command in ("POST", "DELETE") and h.get_all("Origin") != [origin]:
            return self.send_error(403)
        path = self.path.partition("?")[0]
        if path == "/" and self.command == "GET":
            self.send_response(302)
            self.send_header("Location", "/kids/")
            self.end_headers()
            return
        if not allowed(self.command, path):
            return self.send_error(404)
        length = h.get("Content-Length", "0")
        if h.get("Transfer-Encoding") or not re.fullmatch(r"[0-9]{1,8}", length):
            return self.send_error(400)
        if int(length) > MAX_BODY:
            return self.send_error(413)
        headers = {}
        if h.get("Range"):
            headers["Range"] = h["Range"]
        if int(length):
            if self.command != "POST" or h.get_content_type() != "application/json":
                return self.send_error(415)
            headers["Content-Type"] = "application/json"
        upstream = HTTPConnection(*CORE, timeout=90)
        started = False
        try:
            self.connection.settimeout(40)
            data = self.rfile.read(int(length)) if int(length) else None
            upstream.request(self.command, self.path, body=data, headers=headers)
            with upstream.getresponse() as reply:
                if 300 <= reply.status < 400:
                    return self.send_error(502)
                self.send_response(reply.status)
                for key in ("Content-Type", "Content-Length", "Accept-Ranges", "Content-Range", "Cache-Control"):
                    if reply.getheader(key):
                        self.send_header(key, reply.getheader(key))
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("X-Frame-Options", "DENY")
                self.send_header("Referrer-Policy", "no-referrer")
                self.send_header("Cross-Origin-Resource-Policy", "same-origin")
                self.end_headers()
                started = True
                if self.command != "HEAD":
                    while chunk := reply.read1(65536):
                        self.wfile.write(chunk)
        except (OSError, HTTPException):
            if not started:
                self.send_error(502)
        finally:
            upstream.close()

    do_GET = do_HEAD = do_POST = do_DELETE = route


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 18782), KidsHandler) as server:
        server.kids_host = os.environ["KIDS_HOST"]
        server.ipad = {str(ip_address(ip)) for ip in os.environ["KIDS_DEVICE_IPS"].split(",")}
        server.serve_forever()
