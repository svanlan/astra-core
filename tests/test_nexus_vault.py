from contextlib import closing
import sqlite3

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from astra_core.config import Config
from astra_core.infrastructure import Settings
from astra_core.nexus_vault import Vault
from astra_core.nexus_admin import AdminStore


def test_vault_authenticated_write_only_and_isolated_restore(tmp_path, monkeypatch):
    from astra_core import nexus_admin, nexus_vault
    from astra_core.api import create_app
    from astra_core.intelligence import AIConfig, Router
    from test_intelligence import Model

    key = Fernet.generate_key()
    monkeypatch.setattr(nexus_vault, "service_vault_key", lambda: key)

    async def unlocked(request):
        return request.cookies.get("astra_terminal_session") == "admin"

    monkeypatch.setattr(nexus_admin, "terminal_unlocked", unlocked)
    url = "http://127.0.0.1:8766"
    owner = {"Origin": url, "Cookie": "astra_terminal_session=admin"}
    router = Router(AIConfig(db=tmp_path / "conversation.db"), Model("ollama"))
    app = create_app(Config(), router=router)
    path = "/nexus-admin/vault"
    first = "fixture-secret-first"
    second = "fixture-secret-replacement"
    with TestClient(app, base_url=url, client=("127.0.0.1", 1234)) as client:
        assert client.get(path).status_code == 401
        assert client.put(path + "/sonarr", headers={"Origin": url}, json={"kind": "token", "token": first}).status_code == 401
        for token in (first, second):
            assert client.put(path + "/sonarr", headers=owner, json={"kind": "token", "token": token}).status_code == 200
        data = client.get(path, headers=owner).text
        assert first not in data and second not in data and "ciphertext" not in data
        assert app.state.vault.resolve("radarr") is None
        source = tmp_path / "nexus-admin.sqlite3"
        assert second.encode() not in source.read_bytes()
        restored = tmp_path / "isolated-restore.sqlite3"
        with closing(sqlite3.connect(source)) as live, closing(sqlite3.connect(restored)) as copy:
            live.backup(copy)
        assert Vault(AdminStore(restored, Config())).resolve("sonarr")["token"] == second
        assert client.delete(path + "/sonarr", headers=owner).status_code == 422
        app.state.infrastructure.configure("sonarr", Settings(enabled=False, interval=180))
        assert client.delete(path + "/sonarr", headers=owner).status_code == 200
        assert app.state.vault.resolve("sonarr") is None
        assert client.put(path + "/custom-nas", headers=owner, json={"kind": "login", "username": "u", "password": "p"}).status_code == 200
        assert app.state.vault.resolve("custom-nas")["username"] == "u"
        assert client.delete(path + "/custom-nas", headers=owner).status_code == 200
        assert app.state.vault.resolve("custom-nas") is None
