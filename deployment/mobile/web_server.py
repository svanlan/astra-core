"""Hardened read-only static asset server for ASTRA MOBILE PWA on FILES."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path("/app/web").resolve()
TYPES = {
    ".html": ("text/html; charset=utf-8", "no-cache"),
    ".js": ("application/javascript; charset=utf-8", "no-cache"),
    ".css": ("text/css; charset=utf-8", "no-cache"),
    ".webmanifest": ("application/manifest+json; charset=utf-8", "no-cache"),
    ".png": ("image/png", "public, max-age=86400"),
    ".jpg": ("image/jpeg", "public, max-age=86400"),
    ".jpeg": ("image/jpeg", "public, max-age=86400"),
    ".webp": ("image/webp", "public, max-age=86400"),
    ".svg": ("image/svg+xml", "public, max-age=86400"),
    ".ttf": ("font/ttf", "public, max-age=86400"),
}
CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self'; "
    "img-src 'self' data: blob:; media-src 'self' blob:; font-src 'self'; connect-src 'self'; "
    "frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
)


class StaticHandler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        raw_path = urlsplit(self.path).path
        rel = "index.html" if raw_path == "/" else raw_path.lstrip("/")
        target = (ROOT / rel).resolve()
        if not str(target).startswith(str(ROOT) + "/") or not target.is_file():
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        mime, cache = TYPES.get(target.suffix.lower(), ("application/octet-stream", "no-store"))
        data = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def main():
    with ThreadingHTTPServer(("127.0.0.1", 18767), StaticHandler) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
