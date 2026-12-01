import asyncio
import httpx
from fastapi.testclient import TestClient

from astra_core.plex import plex_health


def test_plex_health_never_returns_token(monkeypatch):
    monkeypatch.setenv("ASTRA_PLEX_URL", "http://192.168.68.83:32400")
    monkeypatch.setenv("ASTRA_PLEX_TOKEN", "fixture-private")
    for code, text, expected in [(200, '{"MediaContainer":{}}', "operational"), (401, "", "degraded"),
                                 (503, "Database migration", "maintenance"), (503, "", "offline")]:
        def handler(request):
            assert request.headers["X-Plex-Token"] == "fixture-private"
            return httpx.Response(code, text=text)
        result = asyncio.run(plex_health(transport=httpx.MockTransport(handler)))
        assert result["status"] == expected
        assert "fixture-private" not in str(result)


def test_recovery_controls_require_admin_and_reject_execution(tmp_path, monkeypatch):
    from astra_core import nexus_admin
    from astra_core.api import create_app
    from astra_core.config import Config
    from astra_core.intelligence import AIConfig, Router
    from test_intelligence import Model

    async def unlocked(request):
        return request.cookies.get("astra_terminal_session") == "admin"

    monkeypatch.setattr(nexus_admin, "terminal_unlocked", unlocked)
    router = Router(AIConfig(db=tmp_path / "conversation.db"), Model("ollama"))
    url = "http://127.0.0.1:8766"
    owner = {"Origin": url, "Cookie": "astra_terminal_session=admin"}
    path = "/nexus-admin/recovery"
    with TestClient(create_app(Config(), router=router), base_url=url, client=("127.0.0.1", 1234)) as client:
        assert client.get(path).status_code == 401
        assert client.put(path + "/maintenance/plex", headers={"Origin": url}, json={"enabled": True}).status_code == 401
        assert client.put(path + "/maintenance/gluetun", headers=owner, json={"enabled": True}).status_code == 404
        assert client.put(path + "/maintenance/plex", headers=owner, json={"enabled": True}).status_code == 200
        assert client.get(path, headers=owner).json()["maintenance"] == {"plex": True}
        assert client.put(path + "/settings", headers=owner, json={"failure_threshold": 11}).status_code == 422
        assert client.post(path + "/execute/nexus", headers=owner).status_code == 403
        thresholds = {"warning": 81, "critical": 91, "emergency": 96}
        assert client.put(path + "/storage-thresholds", headers={"Origin": url}, json=thresholds).status_code == 401
        assert client.put(path + "/storage-thresholds", headers=owner, json={**thresholds, "warning": 95}).status_code == 422
        assert client.put(path + "/storage-thresholds", headers=owner, json=thresholds).status_code == 200
        assert client.get(path, headers=owner).json()["storage_thresholds"] == thresholds
