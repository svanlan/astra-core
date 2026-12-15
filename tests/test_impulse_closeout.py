import json
from uuid import uuid4

from fastapi.testclient import TestClient
from astra_core.api import create_app
from astra_core.config import Config
from astra_core.intelligence import AIConfig, Router
from astra_core.providers import Answer
from astra_core.nexus_admin import AdminStore
from test_intelligence import Model, terminal, turn


def application(tmp_path, model):
    return create_app(Config(api_key="only-for-testing"),router=Router(AIConfig(db=tmp_path/"db"),model))


def test_stream_ends_at_router_boundary(tmp_path):
    consumed=[]
    class Stream(Model):
        async def answer_stream(self,prompt,messages,emit):
            for text in ("One. ","Two.","Unwanted."):
                consumed.append(text)
                if await emit(text,"ollama") is False:
                    break
            return Answer("".join(consumed),"ollama","fixture")
    with TestClient(application(tmp_path,Stream("ollama"))) as client:
        h,_=terminal(client)
        reply=client.post("/v1/ai/turn/stream",headers=h,json={"text":"Why is the sky blue?","language":"en","id":str(uuid4())})
        rows=[json.loads(row) for row in reply.text.splitlines()]
        assert consumed==["One. ","Two."]
        assert rows[-1]["turn"]["response"]=="One. Two."


def test_switch_search_clear_and_junior_no_tools(tmp_path,monkeypatch):
    profile="adult"
    monkeypatch.setattr(AdminStore,"effective",lambda self,tid:(0,self.defaults.model_copy(update={"profile":profile})))
    model=Model("ollama")
    app=application(tmp_path,model)
    with TestClient(app) as client:
        h,_=terminal(client)
        tid=h["X-Astra-Terminal"]
        db=app.state.conversation_service["db"]
        db.facts(tid,"fixture","DAHLIA",profile="adult")
        assert turn(client,h,"My test word is DAHLIA").status_code==200
        def search():
            return client.get("/v1/ai/memory?q=DAHLIA",headers=h).json()
        private=search()
        assert private["matches"] and private["facts"]
        profile="family"
        assert search()=={"conversations":[],"facts":[],"matches":[]}
        assert client.post("/v1/ai/memory",headers=h,json={"action":"delete","id":private["conversations"][0]["id"]}).status_code==404
        assert turn(client,h,"What did I tell you?").status_code==200
        assert client.post("/v1/ai/operation",headers=h,json={"action":"clear_history"}).status_code==200
        profile="adult"
        assert search()["matches"]
        app.state.junior.set_mode(tid,"kids",updated_by="test")
        result=turn(client,h,"Set a timer for 20 minutes")
        assert result.status_code==200 and db.timers(tid)==[]
        assert "JUNIOR" in model.calls[-1][0] and "DAHLIA" not in str(model.calls[-1])
        assert not search()["matches"]


def test_live_media_query_requires_fresh_evidence_and_download_auth(tmp_path,monkeypatch):
    monkeypatch.setattr(AdminStore,"effective",lambda self,tid:(0,self.defaults.model_copy(update={"profile":"adult"})))
    model=Model("ollama")
    app=application(tmp_path,model)
    with TestClient(app) as client:
        h,_=terminal(client)
        tid=h["X-Astra-Terminal"]
        async def offline():
            return {"status":"auth_failed"}
        app.state.download_status=offline
        assert turn(client,h,"What is downloading?").json()["tool"]["status"]=="unavailable"
        assert turn(client,h,"What is playing?").json()["tool"]["status"]=="unavailable"
        assert client.post("/v1/relay/state",headers=h,json={"build":138,"sentinel":False,"busy":False}).status_code==200
        async def media(target):
            assert target==tid
            return {"playing":True,"current":{"name":"Fixture title"}}
        app.state.current_media=media
        assert "Fixture title" in turn(client,h,"What is playing?").json()["response"]
        assert turn(client,h,"Pause this").json()["tool"]["status"]=="pending"
        assert not model.calls


def test_pending_memory_forget_and_speech_titles(tmp_path):
    from astra_core.nexus_memory_jobs import MemoryJobEngine
    from astra_core.nexus_knowledge import KnowledgeStore
    from astra_core.speech_text import SpokenStream
    path=tmp_path/"db"
    jobs=MemoryJobEngine(path, KnowledgeStore(path))
    saved=jobs.detect_and_enqueue("Remember that I like tea")
    jobs.detect_and_enqueue("Forget tea")
    assert jobs.process_one_job(saved["job_id"]) is None
    assert not jobs.ks.list_entries()
    stream=SpokenStream("Who is she?")
    assert stream.push("She is Dr.")==""
    assert stream.push(" Lee. She studies stars.")=="She is Dr. Lee. She studies stars."
