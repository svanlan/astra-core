"""Read-only household media health. Connection secrets stay in Core's environment."""
import asyncio
from contextlib import closing
from datetime import datetime, timezone
import ipaddress
import json
import os
import re
import sqlite3
from pathlib import Path
from time import time
from urllib.parse import urlsplit

from cryptography.fernet import InvalidToken
import httpx
from fastapi import Request
from pydantic import BaseModel, Field

SERVICES = {
    "sonarr": ("Sonarr", 8989),
    "radarr": ("Radarr", 7878),
    "prowlarr": ("Prowlarr", 9696),
    "qbittorrent": ("qBittorrent", 8080),
    "music-assistant": ("Music Assistant", 8095),
}


QBIT_STATUS = {
    "gluetun-unavailable": ("offline", "Gluetun is unavailable."),
    "vpn-unhealthy": ("degraded", "Gluetun VPN dependency is unhealthy."),
    "dependency-mismatch": ("degraded", "qBittorrent references a different network container."),
    "stopped": ("offline", "qBittorrent is stopped."),
    "qbittorrent-unavailable": ("offline", "qBittorrent container is unavailable."),
    "maintenance": ("unknown", "FILES maintenance is enabled."),
    "retry-limit": ("offline", "qBittorrent exhausted its recovery attempts."),
    "cooldown": ("offline", "qBittorrent is stopped and recovery is cooling down."),
    "start-failed": ("offline", "The qBittorrent start attempt failed."),
    "verification-failed": ("degraded", "The qBittorrent Web UI did not verify after startup."),
    "dependency-recheck-failed": ("degraded", "The Gluetun dependency changed during verification."),
    "attempt-state-invalid": ("unknown", "The FILES watchdog cannot read its retry state."),
    "webui-unavailable": ("degraded", "qBittorrent is running but its Web UI is unavailable."),
    "authentication-required": ("unconfigured", "Web UI reachable through healthy Gluetun; authentication required."),
    "operational": ("unconfigured", "Web UI reachable through healthy Gluetun."),
    "recovered": ("unconfigured", "FILES recovered qBittorrent; Web UI reachable through healthy Gluetun."),
}


FILES_STATUS = Path("/run/astra-qbit-status.json")
FILES_TTL = 300
MOBILE_TTL = 240
MOBILE_DISPATCHER_STATUS = Path("/run/astra-mobile-dispatcher-status.json")
CORE_DOCKER_STATUS = Path("/run/astra-core-docker-status.json")
ADGUARD_STATUS = Path("/run/astra-adguard-status.json")
WATCHDOG_DB = Path("/var/lib/astra/core-recovery-history.sqlite3")
OBSERVERS = {"flaresolverr": "FlareSolverr", "adguard-dns": "AdGuard DNS", "gluetun": "Gluetun VPN",
             "astra-2-ollama": "ASTRA-2 Ollama", "speech": "Kokoro speech"}
FAILURE_CATEGORIES = {
    "service_offline": "Service offline",
    "api_unhealthy": "Service running but API unhealthy",
    "auth_required_or_rejected": "Authentication rejected or required",
    "external_provider_unavailable": "External provider unavailable",
    "indexer_cooldown": "Indexer cooldown active",
    "synchronization_failure": "Synchronization failure",
    "shared_dependency_unavailable": "Shared dependency unavailable",
    "vpn_unavailable": "VPN protection unavailable",
    "configuration_problem": "Configuration problem",
    "stale_or_unknown_telemetry": "Stale or unknown telemetry",
}
VERIFIED_DEPENDENCIES = {
    "qbittorrent": ("gluetun",),
    "prowlarr": ("flaresolverr", "adguard-dns"),
    "sonarr": ("prowlarr", "qbittorrent", "adguard-dns"),
    "radarr": ("prowlarr", "qbittorrent", "adguard-dns"),
}


def files_status():
    try:
        with FILES_STATUS.open() as report:
            data = json.loads(report.read(8192))
        if not isinstance(data, dict) or type(data.get("checked")) is not int:
            return {}
        return data
    except (ValueError, OSError):
        return {}


def container_observation(report, key):
    checked = report.get("checked")
    states = report.get("containers", {})
    row = states.get(key) if isinstance(states, dict) else None
    status = "unknown"
    if checked is not None and not 0 <= time() - checked <= FILES_TTL:
        status = "stale"
    elif isinstance(row, dict) and type(row.get("running")) is bool:
        return {"status": "observed", "checked": checked, "running": row["running"],
                "health": row.get("health") if row.get("health") in ("healthy", "unhealthy", "starting") else None}
    return {"status": status, "checked": checked, "running": None, "health": None}


def host_observations():
    try:
        with closing(sqlite3.connect(WATCHDOG_DB.as_uri() + "?mode=ro", uri=True, timeout=1)) as db:
            return {key: (state, checked) for key, state, checked in db.execute(
                "SELECT service,state,checked FROM watchdog_state WHERE host='core' AND service IN ('astra-2-ollama','speech')")}
    except sqlite3.Error:
        return {}


def mobile_dispatcher_status():
    try:
        with MOBILE_DISPATCHER_STATUS.open() as file:
            data = json.loads(file.read(4096))
        if not isinstance(data, dict) or type(data.get("checked")) is not int:
            return {}
        return data
    except (OSError, ValueError, TypeError):
        return {}


def core_docker_status():
    try:
        with CORE_DOCKER_STATUS.open() as file:
            data = json.loads(file.read(8192))
        if not isinstance(data, dict) or type(data.get("checked")) is not int:
            return {}
        return data
    except (OSError, ValueError, TypeError):
        return {}


def adguard_status():
    try:
        with ADGUARD_STATUS.open() as file:
            data = json.loads(file.read(131072))
        if not isinstance(data, dict) or type(data.get("checked")) is not int:
            return {}
        return data
    except (OSError, ValueError, TypeError):
        return {}


async def tcp_reachable(host, port, timeout=2.0):
    try:
        _, writer = await asyncio.wait_for(asyncio.open_connection(host, port), timeout=timeout)
        writer.close()
        await writer.wait_closed()
        return True
    except (OSError, TimeoutError):
        return False


def mobile_observation():
    try:
        with Path("/run/astra-mobile-status.json").open() as file:
            report = json.loads(file.read(1024))
        checked = report["checked"]
        if type(checked) is not int or not 0 <= time() - checked <= MOBILE_TTL:
            return "unknown", checked if type(checked) is int else None, {"heartbeat": "stale"}
        if report["core"] not in ("online", "offline", "unknown") or report["data_state"] not in ("current", "stale", "disconnected"):
            return "unknown", None, {"heartbeat": "unknown"}
        return ("operational" if report["core"] == "online" and report["data_state"] == "current" else "degraded",
                checked, {"heartbeat": "current", "core": report["core"], "data": report["data_state"]})
    except (OSError, ValueError, TypeError, KeyError):
        return "unknown", None, {"heartbeat": "unknown"}


async def dns_health(host, port=53):
    try:
        process = await asyncio.create_subprocess_exec(
            "/usr/bin/dig", "@" + host, "-p", str(port), "example.com.", "A", "+time=2", "+tries=1",
            "+noall", "+comments", "+answer", stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    except OSError:
        return "unknown"
    try:
        output, _ = await asyncio.wait_for(process.communicate(), 4)
    except (TimeoutError, asyncio.CancelledError) as error:
        if process.returncode is None:
            try:
                process.kill()
            except ProcessLookupError:
                pass
        await process.wait()
        if isinstance(error, asyncio.CancelledError):
            raise
        return "unavailable"
    if process.returncode:
        return "unavailable"
    if b"status: NOERROR" in output:
        for address in re.findall(rb"(?im)^example\.com\.\s+\d+\s+IN\s+A\s+(\S+)", output):
            try:
                if ipaddress.IPv4Address(address.decode()).is_global:
                    return "available"
            except ValueError:
                pass
    return "unavailable"


def qbit_host_report():
    try:
        data = files_status()
        if type(data["checked"]) is not int or not 0 <= time() - data["checked"] <= FILES_TTL:
            return None
        raw = data["status"]
        mapped = QBIT_STATUS.get(raw)
        if not mapped:
            return None
        verified = raw in {"operational", "recovered", "authentication-required"}
        return mapped[0], mapped[1], verified
    except (ValueError, OSError, KeyError, TypeError):
        return None


def qbit_host_status():
    report = qbit_host_report()
    return (report[0], report[1]) if report else None


class Settings(BaseModel):
    enabled: bool
    interval: int = Field(ge=60, le=3600)


def configured_endpoint(key, port):
    prefix = "ASTRA_" + key.upper().replace("-", "_")
    address = os.getenv(prefix + "_URL", f"http://192.168.68.83:{port}" if port else "")
    if not address:
        return "", ""
    try:
        url = urlsplit(address)
        ip = ipaddress.ip_address(url.hostname or "")
        lan = any(ip in ipaddress.ip_network(net) for net in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))
        if (url.scheme not in {"http", "https"} or not lan or url.username is not None or
                url.password is not None or url.query or url.fragment or
                not re.fullmatch(r"(?:/[a-zA-Z0-9_-]+)*/?", url.path) or
                (url.port is not None and not 0 < url.port < 65536)):
            return "", ""
    except ValueError:
        return "", ""
    return address.rstrip("/"), os.getenv(prefix + "_TOKEN", "")


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def parse_arr_health(health):
    """Convert *arr /health payloads into actionable findings preserving exact redacted messages.

    Informational update notices and non-error temporary indexer cooldowns are emitted as
    'Notice:' (level='notice') so they remain visible without falsely marking services degraded.
    """
    findings = []
    seen = set()
    for item in health:
        if not isinstance(item, dict):
            continue
        raw_source = str(item.get("source", "") or "HealthCheck")
        source = re.sub(r"[^a-z]", "", raw_source.lower())
        level = str(item.get("type", "warning")).lower()
        if level not in ("error", "warning", "notice"):
            level = "warning"
        raw_msg = re.sub(r"(apikey|token|password|secret)=[^&\s]+", r"\1=[REDACTED]", str(item.get("message", "") or ""), flags=re.I).strip()[:220]
        msg = raw_msg.lower()
        if "update" in source or "releasebranch" in source:
            kind, cat, level = "update_notice", "update_available", "notice"
            notice = f"Notice: {raw_msg or 'Application update available.'}"
        elif "indexer" in source:
            if "jackettall" in source:
                kind, cat, notice = "indexer_config", "configuration_problem", f"Warning: {raw_msg or 'Prowlarr Jackett All endpoint configuration notice.'}"
            elif re.search(r"no\s+indexers|not\s+enabled|no\s+active\s+indexer|add\s+an\s+indexer", msg):
                kind, cat, notice = "indexer_config", "configuration_problem", f"Warning: {raw_msg or 'No active indexers configured.'}"
            elif re.search(r"429|rate\s*limit|too\s*many\s*requests", msg):
                kind, cat, level = "external_provider", "external_provider_unavailable", "notice"
                notice = f"Notice: {raw_msg or 'External indexer rate limit active.'}"
            elif level != "error":
                kind, cat, level = "indexer_status", "indexer_cooldown", "notice"
                notice = f"Notice: {raw_msg or 'Indexer cooldown or temporary failure active.'}"
            else:
                kind, cat, notice = "indexer_status", "indexer_cooldown", f"Warning: {raw_msg or 'Indexer error active.'}"
        elif "application" in source:
            kind, cat, notice = "application_sync", "synchronization_failure", f"Warning: {raw_msg or 'Application synchronization failure.'}"
        elif "downloadclient" in source:
            if "rootfolder" in source or re.search(r"remote\s*path|mapping|root\s*folder", msg):
                kind, cat, notice = "download_client_config", "configuration_problem", f"Warning: {raw_msg or 'Download client path or mapping configuration issue.'}"
            else:
                kind, cat, notice = "download_client", "synchronization_failure", f"Warning: {raw_msg or 'Download client communication failure.'}"
        elif "notification" in source or "metadata" in source:
            kind, cat, notice = "external_provider", "external_provider_unavailable", f"Warning: {raw_msg or 'External provider or notification unavailable.'}"
        elif "diskspace" in source or "rootfolder" in source or "mountedfolder" in source:
            kind, cat, notice = "storage", "configuration_problem", f"Warning: {raw_msg or 'Storage or root folder configuration notice.'}"
        elif any(marker in source for marker in ("import", "remotepath", "systemtime", "proxy", "appdatalocation", "removed")):
            kind, cat, notice = "configuration", "configuration_problem", f"Warning: {raw_msg or 'Application configuration notice.'}"
        elif level == "error":
            kind, cat, notice = "application_error", "api_unhealthy", f"Warning: {raw_msg or 'Application error reported.'}"
        else:
            kind, cat, notice = "application_notice", "configuration_problem", f"Warning: {raw_msg or 'Application health notice.'}"
        key = (kind, cat, level, notice)
        if key not in seen:
            seen.add(key)
            findings.append({"source": raw_source, "source_kind": kind, "category": cat, "level": level, "notice": notice, "message": raw_msg})
    return findings


def classify_infrastructure(rows, grouped=False):
    """Classify infrastructure health observations into structured diagnostic incidents."""
    by_id = {row.get("id"): row for row in rows if isinstance(row, dict) and row.get("id")}

    def unhealthy(comp_id):
        target = by_id.get(comp_id)
        if not target:
            return False
        obs = target.get("observations", {})
        return (target.get("status") in ("offline", "degraded") or
                obs.get("vpn") == "unhealthy_dependency" or
                obs.get("dns") == "unavailable" or
                obs.get("api") in ("service_unavailable", "api_unavailable"))

    all_items = []
    per_component = {cid: [] for cid in by_id}
    for row in rows:
        if not isinstance(row, dict) or not row.get("id"):
            continue
        cid = row["id"]
        name = row.get("name", cid)
        status = row.get("status", "unknown")
        obs = row.get("observations", {})
        details = [str(d) for d in row.get("details", ())]
        joined = " ".join(details)
        freshness = row.get("freshness", "current")
        last_ok = row.get("last_success") or (row.get("checked") if status == "operational" and freshness == "current" else None)
        items = []
        seen_cats = set()

        def add(category, severity, observed_failure, evidence, cause, deps=(), auto_recovery=False, action=""):
            if category in seen_cats:
                return
            seen_cats.add(category)
            entry = {
                "component_id": cid,
                "affected_component": name,
                "category": category,
                "category_label": FAILURE_CATEGORIES[category],
                "severity": severity,
                "observed_failure": observed_failure,
                "supporting_evidence": list(dict.fromkeys(e for e in evidence if e)),
                "last_successful_observation": last_ok,
                "known_or_suspected_cause": cause,
                "affected_dependencies": list(dict.fromkeys(deps)),
                "auto_recovery_appropriate": bool(auto_recovery),
                "recommended_action": action,
            }
            items.append(entry)
            all_items.append(entry)

        if "Monitoring disabled." in details:
            per_component[cid] = items
            continue

        container = obs.get("container", {})
        running = container.get("running")
        api_obs = obs.get("api")

        if (freshness == "stale" or container.get("status") == "stale" or
                obs.get("vpn") == "stale" or obs.get("watchdog") == "stale"):
            stale_ev = [f"freshness={freshness}"]
            if container.get("status") == "stale":
                stale_ev.append("FILES container telemetry stale")
            if obs.get("vpn") == "stale":
                stale_ev.append("VPN telemetry stale")
            if obs.get("watchdog") == "stale":
                stale_ev.append("Watchdog telemetry stale")
            add("stale_or_unknown_telemetry", "warning", f"{name} telemetry is stale.",
                stale_ev, "Collector report exceeded its freshness TTL; current state is unverified.",
                action=f"Check the collector timer and host connectivity for {name}.")

        if cid == "gluetun" and (obs.get("vpn") == "unhealthy_dependency" or status in ("offline", "degraded") or
                                  container.get("health") in ("unhealthy", "starting") or running is False):
            add("vpn_unavailable", "critical", "Gluetun VPN protection is unavailable or unhealthy.",
                [f"status={status}", f"vpn={obs.get('vpn')}", f"container_health={container.get('health')}"],
                "Gluetun container is stopped or failing its VPN tunnel health check.",
                deps=["qbittorrent"], auto_recovery=False,
                action="Inspect Gluetun container logs and VPN tunnel status on FILES before restarting dependent download clients.")

        if cid == "qbittorrent" and (obs.get("vpn") == "unhealthy_dependency" or any(m in joined for m in (
                "Gluetun is unavailable", "Gluetun VPN dependency is unhealthy", "different network container",
                "Gluetun dependency changed", "VPN health or qBittorrent network attachment"))):
            add("vpn_unavailable", "critical", "qBittorrent VPN protection is unavailable or unverified.",
                [d for d in details if "gluetun" in d.lower() or "vpn" in d.lower()] or [f"vpn={obs.get('vpn')}"],
                "qBittorrent depends on Gluetun's network namespace, which is unhealthy or unverified.",
                deps=["gluetun"], auto_recovery=False,
                action="Verify Gluetun VPN health and network attachment on FILES; keep qBittorrent isolated until VPN is healthy.")

        if (api_obs in ("auth_required", "auth_rejected") or row.get("auth") in ("required", "rejected") or
                ("authentication required" in joined.lower() and row.get("auth") != "accepted")):
            rejected = row.get("auth") == "rejected" or api_obs == "auth_rejected"
            add("auth_required_or_rejected", "critical" if rejected else "warning",
                f"{name} authentication is {'rejected' if rejected else 'required'}.",
                [f"auth={row.get('auth')}", f"api={api_obs}"] + [d for d in details if "auth" in d.lower() or "login" in d.lower() or "401" in d or "403" in d],
                "API credentials are missing or rejected by the service." if rejected or row.get("auth") != "accepted" else "Credentials must be configured in NEXUS Credential Vault.",
                auto_recovery=False,
                action=f"Verify or update the {name} credential in NEXUS Credential Vault.")

        unhealthy_deps = []
        if cid == "qbittorrent" and unhealthy("gluetun"):
            unhealthy_deps.append("gluetun")
        elif cid == "prowlarr" and (status in ("offline", "degraded") or obs.get("health")):
            unhealthy_deps = [d for d in ("flaresolverr", "adguard-dns") if unhealthy(d)]
        elif cid in ("sonarr", "radarr") and (status in ("offline", "degraded") or obs.get("health")):
            health_kinds = {f.get("source_kind") for f in obs.get("health", [])}
            if unhealthy("prowlarr") and (health_kinds & {"indexer_status", "application_sync"} or "Indexer" in joined):
                unhealthy_deps.append("prowlarr")
            if unhealthy("qbittorrent") and ("download_client" in health_kinds or "Download client" in joined):
                unhealthy_deps.append("qbittorrent")
            if unhealthy("adguard-dns"):
                unhealthy_deps.append("adguard-dns")
        if unhealthy_deps:
            add("shared_dependency_unavailable", "warning",
                f"{name} depends on unavailable shared infrastructure ({', '.join(unhealthy_deps)}).",
                [f"unhealthy_dependency={d}" for d in unhealthy_deps],
                f"Verified upstream dependency ({', '.join(unhealthy_deps)}) is currently degraded or offline.",
                deps=unhealthy_deps, auto_recovery=False,
                action=f"Restore {', '.join(unhealthy_deps)} first, then re-verify {name}.")

        if cid != "gluetun" and (running is False or api_obs == "service_unavailable" or obs.get("dns") == "unavailable" or
                                 obs.get("watchdog") == "offline" or (status == "offline" and "vpn_unavailable" not in seen_cats)):
            auto_rec = (cid == "qbittorrent" and running is False and not unhealthy("gluetun") and obs.get("vpn") != "unhealthy_dependency")
            add("service_offline", "critical", f"{name} is offline or unreachable.",
                [d for d in details if d] or [f"status={status}", f"api={api_obs}", f"running={running}"],
                "Container is stopped or service endpoint refused connection.",
                deps=list(VERIFIED_DEPENDENCIES.get(cid, ())) if unhealthy_deps else [],
                auto_recovery=auto_rec,
                action=("Allow the FILES qBittorrent watchdog to recover the container after verifying Gluetun health."
                        if auto_rec else f"Inspect the {name} service or container status and logs on its host."))
        elif cid != "gluetun" and (api_obs == "api_unavailable" or obs.get("watchdog") == "degraded" or
                                   any(m in joined for m in ("Web UI is unavailable", "did not verify after startup",
                                                             "API returned HTTP 5", "API request timed out"))):
            add("api_unhealthy", "critical" if running is True else "warning",
                f"{name} is running but its API is unhealthy.",
                [d for d in details if d] or [f"api={api_obs}", f"running={running}"],
                "Service process or container is up, but API requests are failing or timing out.",
                auto_recovery=False,
                action=f"Inspect {name} application logs and API responsiveness on its host.")

        for finding in obs.get("health", []):
            f_cat = finding.get("category")
            if f_cat not in FAILURE_CATEGORIES:
                continue
            f_sev = "critical" if finding.get("level") == "error" else "warning"
            if f_cat == "indexer_cooldown":
                add("indexer_cooldown", f_sev, f"{name} reports an active indexer cooldown or temporary failure.",
                    [finding.get("notice")], "One or more configured indexers are temporarily disabled or backing off.",
                    deps=["prowlarr"] if cid in ("sonarr", "radarr") and "prowlarr" in unhealthy_deps else [],
                    auto_recovery=False, action=f"Review indexer status and recent failures in {name}.")
            elif f_cat == "synchronization_failure":
                add("synchronization_failure", f_sev, f"{name} reports an application or download-client synchronization failure.",
                    [finding.get("notice")], "Sync between Prowlarr, *arr applications, or download clients failed.",
                    deps=unhealthy_deps, auto_recovery=False,
                    action=f"Check application sync and download client connectivity in {name}.")
            elif f_cat == "external_provider_unavailable":
                add("external_provider_unavailable", f_sev, f"{name} reports an unavailable external provider.",
                    [finding.get("notice")], "An external metadata, challenge, or notification provider is unreachable.",
                    auto_recovery=False, action=f"Verify external provider connectivity and settings in {name}.")
            elif f_cat == "configuration_problem":
                add("configuration_problem", f_sev, f"{name} reports a configuration or storage issue.",
                    [finding.get("notice")], "Application health check flagged storage, path mapping, or configuration settings.",
                    auto_recovery=False, action=f"Inspect {name} System -> Status health notices for configuration details.")
            elif f_cat == "api_unhealthy":
                add("api_unhealthy", f_sev, f"{name} reported an application API error.",
                    [finding.get("notice")], "Application health endpoint reported an error-level condition.",
                    auto_recovery=False, action=f"Inspect {name} logs on its host.")

        if cid == "music-assistant" and "providers unavailable" in joined.lower():
            add("external_provider_unavailable", "warning",
                "Music Assistant reports one or more unavailable providers.",
                [d for d in details if "provider" in d.lower()],
                "Upstream music provider API or authentication failed inside Music Assistant.",
                auto_recovery=False, action="Check Music Assistant provider settings and upstream connectivity.")

        if cid == "files-host" and status == "degraded":
            add("configuration_problem", "warning",
                "FILES NAS is experiencing memory, swap, CPU, or disk I/O pressure.",
                [d for d in details if d],
                "NAS host resource utilization exceeded healthy headroom thresholds.",
                auto_recovery=False, action="Inspect FILES RAM, swap, Docker container footprint, and disk I/O contention.")

        if cid == "plex" and status == "degraded" and "Warning:" in joined:
            add("api_unhealthy", "warning",
                "Plex Media Server reports elevated API latency or active playback errors.",
                [d for d in details if "Warning:" in d],
                "Plex API latency exceeded threshold or a client playback session reported an error.",
                auto_recovery=False, action="Check Plex transcoding load, database WAL state, and host resources.")

        if cid == "adguard-dns" and freshness == "current" and isinstance(row.get("telemetry"), dict):
            ag = row["telemetry"]
            p_srv = ag.get("primary") or {}
            s_srv = ag.get("secondary") or {}
            sync_info = ag.get("sync") or {}
            p_ok, s_ok = bool(p_srv.get("dns_ok", True)), bool(s_srv.get("dns_ok", True))
            if not p_ok and not s_ok:
                add("service_offline", "critical", "Both AdGuard DNS servers are unavailable.",
                    ["primary_dns=offline", "secondary_dns=offline"],
                    "Household DNS infrastructure is offline on both FILES and ASTRA-CORE.",
                    auto_recovery=False, action="Inspect AdGuard Home containers on FILES (192.168.68.83) and ASTRA-CORE (192.168.68.85).")
            elif not p_ok or not s_ok:
                down = "FILES primary" if not p_ok else "ASTRA-CORE secondary"
                add("shared_dependency_unavailable", "warning", f"DNS redundancy degraded: {down} AdGuard server is unavailable.",
                    [f"primary_dns={p_ok}", f"secondary_dns={s_ok}"],
                    f"One AdGuard DNS server ({down}) failed live DNS resolution while the peer remains operational.",
                    auto_recovery=False, action=f"Inspect the {down} AdGuard Home container and port 53 binding.")
            if (p_ok and p_srv.get("blocking_effective") is False) or (s_ok and s_srv.get("blocking_effective") is False):
                add("configuration_problem", "warning", "DNS protection degraded: AdGuard filtering is disabled or ineffective.",
                    [f"primary_blocking={p_srv.get('blocking_effective')}", f"secondary_blocking={s_srv.get('blocking_effective')}"],
                    "Live ad-domain resolution did not return a blocked response on one or more AdGuard servers.",
                    auto_recovery=False, action="Verify AdGuard Home protection and filter lists in NEXUS DNS & Protection.")
            if sync_info.get("ok") is False or sync_info.get("drift") is True:
                add("configuration_problem", "warning", "AdGuard configuration synchronization failure or drift detected.",
                    [f"sync_ok={sync_info.get('ok')}", f"drift={sync_info.get('drift')}"],
                    "adguardhome-sync reported an error or detected configuration drift between FILES and ASTRA-CORE.",
                    auto_recovery=False, action="Trigger manual AdGuard sync from NEXUS and inspect adguardhome-sync logs.")
            if any("Sustained elevated DNS latency" in d for d in details):
                add("api_unhealthy", "warning", "Sustained elevated DNS response latency across AdGuard servers.",
                    [d for d in details if "latency" in d.lower()],
                    "Live DNS resolution latency exceeded healthy thresholds across consecutive samples.",
                    auto_recovery=False, action="Check upstream DNS resolvers and host load on FILES and ASTRA-CORE.")

        if any(m in joined for m in ("Set the approved Core endpoint", "Vault credential is unavailable",
                                     "Less than 1 GiB free", "different network container",
                                     "cannot read its retry state", "transfers report errors")):
            add("configuration_problem", "warning",
                f"{name} has a configuration, storage, or credential-store issue.",
                [d for d in details if d],
                "Endpoint configuration, vault decryption, disk capacity, or container network binding requires attention.",
                auto_recovery=False, action=f"Review {name} endpoint, storage, or container configuration.")

        if status == "unknown" and not items:
            add("stale_or_unknown_telemetry", "warning", f"{name} telemetry is unknown.",
                [d for d in details if d] or [f"status={status}", f"freshness={freshness}"],
                "No recent verified health observation is available for this component.",
                auto_recovery=False, action=f"Verify {name} telemetry collectors and host connectivity.")

        recovery = obs.get("recovery")
        if cid in {"flaresolverr", "music-assistant", "prowlarr"} and isinstance(recovery, dict) and recovery.get("outcome") and freshness == "current":
            outcome = recovery["outcome"]
            entry = {
                "component_id": cid, "affected_component": name, "category": "automatic_recovery",
                "category_label": "Automatic recovery", "severity": "info" if outcome == "recovered" else "warning",
                "observed_failure": f"FILES recorded a local {name} readiness failure.",
                "supporting_evidence": [outcome],
                "last_successful_observation": last_ok, "known_or_suspected_cause": "Local readiness check failed.",
                "affected_dependencies": [], "auto_recovery_appropriate": False,
                "recommended_action": ("No action required. FILES verified local readiness after recovery."
                                       if outcome == "recovered" else
                                       f"Check {name} container logs and dependencies on FILES. Confirm the local readiness endpoint before another restart."),
                "recovery": recovery,
            }
            items.append(entry)
            all_items.append(entry)
        per_component[cid] = items

    order = {"critical": 0, "warning": 1, "info": 2}
    all_items.sort(key=lambda item: (order.get(item["severity"], 9), item["affected_component"], item["category"]))
    return (all_items, per_component) if grouped else all_items


class Monitor:
    def __init__(self, store, vault=None):
        self.store = store
        self.vault = vault
        self.rows = {}
        self.files_recovery = {}
        self.files_recovery_until = 0
        self.files_host_degraded = False
        self.files_host_breach_streak = 0
        self.files_host_clear_streak = 0
        self.files_host_last_checked = None
        self._load_files_host_state()
        self.on_snapshot = None
        self.on_autonomy = None
        self.wake = asyncio.Event()

    def _load_files_host_state(self):
        try:
            with self.store.connection() as db:
                db.execute("CREATE TABLE IF NOT EXISTS monitor_state(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
                row = db.execute("SELECT value FROM monitor_state WHERE key='files-host'").fetchone()
                if row:
                    data = json.loads(row["value"])
                    self.files_host_degraded = bool(data.get("degraded", False))
                    self.files_host_breach_streak = int(data.get("breach_streak", 0))
                    self.files_host_clear_streak = int(data.get("clear_streak", 0))
                    lc = data.get("last_checked")
                    self.files_host_last_checked = int(lc) if isinstance(lc, int) else None
        except (sqlite3.Error, ValueError, TypeError):
            pass

    def _save_files_host_state(self):
        try:
            payload = json.dumps({
                "degraded": self.files_host_degraded,
                "breach_streak": self.files_host_breach_streak,
                "clear_streak": self.files_host_clear_streak,
                "last_checked": self.files_host_last_checked,
            })
            with self.store.connection() as db:
                db.execute("CREATE TABLE IF NOT EXISTS monitor_state(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
                db.execute("INSERT OR REPLACE INTO monitor_state(key, value) VALUES('files-host', ?)", (payload,))
        except sqlite3.Error:
            pass

    def stored(self):
        with self.store.connection() as db:
            return {row["id"]: dict(row) for row in db.execute("SELECT * FROM infrastructure_monitor")}

    def configure(self, key, settings):
        with self.store.connection() as db:
            db.execute("""INSERT INTO infrastructure_monitor(id,enabled,interval) VALUES(?,?,?)
                ON CONFLICT(id) DO UPDATE SET enabled=excluded.enabled,interval=excluded.interval""",
                       (key, settings.enabled, settings.interval))

    def record(self, key, row):
        with self.store.connection() as db:
            db.execute("""INSERT INTO infrastructure_monitor(id,last_success,last_failure) VALUES(?,?,?)
                ON CONFLICT(id) DO UPDATE SET
                last_success=coalesce(excluded.last_success,last_success),
                last_failure=coalesce(excluded.last_failure,last_failure)""",
                       (key, row["last_success"], row["last_failure"]))

    async def test(self, key, settings):
        async with httpx.AsyncClient(timeout=5, follow_redirects=False, trust_env=False) as client:
            return await self.check(client, key, SERVICES[key][1], {**settings, "enabled": True}, publish=False)

    async def check(self, client, key, port, settings, publish=True):
        url, token = configured_endpoint(key, port)
        enabled = bool(settings.get("enabled", 1))
        row = {"id": key, "name": SERVICES[key][0], "status": "unconfigured", "checked": timestamp(),
               "auth": "not checked", "details": [], "last_success": None, "last_failure": None,
               "observations": {"api": "unknown"}, "max_age_seconds": settings.get("interval", 180) * 3}
        if key in {"sonarr", "radarr", "prowlarr", "qbittorrent", "music-assistant"}:
            report = await asyncio.to_thread(files_status)
            row["observations"]["container"] = container_observation(report, key)
        host = await asyncio.to_thread(qbit_host_status) if key == "qbittorrent" and enabled else None
        if key == "qbittorrent":
            row["observations"]["vpn"] = (
                "available" if host and host[0] == "unconfigured" else
                "unhealthy_dependency" if report.get("status") in {"gluetun-unavailable", "vpn-unhealthy", "dependency-mismatch"}
                and host else "stale" if row["observations"]["container"]["status"] == "stale" else "unknown")
            row["observations"]["files_checked"] = report.get("checked")
        if host and host[0] != "unconfigured":
            row.update(status=host[0], details=[host[1]], last_failure=row["checked"] if host[0] in {"degraded", "offline"} else settings.get("last_failure"),
                       last_success=settings.get("last_success"))
            if publish:
                await asyncio.to_thread(self.record, key, row)
                self.rows[key] = row
                return row["status"]
            return row
        credential = None
        if enabled and url and self.vault:
            try:
                credential = await asyncio.to_thread(self.vault.resolve, key)
            except (ValueError, InvalidToken, OSError):
                row.update(status="unknown", details=["Vault credential is unavailable."])
                if publish:
                    self.rows[key] = row
                    return row["status"]
                return row
        if not enabled or not url or not (credential or token):
            if enabled and url:
                row.update(auth="required")
                row["observations"]["api"] = "auth_required"
            row["details"] = ["Monitoring disabled." if not enabled else
                              "Set the approved Core endpoint." if not url else "Add credentials in NEXUS Credential Vault."]
        else:
            try:
                async with asyncio.timeout(18):
                    findings = []
                    if credential and credential["kind"] == "login":
                        async with httpx.AsyncClient(timeout=5, follow_redirects=False, trust_env=False) as session:
                            login = await session.post(url + "/api/v2/auth/login", headers={"Referer": url + "/"},
                                                       data={"username": credential["username"], "password": credential["password"]})
                            login.raise_for_status()
                            if login.text.strip() != "Ok." or not session.cookies.get("SID"):
                                row.update(status="degraded", auth="rejected", details=["Service rejected the login."])
                            else:
                                row["details"] = await self.inspect(session, key, url, "", findings_out=findings)
                    else:
                        row["details"] = await self.inspect(client, key, url, credential["token"] if credential else token, findings_out=findings)
                    if findings:
                        row["observations"]["health"] = findings
                if row["auth"] != "rejected":
                    row["status"] = "degraded" if any(x.startswith("Warning:") for x in row["details"]) else "operational"
                    row["auth"] = "accepted"
                    row["observations"]["api"] = "available"
                    if key == "qbittorrent" and row["observations"]["vpn"] != "available":
                        row["status"] = "unknown"
                        row["details"].append("VPN health or qBittorrent network attachment could not be verified.")
                    row["last_success"] = row["checked"]
            except httpx.HTTPStatusError as error:
                code = error.response.status_code
                row["observations"]["api"] = "auth_rejected" if code in (401, 403) else "api_unavailable"
                row.update(status="degraded" if code in (401, 403) or code >= 500 else "unknown",
                           auth="rejected" if code in (401, 403) else "not confirmed",
                           details=[f"API returned HTTP {code}."])
            except httpx.ConnectError:
                row["observations"]["api"] = "service_unavailable"
                row.update(status="offline", details=["API connection failed."])
            except (httpx.TimeoutException, TimeoutError):
                row["observations"]["api"] = "api_unavailable"
                row.update(status="degraded", details=["API request timed out."])
            except (httpx.HTTPError, ValueError, TypeError, AttributeError, KeyError):
                row.update(status="unknown", details=["API response could not be interpreted."])
            if row["auth"] == "rejected":
                row["observations"]["api"] = "auth_rejected"
            if row["status"] in ("offline", "degraded", "unknown"):
                row["last_failure"] = row["checked"]
            if publish:
                await asyncio.to_thread(self.record, key, row)
        if host:
            row["details"].insert(0, host[1])
        for field in ("last_success", "last_failure"):
            row[field] = row[field] or settings.get(field)
        if not publish:
            return row
        self.rows[key] = row
        return row["status"]

    @staticmethod
    async def inspect(client, key, url, token, findings_out=None):
        headers = {"X-Api-Key": token} if key in ("sonarr", "radarr", "prowlarr") else {"Authorization": "Bearer " + token}

        async def request(path, command=None):
            async with client.stream("POST" if command else "GET", url + path, headers=headers,
                                     json={"command": command, "args": {}} if command else None) as reply:
                reply.raise_for_status()
                data = bytearray()
                async for chunk in reply.aiter_bytes():
                    data.extend(chunk)
                    if len(data) > 2_000_000:
                        raise ValueError("API response too large.")
            return json.loads(data)

        if key == "qbittorrent":
            info = await request("/api/v2/sync/maindata")
            state = info["server_state"]
            errors = sum(row.get("state") in {"error", "missingFiles"} for row in info.get("torrents", {}).values())
            result = [f"Down {int(state.get('dl_info_speed', 0))} B/s · up {int(state.get('up_info_speed', 0))} B/s",
                      "VPN tunnel status requires an independent check."]
            if state.get("connection_status") == "disconnected":
                result.append("Warning: qBittorrent peer network disconnected.")
            if errors:
                result.append(f"Warning: {errors} transfers report errors.")
            if 0 <= state.get("free_space_on_disk", -1) < 1024**3:
                result.append("Warning: Less than 1 GiB free on download storage.")
            return result
        if key == "music-assistant":
            def items(data):
                if isinstance(data, dict):
                    data = data.get("result")
                if not isinstance(data, list):
                    raise ValueError("Unexpected Music Assistant response.")
                return data
            players = items(await request("/api", "players/all"))
            result = [f"{sum(player.get('available') is True for player in players)} of {len(players)} players available."]
            try:
                providers = items(await request("/api", "providers"))
            except httpx.HTTPStatusError as error:
                if error.response.status_code not in (400, 404):
                    raise
                result.append("Provider status is unavailable through this server API.")
            else:
                unavailable = sum(provider.get("available") is False for provider in providers)
                result.append(f"{len(providers)} providers reported.")
                if unavailable:
                    result.append(f"Warning: {unavailable} providers unavailable.")
            return result
        api = "/api/v1" if key == "prowlarr" else "/api/v3"
        system = await request(api + "/system/status")
        if not isinstance(system.get("version"), str):
            raise ValueError("Missing application version.")
        health = await request(api + "/health")
        if not isinstance(health, list):
            raise ValueError("Invalid health response.")
        result = ["Application API responded."]
        # Report recognized categories only. Raw upstream messages can contain private paths and credentials.
        for finding in parse_arr_health(health):
            if findings_out is not None:
                findings_out.append(finding)
            warning = finding["notice"]
            if warning not in result:
                result.append(warning)
        if key != "prowlarr":
            disks = await request(api + "/diskspace")
            if not isinstance(disks, list):
                raise ValueError("Invalid storage response.")
            if any(0 <= disk.get("freeSpace", -1) < 1024**3 for disk in disks):
                result.append("Warning: Less than 1 GiB free on a reported volume.")
        return result

    async def observe_shared(self, client):
        report, hosts, mobile, dispatcher = await asyncio.gather(
            asyncio.to_thread(files_status), asyncio.to_thread(host_observations),
            asyncio.to_thread(mobile_observation), asyncio.to_thread(mobile_dispatcher_status))
        status, checked, observations = mobile
        mobile_details = []
        mobile_telemetry = None
        if dispatcher and 0 <= time() - dispatcher["checked"] <= FILES_TTL:
            mobile_telemetry = {
                "dispatcher_status": dispatcher.get("status", "unknown"),
                "core": dispatcher.get("core", observations.get("core", "unknown")),
                "feed_current": bool(dispatcher.get("feed_current", False)),
                "active_subscriptions_count": int(dispatcher.get("active_subscriptions_count", 0)),
                "expired_subscriptions_count": int(dispatcher.get("expired_subscriptions_count", 0)),
                "queue_depth": int(dispatcher.get("queue_depth", 0)),
                "delivery_failures_1h": int(dispatcher.get("delivery_failures_1h", 0)),
                "last_successful_delivery_at": dispatcher.get("last_successful_delivery_at"),
                "deduplicated_count": int(dispatcher.get("deduplicated_count", 0)),
                "checked": dispatcher["checked"],
            }
            mobile_details.append(
                f"Push dispatcher {mobile_telemetry['dispatcher_status']} · "
                f"{mobile_telemetry['active_subscriptions_count']} device(s) · "
                f"{mobile_telemetry['delivery_failures_1h']} err/1h · "
                f"{mobile_telemetry['deduplicated_count']} deduped"
            )
        self.rows["mobile-api"] = {"id": "mobile-api", "name": "ASTRA MOBILE API", "status": status,
                                   "checked": timestamp(), "details": mobile_details, "auth": "not checked",
                                   "telemetry": mobile_telemetry, "observations": observations,
                                   "expires_at": checked + MOBILE_TTL if checked else None,
                                   "last_success": timestamp() if status == "operational" else None, "last_failure": None}
        recovery = report.get("recovery")
        self.files_recovery = recovery if isinstance(recovery, dict) else {}
        checked = report.get("checked")
        self.files_recovery_until = checked + FILES_TTL if checked is not None and 0 <= time() - checked <= FILES_TTL else 0
        host_metrics = report.get("host") if isinstance(report.get("host"), dict) else None
        if host_metrics and checked is not None:
            fresh_host = 0 <= time() - checked <= FILES_TTL
            host_details = []
            warnings = []
            recovered_all = True
            if "mem_used_pct" in host_metrics:
                host_details.append(f"RAM {host_metrics['mem_used_pct']:.0f}% used ({host_metrics.get('mem_available_mb', 0):.0f} MB avail)")
                if host_metrics["mem_used_pct"] >= 92:
                    warnings.append(f"Warning: FILES RAM pressure ({host_metrics['mem_used_pct']:.0f}% used).")
                if host_metrics["mem_used_pct"] >= 85:
                    recovered_all = False
            swap_pressure = (
                host_metrics.get("swap_in_per_sec", 0) >= 20
                or host_metrics.get("swap_out_per_sec", 0) >= 20
                or host_metrics.get("mem_used_pct", 0) >= 88
                or host_metrics.get("iowait_pct", 0) >= 20
                or host_metrics.get("disk_await_ms", 0) >= 60
            )
            if "swap_used_pct" in host_metrics:
                host_details.append(f"Swap {host_metrics['swap_used_pct']:.0f}% ({host_metrics.get('swap_used_mb', 0):.0f} MB)")
                if host_metrics["swap_used_pct"] >= 75 and swap_pressure:
                    warnings.append(f"Warning: FILES swap pressure ({host_metrics['swap_used_pct']:.0f}% used with active pressure).")
                if host_metrics["swap_used_pct"] >= 65 and swap_pressure:
                    recovered_all = False
            if "cpu_pct" in host_metrics or "iowait_pct" in host_metrics:
                host_details.append(f"CPU {host_metrics.get('cpu_pct', 0):.0f}% · IOwait {host_metrics.get('iowait_pct', 0):.0f}%")
                if host_metrics.get("iowait_pct", 0) >= 30:
                    warnings.append(f"Warning: FILES disk IOwait elevated ({host_metrics['iowait_pct']:.0f}%).")
                if host_metrics.get("iowait_pct", 0) >= 15:
                    recovered_all = False
            if "disk_await_ms" in host_metrics:
                host_details.append(f"Disk await {host_metrics['disk_await_ms']:.1f} ms")
                if host_metrics["disk_await_ms"] >= 100:
                    warnings.append(f"Warning: FILES disk I/O latency elevated ({host_metrics['disk_await_ms']:.1f} ms).")
                if host_metrics["disk_await_ms"] >= 60:
                    recovered_all = False
            if "load_1m" in host_metrics:
                host_details.append(f"Load {host_metrics['load_1m']:.2f}")
                if host_metrics["load_1m"] >= 8.0:
                    warnings.append(f"Warning: FILES load average high ({host_metrics['load_1m']:.2f}).")
                if host_metrics["load_1m"] >= 4.5:
                    recovered_all = False
            if fresh_host and checked != self.files_host_last_checked:
                # Require 3 distinct consecutive collector samples to enter or exit degraded (debounce + hysteresis).
                self.files_host_last_checked = checked
                min_samples = int(os.environ.get("ASTRA_FILES_HOST_DEBOUNCE", "3"))
                if warnings:
                    self.files_host_breach_streak += 1
                    self.files_host_clear_streak = 0
                    if self.files_host_breach_streak >= min_samples:
                        self.files_host_degraded = True
                elif recovered_all:
                    self.files_host_clear_streak += 1
                    self.files_host_breach_streak = 0
                    if self.files_host_clear_streak >= min_samples:
                        self.files_host_degraded = False
                else:
                    self.files_host_breach_streak = 0
                    self.files_host_clear_streak = 0
                await asyncio.to_thread(self._save_files_host_state)
            host_status = "unknown" if not fresh_host else ("degraded" if self.files_host_degraded else "operational")
            self.rows["files-host"] = {
                "id": "files-host", "name": "FILES Host Resources", "status": host_status,
                "checked": timestamp(), "details": host_details + warnings, "auth": "not checked",
                "telemetry": host_metrics, "observations": {"host": "observed" if fresh_host else "stale"},
                "expires_at": checked + FILES_TTL, "max_age_seconds": 540,
                "last_success": timestamp() if host_status == "operational" else None, "last_failure": None,
            }
        flare_url, _ = configured_endpoint("flaresolverr", 8191)
        dns_url, _ = configured_endpoint("adguard-dns", 53)

        async def flare():
            if not flare_url:
                return "unknown"
            try:
                async with asyncio.timeout(5), client.stream("GET", flare_url + "/") as reply:
                    if reply.status_code in (401, 403):
                        return "auth_required"
                    if reply.status_code != 200:
                        return "api_unavailable"
                    body = bytearray()
                    async for chunk in reply.aiter_bytes(chunk_size=1024):
                        body.extend(chunk)
                        if len(body) > 4096:
                            return "unknown"
                    data = json.loads(body)
                    return "available" if isinstance(data, dict) and data.get("msg") == "FlareSolverr is ready!" else "unknown"
            except httpx.ConnectError:
                return "service_unavailable"
            except (httpx.TimeoutException, TimeoutError):
                return "api_unavailable"
            except (httpx.HTTPError, ValueError):
                return "unknown"

        dns_endpoint = urlsplit(dns_url)
        dns = (dns_health(dns_endpoint.hostname, dns_endpoint.port or 53)
               if dns_endpoint.hostname else asyncio.sleep(0, result="unknown"))
        dns, solver = await asyncio.gather(dns, flare())
        flare_on_files = not flare_url or urlsplit(flare_url).hostname == "192.168.68.83"
        for key in OBSERVERS:
            checked = None
            container = container_observation(report, "adguardhome" if key == "adguard-dns" else key)
            observation = {"container": container} if (key in {"adguard-dns", "gluetun"} or (key == "flaresolverr" and flare_on_files)) else {}
            if key in {"speech", "astra-2-ollama"}:
                status, checked = hosts.get(key, ("unknown", None))
                if checked is not None and not 0 <= time() - checked <= 360:
                    status = "unknown"
                    observation["watchdog"] = "stale"
                else:
                    observation["watchdog"] = status
            elif key == "gluetun":
                checked = container["checked"]
                status = "offline" if container["running"] is False else (
                    {"healthy": "operational", "unhealthy": "degraded", "starting": "degraded"}.get(container["health"], "unknown"))
                observation["vpn"] = (
                    "available" if status == "operational" else "unhealthy_dependency" if status in {"offline", "degraded"}
                    else container["status"])
            else:
                signal = dns if key == "adguard-dns" else solver
                observation["dns" if key == "adguard-dns" else "api"] = signal
                status = {"available": "operational", "unavailable": "offline", "service_unavailable": "offline",
                          "api_unavailable": "degraded", "auth_required": "unconfigured"}.get(signal, "unknown")
            extra = {}
            if key == "adguard-dns":
                ag = await asyncio.to_thread(adguard_status)
                if ag and 0 <= time() - ag["checked"] <= FILES_TTL:
                    p_srv, s_srv, sync_info = ag.get("primary") or {}, ag.get("secondary") or {}, ag.get("sync") or {}
                    p_ok, s_ok = bool(p_srv.get("dns_ok")), bool(s_srv.get("dns_ok"))
                    if not p_ok and not s_ok:
                        status = "offline"
                        observation["dns"] = "unavailable"
                    elif (not p_ok or not s_ok or not p_srv.get("blocking_effective", True)
                          or not s_srv.get("blocking_effective", True)
                          or sync_info.get("ok") is False or sync_info.get("drift") is True):
                        status = "degraded"
                        observation["dns"] = "available"
                    else:
                        status = "operational"
                        observation["dns"] = "available"
                    comb = ag.get("combined") or {}
                    ag_details = [
                        f"Redundancy: {ag.get('redundancy', 'unknown')} · {comb.get('total_queries', 0)} queries ({comb.get('blocked_pct', 0)}% blocked)",
                        f"Avg latency: {comb.get('avg_latency_ms', '—')} ms · Sync: {'OK' if sync_info.get('ok') else 'Issue'}",
                    ]
                    if isinstance(comb.get("avg_latency_ms"), (int, float)) and comb["avg_latency_ms"] >= 250:
                        ag_details.append(f"Warning: Sustained elevated DNS latency ({comb['avg_latency_ms']} ms).")
                        if status == "operational":
                            status = "degraded"
                    extra = {"telemetry": ag, "details": ag_details, "expires_at": ag["checked"] + FILES_TTL}
            self.rows[key] = {"id": key, "name": OBSERVERS[key], "status": status, "checked": timestamp(),
                              "details": extra.get("details", []), "auth": "not checked", "observations": observation,
                              "telemetry": extra.get("telemetry"),
                              "expires_at": extra.get("expires_at", checked + (FILES_TTL if key == "gluetun" else 360) if checked else None),
                              "max_age_seconds": 540, "last_success": timestamp() if status == "operational" else None, "last_failure": None}

        ha_url = os.getenv("HOME_ASSISTANT_URL", "").strip().rstrip("/")
        if ha_url and os.getenv("HOME_ASSISTANT_ENABLED", "").strip().lower() in {"1", "true", "yes", "on"}:
            from .vault import home_assistant_token
            ha_token = home_assistant_token() or os.getenv("HOME_ASSISTANT_TOKEN", "").strip()
            core_docker, mqtt_ok, matter_ok = await asyncio.gather(
                asyncio.to_thread(core_docker_status),
                tcp_reachable("127.0.0.1", 1883),
                tcp_reachable("127.0.0.1", 5580),
            )
            ha_host = urlsplit(ha_url).hostname or "127.0.0.1"
            ha_status, ha_api_obs, latency_ms, integration_errors = "unknown", "unknown", None, 0
            ha_details = []
            t0 = time()
            try:
                headers = {"Authorization": "Bearer " + ha_token} if ha_token else {}
                async with asyncio.timeout(5), client.stream("GET", ha_url + "/api/", headers=headers) as reply:
                    latency_ms = round((time() - t0) * 1000.0, 1)
                    if reply.status_code == 200:
                        ha_status, ha_api_obs = "operational", "available"
                    elif reply.status_code in (401, 403):
                        ha_status, ha_api_obs = "degraded", "auth_rejected"
                        ha_details.append(f"API returned HTTP {reply.status_code}.")
                    else:
                        ha_status, ha_api_obs = "degraded", "api_unavailable"
                        ha_details.append(f"API returned HTTP {reply.status_code}.")
            except httpx.ConnectError:
                ha_status, ha_api_obs = "offline", "service_unavailable"
                ha_details.append("Home Assistant API connection failed.")
            except (httpx.TimeoutException, TimeoutError):
                ha_status, ha_api_obs = "degraded", "api_unavailable"
                ha_details.append("Home Assistant API request timed out.")
            except httpx.HTTPError:
                ha_status, ha_api_obs = "unknown", "unknown"
            if ha_status == "operational" and (not mqtt_ok or not matter_ok):
                ha_status = "degraded"
                if not mqtt_ok:
                    ha_details.append("Warning: Mosquitto MQTT (1883) unreachable.")
                if not matter_ok:
                    ha_details.append("Warning: Matter Server (5580) unreachable.")
            containers_info = core_docker.get("containers", {}) if isinstance(core_docker, dict) else {}
            ha_c = containers_info.get("homeassistant", {}) if isinstance(containers_info, dict) else {}
            ha_mem_mb = ha_c.get("mem_mb")
            ha_uptime = ha_c.get("uptime_sec")
            if latency_ms is not None:
                ha_details.insert(0, f"API {latency_ms:.0f} ms · MQTT {'OK' if mqtt_ok else 'DOWN'} · Matter {'OK' if matter_ok else 'DOWN'}")
            self.rows["home-assistant"] = {
                "id": "home-assistant", "name": "Home Assistant", "status": ha_status,
                "checked": timestamp(), "details": ha_details,
                "auth": "accepted" if ha_api_obs == "available" else ("rejected" if ha_api_obs == "auth_rejected" else "not checked"),
                "telemetry": {
                    "host": "ASTRA-CORE" if ha_host in {"127.0.0.1", "localhost", "192.168.68.85"} else ha_host,
                    "latency_ms": latency_ms,
                    "mqtt_connected": mqtt_ok,
                    "matter_connected": matter_ok,
                    "mem_mb": ha_mem_mb,
                    "uptime_sec": ha_uptime,
                    "integration_errors": integration_errors,
                    "containers": containers_info,
                },
                "observations": {"api": ha_api_obs, "mqtt": "available" if mqtt_ok else "unavailable", "matter": "available" if matter_ok else "unavailable"},
                "max_age_seconds": 540,
                "last_success": timestamp() if ha_status == "operational" else None,
                "last_failure": timestamp() if ha_status in ("offline", "degraded") else None,
            }

    def snapshot(self):
        now = time()
        results = []
        for original in self.rows.values():
            row = dict(original)
            observations = dict(row.get("observations", {}))
            age = now - datetime.fromisoformat(row["checked"]).timestamp()
            stale = age > row.get("max_age_seconds", 540) or (
                row.get("expires_at") is not None and now > row["expires_at"])
            container = observations.get("container")
            if container and container["checked"] is not None and now - container["checked"] > FILES_TTL:
                observations["container"] = {**container, "status": "stale", "running": None, "health": None}
            if row["id"] == "qbittorrent" and observations.get("files_checked") is not None and (
                    now - observations["files_checked"] > FILES_TTL):
                observations["vpn"] = "stale"
                row["status"] = "unknown"
            if row["id"] in {"flaresolverr", "music-assistant", "prowlarr"} and not stale and now <= self.files_recovery_until:
                report = self.files_recovery.get(row["id"])
                if report and not 0 <= now - report.get("checked", 0) <= 86400:
                    report = None
                if report:
                    observations["recovery"] = report
            if stale:
                row["status"] = "unknown"
            row["freshness"] = "stale" if stale else "current"
            row["observations"] = observations
            results.append(row)
        _, per_component = classify_infrastructure(results, grouped=True)
        for row in results:
            row["classifications"] = per_component.get(row["id"], [])
        return results

    def classifications(self):
        return classify_infrastructure(self.snapshot())

    async def poll(self):
        from .plex import plex_health
        due = {}
        plex_due = shared_due = autonomy_due = 0
        async with httpx.AsyncClient(timeout=5, follow_redirects=False, trust_env=False) as client:
            while True:
                try:
                    settings = await asyncio.to_thread(self.stored)
                    now = asyncio.get_running_loop().time()
                    if now >= plex_due:
                        plex = await plex_health()
                        self.rows["plex"] = {"id": "plex", "name": "Plex", "checked": timestamp(), **plex}
                        plex_due = now + 180
                    if now >= shared_due:
                        await self.observe_shared(client)
                        shared_due = now + 120
                    keys = [key for key in SERVICES if due.get(key, 0) <= now]
                    results = await asyncio.gather(*(self.check(client, key, SERVICES[key][1], settings.get(key, {}))
                                                     for key in keys), return_exceptions=True)
                    for key, status in zip(keys, results):
                        delay = settings.get(key, {}).get("interval", 180)
                        due[key] = now + delay * (2 if isinstance(status, Exception) or status == "offline" else 1)
                    if self.on_autonomy is not None and now >= autonomy_due:
                        try:
                            await self.on_autonomy()
                        except Exception:
                            pass
                        autonomy_due = now + 600
                    if self.on_snapshot is not None:
                        await asyncio.to_thread(self.on_snapshot)
                except (OSError, sqlite3.Error):
                    pass
                try:
                    await asyncio.wait_for(self.wake.wait(), timeout=30)
                except TimeoutError:
                    continue
                self.wake.clear()
                due.clear()


def install(app, require, response, read_json, ApiError, monitor):
    @app.get("/nexus-admin/infrastructure")
    async def configuration(request: Request):
        await require(request)
        records = await asyncio.to_thread(monitor.stored)
        return response({"services": [{"id": key, "name": name, "endpoint": configured_endpoint(key, port)[0],
                                       "enabled": bool(records.get(key, {}).get("enabled", 1)),
                                       "interval": records.get(key, {}).get("interval", 180)}
                                      for key, (name, port) in SERVICES.items()]})

    @app.put("/nexus-admin/infrastructure/{key}")
    async def configure(request: Request, key: str):
        await require(request)
        if key not in SERVICES:
            raise ApiError(404, "unknown_service", "Unknown infrastructure service.")
        settings = await read_json(request, Settings)
        await asyncio.to_thread(monitor.configure, key, settings)
        monitor.wake.set()
        return response({"saved": True})

    @app.post("/nexus-admin/dns/test")
    async def dns_test(request: Request):
        await require(request)
        body = await request.json()
        target = str((body or {}).get("target", "primary")).lower()
        if target not in {"primary", "secondary"}:
            raise ApiError(422, "invalid_target", "Target must be primary or secondary.")
        ip = "192.168.68.83" if target == "primary" else "192.168.68.85"
        t0 = time()
        res_a = await dns_health(ip, 53)
        latency_ms = round((time() - t0) * 1000.0, 1)
        proc = await asyncio.create_subprocess_exec(
            "/usr/bin/dig", "@" + ip, "doubleclick.net", "A", "+short", "+time=2", "+tries=1",
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
        out, _ = await asyncio.wait_for(proc.communicate(), 4)
        ans = [ln.strip() for ln in out.decode(errors="ignore").splitlines() if ln.strip()]
        blocked = any(a in ("0.0.0.0", "::") for a in ans)
        return response({"target": target, "ip": ip, "resolution": res_a, "latency_ms": latency_ms, "ad_blocking": blocked})

    @app.post("/nexus-admin/dns/sync")
    async def dns_sync(request: Request):
        await require(request)
        proto = "http"
        try:
            async with httpx.AsyncClient(timeout=15.0, trust_env=False) as client:
                reply = await client.post(f"{proto}://127.0.0.1:8084/api/v1/sync")
                ok = 200 <= reply.status_code < 300
                monitor.wake.set()
                return response({"triggered": ok, "status_code": reply.status_code})
        except httpx.HTTPError as exc:
            raise ApiError(502, "sync_failed", f"AdGuard sync trigger failed: {type(exc).__name__}") from None

    @app.post("/nexus-admin/dns/refresh")
    async def dns_refresh(request: Request):
        await require(request)
        monitor.wake.set()
        return response({"refreshed": True})
