import asyncio
import json
from dataclasses import replace
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from openai import AsyncOpenAI

from astra_core.api import create_app
from astra_core.config import Config
from astra_core.conversation import bounded_context, until_disconnect
from astra_core.intelligence import AIConfig, Router
from astra_core.providers import Answer, Ollama, OpenAIResponses, ProviderError


class Model:
    def __init__(self, name, failure=None):
        self.name = name
        self.failure = failure
        self.calls = []

    async def test(self):
        if self.failure:
            raise self.failure

    async def answer(self, instructions, messages):
        self.calls.append((instructions, messages))
        await self.test()
        return Answer("Model answer", self.name, "test-model", 30, 12)


def settings(tmp_path, **changes):
    return replace(AIConfig(db=tmp_path / "memory.sqlite"), **changes)


def terminal(client, id=None, proof="b" * 64):
    id = id or str(uuid4())
    headers = {"Authorization": "Bearer only-for-testing", "X-Astra-Terminal": id,
               "X-Astra-Terminal-Secret": proof}
    reply = client.post("/v1/terminals", headers=headers,
                        json={"id": id, "name": "Test terminal", "profile": "Command"})
    return headers, reply


def turn(client, headers, text, cloud=False, request_id=None):
    return client.post("/v1/ai/turn", headers=headers, json={
        "id": request_id or str(uuid4()), "text": text, "allow_cloud": cloud,
    })


def test_ollama_chat_and_model_detection():
    paths = []

    def response(request):
        paths.append(request.url.path)
        if request.method == "GET":
            return httpx.Response(200, json={"models": [{"name": "test:latest"}]})
        body = json.loads(request.content)
        assert body["messages"][0] == {"role": "system", "content": "ASTRA prompt"}
        assert body["messages"][1]["content"] == "Follow-up"
        assert not body["stream"] and "tools" not in body
        return httpx.Response(200, json={
            "message": {"content": "Local reply"}, "prompt_eval_count": 12, "eval_count": 4,
        })

    transport = httpx.MockTransport(response)
    answer = asyncio.run(Ollama("http://localhost:11434", "test", 15, transport).answer(
        "ASTRA prompt", [{"role": "user", "content": "Follow-up"}],
    ))
    assert paths == ["/api/tags", "/api/chat"]
    assert answer == Answer("Local reply", "ollama", "test", 12, 4)
    with pytest.raises(ProviderError, match="not installed"):
        asyncio.run(Ollama("http://localhost", "absent", 15, transport).test())
    for url in ("https://example.org", "http://169.254.169.254", "http://localhost@public.example"):
        with pytest.raises(ValueError):
            Ollama(url, "test", 10)


def test_openai_responses_with_mock_http():
    def response(request):
        if request.method == "GET":
            assert request.url.path == "/v1/models/example"
            return httpx.Response(200, json={"id": "example", "object": "model"})
        assert request.url.path == "/v1/responses"
        body = json.loads(request.content)
        assert body["store"] is False
        assert body["instructions"] == "ASTRA prompt"
        assert body["input"] == [{"role": "user", "content": "Approved text"}]
        assert "tools" not in body
        return httpx.Response(200, json={
            "id": "resp_test", "object": "response", "model": "example", "status": "completed",
            "output": [{"type": "message", "role": "assistant", "id": "msg_test", "status": "completed",
                        "content": [{"type": "output_text", "text": "Cloud reply", "annotations": []}]}],
            "usage": {"input_tokens": 12, "output_tokens": 4, "total_tokens": 16},
        })

    def factory(**kwargs):
        return AsyncOpenAI(**kwargs, http_client=httpx.AsyncClient(transport=httpx.MockTransport(response)))

    adapter = OpenAIResponses("fake-test-key", "example", 10, factory)

    async def scenario():
        await adapter.test()
        return await adapter.answer("ASTRA prompt", [{"role": "user", "content": "Approved text"}])

    assert asyncio.run(scenario()) == Answer("Cloud reply", "openai", "example", 12, 4)


def test_openai_rates_and_missing_key():
    def factory(**kwargs):
        return AsyncOpenAI(**kwargs, http_client=httpx.AsyncClient(transport=httpx.MockTransport(
            lambda request: httpx.Response(429, json={"error": {"message": "private detail"}})
        )))

    with pytest.raises(ProviderError) as error:
        asyncio.run(OpenAIResponses("fake-key", "model", 10, factory).test())
    assert (error.value.code, error.value.status) == ("cloud_rate_limit", 429)
    assert "private detail" not in str(error.value)
    with pytest.raises(ProviderError, match="OPENAI_API_KEY is missing"):
        asyncio.run(OpenAIResponses("", "model", 10, factory).test())


def test_modes_and_cloud_privacy(tmp_path):
    local, cloud = Model("ollama"), Model("openai")
    config = settings(tmp_path, cloud_enabled=True, openai_key="test", openai_model="test-model",
                      complexity_chars=20, input_price=2.0, output_price=4.0)
    router = Router(config, local, cloud)
    prefs = {"mode": "HYBRID", "cloud_allowed": True, "verbosity": "Balanced"}
    private = [{"role": "user", "content": "my private household history"}]

    def run(text, consent):
        return asyncio.run(router.answer(prefs, private, text, consent))

    assert run("hello", True).provider == "ollama"
    assert run("longer than twenty characters", False).provider == "ollama"
    assert run("longer than twenty characters", True).provider == "ollama"
    assert run("Help me debug a complicated program", True).provider == "openai"
    assert cloud.calls[-1][1] == [{"role": "user", "content": "Help me debug a complicated program"}]
    prefs["mode"] = "CLOUD_PREFERRED"
    assert run("hello", True).provider == "openai"
    assert router.estimate_cost(run("approved", True)) == 0.000108
    assert run("the password is 1234", True).provider == "ollama"
    prefs["mode"] = "LOCAL_ONLY"
    count = len(cloud.calls)
    local.failure = ProviderError("local_down", "Local unavailable.")
    with pytest.raises(ProviderError, match="Local unavailable"):
        run("longer than twenty characters", True)
    assert len(cloud.calls) == count


def test_fallback_controls(tmp_path):
    local, cloud = Model("ollama"), Model("openai", ProviderError("cloud_timeout", "Timeout.", 504))
    cfg = settings(tmp_path, cloud_enabled=True, openai_key="test", openai_model="test",
                   local_fallback=True, cloud_on_local_failure=True)
    prefs = {"mode": "CLOUD_PREFERRED", "cloud_allowed": True, "verbosity": "Balanced"}
    assert asyncio.run(Router(cfg, local, cloud).answer(prefs, [], "text", True)).provider == "ollama"
    with pytest.raises(ProviderError, match="Timeout"):
        asyncio.run(Router(replace(cfg, local_fallback=False), local, cloud).answer(prefs, [], "text", True))
    prefs["mode"] = "HYBRID"
    local.failure, cloud.failure = ProviderError("local_down", "Down."), None
    assert asyncio.run(Router(cfg, local, cloud).answer(prefs, [], "text", True)).provider == "openai"


def test_persistence_reset_clear_and_isolation(tmp_path):
    provider = Model("ollama")
    cfg = settings(tmp_path)
    config = Config(api_key="only-for-testing")
    first = TestClient(create_app(config, router=Router(cfg, provider)))
    owner, registered = terminal(first)
    assert registered.status_code == 200
    other, _ = terminal(first, proof="c" * 64)
    request_id = str(uuid4())
    assert turn(first, owner, "The first color is violet.", request_id=request_id).status_code == 200
    assert turn(first, owner, "The first color is violet.", request_id=request_id).status_code == 200
    assert len(provider.calls) == 1
    assert turn(first, owner, "Different content", request_id=request_id).status_code == 409
    assert first.get("/v1/ai/state", headers=other).json()["history"] == []
    assert first.get("/v1/ai/state", headers={**owner, "X-Astra-Terminal-Secret": "c" * 64}).status_code == 403
    assert terminal(first, owner["X-Astra-Terminal"], "c" * 64)[1].status_code == 403
    assert first.get("/v1/ai/state", headers={"X-Astra-Terminal": owner["X-Astra-Terminal"]}).status_code == 401

    second = TestClient(create_app(config, router=Router(cfg, provider)))
    initial = second.get("/v1/ai/state", headers=owner).json()
    assert initial["history"][0]["heard"] == "The first color is violet."
    assert turn(second, owner, "What was it?", cloud=False).status_code == 200
    assert [msg["role"] for msg in provider.calls[-1][1]] == ["user", "assistant", "user"]
    assert provider.calls[-1][1][0]["content"] == "The first color is violet."
    prefs = {**initial["preferences"], "voice": "bm_george", "named_scenes": ["Reading"]}
    assert second.post("/v1/ai/preferences", headers=owner, json=prefs).status_code == 200
    reset = second.post("/v1/ai/operation", headers=owner, json={"action": "reset"}).json()
    assert reset["session"] != initial["session"] and reset["history"] == []
    assert reset["preferences"]["named_scenes"] == ["Reading"]
    second.post("/v1/ai/operation", headers=owner, json={"action": "clear_history"})
    import sqlite3
    with sqlite3.connect(cfg.db) as db:
        assert db.execute("SELECT COUNT(*) FROM message").fetchone()[0] == 0
    cleared = second.post("/v1/ai/operation", headers=owner, json={"action": "clear_preferences"}).json()
    assert cleared["preferences"]["voice"] == ""


def test_memory_disabled_validation_and_recovery(tmp_path):
    fail = ProviderError("local_model_missing", "Model missing.")
    provider = Model("ollama", fail)
    config = Config(api_key="only-for-testing")
    cfg = settings(tmp_path)
    client = TestClient(create_app(config, router=Router(cfg, provider)))
    owner, _ = terminal(client)
    assert turn(client, owner, "   ").status_code == 422
    assert turn(client, owner, "x" * 3001).status_code == 422
    assert turn(client, owner, "Question").json()["error"]["code"] == "local_model_missing"
    state = client.get("/v1/ai/state", headers=owner).json()
    assert state["history"] == []
    prefs = {**state["preferences"], "memory_enabled": False}
    assert client.post("/v1/ai/preferences", json=prefs, headers=owner).status_code == 200
    provider.failure = None
    assert turn(client, owner, "Transient").status_code == 200
    assert len(client.get("/v1/ai/state", headers=owner).json()["history"]) == 1
    rebooted = TestClient(create_app(config, router=Router(cfg, provider)))
    assert rebooted.get("/v1/ai/state", headers=owner).json()["history"] == []
    assert len(bounded_context([{"heard": "a", "response": "b"}] * 25, limit=4)) == 4


def test_disconnect_cancels_provider_work():
    async def scenario():
        cleanup = asyncio.Event()

        class Request:
            async def is_disconnected(self):
                return True

        async def inference():
            try:
                await asyncio.sleep(10)
            finally:
                cleanup.set()

        with pytest.raises(ProviderError) as error:
            await until_disconnect(Request(), inference())
        assert error.value.code == "cancelled"
        assert cleanup.is_set()

    asyncio.run(scenario())


def test_terminal_can_select_only_operator_approved_cloud_models(tmp_path):
    cfg = settings(tmp_path, openai_model="primary", openai_models=("alternate",))
    client = TestClient(create_app(Config(api_key="only-for-testing"), router=Router(cfg, Model("ollama"))))
    owner, _ = terminal(client)
    state = client.get("/v1/ai/state", headers=owner).json()
    assert state["cloud_models"] == ["primary", "alternate"]
    prefs = {**state["preferences"], "cloud_model": "unknown"}
    assert client.post("/v1/ai/preferences", headers=owner, json=prefs).status_code == 422
    prefs["cloud_model"] = "alternate"
    detail = client.post("/v1/ai/preferences", headers=owner, json=prefs).json()
    assert detail["cloud_model"] == "alternate"


def test_distributed_ollama_gpu_options_cooldown_and_recovery(monkeypatch):
    from astra_core.intelligence import LocalFailover

    requests = []
    down = False
    clock = 100.0

    def respond(request):
        if request.method == "GET":
            return httpx.Response(200, json={"models": [{"name": "test:latest"}]})
        body = json.loads(request.content)
        requests.append((request.url.host, body))
        if request.url.host == "192.168.68.81" and down:
            raise httpx.ConnectError("fixture", request=request)
        message = {"model": "test", "message": {"content": '{"action":"chat"}'}, "done": True}
        return (httpx.Response(200, text=json.dumps(message) + "\n") if body["stream"]
                else httpx.Response(200, json=message))

    transport = httpx.MockTransport(respond)
    primary = Ollama("http://192.168.68.81:11434", "test", 10, transport, num_gpu=None)
    fallback = Ollama("http://127.0.0.1:11434", "test", 10, transport, num_gpu=0)
    local = LocalFailover(primary, fallback, 10)
    monkeypatch.setattr("astra_core.intelligence.time", type("Clock", (), {"monotonic": staticmethod(lambda: clock)}))

    async def run():
        nonlocal down, clock
        await local.structured("plan", [], {"type": "object"})
        down = True
        await local.lighting_intent("lights", "test", {"type": "object"})
        await local.answer("reply", [])
        assert local.diagnostics() == {"active_node":"fallback", "primary_available":False,
                                      "fallback_available":True,"fallback_used":True,"last_failure":"local_unavailable"}
        clock += 11
        down = False
        chunks = []

        async def emit(text, provider):
            chunks.append(text)

        await local.answer_stream("reply", [], emit)
        assert chunks == ['{"action":"chat"}']
        assert local.diagnostics()["active_node"] == "primary"

    asyncio.run(run())
    assert [host for host, _ in requests] == ["192.168.68.81", "192.168.68.81", "127.0.0.1",
                                                 "127.0.0.1", "192.168.68.81"]
    assert all(body["options"].get("num_gpu") == (0 if host == "127.0.0.1" else None)
               for host, body in requests)
    assert all(not body["think"] and body["options"]["num_ctx"] == 8192 for _, body in requests)


def test_distributed_stream_never_replays_output():
    from astra_core.intelligence import LocalFailover

    class Interrupted:
        async def answer_stream(self, instructions, messages, emit):
            await emit("partial", "ollama")
            raise ProviderError("local_unavailable", "fixture interruption")

    class Backup:
        async def answer_stream(self, instructions, messages, emit):
            pytest.fail("fallback must not repeat partial output")

    async def run():
        chunks = []
        async def emit(text, provider):
            chunks.append(text)

        with pytest.raises(ProviderError, match="fixture interruption"):
            await LocalFailover(Interrupted(), Backup(), 10).answer_stream("reply", [], emit)
        assert chunks == ["partial"]

    asyncio.run(run())


def test_distributed_plan_fallback_executes_validated_command_once(tmp_path):
    from astra_core.intelligence import LocalFailover

    class Planner:
        def __init__(self, plan):
            self.plan = plan

        async def structured(self, instructions, messages, schema):
            return Answer(self.plan, "ollama", "test")

    router = Router(settings(tmp_path), local=LocalFailover(
        Planner("unusable"), Planner('{"action":"light"}'), 10))
    executed = []

    async def plan(adapter):
        reply = await adapter.structured("plan", [], {"type": "object"})
        assert json.loads(reply.text) == {"action": "light"}

        async def execute():
            executed.append("light")
            return Answer("Done.", "local_tool", "fixture")

        return execute

    preferences = {"mode":"LOCAL_ONLY", "verbosity":"Concise", "cloud_allowed":False}
    response = asyncio.run(router.answer(preferences, [], "switch light", False, lighting=plan))
    assert response.text == "Done."
    assert executed == ["light"]
