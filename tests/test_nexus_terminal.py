import importlib.util
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

path = Path(__file__).resolve().parents[1] / "nexus-terminal/server.py"
spec = importlib.util.spec_from_file_location("operator", path)
terminal = importlib.util.module_from_spec(spec)
spec.loader.exec_module(terminal)


def test_operator_lock_rate_origin_and_reattach(tmp_path):
    password = "automated-only fixture password"
    terminal.set_password(password, tmp_path)
    clock = [100.0]
    app = terminal.create_app(tmp_path, {"fixture": {"host":"fixture", "user":"tester","type":"SSH"}},
                              lambda _: ["/bin/sh", "-i"], clock=lambda: clock[0])
    headers = {"Host":"127.0.0.1:8767", "Origin":terminal.ORIGIN}
    with TestClient(app, client=("127.0.0.1",1), base_url="https://127.0.0.1:8767") as client:
        embedded = client.get("/", headers={"Sec-Fetch-Site":"same-site","Sec-Fetch-Dest":"iframe"})
        assert embedded.status_code == 200
        assert "frame-ancestors http://127.0.0.1:8766" in embedded.headers["content-security-policy"]
        assert client.get("/api/status", headers={"Sec-Fetch-Site":"same-site"}).status_code == 404
        assert client.post("/api/sessions", json={"profile":"fixture"},headers=headers).status_code == 401
        assert client.post("/api/unlock", json={"password":password},headers={**headers,"Origin":"https://external.invalid"}).status_code == 404
        for _ in range(5):
            assert client.post("/api/unlock", json={"password":"incorrect"},headers=headers).status_code == 401
        assert client.post("/api/unlock", json={"password":password},headers=headers).status_code == 429
        clock[0] += 301
        assert client.post("/api/unlock",json={"password":password},headers=headers).status_code == 200
        assert client.post("/api/sessions",json={"profile":"unknown"},headers=headers).status_code == 422
        one = client.post("/api/sessions",json={"profile":"fixture"},headers=headers).json()["id"]
        two = client.post("/api/sessions",json={"profile":"fixture"},headers=headers).json()["id"]
        assert one != two
        with client.websocket_connect("wss://127.0.0.1:8767/ws/"+one,headers=headers) as ws:
            ws.send_json({"kind":"input","data":"printf 'ONE-%s\\n' 'OK'\n"})
            reply = b""
            while b"ONE-OK" not in reply: reply += ws.receive_bytes()
            ws.close()
            time.sleep(.10)
        with client.websocket_connect("wss://127.0.0.1:8767/ws/"+two,headers=headers) as ws:
            ws.send_json({"kind":"input","data":"printf 'TWO-%s\\n' 'OK'\n"})
            reply = b""
            while b"TWO-OK" not in reply: reply += ws.receive_bytes()
            assert b"ONE-OK" not in reply
            assert client.post("/api/lock",headers=headers).status_code == 200
            with pytest.raises(WebSocketDisconnect) as disconnected:
                ws.receive_bytes()
            assert disconnected.value.code == 4001
            time.sleep(.10)
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect("wss://127.0.0.1:8767/ws/"+one,headers=headers): pass
        assert client.post("/api/unlock",json={"password":password},headers=headers).status_code == 200
        with client.websocket_connect("wss://127.0.0.1:8767/ws/"+one,headers=headers) as ws:
            assert b"ONE-OK" in ws.receive_bytes()
            clock[0] += terminal.SESSION_SECONDS + 1
            with pytest.raises(WebSocketDisconnect):
                ws.receive_bytes()
            time.sleep(.10)
        assert not client.get("/api/status",headers=headers).json()["unlocked"]


def test_session_is_fixed_sixty_minutes_and_supports_explicit_extend(tmp_path):
    password = "fixture long password"
    terminal.set_password(password, tmp_path)
    clock = [10.0]
    app = terminal.create_app(tmp_path, {"fixture": {"host":"fixture","user":"tester","type":"SSH"}},
                              lambda _: ["/bin/sh", "-i"], clock=lambda: clock[0])
    headers = {"Host":"127.0.0.1:8767","Origin":terminal.ORIGIN}
    with TestClient(app, client=("127.0.0.1",1), base_url="https://127.0.0.1:8767") as client:
        reply = client.post("/api/unlock", json={"password":password}, headers=headers)
        assert reply.json()["remaining"] == 3600 and "Max-Age=3600" in reply.headers["set-cookie"]
        clock[0] += 3599
        session = client.post("/api/sessions", json={"profile":"fixture"}, headers=headers).json()["id"]
        assert client.delete("/api/sessions/"+session, headers=headers).status_code == 200
        assert client.get("/api/status", headers=headers).json()["remaining"] == 1
        ext = client.post("/api/extend", headers=headers)
        assert ext.status_code == 200 and ext.json()["remaining"] == 3600 and "Max-Age=3600" in ext.headers["set-cookie"]
        clock[0] += 3600
        assert client.get("/api/status", headers=headers).json()["unlocked"] is False
        assert client.post("/api/extend", headers=headers).status_code == 401
