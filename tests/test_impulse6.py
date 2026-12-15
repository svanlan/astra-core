from astra_core.assistant_tools import parse_command
from astra_core.cortex import command_parts
from astra_core.nexus_knowledge import KnowledgeStore, KnowledgeEntryForm
from astra_core.nexus_memory_jobs import MemoryJobEngine
from astra_core.speech_text import SpokenStream


def test_memory_scope_corrections_and_archive(tmp_path):
    path = tmp_path / "test.db"
    ks = KnowledgeStore(path)
    jobs = MemoryJobEngine(path, ks)
    def teach(text, profile="family"):
        queued = jobs.detect_and_enqueue(text, profile=profile, recent_turns=[{"response":"An unrelated answer that should never become a recipe."}])
        return jobs.process_one_job(queued["job_id"])
    ks.save_entry(KnowledgeEntryForm(title="Tea",content="Tea",access_scope="admin"))
    tea = teach("Remember that I like tea")
    assert tea["status"] == "saved"
    assert any(e["content"]=="I like tea" for e in ks.list_entries())
    adult = teach("Remember that my favorite color is red","adult")
    family = teach("Don’t forget that my favorite color is green")
    assert adult["entry_id"] != family["entry_id"]
    change = teach("Actually, my favorite color is blue")
    assert change["entry_id"] == family["entry_id"] and change["status"] == "updated"
    assert "blue" in ks.retrieve_for_turn("What is my favorite color?")["context_block"]
    assert "red" not in ks.retrieve_for_turn("What is my favorite color?")["context_block"]
    assert jobs.detect_and_enqueue("I don’t like tea") is None
    assert jobs.detect_and_enqueue("Forget tea",profile="junior")["kind"]=="rejected"
    assert jobs.detect_and_enqueue("Forget what I told you about my favorite color")["kind"]=="forget"
    assert {e["access_scope"] for e in ks.list_entries()} == {"adult","admin","household"}
    assert family["entry_id"] not in {e["id"] for e in ks.list_entries()}
    assert any(e["archived"] for e in ks.list_entries(include_archived=True))


def test_command_routing():
    assert parse_command("Turn the lights off").name == "clarify_room"
    assert parse_command("Turn the lights off",room="Den").arguments["targets"] == ["Den"]
    assert parse_command("Is the den lamp on?").arguments["request"]=="status"
    assert parse_command("Make it a little brighter").arguments["change"]["delta"]==10
    assert parse_command("How long is left?").name=="clarify_remaining"
    assert parse_command("How long is left?",{"timer_focus":True}).name=="timer"
    parts=command_parts("Turn off the living room lights, turn on the bedroom lights and set a timer for 20 minutes")
    assert [parse_command(p).name for p in parts]==["lighting","lighting","timer"]


def test_short_delivery():
    text="The sun shines through the upper atmosphere, scattering blue light."
    assert SpokenStream("Why?",early_clause=True).push(text)==text


def test_room_and_timer_verification(tmp_path):
    from test_home import MockHome, AIConfig, create_app, Config, Router, Planner, TestClient, register, ask
    from astra_core.relay import Permissions
    mock = MockHome()
    app = create_app(Config(api_key="test-core-token"), router=Router(AIConfig(db=tmp_path/"memory.db"), Planner()), lighting=mock.service())
    with TestClient(app) as client:
        headers = register(client)
        assert ask(client,headers,"Turn the lights off")["tool"]["status"]=="clarification_required"
        assert not mock.calls
        app.state.relay.permission=lambda tid: Permissions(room="Kitchen")
        assert "confirmed" in ask(client,headers,"Turn the lights off")["response"]
        assert mock.calls[-1][1]["entity_id"]==["light.counter","light.kitchen"]
        ask(client,headers,"Set a timer for 20 minutes")
        assert "remaining" in ask(client,headers,"How long is left?")["response"]
        ask(client,headers,"Pause the timer")
        assert ask(client,headers,"Pause the timer")["tool"]["status"]=="unchanged"
        assert "paused" in ask(client,headers,"List timers")["response"]


def test_profile_switch_and_school_outage(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from test_home import Config, create_app, AIConfig, Router, TestClient, register, ask
    from astra_core.nexus_admin import AdminStore
    from test_intelligence import Model
    profile="adult"
    monkeypatch.setattr(AdminStore,"effective",lambda self,tid:(0,self.defaults.model_copy(update={"profile":profile})))
    model=Model("ollama")
    app=create_app(Config(api_key="test-core-token"),router=Router(AIConfig(db=tmp_path/"db"),model))
    with TestClient(app) as client:
        headers=register(client)
        ask(client,headers,"My test word is DAHLIA")
        profile="family"
        ask(client,headers,"What word did I say?")
        assert "DAHLIA" not in str(model.calls[-1])
        def offline(*args,**kwargs):
            raise TimeoutError()
        app.state.school_service=SimpleNamespace(try_conversational_query=offline)
        result=ask(client,headers,"What is on the school menu tomorrow?")
        assert result["tool"]["status"]=="unavailable"
        assert "DAHLIA" not in str(client.get("/v1/ai/state",headers=headers).json()["history"])
