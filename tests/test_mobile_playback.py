import importlib
from io import BytesIO
from pathlib import Path
import sys
from threading import Thread
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from cryptography.fernet import Fernet

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "deployment/mobile"))
try:
    gateway = importlib.import_module("terminal_api")
finally:
    sys.path.pop(0)


def test_safari_media_head_ranges_and_private_diagnostics(monkeypatch, capsys):
    secret = "a" * 43
    csrf = "b" * 43
    ticket = "c" * 32
    cookie = {"Cookie": "__Host-astra-mobile=" + secret}

    class Session:
        def open(self, request, timeout):
            if request.get_header("Cookie") != cookie["Cookie"]:
                raise OSError()
            return BytesIO(('{"csrf_token":"' + csrf + '"}').encode())

    class Handler(gateway.TerminalHandler):
        def exchange(self, opener, action, arguments, **options):
            assert action == "camera_hls"
            return 200, b"abcdef"

    monkeypatch.setattr(gateway, "build_opener", lambda *_: Session())
    sig = Handler.ticket_signature(secret, ticket)
    path = "/camera/hls/" + ticket + sig + "/segment-1.ts"
    with gateway.BoundedServer(("127.0.0.1", 0), Handler, Fernet(Fernet.generate_key())) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f"http://127.0.0.1:{server.server_port}"

            def request(url, method="GET", headers=None, data=None):
                try:
                    return urlopen(Request(base + url, method=method, headers=headers or {}, data=data), timeout=2)
                except HTTPError as error:
                    return error

            with request(path, "HEAD", cookie) as reply:
                assert reply.code == 200 and reply.headers["Content-Length"] == "6" and reply.read() == b""
            with request(path, headers={**cookie, "Range": "bytes=0-1"}) as reply:
                assert reply.code == 206 and reply.headers["Content-Range"] == "bytes 0-1/6"
                assert reply.read() == b"ab"
            with request(path, headers={**cookie, "Range": "bytes=20-"}) as reply:
                assert reply.code == 416 and reply.headers["Content-Range"] == "bytes */6"
            with request(path.replace(sig, "d" * 32), headers=cookie) as reply:
                assert reply.code == 404
            with request(path, "HEAD") as reply:
                assert reply.code == 401 and reply.read() == b""
            event = b'{"event":"media_error","code":2,"elapsed_ms":1000}'
            url = "/camera/diagnostics"
            headers = {**cookie, "Origin": gateway.ORIGIN, "Content-Type": "application/json"}
            with request(url, "POST", headers, event) as reply:
                assert reply.code == 403
            with request(url, "POST", {**headers, "X-CSRF-Token": csrf}, event) as reply:
                assert reply.code == 200
            assert capsys.readouterr().out == '{"camera_browser": "media_error", "code": 2, "elapsed_ms": 1000}\n'
        finally:
            server.shutdown()


def test_camera_waits_for_three_complete_local_segments(monkeypatch):
    small = b"#EXTM3U\n#EXTINF:1,\nsegment-1.ts\n"
    full = small + b"#EXTINF:1,\nsegment-2.ts\n"
    results = iter([small, full])
    checked = []

    class FakeHandler:
        def exchange(self, opener, action, arguments, **options):
            checked.append(arguments["resource"])
            return 200, next(results)

    monkeypatch.setattr(gateway.time, "sleep", lambda _: None)
    gateway.TerminalHandler.wait_for_local_window(FakeHandler(), None, "a" * 32, "playlist.m3u8")
    assert checked == ["playlist.m3u8", "playlist.m3u8"]
