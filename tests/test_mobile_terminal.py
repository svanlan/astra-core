import json
from types import SimpleNamespace
from uuid import uuid4

from cryptography.fernet import Fernet
from fastapi import FastAPI
from fastapi.testclient import TestClient

from astra_core import mobile_terminal
from astra_core.home.models import Dashboard, ControlResult


def test_mobile_scope_and_execution(tmp_path, monkeypatch):
    key = Fernet.generate_key()
    path = tmp_path / "key"
    path.write_bytes(key)
    monkeypatch.setattr(mobile_terminal, "KEY", path)
    cipher = Fernet(key)
    calls = []

    class Lighting:
        async def dashboard(self):
            return Dashboard(status="connected", message="", stale=False, live=True, available=0, on=0, areas=[])

        async def control(self, terminal, command):
            calls.append((terminal, command))
            return ControlResult(status="confirmed", results=[])

    class Router:
        async def answer(self, prefs, history, text, allow_cloud, **options):
            assert prefs["mode"] == "LOCAL_ONLY"
            assert not allow_cloud and not history
            assert "lighting" not in options and options["personality"].profile == "family"
            return SimpleNamespace(text="4")

    profile = SimpleNamespace(model_copy=lambda **kwargs: SimpleNamespace(**kwargs["update"]))
    admin = SimpleNamespace(effective=lambda _: (0, profile))
    app = FastAPI()
    mobile_terminal.install(app, Lighting(), Router(), admin)
    url = mobile_terminal.PATH

    def message(action, **args):
        return cipher.encrypt(json.dumps({"id": str(uuid4()), "action": action, "arguments": args}).encode())

    with TestClient(app, client=(mobile_terminal.SOURCE, 2)) as client:
        assert client.post(url, content=b"invalid").status_code == 401
        home = message("home")
        result = client.post(url, content=home)
        assert json.loads(cipher.decrypt(result.content))["data"]["areas"] == []
        assert client.post(url, content=home).status_code == 409
        assert client.post(url, content=message("light", entity_id="switch.door", power=True)).status_code == 400
        assert client.post(url, content=message("light", entity_id="light.desk", power=True, brightness=50)).status_code == 400
        assert client.post(url, content=message("light", entity_id="light.desk", power=True)).status_code == 200
        assert calls[0][1].entities == ["light.desk"] and calls[0][1].change.action == "on"
        assert client.post(url, content=message("command", text="2+2", tools=True)).status_code == 400
        reply = client.post(url, content=message("command", text="2+2"))
        assert json.loads(cipher.decrypt(reply.content))["data"] == {"response": "4"}
    with TestClient(app, client=("127.0.0.1", 2)) as client:
        assert client.post(url, content=message("home")).status_code == 403


def test_camera_export_preserves_native_hls_window_and_encrypts_media(tmp_path, monkeypatch):
    from fastapi.responses import JSONResponse, Response

    key = Fernet.generate_key()
    path = tmp_path / "key"
    path.write_bytes(key)
    monkeypatch.setattr(mobile_terminal, "KEY", path)
    cipher = Fernet(key)
    app = FastAPI()
    ticket = "t" * 32
    calls = []

    async def inventory():
        return [{"id": "camera.test", "name": "Test", "stream": True, "sound": False,
                 "health": {}, "upstream_url": "rtsp://secret"}]

    async def play(request, owner, entity, *, trim_initial, safari=False):
        calls.append((owner, entity, trim_initial, safari))
        return JSONResponse({"path": f"/v1/cameras/hls/{ticket}/playlist.m3u8"})

    async def hls(request, selected, resource):
        assert selected == ticket and resource == "playlist.m3u8"
        return Response(b"#EXTM3U\nsegment-1.ts\n")

    listen_calls = []

    async def listen_for(request, terminal, entity, arm=None, session="", ack="0"):
        listen_calls.append((terminal, entity, arm, session, ack))
        return JSONResponse({"activity": False, "core_session": "b" * 32, "cursor": "0"})

    app.state.mobile_camera_relay = inventory, play, hls, listen_for
    mobile_terminal.install(app, None, None, None)
    with TestClient(app, client=(mobile_terminal.SOURCE, 3)) as client:
        def send(action, arguments):
            nonce = uuid4()
            body = cipher.encrypt(json.dumps({"id": str(nonce), "action": action, "arguments": arguments}).encode())
            response = client.post(mobile_terminal.PATH, content=body)
            return nonce, response.status_code, cipher.decrypt(response.content)

        _, status, data = send("cameras", {})
        assert status == 200 and b"secret" not in data
        _, status, _ = send("camera_play", {"entity": "camera.test", "owner": "mobile-camera-" + "a" * 32})
        assert status == 200 and calls[0][2] is False and calls[0][3] is True
        _, status, listen_data = send("camera_listen", {
            "entity": "camera.test",
            "owner": "mobile-camera-" + "a" * 32,
            "arm": "c" * 32,
            "core_session": "",
            "ack": "0",
        })
        assert status == 200 and json.loads(listen_data)["data"]["core_session"] == "b" * 32
        assert listen_calls == [("mobile-camera-" + "a" * 32, "camera.test", "c" * 32, "", "0")]
        _, status, _ = send("camera_listen", {
            "entity": "camera.test",
            "owner": "mobile-camera-" + "a" * 32,
            "arm": "invalid",
            "core_session": "",
            "ack": "0",
        })
        assert status == 400
        nonce, status, media = send("camera_hls", {"ticket": ticket, "resource": "playlist.m3u8"})
        assert status == 200 and media == nonce.bytes + b"#EXTM3U\nsegment-1.ts\n"
        _, status, _ = send("camera_hls", {"ticket": ticket, "resource": "../secret"})
        assert status == 400


def test_mobile_downloads_scope_and_validation(tmp_path, monkeypatch):
    key = Fernet.generate_key()
    path = tmp_path / "key"
    path.write_bytes(key)
    monkeypatch.setattr(mobile_terminal, "KEY", path)
    cipher = Fernet(key)
    app = FastAPI()
    calls = []

    async def get_status():
        return {"status": "ok", "queue_state": "empty", "vpn": {"status": "ok", "verified": True}, "torrents": [], "transfer": {}}

    async def control_torrent(torrent_hash, action):
        calls.append(("control", torrent_hash, action))
        return 200, {"ok": True, "action": action}

    async def get_options(service):
        calls.append(("options", service))
        return 200, {"status": "ok", "profiles": [{"id": 1, "name": "HD-1080p"}], "folders": [{"path": "/movies", "free_space": 100}]}

    async def lookup_media(service, query):
        calls.append(("lookup", service, query))
        return 200, {"status": "ok", "items": [{"id": 42, "title": "Test", "in_library": False, "monitored": False}]}

    async def add_media(service, req):
        calls.append(("add", service, req.id, req.title))
        return 200, {"ok": True, "message": "Added"}

    app.state.mobile_downloads = get_status, control_torrent, get_options, lookup_media, add_media
    mobile_terminal.install(app, None, None, None)

    with TestClient(app, client=(mobile_terminal.SOURCE, 4)) as client:
        def send(action, arguments):
            nonce = uuid4()
            body = cipher.encrypt(json.dumps({"id": str(nonce), "action": action, "arguments": arguments}).encode())
            response = client.post(mobile_terminal.PATH, content=body)
            return response.status_code, json.loads(cipher.decrypt(response.content))["data"]

        status, data = send("downloads_status", {})
        assert status == 200 and data["queue_state"] == "empty"
        status, _ = send("downloads_status", {"extra": 1})
        assert status == 400
        status, data = send("downloads_control", {"hash": "a" * 40, "action": "pause"})
        assert status == 200 and data["ok"] is True
        status, _ = send("downloads_control", {"hash": "bad", "action": "pause"})
        assert status == 400
        status, _ = send("downloads_control", {"hash": "a" * 40, "action": "delete"})
        assert status == 400
        status, data = send("downloads_options", {"service": "radarr"})
        assert status == 200 and data["profiles"][0]["name"] == "HD-1080p"
        status, data = send("downloads_lookup", {"service": "sonarr", "query": "severance"})
        assert status == 200 and data["items"][0]["id"] == 42
        status, _ = send("downloads_lookup", {"service": "prowlarr", "query": "test"})
        assert status == 400
        status, data = send("downloads_add", {
            "service": "radarr",
            "id": 42,
            "title": "Test",
            "quality_profile_id": 1,
            "root_folder_path": "/movies",
            "monitor": "all",
        })
        assert status == 200 and data["ok"] is True
        assert ("add", "radarr", 42, "Test") in calls
