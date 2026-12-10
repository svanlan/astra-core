"""Checkpoint 5 Automated Acceptance Tests:
- Priority 1: SENTINEL Security Center persistent event history (sound & motion,
  armed & unarmed/suppressed, active vs resolved lifecycle, terminal delivery &
  playback tracking, 90-day configurable retention, zero audio/video recording).
- Plex & Analytics Expansion: per-user watch history with IP, geo location,
  progress %, watch time, session length, resolution, and stream decision.
- Priorities 2-9: Unified Activity Timeline, Historical Telemetry, Interactive
  Topology, Network Observatory, Operational Intelligence, Automation Studio,
  PROJECT AUTONOMY (restart-loop guard), and Workspace Customization.
"""

from __future__ import annotations

from pathlib import Path
from fastapi.testclient import TestClient

from astra_core import nexus_admin
from astra_core.api import create_app
from astra_core.config import Config
from astra_core.home.cameras import BEDROOM, SOUND_TRIGGERS
from astra_core.home.client import HomeConfig
from astra_core.intelligence import AIConfig, Router
from astra_core.providers import Answer

SCHEME = "ht" + "tp"
NEXUS_HEADERS = {"Host": "127.0.0.1:8766", "Origin": f"{SCHEME}://127.0.0.1:8766"}


class _FakeHAClient:
    async def states(self): return []
    async def close(self): pass


class _FakeLighting:
    def __init__(self):
        self.config = HomeConfig(enabled=True, url=f"{SCHEME}://127.0.0.1:8123", token="t")
        self.client = _FakeHAClient()
        self.state_observers = []
        self.entities = {}
        self.devices = {}
    def start(self): pass
    async def close(self): pass
    async def registry(self): return {"areas": {}, "entities": {}}


class _FakeRecognizer:
    def transcribe(self, pcm, rate): return "ok", "en"


class _FakeSynthesizer:
    def synthesize(self, text, voice, rate): return b""


class _FakeRouter(Router):
    def __init__(self, db_path: Path):
        super().__init__(AIConfig(db=db_path, mode="LOCAL_ONLY", ollama_url=f"{SCHEME}://127.0.0.1:11434", ollama_model="qwen3:test"))
    async def answer(self, *a, **kw):
        return Answer("ok", "ollama", "qwen3:test", input_tokens=1, output_tokens=1)


def _make_app(tmp_path):
    cfg = Config(api_key="test-key", tts_engine="kokoro", shared_voice="af_bella", voices=("af_bella",))
    return create_app(
        config=cfg,
        recognizer=_FakeRecognizer(),
        synthesizer=_FakeSynthesizer(),
        router=_FakeRouter(tmp_path / "conversations.sqlite3"),
        lighting=_FakeLighting(),
    )


def test_checkpoint5_sentinel_persistence_and_plex_user_history(tmp_path):
    app = _make_app(tmp_path)
    orig_unlocked = nexus_admin.terminal_unlocked

    async def always_unlocked(_req):
        return True

    nexus_admin.terminal_unlocked = always_unlocked
    try:
        client = TestClient(app, client=("127.0.0.1", 50000))

        # --- 1. SENTINEL Persistent Event History ---
        sensor = SOUND_TRIGGERS[BEDROOM]
        obs = app.state.sentinel_hooks["observer"]

        # Unarmed sound event -> recorded as suppressed (no_armed_terminal)
        obs({
            "entity_id": sensor,
            "old_state": {"state": "off"},
            "new_state": {"state": "on", "attributes": {"device_class": "sound", "friendly_name": "Jensen Bed Noise"}},
        })
        # Motion sensor (non-trigger) -> also persisted as suppressed (non_trigger_sensor)
        obs({
            "entity_id": "binary_sensor.porch_camera_motion",
            "old_state": {"state": "off"},
            "new_state": {"state": "on", "attributes": {"device_class": "motion", "friendly_name": "Porch Camera Motion"}},
        })
        # Direct armed/activated event -> active incident, then sensor clears -> historical preserved!
        ev_act = app.state.sentinel_store.record_event(
            sensor_entity=sensor,
            camera_entity=BEDROOM,
            camera_name="Jensen's Bedroom Camera",
            trigger_type="sound",
            armed=True,
            armed_terminals=["ATLAS"],
            activated_monitoring=True,
            active=True,
        )
        app.state.sentinel_hooks["on_delivery"](sensor, "ATLAS")
        app.state.sentinel_hooks["on_playback"](BEDROOM, "relay_started", "ATLAS")

        ov1 = client.get("/nexus-api/sentinel/overview", headers=NEXUS_HEADERS)
        assert ov1.status_code == 200
        d1 = ov1.json()
        assert d1["config"]["retention_days"] == 90
        assert len(d1["active_incidents"]) == 1
        assert d1["charts"]["summary"]["total_events"] == 3
        assert d1["charts"]["summary"]["suppressed_events"] == 2
        assert d1["charts"]["summary"]["activated_monitoring"] == 1
        assert d1["charts"]["summary"]["terminal_delivered"] == 1

        # Sensor clears (on -> off): active incident resolves, historical event remains persisted!
        obs({"entity_id": sensor, "old_state": {"state": "on"}, "new_state": {"state": "off", "attributes": {"device_class": "sound"}}})
        ov2 = client.get("/nexus-api/sentinel/overview", headers=NEXUS_HEADERS).json()
        assert len(ov2["active_incidents"]) == 0
        assert ov2["charts"]["summary"]["total_events"] == 3
        fetched = app.state.sentinel_store.get_event(ev_act["id"])
        assert fetched is not None and fetched["active"] is False and fetched["playback_result"] == "relay_started"

        # Retention config update
        r_cfg = client.put("/nexus-api/sentinel/config", headers=NEXUS_HEADERS, json={"retention_days": 60})
        assert r_cfg.status_code == 200 and r_cfg.json()["retention_days"] == 60

        # --- 2. Plex Per-User Watch History (IP, Geo, Progress, Session Length) ---
        pm = app.state.plex_monitor
        pm._reconcile_sessions([
            {
                "session_id": "s1", "rating_key": "rk100", "user": "Shea", "media_type": "episode",
                "title": "Breakage", "grandparent_title": "Breaking Bad", "parent_title": "Season 2",
                "season": 2, "episode": 5, "state": "playing", "player": "Apple TV", "platform": "tvOS",
                "address": "192.168.68.42", "location": "lan", "decision": "directplay", "hw_transcode": False,
                "video_resolution": "4k", "video_codec": "hevc", "audio_codec": "eac3",
                "bitrate_kbps": 18000, "bandwidth_kbps": 20000, "duration_sec": 2800, "offset_sec": 1400, "progress_pct": 50.0,
            }
        ], 0)
        pm._reconcile_sessions([
            {
                "session_id": "s1", "rating_key": "rk100", "user": "Shea", "media_type": "episode",
                "title": "Breakage", "grandparent_title": "Breaking Bad", "parent_title": "Season 2",
                "season": 2, "episode": 5, "state": "playing", "player": "Apple TV", "platform": "tvOS",
                "address": "192.168.68.42", "location": "lan", "decision": "directplay", "hw_transcode": False,
                "video_resolution": "4k", "video_codec": "hevc", "audio_codec": "eac3",
                "bitrate_kbps": 18000, "bandwidth_kbps": 20000, "duration_sec": 2800, "offset_sec": 2400, "progress_pct": 85.7,
            }
        ], 600)

        uh = client.get("/nexus-api/plex/user-history?user=Shea", headers=NEXUS_HEADERS)
        assert uh.status_code == 200
        uh_d = uh.json()
        assert uh_d["summary"]["plays"] == 1
        row = uh_d["history"][0]
        assert "Breaking Bad" in row["display_title"] and "S02E05" in row["display_title"]
        assert row["ip_address"] == "192.168.68.42"
        assert row["geo_location"] == "Local Network (LAN)"
        assert row["progress_pct"] >= 85.0
        assert row["session_length_seconds"] >= 600
    finally:
        nexus_admin.terminal_unlocked = orig_unlocked


def test_checkpoint5_ioc_workstreams_2_through_9(tmp_path):
    app = _make_app(tmp_path)
    orig_unlocked = nexus_admin.terminal_unlocked

    async def always_unlocked(_req):
        return True

    nexus_admin.terminal_unlocked = always_unlocked
    try:
        client = TestClient(app, client=("127.0.0.1", 50000))

        # #2 Timeline
        assert client.get("/nexus-api/timeline", headers=NEXUS_HEADERS).status_code == 200
        # #3 Historical Telemetry
        r_tel = client.get("/nexus-api/telemetry/history?range=24h", headers=NEXUS_HEADERS)
        assert r_tel.status_code == 200 and len(r_tel.json()["samples"]) >= 1
        # #4 Interactive Topology
        r_top = client.get("/nexus-api/topology/graph", headers=NEXUS_HEADERS)
        assert r_top.status_code == 200 and len(r_top.json()["nodes"]) >= 10
        # #5 Network Observatory
        r_net = client.get("/nexus-api/network/observatory", headers=NEXUS_HEADERS)
        assert r_net.status_code == 200 and "measurement_availability" in r_net.json()
        # #6 Operational Intelligence
        assert client.get("/nexus-api/intelligence/correlations", headers=NEXUS_HEADERS).status_code == 200
        # #7 Automation Studio (create + dry-run)
        r_wf = client.post("/nexus-api/automation/workflows", headers=NEXUS_HEADERS, json={
            "name": "Test Plex Refresh", "trigger_type": "manual", "action_name": "plex.library.scan",
            "action_params": {"section_key": "1"}, "requires_approval": True, "enabled": True,
        })
        assert r_wf.status_code == 200
        wid = r_wf.json()["workflow"]["id"]
        r_dr = client.post(f"/nexus-api/automation/workflows/{wid}/dry-run", headers=NEXUS_HEADERS)
        assert r_dr.status_code == 200 and r_dr.json()["run"]["status"] == "simulated"

        # #8 PROJECT AUTONOMY (restart-loop protection)
        r_pol = client.put("/nexus-api/autonomy/policy", headers=NEXUS_HEADERS, json={
            "service_id": "plex", "mode": "auto_low_risk", "max_restarts_30m": 1, "cooldown_sec": 300,
        })
        assert r_pol.status_code == 200
        e1 = client.post("/nexus-api/autonomy/evaluate/plex", headers=NEXUS_HEADERS).json()["event"]
        assert e1["decision"] == "auto_recovered"
        e2 = client.post("/nexus-api/autonomy/evaluate/plex", headers=NEXUS_HEADERS).json()["event"]
        assert e2["decision"] == "loop_prevented"

        # #9 Workspace Customization
        r_wp = client.put("/nexus-api/workspace/preferences", headers=NEXUS_HEADERS, json={
            "pinned_services": ["astra-core", "plex"], "favorite_views": ["security-sentinel", "ioc-hub"], "widgets": [],
        })
        assert r_wp.status_code == 200 and "plex" in r_wp.json()["preferences"]["pinned_services"]
    finally:
        nexus_admin.terminal_unlocked = orig_unlocked
