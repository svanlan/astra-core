from dataclasses import replace
import secrets
import uuid

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

from astra_core import music
from astra_core.api import create_app
from astra_core.config import Config
from astra_core.intelligence import AIConfig


class _FakeStream(httpx.AsyncByteStream):
    def __init__(self, data: bytes):
        self._data = data

    async def __aiter__(self):
        yield self._data


class _FakeAsyncClient:
    closed_count = 0

    def __init__(self, *args, **kwargs):
        self.closed = False

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        await self.aclose()

    def build_request(self, method, url, headers=None):
        return httpx.Request(method, url, headers=headers)

    async def send(self, req, stream=True):
        byte_range = req.headers.get("range", "")
        if byte_range == "bytes=0-4":
            return httpx.Response(
                206,
                stream=_FakeStream(b"abcde"),
                headers={
                    "content-length": "5",
                    "content-range": "bytes 0-4/100",
                    "accept-ranges": "bytes",
                    "content-type": "audio/mpeg",
                },
            )
        return httpx.Response(
            200,
            stream=_FakeStream(b"0123456789" * 10),
            headers={
                "content-length": "100",
                "accept-ranges": "bytes",
                "content-type": "audio/mpeg",
            },
        )

    async def aclose(self):
        if not self.closed:
            self.closed = True
            _FakeAsyncClient.closed_count += 1


def _build_test_app(monkeypatch, *, yt_fail=False):
    monkeypatch.setattr(music, "configured_endpoint", lambda name, port: ("http://ma.local:8095", "ma-secret"))

    async def fake_ma_command(client, url, token, command, args=None):
        if command == "music/playlists/library_items":
            return [{"uri": "ytmusic://playlist/PL1", "item_id": "PL1", "provider": "ytmusic", "name": "Big List"}]
        if command in ("music/playlists/playlist_tracks", "music/albums/album_tracks"):
            return [
                {
                    "uri": f"ytmusic://track/vid{i:08d}",
                    "name": f"Track {i}",
                    "artists": [{"name": "Artist"}],
                    "provider_mappings": [{"provider_instance": "ytmusic", "item_id": f"vid{i:08d}", "available": True}],
                }
                for i in range(200)
            ]
        if command == "music/tracks/get_track":
            iid = (args or {}).get("item_id", "vid00000000")
            return {
                "uri": f"ytmusic://track/{iid}",
                "name": "Single Track",
                "artists": [{"name": "Artist"}],
                "provider_mappings": [{"provider_instance": "ytmusic", "item_id": iid, "available": True}],
            }
        return []

    monkeypatch.setattr(music, "_ma_command", fake_ma_command)

    def fake_extract(video_id):
        if yt_fail:
            raise RuntimeError("yt-dlp failed")
        return f"https://cdn.example/{video_id}.m4a", {"User-Agent": "Test"}, "audio/mp4"

    monkeypatch.setattr(music, "_extract_ytmusic_stream", fake_extract)
    monkeypatch.setattr(music.httpx, "AsyncClient", _FakeAsyncClient)

    app = FastAPI()

    async def identity(request):
        return request.headers.get("x-astra-terminal", "atlas-terminal")

    music.install_music_routes(app, identity, vault=None)
    return app


def test_large_playlists_do_not_exhaust_tickets_and_issue_on_demand(monkeypatch):
    app = _build_test_app(monkeypatch)
    with TestClient(app) as client:
        for i in range(10):
            res = client.post(
                "/v1/music/play",
                headers={"x-astra-terminal": "atlas"},
                json={"uri": "ytmusic://playlist/PL1", "title": f"Playlist {i}", "media_type": "playlist"},
            )
            assert res.status_code == 200
            data = res.json()
            assert data["ok"] is True
            assert data["mode"] == "playlist_tablet"
            assert len(data["tracks"]) == 200
            assert data["tracks"][0]["path"].startswith("/v1/music/stream/")
            assert all(t["path"] == "" for t in data["tracks"][1:])

        diag = client.get("/v1/music/diagnostics", headers={"x-astra-terminal": "atlas"}).json()
        assert diag["allocated_tickets"] <= music.MAX_TICKETS_PER_TERMINAL
        assert diag["active_streams"] == 0
        assert diag["revoked_tickets"] >= 2

        # On-demand ticket issuance for track #50 works
        t_res = client.post(
            "/v1/music/ticket",
            headers={"x-astra-terminal": "atlas"},
            json={"uri": "ytmusic://track/vid00000050", "title": "Track 50"},
        )
        assert t_res.status_code == 200
        path = t_res.json()["path"]
        assert path.startswith("/v1/music/stream/")

        # HEAD and byte-range seeking work and do not leak active streams
        head = client.head(path)
        assert head.status_code == 200
        rng = client.get(path, headers={"Range": "bytes=0-4"})
        assert rng.status_code == 206
        assert rng.content == b"abcde"
        assert rng.headers["content-range"] == "bytes 0-4/100"

        diag_after = client.get("/v1/music/diagnostics", headers={"x-astra-terminal": "atlas"}).json()
        assert diag_after["active_streams"] == 0


def test_failed_youtube_extraction_releases_resources(monkeypatch):
    _FakeAsyncClient.closed_count = 0
    app = _build_test_app(monkeypatch, yt_fail=True)
    with TestClient(app) as client:
        res = client.post(
            "/v1/music/play",
            headers={"x-astra-terminal": "atlas"},
            json={"uri": "ytmusic://track/vid00000001", "title": "Fail Track"},
        )
        assert res.status_code == 200
        stream_path = res.json()["path"]
        stream_res = client.get(stream_path)
        assert stream_res.status_code == 502

        diag = client.get("/v1/music/diagnostics", headers={"x-astra-terminal": "atlas"}).json()
        assert diag["active_streams"] == 0
        assert diag["failed_streams"] == 1


def test_independent_terminals_and_ticket_security_and_expiry(monkeypatch):
    app = _build_test_app(monkeypatch)
    clock = [1000.0]
    monkeypatch.setattr(music.time, "monotonic", lambda: clock[0])

    with TestClient(app) as client:
        r1 = client.post("/v1/music/play", headers={"x-astra-terminal": "atlas"}, json={"uri": "ytmusic://track/vid00000001"})
        r2 = client.post("/v1/music/play", headers={"x-astra-terminal": "sovereign"}, json={"uri": "ytmusic://track/vid00000002"})
        assert r1.status_code == 200 and r2.status_code == 200
        p1, p2 = r1.json()["path"], r2.json()["path"]
        assert p1 != p2
        assert client.get(p1).status_code == 200
        assert client.get(p2).status_code == 200

        # Expired ticket is rejected and counted
        clock[0] += music.TICKET_TTL_SECONDS + 10
        assert client.get(p1).status_code == 404
        diag = client.get("/v1/music/diagnostics", headers={"x-astra-terminal": "atlas"}).json()
        assert diag["expired_tickets"] >= 1

        # Unknown / unauthorized ticket rejected
        assert client.get("/v1/music/stream/nonexistent_ticket_12345").status_code == 404


def test_loveline_and_clean_core_shutdown(tmp_path):
    from astra_core.intelligence import Router

    config = replace(Config(), api_key="test-token", voices=("test",), default_voice="test")
    ai = AIConfig(db=tmp_path / "core.sqlite3")
    terminal_id = str(uuid.uuid4())
    terminal_secret = secrets.token_hex(32)
    base_headers = {"Authorization": "Bearer test-token"}
    auth_headers = {
        **base_headers,
        "X-Astra-Terminal": terminal_id,
        "X-Astra-Terminal-Secret": terminal_secret,
    }

    with TestClient(create_app(config, router=Router(ai))) as client:
        assert hasattr(client.app.state, "music_diagnostics")
        assert hasattr(client.app.state, "music_shutdown")

        # Unregistered terminal cannot access diagnostics
        assert client.get("/v1/music/diagnostics", headers=base_headers).status_code == 403

        # Register terminal with its secret, then query diagnostics
        reg = client.post(
            "/v1/terminals",
            headers={**base_headers, "X-Astra-Terminal-Secret": terminal_secret},
            json={"id": terminal_id, "name": "Test Tablet", "profile": "Command"},
        )
        assert reg.status_code == 200

        diag = client.get("/v1/music/diagnostics", headers=auth_headers)
        assert diag.status_code == 200
        assert diag.json()["ticket_capacity"] == 512
        assert diag.json()["active_streams"] == 0
