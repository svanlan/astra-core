from datetime import datetime, timezone
from types import SimpleNamespace
import uuid

from fastapi import FastAPI
from fastapi.testclient import TestClient

from astra_core.nexus import install_nexus


def test_nexus_only_serves_ssh_loopback_and_returns_allowlisted_fields():
    app = FastAPI()
    terminal = SimpleNamespace(name="<ATLAS>", profile="Primary Command")
    async def ready():
        return True
    install_nexus(app, {uuid.uuid4(): (terminal, datetime.now(timezone.utc))},
                  SimpleNamespace(local=SimpleNamespace(), local_gate=SimpleNamespace(locked=lambda: False),
                                  config=SimpleNamespace(ollama_model="fixture", ollama_fallback_enabled=True)),
                  SimpleNamespace(household_timezone="America/Chicago", shared_voice="bf_emma",
                                  default_voice="legacy", tts_engine="kokoro", shared_speed=1.05,
                                  api_key="private-core-token"), "0.8.5",
                  SimpleNamespace(locked=lambda: False), ready)
    url = "http://127.0.0.1:8766"
    with TestClient(app, base_url=url, client=("192.168.68.99", 1234)) as lan:
        assert lan.get("/nexus-api/status").status_code == 404
    with TestClient(app, base_url=url, client=("127.0.0.1", 1234)) as tunnel:
        assert tunnel.get("/nexus", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 404
        assert tunnel.get("/nexus", headers={"Host": "untrusted.example"}).status_code == 404
        page = tunnel.get("/nexus")
        assert page.status_code == 200 and "frame-ancestors 'none'" in page.headers["Content-Security-Policy"]
        data = tunnel.get("/nexus-api/status")
        assert data.json()["terminals"][0]["name"] == terminal.name
        assert data.json()["intelligence"]["voice"] == "bf_emma"
        assert "private-core-token" not in data.text
        assert tunnel.get("/nexus/private.env").status_code == 404
        assert tunnel.post("/nexus-api/status").status_code == 405


def test_admin_changes_persist_and_knowledge_respects_profile(tmp_path, monkeypatch):
    from astra_core import nexus_admin
    from astra_core.api import create_app
    from astra_core.config import Config
    from astra_core.intelligence import AIConfig, Router
    from test_intelligence import Model, terminal

    async def unlocked(request):
        return request.cookies.get("astra_terminal_session") == "authorized-test-session"

    monkeypatch.setattr(nexus_admin, "terminal_unlocked", unlocked)
    config = Config(api_key="only-for-testing", shared_voice="af_bella")
    model = Model("ollama")
    router = Router(AIConfig(db=tmp_path/"conversation.db"), model)
    app = create_app(config, router=router)
    url = "http://127.0.0.1:8766"
    owner = {"Origin": url, "Cookie":"astra_terminal_session=authorized-test-session"}
    with TestClient(app, base_url=url, client=("127.0.0.1", 1234)) as client:
        identity, _ = terminal(client)
        assert client.get("/nexus-admin/personality").status_code == 401
        assert client.put("/nexus-admin/documents/new", headers={"Origin":url}, json={}).status_code == 401
        assert client.put("/nexus-admin/documents/new", headers={"Cookie":owner["Cookie"]}, json={}).status_code == 404
        initial = client.get("/nexus-admin/personality", headers=owner).json()
        update = {"revision":initial["revision"], "settings":{**initial["settings"], "family_instructions":"Use brisk language.", "speed":1.11}}
        assert client.put("/nexus-admin/personality", headers=owner, json=update).status_code == 200
        assert client.put("/nexus-admin/personality", headers=owner, json=update).status_code == 409
        assert client.get("/v1/voices", headers=identity).json()["speed"] == 1.11
        restricted = {"title":"Private jokes","content":"Restricted punchline","kind":"jokes","access":"adult"}
        assert client.put("/nexus-admin/documents/new", headers=owner,json=restricted).status_code == 200
        doc = {"title":"Workshop paint","category":"Projects","tags":"workshop, paint", "content":"The saved color is teal."}
        identifier = client.put("/nexus-admin/documents/new", headers=owner,json=doc).json()["id"]
        assert client.put("/nexus-admin/documents/"+identifier, headers=owner,json={**doc,"content":"The saved color is amber.  \n","revision":1}).status_code == 200
        reply = client.post("/v1/ai/turn",headers=identity,json={"id":str(uuid.uuid4()),"text":"What is the workshop paint?"})
        assert "amber" in reply.json()["response"]
        assert reply.json()["model"] == "knowledge library" and not model.calls
        reply = client.post("/v1/ai/turn",headers=identity,json={"id":str(uuid.uuid4()),"text":"Tell me a dirty joke."})
        assert "Restricted punchline" not in reply.json()["response"]
        assert "Use brisk language." in str(model.calls)
        assert client.get("/nexus-admin/documents?q=Projects",headers=owner).json()["items"][0]["revision"] == 2

    with TestClient(create_app(config, router=router), base_url=url, client=("127.0.0.1",1234)) as restarted:
        assert restarted.get("/nexus-admin/personality",headers=owner).json()["settings"]["voice"] == "af_bella"
        stored = restarted.get("/nexus-admin/documents?q=amber",headers=owner).json()["items"][0]
        assert stored["id"] == identifier and stored["content"] == "The saved color is amber.  \n"
        assert restarted.request("DELETE","/nexus-admin/documents/"+identifier, headers=owner,json={"revision":2}).status_code == 200
        assert not restarted.get("/nexus-admin/documents?q=amber",headers=owner).json()["items"]
        assert restarted.post("/nexus-admin/personality/rollback",headers=owner,json={"revision":1}).json()["settings"]["speed"] == 1.05


def test_adult_joke_rotation_is_guarded_and_returns_one_entry(tmp_path):
    from astra_core.config import Config
    from astra_core.nexus_admin import AdminStore, Document
    store = AdminStore(tmp_path/"admin.db", Config(shared_voice="af_bella"))
    store.write_document("one", 0, Document(title="Adult jokes",access="adult",kind="jokes",content="First fixture.\n\nSecond fixture."))
    assert not store.reference("Tell me a dirty joke.", "family")
    assert store.reference("Tell me a dirty joke.", "adult") == "First fixture."
    assert store.reference("Tell me a dirty joke.", "adult") == "Second fixture."


def test_long_instructions_and_persistent_device_profiles(tmp_path, monkeypatch):
    from astra_core import nexus_admin
    from astra_core.api import create_app
    from astra_core.config import Config
    from astra_core.intelligence import AIConfig, Router
    from test_intelligence import Model, terminal

    async def unlocked(request):
        return request.cookies.get("astra_terminal_session") == "authorized-test-session"

    monkeypatch.setattr(nexus_admin, "terminal_unlocked", unlocked)
    model = Model("ollama")
    config = Config(api_key="only-for-testing", shared_voice="af_bella")
    router = Router(AIConfig(db=tmp_path/"conversation.db", adult_only_environment=True), model)
    url = "http://127.0.0.1:8766"
    owner = {"Origin": url, "Cookie": "astra_terminal_session=authorized-test-session"}
    root = "/nexus-admin/personality"
    with TestClient(create_app(config, router=router), base_url=url, client=("127.0.0.1",1234)) as client:
        atlas, _ = terminal(client)
        sovereign, _ = terminal(client)
        device = atlas["X-Astra-Terminal"]
        device_path = root + "/devices/" + device
        initial = client.get(root, headers=owner).json()
        assert not initial["adult_allowed"]
        prefs = {**initial["settings"], "family_instructions": "😀" * 8000, "adult_instructions": "Adult style."}
        assert client.put(root, headers=owner, json={"revision":0,"settings":prefs}).status_code == 200
        prefs["family_instructions"] += "😀"
        assert client.put(root, headers=owner, json={"revision":1,"settings":prefs}).status_code == 422
        assert client.put(root+"/adult", headers={**atlas,"Origin":url}, json={"enabled":True}).status_code == 401
        assert client.put(root+"/adult", headers=owner, json={"enabled":True}).status_code == 200
        active = client.put(device_path, headers=owner, json={"profile":"adult"}).json()
        assert {x["id"]: x["active"] for x in active["devices"]} == {
            device:"adult", sovereign["X-Astra-Terminal"]:"family"}
        prompt = client.get(root+"/prompt/"+device, headers=owner).json()
        assert "Adult style." in prompt["prompt"] and "only-for-testing" not in prompt["prompt"]
        payload = {"id":str(uuid.uuid4()),"text":"Tell me a joke.","language":"en"}
        assert client.post("/v1/ai/turn", headers=atlas, json=payload).status_code == 200
        assert "Authorized adult profile" in str(model.calls[-1])
        payload["id"] = str(uuid.uuid4())
        assert client.post("/v1/ai/turn", headers=sovereign, json=payload).status_code == 200
        assert "Family profile" in str(model.calls[-1])
        reopened = nexus_admin.AdminStore(tmp_path/"nexus-admin.sqlite3", config)
        assert reopened.effective(device)[1].profile == "adult"
        assert client.get(root+"/prompt/"+device).status_code == 401
        assert reopened.effective(device)[1].profile == "adult"
        assert client.put(root+"/adult", headers=owner, json={"enabled":False}).status_code == 200
        assert reopened.effective(device)[1].profile == "family"
        assert client.put(root+"/adult", headers=owner, json={"enabled":True}).status_code == 200
        assert reopened.effective(device)[1].profile == "adult"
        assert client.put(device_path, headers=owner, json={"profile":"family"}).status_code == 200
        assert reopened.effective(device)[1].profile == "family"


def test_adult_joke_fallback_is_rotated_and_family_safe(tmp_path):
    from astra_core.config import Config
    from astra_core.nexus_admin import ADULT_JOKE_FALLBACK, AdminStore

    store = AdminStore(tmp_path/"admin.db", Config())
    request = "Tell me a dirty joke."
    assert not store.reference(request, "family")
    assert not (tmp_path/"admin.db").exists()
    assert store.reference(request, "adult") == ADULT_JOKE_FALLBACK[0]
    assert store.reference("TELL ME ANOTHER DURDY JOKE.", "adult") == ADULT_JOKE_FALLBACK[1]
    assert not store.reference("TELL ME ANOTHER DURDY JOKE.", "family")


def test_saved_adult_joke_matcher_controls_routing(tmp_path):
    from astra_core.config import Config
    from astra_core.nexus_admin import AdminStore, Document, Personality

    path = tmp_path / "admin.db"
    config = Config()
    store = AdminStore(path, config)
    store.save(0, Personality(adult_joke_words="spicy, durdy", adult_joke_phrases="One for grownups!",
                              adult_joke_fallback=False))
    store = AdminStore(path, config)
    assert not store.reference("Tell me another durdy joke.", "adult")
    store.write_document("jokes", 0, Document(title="Jokes", kind="jokes", access="adult", content="Saved punchline."))
    assert store.reference("Could you tell me a spicy joke?", "adult") == "Saved punchline."
    assert store.reference("ONE FOR GROWNUPS!", "adult") == "Saved punchline."
    assert not store.reference("ONE FOR GROWNUPS!", "family")
    assert not store.reference("I once heard one for grownups.", "adult")


def test_adult_browser_requires_persistent_device_permission(tmp_path, monkeypatch):
    from astra_core import nexus_admin
    from astra_core.api import create_app
    from astra_core.config import Config
    from astra_core.intelligence import AIConfig, Router
    from test_intelligence import Model, terminal

    async def unlocked(request):
        return request.cookies.get("astra_terminal_session") == "admin"

    monkeypatch.setattr(nexus_admin, "terminal_unlocked", unlocked)
    url = "http://127.0.0.1:8766"
    owner = {"Origin":url, "Cookie":"astra_terminal_session=admin"}
    router = Router(AIConfig(db=tmp_path/"conversation.db"), Model("ollama"))
    config = Config(api_key="only-for-testing", shared_voice="af_bella")
    path = "/nexus-admin/adult-browser"
    with TestClient(create_app(config, router=router),base_url=url,client=("127.0.0.1",1234)) as client:
        atlas, _ = terminal(client)
        fire, _ = terminal(client)
        id = atlas["X-Astra-Terminal"]
        assert client.get("/v1/adult/sites",headers=atlas).status_code == 403
        assert client.put(path+"/devices/"+id,headers={"Origin":url},json={"enabled":True}).status_code == 401
        assert client.put(path+"/devices/"+id,headers=owner,json={"enabled":True}).status_code == 200
        state = client.get("/v1/adult/sites",headers=atlas).json()
        assert [s["id"] for s in state["sites"]] == ["pornhub","myfreecams"]
        assert client.get("/v1/adult/sites/pornhub",headers=fire).status_code == 403
        assert client.get("/v1/adult/sites/pornhub",headers={**atlas,"X-Astra-Terminal-Secret":"a"*64}).status_code == 403
        for invalid in ("http://www.example.org", "https://example.org@host.org", "https://127.0.0.1", "https://host.local"):
            assert client.put(path,headers=owner,json={"revision":0,"sites":[{"name":"Invalid","url":invalid}]}).status_code == 422
        sites = [state["sites"][1], {**state["sites"][0],"enabled":False}, {"name":"Fixture","url":"https://example.org"}]
        edited = client.put(path,headers=owner,json={"revision":0,"sites":sites}).json()
        assert edited["revision"] == 1
        assert client.get("/v1/adult/sites/pornhub",headers=atlas).status_code == 404
        fixture = edited["sites"][2]["id"]

    with TestClient(create_app(config, router=router),base_url=url,client=("127.0.0.1",1234)) as reopened:
        terminal(reopened,id=id)
        assert reopened.get("/v1/adult/sites/"+fixture,headers=atlas).json()["url"] == "https://example.org"
        assert reopened.put(path+"/devices/"+id,headers=owner,json={"enabled":False}).status_code == 200
        assert reopened.get("/v1/adult/sites/"+fixture,headers=atlas).status_code == 403


def test_backup_routes_require_admin_and_validate_archive(tmp_path, monkeypatch):
    from astra_core import nexus_admin, nexus_backup
    from astra_core.api import create_app
    from astra_core.config import Config
    from astra_core.intelligence import AIConfig, Router
    from test_intelligence import Model

    calls = []

    async def unlocked(request):
        return request.cookies.get("astra_terminal_session") == "admin"

    async def broker(payload):
        calls.append(payload)
        return {"queued": True}

    monkeypatch.setattr(nexus_admin, "terminal_unlocked", unlocked)
    monkeypatch.setattr(nexus_backup, "request_backup", broker)
    url = "http://127.0.0.1:8766"
    owner = {"Origin": url, "Cookie": "astra_terminal_session=admin"}
    router = Router(AIConfig(db=tmp_path / "conversation.db"), Model("ollama"))
    with TestClient(create_app(Config(), router=router), base_url=url, client=("127.0.0.1", 1234)) as client:
        assert client.get("/nexus-admin/backup").status_code == 401
        assert client.post("/nexus-admin/backup/start", headers={"Origin": url}).status_code == 401
        assert client.post("/nexus-admin/backup/start", headers={**owner, "Origin": "http://other"}).status_code == 404
        assert client.post("/nexus-admin/backup/verify/not-an-archive", headers=owner).status_code == 422
        assert not calls
        assert client.post("/nexus-admin/backup/start", headers=owner).json() == {"queued": True}
        assert calls == [{"action": "start"}]


def test_nexus_3_assets_telemetry_and_audit(tmp_path, monkeypatch):
    from astra_core import nexus_admin
    from astra_core.api import create_app
    from astra_core.config import Config
    from astra_core.intelligence import AIConfig, Router
    from test_intelligence import Model, terminal

    async def unlocked(request):
        return request.cookies.get("astra_terminal_session") == "authorized-test-session"

    monkeypatch.setattr(nexus_admin, "terminal_unlocked", unlocked)
    url = "http://127.0.0.1:8766"
    owner = {"Origin": url, "Cookie": "astra_terminal_session=authorized-test-session"}
    router = Router(AIConfig(db=tmp_path / "conversation.db"), Model("ollama"))
    with TestClient(create_app(Config(api_key="only-for-testing"), router=router), base_url=url, client=("127.0.0.1", 1234)) as client:
        identity, reg = terminal(client)
        assert reg.status_code == 200
        assert client.get("/nexus/nexus_admin_views.js").status_code == 200
        status = client.get("/nexus-api/status").json()
        assert isinstance(status["telemetry_history"], list) and len(status["telemetry_history"]) >= 1
        assert status["terminals"][0]["id"] == identity["X-Astra-Terminal"]
        assert client.get("/nexus-admin/audit").status_code == 401
        assert client.put("/nexus-admin/documents/new", headers=owner, json={
            "title": "Audit Fixture", "content": "Hello", "kind": "reference", "access": "family"
        }).status_code == 200
        audit = client.get("/nexus-admin/audit?limit=10", headers=owner).json()["items"]
        assert any(row["action"] == "document.save" for row in audit)
