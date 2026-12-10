import httpx
import pytest
from astra_core.config import Config
from astra_core.infrastructure import Monitor, Settings, configured_endpoint
from astra_core.nexus_admin import AdminStore


@pytest.mark.anyio
async def test_monitor_reports_health_without_forwarding_private_upstream_data(tmp_path, monkeypatch):
    monitor = Monitor(AdminStore(tmp_path / "nexus.sqlite3", Config()))
    monkeypatch.setenv("ASTRA_SONARR_TOKEN", "fixture-private-key")
    monitor.configure("sonarr", Settings(enabled=True, interval=300))

    def upstream(request):
        assert request.headers["X-Api-Key"] == "fixture-private-key"
        if request.url.path.endswith("/status"):
            return httpx.Response(200, json={"version": "4.0"})
        if request.url.path.endswith("/health"):
            return httpx.Response(200, json=[{"source": "DownloadClientCheck", "message": "PRIVATE UPSTREAM"}])
        return httpx.Response(200, json=[{"freeSpace": 2**32}])

    async with httpx.AsyncClient(transport=httpx.MockTransport(upstream)) as client:
        assert await monitor.check(client, "sonarr", 8989, monitor.stored()["sonarr"]) == "degraded"
    assert monitor.rows["sonarr"]["auth"] == "accepted"
    assert "PRIVATE" not in str(monitor.rows)
    assert monitor.stored()["sonarr"]["interval"] == 300
    assert monitor.stored()["sonarr"]["last_success"]


@pytest.mark.anyio
async def test_missing_credentials_and_invalid_endpoint_fail_closed(tmp_path, monkeypatch):
    monitor = Monitor(AdminStore(tmp_path / "nexus.sqlite3", Config()))
    monkeypatch.setenv("ASTRA_QBITTORRENT_URL", "http://127.0.0.1:8766")
    assert configured_endpoint("qbittorrent", None) == ("", "")
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda _: pytest.fail("unexpected request"))) as client:
        assert await monitor.check(client, "qbittorrent", None, {}) == "unconfigured"


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_qbit_distinguishes_reported_vpn_failure_from_missing_credentials(tmp_path, monkeypatch):
    from astra_core import infrastructure

    monitor = Monitor(AdminStore(tmp_path / "nexus.sqlite3", Config()))
    monkeypatch.setattr(infrastructure, "qbit_host_status", lambda: infrastructure.QBIT_STATUS["vpn-unhealthy"])
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda _: pytest.fail("unexpected request"))) as client:
        assert await monitor.check(client, "qbittorrent", 8080, {}) == "degraded"
        assert "VPN dependency is unhealthy" in monitor.rows["qbittorrent"]["details"][0]
        monkeypatch.setattr(infrastructure, "qbit_host_status", lambda: infrastructure.QBIT_STATUS["authentication-required"])
        monkeypatch.delenv("ASTRA_QBITTORRENT_TOKEN", raising=False)
        assert await monitor.check(client, "qbittorrent", 8080, {}) == "unconfigured"
        assert "authentication required" in monitor.rows["qbittorrent"]["details"][0]


@pytest.mark.anyio
@pytest.mark.parametrize("failure,observation", [
    (None, "available"), (401, "auth_rejected"), (503, "api_unavailable"),
    ("connect", "service_unavailable"), ("invalid", "unknown"),
])
async def test_api_observations(tmp_path, monkeypatch, failure, observation):
    monitor = Monitor(AdminStore(tmp_path / "nexus.sqlite3", Config()))
    monkeypatch.setenv("ASTRA_PROWLARR_TOKEN", "private")

    def respond(request):
        if failure == "connect":
            raise httpx.ConnectError("private upstream error", request=request)
        if isinstance(failure, int):
            return httpx.Response(failure, content=b"private")
        if failure == "invalid":
            return httpx.Response(200, content=b"private")
        return httpx.Response(200, json=[] if request.url.path.endswith("/health") else {"version": "2"})
    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        row = await monitor.check(client, "prowlarr", 9696, {}, publish=False)
    assert row["observations"]["api"] == observation
    assert "private" not in str(row)


@pytest.mark.anyio
async def test_shared_probes_separate_container_health_dns_and_service_freshness(tmp_path, monkeypatch):
    from astra_core import infrastructure as source

    now = [source.time()]
    monkeypatch.setattr(source, "time", lambda: now[0])
    report = {"checked": int(now[0]), "containers": {
        "flaresolverr": {"running": True, "health": None},
        "gluetun": {"running": True, "health": "unhealthy"},
    }}
    monkeypatch.setattr(source, "files_status", lambda: report)
    monkeypatch.setattr(source, "host_observations", lambda: {"speech": ("operational", now[0] - 500)})

    async def dns(host, port):
        assert host and port == 53
        return "available"

    monkeypatch.setattr(source, "dns_health", dns)
    monitor = Monitor(AdminStore(tmp_path / "nexus.sqlite3", Config()))
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda _: httpx.Response(503))) as client:
        await monitor.observe_shared(client)
    rows = {x["id"]: x for x in monitor.snapshot()}
    assert rows["flaresolverr"]["observations"]["container"]["running"]
    assert rows["flaresolverr"]["observations"]["api"] == "api_unavailable"
    assert rows["adguard-dns"]["observations"]["dns"] == "available"
    assert rows["gluetun"]["observations"]["vpn"] == "unhealthy_dependency"
    assert rows["speech"]["freshness"] == "stale"
    assert rows["astra-2-ollama"]["status"] == "unknown"
    now[0] += 301
    rows = {x["id"]: x for x in monitor.snapshot()}
    assert rows["gluetun"]["freshness"] == "stale"
    assert rows["gluetun"]["status"] == "unknown"
    assert rows["flaresolverr"]["observations"]["container"]["running"] is None


@pytest.mark.anyio
async def test_arr_health_parsing_distinguishes_categories_and_redacts_secrets(tmp_path, monkeypatch):
    from astra_core import infrastructure as source

    monitor = Monitor(AdminStore(tmp_path / "nexus.sqlite3", Config()))
    monkeypatch.setenv("ASTRA_PROWLARR_TOKEN", "fixture-prowlarr-secret")
    monkeypatch.setattr(source, "files_status", lambda: {"checked": int(source.time()), "containers": {
        "prowlarr": {"running": True, "health": None},
    }})

    def upstream(request):
        if request.url.path.endswith("/status"):
            return httpx.Response(200, json={"version": "2.7"})
        return httpx.Response(200, json=[
            {"source": "IndexerLongTermStatusCheck", "type": "warning", "message": "PRIVATE indexer backoff"},
            {"source": "ApplicationCheck", "type": "error", "message": "PRIVATE sync failed"},
            {"source": "NotificationStatusCheck", "type": "warning", "message": "PRIVATE webhook down"},
            {"source": "RootFolderCheck", "type": "warning", "message": "PRIVATE /mnt/media missing"},
        ])

    async with httpx.AsyncClient(transport=httpx.MockTransport(upstream)) as client:
        assert await monitor.check(client, "prowlarr", 9696, {}) == "degraded"
    snap = {x["id"]: x for x in monitor.snapshot()}
    cats = {c["category"] for c in snap["prowlarr"]["classifications"]}
    assert {"indexer_cooldown", "synchronization_failure", "external_provider_unavailable", "configuration_problem"} <= cats
    assert "PRIVATE" not in str(snap)
    assert "fixture-prowlarr-secret" not in str(snap)


def test_classify_infrastructure_covers_all_ten_categories_and_dependencies():
    from astra_core.infrastructure import FAILURE_CATEGORIES, classify_infrastructure, timestamp

    now = timestamp()
    rows = [
        {"id": "gluetun", "name": "Gluetun VPN", "status": "offline", "checked": now, "auth": "not checked",
         "details": [], "last_success": now, "freshness": "current",
         "observations": {"container": {"status": "observed", "checked": 1, "running": False, "health": "unhealthy"},
                          "vpn": "unhealthy_dependency"}},
        {"id": "qbittorrent", "name": "qBittorrent", "status": "offline", "checked": now, "auth": "not checked",
         "details": ["Gluetun is unavailable."], "last_success": now, "freshness": "current",
         "observations": {"api": "unknown", "container": {"status": "observed", "checked": 1, "running": False, "health": None},
                          "vpn": "unhealthy_dependency"}},
        {"id": "flaresolverr", "name": "FlareSolverr", "status": "degraded", "checked": now, "auth": "not checked",
         "details": ["API returned HTTP 503."], "last_success": None, "freshness": "current",
         "observations": {"api": "api_unavailable", "container": {"status": "observed", "checked": 1, "running": True, "health": None}}},
        {"id": "adguard-dns", "name": "AdGuard DNS", "status": "operational", "checked": now, "auth": "not checked",
         "details": [], "last_success": now, "freshness": "current",
         "observations": {"dns": "available", "container": {"status": "observed", "checked": 1, "running": True, "health": None}}},
        {"id": "prowlarr", "name": "Prowlarr", "status": "degraded", "checked": now, "auth": "accepted",
         "details": ["Application API responded.", "Warning: Indexer cooldown or temporary failure active."],
         "last_success": now, "freshness": "current",
         "observations": {"api": "available", "health": [
             {"source_kind": "indexer_status", "category": "indexer_cooldown", "level": "warning",
              "notice": "Warning: Indexer cooldown or temporary failure active."},
             {"source_kind": "application_sync", "category": "synchronization_failure", "level": "error",
              "notice": "Warning: Application synchronization failure."},
         ]}},
        {"id": "sonarr", "name": "Sonarr", "status": "degraded", "checked": now, "auth": "rejected",
         "details": ["API returned HTTP 401."], "last_success": now, "freshness": "current",
         "observations": {"api": "auth_rejected"}},
        {"id": "radarr", "name": "Radarr", "status": "unconfigured", "checked": now, "auth": "not checked",
         "details": ["Set the approved Core endpoint."], "last_success": None, "freshness": "current",
         "observations": {"api": "unknown"}},
        {"id": "music-assistant", "name": "Music Assistant", "status": "degraded", "checked": now, "auth": "accepted",
         "details": ["1 of 1 players available.", "2 providers reported.", "Warning: 1 providers unavailable."],
         "last_success": now, "freshness": "current", "observations": {"api": "available"}},
        {"id": "speech", "name": "Kokoro speech", "status": "unknown", "checked": now, "auth": "not checked",
         "details": [], "last_success": None, "freshness": "stale",
         "observations": {"watchdog": "stale"}},
    ]
    incidents = classify_infrastructure(rows)
    required_keys = {
        "affected_component", "severity", "observed_failure", "supporting_evidence",
        "last_successful_observation", "known_or_suspected_cause", "affected_dependencies",
        "auto_recovery_appropriate", "recommended_action",
    }
    assert incidents
    for item in incidents:
        assert required_keys <= set(item.keys())
    found_categories = {item["category"] for item in incidents}
    assert set(FAILURE_CATEGORIES.keys()) <= found_categories
    prowlarr_shared = [i for i in incidents if i["component_id"] == "prowlarr" and i["category"] == "shared_dependency_unavailable"]
    assert prowlarr_shared and prowlarr_shared[0]["affected_dependencies"] == ["flaresolverr"]
    assert all(not i["auto_recovery_appropriate"] for i in incidents if i["component_id"] == "qbittorrent")

    # qBittorrent stopped with healthy Gluetun is eligible for its existing FILES watchdog
    qbit_only = classify_infrastructure([
        {"id": "gluetun", "name": "Gluetun VPN", "status": "operational", "checked": now, "freshness": "current",
         "observations": {"vpn": "available", "container": {"status": "observed", "checked": 1, "running": True, "health": "healthy"}}},
        {"id": "qbittorrent", "name": "qBittorrent", "status": "offline", "checked": now, "freshness": "current",
         "details": ["qBittorrent is stopped."],
         "observations": {"api": "unknown", "vpn": "unknown", "container": {"status": "observed", "checked": 1, "running": False, "health": None}}},
    ])
    qbit_offline = [i for i in qbit_only if i["component_id"] == "qbittorrent" and i["category"] == "service_offline"]
    assert qbit_offline and qbit_offline[0]["auto_recovery_appropriate"] is True


def test_files_recovery_outcome_survives_successful_validation():
    from astra_core.infrastructure import classify_infrastructure

    recovery = {"outcome": "recovered", "attempts": 1, "reason": "local-readiness-failure",
                "action": "restart-existing-container", "remaining_failure": None, "checked": 1000}
    row = {"id": "flaresolverr", "name": "FlareSolverr", "status": "operational",
           "freshness": "current", "observations": {"recovery": recovery}}
    incident, = classify_infrastructure([row])
    assert incident["recovery"] == recovery
    assert incident["severity"] == "info" and not incident["auto_recovery_appropriate"]
    row["freshness"] = "stale"
    assert all("recovery" not in item for item in classify_infrastructure([row]))


@pytest.mark.anyio
async def test_files_host_resource_pressure_surfaces_degraded_row_and_incident(tmp_path, monkeypatch):
    from astra_core import infrastructure as source

    now = [int(source.time())]
    monkeypatch.setattr(source, "time", lambda: now[0])
    sample_ts = [now[0]]
    host_payload = {
        "mem_total_mb": 3891.0, "mem_available_mb": 350.0, "mem_used_pct": 91.0,
        "swap_total_mb": 4403.0, "swap_used_mb": 3200.0, "swap_used_pct": 72.7,
        "load_1m": 8.1, "load_5m": 8.4, "cpu_pct": 42.0, "iowait_pct": 31.0,
        "disk_await_ms": 145.2, "disk_util_pct": 98.0,
    }
    monkeypatch.setattr(source, "files_status", lambda: {
        "checked": sample_ts[0],
        "containers": {},
        "host": dict(host_payload),
    })
    monkeypatch.setattr(source, "host_observations", lambda: {})
    monkeypatch.setattr(source, "mobile_observation", lambda: ("unknown", None, {}))

    async def dns(host, port):
        return "available"

    monkeypatch.setattr(source, "dns_health", dns)
    store = AdminStore(tmp_path / "nexus.sqlite3", Config())
    monitor = Monitor(store)
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda _: httpx.Response(200, json={"msg": "FlareSolverr is ready!"}))) as client:
        # Duplicate collector sample (same checked timestamp) must NOT advance debounce streak.
        await monitor.observe_shared(client)
        await monitor.observe_shared(client)
        await monitor.observe_shared(client)
        assert monitor.rows["files-host"]["status"] == "operational"
        assert monitor.files_host_breach_streak == 1

        # 2nd distinct sample still stays operational; restart preserves streak!
        sample_ts[0] += 60
        now[0] += 60
        await monitor.observe_shared(client)
        assert monitor.rows["files-host"]["status"] == "operational"
        assert monitor.files_host_breach_streak == 2

        monitor_restarted = Monitor(store)
        assert monitor_restarted.files_host_breach_streak == 2
        assert monitor_restarted.files_host_degraded is False

        # 3rd distinct breach sample after restart transitions to degraded.
        sample_ts[0] += 60
        now[0] += 60
        await monitor_restarted.observe_shared(client)
    snap = {x["id"]: x for x in monitor_restarted.snapshot()}
    host = snap["files-host"]
    assert host["status"] == "degraded"
    assert host["telemetry"]["swap_used_pct"] == 72.7
    assert any(c["category"] == "configuration_problem" for c in host["classifications"])

    # Static allocated swap alone (80% swap, zero swap-in/out, low RAM/IOwait/disk_await) must recover after 3 distinct samples.
    host_payload.update({
        "mem_available_mb": 1200.0, "mem_used_pct": 69.0,
        "swap_used_mb": 3520.0, "swap_used_pct": 80.0,
        "swap_in_per_sec": 0.0, "swap_out_per_sec": 0.0,
        "load_1m": 1.2, "load_5m": 1.4, "cpu_pct": 12.0, "iowait_pct": 5.0,
        "disk_await_ms": 12.0, "disk_util_pct": 20.0,
    })
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda _: httpx.Response(200, json={"msg": "FlareSolverr is ready!"}))) as client:
        for _ in range(2):
            sample_ts[0] += 60
            now[0] += 60
            await monitor_restarted.observe_shared(client)
            assert monitor_restarted.rows["files-host"]["status"] == "degraded"
        sample_ts[0] += 60
        now[0] += 60
        await monitor_restarted.observe_shared(client)
        assert monitor_restarted.rows["files-host"]["status"] == "operational"
