import json
from types import SimpleNamespace

from astra_core.media_autonomy import (
    HEVC_NAME,
    HEVC_REGEX,
    MAX_FLARESOLVERR_TIMEOUT,
    analyze_arr_compliance,
    analyze_download_candidates,
    analyze_prowlarr_compliance,
    classify_indexer_state,
)


def test_arr_compliance_detects_and_fixes_drift_preserving_exceptions_and_4k():
    cfs = [{
        "id": 10,
        "name": HEVC_NAME,
        "specifications": [{"negate": False, "required": False, "fields": {"value": " " + HEVC_REGEX}}],
    }]
    profiles = [
        {"id": 1, "name": "Any", "items": []},
        {
            "id": 4,
            "name": "HD-1080p",
            "upgradeAllowed": True,
            "minFormatScore": 50,
            "formatItems": [{"format": 10, "name": HEVC_NAME, "score": 0}],
            "items": [
                {"name": "WEB 1080p", "allowed": True},
                {"name": "Bluray-1080p", "allowed": True},
                {"name": "WEB 720p", "allowed": False},
                {"name": "Bluray-720p", "allowed": True},
                {"name": "Bluray-2160p", "allowed": True},
            ],
        },
        {
            "id": 5,
            "name": "4K-2160p",
            "upgradeAllowed": False,
            "minFormatScore": 0,
            "formatItems": [{"format": 10, "name": HEVC_NAME, "score": 100}],
            "items": [
                {"name": "WEB 2160p", "allowed": True},
                {"name": "Bluray-2160p", "allowed": True},
            ],
        },
    ]
    defs = [
        {"id": 1, "quality": {"name": "Bluray-1080p"}, "minSize": 3, "preferredSize": 30, "maxSize": None},
        {"id": 2, "quality": {"name": "WEB 720p"}, "minSize": 2, "preferredSize": 15, "maxSize": 30},
    ]
    titles = [
        {"id": 101, "qualityProfileId": 1},
        {"id": 102, "qualityProfileId": 1},  # explicit exception
        {"id": 103, "qualityProfileId": 5},  # 4K exception preserved
        {"id": 104, "qualityProfileId": 4},
    ]
    corrections, unsupported = analyze_arr_compliance("radarr", cfs, profiles, defs, titles, exceptions={102})
    assert unsupported == []
    kinds = {c["kind"] for c in corrections}
    assert kinds == {"custom_format", "quality_profile", "quality_definition", "profile_migration"}

    cf_fix = next(c for c in corrections if c["kind"] == "custom_format")
    assert cf_fix["after"]["specifications"][0]["fields"]["value"] == HEVC_REGEX

    prof_fix = next(c for c in corrections if c["kind"] == "quality_profile")
    assert prof_fix["after"]["upgradeAllowed"] is False
    assert prof_fix["after"]["minFormatScore"] == 0
    assert prof_fix["after"]["formatItems"][0]["score"] == 100

    def_fix = next(c for c in corrections if c["kind"] == "quality_definition")
    assert def_fix["after"]["maxSize"] == 60

    mig_fix = next(c for c in corrections if c["kind"] == "profile_migration")
    assert mig_fix["after"]["ids"] == [101]
    assert mig_fix["after"]["qualityProfileId"] == 4


def test_prowlarr_timeout_and_flaresolverr_tag_compliance():
    proxies = [{"id": 1, "name": "FlareSolverr", "implementation": "FlareSolverr", "fields": [{"name": "requestTimeout", "value": 120}]}]
    tags = [{"id": 1, "label": "flaresolverr"}]
    indexers = [
        {"id": 2, "name": "YTS", "enable": True, "tags": []},
        {"id": 3, "name": "EZTV", "enable": True, "tags": [1]},
    ]
    corrections, unsupported = analyze_prowlarr_compliance(proxies, indexers, tags)
    assert unsupported == []
    assert len(corrections) == 2
    t_fix = next(c for c in corrections if c["kind"] == "flaresolverr_timeout")
    assert t_fix["after"]["fields"][0]["value"] == MAX_FLARESOLVERR_TIMEOUT
    tag_fix = next(c for c in corrections if c["kind"] == "flaresolverr_tag")
    assert tag_fix["after"]["tags"] == [1]


def test_download_candidates_report_only_without_deletion():
    torrents = [
        {"hash": "a" * 40, "name": "Gremlins 1984 1080p x265", "state": "stalledDL", "size": 30 * 1024**3, "progress": 12.0, "dlspeed": 0},
        {"hash": "b" * 40, "name": "Gremlins 1984 1080p x264", "state": "error", "size": 4 * 1024**3, "progress": 0.0, "dlspeed": 0, "error": "Tracker failed"},
    ]
    candidates = analyze_download_candidates(torrents)
    reasons = {c["reason"] for c in candidates}
    assert reasons == {"duplicate", "oversized", "stalled", "failed"}


def test_indexer_failure_classification_distinguishes_all_classes():
    shared = {
        "flaresolverr": {"status": "offline"},
        "adguard-dns": {"status": "offline"},
        "qbittorrent": {"observations": {"vpn": "unhealthy_dependency"}},
    }
    prowlarr_status = [{"disabledTill": "2026-12-04T00:00:00Z"}]
    radarr_health = [
        {"source": "IndexerLongTermStatusCheck", "message": "Temporarily ignoring indexer YTS due to recent failures"},
        {"source": "IndexerStatusCheck", "message": "HTTP 429 Too Many Requests"},
    ]
    sonarr_health = [
        {"source": "ApplicationIndexerSync", "message": "Sync failed: 401 Unauthorized"},
    ]
    findings = classify_indexer_state(prowlarr_status, [], radarr_health, sonarr_health, shared)
    classes = {f["class"] for f in findings}
    assert classes >= {
        "dns_failure",
        "local_dependency_failure",
        "external_provider_outage",
        "indexer_cooldown",
        "rate_limited",
        "auth_failure",
        "synchronization_failure",
    }
