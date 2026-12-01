import asyncio

import pytest
from fastapi.testclient import TestClient

from astra_core.config import Config
from astra_core.nexus_admin import AdminStore
from astra_core.nexus_media import Add, MediaError, MediaManager, MonitorChange


def test_add_rechecks_duplicate_settings_and_disables_search(tmp_path):
    class Adapter:
        def __init__(self):
            self.writes = []
            self.library = []
            self.item = lambda row: row

        async def request(self, path, method="GET", **options):
            if method == "POST":
                self.writes.append(options["payload"])
                return {"id": 19}
            return {"/series": self.library, "/qualityprofile": [{"id": 1}],
                    "/rootfolder": [{"id": 2, "path": "/operator-approved"}],
                    "/series/lookup": [{"tvdbId": 3, "title": "Fixture", "qualityProfileId": 100}]}[path]

    async def run():
        service = Adapter()
        manager = MediaManager(None, AdminStore(tmp_path / "admin.db", Config()))
        form = Add(identifier=3, profile=1, folder=2, monitored=True, confirm=True)
        assert await manager.add("sonarr", form, service) == {"id": 19}
        payload = service.writes[0]
        assert payload["rootFolderPath"] == "/operator-approved" and payload["qualityProfileId"] == 1
        assert payload["addOptions"]["searchForMissingEpisodes"] is False
        service.library.append({"tvdbId": 3})
        with pytest.raises(MediaError, match="already exists"):
            await manager.add("sonarr", form, service)
        assert len(service.writes) == 1

    asyncio.run(run())


def test_monitor_keeps_folder_and_never_moves_files(tmp_path):
    class Adapter:
        item = staticmethod(lambda row: row)

        async def request(self, path, method="GET", **options):
            if method == "GET":
                return {"id": 8, "monitored": True, "path": "/existing", "qualityProfileId": 2}
            assert options["query"] == {"moveFiles": "false"}
            assert options["payload"]["path"] == "/existing" and options["payload"]["qualityProfileId"] == 2
            return options["payload"]

    manager = MediaManager(None, AdminStore(tmp_path / "admin.db", Config()))
    result = asyncio.run(manager.change_monitor("radarr", 8, MonitorChange(monitored=False), Adapter()))
    assert result["monitored"] is False


def test_media_routes_require_session_and_confirmation(tmp_path, monkeypatch):
    from astra_core import nexus_admin
    from astra_core.api import create_app
    from astra_core.intelligence import AIConfig, Router
    from test_intelligence import Model

    async def unlocked(request):
        return request.cookies.get("astra_terminal_session") == "admin"

    monkeypatch.setattr(nexus_admin, "terminal_unlocked", unlocked)
    router = Router(AIConfig(db=tmp_path / "conversation.db"), Model("ollama"))
    url = "http://127.0.0.1:8766"
    owner = {"Origin": url, "Cookie": "astra_terminal_session=admin"}
    with TestClient(create_app(Config(), router=router), base_url=url, client=("127.0.0.1", 1234)) as client:
        path = "/nexus-admin/media/sonarr/library"
        assert client.get(path).status_code == 401
        body = {"identifier": 3, "profile": 1, "folder": 2, "monitored": False, "confirm": False}
        assert client.post(path, headers=owner, json=body).status_code == 422
        assert client.delete(path + "/3", headers=owner).status_code == 404


def test_artwork_uses_authenticated_api_path():
    import httpx
    from astra_core.nexus_media import Service

    def upstream(request):
        assert request.url.path == "/api/v3/mediacover/8/poster.jpg"
        assert request.headers["X-Api-Key"] == "fixture-private"
        return httpx.Response(200, content=b"fixture", headers={"content-type": "image/jpeg"})

    async def run():
        async with httpx.AsyncClient(base_url="http://127.0.0.1", transport=httpx.MockTransport(upstream),
                                     headers={"X-Api-Key": "fixture-private"}) as client:
            assert await Service(client, "sonarr", ["fixture-private"]).request("/mediacover/8/poster.jpg", artwork=True) == (b"fixture", "image/jpeg")

    asyncio.run(run())
