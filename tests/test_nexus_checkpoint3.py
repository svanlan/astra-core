"""Automated tests for PROJECT NEXUS Checkpoint 3:
Host/Docker/Storage/Network Ops, Ollama Controls, Updates & Maintenance,
Allowlisted Config Viewer, Terminal Settings/Commands, and Update vs Degraded classification.
"""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from astra_core.api import create_app
from astra_core.config import Config
from tests.test_nexus_m1_m2 import FakeLighting, FakeRecognizer, FakeRouter, FakeSynthesizer, NEXUS_HEADERS
from tests.test_nexus_navigation_smoke import _extract_nav_items, _extract_registered_views


def test_checkpoint3_navigation_21_destinations():
    items = _extract_nav_items()
    ids = [i[0] for i in items]
    assert len(ids) == len(set(ids)), "Duplicate nav route IDs"
    assert len(ids) >= 21, f"Expected >=21 nav destinations, got {len(ids)}"
    reg = _extract_registered_views()
    missing = [rid for rid in ids if rid not in reg]
    assert not missing, f"Missing view handlers: {missing}"
    assert "infra-ops" in ids and "updates-center" in ids


def test_checkpoint3_endpoints_and_security(tmp_path):
    cfg = Config(api_key="test-key", tts_engine="kokoro", shared_voice="af_bella", voices=("af_bella",))
    app = create_app(
        config=cfg,
        recognizer=FakeRecognizer(),
        synthesizer=FakeSynthesizer(),
        router=FakeRouter(tmp_path / "conversations.sqlite3"),
        lighting=FakeLighting(),
    )
    client = TestClient(app, client=("127.0.0.1", 50000))

    # 1. Static asset nexus_infra.js served
    assert client.get("/nexus/nexus_infra.js", headers=NEXUS_HEADERS).status_code == 200

    # 2. Host/Docker/Storage/Network Ops endpoint
    ho = client.get("/nexus-api/infra/host-ops", headers=NEXUS_HEADERS)
    assert ho.status_code == 200
    data = ho.json()
    assert data["core"]["host"] == "ASTRA-CORE"
    assert data["docker"]["socket_exposed"] is False
    assert "network_topology" in data

    # 3. Allowlisted Config Viewer rejects traversal / unknown IDs
    cfgs = client.get("/nexus-api/config/list", headers=NEXUS_HEADERS)
    assert cfgs.status_code == 200 and len(cfgs.json()["configs"]) >= 4
    bad = client.get("/nexus-api/config/read/..%2F..%2Fetc%2Fshadow", headers=NEXUS_HEADERS)
    assert bad.status_code == 404

    # 4. Updates & Maintenance Center
    upd = client.get("/nexus-api/updates", headers=NEXUS_HEADERS)
    assert upd.status_code == 200
    assert "items" in upd.json()

    # 5. Terminal Settings & Command Queue
    tm = client.get("/nexus-api/terminals/manage", headers=NEXUS_HEADERS)
    assert tm.status_code == 200
    assert "fleet" in tm.json() and "recent_commands" in tm.json()

    # 6. Bounded Network Diagnostics (DNS localhost) via M1 ActionRegistry
    nd = client.post(
        "/nexus-api/actions/execute",
        headers=NEXUS_HEADERS,
        json={"action": "network.diagnose", "target": "localhost", "params": {"kind": "dns", "target": "localhost"}},
    )
    assert nd.status_code == 200
    assert nd.json()["ok"] is True and nd.json()["verified"] is True
