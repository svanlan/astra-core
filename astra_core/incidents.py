"""Unified NEXUS Incident Center lifecycle store, diagnostic reports, and authenticated read API."""
import asyncio
from datetime import datetime, timezone
import json
import re
import time
from uuid import uuid4

from fastapi import Request

from .infrastructure import classify_infrastructure
from .nexus_recovery import CORE, REMOTE, host_data, overview as recovery_overview

LIFECYCLE_STATES = ("active", "recovering", "action_required", "resolved", "unknown_or_stale")
OPEN_STATES = ("active", "recovering", "action_required", "unknown_or_stale")
MAX_RESOLVED_INCIDENTS = 500
MAX_INCIDENT_EVENTS = 2000
RETENTION_SECONDS = 30 * 86400

COMPONENT_HOSTS = {
    "sonarr": "FILES",
    "radarr": "FILES",
    "prowlarr": "FILES",
    "qbittorrent": "FILES",
    "flaresolverr": "ASTRA-CORE",
    "adguard-dns": "FILES",
    "gluetun": "FILES",
    "plex": "ASTRA-CORE",
    "files-host": "FILES",
    "music-assistant": "FILES",
    "astra-2-ollama": "ASTRA-2",
    "speech": "CORE",
    "core-service": "CORE",
    "core-readiness": "CORE",
    "core-database": "CORE",
    "nexus-backend": "CORE",
    "encrypted-backup": "CORE",
    "home-assistant": "ASTRA-CORE",
    "matter-server": "ASTRA-CORE",
    "mosquitto": "ASTRA-CORE",
    "govee2mqtt": "ASTRA-CORE",
    "maintainerr": "ASTRA-CORE",
    "ATLAS": "ATLAS",
    "SOVEREIGN": "SOVEREIGN",
    "nexus-tunnel": "ASTRA-2",
    "nexus-kiosk": "ASTRA-2",
    "core-link": "ASTRA-2",
    "ollama": "ASTRA-2",
    "gpu-route": "ASTRA-2",
    "disk-capacity": "Host",
}

AFFECTED_FUNCTIONALITY = {
    "sonarr": "TV episode tracking and automated acquisition",
    "radarr": "Movie tracking and automated acquisition",
    "prowlarr": "Indexer aggregation and *arr search sync",
    "qbittorrent": "VPN-isolated torrent downloads",
    "flaresolverr": "Cloudflare challenge solving for indexers",
    "adguard-dns": "FILES DNS resolution",
    "gluetun": "VPN tunnel and kill-switch network namespace",
    "plex": "Media library metadata and streaming",
    "files-host": "NAS memory, swap, CPU, and disk I/O headroom",
    "music-assistant": "Household music playback and providers",
    "astra-2-ollama": "Primary GPU local AI inference",
    "ollama": "Primary GPU local AI inference",
    "gpu-route": "GPU inference routing (CPU fallback available)",
    "speech": "Kokoro text-to-speech synthesis",
    "core-service": "ASTRA Core API service",
    "core-readiness": "ASTRA Core database and readiness",
    "core-database": "ASTRA Core SQLite storage",
    "nexus-backend": "NEXUS administration backend",
    "nexus-tunnel": "NEXUS loopback SSH tunnel",
    "nexus-kiosk": "ASTRA-2 fullscreen NEXUS kiosk",
    "core-link": "ASTRA-2 to CORE connectivity",
    "home-assistant": "Smart home state and SENTINEL sound triggers",
    "encrypted-backup": "Encrypted NAS backup publication",
    "ATLAS": "Upstairs terminal heartbeat and availability",
    "SOVEREIGN": "Downstairs terminal heartbeat and availability",
    "disk-capacity": "Host root filesystem capacity",
}

MAX_REPORT_CHARS = 32768

SECRET_PATTERN = re.compile(
    r"(?i)(?:api[_-]?key|apikey|token|password|passwd|secret|authorization|cookie|set-cookie|x-api-key|x-plex-token|x-astra-terminal-secret|sid)\s*[:=]\s*[^\s,;]+"
)
BEARER_PATTERN = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{6,}")
CRED_URL_PATTERN = re.compile(r"(https?://)([^/@\s]+:[^/@\s]+)(@)")
QUERY_SECRET_PATTERN = re.compile(r"(?i)([?&](?:api[_-]?key|apikey|token|x-plex-token|secret|password|sid)=)[^&\s]+")
PEM_PATTERN = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----")


def redact_report_text(text):
    if not text:
        return ""
    cleaned = PEM_PATTERN.sub("[REDACTED_PRIVATE_KEY]", str(text))
    cleaned = CRED_URL_PATTERN.sub(r"\1[REDACTED]\3", cleaned)
    cleaned = QUERY_SECRET_PATTERN.sub(r"\1[REDACTED]", cleaned)
    cleaned = BEARER_PATTERN.sub("Bearer [REDACTED]", cleaned)
    cleaned = SECRET_PATTERN.sub("[REDACTED]", cleaned)
    return cleaned


def _utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _parse_ts(value):
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str) and value:
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
        except ValueError:
            return None
    return None


def _iso_from_epoch(value):
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(float(value), tz=timezone.utc).isoformat(timespec="seconds")
    if isinstance(value, str) and value:
        return value
    return _utc_now()


def _sanitize_text(text):
    if not text:
        return ""
    return redact_report_text(text)[:400]


def _sanitize_list(items):
    return [_sanitize_text(item) for item in (items or ()) if item]


def _component_host(component_id, fallback_host="CORE"):
    if component_id in COMPONENT_HOSTS:
        return COMPONENT_HOSTS[component_id]
    return "ASTRA-2" if fallback_host == "astra-2" else "CORE"


def _functionality(component_id, category):
    base = AFFECTED_FUNCTIONALITY.get(component_id, f"{component_id} operations")
    if category == "stale_or_unknown_telemetry":
        return f"Health visibility for {base}"
    return base


def _derive_state(category, severity, auto_recovery, recovery_attempts, escalation_result=None, component_id=None):
    if category == "stale_or_unknown_telemetry":
        return "unknown_or_stale"
    outcomes = {str(item.get("outcome", "")).lower() for item in recovery_attempts if isinstance(item, dict)}
    if escalation_result == "native-grace-period" or outcomes & {"restarted", "attempted", "in_progress", "started"}:
        return "recovering"
    if auto_recovery and not (outcomes & {"failed", "exhausted", "retry-limit", "operation-failed", "verification-failed"}):
        return "recovering"
    if component_id == "files-host" and severity != "critical":
        return "active"
    if (outcomes & {"failed", "exhausted", "retry-limit", "operation-failed", "verification-failed"} or
            category in {"auth_required_or_rejected", "configuration_problem", "vpn_unavailable"} or
            escalation_result in {"native-owner-attention", "diagnostic-only", "automation-not-authorized", "no-executor-authorized"} or
            (severity == "critical" and not auto_recovery)):
        return "action_required"
    return "active"


def _infra_observations(infra_rows):
    """Build normalized incident observations from infrastructure.snapshot() rows."""
    classified = classify_infrastructure(infra_rows)
    by_id = {row.get("id"): row for row in infra_rows if isinstance(row, dict) and row.get("id")}
    observed = {}
    for item in classified:
        cid = item["component_id"]
        category = item["category"]
        row = by_id.get(cid, {})
        obs = row.get("observations", {})
        host = _component_host(cid)
        attempts = []
        rec = item.get("recovery") or obs.get("recovery")
        if isinstance(rec, dict) and rec:
            attempts.append({
                "owner": "FILES watchdog",
                "outcome": rec.get("outcome", "observed"),
                "attempts": rec.get("attempts"),
                "checked": rec.get("checked"),
                "reason": _sanitize_text(rec.get("reason")),
                "action": _sanitize_text(rec.get("action")),
                "remaining_failure": _sanitize_text(rec.get("remaining_failure")),
            })
        elif cid == "qbittorrent":
            for detail in row.get("details", ()):
                low = str(detail).lower()
                if "recovered qbittorrent" in low:
                    attempts.append({"owner": "FILES watchdog", "outcome": "recovered"})
                elif "exhausted its recovery attempts" in low:
                    attempts.append({"owner": "FILES watchdog", "outcome": "retry-limit"})
                elif "recovery is cooling down" in low:
                    attempts.append({"owner": "FILES watchdog", "outcome": "in_progress"})
                elif "start attempt failed" in low or "did not verify after startup" in low:
                    attempts.append({"owner": "FILES watchdog", "outcome": "failed"})

        state = _derive_state(category, item["severity"], item.get("auto_recovery_appropriate", False), attempts, component_id=cid)
        dedup_key = f"{host}:{cid}:{category}"
        observed[dedup_key] = {
            "dedup_key": dedup_key,
            "component_id": cid,
            "affected_component": item["affected_component"],
            "host": host,
            "category": category,
            "category_label": item["category_label"],
            "severity": item["severity"],
            "state": state,
            "observed_at": row.get("checked") or _utc_now(),
            "last_successful_observation": item.get("last_successful_observation"),
            "observed_failure": _sanitize_text(item["observed_failure"]),
            "cause": _sanitize_text(item["known_or_suspected_cause"]),
            "affected_functionality": _functionality(cid, category),
            "related_dependencies": list(item.get("affected_dependencies", ())),
            "recovery_eligible": bool(item.get("auto_recovery_appropriate", False)),
            "recovery_attempts": attempts,
            "recommended_action": _sanitize_text(item["recommended_action"]),
            "supporting_evidence": _sanitize_list(item.get("supporting_evidence")),
        }

    healthy_components = {
        row["id"]: row.get("checked") or _utc_now()
        for row in infra_rows
        if isinstance(row, dict) and row.get("id") and row.get("status") == "operational" and row.get("freshness") == "current"
    }
    return observed, healthy_components, set(by_id.keys())


def _watchdog_observations(hosts_data):
    """Build normalized incident observations from CORE and ASTRA-2 watchdog records."""
    observed = {}
    healthy = {}
    covered_components = set()
    for host_entry in hosts_data:
        host_key = host_entry.get("host", CORE)
        host_label = "ASTRA-2" if host_key == "astra-2" else "CORE"
        services = {svc["service"]: svc for svc in host_entry.get("services", []) if isinstance(svc, dict) and svc.get("service")}
        executions = host_entry.get("executions", [])
        stale_host = bool(host_entry.get("stale"))

        for svc_name, svc in services.items():
            covered_components.add(svc_name)
            if svc.get("state") == "operational" and not svc.get("incident") and not stale_host:
                healthy[svc_name] = _iso_from_epoch(svc.get("checked"))

        if stale_host and host_entry.get("last_check"):
            dedup_key = f"{host_label}:watchdog:{host_key}:stale_or_unknown_telemetry"
            observed[dedup_key] = {
                "dedup_key": dedup_key,
                "component_id": f"{host_key}-watchdog",
                "affected_component": f"{host_label} Watchdog",
                "host": host_label,
                "category": "stale_or_unknown_telemetry",
                "category_label": "Stale or unknown telemetry",
                "severity": "warning",
                "state": "unknown_or_stale",
                "observed_at": _iso_from_epoch(host_entry.get("last_check")),
                "last_successful_observation": _iso_from_epoch(host_entry.get("last_check")),
                "observed_failure": f"{host_label} watchdog telemetry is stale.",
                "cause": "Watchdog snapshot exceeded its freshness window.",
                "affected_functionality": f"Host health visibility for {host_label}",
                "related_dependencies": [],
                "recovery_eligible": False,
                "recovery_attempts": [],
                "recommended_action": f"Check the watchdog timer and snapshot sync for {host_label}.",
                "supporting_evidence": ["watchdog_stale=true"],
            }

        for inc in host_entry.get("incidents", []):
            if inc.get("closed") is not None:
                continue
            svc_name = inc.get("service", "")
            # Avoid duplicating services already classified in richer detail by infrastructure.snapshot()
            if svc_name in {"sonarr", "radarr", "prowlarr", "qbittorrent", "music-assistant", "plex",
                            "flaresolverr", "adguard-dns", "gluetun", "astra-2-ollama", "speech"}:
                continue
            evidence = inc.get("evidence") if isinstance(inc.get("evidence"), dict) else {}
            esc_result = evidence.get("result")
            svc_row = services.get(svc_name, {})
            svc_state = svc_row.get("state") or evidence.get("state") or "degraded"
            if svc_state == "unknown":
                category, severity = "stale_or_unknown_telemetry", "warning"
            elif esc_result == "dependency-unavailable":
                category, severity = "shared_dependency_unavailable", "warning"
            elif svc_state == "offline":
                category, severity = "service_offline", "critical"
            else:
                category, severity = "api_unhealthy", "warning"
            proc_id = evidence.get("procedure")
            attempts = [
                {
                    "owner": evidence.get("owner") or "Recovery Library",
                    "procedure": proc_id,
                    "outcome": ex.get("report", {}).get("status", "executed") if isinstance(ex.get("report"), dict) else "executed",
                    "attempts": ex.get("attempts"),
                    "started": _iso_from_epoch(ex.get("started")),
                }
                for ex in executions
                if proc_id and ex.get("procedure") == proc_id
            ][:5]
            eligible = bool(evidence.get("eligible") and evidence.get("authorized"))
            state = _derive_state(category, severity, eligible, attempts, escalation_result=esc_result)
            comp_host = _component_host(svc_name, host_key)
            dedup_key = f"{comp_host}:{svc_name}:{category}"
            deps = list(evidence.get("blocked_by", ())) if isinstance(evidence.get("blocked_by"), list) else []
            observed[dedup_key] = {
                "dedup_key": dedup_key,
                "component_id": svc_name,
                "affected_component": svc_name,
                "host": comp_host,
                "category": category,
                "category_label": "Watchdog incident",
                "severity": severity,
                "state": state,
                "observed_at": _iso_from_epoch(inc.get("updated") or inc.get("opened")),
                "last_successful_observation": healthy.get(svc_name),
                "observed_failure": _sanitize_text(f"{svc_name} reported {svc_state} by {host_label} watchdog."),
                "cause": _sanitize_text(f"Watchdog escalation result: {esc_result or 'unclassified'}."),
                "affected_functionality": _functionality(svc_name, category),
                "related_dependencies": deps,
                "recovery_eligible": eligible,
                "recovery_attempts": attempts,
                "recommended_action": _sanitize_text(
                    "Allow native owner grace period to complete." if state == "recovering"
                    else f"Inspect {svc_name} on {comp_host} and run Recovery Library diagnostics if needed."
                ),
                "supporting_evidence": _sanitize_list([
                    f"host={host_key}",
                    f"state={svc_state}",
                    f"consecutive_failures={evidence.get('consecutive_failures')}",
                    f"escalation={esc_result}" if esc_result else "",
                ]),
            }
    return observed, healthy, covered_components


INCIDENT_LOG_SOURCES = {
    "sonarr": "sonarr",
    "radarr": "radarr",
    "prowlarr": "prowlarr",
    "qbittorrent": "qbittorrent",
    "flaresolverr": "flaresolverr",
    "adguard-dns": "adguard-primary",
    "gluetun": "gluetun",
    "plex": "plex",
    "music-assistant": "music-assistant",
    "home-assistant": "home-assistant",
    "matter-server": "matter-server",
    "mosquitto": "mosquitto",
    "govee2mqtt": "govee2mqtt",
    "maintainerr": "maintainerr",
    "core-service": "astra-core",
    "nexus-backend": "astra-core",
    "ollama": "ollama-gpu",
    "astra-2-ollama": "ollama-gpu",
}

INCIDENT_CONFIG_IDS = {
    "home-assistant": "ha-config",
    "core-service": "astra-core-unit",
    "nexus-backend": "astra-core-unit",
    "encrypted-backup": "backup-timer",
    "sonarr": "docker-compose",
    "radarr": "docker-compose",
    "prowlarr": "docker-compose",
    "qbittorrent": "docker-compose",
    "gluetun": "docker-compose",
    "flaresolverr": "docker-compose",
    "maintainerr": "docker-compose",
    "matter-server": "docker-compose",
    "mosquitto": "docker-compose",
    "govee2mqtt": "docker-compose",
}

RETRYABLE_COMPONENTS = {
    "sonarr", "radarr", "prowlarr", "qbittorrent", "gluetun", "flaresolverr",
    "adguard-dns", "plex", "music-assistant", "home-assistant", "matter-server",
    "mosquitto", "govee2mqtt", "maintainerr", "ollama", "astra-2-ollama",
}


def _contextual_controls(component_id):
    return {
        "log_source": INCIDENT_LOG_SOURCES.get(component_id),
        "config_id": INCIDENT_CONFIG_IDS.get(component_id),
        "can_retry": component_id in RETRYABLE_COMPONENTS,
        "service_detail_id": component_id,
    }


class IncidentStore:
    """Persistent, deduplicated, bounded incident lifecycle manager backed by AdminStore SQLite."""

    def __init__(self, store, monitor=None):
        self.store = store
        self.monitor = monitor
        self._init_operator_tables()

    def _init_operator_tables(self):
        with self.store.connection() as db:
            db.execute(
                """CREATE TABLE IF NOT EXISTS incident_operator_state (
                    incident_id TEXT PRIMARY KEY,
                    acknowledged INTEGER NOT NULL DEFAULT 0,
                    acknowledged_at TEXT,
                    acknowledged_by TEXT,
                    snoozed_until TEXT,
                    manual_resolution_note TEXT,
                    resolved_by TEXT,
                    updated_at TEXT NOT NULL
                )"""
            )
            db.execute(
                """CREATE TABLE IF NOT EXISTS incident_action_runs (
                    run_id TEXT PRIMARY KEY,
                    incident_id TEXT NOT NULL,
                    action_type TEXT NOT NULL,
                    status TEXT NOT NULL,
                    verified INTEGER NOT NULL DEFAULT 0,
                    summary TEXT NOT NULL,
                    details_json TEXT,
                    actor TEXT,
                    started_at TEXT NOT NULL,
                    finished_at TEXT
                )"""
            )
            db.execute(
                "CREATE INDEX IF NOT EXISTS idx_incident_action_runs_inc ON incident_action_runs(incident_id, started_at DESC)"
            )

    def sync(self, infra_rows=None, hosts_data=None, now=None):
        """Reconcile current infrastructure and watchdog observations into persistent incidents."""
        now_iso = _iso_from_epoch(now) if now is not None else _utc_now()
        now_epoch = _parse_ts(now_iso) or time.time()

        if infra_rows is None:
            infra_rows = self.monitor.snapshot() if self.monitor else []
        if hosts_data is None:
            hosts_data = [
                host_data(self.store.path.with_name("core-recovery-history.sqlite3"), CORE),
                host_data(REMOTE, "astra-2"),
            ]

        infra_obs, infra_healthy, infra_covered = _infra_observations(infra_rows)
        wd_obs, wd_healthy, wd_covered = _watchdog_observations(hosts_data)

        observed = {**wd_obs, **infra_obs}
        healthy = {**wd_healthy, **infra_healthy}
        covered_components = wd_covered | infra_covered

        with self.store.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            open_rows = [
                dict(row) for row in db.execute(
                    "SELECT * FROM incidents WHERE state != 'resolved'"
                ).fetchall()
            ]
            open_by_key = {row["dedup_key"]: row for row in open_rows}

            # 1. Open or update deduplicated incidents
            active_incident_ids = {}
            for dedup_key, obs in observed.items():
                existing = open_by_key.get(dedup_key)
                if existing is None:
                    incident_id = "inc-" + uuid4().hex[:16]
                    seq = 1
                    event_id = f"{incident_id}:{seq}"
                    last_ok = obs["last_successful_observation"] or healthy.get(obs["component_id"])
                    record = {
                        "incident_id": incident_id,
                        "dedup_key": dedup_key,
                        "component_id": obs["component_id"],
                        "affected_component": obs["affected_component"],
                        "host": obs["host"],
                        "category": obs["category"],
                        "category_label": obs["category_label"],
                        "severity": obs["severity"],
                        "state": obs["state"],
                        "first_detected_at": obs["observed_at"],
                        "last_observed_at": obs["observed_at"],
                        "last_successful_observation": last_ok,
                        "observed_failure": obs["observed_failure"],
                        "cause": obs["cause"],
                        "affected_functionality": obs["affected_functionality"],
                        "related_dependencies": obs["related_dependencies"],
                        "related_dependency_incidents": [],
                        "recovery_eligible": bool(obs["recovery_eligible"]),
                        "recovery_attempts": obs["recovery_attempts"],
                        "recommended_action": obs["recommended_action"],
                        "supporting_evidence": obs["supporting_evidence"],
                        "resolved_at": None,
                        "occurrence_count": 1,
                        "event_seq": seq,
                        "latest_event_id": event_id,
                    }
                    db.execute(
                        """INSERT INTO incidents(
                            incident_id, dedup_key, component_id, host, category, severity, state,
                            first_detected_at, last_observed_at, resolved_at, occurrence_count,
                            event_seq, latest_event_id, payload
                        ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                        (
                            incident_id, dedup_key, obs["component_id"], obs["host"], obs["category"],
                            obs["severity"], obs["state"], obs["observed_at"], obs["observed_at"],
                            None, 1, seq, event_id, json.dumps(record, sort_keys=True),
                        ),
                    )
                    self._append_event(db, event_id, incident_id, "incident.opened", None, obs["state"], record, now_iso)
                    active_incident_ids[obs["component_id"]] = active_incident_ids.get(obs["component_id"], []) + [incident_id]
                else:
                    payload = json.loads(existing["payload"])
                    old_state = existing["state"]
                    old_sev = existing["severity"]
                    new_state = obs["state"]
                    new_sev = obs["severity"]
                    seq = int(existing["event_seq"])
                    event_id = existing["latest_event_id"]
                    occ = int(existing["occurrence_count"]) + 1
                    last_ok = obs["last_successful_observation"] or payload.get("last_successful_observation") or healthy.get(obs["component_id"])
                    payload.update({
                        "severity": new_sev,
                        "state": new_state,
                        "last_observed_at": obs["observed_at"],
                        "last_successful_observation": last_ok,
                        "observed_failure": obs["observed_failure"],
                        "cause": obs["cause"],
                        "affected_functionality": obs["affected_functionality"],
                        "related_dependencies": obs["related_dependencies"],
                        "recovery_eligible": bool(obs["recovery_eligible"]),
                        "recovery_attempts": obs["recovery_attempts"] or payload.get("recovery_attempts", []),
                        "recommended_action": obs["recommended_action"],
                        "supporting_evidence": obs["supporting_evidence"],
                        "occurrence_count": occ,
                    })
                    if new_state != old_state or new_sev != old_sev:
                        seq += 1
                        event_id = f"{existing['incident_id']}:{seq}"
                        payload["event_seq"] = seq
                        payload["latest_event_id"] = event_id
                        ev_type = "incident.state_changed" if new_state != old_state else "incident.severity_changed"
                        self._append_event(db, event_id, existing["incident_id"], ev_type, old_state, new_state, payload, now_iso)
                    db.execute(
                        """UPDATE incidents SET severity=?, state=?, last_observed_at=?, occurrence_count=?,
                           event_seq=?, latest_event_id=?, payload=? WHERE incident_id=?""",
                        (new_sev, new_state, obs["observed_at"], occ, seq, event_id,
                         json.dumps(payload, sort_keys=True), existing["incident_id"]),
                    )
                    active_incident_ids[obs["component_id"]] = active_incident_ids.get(obs["component_id"], []) + [existing["incident_id"]]

            # 2. Resolve open incidents whose failure is no longer present while component is covered/healthy
            for dedup_key, existing in open_by_key.items():
                if dedup_key in observed:
                    continue
                cid = existing["component_id"]
                if cid not in covered_components and cid not in healthy:
                    continue
                # Only resolve if component is observed healthy OR another classification for the same component
                # replaced it (meaning this specific failure mode cleared).
                still_unhealthy_other = any(k.startswith(f"{existing['host']}:{cid}:") for k in observed)
                if cid not in healthy and not still_unhealthy_other:
                    continue
                payload = json.loads(existing["payload"])
                old_state = existing["state"]
                seq = int(existing["event_seq"]) + 1
                event_id = f"{existing['incident_id']}:{seq}"
                resolved_ts = healthy.get(cid) or now_iso
                payload.update({
                    "state": "resolved",
                    "resolved_at": resolved_ts,
                    "last_observed_at": now_iso,
                    "last_successful_observation": healthy.get(cid) or payload.get("last_successful_observation"),
                    "event_seq": seq,
                    "latest_event_id": event_id,
                })
                db.execute(
                    """UPDATE incidents SET state='resolved', resolved_at=?, last_observed_at=?,
                       event_seq=?, latest_event_id=?, payload=? WHERE incident_id=?""",
                    (resolved_ts, now_iso, seq, event_id, json.dumps(payload, sort_keys=True), existing["incident_id"]),
                )
                self._append_event(db, event_id, existing["incident_id"], "incident.resolved", old_state, "resolved", payload, now_iso)

            # 3. Correlate related dependency incident IDs across open incidents
            still_open = [
                dict(row) for row in db.execute(
                    "SELECT incident_id, component_id, payload FROM incidents WHERE state != 'resolved'"
                ).fetchall()
            ]
            by_comp = {}
            for row in still_open:
                by_comp.setdefault(row["component_id"], []).append(row["incident_id"])
            for row in still_open:
                payload = json.loads(row["payload"])
                dep_incidents = []
                for dep in payload.get("related_dependencies", ()):
                    dep_incidents.extend(by_comp.get(dep, ()))
                dep_incidents = sorted(set(dep_incidents) - {row["incident_id"]})
                if dep_incidents != payload.get("related_dependency_incidents", []):
                    payload["related_dependency_incidents"] = dep_incidents
                    db.execute(
                        "UPDATE incidents SET payload=? WHERE incident_id=?",
                        (json.dumps(payload, sort_keys=True), row["incident_id"]),
                    )

            # 4. Enforce bounded retention
            cutoff_iso = _iso_from_epoch(now_epoch - RETENTION_SECONDS)
            db.execute("DELETE FROM incidents WHERE state='resolved' AND resolved_at < ?", (cutoff_iso,))
            db.execute(
                """DELETE FROM incidents WHERE state='resolved' AND incident_id NOT IN (
                    SELECT incident_id FROM incidents WHERE state='resolved'
                    ORDER BY resolved_at DESC LIMIT ?
                )""",
                (MAX_RESOLVED_INCIDENTS,),
            )
            db.execute("DELETE FROM incident_events WHERE created_at < ?", (cutoff_iso,))
            db.execute(
                """DELETE FROM incident_events WHERE seq NOT IN (
                    SELECT seq FROM incident_events ORDER BY seq DESC LIMIT ?
                )""",
                (MAX_INCIDENT_EVENTS,),
            )

    @staticmethod
    def _append_event(db, event_id, incident_id, event_type, from_state, to_state, payload, created_at):
        event_payload = {
            "event_id": event_id,
            "incident_id": incident_id,
            "dedup_key": payload.get("dedup_key"),
            "event_type": event_type,
            "from_state": from_state,
            "to_state": to_state,
            "component_id": payload["component_id"],
            "affected_component": payload["affected_component"],
            "host": payload["host"],
            "category": payload["category"],
            "severity": payload["severity"],
            "observed_failure": payload["observed_failure"],
            "recommended_action": payload["recommended_action"],
            "created_at": created_at,
        }
        db.execute(
            """INSERT OR IGNORE INTO incident_events(
                event_id, incident_id, event_type, from_state, to_state, severity, created_at, payload
            ) VALUES(?,?,?,?,?,?,?,?)""",
            (event_id, incident_id, event_type, from_state, to_state, payload["severity"],
             created_at, json.dumps(event_payload, sort_keys=True)),
        )

    def _enrich_items(self, db, items):
        if not items:
            return items
        ids = [it["incident_id"] for it in items]
        placeholders = ",".join("?" for _ in ids)
        op_rows = {
            r["incident_id"]: dict(r)
            for r in db.execute(
                f"SELECT * FROM incident_operator_state WHERE incident_id IN ({placeholders})", ids
            ).fetchall()
        }
        runs_by_inc = {}
        for r in db.execute(
            f"SELECT * FROM incident_action_runs WHERE incident_id IN ({placeholders}) ORDER BY started_at DESC",
            ids,
        ).fetchall():
            d = dict(r)
            d["verified"] = bool(d.get("verified"))
            if d.get("details_json"):
                try:
                    d["details"] = json.loads(d["details_json"])
                except Exception:
                    d["details"] = {}
            else:
                d["details"] = {}
            d.pop("details_json", None)
            runs_by_inc.setdefault(d["incident_id"], []).append(d)
        now_ep = time.time()
        enriched = []
        for it in items:
            iid = it["incident_id"]
            op = op_rows.get(iid, {})
            snoozed_until = op.get("snoozed_until")
            snooze_ep = _parse_ts(snoozed_until) if snoozed_until else None
            is_snoozed = bool(snooze_ep and snooze_ep > now_ep and it.get("state") != "resolved")
            enriched.append({
                **it,
                "acknowledged": bool(op.get("acknowledged")),
                "acknowledged_at": op.get("acknowledged_at"),
                "acknowledged_by": op.get("acknowledged_by"),
                "snoozed_until": snoozed_until if is_snoozed else None,
                "is_snoozed": is_snoozed,
                "manual_resolution_note": op.get("manual_resolution_note"),
                "resolved_by": op.get("resolved_by"),
                "action_runs": runs_by_inc.get(iid, [])[:15],
                "contextual_controls": _contextual_controls(it.get("component_id", "")),
            })
        return enriched

    def list_incidents(self, include_resolved=False, state=None, host=None, limit=100):
        limit = max(1, min(int(limit), 200))
        clauses = []
        params = []
        if state:
            if state not in LIFECYCLE_STATES:
                raise ValueError("Invalid incident state.")
            clauses.append("state=?")
            params.append(state)
        elif not include_resolved:
            clauses.append("state != 'resolved'")
        if host:
            clauses.append("host=?")
            params.append(host)
        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        with self.store.connection() as db:
            rows = db.execute(
                f"SELECT payload FROM incidents {where} ORDER BY last_observed_at DESC LIMIT ?",
                (*params, limit),
            ).fetchall()
            counts = {
                row["state"]: row["n"]
                for row in db.execute("SELECT state, count(*) AS n FROM incidents GROUP BY state").fetchall()
            }
            sev_counts = {
                row["severity"]: row["n"]
                for row in db.execute("SELECT severity, count(*) AS n FROM incidents WHERE state != 'resolved' GROUP BY severity").fetchall()
            }
            items = self._enrich_items(db, [json.loads(row["payload"]) for row in rows])
        sev_order = {"critical": 0, "warning": 1, "info": 2}
        items.sort(key=lambda i: (i["state"] == "resolved", bool(i.get("is_snoozed")), sev_order.get(i["severity"], 9), i["affected_component"]))
        return {
            "incidents": items,
            "summary": {
                "open": sum(counts.get(s, 0) for s in OPEN_STATES),
                "by_state": {s: counts.get(s, 0) for s in LIFECYCLE_STATES},
                "open_by_severity": {s: sev_counts.get(s, 0) for s in ("critical", "warning", "info")},
            },
        }

    def list_history(self, limit=50):
        limit = max(1, min(int(limit), 200))
        with self.store.connection() as db:
            rows = db.execute(
                "SELECT payload FROM incidents WHERE state='resolved' ORDER BY resolved_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
            items = self._enrich_items(db, [json.loads(row["payload"]) for row in rows])
        return {"incidents": items}

    def get_incident(self, incident_id):
        with self.store.connection() as db:
            row = db.execute("SELECT payload FROM incidents WHERE incident_id=?", (incident_id,)).fetchone()
            if not row:
                return None
            item = self._enrich_items(db, [json.loads(row["payload"])])[0]
            events = [
                {"seq": ev["seq"], **json.loads(ev["payload"])}
                for ev in db.execute(
                    "SELECT seq, payload FROM incident_events WHERE incident_id=? ORDER BY seq ASC LIMIT 100",
                    (incident_id,),
                ).fetchall()
            ]
            related = []
            dep_ids = item.get("related_dependency_incidents", [])
            if dep_ids:
                placeholders = ",".join("?" for _ in dep_ids)
                for dep_row in db.execute(
                    f"SELECT payload FROM incidents WHERE incident_id IN ({placeholders})",
                    dep_ids,
                ).fetchall():
                    dep_data = json.loads(dep_row["payload"])
                    related.append({
                        "incident_id": dep_data["incident_id"],
                        "component_id": dep_data["component_id"],
                        "affected_component": dep_data["affected_component"],
                        "state": dep_data["state"],
                        "severity": dep_data["severity"],
                        "category": dep_data["category"],
                    })
        return {**item, "events": events, "related_incidents": related}

    def record_action_run(self, incident_id, action_type, status, verified, summary, details=None, actor="admin"):
        now_iso = _utc_now()
        run_id = "run-" + uuid4().hex[:12]
        clean_summary = _sanitize_text(summary)
        details_str = redact_report_text(json.dumps(details or {}, sort_keys=True))[:4000]
        with self.store.connection() as db:
            db.execute(
                """INSERT INTO incident_action_runs(
                    run_id, incident_id, action_type, status, verified, summary, details_json, actor, started_at, finished_at
                ) VALUES(?,?,?,?,?,?,?,?,?,?)""",
                (run_id, incident_id, action_type, status, 1 if verified else 0, clean_summary, details_str, actor, now_iso, now_iso),
            )
        return {
            "run_id": run_id,
            "incident_id": incident_id,
            "action_type": action_type,
            "status": status,
            "verified": bool(verified),
            "summary": clean_summary,
            "details": details or {},
            "actor": actor,
            "started_at": now_iso,
            "finished_at": now_iso,
        }

    def list_action_runs(self, incident_id, limit=50):
        with self.store.connection() as db:
            rows = db.execute(
                "SELECT * FROM incident_action_runs WHERE incident_id=? ORDER BY started_at DESC LIMIT ?",
                (incident_id, max(1, min(int(limit), 100))),
            ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["verified"] = bool(d.get("verified"))
            try:
                d["details"] = json.loads(d.get("details_json") or "{}")
            except Exception:
                d["details"] = {}
            d.pop("details_json", None)
            out.append(d)
        return out

    def acknowledge(self, incident_id, actor="admin"):
        now_iso = _utc_now()
        with self.store.connection() as db:
            row = db.execute("SELECT * FROM incidents WHERE incident_id=?", (incident_id,)).fetchone()
            if not row:
                return None
            payload = json.loads(row["payload"])
            seq = int(row["event_seq"]) + 1
            event_id = f"{incident_id}:{seq}"
            payload["event_seq"] = seq
            payload["latest_event_id"] = event_id
            db.execute(
                """INSERT INTO incident_operator_state(incident_id, acknowledged, acknowledged_at, acknowledged_by, updated_at)
                   VALUES(?,1,?,?,?)
                   ON CONFLICT(incident_id) DO UPDATE SET
                     acknowledged=1, acknowledged_at=excluded.acknowledged_at, acknowledged_by=excluded.acknowledged_by, updated_at=excluded.updated_at""",
                (incident_id, now_iso, actor, now_iso),
            )
            db.execute("UPDATE incidents SET event_seq=?, latest_event_id=?, payload=? WHERE incident_id=?",
                       (seq, event_id, json.dumps(payload, sort_keys=True), incident_id))
            self._append_event(db, event_id, incident_id, "incident.acknowledged", row["state"], row["state"], payload, now_iso)
        self.record_action_run(incident_id, "acknowledge", "completed", True, f"Incident acknowledged by {actor}.", actor=actor)
        return self.get_incident(incident_id)

    def snooze(self, incident_id, minutes=60, actor="admin"):
        mins = max(5, min(int(minutes), 10080))
        now_iso = _utc_now()
        until_iso = _iso_from_epoch(time.time() + mins * 60)
        with self.store.connection() as db:
            row = db.execute("SELECT * FROM incidents WHERE incident_id=?", (incident_id,)).fetchone()
            if not row:
                return None
            payload = json.loads(row["payload"])
            seq = int(row["event_seq"]) + 1
            event_id = f"{incident_id}:{seq}"
            payload["event_seq"] = seq
            payload["latest_event_id"] = event_id
            db.execute(
                """INSERT INTO incident_operator_state(incident_id, snoozed_until, updated_at)
                   VALUES(?,?,?)
                   ON CONFLICT(incident_id) DO UPDATE SET
                     snoozed_until=excluded.snoozed_until, updated_at=excluded.updated_at""",
                (incident_id, until_iso, now_iso),
            )
            db.execute("UPDATE incidents SET event_seq=?, latest_event_id=?, payload=? WHERE incident_id=?",
                       (seq, event_id, json.dumps(payload, sort_keys=True), incident_id))
            self._append_event(db, event_id, incident_id, "incident.snoozed", row["state"], row["state"], payload, now_iso)
        self.record_action_run(incident_id, "snooze", "completed", True, f"Snoozed for {mins}m until {until_iso}.", {"minutes": mins, "snoozed_until": until_iso}, actor=actor)
        return self.get_incident(incident_id)

    def unsnooze(self, incident_id, actor="admin"):
        now_iso = _utc_now()
        with self.store.connection() as db:
            row = db.execute("SELECT * FROM incidents WHERE incident_id=?", (incident_id,)).fetchone()
            if not row:
                return None
            db.execute(
                """INSERT INTO incident_operator_state(incident_id, snoozed_until, updated_at)
                   VALUES(?,NULL,?)
                   ON CONFLICT(incident_id) DO UPDATE SET snoozed_until=NULL, updated_at=excluded.updated_at""",
                (incident_id, now_iso),
            )
        self.record_action_run(incident_id, "unsnooze", "completed", True, "Snooze cleared by operator.", actor=actor)
        return self.get_incident(incident_id)

    def manual_resolve(self, incident_id, note, actor="admin"):
        clean_note = _sanitize_text((note or "").strip())
        if not clean_note:
            raise ValueError("A manual resolution note is required.")
        now_iso = _utc_now()
        with self.store.connection() as db:
            row = db.execute("SELECT * FROM incidents WHERE incident_id=?", (incident_id,)).fetchone()
            if not row:
                return None
            payload = json.loads(row["payload"])
            old_state = row["state"]
            seq = int(row["event_seq"]) + 1
            event_id = f"{incident_id}:{seq}"
            payload.update({
                "state": "resolved",
                "resolved_at": now_iso,
                "last_observed_at": now_iso,
                "event_seq": seq,
                "latest_event_id": event_id,
            })
            db.execute(
                """INSERT INTO incident_operator_state(incident_id, manual_resolution_note, resolved_by, snoozed_until, updated_at)
                   VALUES(?,?,?,NULL,?)
                   ON CONFLICT(incident_id) DO UPDATE SET
                     manual_resolution_note=excluded.manual_resolution_note,
                     resolved_by=excluded.resolved_by,
                     snoozed_until=NULL,
                     updated_at=excluded.updated_at""",
                (incident_id, clean_note, actor, now_iso),
            )
            db.execute(
                """UPDATE incidents SET state='resolved', resolved_at=?, last_observed_at=?,
                   event_seq=?, latest_event_id=?, payload=? WHERE incident_id=?""",
                (now_iso, now_iso, seq, event_id, json.dumps(payload, sort_keys=True), incident_id),
            )
            self._append_event(db, event_id, incident_id, "incident.manually_resolved", old_state, "resolved", payload, now_iso)
        self.record_action_run(incident_id, "manual_resolve", "resolved", True, f"Manually resolved: {clean_note}", {"note": clean_note}, actor=actor)
        return self.get_incident(incident_id)

    def list_events(self, since_seq=0, limit=100):
        limit = max(1, min(int(limit), 500))
        since_seq = max(0, int(since_seq))
        with self.store.connection() as db:
            rows = db.execute(
                "SELECT seq, payload FROM incident_events WHERE seq > ? ORDER BY seq ASC LIMIT ?",
                (since_seq, limit),
            ).fetchall()
        events = [{"seq": row["seq"], **json.loads(row["payload"])} for row in rows]
        return {"events": events, "next_seq": events[-1]["seq"] if events else since_seq}


def _bound_report(lines):
    text = redact_report_text("\n".join(lines).strip() + "\n")
    if len(text) <= MAX_REPORT_CHARS:
        return text, False
    notice = "\n\n[TRUNCATED: report exceeded 32768 character limit]"
    return text[: MAX_REPORT_CHARS - len(notice)] + notice, True


def _fmt_bytes_gib(val):
    if not isinstance(val, (int, float)):
        return "Unavailable"
    return f"{val / (1024 ** 3):.2f} GiB"


def _gather_report_context(store, monitor=None):
    from .nexus import release_summary, telemetry

    releases = release_summary()
    tel, _ = telemetry(None)
    rec = recovery_overview(store)
    infra = monitor.snapshot() if monitor else []
    try:
        audit = store.audit(limit=10)
    except Exception:
        audit = []
    return {
        "releases": releases,
        "telemetry": tel,
        "recovery": rec,
        "infrastructure": infra,
        "audit": audit,
    }


def _append_telemetry_section(lines, ctx):
    tel = ctx.get("telemetry") or {}
    rec = ctx.get("recovery") or {}
    infra = ctx.get("infrastructure") or []
    lines.append("## Host Telemetry & Network Observations")
    if tel:
        ram = tel.get("ram")
        disk = tel.get("disk")
        ram_txt = f"{_fmt_bytes_gib(ram[0])} / {_fmt_bytes_gib(ram[1])}" if ram and len(ram) == 2 else "Uncollected"
        disk_txt = f"{_fmt_bytes_gib(disk[0])} / {_fmt_bytes_gib(disk[1])}" if disk and len(disk) == 2 else "Unavailable"
        lines.append(f"- **CORE Host:** CPU={tel.get('cpu', 'Uncollected (single sample)')} | RAM={ram_txt} | Disk={disk_txt} | Uptime={tel.get('uptime', 'Unavailable')}s")
    else:
        lines.append("- **CORE Host:** Telemetry unavailable")
    for h in rec.get("hosts", []):
        hname = str(h.get("host", "unknown")).upper()
        stale_txt = "STALE" if h.get("stale") else "current"
        stg = h.get("storage")
        stg_txt = f"{stg.get('percent')}% used ({stg.get('severity')})" if stg else "Uncollected"
        lines.append(f"- **Watchdog ({hname}):** freshness={stale_txt} | last_check={_iso_from_epoch(h.get('last_check')) if h.get('last_check') else 'Uncollected'} | storage={stg_txt}")
    net_items = []
    for row in infra:
        if row.get("id") in ("adguard-dns", "gluetun", "qbittorrent"):
            obs = row.get("observations", {})
            net_items.append(f"{row.get('name')}: status={row.get('status')} (freshness={row.get('freshness', 'unknown')}, obs={json.dumps(obs, sort_keys=True)})")
    if net_items:
        for ni in net_items:
            lines.append(f"- **Network/VPN ({ni.split(':')[0]}):** {ni.split(': ', 1)[1]}")
    else:
        lines.append("- **Network/VPN:** Uncollected (infrastructure monitor has no cached rows)")
    lines.append("")


def _append_release_section(lines, ctx):
    rel = ctx.get("releases")
    lines.append("## Deployment & Release Context")
    if rel and rel.get("active"):
        retained = rel.get("retained", [])[:5]
        lines.append(f"- **Active Release:** `{rel['active']}`")
        lines.append(f"- **Recent Retained Releases:** {', '.join(f'`{r}`' for r in retained) if retained else 'None'}")
    else:
        lines.append("- **Active Release:** Unavailable (release directory `/opt/astra/releases` not present on this host)")
    audit = ctx.get("audit") or []
    if audit:
        lines.append("- **Recent Admin Changes:**")
        for a in audit[:5]:
            lines.append(f"  - `{a.get('modified')}` — `{a.get('action')}` on `{a.get('target')}`")
    else:
        lines.append("- **Recent Admin Changes:** None recorded")
    lines.append("")


def build_incident_report(incident_store, incident_id, monitor=None, generated_at=None):
    inc = incident_store.get_incident(incident_id)
    if inc is None:
        return None
    ts = generated_at or _utc_now()
    ctx = _gather_report_context(incident_store.store, monitor)
    rec = ctx.get("recovery") or {}
    procs = {p.get("id"): p for p in rec.get("procedures", []) if isinstance(p, dict)}
    proc = procs.get(inc.get("component_id"))
    infra_by_id = {r.get("id"): r for r in ctx.get("infrastructure", []) if isinstance(r, dict)}
    comp_row = infra_by_id.get(inc.get("component_id"))

    lines = [
        f"# ASTRA Incident Diagnostic Report: {inc['affected_component']} ({inc['incident_id']})",
        f"- **Report Timestamp:** {ts}",
        f"- **Incident ID:** `{inc['incident_id']}`",
        f"- **Affected Component & Host:** {inc['affected_component']} (`{inc['component_id']}`) on `{inc['host']}`",
        f"- **Severity / State:** `{inc['severity']}` / `{inc['state']}`",
        "",
        "## Human Summary",
        f"{inc['affected_component']} on {inc['host']} is currently **{inc['state']}** ({inc['severity']}): {inc['observed_failure']} "
        f"Affected functionality: {inc.get('affected_functionality') or 'Unknown'}. "
        f"Recommended action: {inc.get('recommended_action') or 'Inspect component telemetry.'}",
        "",
        "## Structured Technical Details",
        f"- **Observed Symptoms:** {inc['observed_failure']}",
        f"- **Confirmed or Suspected Cause:** {inc.get('cause') or 'Unknown; insufficient diagnostic evidence.'}",
        f"- **First Detected / Last Observed:** {inc.get('first_detected_at')} / {inc.get('last_observed_at')} (occurrences: {inc.get('occurrence_count', 1)})",
        f"- **Last Successful Health Check:** {inc.get('last_successful_observation') or 'Unavailable / Never observed healthy'}",
    ]
    if inc.get("resolved_at"):
        lines.append(f"- **Resolved At:** {inc['resolved_at']}")
    if comp_row:
        lines.append(f"- **Live Infrastructure Row:** status=`{comp_row.get('status')}`, freshness=`{comp_row.get('freshness')}`, auth=`{comp_row.get('auth')}`")
    else:
        lines.append("- **Live Infrastructure Row:** Uncollected or watchdog-sourced component")

    lines.append("")
    lines.append("## Dependency Health")
    deps = inc.get("related_dependencies") or []
    rel_incs = inc.get("related_incidents") or []
    if deps or rel_incs:
        for dep in deps:
            drow = infra_by_id.get(dep)
            d_txt = f"status=`{drow.get('status')}`, freshness=`{drow.get('freshness')}`" if drow else "status=uncollected"
            lines.append(f"- **Upstream Dependency `{dep}`:** {d_txt}")
        for ri in rel_incs:
            lines.append(f"- **Correlated Incident `{ri['incident_id']}`:** {ri['affected_component']} (`{ri['state']}`, `{ri['severity']}`, `{ri['category']}`)")
    else:
        lines.append("- No correlated upstream dependency failures reported.")

    lines.append("")
    lines.append("## Recovery Eligibility, Cooldown & Attempts")
    lines.append(f"- **Auto-Recovery Eligible:** `{inc.get('recovery_eligible', False)}`")
    if proc:
        lines.append(f"- **Recovery Library Policy (`{proc.get('id')}`):** auto=`{proc.get('auto')}`, max_attempts=`{proc.get('attempts')}`, cooldown=`{proc.get('cooldown')}s`, verify=`{proc.get('verify')}`")
    else:
        lines.append("- **Recovery Library Policy:** No specific automated procedure registered (diagnostic-only).")
    attempts = inc.get("recovery_attempts") or []
    if attempts:
        for att in attempts:
            lines.append(f"- **Attempt:** {json.dumps(att, sort_keys=True)}")
    else:
        lines.append("- **Recovery Attempts:** None recorded in this episode.")

    lines.append("")
    lines.append("## Sanitized Evidence & Lifecycle Events")
    for ev_line in inc.get("supporting_evidence") or ["No supporting evidence lines recorded."]:
        lines.append(f"- {ev_line}")
    for tr in (inc.get("events") or [])[-10:]:
        lines.append(f"- `{tr.get('created_at')}` `{tr.get('event_type')}` ({tr.get('from_state') or 'none'} -> {tr.get('to_state')}) [{tr.get('event_id')}]")

    lines.append("")
    _append_telemetry_section(lines, ctx)
    _append_release_section(lines, ctx)
    markdown, truncated = _bound_report(lines)
    return {
        "incident_id": inc["incident_id"],
        "filename": f"astra-incident-{inc['incident_id']}.md",
        "generated_at": ts,
        "truncated": truncated,
        "markdown": markdown,
    }


def build_system_report(incident_store, monitor=None, generated_at=None):
    ts = generated_at or _utc_now()
    ctx = _gather_report_context(incident_store.store, monitor)
    active_data = incident_store.list_incidents(limit=50)
    summary = active_data.get("summary") or {}
    open_items = active_data.get("incidents") or []
    history_items = incident_store.list_history(limit=10).get("incidents") or []
    infra = ctx.get("infrastructure") or []

    def _is_sentinel(item):
        hay = f"{item.get('component_id', '')} {item.get('affected_component', '')} {item.get('affected_functionality', '')}".lower()
        return any(tok in hay for tok in ("sentinel", "camera", "tapo", "home-assistant", "bed_noise"))

    open_sorted = sorted(open_items, key=lambda x: (0 if _is_sentinel(x) else 1, {"critical": 0, "warning": 1, "info": 2}.get(x.get("severity"), 9)))
    crit_count = (summary.get("open_by_severity") or {}).get("critical", 0)
    lines = [
        "# ASTRA System Diagnostic Report",
        f"- **Report Timestamp:** {ts}",
        f"- **Open Incidents:** {summary.get('open', 0)} (critical={crit_count}, by_state={json.dumps(summary.get('by_state', {}), sort_keys=True)})",
        "",
        "## Human Summary",
    ]
    if not open_sorted:
        lines.append("No open incidents are currently recorded in the Incident Center.")
    else:
        top = open_sorted[0]
        lines.append(f"There are **{len(open_sorted)} open incident(s)** ({crit_count} critical). Top priority: **{top['affected_component']}** ({top['state']}): {top['observed_failure']}")
    lines.append("")
    lines.append("## Active & Open Incidents")
    if not open_sorted:
        lines.append("- None")
    else:
        for inc in open_sorted[:25]:
            lines.append(f"### {inc['affected_component']} (`{inc['incident_id']}` · `{inc['severity']}` · `{inc['state']}`)")
            lines.append(f"- **Host / Category:** {inc['host']} / {inc['category_label']}")
            lines.append(f"- **Observed Failure:** {inc['observed_failure']}")
            lines.append(f"- **Confirmed or Suspected Cause:** {inc.get('cause') or 'Unknown'}")
            lines.append(f"- **Last Successful Health Check:** {inc.get('last_successful_observation') or 'Unavailable'}")
            lines.append(f"- **Recovery Attempts:** {len(inc.get('recovery_attempts') or [])} | Eligible: `{inc.get('recovery_eligible', False)}`")
            lines.append(f"- **Recommended Action:** {inc.get('recommended_action') or 'Review telemetry'}")
            if inc.get("supporting_evidence"):
                lines.append(f"- **Evidence:** {'; '.join(inc['supporting_evidence'][:4])}")
    lines.append("")
    lines.append("## Infrastructure Observations")
    if infra:
        for row in infra:
            lines.append(f"- **{row.get('name')} (`{row.get('id')}`):** status=`{row.get('status')}`, freshness=`{row.get('freshness', 'unknown')}`, auth=`{row.get('auth')}`, details={'; '.join(row.get('details') or []) or 'None'}")
    else:
        lines.append("- Infrastructure monitor observations uncollected.")
    lines.append("")
    _append_telemetry_section(lines, ctx)
    _append_release_section(lines, ctx)
    if history_items:
        lines.append("## Recent Resolved Incidents")
        for h in history_items[:5]:
            lines.append(f"- `{h['incident_id']}` {h['affected_component']} ({h['category']}) resolved at {h.get('resolved_at')}")
        lines.append("")
    markdown, truncated = _bound_report(lines)
    safe_ts = ts.replace(":", "-")
    return {
        "filename": f"astra-system-diagnostic-{safe_ts}.md",
        "generated_at": ts,
        "truncated": truncated,
        "markdown": markdown,
    }


def install(app, store, monitor, require, response, ApiError):
    incidents = IncidentStore(store, monitor)
    app.state.incidents = incidents

    async def sync_now():
        await asyncio.to_thread(incidents.sync)

    @app.get("/nexus-admin/incidents")
    async def list_active(request: Request, include_resolved: bool = False, state: str = "", host: str = "", limit: int = 100):
        await require(request)
        await sync_now()
        try:
            data = await asyncio.to_thread(
                incidents.list_incidents,
                include_resolved=include_resolved,
                state=state or None,
                host=host or None,
                limit=limit,
            )
        except ValueError as error:
            raise ApiError(422, "invalid_filter", str(error)) from None
        return response(data)

    @app.get("/nexus-admin/incidents/history")
    async def history(request: Request, limit: int = 50):
        await require(request)
        await sync_now()
        return response(await asyncio.to_thread(incidents.list_history, limit=limit))

    @app.get("/nexus-admin/incidents/events")
    async def events(request: Request, since_seq: int = 0, limit: int = 100):
        await require(request)
        await sync_now()
        return response(await asyncio.to_thread(incidents.list_events, since_seq=since_seq, limit=limit))

    @app.get("/nexus-admin/incidents/report")
    async def system_report(request: Request):
        await require(request)
        await sync_now()
        return response(await asyncio.to_thread(build_system_report, incidents, monitor))

    @app.get("/nexus-admin/incidents/{incident_id}")
    async def detail(request: Request, incident_id: str):
        await require(request)
        if not re.fullmatch(r"inc-[a-f0-9]{16}", incident_id):
            raise ApiError(404, "unknown_incident", "Incident not found.")
        await sync_now()
        item = await asyncio.to_thread(incidents.get_incident, incident_id)
        if item is None:
            raise ApiError(404, "unknown_incident", "Incident not found.")
        return response(item)

    @app.get("/nexus-admin/incidents/{incident_id}/report")
    async def incident_report(request: Request, incident_id: str):
        await require(request)
        if not re.fullmatch(r"inc-[a-f0-9]{16}", incident_id):
            raise ApiError(404, "unknown_incident", "Incident not found.")
        await sync_now()
        report = await asyncio.to_thread(build_incident_report, incidents, incident_id, monitor)
        if report is None:
            raise ApiError(404, "unknown_incident", "Incident not found.")
        return response(report)

    @app.get("/nexus-admin/incidents/{incident_id}/actions")
    async def incident_actions(request: Request, incident_id: str):
        await require(request)
        if not re.fullmatch(r"inc-[a-f0-9]{16}", incident_id):
            raise ApiError(404, "unknown_incident", "Incident not found.")
        item = await asyncio.to_thread(incidents.get_incident, incident_id)
        if item is None:
            raise ApiError(404, "unknown_incident", "Incident not found.")
        runs = await asyncio.to_thread(incidents.list_action_runs, incident_id)
        return response({"incident_id": incident_id, "action_runs": runs})

    @app.post("/nexus-admin/incidents/{incident_id}/acknowledge")
    async def incident_acknowledge(request: Request, incident_id: str):
        await require(request)
        if not re.fullmatch(r"inc-[a-f0-9]{16}", incident_id):
            raise ApiError(404, "unknown_incident", "Incident not found.")
        updated = await asyncio.to_thread(incidents.acknowledge, incident_id)
        if updated is None:
            raise ApiError(404, "unknown_incident", "Incident not found.")
        return response({"ok": True, "incident": updated})

    @app.post("/nexus-admin/incidents/{incident_id}/snooze")
    async def incident_snooze(request: Request, incident_id: str):
        await require(request)
        if not re.fullmatch(r"inc-[a-f0-9]{16}", incident_id):
            raise ApiError(404, "unknown_incident", "Incident not found.")
        try:
            body = await request.json()
        except Exception:
            body = {}
        minutes = body.get("minutes", 60) if isinstance(body, dict) else 60
        updated = await asyncio.to_thread(incidents.snooze, incident_id, minutes)
        if updated is None:
            raise ApiError(404, "unknown_incident", "Incident not found.")
        return response({"ok": True, "incident": updated})

    @app.post("/nexus-admin/incidents/{incident_id}/unsnooze")
    async def incident_unsnooze(request: Request, incident_id: str):
        await require(request)
        if not re.fullmatch(r"inc-[a-f0-9]{16}", incident_id):
            raise ApiError(404, "unknown_incident", "Incident not found.")
        updated = await asyncio.to_thread(incidents.unsnooze, incident_id)
        if updated is None:
            raise ApiError(404, "unknown_incident", "Incident not found.")
        return response({"ok": True, "incident": updated})

    @app.post("/nexus-admin/incidents/{incident_id}/resolve")
    async def incident_manual_resolve(request: Request, incident_id: str):
        await require(request)
        if not re.fullmatch(r"inc-[a-f0-9]{16}", incident_id):
            raise ApiError(404, "unknown_incident", "Incident not found.")
        try:
            body = await request.json()
        except Exception:
            body = {}
        note = body.get("note", "") if isinstance(body, dict) else ""
        try:
            updated = await asyncio.to_thread(incidents.manual_resolve, incident_id, note)
        except ValueError as err:
            raise ApiError(422, "missing_resolution_note", str(err)) from None
        if updated is None:
            raise ApiError(404, "unknown_incident", "Incident not found.")
        return response({"ok": True, "incident": updated})

    @app.post("/nexus-admin/incidents/{incident_id}/diagnose")
    async def incident_diagnose(request: Request, incident_id: str):
        await require(request)
        if not re.fullmatch(r"inc-[a-f0-9]{16}", incident_id):
            raise ApiError(404, "unknown_incident", "Incident not found.")
        item = await asyncio.to_thread(incidents.get_incident, incident_id)
        if item is None:
            raise ApiError(404, "unknown_incident", "Incident not found.")
        cid = item["component_id"]
        diag_details = {}
        try:
            if monitor:
                await monitor.poll()
            from .nexus_recovery import diagnose_procedure
            diag_details = await asyncio.to_thread(diagnose_procedure, store, cid)
        except Exception as err:
            diag_details = {"error": str(err)}
        await sync_now()
        run = await asyncio.to_thread(
            incidents.record_action_run,
            incident_id,
            "diagnose",
            "completed",
            True,
            f"Diagnostic probe completed for {cid}.",
            diag_details,
        )
        updated = await asyncio.to_thread(incidents.get_incident, incident_id)
        return response({"ok": True, "action_run": run, "diagnostic": diag_details, "incident": updated})

    @app.post("/nexus-admin/incidents/{incident_id}/retry")
    async def incident_retry_recovery(request: Request, incident_id: str):
        await require(request)
        if not re.fullmatch(r"inc-[a-f0-9]{16}", incident_id):
            raise ApiError(404, "unknown_incident", "Incident not found.")
        item = await asyncio.to_thread(incidents.get_incident, incident_id)
        if item is None:
            raise ApiError(404, "unknown_incident", "Incident not found.")
        cid = item["component_id"]
        runner = getattr(app.state, "run_contextual_resolve", None)
        if runner is None:
            run = await asyncio.to_thread(
                incidents.record_action_run,
                incident_id,
                "retry_recovery",
                "unavailable",
                False,
                "AUTONOMY contextual recovery runner is not available.",
                {},
            )
            updated = await asyncio.to_thread(incidents.get_incident, incident_id)
            return response({"ok": False, "action_run": run, "incident": updated})
        try:
            res = await runner(cid, incident_id=incident_id)
        except Exception as err:
            res = {"ok": False, "verified": False, "summary": f"Recovery execution error: {err}"}
        # Re-poll infrastructure if available so resolution only happens if health actually recovered
        if monitor:
            try:
                await monitor.poll()
            except Exception:
                pass
        await sync_now()
        verified = bool(isinstance(res, dict) and res.get("verified"))
        status = "verified" if verified else ("attempted" if isinstance(res, dict) and res.get("ok") else "failed")
        summary = (res.get("summary") if isinstance(res, dict) else None) or f"Recovery {status} for {cid}."
        run = await asyncio.to_thread(
            incidents.record_action_run,
            incident_id,
            "retry_recovery",
            status,
            verified,
            summary,
            res if isinstance(res, dict) else {"result": str(res)},
        )
        # Never mark incident resolved merely because retry was attempted;
        # incidents.sync() above only resolves if live health check actually passed.
        updated = await asyncio.to_thread(incidents.get_incident, incident_id)
        return response({"ok": bool(isinstance(res, dict) and res.get("ok")), "action_run": run, "result": res, "incident": updated})
