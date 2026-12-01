import asyncio
from contextlib import asynccontextmanager
from dataclasses import replace
import json
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from astra_core.api import create_app
from astra_core.config import Config
from astra_core.home.client import HomeAssistant, HomeConfig, HomeError
from astra_core.home.lighting import Lighting
from astra_core.home.models import Control
from astra_core.intelligence import AIConfig, Router
from astra_core.providers import Answer


class MockHome:
    def __init__(self):
        self.lights = {}
        self.calls = []
        self.fail = {}
        self.ignore = set()
        self.sync = None
        self.add("kitchen", "Kitchen ceiling", "kitchen")
        self.add("counter", "Counter strip", "kitchen", parent=True)
        self.add("living", "Living lamp", "living_room")
        self.add("jensen", "Jensen lamp", "jensens_bedroom")
        self.add("closet", "Closet", "jensens_bedroom", modes=["onoff"])
        self.add("offline", "Offline Lamp", "kitchen", state="unavailable")
        self.add("old", "Obsolete bulb", "kitchen", disabled=True)
        self.add("denied", "Denied bulb", "kitchen")
        self.add("group", "Unsafe group", "kitchen", group=True)
        self.add("orphan", "Orphan bulb", "kitchen", orphan=True)
        self.add("secret", "Outside inventory", "other")

    def add(self, short, name, room, state="off", modes=None, parent=False, disabled=False,
            group=False, orphan=False):
        entity = "light." + short
        attrs = {"friendly_name": name, "supported_color_modes": modes or ["rgb", "color_temp"],
                 "brightness": 128, "min_color_temp_kelvin": 2800, "max_color_temp_kelvin": 7000}
        if group:
            attrs["entity_id"] = ["light.secret"]
        self.lights[entity] = {
            "state": {"entity_id": entity, "state": state, "attributes": attrs},
            "entry": {"entity_id": entity, "area_id": None if parent else room,
                      "device_id": "missing" if orphan else "parent" if parent else None,
                      "disabled_by": "user" if disabled else None},
        }

    async def http(self, request):
        assert request.headers["authorization"] == "Bearer test-token-only"
        path = request.url.path
        if path in self.fail:
            fault = self.fail[path]
            if fault == "malformed":
                return httpx.Response(200, content="not JSON")
            if fault == "timeout":
                raise httpx.ReadTimeout("test timeout", request=request)
            if fault == "offline":
                raise httpx.ConnectError("test unavailable", request=request)
            if fault == "redirect":
                return httpx.Response(302, headers={"Location": "https://example.invalid"})
            return httpx.Response(fault, json={"secret": "must not leak"})
        if path == "/api/":
            return httpx.Response(200, json={"message": "API running."})
        if path == "/api/config":
            return httpx.Response(200, json={"version": "test"})
        if path == "/api/services":
            return httpx.Response(200, json=[{"domain": "light"}])
        if path == "/api/states":
            return httpx.Response(200, json=[item["state"] for item in self.lights.values()]
                                  + [{"entity_id": "switch.secret", "state": "on"}])
        if path.startswith("/api/states/"):
            return httpx.Response(200, json=self.lights[path.rsplit("/", 1)[-1]]["state"])
        assert path in ("/api/services/light/turn_off", "/api/services/light/turn_on")
        data = json.loads(request.content)
        self.calls.append((path, data))
        for entity in data["entity_id"]:
            if entity not in self.ignore:
                fresh = self.lights[entity]["state"]
                fresh["state"] = "on" if path.endswith("turn_on") else "off"
                fresh["attributes"].update({key: value for key, value in data.items() if key != "entity_id"})
        return httpx.Response(200, json=[])

    @asynccontextmanager
    async def socket(self, url, **options):
        assert url == "ws://localhost:8123/api/websocket"
        assert options["proxy"] is None
        frames = asyncio.Queue()
        await frames.put({"type": "auth_required"})
        mock = self

        class Socket:
            async def send(self, raw):
                data = json.loads(raw)
                if data["type"] == "auth":
                    assert data["access_token"] == "test-token-only"
                    await frames.put({"type": "auth_ok"})
                    return
                reply = {
                    "config/area_registry/list": [
                        {"area_id": "kitchen", "name": "Kitchen", "floor_id": "main"},
                        {"area_id": "empty", "name": "Utility"},
                        {"area_id": "living_room", "name": "Living Room", "aliases": ["Den"]},
                        {"area_id": "jensens_bedroom", "name": "Jensen’s Bedroom"},
                        {"area_id": "other", "name": "Other"},
                    ],
                    "config/floor_registry/list": [{"floor_id": "main", "name": "Main floor"}],
                    "config/device_registry/list": [{"id": "parent", "area_id": "kitchen"}],
                    "config/entity_registry/list": [light["entry"] for light in mock.lights.values()],
                    "subscribe_events": None,
                }
                await frames.put({"id": data["id"], "success": True, "result": reply[data["type"]]})
                if data["type"] == "subscribe_events":
                    mock.sync = frames

            async def recv(self):
                return json.dumps(await frames.get())

        yield Socket()

    def service(self, **changes):
        config = replace(HomeConfig(enabled=True, url="http://localhost:8123", token="test-token-only",
                                    timeout=1, confirmation=0.12, show_unavailable=True,
                                    allow_areas=frozenset({"kitchen", "living_room", "jensens_bedroom"}),
                                    deny_lights=frozenset({"light.denied"}),
                                    aliases={"bedroom": "area:jensens_bedroom", "jensen's room": "area:jensens_bedroom"},
                                    zones={"downstairs": ["area:kitchen", "area:living_room"]}), **changes)
        return Lighting(config, HomeAssistant(config, httpx.MockTransport(self.http), self.socket))


def command(action, entries=None, **values):
    return Control(request_id=str(uuid4()), entities=entries or ["light.kitchen"],
                   change={"action": action, **values})


def test_discovery_registry_health_and_permissions():
    async def scenario():
        mock = MockHome()
        service = mock.service()
        assert (await service.client.health())["message"] == "API running."
        assert (await service.client.configuration())["version"] == "test"
        assert (await service.client.services())[0]["domain"] == "light"
        assert (await service.client.state("light.kitchen"))["state"] == "off"
        dashboard = await service.dashboard()
        assert dashboard.status == "connected" and dashboard.available == 5 and dashboard.on == 0
        rooms = {room.id: room for room in dashboard.areas}
        assert rooms["kitchen"].floor_name == "Main floor"
        assert rooms["empty"].count == 0
        inventory = service.lights()
        assert inventory["light.counter"].area_id == "kitchen"
        assert not inventory["light.offline"].available and not inventory["light.closet"].can_color
        for entity in ("light.old", "light.secret", "light.orphan", "light.group", "light.denied"):
            assert entity not in inventory
        for entity in ("switch.plug", "light../bad"):
            with pytest.raises(HomeError, match="Invalid light"):
                await service.light(entity)
        with pytest.raises(HomeError, match="outside"):
            await service.control("terminal", command("on", ["light.secret"]))
        assert not mock.calls
        await service.close()

    asyncio.run(scenario())


@pytest.mark.parametrize("failure,code", [
    (401, "ha_auth"), (403, "ha_auth"), ("offline", "ha_unreachable"), ("timeout", "ha_timeout"),
    ("malformed", "ha_response"), (429, "ha_rate_limited"), (503, "ha_rejected"), ("redirect", "ha_rejected"),
])
def test_request_failures_are_sanitized_and_recover(failure, code):
    async def scenario():
        mock = MockHome()
        service = mock.service()
        mock.fail["/api/states"] = failure
        snapshot = await service.dashboard()
        assert snapshot.status == code and snapshot.stale and "secret" not in snapshot.message
        assert (await service.dashboard()).status == code
        del mock.fail["/api/states"]
        service._refresh_after = 0
        assert (await service.dashboard()).status == "connected"
        await service.close()

    asyncio.run(scenario())


def test_confirmation_partial_and_idempotent_relative_change():
    async def scenario():
        mock = MockHome()
        service = mock.service()
        group = Control(request_id=str(uuid4()), area="kitchen", change={"action": "on"})
        result = await service.control("terminal", group)
        assert result.status == "partial"
        assert {item.status for item in result.results} == {"confirmed", "failed"}
        assert "light.offline" not in mock.calls[-1][1]["entity_id"]
        mock.ignore.add("light.counter")
        result = await service.control("terminal", command("off", ["light.kitchen", "light.counter"]))
        assert {item.status for item in result.results} == {"confirmed", "unconfirmed"}
        assert any(item.accepted and item.state.state == "on" for item in result.results)

        relative = command("adjust", delta=10)
        await service.control("terminal", relative)
        before = len(mock.calls)
        await service.control("terminal", relative)
        assert len(mock.calls) == before
        await service.close()

    asyncio.run(scenario())


@pytest.mark.parametrize("action,values,reported", [
    ("brightness", {"brightness": 25}, {"brightness": 64}),
    ("brightness", {"brightness": 0}, {}),
    ("color", {"rgb": [14, 81, 220]}, {"rgb_color": [14, 81, 220]}),
    ("color", {"hs": [220, 90]}, {"hs_color": [220, 90]}),
    ("color", {"color": "blue"}, {"rgb_color": [0, 0, 255]}),
    ("temperature", {"white_tone": "warm white"}, {"color_temp_kelvin": 2800}),
])
def test_service_payload_conversions(action, values, reported):
    async def scenario():
        mock = MockHome()
        service = mock.service()
        outcome = await service.control("terminal", command(action, **values))
        expected = {"entity_id": ["light.kitchen"], **reported}
        assert mock.calls[-1][1] == expected
        if action == "brightness" and values["brightness"] == 0:
            assert mock.calls[-1][0].endswith("turn_off")
        assert outcome.status == "confirmed"
        await service.close()

    asyncio.run(scenario())


def test_boundaries_and_fresh_toggle():
    async def scenario():
        mock = MockHome()
        service = mock.service()
        await service.dashboard()
        mock.lights["light.kitchen"]["state"]["state"] = "on"
        result = await service.control("terminal", command("toggle"))
        assert result.status == "confirmed" and mock.calls[-1][0].endswith("turn_off")
        invalid = await service.control("terminal", command("temperature", kelvin=2000))
        assert invalid.results[0].status == "failed" and "range" in invalid.results[0].message
        unsupported = await service.control("terminal", command("color", ["light.closet"], color="blue"))
        assert unsupported.results[0].status == "failed" and "support" in unsupported.results[0].message
        mock.fail["/api/services/light/turn_on"] = "timeout"
        outcome = await service.control("terminal", command("on"))
        assert outcome.results[0].status == "unknown" and outcome.results[0].accepted is None
        await service.close()

    asyncio.run(scenario())


def test_ws_discovery_and_live_state_event():
    async def scenario():
        mock = MockHome()
        service = mock.service()
        service.start()
        for _ in range(25):
            if mock.sync is not None:
                break
            await asyncio.sleep(0.01)
        assert (await service.dashboard()).on == 0
        new_state = {"entity_id": "light.kitchen", "state": "on"}
        await mock.sync.put({"event": {"event_type": "state_changed",
                                      "data": {"entity_id": "light.kitchen", "new_state": new_state}}})
        await asyncio.sleep(0)
        assert (await service.dashboard()).on == 1
        await service.close()

    asyncio.run(scenario())


PLANS = {
    "Turn on the kitchen lights.": {"request": "change", "targets": ["kitchen"], "change": {"action": "on"}},
    "Turn off Jensen's bedroom lights.": {"request": "change", "targets": ["Jensen's bedroom"], "change": {"action": "off"}},
    "Make the living room blue.": {"request": "change", "targets": ["living room"], "change": {"action": "color", "color": "blue"}},
    "Dim the kitchen to 25%.": {"request": "change", "targets": ["kitchen"], "change": {"action": "brightness", "brightness": 25}},
    "Set the bedroom to warm white.": {"request": "change", "targets": ["bedroom"], "change": {"action": "temperature", "white_tone": "warm white"}},
    "Which lights are on?": {"request": "status", "scope": "all", "only_on": True},
    "Turn off every light except the bedroom.": {"request": "change", "scope": "all", "exclude": ["the bedroom"], "change": {"action": "off"}},
    "Make them brighter.": {"request": "change", "scope": "previous", "change": {"action": "adjust", "delta": 10}},
    "Turn off all kitchen lights.": {"request": "change", "scope": "all", "change": {"action": "off"}},
    "Turn off every light except the kitchen and bedroom.": {"request": "change", "scope": "all", "exclude": ["bedroom"], "change": {"action": "off"}},
    "Make the lights run a command.": {"request": "change", "targets": ["lights"], "change": {"action": "shell"}},
    "Turn on the living room.": {"request": "change", "targets": ["living room"], "change": {"action": "on"}},
    "Den.": {"request": "clarify", "targets": ["Den"]},
}


class Planner:
    def __init__(self, provider="ollama"):
        self.provider = provider

    async def lighting_intent(self, instructions, text, schema):
        assert "No device list is supplied" in instructions
        intent = PLANS[text]
        action = intent["request"]
        change = dict(intent.get("change", {}))
        if change:
            action = change.pop("action")
        elif action == "status" and intent.get("only_on"):
            action = "status_on"
        scope = intent.get("scope", "targets")
        targets = intent.get("targets", []) if scope == "targets" else [scope.upper()]
        value = str(next(iter(change.values()), ""))
        wire = {"action": action, "targets": targets, "exclude": intent.get("exclude", []), "value": value}
        return Answer(json.dumps(wire), self.provider, "planner")


def register(client):
    terminal = str(uuid4())
    headers = {"Authorization": "Bearer test-core-token", "X-Astra-Terminal": terminal,
               "X-Astra-Terminal-Secret": "a" * 64}
    assert client.post("/v1/terminals", headers=headers, json={
        "id": terminal, "name": "Test terminal", "profile": "Command",
    }).status_code == 200
    return headers


def ask(client, headers, text, consent=False):
    reply = client.post("/v1/ai/turn", headers=headers, json={
        "id": str(uuid4()), "text": text, "allow_cloud": consent,
    })
    assert reply.status_code == 200, reply.text
    return reply.json()


def test_natural_language_tool_calls_persist_scope_and_are_grounded(tmp_path):
    mock = MockHome()
    config = AIConfig(db=tmp_path / "memory.db")
    app = create_app(Config(api_key="test-core-token"), router=Router(config, Planner()), lighting=mock.service())
    with TestClient(app) as client:
        headers = register(client)
        missing = client.post("/v1/home/control", json=command("on").model_dump(mode="json"))
        assert missing.status_code == 401
        for sentence, expected_entities, expected in (
            ("Turn on the kitchen lights.", {"light.kitchen", "light.counter"}, {}),
            ("Turn off Jensen's bedroom lights.", {"light.jensen", "light.closet"}, {}),
            ("Make the living room blue.", {"light.living"}, {"rgb_color": [0, 0, 255]}),
            ("Dim the kitchen to 25%.", {"light.kitchen", "light.counter"}, {"brightness": 64}),
            ("Make them brighter.", {"light.kitchen", "light.counter"}, {"brightness": 89}),
            ("Set the bedroom to warm white.", {"light.jensen"}, {"color_temp_kelvin": 2800}),
            ("Turn off every light except the bedroom.", {"light.kitchen", "light.counter", "light.living"}, {}),
        ):
            result = ask(client, headers, sentence)
            assert "confirmed" in result["response"]
            assert mock.calls[-1][1] == {"entity_id": sorted(expected_entities), **expected}
        count = len(mock.calls)
        reply = ask(client, headers, "Which lights are on?")
        assert "Jensen lamp is on" in reply["response"]
        for text in ("Turn off all kitchen lights.", "Turn off every light except the kitchen and bedroom.",
                     "Make the lights run a command."):
            ask(client, headers, text)
        assert len(mock.calls) == count
        persisted = client.get("/v1/ai/state", headers=headers).json()["history"]
        assert persisted[3]["lighting"]["targets"] == ["light.counter", "light.kitchen"]
        dashboard = client.get("/v1/home", headers=headers).json()
        assert dashboard["areas"][0]["name"] == "Jensen’s Bedroom"
        assert client.get("/v1/home/lights/light.denied", headers=headers).status_code == 404
        bad = command("on").model_dump(mode="json")
        bad["entities"] = ["switch.unapproved"]
        assert client.post("/v1/home/control", headers=headers, json=bad).status_code == 422


def test_cloud_mode_simple_room_command_stays_local_and_preserves_clarification(tmp_path):
    mock = MockHome()
    mock.lights["light.counter"]["state"]["attributes"]["friendly_name"] = "Living room"
    config = AIConfig(db=tmp_path / "db", cloud_enabled=True, openai_key="mock-key", openai_model="mock",
                      mode="CLOUD_PREFERRED")
    router = Router(config, Planner(), Planner("openai"))
    with TestClient(create_app(Config(api_key="test-core-token"), router=router, lighting=mock.service())) as client:
        headers = register(client)
        prefs = client.get("/v1/ai/state", headers=headers).json()["preferences"]
        prefs["cloud_allowed"] = True
        assert client.post("/v1/ai/preferences", json=prefs, headers=headers).status_code == 200
        ambiguous = ask(client, headers, "Turn on the living room.", True)
        assert ambiguous["provider"] == "local_tool" and "Did you mean" in ambiguous["response"]
        assert not mock.calls
        reply = ask(client, headers, "Den.")
        assert "confirmed" in reply["response"] and mock.calls[-1][1]["entity_id"] == ["light.living"]


def test_pre_response_state_event_confirms_without_second_bulk_poll(monkeypatch):
    async def scenario():
        mock = MockHome()
        service = mock.service()
        dispatch = service.client.set_light

        async def update_before_response(power, entities, options):
            await dispatch(power, entities, options)
            observed = mock.lights[entities[0]]["state"]
            service.event({"event": {"event_type": "state_changed",
                                     "data": {"entity_id": entities[0], "new_state": observed}}})
            mock.fail["/api/states"] = "timeout"
            mock.fail["/api/states/" + entities[0]] = "timeout"

        monkeypatch.setattr(service.client, "set_light", update_before_response)
        result = await service.control("terminal", command("on"))
        assert result.status == "confirmed" and result.results[0].state.state == "on"
        assert len(mock.calls) == 1
        await service.close()

    asyncio.run(scenario())


def test_confirmation_uses_targeted_read_without_event_or_bulk_refresh(monkeypatch):
    async def scenario():
        mock = MockHome()
        service = mock.service()
        dispatch = service.client.set_light

        async def update_without_event(power, entities, options):
            await dispatch(power, entities, options)
            mock.fail["/api/states"] = "timeout"

        monkeypatch.setattr(service.client, "set_light", update_without_event)
        result = await service.control("terminal", command("on"))
        assert result.status == "confirmed" and result.results[0].state.state == "on"
        del mock.fail["/api/states"]
        already = await service.control("terminal", command("on"))
        assert already.status == "confirmed"
        assert len(mock.calls) == 2
        await service.close()

    asyncio.run(scenario())


def test_late_bridge_state_confirms_without_resending_command(monkeypatch):
    async def scenario():
        mock = MockHome()
        mock.ignore.add("light.kitchen")
        service = mock.service(confirmation=0.10)
        dispatch = service.client.set_light
        publisher = None

        async def delayed_report(power, entities, options):
            nonlocal publisher
            await dispatch(power, entities, options)

            async def publish():
                await asyncio.sleep(0.20)
                mock.lights["light.kitchen"]["state"]["state"] = "on"

            publisher = asyncio.create_task(publish())

        monkeypatch.setattr(service.client, "set_light", delayed_report)
        result = await service.control("terminal", command("on"))
        await publisher
        assert result.status == "confirmed"
        assert result.results[0].state.state == "on"
        assert service.raw["light.kitchen"]["state"] == "on"
        assert len(mock.calls) == 1
        await service.close()

    asyncio.run(scenario())


def test_late_dashboard_confirmation_is_terminal_scoped_and_superseded():
    async def scenario():
        mock = MockHome()
        mock.ignore.add("light.kitchen")
        service = mock.service()
        requested = command("on")
        assert (await service.control("atlas", requested)).status == "unconfirmed"
        mock.lights["light.kitchen"]["state"]["state"] = "on"
        await service.refresh(age=0, require_registry=False)
        dashboard = await service.dashboard()
        assert service.reconcile_confirmation("atlas", dashboard) == str(requested.request_id)
        assert service.reconcile_confirmation("sovereign", dashboard) is None
        mock.ignore.clear()
        await service.control("sovereign", command("off"))
        assert service.reconcile_confirmation("atlas", await service.dashboard()) is None
        await service.close()

    asyncio.run(scenario())
