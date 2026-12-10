"""Automated tests for PROJECT NEXUS Unified Ecosystem Administration Platform (Phases A–D):
Universal Capability Registry, Service Detail, Command Center, Plex Analytics & Remote Access,
Full Home Assistant Entity Explorer, Secret-Redacted Log Explorer, and Global Search.
"""

from __future__ import annotations

import json
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from astra_core.api import create_app
from astra_core.config import Config
from astra_core.nexus_logs import redact_line
from astra_core.nexus_plex import PlexMonitor
from tests.test_nexus_m1_m2 import FakeLighting, FakeRecognizer, FakeRouter, FakeSynthesizer, NEXUS_HEADERS, SCHEME


def test_secret_redaction_in_log_explorer():
    raw = "GET /status?X-Plex-Token=abc123secret Authorization: Bearer supersecrettok api_key=mykey99 eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozjgNryP4J3jVmNHl0w5N_XgL0n3I9PlFUP0THsR8U"
    red = redact_line(raw)
    assert "abc123secret" not in red
    assert "supersecrettok" not in red
    assert "mykey99" not in red
    assert "dozjgNryP4J3jVmNHl0w5N_XgL0n3I9PlFUP0THsR8U" not in red
    assert "[REDACTED]" in red
    assert "[REDACTED_JWT]" in red


def test_plex_monitor_sessions_history_dedupe_and_remote_access(tmp_path, monkeypatch):
    monkeypatch.setenv("ASTRA_PLEX_URL", f"{SCHEME}://127.0.0.1:32400")
    monkeypatch.setenv("ASTRA_PLEX_TOKEN", "fake-plex-token")

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/status/sessions":
            return httpx.Response(200, json={
                "MediaContainer": {
                    "Metadata": [{
                        "sessionKey": "12",
                        "ratingKey": "9901",
                        "type": "episode",
                        "title": "Pilot",
                        "grandparentTitle": "Severance",
                        "parentTitle": "Season 1",
                        "duration": 3000000,
                        "viewOffset": 1500000,
                        "User": {"title": "Shea"},
                        "Player": {"state": "playing", "title": "Apple TV", "platform": "tvOS", "local": True},
                        "Session": {"id": "sess-abc", "location": "lan", "bandwidth": 8500},
                        "Media": [{"videoResolution": "1080", "videoCodec": "hevc", "audioCodec": "aac", "bitrate": 8000, "Part": [{"decision": "directplay"}]}],
                    }]
                }
            })
        if request.url.path == "/":
            return httpx.Response(200, json={"MediaContainer": {"version": "1.43.6"}})
        if request.url.path == "/myplex/account":
            return httpx.Response(200, json={"MyPlex": {"mappingState": "mapped", "publicAddress": "203.0.113.5", "publicPort": "32400"}})
        if request.url.path == "/:/prefs":
            return httpx.Response(200, json={"MediaContainer": {"Setting": [{"id": "ManualPortMappingMode", "value": True}, {"id": "ManualPortMappingPort", "value": 32400}]}})
        if request.url.path == "/library/sections":
            return httpx.Response(200, json={"MediaContainer": {"Directory": [{"key": "1", "title": "Movies", "type": "movie", "Location": [{"path": "/mnt/media/movies"}]}]}})
        if request.url.path == "/library/sections/1/all":
            return httpx.Response(200, json={"MediaContainer": {"totalSize": 420}})
        if request.url.path == "/library/sections/1/refresh":
            return httpx.Response(200, text="ok")
        return httpx.Response(404)

    import asyncio
    mon = PlexMonitor(tmp_path / "plex-history.sqlite3", transport=httpx.MockTransport(handler))
    live1 = asyncio.run(mon.fetch_live_sessions())
    assert live1["status"] == "connected"
    assert live1["session_count"] == 1
    assert live1["sessions"][0]["user"] == "Shea"
    assert live1["sessions"][0]["decision"] == "directplay"

    # Poll again — must deduplicate into 1 history row, not 2
    asyncio.run(mon.fetch_live_sessions())
    ana = mon.analytics("30d")
    assert ana["total_recorded_sessions"] == 1
    assert ana["users"][0]["user"] == "Shea"

    rem = asyncio.run(mon.remote_access_diagnostics())
    assert rem["remote_access_status"] == "accessible"
    assert rem["public_port"] == "32400"

    libs = asyncio.run(mon.libraries())
    assert libs["libraries"][0]["count"] == 420
    scan = asyncio.run(mon.scan_library("1"))
    assert scan["verified"] is True


def test_unified_platform_routes(tmp_path):
    cfg = Config(api_key="test-key", tts_engine="kokoro", shared_voice="af_bella", voices=("af_bella",))
    app = create_app(
        config=cfg,
        recognizer=FakeRecognizer(),
        synthesizer=FakeSynthesizer(),
        router=FakeRouter(tmp_path / "conversations.sqlite3"),
        lighting=FakeLighting(),
    )
    client = TestClient(app, client=("127.0.0.1", 50000))

    # 1. Static asset nexus_platform.js served
    assert client.get("/nexus/nexus_platform.js", headers=NEXUS_HEADERS).status_code == 200

    # 2. Universal Capability Registry
    reg = client.get("/nexus-api/registry", headers=NEXUS_HEADERS)
    assert reg.status_code == 200
    assert reg.json()["count"] >= 18

    # 3. Universal Service Detail with dependency graph (Sonarr -> Prowlarr, qBittorrent, AdGuard)
    det = client.get("/nexus-api/service/sonarr", headers=NEXUS_HEADERS)
    assert det.status_code == 200
    dep_ids = {d["id"] for d in det.json()["dependencies"]}
    assert {"prowlarr", "qbittorrent", "adguard-dns"}.issubset(dep_ids)

    # 4. Command Center Live Operations
    cc = client.get("/nexus-api/command-center", headers=NEXUS_HEADERS)
    assert cc.status_code == 200
    assert "requires_attention" in cc.json()
    assert "household" in cc.json()
    assert "plex" in cc.json()

    # 5. Full Home Assistant Entity Explorer (includes diagnostic entities when browsing All Entities)
    ha = client.get("/nexus-api/home/entities", headers=NEXUS_HEADERS)
    assert ha.status_code == 200
    eids = {e["entity_id"] for e in ha.json()["entities"]}
    assert "climate.living_room_thermostat" in eids
    assert "switch.router_diagnostic_led_indicator" in eids

    # 6. Log Explorer sources & audit log query
    srcs = client.get("/nexus-api/logs/sources", headers=NEXUS_HEADERS)
    assert srcs.status_code == 200
    assert any(s["id"] == "astra-core" for s in srcs.json()["sources"])
    logs = client.get("/nexus-api/logs?source=nexus-audit", headers=NEXUS_HEADERS)
    assert logs.status_code == 200

    # 7. Global Search (Command Palette ⌘K)
    srch = client.get("/nexus-api/search?q=sonarr", headers=NEXUS_HEADERS)
    assert srch.status_code == 200
    assert any(r["id"] == "sonarr" for r in srch.json()["results"])

    # 8. Reliability static JS served
    assert client.get("/nexus/nexus_reliability.js", headers=NEXUS_HEADERS).status_code == 200


def test_plex_wan_geo_no_lock_restart_continuity_and_history_dedup(tmp_path, monkeypatch):
    import asyncio
    import time as time_mod

    monkeypatch.setenv("ASTRA_PLEX_URL", f"{SCHEME}://127.0.0.1:32400")
    monkeypatch.setenv("ASTRA_PLEX_TOKEN", "fake-plex-token")
    viewed_ts = int(time_mod.time())

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/status/sessions":
            return httpx.Response(200, json={
                "MediaContainer": {
                    "Metadata": [{
                        "sessionKey": "42",
                        "ratingKey": "5555",
                        "type": "movie",
                        "title": "Kiss Kiss Bang Bang",
                        "duration": 6180000,
                        "viewOffset": 1200000,
                        "User": {"title": "jsan71"},
                        "Player": {"state": "playing", "title": "Roku Ultra", "platform": "Roku", "address": "198.51.100.42", "local": False},
                        "Session": {"id": "wan-sess-1", "location": "wan", "bandwidth": 12000},
                        "Media": [{"videoResolution": "1080", "videoCodec": "h264", "audioCodec": "aac", "bitrate": 10000, "Part": [{"decision": "directplay"}]}],
                    }]
                }
            })
        if request.url.path == "/accounts":
            return httpx.Response(200, json={"MediaContainer": {"Account": [{"id": 7, "name": "jsan71"}]}})
        if request.url.path == "/devices":
            return httpx.Response(200, json={"MediaContainer": {"Device": [{"id": 11, "name": "Roku Ultra", "platform": "Roku"}]}})
        if request.url.path == "/status/sessions/history/all":
            return httpx.Response(200, json={
                "MediaContainer": {
                    "Metadata": [
                        {
                            "historyKey": "/library/metadata/5555/history/1",
                            "ratingKey": "5555",
                            "type": "movie",
                            "title": "Kiss Kiss Bang Bang",
                            "accountID": 7,
                            "deviceID": 11,
                            "viewedAt": viewed_ts,
                            "duration": 0,
                        },
                        {
                            "historyKey": "/library/metadata/8888/history/2",
                            "ratingKey": "8888",
                            "type": "movie",
                            "title": "The Nice Guys",
                            "accountID": 7,
                            "deviceID": 11,
                            "viewedAt": viewed_ts - 86400,
                            "duration": 0,
                        },
                    ]
                }
            })
        if request.url.path == "/library/metadata/8888":
            return httpx.Response(200, json={"MediaContainer": {"Metadata": [{"duration": 6960000}]}})
        return httpx.Response(404)

    db_path = tmp_path / "plex-history.sqlite3"
    mon1 = PlexMonitor(db_path, transport=httpx.MockTransport(handler))
    monkeypatch.setattr(mon1, "_resolve_geo", lambda ip, hint="lan": "Springfield, IL, US (Comcast)" if ip == "198.51.100.42" else "Local Network (LAN)")

    # Poll twice so watch_seconds accumulates without SQLite lock
    live1 = asyncio.run(mon1.fetch_live_sessions())
    assert live1["status"] == "connected"
    assert live1["error"] == ""
    mon1._reconcile_sessions(live1["sessions"], 30)

    # Simulate Core restart with a new PlexMonitor instance and a new session_id for the same user/rating_key/player
    mon2 = PlexMonitor(db_path, transport=httpx.MockTransport(handler))
    monkeypatch.setattr(mon2, "_resolve_geo", lambda ip, hint="lan": "Springfield, IL, US (Comcast)")
    restarted_sess = [{**live1["sessions"][0], "session_id": "wan-sess-restarted"}]
    mon2._reconcile_sessions(restarted_sess, 0)
    mon2._reconcile_sessions(restarted_sess, 45)

    uh = mon2.user_history("jsan71")
    assert uh["summary"]["plays"] == 1
    assert uh["history"][0]["watch_seconds"] == 75
    assert uh["history"][0]["geo_location"] == "Springfield, IL, US (Comcast)"

    # Sync native history: 5555 must dedupe against collector row; 8888 must backfill duration_seconds from /library/metadata/8888
    sync_res = asyncio.run(mon2.sync_server_history(limit=50))
    assert sync_res["ok"] is True
    assert sync_res["imported"] == 1
    uh2 = mon2.user_history("jsan71")
    assert uh2["summary"]["plays"] == 2
    by_rk = {r["rating_key"]: r for r in uh2["history"]}
    assert by_rk["5555"]["source"] == "collector"
    assert by_rk["5555"]["completed"] == 1
    assert by_rk["8888"]["duration_seconds"] == 6960
    assert by_rk["8888"]["watch_seconds"] == 0

