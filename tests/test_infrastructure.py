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
