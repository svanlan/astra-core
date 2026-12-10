"""Controlled synthetic tests for ASTRA Mobile push deduplication, cooldown, escalation, and persistence."""
import base64
from datetime import datetime, timezone
import importlib.util
import sys
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec


def _load_push_module():
    mobile_dir = Path(__file__).resolve().parents[1] / "deployment" / "mobile"
    if str(mobile_dir) not in sys.path:
        sys.path.insert(0, str(mobile_dir))
    path = mobile_dir / "push.py"
    spec = importlib.util.spec_from_file_location("astra_mobile_push", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _make_queue(tmp_path, monkeypatch, mod, now):
    monkeypatch.setenv("ASTRA_PUSH_COOLDOWN_SEC", "3600")
    monkeypatch.setenv("ASTRA_PUSH_CRIT_COOLDOWN_SEC", "300")
    q = mod.Queue(tmp_path)
    pub = ec.generate_private_key(ec.SECP256R1()).public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )
    p256dh = base64.urlsafe_b64encode(pub).decode().rstrip("=")
    salt = base64.urlsafe_b64encode(b"0123456789abcdef").decode().rstrip("=")
    host = sorted(mod.HOSTS)[0]
    code, body = q.api(
        "/subscribe",
        {
            "endpoint": f"https://{host}/sub/synthetic-test-1",
            "keys": {"p256dh": p256dh, "auth": salt},
        },
        now,
    )
    assert code == 200
    return q, body["subscription_id"]


def test_push_dedup_suppresses_flapping_and_persists_across_restarts(tmp_path, monkeypatch):
    mod = _load_push_module()
    now = 1_800_000_000
    iso = datetime.fromtimestamp(now, tz=timezone.utc).isoformat(timespec="seconds")
    q, _ = _make_queue(tmp_path, monkeypatch, mod, now)

    # 1. Initial snapshot opens incident -> 1 notification queued
    q.consume(
        "online",
        {
            "db_instance_id": "inst-1",
            "min_available_seq": 1,
            "max_seq": 1,
            "incidents": [
                {
                    "incident_id": "inc-aaaa000000000001",
                    "dedup_key": "FILES:prowlarr:configuration_problem",
                    "component_id": "prowlarr",
                    "category": "configuration_problem",
                    "severity": "warning",
                    "state": "action_required",
                }
            ],
            "events": [],
        },
        now,
    )
    h1 = q.health(now)
    assert h1["queue_depth"] == 1
    assert h1["deduplicated_count"] == 0

    # 2. Brand-new incident_id for same dedup_key opens while active -> suppressed
    q.consume(
        "online",
        {
            "db_instance_id": "inst-1",
            "min_available_seq": 1,
            "max_seq": 2,
            "incidents": [
                {
                    "incident_id": "inc-aaaa000000000002",
                    "dedup_key": "FILES:prowlarr:configuration_problem",
                    "component_id": "prowlarr",
                    "category": "configuration_problem",
                    "severity": "warning",
                    "state": "action_required",
                }
            ],
            "events": [
                {
                    "seq": 2,
                    "event_id": "inc-aaaa000000000002:1",
                    "incident_id": "inc-aaaa000000000002",
                    "dedup_key": "FILES:prowlarr:configuration_problem",
                    "component_id": "prowlarr",
                    "category": "configuration_problem",
                    "event_type": "incident.opened",
                    "severity": "warning",
                    "to_state": "action_required",
                    "created_at": iso,
                }
            ],
        },
        now + 30,
    )
    h2 = q.health(now + 30)
    assert h2["queue_depth"] == 1
    assert h2["deduplicated_count"] == 1

    # 3. Simulate service restart (new Queue instance on same SQLite DB): still deduplicated
    q_restarted = mod.Queue(tmp_path)
    q_restarted.consume(
        "online",
        {
            "db_instance_id": "inst-1",
            "min_available_seq": 1,
            "max_seq": 3,
            "incidents": [
                {
                    "incident_id": "inc-aaaa000000000003",
                    "dedup_key": "FILES:prowlarr:configuration_problem",
                    "component_id": "prowlarr",
                    "category": "configuration_problem",
                    "severity": "warning",
                    "state": "action_required",
                }
            ],
            "events": [
                {
                    "seq": 3,
                    "event_id": "inc-aaaa000000000003:1",
                    "incident_id": "inc-aaaa000000000003",
                    "dedup_key": "FILES:prowlarr:configuration_problem",
                    "component_id": "prowlarr",
                    "category": "configuration_problem",
                    "event_type": "incident.opened",
                    "severity": "warning",
                    "to_state": "action_required",
                    "created_at": iso,
                }
            ],
        },
        now + 60,
    )
    h3 = q_restarted.health(now + 60)
    assert h3["queue_depth"] == 1
    assert h3["deduplicated_count"] == 2

    # 4. Material severity escalation (warning -> critical) sends 1 update even during cooldown
    q_restarted.consume(
        "online",
        {
            "db_instance_id": "inst-1",
            "min_available_seq": 1,
            "max_seq": 4,
            "incidents": [
                {
                    "incident_id": "inc-aaaa000000000003",
                    "dedup_key": "FILES:prowlarr:configuration_problem",
                    "component_id": "prowlarr",
                    "category": "configuration_problem",
                    "severity": "critical",
                    "state": "action_required",
                }
            ],
            "events": [
                {
                    "seq": 4,
                    "event_id": "inc-aaaa000000000003:2",
                    "incident_id": "inc-aaaa000000000003",
                    "dedup_key": "FILES:prowlarr:configuration_problem",
                    "component_id": "prowlarr",
                    "category": "configuration_problem",
                    "event_type": "incident.severity_changed",
                    "severity": "critical",
                    "to_state": "action_required",
                    "created_at": iso,
                }
            ],
        },
        now + 90,
    )
    assert q_restarted.health(now + 90)["queue_depth"] == 2

    # 5. Genuine resolution sends 1 recovery notification
    q_restarted.consume(
        "online",
        {
            "db_instance_id": "inst-1",
            "min_available_seq": 1,
            "max_seq": 5,
            "incidents": [],
            "events": [
                {
                    "seq": 5,
                    "event_id": "inc-aaaa000000000003:3",
                    "incident_id": "inc-aaaa000000000003",
                    "dedup_key": "FILES:prowlarr:configuration_problem",
                    "component_id": "prowlarr",
                    "category": "configuration_problem",
                    "event_type": "incident.resolved",
                    "severity": "critical",
                    "to_state": "resolved",
                    "created_at": iso,
                }
            ],
        },
        now + 120,
    )
    assert q_restarted.health(now + 120)["queue_depth"] == 3

    # 6. Duplicate resolution event does not send a second recovery
    q_restarted.consume(
        "online",
        {
            "db_instance_id": "inst-1",
            "min_available_seq": 1,
            "max_seq": 6,
            "incidents": [],
            "events": [
                {
                    "seq": 6,
                    "event_id": "inc-aaaa000000000003:4",
                    "incident_id": "inc-aaaa000000000003",
                    "dedup_key": "FILES:prowlarr:configuration_problem",
                    "component_id": "prowlarr",
                    "category": "configuration_problem",
                    "event_type": "incident.resolved",
                    "severity": "critical",
                    "to_state": "resolved",
                    "created_at": iso,
                }
            ],
        },
        now + 150,
    )
    assert q_restarted.health(now + 150)["queue_depth"] == 3

    # 7. Rapid reopen of a non-critical warning within cooldown after resolution is suppressed
    q_restarted.consume(
        "online",
        {
            "db_instance_id": "inst-1",
            "min_available_seq": 1,
            "max_seq": 7,
            "incidents": [
                {
                    "incident_id": "inc-aaaa000000000004",
                    "dedup_key": "FILES:prowlarr:configuration_problem",
                    "component_id": "prowlarr",
                    "category": "configuration_problem",
                    "severity": "warning",
                    "state": "action_required",
                }
            ],
            "events": [
                {
                    "seq": 7,
                    "event_id": "inc-aaaa000000000004:1",
                    "incident_id": "inc-aaaa000000000004",
                    "dedup_key": "FILES:prowlarr:configuration_problem",
                    "component_id": "prowlarr",
                    "category": "configuration_problem",
                    "event_type": "incident.opened",
                    "severity": "warning",
                    "to_state": "action_required",
                    "created_at": iso,
                }
            ],
        },
        now + 180,
    )
    assert q_restarted.health(now + 180)["queue_depth"] == 3
    assert q_restarted.health(now + 180)["deduplicated_count"] >= 4

    # 8. Legitimate recurring critical incident after critical cooldown (300s) is NOT suppressed
    later = now + 500
    later_iso = datetime.fromtimestamp(later, tz=timezone.utc).isoformat(timespec="seconds")
    q_restarted.consume(
        "online",
        {
            "db_instance_id": "inst-1",
            "min_available_seq": 1,
            "max_seq": 8,
            "incidents": [
                {
                    "incident_id": "inc-aaaa000000000005",
                    "dedup_key": "FILES:prowlarr:configuration_problem",
                    "component_id": "prowlarr",
                    "category": "configuration_problem",
                    "severity": "critical",
                    "state": "action_required",
                }
            ],
            "events": [
                {
                    "seq": 8,
                    "event_id": "inc-aaaa000000000005:1",
                    "incident_id": "inc-aaaa000000000005",
                    "dedup_key": "FILES:prowlarr:configuration_problem",
                    "component_id": "prowlarr",
                    "category": "configuration_problem",
                    "event_type": "incident.opened",
                    "severity": "critical",
                    "to_state": "action_required",
                    "created_at": later_iso,
                }
            ],
        },
        later,
    )
    assert q_restarted.health(later)["queue_depth"] == 4

    # 9. Stale telemetry warning (unknown_or_stale) stays visible in NEXUS without generating push alerts
    q_restarted.consume(
        "online",
        {
            "db_instance_id": "inst-1",
            "min_available_seq": 1,
            "max_seq": 9,
            "incidents": [
                {
                    "incident_id": "inc-bbbb000000000001",
                    "dedup_key": "FILES:sonarr:stale_or_unknown_telemetry",
                    "component_id": "sonarr",
                    "category": "stale_or_unknown_telemetry",
                    "severity": "warning",
                    "state": "unknown_or_stale",
                }
            ],
            "events": [
                {
                    "seq": 9,
                    "event_id": "inc-bbbb000000000001:1",
                    "incident_id": "inc-bbbb000000000001",
                    "dedup_key": "FILES:sonarr:stale_or_unknown_telemetry",
                    "component_id": "sonarr",
                    "category": "stale_or_unknown_telemetry",
                    "event_type": "incident.opened",
                    "severity": "warning",
                    "to_state": "unknown_or_stale",
                    "created_at": later_iso,
                }
            ],
        },
        later + 10,
    )
    assert q_restarted.health(later + 10)["queue_depth"] == 4
