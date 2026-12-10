import base64
import hashlib
import hmac
import importlib.util
import json
from pathlib import Path
import threading
import time
from types import SimpleNamespace

from cryptography.fernet import Fernet
from fastapi import FastAPI
from fastapi.testclient import TestClient
import httpx

from astra_core import mobile_read
from astra_core.config import Config
from astra_core.incidents import IncidentStore
from astra_core.nexus_admin import AdminStore

spec = importlib.util.spec_from_file_location("files_mobile", Path(__file__).parents[1] / "deployment/mobile/server.py")
files = importlib.util.module_from_spec(spec)
spec.loader.exec_module(files)


def make_mobile(key=None):
    salt = b"s" * 16
    password = hashlib.scrypt(b"fixture-mobile-password", salt=salt, n=16384, r=8, p=1)
    return files.Mobile({"core_key": (key or Fernet.generate_key()).decode(), "salt": salt.hex(), "password": password.hex()})


def test_core_export_auth_and_strict_projection(tmp_path, monkeypatch):
    app = FastAPI()
    store = AdminStore(tmp_path / "admin.sqlite3", Config())
    app.state.incidents = IncidentStore(store)
    with store.connection() as db:
        db.execute("""INSERT INTO incidents(incident_id,dedup_key,component_id,host,category,severity,state,
                      first_detected_at,last_observed_at,latest_event_id,payload) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                   ("inc-" + "1"*16, "d", "component", "host", "type", "warning", "active", "now", "now", "evt-1",
                    json.dumps({"incident_id": "inc-"+"1"*16, "state": "active",
                                "observed_failure": "Bearer fixture-secret", "secret_field": "private-value"})))
    key = Fernet.generate_key()
    monkeypatch.setattr(mobile_read, "load_key", lambda: key)
    mobile_read.install(app)
    stamp = f"{int(time.time())}." + "a" * 32
    mac = hmac.new(base64.urlsafe_b64decode(key), f"GET {mobile_read.EXPORT} {stamp}".encode(), hashlib.sha256).hexdigest()
    headers = {"x-astra-mobile-proof": stamp + "." + mac}
    with TestClient(app, client=(mobile_read.SOURCE, 1)) as client:
        assert client.get(mobile_read.EXPORT).status_code == 401
        assert client.post(mobile_read.EXPORT, headers=headers).status_code == 405
        reply = client.get(mobile_read.EXPORT, headers=headers)
        assert reply.status_code == 200 and "fixture" not in reply.text
        decoded = Fernet(key).decrypt(reply.content).decode()
        assert "fixture-secret" not in decoded and "private-value" not in decoded
        data = json.loads(decoded)
        assert data["max_seq"] == 0 and data["min_available_seq"] == 1
        assert data["db_instance_id"] == json.loads(Fernet(key).decrypt(client.get(mobile_read.EXPORT, headers=headers).content))["db_instance_id"]
    with TestClient(app, client=("127.0.0.1", 1)) as client:
        assert client.get(mobile_read.EXPORT, headers=headers).status_code == 403


def test_files_sessions_csrf_and_route_limits():
    mobile = make_mobile()
    with files.BoundedServer(("127.0.0.1", 0), files.Handler, mobile) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f"http://127.0.0.1:{server.server_port}"
            with httpx.Client(base_url=base) as client:
                assert client.get("/mobile-api/health").status_code == 401
                for rejected in ("/nexus-admin/vault", "/mobile-api/recovery/execute", "/mobile-api/cameras", "/mobile-api/settings"):
                    assert client.get(rejected).status_code == 404
                assert client.post("/mobile-api/login", json={}).status_code == 403
                origin = {"Origin": files.ORIGIN}
                reply = client.post("/mobile-api/login", json={"password": "fixture-mobile-password"}, headers=origin)
                assert reply.status_code == 200
                cookie = reply.headers["set-cookie"]
                assert all(flag in cookie for flag in ("Secure", "HttpOnly", "SameSite=Strict", "Path=/"))
                headers = {**origin, "Cookie": cookie.split(";")[0]}
                assert client.get("/mobile-api/health", headers=headers).json()["data_state"] == "disconnected"
                assert client.post("/mobile-api/logout", json={}, headers=headers).status_code == 403
                headers["X-CSRF-Token"] = reply.json()["csrf_token"]
                assert client.post("/mobile-api/logout", json={}, headers=headers).status_code == 200
                assert client.get("/mobile-api/health", headers=headers).status_code == 401
                for _ in range(4):
                    assert client.post("/mobile-api/login", json={"password": "incorrect"}, headers=origin).status_code == 401
                assert client.post("/mobile-api/login", json={"password": "incorrect"}, headers=origin).status_code == 429
        finally:
            server.shutdown()
            thread.join(2)


def test_files_cache_stale_offline_and_cursor_continuity(monkeypatch, tmp_path):
    cache = tmp_path / "snapshot.json"
    key = Fernet.generate_key()
    mobile = make_mobile(key)
    mobile.cache_path = cache
    epoch = "a" * 32
    data = {"incidents": [{"incident_id": "inc-"+"1"*16, "state": "active"}], "events": [{"seq": 5}],
            "db_instance_id": epoch, "min_available_seq": 5, "max_seq": 5}

    def upstream(path, _, headers=None):
        if path == "/ready":
            return b'{"status":"ok"}'
        assert headers["X-Astra-Mobile-Proof"]
        return Fernet(key).encrypt(json.dumps(data).encode())

    monkeypatch.setattr(files, "fetch", upstream)
    mobile.collect()
    assert mobile.health()["data_state"] == "current"
    assert mobile.serve_data("/incidents/events", "since_seq=4")[1]["next_seq"] == 5
    for query in ("since_seq=3", "since_seq=8", "since_seq=4&db_instance_id=" + "b"*32):
        assert mobile.serve_data("/incidents/events", query)[1]["resync_required"]
    assert mobile.serve_data("/incidents", "")[1]["snapshot_cursor"] == 5
    monkeypatch.setattr(files, "fetch", lambda *args: (_ for _ in ()).throw(OSError()))
    mobile.collect()
    assert mobile.health()["core"] == "offline" and mobile.health()["data_state"] == "stale"
    assert mobile.serve_data("/incidents", "")[0] == 200
