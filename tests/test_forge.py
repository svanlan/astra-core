from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from astra_core.junior import install_junior_routes


def test_forge(tmp_path):
    app = FastAPI()
    async def identity(request):
        return "atlas"
    async def admin(request):
        if not request.headers.get("x-test"):
            raise HTTPException(403)
    install_junior_routes(app, tmp_path/"junior.db", {}, identity, admin,
                          lambda code, name, msg: HTTPException(code, msg))
    client = TestClient(app, client=("127.0.0.1", 5000))
    route = "/nexus-api/junior/forge"
    web = "/kids-api/universe/progress"
    headers = {"x-test":"1"}
    def state():
        return client.get("/v1/junior/state").json()["forge"]
    profile = state()
    assert len(profile["games"]) == 17
    base = dict(game="frog",child=profile["child"],epoch=0)
    assert client.post(route,json=base).status_code == 403
    def edit(**kw):
        return client.post(route,json={**base,**kw},headers=headers)
    assert edit(title="Pond",enabled=True,assigned=["atlas"]).is_success
    assert state()["games"]["frog"]["title"] == "Pond"
    assert client.post(web,json={"forge":base}).status_code == 403
    assert edit(title="Pond",enabled=True).is_success
    report = dict(**base,score=310,stage=2,elapsed=30)
    assert client.post("/v1/junior/forge",json=report).is_success
    assert client.post(web,json={"forge":dict(report,score=210)}).is_success
    game=client.get("/nexus-api/junior/overview",headers=headers).json()["forge"]["games"]["frog"]
    assert game["score"]==310 and sum(game["seconds"].values())==60
    assert "Next stage" in game["badges"]
    assert edit(score=-1,stage=1).status_code == 422
    assert edit(score=1,stage=1,badges=[]).is_success
    assert client.post("/v1/junior/forge",json=report).status_code == 409
    assert state()["games"]["frog"]["score"] == 1
