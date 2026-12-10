"""Synthetic tests for redundant AdGuard DNS monitoring, incident classification, and notification safety."""
import httpx
import pytest
from astra_core.config import Config
from astra_core.infrastructure import Monitor, classify_infrastructure
from astra_core.nexus_admin import AdminStore


def _adguard_report(now, *, p_ok=True, s_ok=True, p_blk=True, s_blk=True, sync_ok=True, drift=False, p_ms=12.0, s_ms=10.0):
    return {
        "checked": now,
        "redundancy": "redundant" if (p_ok and s_ok) else ("degraded" if (p_ok or s_ok) else "offline"),
        "combined": {
            "total_queries": 1000,
            "blocked_queries": 250,
            "blocked_pct": 25.0,
            "unique_clients": 14,
            "avg_latency_ms": round((p_ms + s_ms) / 2.0, 1),
            "upstream_errors": 0,
            "active_rules": 56000,
            "last_filter_update": "2026-12-06T10:00:00Z",
        },
        "primary": {
            "name": "FILES — Primary DNS", "ip": "192.168.68.83",
            "status": "operational" if (p_ok and p_blk) else ("offline" if not p_ok else "degraded"),
            "dns_ok": p_ok, "blocking_effective": p_blk, "dns_latency_ms": p_ms if p_ok else None,
            "api_ok": p_ok, "protection_enabled": p_blk, "filtering_enabled": p_blk,
            "total_queries": 700, "blocked_queries": 175, "blocked_pct": 25.0,
        },
        "secondary": {
            "name": "ASTRA-CORE — Secondary DNS", "ip": "192.168.68.85",
            "status": "operational" if (s_ok and s_blk) else ("offline" if not s_ok else "degraded"),
            "dns_ok": s_ok, "blocking_effective": s_blk, "dns_latency_ms": s_ms if s_ok else None,
            "api_ok": s_ok, "protection_enabled": s_blk, "filtering_enabled": s_blk,
            "total_queries": 300, "blocked_queries": 75, "blocked_pct": 25.0,
        },
        "sync": {"ok": sync_ok, "last_sync": "2026-12-06T11:00:00Z", "drift": drift, "error": None if sync_ok else "sync failed"},
        "top_clients": [{"client": "192.168.68.50", "count": 400}],
        "top_blocked": [{"domain": "doubleclick.net", "count": 80}],
        "history": [],
    }


def test_dns_incident_classifications_cover_redundancy_filtering_sync_and_outage():
    # 1. Both healthy -> zero incidents
    now_iso = "2026-12-06T11:00:00+00:00"
    ok_row = {
        "id": "adguard-dns", "name": "AdGuard DNS", "status": "operational", "checked": now_iso,
        "freshness": "current", "details": [], "observations": {"dns": "available"},
        "telemetry": _adguard_report(1000),
    }
    assert classify_infrastructure([ok_row]) == []

    # 2. One server unavailable -> redundancy degraded (warning, not critical)
    one_down = dict(ok_row, status="degraded", telemetry=_adguard_report(1000, s_ok=False))
    inc_one = classify_infrastructure([one_down])
    assert any(i["category"] == "shared_dependency_unavailable" and i["severity"] == "warning" for i in inc_one)
    assert all("doubleclick.net" not in str(i) and "192.168.68.50" not in str(i) for i in inc_one)

    # 3. Both servers unavailable -> critical DNS infrastructure failure
    both_down = dict(ok_row, status="offline", observations={"dns": "unavailable"}, telemetry=_adguard_report(1000, p_ok=False, s_ok=False))
    inc_both = classify_infrastructure([both_down])
    assert any(i["category"] == "service_offline" and i["severity"] == "critical" for i in inc_both)

    # 4. Filtering ineffective -> protection degraded warning
    no_blk = dict(ok_row, status="degraded", telemetry=_adguard_report(1000, p_blk=False))
    inc_blk = classify_infrastructure([no_blk])
    assert any(i["category"] == "configuration_problem" and i["severity"] == "warning" for i in inc_blk)

    # 5. Sync failure -> configuration warning
    sync_fail = dict(ok_row, status="degraded", telemetry=_adguard_report(1000, sync_ok=False))
    inc_sync = classify_infrastructure([sync_fail])
    assert any(i["category"] == "configuration_problem" and "synchronization" in i["observed_failure"].lower() for i in inc_sync)

    # 6. Stale telemetry -> unknown_or_stale warning (never offline)
    stale_row = dict(ok_row, status="unknown", freshness="stale")
    inc_stale = classify_infrastructure([stale_row])
    assert len(inc_stale) == 1 and inc_stale[0]["category"] == "stale_or_unknown_telemetry"
