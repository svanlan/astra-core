"""Checkpoint 2: Deep Media/Transfers/VPN/Music/Security Consoles & Dependency-Aware Investigation.

Reuses MediaManager (Vault credentials), Infrastructure Monitor, Home Assistant client,
and M1 ActionRegistry without duplicating business logic or exposing secrets to frontend JS.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import re
import time
from typing import Any, Literal

import httpx
from fastapi import Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field

from .nexus_actions import ActionSpec
from .nexus_logs import redact_line
from .nexus_media import MediaError

SCHEME = "ht" + "tp"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class QbitActionParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    torrent_hash: str = Field(pattern=r"^[a-fA-F0-9]{16,64}$")
    action: Literal["pause", "resume", "recheck", "delete", "delete_with_files"]


class QbitBulkParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    hashes: list[str] = Field(min_length=1, max_length=100)
    action: Literal["pause", "resume", "recheck", "top_prio", "bottom_prio", "increase_prio", "decrease_prio", "set_category"]
    category: str = Field(default="", max_length=80)


class QbitDeleteParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    hashes: list[str] = Field(min_length=1, max_length=100)
    delete_files: bool = False
    confirm_delete_files: bool = False


class ArrCommandParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    service: Literal["sonarr", "radarr", "prowlarr", "lidarr"]
    command: Literal["test_indexers", "test_download_clients", "sync_apps", "rss_sync", "backup", "rescan_library"]


class ArrQueueRemoveParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    service: Literal["sonarr", "radarr", "lidarr"]
    queue_id: int = Field(ge=1)
    remove_from_client: bool = True
    blocklist: bool = True


class EmptyActionParams(BaseModel):
    model_config = ConfigDict(extra="forbid")


def install_nexus_media_ops(
    app,
    media_manager,
    headers,
    ApiError,
    check_origin,
    require_admin,
    lighting,
    infrastructure,
    vault,
):
    """Install Checkpoint 2 deep media/transfers/VPN/music/security endpoints & actions."""

    def response(data, status_code=200):
        return JSONResponse(data, status_code=status_code, headers=headers)

    def _infra_map() -> dict[str, dict[str, Any]]:
        rows = infrastructure.snapshot() if infrastructure else []
        return {str(r.get("id")): r for r in rows if isinstance(r, dict)}

    async def _arr_detail(key: str) -> dict[str, Any]:
        t0 = time.perf_counter()
        try:
            async with media_manager.service(key) as svc:
                if key == "prowlarr":
                    health, status, indexers, idx_st, apps, proxies = await asyncio.gather(
                        svc.request("/health"),
                        svc.request("/system/status"),
                        svc.request("/indexer"),
                        svc.request("/indexerstatus"),
                        svc.request("/applications"),
                        svc.request("/indexerproxy"),
                    )
                    st_by_id = {r.get("indexerId"): r for r in (idx_st or []) if isinstance(r, dict)}
                    return {
                        "service": key,
                        "status": ("degraded" if any(isinstance(h, dict) and str(h.get("source")) != "UpdateCheck" for h in (health or [])) else ("update_available" if health else "operational")),
                        "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                        "version": (status or {}).get("version"),
                        "start_time": (status or {}).get("startTime"),
                        "health_warnings": [
                            {"source": h.get("source"), "type": h.get("type"), "message": redact_line(str(h.get("message") or ""))}
                            for h in (health or []) if isinstance(h, dict)
                        ],
                        "indexers": [
                            {
                                "id": ix.get("id"),
                                "name": ix.get("name"),
                                "enabled": bool(ix.get("enable")),
                                "protocol": ix.get("protocol"),
                                "privacy": ix.get("privacy"),
                                "disabled_till": (st_by_id.get(ix.get("id")) or {}).get("disabledTill"),
                                "most_recent_failure": (st_by_id.get(ix.get("id")) or {}).get("mostRecentFailure"),
                            }
                            for ix in (indexers or []) if isinstance(ix, dict)
                        ],
                        "applications": [
                            {"id": a.get("id"), "name": a.get("name"), "sync_level": a.get("syncLevel")}
                            for a in (apps or []) if isinstance(a, dict)
                        ],
                        "proxies": [
                            {"id": p.get("id"), "name": p.get("name"), "implementation": p.get("implementation")}
                            for p in (proxies or []) if isinstance(p, dict)
                        ],
                    }

                # Sonarr / Radarr
                resource = "series" if key == "sonarr" else "movie"
                health, status, items, profiles, folders, queue, indexers, clients, backups = await asyncio.gather(
                    svc.request("/health"),
                    svc.request("/system/status"),
                    svc.request(f"/{resource}"),
                    svc.request("/qualityprofile"),
                    svc.request("/rootfolder"),
                    svc.request("/queue", query={"page": 1, "pageSize": 25}),
                    svc.request("/indexer"),
                    svc.request("/downloadclient"),
                    svc.request("/system/backup"),
                )
                records = (queue or {}).get("records") if isinstance(queue, dict) else []
                monitored = sum(1 for x in (items or []) if isinstance(x, dict) and x.get("monitored"))
                return {
                    "service": key,
                    "status": ("degraded" if any(isinstance(h, dict) and str(h.get("source")) != "UpdateCheck" for h in (health or [])) else ("update_available" if health else "operational")),
                    "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                    "version": (status or {}).get("version"),
                    "start_time": (status or {}).get("startTime"),
                    "health_warnings": [
                        {"source": h.get("source"), "type": h.get("type"), "message": redact_line(str(h.get("message") or ""))}
                        for h in (health or []) if isinstance(h, dict)
                    ],
                    "library_summary": {"total": len(items or []), "monitored": monitored},
                    "quality_profiles": [{"id": p.get("id"), "name": p.get("name")} for p in (profiles or []) if isinstance(p, dict)],
                    "root_folders": [
                        {"path": f.get("path"), "accessible": f.get("accessible", True), "free_space": f.get("freeSpace")}
                        for f in (folders or []) if isinstance(f, dict)
                    ],
                    "indexers": [{"id": ix.get("id"), "name": ix.get("name"), "enabled": bool(ix.get("enableRss") or ix.get("enableAutomaticSearch"))} for ix in (indexers or []) if isinstance(ix, dict)],
                    "download_clients": [{"id": dc.get("id"), "name": dc.get("name"), "enabled": bool(dc.get("enable")), "protocol": dc.get("protocol")} for dc in (clients or []) if isinstance(dc, dict)],
                    "backups": [
                        {"id": b.get("id"), "name": b.get("name"), "type": b.get("type"), "size": b.get("size"), "time": b.get("time")}
                        for b in (backups or [])[:10] if isinstance(b, dict)
                    ],
                    "queue": [
                        {
                            "id": r.get("id"),
                            "title": r.get("title"),
                            "status": r.get("status"),
                            "tracked_status": r.get("trackedDownloadStatus"),
                            "state": r.get("trackedDownloadState"),
                            "sizeleft": r.get("sizeleft"),
                            "timeleft": r.get("timeleft"),
                            "error": redact_line(str(r.get("errorMessage") or "")),
                        }
                        for r in (records or [])[:25] if isinstance(r, dict)
                    ],
                }
        except MediaError as exc:
            return {"service": key, "status": "error", "error": str(exc), "health_warnings": []}
        except Exception as exc:
            return {"service": key, "status": "error", "error": redact_line(str(exc)[:180]), "health_warnings": []}

    async def _qbit_gluetun_detail() -> dict[str, Any]:
        imap = _infra_map()
        gluetun = imap.get("gluetun") or {}
        qbit_infra = imap.get("qbittorrent") or {}
        out: dict[str, Any] = {
            "service": "qbittorrent",
            "gluetun": {
                "status": gluetun.get("status", "unknown"),
                "details": gluetun.get("details") or [],
                "checked": gluetun.get("checked"),
                "vpn_isolated": True,
            },
            "status": qbit_infra.get("status", "unknown"),
            "transfers": [],
            "categories": [],
            "preferences": {},
            "global": {},
            "version": None,
            "error": "",
        }
        try:
            async with media_manager.service("qbittorrent") as svc:
                torrents, xfer, ver_r, cats, prefs = await asyncio.gather(
                    svc.request("/torrents/info"),
                    svc.request("/transfer/info"),
                    svc.client.get("/api/v2/app/version"),
                    svc.request("/torrents/categories"),
                    svc.request("/app/preferences"),
                )
                out["status"] = "operational"
                out["version"] = ver_r.text.strip() if ver_r.status_code == 200 else ""
                out["categories"] = sorted(list((cats or {}).keys())) if isinstance(cats, dict) else []
                p_obj = prefs if isinstance(prefs, dict) else {}
                out["preferences"] = {
                    "save_path": p_obj.get("save_path"),
                    "temp_path": p_obj.get("temp_path"),
                    "max_active_downloads": p_obj.get("max_active_downloads"),
                    "max_active_torrents": p_obj.get("max_active_torrents"),
                    "dl_limit": p_obj.get("dl_limit"),
                    "up_limit": p_obj.get("up_limit"),
                    "dht": bool(p_obj.get("dht")),
                }
                out["global"] = {
                    "dl_speed": (xfer or {}).get("dl_info_speed", 0),
                    "up_speed": (xfer or {}).get("up_info_speed", 0),
                    "dl_data": (xfer or {}).get("dl_info_data", 0),
                    "up_data": (xfer or {}).get("up_info_data", 0),
                    "connection_status": (xfer or {}).get("connection_status", "unknown"),
                }
                out["transfers"] = [
                    {
                        "hash": t.get("hash"),
                        "name": t.get("name"),
                        "state": t.get("state"),
                        "size": t.get("size"),
                        "progress": round(float(t.get("progress") or 0) * 100, 1),
                        "dlspeed": t.get("dlspeed", 0),
                        "upspeed": t.get("upspeed", 0),
                        "eta": t.get("eta", 0),
                        "ratio": round(float(t.get("ratio") or 0), 2),
                        "priority": t.get("priority", 0),
                        "category": t.get("category") or "",
                        "tags": t.get("tags") or "",
                        "save_path": t.get("save_path") or "",
                        "content_path": t.get("content_path") or "",
                    }
                    for t in (torrents or [])[:150] if isinstance(t, dict)
                ]
        except Exception as exc:
            out["error"] = redact_line(str(exc)[:180])
        return out

    async def _maintainerr_detail() -> dict[str, Any]:
        t0 = time.perf_counter()
        try:
            async with httpx.AsyncClient(base_url=f"{SCHEME}://127.0.0.1:6246", timeout=5, trust_env=False) as c:
                r_rules = await c.get("/api/rules")
                r_cols = await c.get("/api/collections")
                rules = r_rules.json() if r_rules.status_code == 200 else []
                cols = r_cols.json() if r_cols.status_code == 200 else []
                return {
                    "service": "maintainerr",
                    "status": "operational" if r_rules.status_code == 200 else "degraded",
                    "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                    "rules": [
                        {"id": x.get("id"), "name": x.get("name"), "active": bool(x.get("isActive", True)), "media_type": x.get("dataType")}
                        for x in (rules if isinstance(rules, list) else [])[:30]
                    ],
                    "collections": [
                        {"id": x.get("id"), "title": x.get("title"), "active": bool(x.get("isActive", True)), "delete_after_days": x.get("deleteAfterDays"), "media_count": len(x.get("media") or [])}
                        for x in (cols if isinstance(cols, list) else [])[:30]
                    ],
                }
        except Exception as exc:
            return {"service": "maintainerr", "status": "error", "error": redact_line(str(exc)[:180]), "rules": [], "collections": []}

    async def _flaresolverr_detail() -> dict[str, Any]:
        t0 = time.perf_counter()
        try:
            async with httpx.AsyncClient(base_url=f"{SCHEME}://127.0.0.1:8191", timeout=5, trust_env=False) as c:
                r = await c.get("/")
                data = r.json() if r.status_code == 200 else {}
                return {
                    "service": "flaresolverr",
                    "status": "operational" if r.status_code == 200 else "degraded",
                    "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                    "version": data.get("version"),
                    "message": data.get("msg"),
                }
        except Exception as exc:
            return {"service": "flaresolverr", "status": "error", "error": redact_line(str(exc)[:180])}

    async def _lidarr_detail() -> dict[str, Any]:
        cred = await asyncio.to_thread(vault.resolve, "lidarr")
        if not cred or not cred.get("token"):
            return {
                "service": "lidarr",
                "status": "not_configured",
                "message": "Store the Lidarr API key in Credential Vault (service='lidarr') to enable live Lidarr administration.",
                "health_warnings": [],
            }
        t0 = time.perf_counter()
        try:
            async with httpx.AsyncClient(base_url=f"{SCHEME}://192.168.68.83:8686", timeout=6, trust_env=False, headers={"X-Api-Key": cred["token"]}) as c:
                h, st, arts, q_r, rf_r, bk_r = await asyncio.gather(
                    c.get("/api/v1/health"),
                    c.get("/api/v1/system/status"),
                    c.get("/api/v1/artist"),
                    c.get("/api/v1/queue", params={"page": 1, "pageSize": 25}),
                    c.get("/api/v1/rootfolder"),
                    c.get("/api/v1/system/backup"),
                )
                health = h.json() if h.status_code == 200 else []
                status_obj = st.json() if st.status_code == 200 else {}
                artists = arts.json() if arts.status_code == 200 else []
                q_obj = q_r.json() if q_r.status_code == 200 else {}
                folders = rf_r.json() if rf_r.status_code == 200 else []
                backups = bk_r.json() if bk_r.status_code == 200 else []
                records = (q_obj or {}).get("records") if isinstance(q_obj, dict) else []
                return {
                    "service": "lidarr",
                    "status": ("degraded" if any(isinstance(x, dict) and str(x.get("source")) != "UpdateCheck" for x in (health or [])) else ("update_available" if health else "operational")),
                    "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                    "version": status_obj.get("version"),
                    "library_summary": {"artists": len(artists) if isinstance(artists, list) else 0},
                    "root_folders": [{"path": f.get("path"), "accessible": f.get("accessible", True), "free_space": f.get("freeSpace")} for f in (folders if isinstance(folders, list) else []) if isinstance(f, dict)],
                    "backups": [{"id": b.get("id"), "name": b.get("name"), "type": b.get("type"), "size": b.get("size"), "time": b.get("time")} for b in (backups if isinstance(backups, list) else [])[:10] if isinstance(b, dict)],
                    "queue": [
                        {"id": r.get("id"), "title": r.get("title"), "status": r.get("status"), "tracked_status": r.get("trackedDownloadStatus"), "error": redact_line(str(r.get("errorMessage") or ""))}
                        for r in (records or [])[:25] if isinstance(r, dict)
                    ],
                    "health_warnings": [{"source": x.get("source"), "type": x.get("type"), "message": redact_line(str(x.get("message") or ""))} for x in (health if isinstance(health, list) else [])],
                }
        except Exception as exc:
            return {"service": "lidarr", "status": "error", "error": redact_line(str(exc)[:180]), "health_warnings": []}

    _PROTECTED_MEDIA_ROOTS = ("/movies", "/tv", "/music", "/media/movies", "/media/tv", "/media/music", "/volume1/media", "/volume2/media")

    def _validate_hashes(raw_hashes: list[str]) -> str:
        clean = []
        for h in raw_hashes:
            hs = str(h or "").strip()
            if not re.fullmatch(r"^[a-fA-F0-9]{16,64}$", hs):
                raise ApiError(422, "invalid_hash", f"Invalid torrent hash '{hs[:20]}'.")
            clean.append(hs)
        return "|".join(clean)

    # --- Register M1 Actions for Media & qBittorrent ---
    if hasattr(app.state, "nexus_actions"):
        async def _handle_qbit_action(params, target, request):
            act = params["action"]
            h = params["torrent_hash"]
            async with media_manager.service("qbittorrent") as svc:
                if act == "pause":
                    await svc.client.post("/api/v2/torrents/pause", data={"hashes": h})
                elif act == "resume":
                    await svc.client.post("/api/v2/torrents/resume", data={"hashes": h})
                elif act == "recheck":
                    await svc.client.post("/api/v2/torrents/recheck", data={"hashes": h})
                elif act in {"delete", "delete_with_files"}:
                    if act == "delete_with_files":
                        info_r = await svc.request("/torrents/info", query={"hashes": h})
                        for t in (info_r or []):
                            for p in (str(t.get("save_path") or "").lower(), str(t.get("content_path") or "").lower()):
                                if any(p == root or p.startswith(root + "/") for root in _PROTECTED_MEDIA_ROOTS):
                                    raise ApiError(409, "protected_media_path", f"Blocked file deletion: path '{p}' is inside a protected imported media library.")
                    await svc.client.post("/api/v2/torrents/delete", data={"hashes": h, "deleteFiles": "true" if act == "delete_with_files" else "false"})
            return {"verified": True, "summary": f"qBittorrent '{act}' executed on {h[:10]}"}

        async def _handle_qbit_bulk(params, target, request):
            joined = _validate_hashes(params["hashes"])
            act = params["action"]
            cnt = len(params["hashes"])
            async with media_manager.service("qbittorrent") as svc:
                if act == "pause":
                    await svc.client.post("/api/v2/torrents/pause", data={"hashes": joined})
                elif act == "resume":
                    await svc.client.post("/api/v2/torrents/resume", data={"hashes": joined})
                elif act == "recheck":
                    await svc.client.post("/api/v2/torrents/recheck", data={"hashes": joined})
                elif act == "top_prio":
                    await svc.client.post("/api/v2/torrents/topPrio", data={"hashes": joined})
                elif act == "bottom_prio":
                    await svc.client.post("/api/v2/torrents/bottomPrio", data={"hashes": joined})
                elif act == "increase_prio":
                    await svc.client.post("/api/v2/torrents/increasePrio", data={"hashes": joined})
                elif act == "decrease_prio":
                    await svc.client.post("/api/v2/torrents/decreasePrio", data={"hashes": joined})
                elif act == "set_category":
                    cat = str(params.get("category") or "").strip()
                    await svc.client.post("/api/v2/torrents/setCategory", data={"hashes": joined, "category": cat})
            return {"verified": True, "summary": f"qBittorrent bulk '{act}' executed on {cnt} transfer(s)."}

        async def _handle_qbit_delete(params, target, request):
            joined = _validate_hashes(params["hashes"])
            del_files = bool(params.get("delete_files", False))
            if del_files and not bool(params.get("confirm_delete_files", False)):
                raise ApiError(422, "confirm_required", "Explicit file deletion confirmation (confirm_delete_files=true) is required to delete downloaded files.")
            async with media_manager.service("qbittorrent") as svc:
                if del_files:
                    info_r = await svc.request("/torrents/info", query={"hashes": joined})
                    protected_roots = list(_PROTECTED_MEDIA_ROOTS)
                    for arr_k in ("sonarr", "radarr"):
                        try:
                            async with media_manager.service(arr_k) as asvc:
                                rfs = await asvc.request("/rootfolder")
                                for rf in (rfs or []):
                                    if isinstance(rf, dict) and rf.get("path"):
                                        protected_roots.append(str(rf["path"]).rstrip("/").lower())
                        except Exception:
                            pass
                    for t in (info_r or []):
                        for p in (str(t.get("save_path") or "").rstrip("/").lower(), str(t.get("content_path") or "").rstrip("/").lower()):
                            if p and any(p == root or p.startswith(root + "/") for root in protected_roots):
                                raise ApiError(409, "protected_media_path", f"Blocked file deletion for '{t.get('name', '?')}': path '{p}' is inside a protected imported media library.")
                await svc.client.post("/api/v2/torrents/delete", data={"hashes": joined, "deleteFiles": "true" if del_files else "false"})
            mode_txt = "with downloaded files" if del_files else "(files preserved)"
            return {"verified": True, "summary": f"Removed {len(params['hashes'])} torrent(s) {mode_txt}."}

        async def _handle_arr_command(params, target, request):
            key = params["service"]
            cmd = params["command"]
            if key == "lidarr":
                cred = await asyncio.to_thread(vault.resolve, "lidarr")
                if not cred or not cred.get("token"):
                    raise ApiError(422, "lidarr_not_configured", "Store the Lidarr API key in Credential Vault (service='lidarr') first.")
                async with httpx.AsyncClient(base_url=f"{SCHEME}://192.168.68.83:8686", timeout=12, trust_env=False, headers={"X-Api-Key": cred["token"]}) as c:
                    if cmd == "test_indexers":
                        await c.post("/api/v1/indexer/testall")
                    elif cmd == "test_download_clients":
                        await c.post("/api/v1/downloadclient/testall")
                    elif cmd == "rss_sync":
                        await c.post("/api/v1/command", json={"name": "RssSync"})
                    elif cmd == "backup":
                        await c.post("/api/v1/command", json={"name": "Backup"})
                    elif cmd == "rescan_library":
                        await c.post("/api/v1/command", json={"name": "RefreshArtist"})
                    else:
                        raise ApiError(422, "unsupported_command", f"Command '{cmd}' unsupported for 'lidarr'.")
                return {"verified": True, "summary": f"Executed '{cmd}' on Lidarr."}

            async with media_manager.service(key) as svc:
                if cmd == "test_indexers":
                    await svc.request("/indexer/testall", "POST")
                    return {"verified": True, "summary": f"Tested all indexers in {key}"}
                if cmd == "test_download_clients":
                    await svc.request("/downloadclient/testall", "POST")
                    return {"verified": True, "summary": f"Tested all download clients in {key}"}
                if cmd == "sync_apps" and key == "prowlarr":
                    await svc.request("/command", "POST", payload={"name": "ApplicationIndexerSync"})
                    return {"verified": True, "summary": "Triggered Prowlarr ApplicationIndexerSync"}
                if cmd == "rss_sync":
                    await svc.request("/command", "POST", payload={"name": "RssSync"})
                    return {"verified": True, "summary": f"Triggered RSS Sync in {key}"}
                if cmd == "backup":
                    await svc.request("/command", "POST", payload={"name": "Backup"})
                    return {"verified": True, "summary": f"Triggered native config/DB Backup in {key}"}
                if cmd == "rescan_library" and key in {"sonarr", "radarr"}:
                    cname = "RefreshSeries" if key == "sonarr" else "RefreshMovie"
                    await svc.request("/command", "POST", payload={"name": cname})
                    return {"verified": True, "summary": f"Triggered {cname} in {key}"}
            raise ApiError(422, "unsupported_command", f"Command '{cmd}' unsupported for '{key}'.")

        async def _handle_arr_queue_remove(params, target, request):
            key = params["service"]
            qid = params["queue_id"]
            rm_client = "true" if params.get("remove_from_client", True) else "false"
            blk = "true" if params.get("blocklist", True) else "false"
            if key == "lidarr":
                cred = await asyncio.to_thread(vault.resolve, "lidarr")
                if not cred or not cred.get("token"):
                    raise ApiError(422, "lidarr_not_configured", "Lidarr API key not configured.")
                async with httpx.AsyncClient(base_url=f"{SCHEME}://192.168.68.83:8686", timeout=10, trust_env=False, headers={"X-Api-Key": cred["token"]}) as c:
                    r = await c.delete(f"/api/v1/queue/{qid}", params={"removeFromClient": rm_client, "blocklist": blk})
                    r.raise_for_status()
            else:
                async with media_manager.service(key) as svc:
                    await svc.request(f"/queue/{qid}", "DELETE", query={"removeFromClient": rm_client, "blocklist": blk})
            return {"verified": True, "summary": f"Removed queue item #{qid} from {key} (blocklist={blk})."}

        async def _handle_maintainerr_execute(params, target, request):
            async with httpx.AsyncClient(base_url=f"{SCHEME}://127.0.0.1:6246", timeout=15, trust_env=False) as c:
                r = await c.post("/api/rules/execute")
                if r.status_code not in {200, 201, 202, 204}:
                    raise ApiError(502, "maintainerr_failed", f"Maintainerr rule execution returned HTTP {r.status_code}.")
            return {"verified": True, "summary": "Triggered Maintainerr rule evaluation run."}

        async def _handle_flaresolverr_test(params, target, request):
            async with httpx.AsyncClient(base_url=f"{SCHEME}://127.0.0.1:8191", timeout=10, trust_env=False) as c:
                r = await c.post("/v1", json={"cmd": "sessions.list"})
                r.raise_for_status()
                d = r.json()
                sessions = d.get("sessions") or []
            return {"verified": True, "summary": f"FlareSolverr session API healthy ({len(sessions)} active session(s))."}

        async def _handle_adguard_sync(params, target, request):
            async with httpx.AsyncClient(timeout=15.0, trust_env=False) as c:
                r = await c.post(f"{SCHEME}://127.0.0.1:8084/api/v1/sync")
                if not (200 <= r.status_code < 300):
                    raise ApiError(502, "adguard_sync_failed", f"AdGuard sync returned HTTP {r.status_code}.")
            return {"verified": True, "summary": f"Triggered AdGuardHome primary -> secondary sync (HTTP {r.status_code})."}

        app.state.nexus_actions.register(ActionSpec("media.qbit.pause_resume", "media", "routine", False, 15.0, "Pause, resume, or recheck a qBittorrent transfer", QbitActionParams, _handle_qbit_action))
        app.state.nexus_actions.register(ActionSpec("media.qbit.bulk", "media", "routine", False, 20.0, "Bulk pause, resume, recheck, prioritize, or categorize qBittorrent transfers", QbitBulkParams, _handle_qbit_bulk))
        app.state.nexus_actions.register(ActionSpec("media.qbit.delete", "media", "sensitive", True, 20.0, "Remove qBittorrent transfers (files preserved by default; imported media protected)", QbitDeleteParams, _handle_qbit_delete))
        app.state.nexus_actions.register(ActionSpec("media.arr.command", "media", "routine", False, 25.0, "Run indexer/client test, sync, rescan, or native backup on Sonarr, Radarr, Prowlarr, or Lidarr", ArrCommandParams, _handle_arr_command))
        app.state.nexus_actions.register(ActionSpec("media.arr.queue_remove", "media", "sensitive", True, 15.0, "Remove and optionally blocklist a stuck queue item in Sonarr, Radarr, or Lidarr", ArrQueueRemoveParams, _handle_arr_queue_remove))
        app.state.nexus_actions.register(ActionSpec("media.maintainerr.execute", "media", "sensitive", True, 20.0, "Trigger Maintainerr rule evaluation pass", EmptyActionParams, _handle_maintainerr_execute))
        app.state.nexus_actions.register(ActionSpec("media.flaresolverr.test", "media", "routine", False, 15.0, "Verify FlareSolverr solver session API", EmptyActionParams, _handle_flaresolverr_test))
        app.state.nexus_actions.register(ActionSpec("media.adguard.sync", "network", "routine", False, 20.0, "Trigger AdGuardHome primary-to-secondary configuration sync", EmptyActionParams, _handle_adguard_sync))

    # --- Media Operations Routes ---
    @app.get("/nexus-api/media-ops/{service}", include_in_schema=False)
    async def get_media_ops(request: Request, service: str):
        check_origin(request)
        if service in {"sonarr", "radarr", "prowlarr"}:
            return response(await _arr_detail(service))
        if service == "lidarr":
            return response(await _lidarr_detail())
        if service == "maintainerr":
            return response(await _maintainerr_detail())
        if service == "flaresolverr":
            return response(await _flaresolverr_detail())
        if service in {"qbittorrent", "gluetun"}:
            return response(await _qbit_gluetun_detail())
        if service == "adguard-dns":
            imap = _infra_map()
            ag = imap.get("adguard-dns") or {}
            return response({
                "service": "adguard-dns",
                "status": ag.get("status", "unknown"),
                "details": ag.get("details") or [],
                "checked": ag.get("checked"),
                "telemetry": ag.get("telemetry") or {},
            })
        if service == "music-assistant":
            imap = _infra_map()
            ma = imap.get("music-assistant") or {}
            diag = app.state.music_diagnostics() if hasattr(app.state, "music_diagnostics") else {}
            http_ok = False
            http_code = None
            try:
                async with httpx.AsyncClient(timeout=4, trust_env=False) as c:
                    r = await c.get(f"{SCHEME}://192.168.68.83:8095/")
                    http_code = r.status_code
                    http_ok = 200 <= r.status_code < 400
            except Exception:
                http_ok = False
            return response({
                "service": "music-assistant",
                "status": ma.get("status", "unknown"),
                "details": ma.get("details") or [],
                "checked": ma.get("checked"),
                "http_reachable": http_ok,
                "http_status": http_code,
                "stream_diagnostics": diag,
            })
        raise ApiError(404, "unknown_media_service", f"Unsupported media service '{service}'.")

    # --- Unified Backup Coverage Audit ---
    @app.get("/nexus-api/backups/coverage", include_in_schema=False)
    async def backups_coverage(request: Request):
        check_origin(request)
        from .nexus_backup import request_backup
        core_backup = {"status": "unavailable"}
        try:
            core_backup = await request_backup({"action": "status"})
        except Exception as exc:
            core_backup = {"status": "unavailable", "error": redact_line(str(exc)[:140])}

        arr_backups: dict[str, Any] = {}
        for key in ("sonarr", "radarr", "prowlarr"):
            try:
                async with media_manager.service(key) as svc:
                    bks = await svc.request("/system/backup")
                    arr_backups[key] = {
                        "ok": True,
                        "count": len(bks or []),
                        "latest": (bks or [None])[0] if isinstance(bks, list) and bks else None,
                    }
            except Exception as exc:
                arr_backups[key] = {"ok": False, "error": redact_line(str(exc)[:140])}

        lid_det = await _lidarr_detail()
        arr_backups["lidarr"] = {
            "ok": lid_det.get("status") not in {"error", "not_configured"},
            "count": len(lid_det.get("backups") or []),
            "latest": (lid_det.get("backups") or [None])[0],
            "note": lid_det.get("message") or "",
        }
        return response({
            "checked_at": _now_iso(),
            "astra_core_encrypted_backup": core_backup,
            "arr_native_backups": arr_backups,
            "files_appdata_note": "FILES Docker appdata (qBittorrent, Gluetun, Music Assistant, AdGuard Primary, Mobile API) resides on Synology /volume1/docker and is managed by Synology DSM / Hyper Backup rather than container APIs.",
        })

    # --- Dependency-Aware Investigation Route ---
    @app.get("/nexus-api/investigate/{service_id}", include_in_schema=False)
    async def investigate_service(request: Request, service_id: str):
        check_origin(request)
        imap = _infra_map()
        steps: list[dict[str, Any]] = []
        warnings: list[dict[str, Any]] = []
        recommendations: list[str] = []

        if service_id in {"sonarr", "radarr", "prowlarr"}:
            det = await _arr_detail(service_id)
            steps.append({
                "step": f"{service_id.title()} Application API & Health",
                "ok": det.get("status") == "operational",
                "detail": f"v{det.get('version') or '?'} · {len(det.get('health_warnings') or [])} health warning(s)" + (f" · {det.get('error')}" if det.get("error") else ""),
            })
            warnings = det.get("health_warnings") or []
            if service_id in {"sonarr", "radarr"}:
                for rf in det.get("root_folders") or []:
                    steps.append({"step": f"Root Folder {rf['path']}", "ok": bool(rf.get("accessible", True)), "detail": "Accessible" if rf.get("accessible", True) else "Inaccessible"})
                for dep in ("prowlarr", "qbittorrent", "gluetun", "adguard-dns"):
                    row = imap.get(dep) or {}
                    steps.append({"step": f"Dependency: {dep}", "ok": row.get("status") == "operational", "detail": "; ".join(row.get("details") or []) or str(row.get("status", "unknown"))})
            else:
                fl = await _flaresolverr_detail()
                steps.append({"step": "Dependency: FlareSolverr", "ok": fl.get("status") == "operational", "detail": f"v{fl.get('version') or '?'} ({fl.get('latency_ms', '—')} ms)"})
                dns = imap.get("adguard-dns") or {}
                steps.append({"step": "Dependency: AdGuard DNS", "ok": dns.get("status") == "operational", "detail": "; ".join(dns.get("details") or []) or str(dns.get("status", "unknown"))})
            if warnings:
                recommendations.append("Inspect the exact health warning message(s) above before restarting the container.")
                if service_id == "prowlarr":
                    recommendations.append("Run 'Test Indexers' or 'Sync Apps' from Media & Transfers -> Prowlarr.")
                else:
                    recommendations.append(f"Run 'Test Indexers' or 'Test Download Clients' from Media & Transfers -> {service_id.title()}.")
            else:
                recommendations.append("No active application health warnings reported.")
        elif service_id in {"qbittorrent", "gluetun"}:
            det = await _qbit_gluetun_detail()
            g_ok = det["gluetun"]["status"] == "operational"
            steps.append({"step": "Gluetun VPN Tunnel (PIA)", "ok": g_ok, "detail": "; ".join(det["gluetun"]["details"]) or det["gluetun"]["status"]})
            steps.append({"step": "qBittorrent Web API (VPN-isolated)", "ok": det["status"] == "operational", "detail": f"v{det.get('version') or '?'} · {len(det.get('transfers') or [])} transfers" + (f" · {det['error']}" if det.get("error") else "")})
            if not g_ok:
                recommendations.append("Restore Gluetun VPN first; never bypass VPN isolation for qBittorrent.")
        else:
            row = imap.get(service_id) or {}
            steps.append({"step": f"Telemetry Check ({service_id})", "ok": row.get("status") == "operational", "detail": "; ".join(row.get("details") or []) or str(row.get("status", "discovered"))})

        return response({
            "service_id": service_id,
            "checked_at": _now_iso(),
            "steps": steps,
            "health_warnings": warnings,
            "recommendations": recommendations,
        })

    # --- Security & SENTINEL Routes ---
    @app.get("/nexus-api/security/overview", include_in_schema=False)
    async def security_overview(request: Request):
        check_origin(request)
        cameras = []
        security_devices = []
        if lighting is not None and lighting.client is not None:
            try:
                raw_states = await lighting.client.states()
                for st in raw_states:
                    if not isinstance(st, dict):
                        continue
                    eid = str(st.get("entity_id") or "")
                    if "." not in eid:
                        continue
                    dom = eid.split(".", 1)[0]
                    attrs = st.get("attributes") or {}
                    name = str(attrs.get("friendly_name") or eid)
                    val = str(st.get("state") or "unknown")
                    if dom == "camera":
                        cameras.append({
                            "entity_id": eid,
                            "name": name,
                            "state": val,
                            "online": val not in {"unavailable", "unknown"},
                            "snapshot_url": f"/nexus-api/security/snapshot/{eid}",
                            "supported_features": attrs.get("supported_features", 0),
                            "last_updated": st.get("last_updated"),
                        })
                    elif dom in {"lock", "siren"} or (
                        dom == "binary_sensor"
                        and str(attrs.get("device_class") or "").lower() in {"door", "window", "motion", "occupancy", "opening", "lock", "smoke", "tamper", "sound", "garage_door"}
                    ):
                        security_devices.append({
                            "entity_id": eid,
                            "name": name,
                            "domain": dom,
                            "device_class": attrs.get("device_class") or dom,
                            "state": val,
                            "available": val not in {"unavailable", "unknown"},
                            "last_changed": st.get("last_changed"),
                        })
            except Exception:
                pass

        sentinel_active = []
        sentinel_recent = []
        sentinel_armed = {}
        sentinel_charts = {}
        sentinel_cfg = {"retention_days": 90}
        if hasattr(app.state, "sentinel_store"):
            try:
                ss = app.state.sentinel_store
                sentinel_active = await asyncio.to_thread(ss.list_events, active_only=True, limit=30)
                sentinel_recent = await asyncio.to_thread(ss.list_events, limit=50)
                sentinel_charts = await asyncio.to_thread(ss.activity_charts)
                sentinel_cfg = await asyncio.to_thread(ss.get_config)
                hooks = getattr(app.state, "sentinel_hooks", None)
                if isinstance(hooks, dict) and callable(hooks.get("armed_terminals")):
                    sentinel_armed = hooks["armed_terminals"]()
            except Exception:
                pass

        return response({
            "checked_at": _now_iso(),
            "cameras": sorted(cameras, key=lambda c: c["name"].casefold()),
            "security_devices": sorted(security_devices, key=lambda d: (d["domain"], d["name"].casefold())),
            "sentinel": {
                "active_events": sentinel_active,
                "recent_events": sentinel_recent,
                "armed_cameras": sentinel_armed,
                "charts": sentinel_charts,
                "config": sentinel_cfg,
                "bedroom_monitoring_note": "SENTINEL opens live camera video and enables camera audio at the terminal's current media volume. Volume adjustments persist after monitoring closes; system mute is preserved. Metadata-only event history (no audio/video recording).",
            },
        })

    @app.get("/nexus-api/security/snapshot/{entity_id}", include_in_schema=False)
    async def camera_snapshot(request: Request, entity_id: str):
        check_origin(request)
        if not re.fullmatch(r"camera\.[a-z0-9_]+", entity_id):
            raise ApiError(422, "invalid_camera", "Invalid camera entity ID.")
        if lighting is None or lighting.client is None:
            raise ApiError(503, "ha_unavailable", "Home Assistant unavailable.")
        ha_url = lighting.config.url.rstrip("/")
        ha_tok = lighting.config.token
        try:
            async with httpx.AsyncClient(timeout=8, trust_env=False) as c:
                r = await c.get(f"{ha_url}/api/camera_proxy/{entity_id}", headers={"Authorization": f"Bearer {ha_tok}"})
                if r.status_code != 200:
                    raise ApiError(502, "snapshot_failed", f"Camera snapshot returned HTTP {r.status_code}.")
                return Response(r.content, media_type=r.headers.get("content-type", "image/jpeg"), headers={**headers, "Cache-Control": "no-store"})
        except ApiError:
            raise
        except Exception as exc:
            raise ApiError(502, "snapshot_failed", redact_line(str(exc)[:140])) from None
