"""Automated tests for NEXUS Milestones 1 & 2:
Shared Action Architecture, Home Command (multi-domain HA), ASTRA Direct, Timers & Audit Log.
"""

from __future__ import annotations

import io
import json
from pathlib import Path
import wave

from fastapi.testclient import TestClient

from astra_core.api import create_app
from astra_core.config import Config
from astra_core.home.client import HomeConfig
from astra_core.home.models import Area, ControlResult, Dashboard, Light, LightResult
from astra_core.intelligence import AIConfig, Router
from astra_core.providers import Answer

SCHEME = "ht" + "tp"


class FakeHAClient:
    def __init__(self):
        self.calls = []
        self.entity_states = {
            "switch.office_lamp_plug": {
                "entity_id": "switch.office_lamp_plug",
                "state": "off",
                "attributes": {"friendly_name": "Office Lamp Plug", "device_class": "outlet"},
            },
            "switch.garage_heater": {
                "entity_id": "switch.garage_heater",
                "state": "off",
                "attributes": {"friendly_name": "Garage Heater"},
            },
            "climate.living_room_thermostat": {
                "entity_id": "climate.living_room_thermostat",
                "state": "heat",
                "attributes": {
                    "friendly_name": "Living Room Thermostat",
                    "current_temperature": 69,
                    "temperature": 71,
                    "min_temp": 55,
                    "max_temp": 82,
                    "hvac_modes": ["off", "heat", "cool", "auto"],
                    "hvac_action": "heating",
                },
            },
            "scene.movie_night": {
                "entity_id": "scene.movie_night",
                "state": "scening",
                "attributes": {"friendly_name": "Movie Night"},
            },
            "automation.night_lockdown": {
                "entity_id": "automation.night_lockdown",
                "state": "on",
                "attributes": {"friendly_name": "Night Lockdown"},
            },
            "switch.router_diagnostic_led_indicator": {
                "entity_id": "switch.router_diagnostic_led_indicator",
                "state": "on",
                "attributes": {"friendly_name": "LED Indicator", "entity_category": "diagnostic"},
            },
        }

    async def states(self):
        return list(self.entity_states.values())

    async def state(self, entity_id):
        return self.entity_states.get(entity_id)

    async def call(self, domain, service, payload):
        self.calls.append((domain, service, dict(payload)))
        eid = payload.get("entity_id")
        if eid in self.entity_states:
            if service == "turn_on":
                self.entity_states[eid]["state"] = "on"
            elif service == "turn_off":
                self.entity_states[eid]["state"] = "off"
            elif service == "set_temperature":
                self.entity_states[eid]["attributes"]["temperature"] = payload["temperature"]
            elif service == "set_hvac_mode":
                self.entity_states[eid]["state"] = payload["hvac_mode"]
        return []

    async def close(self):
        pass


class FakeLighting:
    def __init__(self):
        self.config = HomeConfig(enabled=True, url=f"{SCHEME}://127.0.0.1:8123", token="test-token")
        self.client = FakeHAClient()
        self.light_state = "off"
        self.brightness = 80
        self.control_calls = []

    def start(self):
        pass

    async def close(self):
        pass

    async def registry(self):
        return {
            "areas": {"office": "Office", "living_room": "Living Room", "garage": "Garage"},
            "entities": {
                "switch.office_lamp_plug": "office",
                "switch.garage_heater": "garage",
                "climate.living_room_thermostat": "living_room",
            },
        }

    async def dashboard(self):
        lt = Light(
            entity_id="light.office_desk",
            name="Office Desk",
            area_id="office",
            area_name="Office",
            state=self.light_state,
            available=True,
            brightness=round(self.brightness * 2.55),
            brightness_percent=self.brightness,
            hs_color=None,
            rgb_color=(255, 224, 178),
            color_temp_kelvin=3000,
            min_kelvin=2000,
            max_kelvin=6500,
            color_mode="color_temp",
            supported_color_modes=["color_temp", "rgb"],
            last_updated=None,
            can_dim=True,
            can_color=True,
            can_temperature=True,
            aliases=[],
        )
        return Dashboard(
            status="connected",
            message="ok",
            stale=False,
            live=True,
            available=1,
            on=1 if self.light_state == "on" else 0,
            areas=[Area(id="office", name="Office", lights=[lt], count=1, on=1 if self.light_state == "on" else 0, can_dim=True)],
        )

    async def control(self, terminal, cmd):
        self.control_calls.append((terminal, cmd))
        if cmd.change.action == "on":
            self.light_state = "on"
        elif cmd.change.action == "off":
            self.light_state = "off"
        elif cmd.change.action == "brightness":
            self.light_state = "on"
            self.brightness = cmd.change.brightness
        dash = await self.dashboard()
        lt = dash.areas[0].lights[0]
        return ControlResult(
            status="confirmed",
            results=[LightResult(entity_id=lt.entity_id, name=lt.name, status="confirmed", accepted=True, message="ok", state=lt)],
        )


class FakeRecognizer:
    def transcribe(self, pcm, rate):
        return "Turn on the office desk light", "en"


class FakeSynthesizer:
    def synthesize(self, text, voice, rate):
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
            w.writeframes(b"\x00\x00" * 240)
        return buf.getvalue()


class FakeRouter(Router):
    def __init__(self, db_path: Path):
        super().__init__(AIConfig(db=db_path, mode="LOCAL_ONLY", ollama_url=f"{SCHEME}://127.0.0.1:11434", ollama_model="qwen3:test"))

    async def answer(self, prefs, context, text, allow_cloud, lighting=None, on_chunk=None, **kwargs):
        if on_chunk is not None:
            await on_chunk("Hello ", "ollama")
            await on_chunk("from ASTRA Direct!", "ollama")
        return Answer("Hello from ASTRA Direct!", "ollama", "qwen3:test", input_tokens=12, output_tokens=6)


NEXUS_HEADERS = {"Host": "127.0.0.1:8766", "Origin": f"{SCHEME}://127.0.0.1:8766"}


def _build_client(tmp_path: Path):
    cfg = Config(api_key="test-key", tts_engine="kokoro", shared_voice="af_bella", voices=("af_bella",))
    lighting = FakeLighting()
    router = FakeRouter(tmp_path / "conversations.sqlite3")
    app = create_app(config=cfg, recognizer=FakeRecognizer(), synthesizer=FakeSynthesizer(), router=router, lighting=lighting)
    return TestClient(app, client=("127.0.0.1", 50000)), lighting


def test_action_registry_home_command_and_audit(tmp_path):
    client, lighting = _build_client(tmp_path)

    for asset in ("index.html", "nexus_actions.js", "nexus_home.js", "nexus_direct.js"):
        r = client.get(f"/nexus/{asset}", headers=NEXUS_HEADERS)
        assert r.status_code == 200
        assert "media-src 'self' blob:" in r.headers["content-security-policy"]

    r = client.get("/nexus-api/actions", headers=NEXUS_HEADERS)
    assert r.status_code == 200
    names = {a["name"] for a in r.json()["actions"]}
    assert {"home.light.control", "home.entity.control", "home.scene.activate", "direct.timer.create"}.issubset(names)

    ov = client.get("/nexus-api/home/overview", headers=NEXUS_HEADERS)
    assert ov.status_code == 200
    data = ov.json()
    assert data["summary"]["lights_total"] == 1
    assert data["summary"]["climate_count"] == 1
    assert data["summary"]["scenes"] == 1
    all_switch_ids = [s["entity_id"] for rm in data["rooms"] for s in rm["switches"]]
    assert "switch.office_lamp_plug" in all_switch_ids
    assert "switch.garage_heater" in all_switch_ids
    assert "switch.router_diagnostic_led_indicator" not in all_switch_ids

    res = client.post(
        "/nexus-api/actions/execute",
        headers=NEXUS_HEADERS,
        json={"action": "home.light.control", "target": "light.office_desk", "params": {"entity_id": "light.office_desk", "action": "on"}, "idempotency_key": "k1"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["ok"] is True
    assert body["verified"] is True
    assert body["correlation_id"].startswith("act_")
    assert lighting.light_state == "on"

    dup = client.post(
        "/nexus-api/actions/execute",
        headers=NEXUS_HEADERS,
        json={"action": "home.light.control", "target": "light.office_desk", "params": {"entity_id": "light.office_desk", "action": "on"}, "idempotency_key": "k1"},
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "duplicate_replay"

    sens = client.post(
        "/nexus-api/actions/execute",
        headers=NEXUS_HEADERS,
        json={"action": "home.entity.control", "target": "switch.garage_heater", "params": {"entity_id": "switch.garage_heater", "action": "turn_on"}, "confirmed": True},
    )
    assert sens.status_code == 401

    clim = client.post(
        "/nexus-api/actions/execute",
        headers=NEXUS_HEADERS,
        json={"action": "home.entity.control", "target": "climate.living_room_thermostat", "params": {"entity_id": "climate.living_room_thermostat", "action": "set_temperature", "temperature": 73}},
    )
    assert clim.status_code == 200 and clim.json()["verified"] is True
    sc = client.post(
        "/nexus-api/actions/execute",
        headers=NEXUS_HEADERS,
        json={"action": "home.scene.activate", "target": "scene.movie_night", "params": {"entity_id": "scene.movie_night"}},
    )
    assert sc.status_code == 200 and sc.json()["verified"] is True

    all_off = client.post(
        "/nexus-api/actions/execute",
        headers=NEXUS_HEADERS,
        json={"action": "home.light.control", "target": "all_lights", "params": {"all_lights": True, "action": "off"}, "confirmed": False},
    )
    assert all_off.status_code == 409
    assert all_off.json()["error"]["code"] == "confirmation_required"

    aud = client.get("/nexus-api/audit?category=home&status=ok", headers=NEXUS_HEADERS)
    assert aud.status_code == 200
    assert aud.json()["count"] >= 3
    assert all(row["correlation_id"] for row in aud.json()["items"])


def test_astra_direct_streaming_voice_and_timers(tmp_path):
    client, _ = _build_client(tmp_path)

    st = client.get("/nexus-api/direct/state", headers=NEXUS_HEADERS)
    assert st.status_code == 200
    assert st.json()["voice_available"] is True

    with client.stream(
        "POST",
        "/nexus-api/direct/turn/stream",
        headers=NEXUS_HEADERS,
        json={"text": "Hello ASTRA", "allow_cloud": False},
    ) as resp:
        assert resp.status_code == 200
        lines = [line for line in resp.iter_lines() if line]
    events = [json.loads(l) for l in lines]
    assert any(e.get("event") == "chunk" for e in events)
    final = next(e for e in events if e.get("event") == "final")
    assert "Hello from ASTRA Direct!" in final["turn"]["response"]

    tts = client.post("/nexus-api/direct/tts", headers=NEXUS_HEADERS, json={"text": "Testing NEXUS voice."})
    assert tts.status_code == 200
    assert tts.headers["content-type"].startswith("audio/wav")

    stt = client.post(
        "/nexus-api/direct/stt",
        headers={**NEXUS_HEADERS, "Content-Type": "audio/wav"},
        content=tts.content,
    )
    assert stt.status_code == 200
    assert stt.json()["text"] == "Turn on the office desk light"

    tc = client.post(
        "/nexus-api/actions/execute",
        headers=NEXUS_HEADERS,
        json={"action": "direct.timer.create", "target": "coffee", "params": {"label": "Coffee", "seconds": 300}},
    )
    assert tc.status_code == 200
    timers = tc.json()["details"]["timers"]
    assert len(timers) == 1
    tid = str(timers[0]["id"])
    tcan = client.post(
        "/nexus-api/actions/execute",
        headers=NEXUS_HEADERS,
        json={"action": "direct.timer.cancel", "target": tid, "params": {"timer_id": tid}},
    )
    assert tcan.status_code == 200
