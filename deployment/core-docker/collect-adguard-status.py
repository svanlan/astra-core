#!/usr/bin/env python3
"""Collect combined AdGuard Home DNS health, stats, device names, and sync telemetry for NEXUS."""
import base64
import json
import os
from pathlib import Path
import subprocess
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

PROTO = "http"
OUT = Path("/run/astra-adguard-status.json")
HISTORY = Path("/var/lib/astra/adguard-telemetry-history.json")
PASS_FILE = Path("/etc/astra/adguard.pass")
CORE_DOCKER = Path("/run/astra-core-docker-status.json")
HA_CONFIG_ENTRIES = Path("/var/lib/astra/homeassistant/config/.storage/core.config_entries")
PRIMARY_IP = "192.168.68.83"
SECONDARY_IP = "192.168.68.85"
MAX_HISTORY = 288

INFRA_HOSTS = {
    "192.168.68.1": "Deco XE75 Pro Gateway",
    "192.168.68.81": "ASTRA-2 (GPU/Kiosk)",
    "192.168.68.83": "FILES (NAS / Primary DNS)",
    "192.168.68.85": "ASTRA-CORE (Core / Secondary DNS)",
}


def _known_devices():
    names = dict(INFRA_HOSTS)
    try:
        if HA_CONFIG_ENTRIES.exists():
            data = json.loads(HA_CONFIG_ENTRIES.read_text())
            for e in (data.get("data") or {}).get("entries") or []:
                d = e.get("data") or {}
                title = str(e.get("title") or "").strip()
                if not title:
                    continue
                for k in ("host", "ip_address"):
                    val = str(d.get(k) or "").strip()
                    if val.startswith("192.168.") and val not in names and "/" not in val and ":" not in val:
                        names[val] = title
    except (OSError, ValueError):
        pass
    return names


def _auth_header():
    if not PASS_FILE.exists():
        return {}
    pwd = PASS_FILE.read_text().strip()
    token = base64.b64encode(f"admin:{pwd}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


def _api_get(host, path, headers, timeout=4.0):
    req = Request(f"{PROTO}://{host}:8082{path}", headers=headers)
    with urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read(2_000_000).decode())


def _dig_probe(host, domain, rtype="A", tcp=False):
    cmd = ["/usr/bin/dig", f"@{host}", domain, rtype, "+short", "+time=2", "+tries=1"]
    if tcp:
        cmd.append("+tcp")
    t0 = time.monotonic()
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=4, check=False)
        ms = round((time.monotonic() - t0) * 1000.0, 1)
        lines = [ln.strip() for ln in res.stdout.splitlines() if ln.strip() and not ln.startswith(";")]
        return res.returncode == 0 and bool(lines), lines, ms
    except (OSError, subprocess.SubprocessError):
        return False, [], None


def _probe_server(name, ip, headers):
    ok_a, ans_a, lat_ms = _dig_probe(ip, "example.com", "A")
    ok_blk, ans_blk, _ = _dig_probe(ip, "doubleclick.net", "A")
    blocking_effective = ok_blk and any(a in ("0.0.0.0", "::") for a in ans_blk)

    api_ok = False
    protection_enabled = None
    filtering_enabled = None
    running = None
    version = None
    total_queries = 0
    blocked_queries = 0
    avg_processing_ms = None
    upstream_errors = 0
    active_rules = 0
    last_filter_update = None
    user_rules_count = 0
    querylog_interval_hours = None
    top_clients = []
    top_blocked = []

    try:
        st = _api_get(ip, "/control/status", headers)
        api_ok = True
        protection_enabled = bool(st.get("protection_enabled"))
        running = bool(st.get("running"))
        version = st.get("version")
    except (HTTPError, URLError, OSError, ValueError):
        pass

    if api_ok:
        try:
            stats = _api_get(ip, "/control/stats", headers)
            total_queries = int(stats.get("num_dns_queries") or 0)
            blocked_queries = int(stats.get("num_blocked_filtering") or 0)
            avg_sec = stats.get("avg_processing_time")
            if isinstance(avg_sec, (int, float)):
                avg_processing_ms = round(float(avg_sec) * 1000.0, 2)
            for row in (stats.get("top_clients") or [])[:25]:
                if isinstance(row, dict):
                    for k, v in row.items():
                        top_clients.append({"client": str(k), "count": int(v)})
            for row in (stats.get("top_blocked_domains") or [])[:10]:
                if isinstance(row, dict):
                    for k, v in row.items():
                        top_blocked.append({"domain": str(k), "count": int(v)})
        except (HTTPError, URLError, OSError, ValueError):
            pass
        try:
            flt = _api_get(ip, "/control/filtering/status", headers)
            filtering_enabled = bool(flt.get("enabled"))
            user_rules_count = len([r for r in (flt.get("user_rules") or []) if str(r).strip() and not str(r).strip().startswith("#")])
            for f in flt.get("filters") or []:
                if f.get("enabled"):
                    active_rules += int(f.get("rules_count") or 0)
                    lu = f.get("last_updated")
                    if lu and (last_filter_update is None or str(lu) > str(last_filter_update)):
                        last_filter_update = str(lu)
        except (HTTPError, URLError, OSError, ValueError):
            pass
        try:
            ql = _api_get(ip, "/control/querylog/config", headers)
            iv = ql.get("interval")
            if isinstance(iv, (int, float)) and iv > 0:
                querylog_interval_hours = round(iv / 3600000.0, 1)
        except (HTTPError, URLError, OSError, ValueError):
            pass

    status = "operational" if (ok_a and blocking_effective and (protection_enabled is not False) and (filtering_enabled is not False)) else (
        "offline" if not ok_a else "degraded"
    )
    blocked_pct = round(100.0 * blocked_queries / total_queries, 2) if total_queries > 0 else 0.0
    return {
        "name": name,
        "ip": ip,
        "status": status,
        "dns_ok": ok_a,
        "blocking_effective": blocking_effective,
        "dns_latency_ms": lat_ms,
        "api_ok": api_ok,
        "running": running,
        "version": version,
        "protection_enabled": protection_enabled,
        "filtering_enabled": filtering_enabled,
        "querylog_interval_hours": querylog_interval_hours,
        "total_queries": total_queries,
        "blocked_queries": blocked_queries,
        "blocked_pct": blocked_pct,
        "avg_processing_ms": avg_processing_ms,
        "upstream_errors": upstream_errors,
        "active_rules": active_rules,
        "user_rules_count": user_rules_count,
        "last_filter_update": last_filter_update,
        "top_clients": top_clients,
        "top_blocked": top_blocked,
        "admin_url": f"{PROTO}://{ip}:8082",
    }


def _sync_status(primary, secondary):
    sync_ok = False
    last_sync = None
    sync_error = None
    try:
        req = Request(f"{PROTO}://127.0.0.1:8084/api/v1/status")
        with urlopen(req, timeout=3.0) as resp:
            data = json.loads(resp.read(65536).decode())
            origin_err = (data.get("origin") or {}).get("error")
            rep_errs = [r.get("error") for r in (data.get("replicas") or []) if r.get("error")]
            if origin_err or rep_errs:
                sync_ok = False
                sync_error = str(origin_err or rep_errs[0])[:200]
            else:
                sync_ok = True
            last_sync = data.get("lastSync") or data.get("last_sync")
    except (HTTPError, URLError, OSError, ValueError) as exc:
        sync_ok = False
        sync_error = str(exc)[:120]

    drift = False
    if primary["api_ok"] and secondary["api_ok"]:
        if (primary["filtering_enabled"] != secondary["filtering_enabled"]
                or primary["protection_enabled"] != secondary["protection_enabled"]
                or primary["user_rules_count"] != secondary["user_rules_count"]):
            drift = True
    return {"ok": sync_ok, "last_sync": last_sync, "drift": drift, "error": sync_error}


def main():
    now = int(time.time())
    headers = _auth_header()
    known = _known_devices()
    primary = _probe_server("FILES — Primary DNS", PRIMARY_IP, headers)
    secondary = _probe_server("ASTRA-CORE — Secondary DNS", SECONDARY_IP, headers)

    try:
        cd = json.loads(CORE_DOCKER.read_text())
        ag = (cd.get("containers") or {}).get("adguardhome") or {}
        secondary["uptime_sec"] = ag.get("uptime_sec")
        secondary["mem_mb"] = ag.get("mem_mb")
    except (OSError, ValueError):
        pass

    sync = _sync_status(primary, secondary)

    total_q = primary["total_queries"] + secondary["total_queries"]
    total_b = primary["blocked_queries"] + secondary["blocked_queries"]
    combined_pct = round(100.0 * total_b / total_q, 2) if total_q > 0 else 0.0

    # Merge & deduplicate real client IPs across both servers (ignoring legacy Docker NAT 172.17.0.1 for unique client count)
    client_totals = {}
    for srv in (primary, secondary):
        for item in srv["top_clients"]:
            ip = item["client"]
            client_totals[ip] = client_totals.get(ip, 0) + item["count"]
    real_clients = {k: v for k, v in client_totals.items() if not k.startswith("172.17.")}
    top_clients = [
        {
            "client": f"{known[k]} ({k})" if k in known else k,
            "ip": k,
            "kind": "infra" if k in INFRA_HOSTS else "device",
            "count": v,
        }
        for k, v in sorted(real_clients.items(), key=lambda x: -x[1])[:10]
    ]

    blocked_totals = {}
    for srv in (primary, secondary):
        for item in srv["top_blocked"]:
            blocked_totals[item["domain"]] = blocked_totals.get(item["domain"], 0) + item["count"]
    top_blocked = [{"domain": k, "count": v} for k, v in sorted(blocked_totals.items(), key=lambda x: -x[1])[:10]]

    latencies = [x for x in (primary["dns_latency_ms"], secondary["dns_latency_ms"]) if isinstance(x, (int, float))]
    avg_lat = round(sum(latencies) / len(latencies), 1) if latencies else None

    if primary["dns_ok"] and secondary["dns_ok"]:
        redundancy = "redundant"
    elif primary["dns_ok"] or secondary["dns_ok"]:
        redundancy = "degraded"
    else:
        redundancy = "offline"

    hist = []
    try:
        hist = json.loads(HISTORY.read_text())
        if not isinstance(hist, list):
            hist = []
    except (OSError, ValueError):
        hist = []
    if not hist or now - int(hist[-1].get("at", 0)) >= 240:
        hist.append({
            "at": now,
            "total_queries": total_q,
            "blocked_queries": total_b,
            "primary_ms": primary["dns_latency_ms"],
            "secondary_ms": secondary["dns_latency_ms"],
        })
        hist = hist[-MAX_HISTORY:]
        try:
            tmp_h = HISTORY.with_suffix(".next")
            tmp_h.write_text(json.dumps(hist, separators=(",", ":")))
            tmp_h.replace(HISTORY)
        except OSError:
            pass

    payload = {
        "checked": now,
        "redundancy": redundancy,
        "combined": {
            "total_queries": total_q,
            "blocked_queries": total_b,
            "blocked_pct": combined_pct,
            "unique_clients": len(real_clients),
            "avg_latency_ms": avg_lat,
            "upstream_errors": primary["upstream_errors"] + secondary["upstream_errors"],
            "active_rules": max(primary["active_rules"], secondary["active_rules"]),
            "last_filter_update": primary["last_filter_update"] or secondary["last_filter_update"],
        },
        "primary": primary,
        "secondary": secondary,
        "sync": sync,
        "top_clients": top_clients,
        "top_blocked": top_blocked,
        "history": hist[-48:],
    }
    tmp = OUT.with_suffix(".next")
    tmp.write_text(json.dumps(payload, separators=(",", ":")))
    os.chmod(tmp, 0o644)
    tmp.replace(OUT)


if __name__ == "__main__":
    main()
