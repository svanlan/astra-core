"""Authenticated household downloads (qBittorrent, Radarr, Sonarr) via Core."""
import asyncio
import json
import re
from urllib.parse import quote

import httpx
from fastapi import Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

from .infrastructure import configured_endpoint, qbit_host_report

HASH_RE = re.compile(r"^[a-fA-F0-9]{32,64}$")
TORRENT_ACTIONS = {"pause", "resume", "start", "stop", "recheck"}
ARR_SERVICES = {"radarr": ("Radarr", 7878), "sonarr": ("Sonarr", 8989)}

STATE_LABELS = {
    "downloading": "Downloading",
    "metaDL": "Fetching Metadata",
    "forcedDL": "Downloading (Forced)",
    "allocating": "Allocating",
    "stalledDL": "Stalled",
    "queuedDL": "Queued",
    "pausedDL": "Paused",
    "stoppedDL": "Stopped",
    "checkingDL": "Checking",
    "uploading": "Seeding",
    "seeding": "Seeding",
    "forcedUP": "Seeding (Forced)",
    "stalledUP": "Seeding (Idle)",
    "queuedUP": "Queued (Seed)",
    "pausedUP": "Completed (Paused)",
    "stoppedUP": "Stopped",
    "checkingUP": "Checking",
    "checkingResumeData": "Checking Resume",
    "moving": "Moving",
    "completed": "Completed",
    "error": "Error",
    "missingFiles": "Missing Files",
    "unknown": "Unknown",
}


class AddMediaRequest(BaseModel):
    id: int = Field(ge=1)
    title: str = Field(min_length=1, max_length=300)
    quality_profile_id: int = Field(ge=1)
    root_folder_path: str = Field(min_length=1, max_length=500)
    monitor: str = Field(default="all", pattern=r"^(all|future|latest)$")


async def _qbit_session(vault):
    url, token = configured_endpoint("qbittorrent", 8080)
    if not url:
        return None, None, "not_configured", "qBittorrent endpoint is not configured."
    credential = None
    if vault:
        try:
            credential = await asyncio.to_thread(vault.resolve, "qbittorrent")
        except Exception:
            credential = None
    client = httpx.AsyncClient(timeout=8, follow_redirects=False, trust_env=False)
    try:
        if credential and credential.get("kind") == "login":
            reply = await client.post(
                url + "/api/v2/auth/login",
                headers={"Referer": url + "/"},
                data={"username": credential["username"], "password": credential["password"]},
            )
            if reply.status_code in (401, 403):
                await client.aclose()
                return None, None, "auth_failed", "qBittorrent rejected login credentials."
            reply.raise_for_status()
            if reply.text.strip() != "Ok." or not client.cookies.get("SID"):
                await client.aclose()
                return None, None, "auth_failed", "qBittorrent rejected login credentials."
            return client, url, None, None
        if credential and credential.get("token"):
            client.headers["Authorization"] = "Bearer " + credential["token"]
            return client, url, None, None
        if token:
            client.headers["Authorization"] = "Bearer " + token
            return client, url, None, None
        await client.aclose()
        return None, None, "auth_required", "Add qBittorrent login credentials in NEXUS Credential Vault."
    except httpx.TimeoutException:
        await client.aclose()
        return None, None, "timeout", "qBittorrent login timed out."
    except httpx.HTTPError:
        await client.aclose()
        return None, None, "unreachable", "qBittorrent service is unreachable."


async def _arr_client(service, vault):
    _, port = ARR_SERVICES[service]
    url, token = configured_endpoint(service, port)
    if not url:
        return None, None, f"{service.title()} endpoint is not configured."
    if vault:
        try:
            cred = await asyncio.to_thread(vault.resolve, service)
            if cred and cred.get("token"):
                token = cred["token"]
        except Exception:
            pass
    if not token:
        return None, None, f"Add {service.title()} credentials in NEXUS Credential Vault."
    client = httpx.AsyncClient(
        timeout=12,
        follow_redirects=False,
        trust_env=False,
        headers={"X-Api-Key": token},
    )
    return client, url, None


def install_downloads_routes(app, identity, vault=None):
    async def get_status():
        host = qbit_host_report()
        vpn = {
            "status": host[0] if host else "unknown",
            "message": host[1] if host else "VPN watchdog status unavailable.",
            "verified": bool(host and host[2]),
        }
        client, url, err_status, error = await _qbit_session(vault)
        if error:
            return {"status": err_status, "message": error, "vpn": vpn, "torrents": [], "transfer": {}}
        try:
            async with client:
                transfer_res, torrents_res = await asyncio.gather(
                    client.get(url + "/api/v2/transfer/info"),
                    client.get(
                        url + "/api/v2/torrents/info",
                        params={"filter": "all", "sort": "added_on", "reverse": "true"},
                    ),
                )
                for res in (transfer_res, torrents_res):
                    if res.status_code in (401, 403):
                        return {
                            "status": "auth_failed",
                            "message": "qBittorrent rejected authentication.",
                            "vpn": vpn,
                            "torrents": [],
                            "transfer": {},
                        }
                    res.raise_for_status()
                main_res = await client.get(url + "/api/v2/sync/maindata", params={"rid": 0})
                free_space = -1
                if main_res.status_code == 200:
                    free_space = int((main_res.json().get("server_state") or {}).get("free_space_on_disk", -1))
                t_info = transfer_res.json()
                raw_torrents = torrents_res.json()[:100]
                torrents = []
                for item in raw_torrents:
                    raw_state = str(item.get("state", "unknown"))
                    downloaded = item.get("completed")
                    if downloaded is None:
                        downloaded = item.get("downloaded", 0)
                    err_text = ""
                    if raw_state == "missingFiles":
                        err_text = "Files missing on disk."
                    elif raw_state == "error":
                        err_text = str(item.get("tracker_msg") or "Transfer error.")[:160]
                    torrents.append(
                        {
                            "hash": str(item.get("hash", "")),
                            "name": str(item.get("name", ""))[:200],
                            "progress": round(float(item.get("progress", 0.0)) * 100, 1),
                            "state": raw_state,
                            "state_label": STATE_LABELS.get(raw_state, raw_state),
                            "dlspeed": int(item.get("dlspeed", 0)),
                            "upspeed": int(item.get("upspeed", 0)),
                            "eta": int(item.get("eta", 8640000)),
                            "size": int(item.get("size", 0)),
                            "downloaded": int(downloaded or 0),
                            "category": str(item.get("category", "")),
                            "ratio": round(float(item.get("ratio", 0.0)), 2),
                            "error": err_text,
                        }
                    )
                return {
                    "status": "ok",
                    "queue_state": "populated" if torrents else "empty",
                    "vpn": vpn,
                    "transfer": {
                        "dl_speed": int(t_info.get("dl_info_speed", 0)),
                        "up_speed": int(t_info.get("up_info_speed", 0)),
                        "free_space": free_space,
                    },
                    "torrents": torrents,
                }
        except httpx.TimeoutException:
            return {"status": "timeout", "message": "qBittorrent request timed out.", "vpn": vpn, "torrents": [], "transfer": {}}
        except (httpx.ConnectError, httpx.HTTPError):
            return {"status": "unreachable", "message": "qBittorrent service is unreachable.", "vpn": vpn, "torrents": [], "transfer": {}}
        except (ValueError, KeyError, TypeError):
            return {"status": "unavailable", "message": "Could not parse qBittorrent queue response.", "vpn": vpn, "torrents": [], "transfer": {}}

    async def control_torrent_action(torrent_hash: str, action: str):
        if not HASH_RE.fullmatch(torrent_hash) or action not in TORRENT_ACTIONS:
            return 400, {"ok": False, "message": "Invalid transfer action."}
        client, url, err_status, error = await _qbit_session(vault)
        if error:
            return 502, {"ok": False, "status": err_status, "message": error}
        fallback = {"pause": "stop", "resume": "start", "stop": "pause", "start": "resume"}
        try:
            async with client:
                data = {"hashes": torrent_hash}
                reply = await client.post(url + f"/api/v2/torrents/{action}", data=data)
                if reply.status_code in (404, 405) and action in fallback:
                    reply = await client.post(url + f"/api/v2/torrents/{fallback[action]}", data=data)
                if reply.status_code in (401, 403):
                    return 502, {"ok": False, "message": "qBittorrent rejected authentication."}
                reply.raise_for_status()
                return 200, {"ok": True, "action": action}
        except httpx.TimeoutException:
            return 502, {"ok": False, "message": f"Timed out trying to {action} transfer."}
        except httpx.HTTPError:
            return 502, {"ok": False, "message": f"Failed to {action} transfer."}

    async def get_arr_options(service: str):
        if service not in ARR_SERVICES:
            return 404, {"status": "unavailable", "message": "Unknown service.", "profiles": [], "folders": []}
        client, url, error = await _arr_client(service, vault)
        if error:
            return 200, {"status": "unavailable", "message": error, "profiles": [], "folders": []}
        try:
            async with client:
                prof_res, fold_res = await asyncio.gather(
                    client.get(url + "/api/v3/qualityprofile"),
                    client.get(url + "/api/v3/rootfolder"),
                )
                prof_res.raise_for_status()
                fold_res.raise_for_status()
                profiles = [{"id": int(p["id"]), "name": str(p["name"])} for p in prof_res.json()]
                folders = [{"path": str(f["path"]), "free_space": int(f.get("freeSpace", 0))} for f in fold_res.json()]
                return 200, {"status": "ok", "profiles": profiles, "folders": folders}
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            return 200, {"status": "unavailable", "message": f"Could not load {service.title()} options.", "profiles": [], "folders": []}

    async def lookup_arr_media(service: str, q: str = ""):
        if service not in ARR_SERVICES:
            return 404, {"status": "unavailable", "message": "Unknown service.", "items": []}
        term = q.strip()
        if not term or len(term) > 120:
            return 200, {"status": "ok", "items": []}
        client, url, error = await _arr_client(service, vault)
        if error:
            return 200, {"status": "unavailable", "message": error, "items": []}
        endpoint = "/api/v3/movie/lookup" if service == "radarr" else "/api/v3/series/lookup"
        id_key = "tmdbId" if service == "radarr" else "tvdbId"
        try:
            async with client:
                res = await client.get(url + endpoint, params={"term": term})
                res.raise_for_status()
                items = []
                for row in res.json()[:20]:
                    media_id = row.get(id_key)
                    if not media_id:
                        continue
                    poster = ""
                    for img in row.get("images") or []:
                        if img.get("coverType") == "poster" and img.get("remoteUrl"):
                            poster = str(img["remoteUrl"])
                            break
                    items.append({
                        "id": int(media_id),
                        "title": str(row.get("title", ""))[:200],
                        "year": int(row.get("year") or 0),
                        "overview": str(row.get("overview", ""))[:320],
                        "poster": poster,
                        "in_library": bool(row.get("id")),
                        "monitored": bool(row.get("monitored")),
                        "seasons": len(row.get("seasons") or []) if service == "sonarr" else 0,
                    })
                return 200, {"status": "ok", "items": items}
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            return 200, {"status": "unavailable", "message": f"{service.title()} lookup failed.", "items": []}

    async def add_arr_media(service: str, body: AddMediaRequest):
        if service not in ARR_SERVICES:
            return 404, {"ok": False, "message": "Unknown service."}
        client, url, error = await _arr_client(service, vault)
        if error:
            return 502, {"ok": False, "message": error}
        try:
            async with client:
                if service == "radarr":
                    lookup = await client.get(url + "/api/v3/movie/lookup/tmdb", params={"tmdbId": body.id})
                    lookup.raise_for_status()
                    payload = lookup.json()
                    payload.update({
                        "qualityProfileId": body.quality_profile_id,
                        "rootFolderPath": body.root_folder_path,
                        "monitored": True,
                        "addOptions": {"searchForMovie": True},
                    })
                    res = await client.post(url + "/api/v3/movie", json=payload)
                else:
                    lookup = await client.get(url + "/api/v3/series/lookup", params={"term": f"tvdb:{body.id}"})
                    lookup.raise_for_status()
                    matches = lookup.json()
                    if not matches:
                        return 404, {"ok": False, "message": "Series not found in Sonarr lookup."}
                    payload = matches[0]
                    payload.update({
                        "qualityProfileId": body.quality_profile_id,
                        "rootFolderPath": body.root_folder_path,
                        "monitored": True,
                        "addOptions": {
                            "monitor": body.monitor,
                            "searchForMissingEpisodes": True,
                        },
                    })
                    res = await client.post(url + "/api/v3/series", json=payload)
                if res.status_code in (200, 201):
                    return 200, {"ok": True, "message": f"Added {body.title} to {service.title()}."}
                return 502, {"ok": False, "message": f"{service.title()} returned HTTP {res.status_code}."}
        except (httpx.HTTPError, ValueError, KeyError, TypeError, IndexError):
            return 502, {"ok": False, "message": f"Failed to add {body.title} to {service.title()}."}

    app.state.download_status = get_status

    @app.get("/v1/downloads/status")
    async def downloads_status(request: Request):
        await identity(request)
        return JSONResponse(await get_status(), headers={"Cache-Control": "no-store"})

    @app.post("/v1/downloads/torrent/{torrent_hash}/{action}")
    async def control_torrent(request: Request, torrent_hash: str, action: str):
        await identity(request)
        if not HASH_RE.fullmatch(torrent_hash) or action not in TORRENT_ACTIONS:
            return Response(status_code=400)
        code, payload = await control_torrent_action(torrent_hash, action)
        return JSONResponse(payload, status_code=code)

    @app.get("/v1/downloads/{service}/options")
    async def arr_options(request: Request, service: str):
        await identity(request)
        if service not in ARR_SERVICES:
            return Response(status_code=404)
        code, payload = await get_arr_options(service)
        return JSONResponse(payload, status_code=code)

    @app.get("/v1/downloads/{service}/lookup")
    async def arr_lookup(request: Request, service: str, q: str = ""):
        await identity(request)
        if service not in ARR_SERVICES:
            return Response(status_code=404)
        code, payload = await lookup_arr_media(service, q)
        return JSONResponse(payload, status_code=code)

    @app.post("/v1/downloads/{service}/add")
    async def arr_add(request: Request, service: str):
        await identity(request)
        if service not in ARR_SERVICES:
            return Response(status_code=404)
        try:
            body = AddMediaRequest.model_validate_json(await request.body())
        except Exception:
            return JSONResponse({"ok": False, "message": "Invalid download request."}, status_code=422)
        code, payload = await add_arr_media(service, body)
        return JSONResponse(payload, status_code=code)

    app.state.mobile_downloads = (
        get_status,
        control_torrent_action,
        get_arr_options,
        lookup_arr_media,
        add_arr_media,
    )
