"""Authenticated household downloads (qBittorrent, Radarr, Sonarr) via Core."""
import asyncio
import json
import re
from urllib.parse import quote

import httpx
from fastapi import Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

from .infrastructure import configured_endpoint, qbit_host_status

HASH_RE = re.compile(r"^[a-fA-F0-9]{32,64}$")
TORRENT_ACTIONS = {"pause", "resume", "recheck", "delete"}
ARR_SERVICES = {"radarr": ("Radarr", 7878), "sonarr": ("Sonarr", 8989)}


class AddMediaRequest(BaseModel):
    id: int = Field(ge=1)
    title: str = Field(min_length=1, max_length=300)
    quality_profile_id: int = Field(ge=1)
    root_folder_path: str = Field(min_length=1, max_length=500)
    monitor: str = Field(default="all", pattern=r"^(all|future|latest)$")


async def _qbit_session(vault):
    url, token = configured_endpoint("qbittorrent", 8080)
    if not url:
        return None, None, "qBittorrent endpoint is not configured."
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
            reply.raise_for_status()
            if reply.text.strip() != "Ok." or not client.cookies.get("SID"):
                await client.aclose()
                return None, None, "qBittorrent rejected credentials."
        elif token:
            client.headers["Authorization"] = "Bearer " + token
        return client, url, None
    except httpx.HTTPError:
        await client.aclose()
        return None, None, "Could not connect to qBittorrent."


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
        return None, None, f"Add {service.title()} credentials in NEXUS Vault."
    client = httpx.AsyncClient(
        timeout=12,
        follow_redirects=False,
        trust_env=False,
        headers={"X-Api-Key": token},
    )
    return client, url, None


def install_downloads_routes(app, identity, vault=None):
    @app.get("/v1/downloads/status")
    async def downloads_status(request: Request):
        await identity(request)
        host = qbit_host_status()
        vpn = {
            "status": host[0] if host else "unknown",
            "message": host[1] if host else "VPN watchdog status unavailable.",
        }
        client, url, error = await _qbit_session(vault)
        if error:
            return JSONResponse(
                {"status": "unavailable", "message": error, "vpn": vpn, "torrents": [], "transfer": {}},
                headers={"Cache-Control": "no-store"},
            )
        try:
            async with client:
                transfer_res, torrents_res = await asyncio.gather(
                    client.get(url + "/api/v2/transfer/info"),
                    client.get(url + "/api/v2/torrents/info", params={"sort": "added_on", "reverse": "true"}),
                )
                transfer_res.raise_for_status()
                torrents_res.raise_for_status()
                main_res = await client.get(url + "/api/v2/sync/maindata", params={"rid": 0})
                free_space = -1
                if main_res.status_code == 200:
                    free_space = int((main_res.json().get("server_state") or {}).get("free_space_on_disk", -1))
                t_info = transfer_res.json()
                raw_torrents = torrents_res.json()[:100]
                torrents = [
                    {
                        "hash": str(item.get("hash", "")),
                        "name": str(item.get("name", ""))[:200],
                        "progress": round(float(item.get("progress", 0.0)) * 100, 1),
                        "state": str(item.get("state", "unknown")),
                        "dlspeed": int(item.get("dlspeed", 0)),
                        "upspeed": int(item.get("upspeed", 0)),
                        "eta": int(item.get("eta", 8640000)),
                        "size": int(item.get("size", 0)),
                        "category": str(item.get("category", "")),
                        "ratio": round(float(item.get("ratio", 0.0)), 2),
                    }
                    for item in raw_torrents
                ]
                return JSONResponse(
                    {
                        "status": "ok",
                        "vpn": vpn,
                        "transfer": {
                            "dl_speed": int(t_info.get("dl_info_speed", 0)),
                            "up_speed": int(t_info.get("up_info_speed", 0)),
                            "free_space": free_space,
                        },
                        "torrents": torrents,
                    },
                    headers={"Cache-Control": "no-store"},
                )
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            return JSONResponse(
                {"status": "unavailable", "message": "Could not read qBittorrent queue.", "vpn": vpn, "torrents": [], "transfer": {}},
                headers={"Cache-Control": "no-store"},
            )

    @app.post("/v1/downloads/torrent/{torrent_hash}/{action}")
    async def control_torrent(request: Request, torrent_hash: str, action: str):
        await identity(request)
        if not HASH_RE.fullmatch(torrent_hash) or action not in TORRENT_ACTIONS:
            return Response(status_code=400)
        client, url, error = await _qbit_session(vault)
        if error:
            return JSONResponse({"ok": False, "message": error}, status_code=502)
        try:
            async with client:
                data = {"hashes": torrent_hash}
                if action == "delete":
                    data["deleteFiles"] = "false"
                reply = await client.post(url + f"/api/v2/torrents/{action}", data=data)
                reply.raise_for_status()
                return JSONResponse({"ok": True, "action": action})
        except httpx.HTTPError:
            return JSONResponse({"ok": False, "message": f"Failed to {action} transfer."}, status_code=502)

    @app.get("/v1/downloads/{service}/options")
    async def arr_options(request: Request, service: str):
        await identity(request)
        if service not in ARR_SERVICES:
            return Response(status_code=404)
        client, url, error = await _arr_client(service, vault)
        if error:
            return JSONResponse({"status": "unavailable", "message": error, "profiles": [], "folders": []})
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
                return JSONResponse({"status": "ok", "profiles": profiles, "folders": folders})
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            return JSONResponse({"status": "unavailable", "message": f"Could not load {service.title()} options.", "profiles": [], "folders": []})

    @app.get("/v1/downloads/{service}/lookup")
    async def arr_lookup(request: Request, service: str, q: str = ""):
        await identity(request)
        if service not in ARR_SERVICES:
            return Response(status_code=404)
        term = q.strip()
        if not term or len(term) > 120:
            return JSONResponse({"status": "ok", "items": []})
        client, url, error = await _arr_client(service, vault)
        if error:
            return JSONResponse({"status": "unavailable", "message": error, "items": []})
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
                return JSONResponse({"status": "ok", "items": items})
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            return JSONResponse({"status": "unavailable", "message": f"{service.title()} lookup failed.", "items": []})

    @app.post("/v1/downloads/{service}/add")
    async def arr_add(request: Request, service: str):
        await identity(request)
        if service not in ARR_SERVICES:
            return Response(status_code=404)
        try:
            body = AddMediaRequest.model_validate_json(await request.body())
        except Exception:
            return JSONResponse({"ok": False, "message": "Invalid download request."}, status_code=422)
        client, url, error = await _arr_client(service, vault)
        if error:
            return JSONResponse({"ok": False, "message": error}, status_code=502)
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
                        return JSONResponse({"ok": False, "message": "Series not found in Sonarr lookup."}, status_code=404)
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
                    return JSONResponse({"ok": True, "message": f"Added {body.title} to {service.title()}."})
                return JSONResponse({"ok": False, "message": f"{service.title()} returned HTTP {res.status_code}."}, status_code=502)
        except (httpx.HTTPError, ValueError, KeyError, TypeError, IndexError):
            return JSONResponse({"ok": False, "message": f"Failed to add {body.title} to {service.title()}."}, status_code=502)
