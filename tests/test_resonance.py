from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from astra_core import nexus_admin
from astra_core.api import Terminal, create_app
from astra_core.audio_endpoints import AudioEndpoints, Destination
from astra_core.config import Config
from astra_core.intelligence import AIConfig, Router
from test_intelligence import Model


def test_room_selection_and_expiry():
    registry = AudioEndpoints()
    now = datetime.now(timezone.utc)
    a, b, c = [UUID(int=i) for i in range(1, 4)]

    def advertise(tid, room, available=True, age=0):
        terminal = Terminal(id=tid, name="Speaker", profile="Media",
                            audio=dict(room=room, available=available))
        registry.register(terminal, now - timedelta(seconds=age))

    def select(**kwargs):
        return registry.preview(Destination(**kwargs), now)["destination"]

    advertise(c, "Hall")
    advertise(b, "Living Room")
    advertise(a, "Living Room", age=44)
    assert select() is None
    assert select(room=" living   ROOM ") == str(a)
    assert select(source=b) == str(b)
    assert select(source=b, room="Hall") == str(c)
    assert select(terminal=c, room="Living Room") is None
    advertise(b, "Living Room", False)
    assert select(source=b) == str(a)
    assert select(terminal=b) is None
    advertise(a, "Living Room", age=45)
    assert select(source=b) is None
    assert select(room="Living Room") is None
    assert not registry.preview(Destination(), now)["endpoints"][0]["online"]
    advertise(a, "Office")
    assert select(room="Office") == str(a)
    assert select(room="Living Room") is None


def test_authenticated_registration_and_admin_preview(tmp_path, monkeypatch):
    async def unlocked(request):
        return request.cookies.get("session") == "admin"

    monkeypatch.setattr(nexus_admin, "terminal_unlocked", unlocked)
    router = Router(AIConfig(db=tmp_path / "conversation.db"), Model("ollama"))
    token = uuid4().hex
    app = create_app(Config(api_key=token), router=router)
    url = "http://127.0.0.1:8766"
    client = TestClient(app, base_url=url, client=("127.0.0.1", 1234))
    auth = {"Authorization": "Bearer " + token}
    owner = {**auth, "x-astra-terminal-secret": uuid4().hex * 2}
    terminal = dict(id=str(uuid4()), name="Desk", profile="Command")
    path = "/v1/terminals"
    preview = "/nexus-admin/audio/preview"
    client.headers["origin"] = url
    assert client.post(preview, json={}).status_code == 401
    client.cookies.set("session", "admin")
    assert client.post(path, headers=auth, json=terminal).json() == dict(status="registered", **terminal)
    payload = dict(**terminal, audio=dict(room="Office", available=True))
    assert client.post(path, headers=auth, json=payload).status_code == 403
    assert client.post(path, headers=owner, json=payload).status_code == 200
    mic = payload["audio"]["microphone"] = dict(available=True, aec=True)
    assert client.post(path, headers=auth, json=payload).status_code == 403
    mic["pcm"] = "forbidden"
    assert client.post(path, headers=owner, json=payload).status_code == 422
    del mic["pcm"]
    assert client.post(path, headers=owner, json=payload).status_code == 200
    status = client.get("/nexus-api/relay").json()["terminals"][0]
    assert status["microphone"] == dict(room="Office", online=True, **mic)
    payload["audio"]["room"] = "Hall"
    other = {**auth, "x-astra-terminal-secret": uuid4().hex * 2}
    assert client.post(path, headers=other, json=payload).status_code == 403
    assert client.post(path, headers=auth, json=terminal).status_code == 200
    assert client.post(preview, json={"room": "Office"}).json()["destination"] == terminal["id"]
    group = client.post(preview, json={"rooms": ["Office", "Hall"]}).json()
    assert group["destinations"] == {"Office": terminal["id"], "Hall": None}
    assert client.post(preview, json={"rooms": ["Office", "Hall"], "room": "Hall"}).status_code == 422
    payload["audio"]["room"] = "  "
    assert client.post(path, headers=owner, json=payload).status_code == 422
    assert client.post(path, headers=owner, json=terminal).status_code == 200
    assert client.post(preview, json={}).json() == {"endpoints": [], "destination": None}
    assert app.state.voice_coordinator.microphone(terminal["id"]) is None


def test_ducking_nexus_opt_in(tmp_path, monkeypatch):
    async def unlocked(request):
        return request.cookies.get("session") == "admin"

    monkeypatch.setattr(nexus_admin, "terminal_unlocked", unlocked)
    router = Router(AIConfig(db=tmp_path / "conversation.db"), Model("ollama"))
    app = create_app(Config(api_key=uuid4().hex), router=router)
    url = "http://127.0.0.1:8766"
    client = TestClient(app, base_url=url, client=("127.0.0.1", 1234))
    client.headers["origin"] = url
    tid = str(uuid4())
    assert not app.state.relay.permission(tid).duck_music
    action = {"action": "relay.settings.save", "target": "Office", "confirmed": True,
              "params": {"terminal_id": tid, "settings": {"duck_music": True}}}
    path = "/nexus-api/actions/execute"
    assert client.post(path, json=action).status_code == 401
    client.cookies.set("session", "admin")
    assert client.post(path, json=action).json()["verified"]
    with app.state.relay.db() as db:
        settings, = db.execute("SELECT settings FROM relay_settings WHERE terminal_id=?", (tid,)).fetchone()
    assert app.state.relay.permission(tid).model_validate_json(settings).duck_music
    assert client.get("/nexus-api/relay").json()["ducking"]["active_outputs"] == 0
    action["params"]["settings"]["duck_music"] = "invalid"
    assert client.post(path, json=action).status_code == 422
    assert app.state.relay.permission(tid).duck_music


def test_room_microphone_arbitration(tmp_path):
    import asyncio
    from astra_core.voice_arbitration import Detection

    router = Router(AIConfig(db=tmp_path / "conversation.db"), Model("ollama"))
    app = create_app(Config(api_key=uuid4().hex), router=router)
    coordinator = app.state.voice_coordinator
    coordinator.window = .01
    relay = app.state.relay
    a, b, c = [str(uuid4()) for _ in range(3)]

    def advertise(tid, room, available=True, age=0):
        terminal = Terminal(id=tid, name="Desk", profile="Command",
                            audio=dict(room=room, available=False,
                                       microphone=dict(available=available, aec=False)))
        app.state.audio_endpoints.register(terminal, datetime.now(timezone.utc) - timedelta(seconds=age))

    def claim(tid, level=-20, priority=0):
        return coordinator.claim(tid, Detection(event=uuid4(), level_dbfs=level, priority=priority))

    async def check():
        advertise(a, "Office")
        advertise(b, "OFFICE")
        advertise(c, "Hall")
        results = await asyncio.gather(claim(a), claim(b, -22, 2), claim(c, -21, 10))
        assert [r["accepted"] for r in results] == [False, True, False]
        assert coordinator.release(b, results[1]["claim"])
        advertise(a, "Office", age=45)
        advertise(b, "Office", False)
        relay.peers[c] = {"sentinel": True}
        for tid in (a, b, c):
            assert (await claim(tid))["reason"] == "microphone_unavailable"
        relay.peers[c]["sentinel"] = False
        pending = asyncio.create_task(claim(c))
        await asyncio.sleep(0)
        relay.sessions["call"] = dict(kind="intercom", source=a, target=c, status="active")
        assert not (await pending)["accepted"]
        assert not coordinator.leases

    asyncio.run(check())
