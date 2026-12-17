from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from astra_core.channels import Channels, Edit, Rule, rotation, schedule


def video(n, rating="G", show=""):
    return dict(id=str(n), name=f"Title {n}", type="episode" if show else "movie",
                series=show, season=1, episode=n, duration=3600000, year=2000+n,
                aired="", rating=rating, groups=["Comedy"], artwork_url=None, summary="")


def test_clock_rotation_and_block():
    tz = ZoneInfo("America/Chicago")
    now = int(datetime(2026,12,16,17,58,tzinfo=tz).timestamp()*1000)
    pool = [video(3,"R"), video(2,show="S"), video(1,show="S"), video(4)]
    rule = Rule(name="Test", number=5, marathon=True, hour=18, hours=2, date="2026-12-16")
    seq = rotation(pool, "seed")
    assert [i["episode"] for i in seq if i["series"]] == [1,2]
    assert len(set(i["id"] for i in seq)) == 4
    slots = schedule(pool, rule, "seed", now, tz)
    assert slots == schedule(pool, rule, "seed", now+30000, tz)
    assert slots[0]["start"] <= now < slots[0]["end"] == now+120000
    assert [s["id"] for s in slots[1:3]] == ["3","4"]
    assert all(a["end"] == b["start"] for a,b in zip(slots,slots[1:]))


def test_custom_persistence_restrictions_and_restore(tmp_path):
    db = tmp_path/"channels.sqlite3"
    items = {str(n):video(n, r) for n,r in enumerate(["G","PG","R",""])}
    def guide(edit=None, child=False):
        return Channels(db,"UTC").build(items, edit, not child, child, 1790000000000)
    assert not guide(child=True)["channels"]
    rule = Rule(name="Family", number=8, children=True, ratings="G, PG")
    data = guide(Edit(op="save",rule=rule))
    custom, auto = data["channels"]
    assert custom["count"] == 2
    assert set(guide(child=True)["titles"]) == {"0"}
    with pytest.raises(ValueError):
        guide(Edit(op="save", rule=rule))
    assert len(guide(Edit(op="delete",key=custom["key"]))["channels"]) == 1
    assert guide(Edit(op="delete",key=auto["key"]))["channels"][0]["deleted"]
    assert guide(Edit(op="reset",key=auto["key"]))["channels"][0]["count"] == 4


def test_terminal_and_admin_guards(tmp_path):
    from fastapi import FastAPI, HTTPException
    from fastapi.testclient import TestClient
    from astra_core.channels import install_channels
    from astra_core.api import read_json
    app = FastAPI()
    async def identity(request):
        return "terminal"
    async def require(request):
        if not request.headers.get("x-test-admin"):
            raise HTTPException(401)
    app.state.junior = type("Junior", (), {"get_mode":lambda self, terminal:"kids"})()
    install_channels(app,tmp_path/"channels.sqlite3","UTC",identity,require,read_json,lambda code,*args: HTTPException(code),{})
    client = TestClient(app, raise_server_exceptions=False)
    assert client.get("/nexus-api/channels").status_code == 401
    assert client.post("/nexus-api/channels",json={"op":"regenerate"}).status_code == 401
    assert client.get("/v1/media/plex/channels").status_code == 403


def test_authorized_guide_uses_plex_metadata_only(tmp_path, monkeypatch):
    from fastapi import FastAPI, HTTPException
    from fastapi.testclient import TestClient
    import httpx
    from astra_core import channels
    from astra_core.api import read_json

    paths = []
    def respond(request):
        paths.append(request.url.path)
        if request.url.path == "/library/sections":
            payload = {"Directory":[{"key":"1","type":"movie"}]}
        else:
            payload = {"Metadata":[{"type":"movie","title":"Feature","ratingKey":"15","duration":6000000,
                                    "viewOffset":1234,"Genre":[{"tag":"Horror"}],
                                    "Collection":[{"tag":"October Nights"}],"year":1991}]}
        return httpx.Response(200,json={"MediaContainer":payload})

    monkeypatch.setattr(channels, "plex_playback_config", lambda:("http://plex.invalid","test-only"))
    monkeypatch.setattr(channels, "plex_client", lambda origin, _:httpx.AsyncClient(
        base_url=origin,transport=httpx.MockTransport(respond)))
    async def authorize(request):
        return "terminal"
    app = FastAPI()
    app.state.junior = type("Junior", (), {"get_mode":lambda self, terminal:"standard"})()
    channels.install_channels(app,tmp_path/"c.sqlite3","UTC",authorize,authorize,read_json,
                              lambda code,*args:HTTPException(code),{})
    with TestClient(app) as client:
        data = client.get("/v1/media/plex/channels").json()
        assert {r["name"] for r in data["channels"]} == {"Horror","Movies","1990s","October Nights"}
        assert "position" not in data["titles"]["15"]
        result = client.post("/nexus-api/channels",json={"op":"save","rule":{"name":"Cinema","number":9}})
        assert result.json()["channels"][0]["count"] == 1
        assert client.get("/v1/media/plex/channels").json()["channels"][0]["number"] == 9
        assert paths == ["/library/sections","/library/sections/1/all"]
