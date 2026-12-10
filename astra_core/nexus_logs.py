"""Unified Secret-Redacted Log Explorer for NEXUS Operations."""

from __future__ import annotations

import asyncio
import re
import subprocess
from typing import Any

SECRET_PATTERNS = [
    (re.compile(r"(X-Plex-Token[=:]\s*)([^\s&\"']+)", re.I), r"\1[REDACTED]"),
    (re.compile(r"(Authorization:\s*Bearer\s+)([^\s\"']+)", re.I), r"\1[REDACTED]"),
    (re.compile(r"((?:api[_-]?key|token|password|secret|passwd|wireguard[_-]?private[_-]?key)[=:]\s*)([^\s&\"',;]+)", re.I), r"\1[REDACTED]"),
    (re.compile(r"\beyJ[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{10,}\b"), "[REDACTED_JWT]"),
]

# Allowlisted local, API, and scoped-broker log sources (zero arbitrary file or shell access)
LOG_SOURCES: dict[str, dict[str, str]] = {
    "astra-core": {"label": "ASTRA Core (systemd)", "host": "ASTRA-CORE", "kind": "journal", "unit": "astra-core.service"},
    "plex": {"label": "Plex Media Server (systemd)", "host": "ASTRA-CORE", "kind": "journal", "unit": "plexmediaserver.service"},
    "astra-nas-backup": {"label": "ASTRA Encrypted Backup (systemd)", "host": "ASTRA-CORE", "kind": "journal", "unit": "astra-nas-backup.service"},
    "astra-adguard-status": {"label": "AdGuard Telemetry Collector", "host": "ASTRA-CORE", "kind": "journal", "unit": "astra-adguard-status.service"},
    "docker": {"label": "Docker Engine (ASTRA-CORE)", "host": "ASTRA-CORE", "kind": "journal", "unit": "docker.service"},
    "home-assistant": {"label": "Home Assistant (Docker)", "host": "ASTRA-CORE", "kind": "broker_docker", "unit": "homeassistant"},
    "matter-server": {"label": "Matter Server (Docker)", "host": "ASTRA-CORE", "kind": "broker_docker", "unit": "matter-server"},
    "mosquitto": {"label": "Mosquitto MQTT (Docker)", "host": "ASTRA-CORE", "kind": "broker_docker", "unit": "mosquitto"},
    "govee2mqtt": {"label": "Govee2MQTT (Docker)", "host": "ASTRA-CORE", "kind": "broker_docker", "unit": "govee2mqtt"},
    "maintainerr": {"label": "Maintainerr (Docker)", "host": "ASTRA-CORE", "kind": "broker_docker", "unit": "maintainerr"},
    "flaresolverr": {"label": "FlareSolverr (Docker)", "host": "ASTRA-CORE", "kind": "broker_docker", "unit": "flaresolverr"},
    "adguard-secondary": {"label": "AdGuard Home Secondary (Docker)", "host": "ASTRA-CORE", "kind": "broker_docker", "unit": "adguardhome"},
    "adguard-sync": {"label": "AdGuardHome Sync (Docker)", "host": "ASTRA-CORE", "kind": "broker_docker", "unit": "adguardhome-sync"},
    "sonarr": {"label": "Sonarr Application Logs", "host": "FILES", "kind": "arr_api", "unit": "sonarr"},
    "radarr": {"label": "Radarr Application Logs", "host": "FILES", "kind": "arr_api", "unit": "radarr"},
    "prowlarr": {"label": "Prowlarr Application Logs", "host": "FILES", "kind": "arr_api", "unit": "prowlarr"},
    "lidarr": {"label": "Lidarr (Docker)", "host": "FILES", "kind": "files_docker", "unit": "lidarr"},
    "qbittorrent": {"label": "qBittorrent (Docker)", "host": "FILES", "kind": "files_docker", "unit": "qbittorrent"},
    "gluetun": {"label": "Gluetun VPN (Docker)", "host": "FILES", "kind": "files_docker", "unit": "gluetun"},
    "music-assistant": {"label": "Music Assistant (Docker)", "host": "FILES", "kind": "files_docker", "unit": "music-assistant"},
    "adguard-primary": {"label": "AdGuard Home Primary (Docker)", "host": "FILES", "kind": "files_docker", "unit": "adguardhome"},
    "mobile-api": {"label": "ASTRA Mobile & Push (Docker)", "host": "FILES", "kind": "files_docker", "unit": "astra-mobile-api"},
    "ollama-gpu": {"label": "Ollama GPU Inference (systemd)", "host": "ASTRA-2", "kind": "astra2_service", "unit": "ollama.service"},
    "nexus-audit": {"label": "NEXUS Action & Admin Audit", "host": "ASTRA-CORE", "kind": "audit", "unit": ""},
    "incidents": {"label": "Incident Center Events", "host": "Ecosystem", "kind": "incidents", "unit": ""},
}


def redact_line(text: str) -> str:
    out = text
    for pat, repl in SECRET_PATTERNS:
        out = pat.sub(repl, out)
    return out


def list_log_sources() -> list[dict[str, str]]:
    return [
        {"id": sid, "label": meta["label"], "host": meta["host"], "kind": meta["kind"]}
        for sid, meta in LOG_SOURCES.items()
    ]


def _classify_severity(clean: str) -> str:
    low = clean.lower()
    if any(k in low for k in (" error", "[error]", "[err]", "traceback", "failed", "critical", "exception", "fatal")):
        return "error"
    if any(k in low for k in (" warn", "[warn]", "degraded", "timeout")):
        return "warning"
    return "info"


def _read_journal(unit: str, lines: int) -> tuple[list[dict[str, str]], str]:
    n = max(10, min(int(lines), 500))
    try:
        proc = subprocess.run(
            ["journalctl", "-u", unit, "-n", str(n), "--no-pager", "-o", "short-iso"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if proc.returncode != 0:
            err = (proc.stderr or "").strip() or f"journalctl exited {proc.returncode}"
            return [], redact_line(err[:200])
        out = []
        for raw in proc.stdout.splitlines():
            clean = redact_line(raw)
            out.append({"line": clean, "severity": _classify_severity(clean)})
        return out, ""
    except FileNotFoundError:
        return [], "journalctl is unavailable on this host."
    except subprocess.TimeoutExpired:
        return [], "Log read timed out."
    except Exception as exc:
        return [], redact_line(str(exc)[:180])


async def query_logs(
    source_id: str,
    *,
    lines: int = 150,
    severity: str = "",
    q: str = "",
    page: int = 1,
    page_size: int = 50,
    audit_store=None,
    incidents_mgr=None,
    media_manager=None,
    broker_runner=None,
) -> dict[str, Any]:
    meta = LOG_SOURCES.get(source_id)
    if meta is None:
        return {
            "source": source_id, "ok": False, "error": f"Unknown log source '{source_id}'.",
            "entries": [], "total": 0, "count": 0, "page": 1, "page_size": page_size, "total_pages": 1,
        }

    entries: list[dict[str, str]] = []
    err = ""
    if meta["kind"] == "journal":
        entries, err = await asyncio.to_thread(_read_journal, meta["unit"], lines)
    elif meta["kind"] == "broker_docker":
        if broker_runner is None:
            err = "Scoped broker unavailable for Docker logs."
        else:
            res = await asyncio.to_thread(broker_runner, ["docker", "logs", meta["unit"]])
            if not res.get("ok"):
                err = redact_line(str(res.get("error") or "Docker log read failed"))
            else:
                for raw in str(res.get("logs") or "").splitlines():
                    clean = redact_line(raw)
                    if clean.strip():
                        entries.append({"line": clean, "severity": _classify_severity(clean)})
    elif meta["kind"] == "files_docker":
        if broker_runner is None:
            err = "Scoped broker unavailable for FILES Docker logs."
        else:
            res = await asyncio.to_thread(broker_runner, ["remote", "files", "docker", "logs", meta["unit"]])
            if not res.get("ok"):
                err = redact_line(str(res.get("error") or "FILES Docker log read failed"))
            else:
                for raw in str(res.get("logs") or "").splitlines():
                    clean = redact_line(raw)
                    if clean.strip():
                        entries.append({"line": clean, "severity": _classify_severity(clean)})
    elif meta["kind"] == "astra2_service":
        if broker_runner is None:
            err = "Scoped broker unavailable for ASTRA-2 service logs."
        else:
            res = await asyncio.to_thread(broker_runner, ["remote", "astra-2", "service", "logs", meta["unit"]])
            if not res.get("ok"):
                err = redact_line(str(res.get("error") or "ASTRA-2 log read failed"))
            else:
                for raw in str(res.get("logs") or "").splitlines():
                    clean = redact_line(raw)
                    if clean.strip():
                        entries.append({"line": clean, "severity": _classify_severity(clean)})
    elif meta["kind"] == "arr_api" and media_manager is not None:
        try:
            async with media_manager.service(meta["unit"]) as svc:
                data = await svc.request("/log", query={"page": 1, "pageSize": min(200, max(20, lines)), "sortKey": "time", "sortDirection": "descending"})
                for rec in reversed((data or {}).get("records") or []):
                    lvl = str(rec.get("level") or "info").lower()
                    sev = "error" if lvl in {"error", "fatal"} else ("warning" if lvl == "warn" else "info")
                    line = f"{rec.get('time','')} [{lvl.upper()}] {rec.get('logger','')}: {rec.get('message','')}"
                    if rec.get("exception"):
                        line += f" | {str(rec['exception'])[:180]}"
                    entries.append({"line": redact_line(line), "severity": sev})
        except Exception as exc:
            err = redact_line(str(exc)[:180])
    elif meta["kind"] == "audit" and audit_store is not None:
        rows = await asyncio.to_thread(audit_store.query_audit, limit=min(300, max(20, lines)), q=q)
        for r in rows:
            sev = "error" if r.get("status") not in {"ok", "verified", "completed"} else "info"
            line = f"{r.get('timestamp','')} [{r.get('risk_tier','').upper()}] {r.get('action','')} target={r.get('target','')} status={r.get('status','')} ({r.get('correlation_id','')}) {r.get('summary','')}"
            if r.get("error"):
                line += f" ERROR: {r['error']}"
            entries.append({"line": redact_line(line), "severity": sev})
    elif meta["kind"] == "incidents" and incidents_mgr is not None:
        data = await asyncio.to_thread(incidents_mgr.list_incidents, limit=min(250, max(20, lines)))
        for inc in data.get("incidents", []):
            sev = "error" if inc.get("severity") in {"critical", "high"} else ("warning" if inc.get("severity") == "warning" else "info")
            line = f"{inc.get('last_observed_at','')} [{inc.get('state','').upper()}] {inc.get('host','')} {inc.get('component_id','')}: {inc.get('summary') or inc.get('title') or inc.get('category','')}"
            entries.append({"line": redact_line(line), "severity": sev})

    if severity in {"info", "warning", "error"}:
        entries = [e for e in entries if e["severity"] == severity]
    if q:
        ql = q.lower()
        entries = [e for e in entries if ql in e["line"].lower()]

    total = len(entries)
    ps = max(10, min(200, int(page_size)))
    total_pages = max(1, (total + ps - 1) // ps)
    pg = max(1, min(total_pages, int(page)))
    ordered = list(reversed(entries))
    start = (pg - 1) * ps
    paged = ordered[start:start + ps]

    return {
        "source": source_id,
        "label": meta["label"],
        "host": meta["host"],
        "ok": not bool(err),
        "error": err,
        "total": total,
        "count": len(paged),
        "page": pg,
        "page_size": ps,
        "total_pages": total_pages,
        "entries": paged,
    }
