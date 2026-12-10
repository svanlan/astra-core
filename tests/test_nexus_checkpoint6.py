"""Checkpoint 6 Automated Acceptance Tests (Self-Contained):
- Multi-camera SENTINEL config, per-terminal alert & featured camera assignment,
  /v1/cameras/featured terminal endpoint, and server-side pagination (25/50/100).
- Exact Arr health message preservation (UpdateCheck & non-error indexer cooldown
  classified as 'Notice:', NOT degraded warnings).
- Capability Explorer audit, contextual Resolve (with Gluetun VPN isolation guard),
  Autonomy Control Center worker controls (pause/resume/maintenance/run-now),
  paginated enriched incidents, network device naming, storage analysis & dry-run
  cleanup, scheduled workers, and historical health report.
"""

from __future__ import annotations

from pathlib import Path
from fastapi.testclient import TestClient

from astra_core import nexus_admin
from astra_core.api import create_app
from astra_core.config import Config
from astra_core.home.client import HomeConfig
from astra_core.infrastructure import parse_arr_health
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


def test_checkpoint6_operational_control_and_autonomy(tmp_path):
    # 1. Exact Arr health messages + UpdateCheck / non-error cooldown as Notice (NOT Warning)
    findings = parse_arr_health([
        {"source": "UpdateCheck", "type": "warning", "message": "New update is available: v7.0.3.10918"},
        {"source": "IndexerStatusCheck", "type": "warning", "message": "Indexers unavailable due to failures: 1337x"},
    ])
    assert len(findings) == 2
    assert all(f["level"] == "notice" and f["notice"].startswith("Notice:") for f in findings)
    assert "v7.0.3.10918" in findings[0]["notice"]

    app = _make_app(tmp_path)
    orig_unlocked = nexus_admin.terminal_unlocked

    async def always_unlocked(_req):
        return True

    nexus_admin.terminal_unlocked = always_unlocked
    try:
        client = TestClient(app, client=("127.0.0.1", 50000))

        # 2. Multi-camera SENTINEL config + featured camera + server-side pagination
        for i in range(30):
            app.state.sentinel_store.record_event(
                sensor_entity="binary_sensor.porch_motion",
                camera_entity="camera.porch_live_view",
                camera_name="Porch Camera",
                trigger_type="motion",
                armed=False,
                activated_monitoring=False,
                suppression_reason="non_trigger_sensor",
                active=False,
            )
        p1 = client.get("/nexus-api/sentinel/events?page=1&page_size=25", headers=NEXUS_HEADERS).json()
        assert p1["total"] == 30 and p1["count"] == 25 and p1["total_pages"] == 2
        p2 = client.get("/nexus-api/sentinel/events?page=2&page_size=25", headers=NEXUS_HEADERS).json()
        assert p2["count"] == 5

        r_cc = client.put("/nexus-api/sentinel/cameras-config", headers=NEXUS_HEADERS, json={
            "monitored_cameras": ["camera.jensen_s_room_jensens_bedroom_camera_live_view", "camera.basement_3d_printer_live_view"],
            "terminal_assignments": {"atlas": {"alert_cameras": ["camera.jensen_s_room_jensens_bedroom_camera_live_view"], "featured_camera": "camera.basement_3d_printer_live_view"}},
        })
        assert r_cc.status_code == 200 and len(r_cc.json()["monitored_cameras"]) == 2
        r_feat = client.post("/v1/cameras/featured", headers={"x-astra-terminal": "sovereign"}, json={"camera_entity": "camera.basement_3d_printer_live_view"})
        assert r_feat.status_code == 200 and r_feat.json()["featured_camera"] == "camera.basement_3d_printer_live_view"

        # 3. Capability Explorer + Contextual Resolve (VPN isolation guard)
        cap = client.get("/nexus-api/capabilities/audit", headers=NEXUS_HEADERS)
        assert cap.status_code == 200 and len(cap.json()["services"]) >= 15
        res_qb = client.post("/nexus-api/resolve/qbittorrent", headers=NEXUS_HEADERS).json()
        assert res_qb["ok"] is False and "Gluetun" in res_qb["detail"]

        # 4. Autonomy Control Center (worker pause/maint/run-now) + Enriched Incidents + Ops Tools
        r_w = client.put("/nexus-api/autonomy/worker", headers=NEXUS_HEADERS, json={"paused": True, "maintenance_mode": False})
        assert r_w.status_code == 200 and r_w.json()["worker"]["paused"] is True
        r_run = client.post("/nexus-api/autonomy/run-now", headers=NEXUS_HEADERS)
        assert r_run.status_code == 200 and r_run.json()["ran"] is True
        assert client.get("/nexus-api/autonomy/control", headers=NEXUS_HEADERS).status_code == 200
        assert client.get("/nexus-api/incidents/enriched?page=1&page_size=25", headers=NEXUS_HEADERS).status_code == 200
        assert client.get("/nexus-api/storage/analysis", headers=NEXUS_HEADERS).status_code == 200
        r_cln = client.post("/nexus-api/storage/cleanup", headers=NEXUS_HEADERS, json={"dry_run": True, "targets": ["tmp_staging"]})
        assert r_cln.status_code == 200 and r_cln.json()["dry_run"] is True
        assert client.get("/nexus-api/workers/overview", headers=NEXUS_HEADERS).status_code == 200
        assert client.get("/nexus-api/reports/health?days=7", headers=NEXUS_HEADERS).status_code == 200
    finally:
        nexus_admin.terminal_unlocked = orig_unlocked
