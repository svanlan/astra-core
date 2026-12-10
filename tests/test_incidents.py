from fastapi.testclient import TestClient

from astra_core import incidents as inc_mod
from astra_core.config import Config
from astra_core.incidents import IncidentStore
from astra_core.infrastructure import timestamp
from astra_core.nexus_admin import AdminStore


def _row(cid, name, status="operational", details=(), obs=None, freshness="current", checked=None, auth="accepted"):
    ts = checked or timestamp()
    return {
        "id": cid,
        "name": name,
        "status": status,
        "checked": ts,
        "auth": auth,
        "details": list(details),
        "last_success": ts if status == "operational" else None,
        "last_failure": ts if status != "operational" else None,
        "freshness": freshness,
        "observations": obs or {},
    }


def test_incident_creation_deduplication_recovery_resolution_and_recurrence(tmp_path):
    store = AdminStore(tmp_path / "nexus.sqlite3", Config())
    ic = IncidentStore(store)

    # 1. Initial failure: FlareSolverr offline + Prowlarr degraded -> two separate correlated incidents
    t1 = "2026-12-03T16:00:00+00:00"
    ic.sync(
        infra_rows=[
            _row("flaresolverr", "FlareSolverr", "offline", ["API connection failed."],
                 {"api": "service_unavailable", "container": {"status": "observed", "checked": 100, "running": False, "health": None}},
                 checked=t1),
            _row("prowlarr", "Prowlarr", "degraded", ["Warning: Indexer cooldown or temporary failure active."],
                 {"api": "available", "health": [
                     {"source_kind": "indexer_status", "category": "indexer_cooldown", "level": "warning",
                      "notice": "Warning: Indexer cooldown or temporary failure active."},
                 ]}, checked=t1),
        ],
        hosts_data=[],
        now=t1,
    )
    listed = ic.list_incidents()
    assert listed["summary"]["open"] == 3  # flaresolverr offline, prowlarr shared_dependency, prowlarr indexer_cooldown
    by_comp_cat = {(i["component_id"], i["category"]): i for i in listed["incidents"]}
    flare_inc = by_comp_cat[("flaresolverr", "service_offline")]
    prowlarr_shared = by_comp_cat[("prowlarr", "shared_dependency_unavailable")]
    assert flare_inc["host"] == "ASTRA-CORE"
    assert flare_inc["state"] == "action_required"
    assert flare_inc["occurrence_count"] == 1
    assert flare_inc["affected_functionality"]
    assert flare_inc["incident_id"] in prowlarr_shared["related_dependency_incidents"]
    assert prowlarr_shared["state"] == "active"

    # 2. Repeated observation deduplicates without creating a second incident or extra opened event
    t2 = "2026-12-03T16:02:00+00:00"
    ic.sync(
        infra_rows=[
            _row("flaresolverr", "FlareSolverr", "offline", ["API connection failed."],
                 {"api": "service_unavailable", "container": {"status": "observed", "checked": 220, "running": False, "health": None}},
                 checked=t2),
        ],
        hosts_data=[],
        now=t2,
    )
    flare_after = ic.get_incident(flare_inc["incident_id"])
    assert flare_after["occurrence_count"] == 2
    assert flare_after["first_detected_at"] == t1
    assert flare_after["last_observed_at"] == t2
    assert len(flare_after["events"]) == 1  # only incident.opened

    # 3. Recovery in progress transitions state -> recovering
    t3 = "2026-12-03T16:04:00+00:00"
    ic.sync(
        infra_rows=[
            _row("flaresolverr", "FlareSolverr", "offline", ["API connection failed."],
                 {"api": "service_unavailable",
                  "container": {"status": "observed", "checked": 340, "running": False, "health": None},
                  "recovery": {"outcome": "restarted", "attempts": 1, "checked": 340}},
                 checked=t3),
        ],
        hosts_data=[],
        now=t3,
    )
    flare_rec = ic.get_incident(flare_inc["incident_id"])
    assert flare_rec["state"] == "recovering"

    # 4. Operational observation resolves all open incidents for FlareSolverr
    t4 = "2026-12-03T16:06:00+00:00"
    ic.sync(
        infra_rows=[
            _row("flaresolverr", "FlareSolverr", "operational", [],
                 {"api": "available", "container": {"status": "observed", "checked": 460, "running": True, "health": None}},
                 checked=t4),
        ],
        hosts_data=[],
        now=t4,
    )
    resolved_flare = ic.get_incident(flare_inc["incident_id"])
    assert resolved_flare["state"] == "resolved"
    assert resolved_flare["resolved_at"] == t4
    assert resolved_flare["events"][-1]["event_type"] == "incident.resolved"
    assert len(ic.list_history()["incidents"]) >= 1

    # 5. Recurrence after resolution opens a brand new incident_id
    t5 = "2026-12-03T16:10:00+00:00"
    ic.sync(
        infra_rows=[
            _row("flaresolverr", "FlareSolverr", "offline", ["API connection failed."],
                 {"api": "service_unavailable", "container": {"status": "observed", "checked": 700, "running": False, "health": None}},
                 checked=t5),
        ],
        hosts_data=[],
        now=t5,
    )
    open_flare = [i for i in ic.list_incidents()["incidents"] if i["component_id"] == "flaresolverr" and i["category"] == "service_offline"]
    assert len(open_flare) == 1
    assert open_flare[0]["incident_id"] != flare_inc["incident_id"]
    assert open_flare[0]["first_detected_at"] == t5


def test_stale_telemetry_watchdog_recovery_and_bounded_retention(tmp_path, monkeypatch):
    store = AdminStore(tmp_path / "nexus.sqlite3", Config())
    ic = IncidentStore(store)
    monkeypatch.setattr(inc_mod, "MAX_RESOLVED_INCIDENTS", 2)
    monkeypatch.setattr(inc_mod, "MAX_INCIDENT_EVENTS", 6)

    # Stale telemetry -> unknown_or_stale, plus watchdog incident in native-grace-period -> recovering
    ic.sync(
        infra_rows=[_row("speech", "Kokoro speech", "unknown", [], {"watchdog": "stale"}, freshness="stale")],
        hosts_data=[{
            "host": "astra-2",
            "stale": False,
            "last_check": 1000,
            "services": [{"service": "nexus-tunnel", "state": "degraded", "checked": 1000, "incident": 1}],
            "incidents": [{"id": 1, "host": "astra-2", "service": "nexus-tunnel", "opened": 900, "updated": 1000,
                           "closed": None, "evidence": {"result": "native-grace-period", "procedure": "nexus",
                                                        "owner": "systemd tunnel", "eligible": True, "authorized": True,
                                                        "consecutive_failures": 2}}],
            "executions": [],
        }],
        now="2026-12-03T16:20:00+00:00",
    )
    items = {(i["component_id"], i["category"]): i for i in ic.list_incidents()["incidents"]}
    assert items[("speech", "stale_or_unknown_telemetry")]["state"] == "unknown_or_stale"
    assert items[("nexus-tunnel", "api_unhealthy")]["state"] == "recovering"

    # Create and resolve 4 cycles to verify bounded retention
    for idx in range(4):
        fail_ts = f"2026-12-03T16:{30 + idx * 2:02d}:00+00:00"
        ok_ts = f"2026-12-03T16:{31 + idx * 2:02d}:00+00:00"
        ic.sync(infra_rows=[_row("plex", "Plex", "offline", ["Connection refused"], checked=fail_ts)], hosts_data=[], now=fail_ts)
        ic.sync(infra_rows=[_row("plex", "Plex", "operational", ["Plex library API responded."], checked=ok_ts)], hosts_data=[], now=ok_ts)

    assert len(ic.list_history(limit=20)["incidents"]) <= 2
    assert len(ic.list_events(limit=50)["events"]) <= 6


def test_incident_api_requires_admin_auth_and_preserves_status_compatibility(tmp_path, monkeypatch):
    from astra_core import infrastructure, nexus_admin
    from astra_core.api import create_app
    from astra_core.intelligence import AIConfig, Router
    from test_intelligence import Model

    async def unlocked(request):
        return request.cookies.get("astra_terminal_session") == "admin"

    async def noop_poll(self):
        return None

    monkeypatch.setattr(nexus_admin, "terminal_unlocked", unlocked)
    monkeypatch.setattr(inc_mod, "REMOTE", tmp_path / "missing-astra2.sqlite3")
    monkeypatch.setattr(infrastructure.Monitor, "poll", noop_poll)
    router = Router(AIConfig(db=tmp_path / "conversation.db"), Model("ollama"))
    url = "http://127.0.0.1:8766"
    owner = {"Origin": url, "Cookie": "astra_terminal_session=admin"}
    with TestClient(create_app(Config(), router=router), base_url=url, client=("127.0.0.1", 1234)) as client:
        assert client.get("/nexus-admin/incidents").status_code == 401
        assert client.get("/nexus-admin/incidents/history").status_code == 401
        assert client.get("/nexus-admin/incidents/events").status_code == 401

        client.app.state.infrastructure.rows["sonarr"] = _row(
            "sonarr", "Sonarr", "degraded",
            ["Application API responded.", "Warning: Indexer cooldown or temporary failure active."],
            {"api": "available", "health": [
                {"source_kind": "indexer_status", "category": "indexer_cooldown", "level": "warning",
                 "notice": "Warning: Indexer cooldown or temporary failure active."},
            ]},
        )
        res = client.get("/nexus-admin/incidents", headers=owner)
        assert res.status_code == 200
        body = res.json()
        assert body["summary"]["open"] == 1
        inc_id = body["incidents"][0]["incident_id"]

        detail = client.get(f"/nexus-admin/incidents/{inc_id}", headers=owner)
        assert detail.status_code == 200
        assert detail.json()["incident_id"] == inc_id
        assert len(detail.json()["events"]) == 1

        events = client.get("/nexus-admin/incidents/events?since_seq=0", headers=owner).json()
        assert len(events["events"]) >= 1
        next_seq = events["next_seq"]
        assert client.get(f"/nexus-admin/incidents/events?since_seq={next_seq}", headers=owner).json()["events"] == []

        status = client.get("/nexus-api/status").json()
        assert isinstance(status["infrastructure"], list)
        assert status["incident_summary"]["open"] == 1

        nexus_js = client.get("/nexus/nexus.js").text
        views_js = client.get("/nexus/nexus_admin_views.js").text
        nexus_css = client.get("/nexus/nexus.css").text
        assert 'id: "incidents"' in nexus_js
        assert 'registerView("incidents"' in views_js
        assert "SENTINEL PRIORITY" in views_js
        assert "Telemetry Disconnected" in views_js
        assert "Copy Diagnostic Report" in views_js
        assert "Copy System Diagnostic Report" in views_js
        assert "text/markdown" in views_js
        assert ".incident-card" in nexus_css

        assert client.get("/nexus-admin/incidents/report").status_code == 401
        assert client.get(f"/nexus-admin/incidents/{inc_id}/report").status_code == 401

        inc_rep = client.get(f"/nexus-admin/incidents/{inc_id}/report", headers=owner)
        assert inc_rep.status_code == 200
        inc_body = inc_rep.json()
        assert inc_body["filename"] == f"astra-incident-{inc_id}.md"
        assert "## Human Summary" in inc_body["markdown"]
        assert "## Dependency Health" in inc_body["markdown"]
        assert "## Host Telemetry & Network Observations" in inc_body["markdown"]
        assert "## Deployment & Release Context" in inc_body["markdown"]

        sys_rep = client.get("/nexus-admin/incidents/report", headers=owner)
        assert sys_rep.status_code == 200
        sys_body = sys_rep.json()
        assert sys_body["filename"].startswith("astra-system-diagnostic-") and sys_body["filename"].endswith(".md")
        assert "# ASTRA System Diagnostic Report" in sys_body["markdown"]
        assert inc_id in sys_body["markdown"]


def test_diagnostic_report_redaction_and_size_bounds(tmp_path, monkeypatch):
    from astra_core.incidents import build_incident_report, redact_report_text

    leaked = (
        "url=" + "http" + "://admin:topsecretpass@192.168.68.83:8989/api?apikey=abc123xyz "
        "Authorization: Bearer tok_live_99887766 password=hunter2 "
        "-----BEGIN PRIVATE KEY-----\nMIIBVQIBADAN\n-----END PRIVATE KEY-----"
    )
    redacted = redact_report_text(leaked)
    for secret in ("topsecretpass", "abc123xyz", "tok_live_99887766", "hunter2", "MIIBVQIBADAN"):
        assert secret not in redacted
    assert "[REDACTED]" in redacted

    store = AdminStore(tmp_path / "nexus.sqlite3", Config())
    ic = IncidentStore(store)
    ic.sync(
        infra_rows=[_row("sonarr", "Sonarr", "offline", ["API connection failed."], {"api": "service_unavailable"})],
        hosts_data=[],
        now="2026-12-03T16:50:00+00:00",
    )
    inc_id = ic.list_incidents()["incidents"][0]["incident_id"]
    monkeypatch.setattr(inc_mod, "MAX_REPORT_CHARS", 400)
    rep = build_incident_report(ic, inc_id)
    assert rep["truncated"] is True
    assert len(rep["markdown"]) <= 400
    assert "[TRUNCATED:" in rep["markdown"]


def test_files_application_recovery_failure_has_actionable_diagnostic_fields():
    from astra_core.incidents import _infra_observations

    rec = {"outcome": "verification-failed", "checked": 100, "attempts": 2,
           "action": "restart-existing-container", "reason": "local-readiness-failure",
           "remaining_failure": "dependency-unavailable"}
    observed, _, _ = _infra_observations([{"id": "music-assistant", "name": "Music Assistant",
        "status": "degraded", "freshness": "current", "observations": {"recovery": rec}}])
    entry = next(item for item in observed.values() if item["category"] == "automatic_recovery")
    assert entry["state"] == "action_required"
    assert entry["recovery_attempts"][0]["remaining_failure"] == "dependency-unavailable"
    assert "container logs" in entry["recommended_action"]


def test_incident_interactive_actions_and_updates_endpoints(tmp_path, monkeypatch):
    from astra_core import infrastructure, nexus_admin
    from astra_core.api import create_app
    from astra_core.intelligence import AIConfig, Router
    from test_intelligence import Model

    async def unlocked(request):
        return request.cookies.get("astra_terminal_session") == "admin"

    async def noop_poll(self):
        return None

    monkeypatch.setattr(nexus_admin, "terminal_unlocked", unlocked)
    monkeypatch.setattr(inc_mod, "REMOTE", tmp_path / "missing-astra2.sqlite3")
    monkeypatch.setattr(infrastructure.Monitor, "poll", noop_poll)
    router = Router(AIConfig(db=tmp_path / "conversation.db"), Model("ollama"))
    url = "http://127.0.0.1:8766"
    owner = {"Origin": url, "Cookie": "astra_terminal_session=admin"}

    with TestClient(create_app(Config(), router=router), base_url=url, client=("127.0.0.1", 1234)) as client:
        client.app.state.infrastructure.rows["radarr"] = _row(
            "radarr", "Radarr", "offline", ["API connection failed."],
            {"api": "service_unavailable"},
        )
        # Mock run_contextual_resolve to simulate an attempted recovery that does NOT fix the underlying offline row
        async def fake_resolve(cid, incident_id=None):
            return {"ok": True, "verified": False, "summary": f"Attempted restart for {cid}, still offline."}

        client.app.state.run_contextual_resolve = fake_resolve
        client.app.state.broker_runner = lambda args, stdin=None, timeout=35: {
            "ok": True, "compose_available": True, "rollback_available": False, "installed": "1.0.0", "candidate": "1.0.0", "update_available": False,
        }

        listed = client.get("/nexus-admin/incidents", headers=owner).json()
        inc_id = listed["incidents"][0]["incident_id"]
        assert listed["incidents"][0]["contextual_controls"]["log_source"] == "radarr"
        assert listed["incidents"][0]["contextual_controls"]["can_retry"] is True

        # Acknowledge
        ack = client.post(f"/nexus-admin/incidents/{inc_id}/acknowledge", headers=owner)
        assert ack.status_code == 200
        assert ack.json()["incident"]["acknowledged"] is True

        # Snooze & Unsnooze
        snz = client.post(f"/nexus-admin/incidents/{inc_id}/snooze", headers=owner, json={"minutes": 30})
        assert snz.status_code == 200
        assert snz.json()["incident"]["is_snoozed"] is True
        unsnz = client.post(f"/nexus-admin/incidents/{inc_id}/unsnooze", headers=owner)
        assert unsnz.status_code == 200
        assert unsnz.json()["incident"]["is_snoozed"] is False

        # Retry recovery must NOT mark incident resolved merely because retry was attempted
        ret = client.post(f"/nexus-admin/incidents/{inc_id}/retry", headers=owner)
        assert ret.status_code == 200
        assert ret.json()["action_run"]["verified"] is False
        assert ret.json()["incident"]["state"] != "resolved"

        # Diagnose
        diag = client.post(f"/nexus-admin/incidents/{inc_id}/diagnose", headers=owner)
        assert diag.status_code == 200
        assert diag.json()["action_run"]["action_type"] == "diagnose"

        # Manual resolve requires note
        bad_res = client.post(f"/nexus-admin/incidents/{inc_id}/resolve", headers=owner, json={"note": "   "})
        assert bad_res.status_code == 422
        good_res = client.post(f"/nexus-admin/incidents/{inc_id}/resolve", headers=owner, json={"note": "Verified Radarr restored manually."})
        assert good_res.status_code == 200
        assert good_res.json()["incident"]["state"] == "resolved"
        assert good_res.json()["incident"]["manual_resolution_note"] == "Verified Radarr restored manually."

        # Action history recorded all runs
        acts = client.get(f"/nexus-admin/incidents/{inc_id}/actions", headers=owner).json()
        action_types = {a["action_type"] for a in acts["action_runs"]}
        assert {"acknowledge", "snooze", "unsnooze", "retry_recovery", "diagnose", "manual_resolve"} <= action_types

        # Updates & Maintenance endpoints
        upd = client.get("/nexus-api/updates", headers=owner)
        assert upd.status_code == 200
        upd_data = upd.json()
        assert upd_data["total_services"] >= 20
        by_sid = {i["service_id"]: i for i in upd_data["items"]}
        assert "radarr" in by_sid and "prowlarr" in by_sid
        assert by_sid["radarr"]["auto_update"] is False

        pol = client.put(
            "/nexus-api/updates/policy/radarr",
            headers=owner,
            json={"auto_update": True, "window_start": "03:00", "window_end": "04:30", "backup_before_update": True},
        )
        assert pol.status_code == 200
        assert pol.json()["policy"]["auto_update"] is True

        hist = client.get("/nexus-api/updates/history", headers=owner)
        assert hist.status_code == 200
        assert "items" in hist.json()
