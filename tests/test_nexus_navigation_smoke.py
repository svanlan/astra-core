"""Permanent NEXUS Navigation & Functional Integrity Smoke-Test Suite.

Blocks deployment if ANY registered navigation item has:
- a duplicate route ID
- a missing view implementation
- a misrouted destination (e.g., Media & Transfers -> integrations)
- missing cache-busting query string on static assets
- broken Checkpoint 2 media/security/investigation backend routes
"""

from __future__ import annotations

from pathlib import Path
import re

from fastapi.testclient import TestClient

from astra_core.api import create_app
from astra_core.config import Config
from tests.test_nexus_m1_m2 import FakeLighting, FakeRecognizer, FakeRouter, FakeSynthesizer, NEXUS_HEADERS

WEB_DIR = Path(__file__).resolve().parent.parent / "astra_core" / "nexus_web"


def _extract_nav_items() -> list[tuple[str, str]]:
    js = (WEB_DIR / "nexus.js").read_text(encoding="utf-8")
    m = re.search(r"const NAV_GROUPS\s*=\s*\[([\s\S]*?)\n\s*\];", js)
    assert m, "NAV_GROUPS not found in nexus.js"
    return re.findall(r'\{\s*id:\s*"([^"]+)",\s*label:\s*"([^"]+)"', m.group(1))


def _extract_registered_views() -> set[str]:
    views = {"overview", "infrastructure", "intelligence", "devices"}  # built-in renderers in nexus.js
    for js_file in WEB_DIR.glob("*.js"):
        if js_file.name.startswith("."):
            continue
        txt = js_file.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r'registerView\(\s*"([^"]+)"', txt):
            views.add(m.group(1))
    return views


def test_navigation_registry_integrity():
    items = _extract_nav_items()
    assert len(items) >= 16, f"Expected >= 16 nav items, got {len(items)}"

    ids = [i[0] for i in items]
    labels_by_id = dict(items)

    # 1. Zero duplicate route IDs
    assert len(ids) == len(set(ids)), f"Duplicate route IDs detected: {ids}"

    # 2. Every nav item has a real registered view implementation
    registered = _extract_registered_views()
    missing = [rid for rid in ids if rid not in registered]
    assert not missing, f"Navigation routes missing view implementations: {missing}"

    # 3. Regression guard for the Media & Transfers vs System Integrations defect + Checkpoint 4 views
    assert labels_by_id.get("media-hub") == "Media & Transfers"
    assert labels_by_id.get("integrations") == "System Integrations"
    assert labels_by_id.get("security-sentinel") == "Security & SENTINEL"
    assert labels_by_id.get("knowledge-center") == "Knowledge Center"
    assert labels_by_id.get("ops-automation") == "Ops Automation & Config"


def test_cache_busting_and_checkpoint2_endpoints(tmp_path):
    cfg = Config(api_key="test-key", tts_engine="kokoro", shared_voice="af_bella", voices=("af_bella",))
    app = create_app(
        config=cfg,
        recognizer=FakeRecognizer(),
        synthesizer=FakeSynthesizer(),
        router=FakeRouter(tmp_path / "conversations.sqlite3"),
        lighting=FakeLighting(),
    )
    client = TestClient(app, client=("127.0.0.1", 50000))

    # 1. index.html injects cache-busting ?v= query strings on all JS and CSS assets
    idx = client.get("/nexus", headers=NEXUS_HEADERS)
    assert idx.status_code == 200
    assert re.search(r'/nexus/nexus\.js\?v=\d+', idx.text)
    assert re.search(r'/nexus/nexus_ops\.js\?v=\d+', idx.text)
    assert re.search(r'/nexus/nexus_knowledge\.js\?v=\d+', idx.text)
    assert re.search(r'/nexus/nexus_exec\.js\?v=\d+', idx.text)
    assert re.search(r'/nexus/nexus\.css\?v=\d+', idx.text)

    # 2. Static assets serve cleanly
    for asset in ("nexus_ops.js", "nexus_infra.js", "nexus_knowledge.js", "nexus_exec.js"):
        assert client.get(f"/nexus/{asset}", headers=NEXUS_HEADERS).status_code == 200

    # 3. Security & SENTINEL endpoint works
    sec = client.get("/nexus-api/security/overview", headers=NEXUS_HEADERS)
    assert sec.status_code == 200
    assert "cameras" in sec.json() and "security_devices" in sec.json()

    # 4. Dependency-aware investigation endpoint works
    inv = client.get("/nexus-api/investigate/radarr", headers=NEXUS_HEADERS)
    assert inv.status_code == 200
    assert len(inv.json()["steps"]) >= 1

    # 5. Media ops endpoints return structured payloads without unhandled 500s
    for svc in ("radarr", "sonarr", "prowlarr", "lidarr", "qbittorrent", "maintainerr", "flaresolverr", "music-assistant"):
        r = client.get(f"/nexus-api/media-ops/{svc}", headers=NEXUS_HEADERS)
        assert r.status_code == 200, f"{svc} returned {r.status_code}"
