"""The private iPad listener must never expose other Core or VANGUARD routes."""
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import threading
from unittest import TestCase

from deployment.mobile.kids_gateway import KidsHandler, allowed


class KidsGatewayTests(TestCase):
    def test_explore(self):
        for method in ("GET", "POST"):
            self.assertTrue(allowed(method, "/kids-api/explore"))
            for path in ("/kids-api/explore/admin", "/v1/junior/explore", "/nexus-api/junior/explore"):
                self.assertFalse(allowed(method, path))
        self.assertFalse(allowed("DELETE", "/kids-api/explore"))

    def test_routes(self):
        for url in ("/kids/", "/kids/adventure.jpg", "/kids-api/universe/state",
                    "/v1/junior/stories/demo/audio", "/kids-api/plex/stream/example"):
            self.assertTrue(allowed("GET", url))
        self.assertTrue(allowed("POST", "/kids-api/universe/discover"))
        for url in ("/nexus", "/v1/junior/state", "/kids/../nexus", "/mobile-api/terminal",
                    "/kids-api/../nexus", "/kids/%2f", "/v1/junior/voice-command"):
            for method in ("GET", "POST", "DELETE"):
                self.assertFalse(allowed(method, url))

    def test_device_and_origin(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), KidsHandler)
        server.ipad = {"100.64.1.1"}
        server.kids_host = "test.example:8444"
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        headers = {"X-Forwarded-Host": server.kids_host, "X-Forwarded-Proto": "https",
                   "X-Forwarded-For": "100.64.1.1", "Tailscale-User-Login": "test"}

        def request(h, method="GET", url="/"):
            conn = HTTPConnection(*server.server_address, timeout=2)
            try:
                conn.request(method, url, headers=h)
                with conn.getresponse() as response:
                    return response.status
            finally:
                conn.close()

        self.assertEqual(request(headers), 302)
        for k in headers:
            self.assertEqual(request({name: v for name, v in headers.items() if name != k}), 403)
        self.assertEqual(request({**headers, "X-Forwarded-For":"100.64.1.2"}), 403)
        self.assertEqual(request(headers, "POST", "/kids-api/chat"), 403)
        self.assertEqual(request({**headers, "Origin":"https://other.example"}), 403)
        self.assertEqual(request(headers, "GET", "/nexus-api/status"), 404)
