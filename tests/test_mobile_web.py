import json
from pathlib import Path
import threading
from urllib.error import HTTPError
from urllib.request import urlopen

from deployment.mobile import web_server

WEB_ROOT = Path(__file__).resolve().parent.parent / "deployment" / "mobile" / "web"


def test_pwa_assets_present_and_valid():
    required = [
        "index.html",
        "manifest.webmanifest",
        "sw.js",
        "tokens.css",
        "app.css",
        "app.js",
        "icons/icon-180.png",
        "icons/icon-192.png",
        "icons/icon-512.png",
        "fonts/Rajdhani-Regular.ttf",
        "fonts/Rajdhani-Medium.ttf",
        "fonts/Rajdhani-SemiBold.ttf",
    ]
    for rel in required:
        assert (WEB_ROOT / rel).is_file(), f"Missing {rel}"

    manifest = json.loads((WEB_ROOT / "manifest.webmanifest").read_text())
    assert manifest["display"] == "standalone"
    assert manifest["start_url"] == "/"
    assert manifest["background_color"] == "#030708"
    assert manifest["theme_color"] == "#030708"
    assert {icon["sizes"] for icon in manifest["icons"]} >= {"192x192", "512x512"}


def test_build_89_tokens_and_strict_csp_html():
    tokens = (WEB_ROOT / "tokens.css").read_text()
    for expected in ("#030708", "#09141A", "#FFAC45", "#57DDDA", "#39F59A", "#FF505F", "Rajdhani", "body.mode-nexus"):
        assert expected in tokens

    html = (WEB_ROOT / "index.html").read_text()
    assert "viewport-fit=cover" in html
    assert "apple-mobile-web-app-capable" in html
    assert "apple-touch-icon" in html
    assert 'rel="manifest"' in html
    assert 'id="header-bell"' in html
    assert 'id="mode-switch"' in html
    assert "<style>" not in html.lower()
    assert "<script>" not in html.lower()

    app_js = (WEB_ROOT / "app.js").read_text()
    assert 'mode: "terminal"' in app_js
    assert 'terminalScreen: "command"' in app_js
    assert "BACKEND EXTENSION REQUIRED" not in app_js
    assert "/mobile-api/terminal" in app_js
    assert "/camera/listen" in app_js
    assert "astra_mobile_default_camera_v1" in app_js
    assert "astra_mobile_sentinel_v1" in app_js
    assert "wake: true" in app_js
    assert "/downloads" in app_js
    assert "renderTerminalDownloads" in app_js
    assert "renderNexusHome" in app_js


def test_service_worker_api_exclusion_and_push_handlers():
    sw = (WEB_ROOT / "sw.js").read_text()
    assert 'url.pathname.startsWith("/mobile-api/")' in sw
    assert "skipWaiting" in sw
    assert "clients.claim" in sw
    for listener in ('"push"', '"notificationclick"', '"pushsubscriptionchange"'):
        assert listener in sw


def test_web_server_headers_and_traversal_protection(monkeypatch):
    monkeypatch.setattr(web_server, "ROOT", WEB_ROOT.resolve())
    server = web_server.ThreadingHTTPServer(("127.0.0.1", 0), web_server.StaticHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with urlopen(f"http://127.0.0.1:{port}/") as resp:
            assert resp.status == 200
            assert "text/html" in resp.headers["Content-Type"]
            assert resp.headers["Cache-Control"] == "no-cache"
            assert resp.headers["X-Content-Type-Options"] == "nosniff"
            assert "default-src 'self'" in resp.headers["Content-Security-Policy"]

        with urlopen(f"http://127.0.0.1:{port}/sw.js") as resp:
            assert resp.status == 200
            assert "application/javascript" in resp.headers["Content-Type"]
            assert resp.headers["Cache-Control"] == "no-cache"

        with urlopen(f"http://127.0.0.1:{port}/manifest.webmanifest") as resp:
            assert resp.status == 200
            assert "application/manifest+json" in resp.headers["Content-Type"]

        try:
            urlopen(f"http://127.0.0.1:{port}/../server.py")
            raise AssertionError("Traversal should return 404")
        except HTTPError as err:
            assert err.code == 404
    finally:
        server.shutdown()
        server.server_close()
