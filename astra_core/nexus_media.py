"""Allowlisted media administration adapter. Upstream credentials never leave Core."""
import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
import json
import re
from typing import Literal

import httpx
from cryptography.fernet import InvalidToken
from fastapi import Request
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field

from .infrastructure import SERVICES, configured_endpoint, qbit_host_status

ARR = {"sonarr": ("series", "tvdbId", "tvdb"), "radarr": ("movie", "tmdbId", "tmdb")}
MAX_BODY = 16 * 1024 * 1024


class MediaError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


class Add(BaseModel):
    model_config = ConfigDict(extra="forbid")
    identifier: int = Field(gt=0, le=2**31 - 1, strict=True)
    profile: int = Field(gt=0, le=2**31 - 1, strict=True)
    folder: int = Field(gt=0, le=2**31 - 1, strict=True)
    monitored: bool
    confirm: Literal[True]


class Confirmation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirm: Literal[True]


class MonitorChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    monitored: bool
    season: int | None = Field(default=None, ge=0, le=999, strict=True)


def number(value):
    return value if type(value) in (int, float) and -1e14 <= value <= 1e14 else None


def text(value, secrets, limit=280):
    if not isinstance(value, str):
        return ""
    for secret in secrets:
        if secret:
            value = value.replace(secret, "[redacted]")
    return value[:limit]


class Service:
    def __init__(self, client, key, secrets):
        self.client, self.key, self.secrets = client, key, secrets
        self.prefix = "/api/v1" if key == "prowlarr" else "/api/v2" if key == "qbittorrent" else "/api/v3"

    async def request(self, path, method="GET", *, query=None, payload=None, artwork=False):
        async with self.client.stream(method, self.prefix + path, params=query,
                                      json=payload) as reply:
            if reply.status_code in (401, 403):
                raise MediaError(502, "The service rejected its configured credentials.")
            if reply.status_code >= 400:
                raise MediaError(404 if reply.status_code == 404 else 502,
                                 f"The service returned HTTP {reply.status_code}.")
            if reply.is_redirect:
                raise MediaError(502, "The service redirected the request.")
            body = bytearray()
            async for part in reply.aiter_bytes():
                body.extend(part)
                if len(body) > MAX_BODY:
                    raise MediaError(502, "The service response exceeded the size limit.")
            if artwork:
                mime = reply.headers.get("Content-Type", "").split(";", 1)[0]
                if mime not in {"image/jpeg", "image/png", "image/webp", "image/gif"}:
                    raise MediaError(502, "The service returned unsupported artwork.")
                return bytes(body), mime
            return json.loads(body) if body else None

    def item(self, item):
        identifier = number(item.get("id"))
        artwork = None
        if type(identifier) is int and identifier > 0 and item.get("images"):
            artwork = f"/nexus-admin/media/{self.key}/artwork/{identifier}"
        fields = ARR[self.key]
        return {"id": identifier, "reference": number(item.get(fields[1])), "title": text(item.get("title"), self.secrets),
                "overview": text(item.get("overview"), self.secrets, 1200), "year": number(item.get("year")),
                "monitored": item.get("monitored") is True, "has_file": item.get("hasFile") if isinstance(item.get("hasFile"), bool) else None,
                "artwork": artwork,
                "seasons": [{"number": number(season.get("seasonNumber")), "monitored": season.get("monitored") is True}
                            for season in item.get("seasons", []) if isinstance(season, dict)]}


class MediaManager:
    def __init__(self, vault, store):
        self.vault, self.store = vault, store
        self.locks = {key: asyncio.Lock() for key in ARR}

    @asynccontextmanager
    async def service(self, key):
        if key not in {*ARR, "prowlarr", "qbittorrent"}:
            raise MediaError(404, "Unknown media service.")
        url, fallback = configured_endpoint(key, SERVICES[key][1])
        credential = await asyncio.to_thread(self.vault.resolve, key)
        if not url or not (credential or fallback):
            raise MediaError(409, "Configure the service in Credential Vault first.")
        if key == "qbittorrent":
            host = qbit_host_status()
            if host and host[0] != "unconfigured":
                raise MediaError(503, host[1])
        values = credential or {"kind": "token", "token": fallback}
        secrets = [values.get(name) for name in ("token", "username", "password")]
        headers = {}
        if values["kind"] == "token":
            headers = ({"Authorization": "Bearer " + values["token"]} if key == "qbittorrent"
                       else {"X-Api-Key": values["token"]})
        async with asyncio.timeout(22), httpx.AsyncClient(base_url=url, trust_env=False, follow_redirects=False,
                                                          timeout=7, headers=headers) as client:
            if values["kind"] == "login":
                reply = await client.post("/api/v2/auth/login", headers={"Referer": url + "/"},
                                          data={"username": values["username"], "password": values["password"]})
                if reply.status_code != 200 or reply.text.strip() != "Ok." or not client.cookies.get("SID"):
                    raise MediaError(502, "qBittorrent rejected its configured login.")
            yield Service(client, key, secrets)

    async def audit(self, action, key, identifier):
        def write():
            with self.store.connection() as db:
                db.execute("INSERT INTO audit(action,target,modified) VALUES(?,?,?)",
                           ("media." + action, f"{key}:{identifier}", datetime.now(timezone.utc).isoformat()))
        await asyncio.to_thread(write)

    async def add(self, key, form, service):
        resource, foreign, prefix = ARR[key]
        async with self.locks[key]:
            items, profiles, folders, matches = await asyncio.gather(
                service.request("/" + resource), service.request("/qualityprofile"), service.request("/rootfolder"),
                service.request("/" + resource + "/lookup", query={"term": f"{prefix}:{form.identifier}"}))
            if any(item.get(foreign) == form.identifier for item in items):
                raise MediaError(409, "This title already exists in the library.")
            folder = next((row for row in folders if row.get("id") == form.folder and row.get("accessible") is not False), None)
            if folder is None or not any(row.get("id") == form.profile for row in profiles):
                raise MediaError(422, "Choose an available root folder and an existing quality profile.")
            match = next((row for row in matches if row.get(foreign) == form.identifier), None)
            if match is None:
                raise MediaError(404, "The selected title could not be verified.")
            fields = ("title", "titleSlug", "year", "images", "overview", foreign)
            if key == "sonarr":
                fields += ("seriesType", "seasons")
            else:
                fields += ("minimumAvailability",)
            payload = {name: match[name] for name in fields if name in match}
            payload.update(qualityProfileId=form.profile, rootFolderPath=folder["path"], monitored=form.monitored)
            payload["addOptions"] = ({"searchForMissingEpisodes": False, "searchForCutoffUnmetEpisodes": False,
                                      "monitor": "all" if form.monitored else "none"} if key == "sonarr"
                                     else {"searchForMovie": False})
            result = await service.request("/" + resource, "POST", payload=payload)
            await self.audit("add", key, result["id"])
            return service.item(result)

    async def change_monitor(self, key, identifier, form, service):
        resource = ARR[key][0]
        async with self.locks[key]:
            row = await service.request(f"/{resource}/{identifier}")
            if row.get("id") != identifier:
                raise MediaError(502, "The service returned the wrong title.")
            if form.season is None:
                row["monitored"] = form.monitored
            elif key == "sonarr":
                season = next((season for season in row.get("seasons", []) if season.get("seasonNumber") == form.season), None)
                if season is None:
                    raise MediaError(404, "Season not found.")
                season["monitored"] = form.monitored
            else:
                raise MediaError(422, "Season monitoring is only supported by Sonarr.")
            updated = await service.request(f"/{resource}/{identifier}", "PUT", query={"moveFiles": "false"}, payload=row)
            confirmed = updated.get("monitored") if form.season is None else next(
                (season.get("monitored") for season in updated.get("seasons", [])
                 if season.get("seasonNumber") == form.season), None)
            if confirmed is not form.monitored:
                raise MediaError(502, "The service did not confirm the requested monitoring state.")
            await self.audit("monitor", key, identifier)
            return service.item(updated)


def install(app, manager, require, response, read_json, ApiError):
    @asynccontextmanager
    async def authorized(request, key):
        await require(request)
        try:
            async with manager.service(key) as service:
                yield service
        except MediaError as error:
            raise ApiError(error.status, "media_service", str(error)) from None
        except (ValueError, KeyError, TypeError, AttributeError, InvalidToken, OSError, httpx.HTTPError, TimeoutError):
            raise ApiError(502, "media_service", "The media service could not complete this operation.") from None

    def library_key(key):
        if key not in ARR:
            raise ApiError(404, "media_service", "Choose Sonarr or Radarr.")

    @app.get("/nexus-admin/media/{key}/library")
    async def library(request: Request, key: str, q: str = "", offset: int = 0):
        async with authorized(request, key) as service:
            library_key(key)
            rows = await service.request("/" + ARR[key][0])
            matches = [row for row in rows if q[:100].casefold() in str(row.get("title", "")).casefold()]
            start = max(0, min(offset, 100000))
            missing = (sum(max(0, row["statistics"].get("episodeCount", 0) -
                               row["statistics"].get("episodeFileCount", 0)) for row in rows
                           if row.get("monitored") and isinstance(row.get("statistics"), dict)) if key == "sonarr"
                       else sum(row.get("monitored") is True and row.get("hasFile") is False for row in rows))
            return response({"total": len(matches), "counts": {"library": len(rows), "monitored": sum(
                row.get("monitored") is True for row in rows), "missing": missing},
                             "items": [service.item(row) for row in matches[start:start + 50]]})

    @app.get("/nexus-admin/media/{key}/lookup")
    async def lookup(request: Request, key: str, q: str):
        async with authorized(request, key) as service:
            library_key(key)
            if not 2 <= len(q.strip()) <= 100:
                raise ApiError(422, "media_search", "Enter between 2 and 100 characters.")
            rows = await service.request("/" + ARR[key][0] + "/lookup", query={"term": q.strip()})
            return response({"items": [service.item(row) for row in rows[:25]]})

    @app.get("/nexus-admin/media/{key}/settings")
    async def settings(request: Request, key: str):
        async with authorized(request, key) as service:
            library_key(key)
            profiles, folders = await asyncio.gather(service.request("/qualityprofile"), service.request("/rootfolder"))
            return response({"profiles": [{"id": number(row["id"]), "name": text(row["name"], service.secrets)} for row in profiles],
                             "folders": [{"id": number(row["id"]), "name": text(row["path"], service.secrets),
                                          "free": number(row.get("freeSpace"))} for row in folders if row.get("accessible") is not False]})

    @app.post("/nexus-admin/media/{key}/library")
    async def add(request: Request, key: str):
        await require(request)
        library_key(key)
        form = await read_json(request, Add)
        async with authorized(request, key) as service:
            return response(await manager.add(key, form, service))

    @app.put("/nexus-admin/media/{key}/library/{identifier}/monitor")
    async def monitor(request: Request, key: str, identifier: int):
        await require(request)
        library_key(key)
        if not 0 < identifier < 2**31:
            raise ApiError(422, "media_identifier", "Invalid library identifier.")
        form = await read_json(request, MonitorChange)
        async with authorized(request, key) as service:
            return response(await manager.change_monitor(key, identifier, form, service))

    @app.get("/nexus-admin/media/{key}/artwork/{identifier}")
    async def artwork(request: Request, key: str, identifier: int):
        async with authorized(request, key) as service:
            library_key(key)
            if not 0 < identifier < 2**31:
                raise ApiError(422, "media_identifier", "Invalid artwork identifier.")
            content, mime = await service.request(f"/mediacover/{identifier}/poster.jpg", artwork=True)
            return Response(content, media_type=mime, headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})

    @app.get("/nexus-admin/media/sonarr/{identifier}/episodes")
    async def episodes(request: Request, identifier: int):
        async with authorized(request, "sonarr") as service:
            if not 0 < identifier < 2**31:
                raise ApiError(422, "media_identifier", "Invalid series identifier.")
            rows = await service.request("/episode", query={"seriesId": identifier})
            return response({"items": [{"id": number(row.get("id")), "title": text(row.get("title"), service.secrets), "season": number(row.get("seasonNumber")),
                                        "episode": number(row.get("episodeNumber")), "monitored": row.get("monitored") is True,
                                        "has_file": row.get("hasFile") is True} for row in rows[:500]]})

    @app.put("/nexus-admin/media/sonarr/episode/{identifier}/monitor")
    async def monitor_episode(request: Request, identifier: int):
        await require(request)
        form = await read_json(request, MonitorChange)
        if not 0 < identifier < 2**31 or form.season is not None:
            raise ApiError(422, "media_identifier", "Invalid episode monitoring request.")
        async with authorized(request, "sonarr") as service:
            await service.request("/episode/monitor", "PUT", payload={
                "episodeIds": [identifier], "monitored": form.monitored})
            current = await service.request(f"/episode/{identifier}")
            if current.get("id") != identifier or current.get("monitored") is not form.monitored:
                raise ApiError(502, "media_unconfirmed", "Sonarr did not confirm the requested monitoring state.")
            await manager.audit("episode-monitor", "sonarr", identifier)
            return response({"monitored": current["monitored"]})

    @app.post("/nexus-admin/media/{key}/library/{identifier}/refresh")
    async def refresh(request: Request, key: str, identifier: int):
        await require(request)
        library_key(key)
        await read_json(request, Confirmation)
        if not 0 < identifier < 2**31:
            raise ApiError(422, "media_identifier", "Invalid library identifier.")
        async with authorized(request, key) as service:
            resource = ARR[key][0]
            current = await service.request(f"/{resource}/{identifier}")
            if current.get("id") != identifier:
                raise ApiError(404, "Library entry not found.")
            command = {"name": "RefreshSeries", "seriesId": identifier} if key == "sonarr" else {
                "name": "RefreshMovie", "movieIds": [identifier]}
            await service.request("/command", "POST", payload=command)
            await manager.audit("refresh", key, identifier)
            return response({"queued": True})

    @app.get("/nexus-admin/media/{key}/activity")
    async def activity(request: Request, key: str):
        async with authorized(request, key) as service:
            library_key(key)
            now = datetime.now(timezone.utc)
            queue, upcoming, history = await asyncio.gather(
                service.request("/queue", query={"page": 1, "pageSize": 20}),
                service.request("/calendar", query={"start": now.date().isoformat(),
                                                     "end": (now + timedelta(days=14)).date().isoformat()}),
                service.request("/history", query={"page": 1, "pageSize": 20, "sortKey": "date",
                                                   "sortDirection": "descending"}))
            def project(rows, keys):
                return [{field: text(row.get(field), service.secrets) for field in keys} for row in rows[:30]]
            return response({"queue": project(queue.get("records", []), ("title", "status", "trackedDownloadStatus")),
                             "upcoming": project(upcoming, ("title", "airDateUtc", "inCinemas", "digitalRelease")),
                             "history": project(history.get("records", []), ("sourceTitle", "eventType", "date"))})

    @app.get("/nexus-admin/media/prowlarr/indexers")
    async def indexers(request: Request):
        async with authorized(request, "prowlarr") as service:
            rows, apps, status = await asyncio.gather(service.request("/indexer"), service.request("/applications"),
                                                       service.request("/indexerstatus"))
            by_indexer = {row.get("indexerId"): row for row in status}
            return response({"indexers": [{"name": text(row.get("name"), service.secrets),
                                            "enabled": row.get("enable") is True,
                                            "disabled_until": text(by_indexer.get(row["id"], {}).get("disabledTill"), service.secrets)}
                                           for row in rows],
                             "applications": [{"name": text(row.get("name"), service.secrets),
                                                 "sync": text(row.get("syncLevel"), service.secrets)} for row in apps]})

    @app.get("/nexus-admin/media/qbittorrent/transfers")
    async def transfers(request: Request):
        async with authorized(request, "qbittorrent") as service:
            rows = await service.request("/torrents/info")
            return response({"items": [{"name": text(row.get("name"), service.secrets), "state": text(row.get("state"), service.secrets),
                                        "progress": number(row.get("progress")), "down": number(row.get("dlspeed")),
                                        "up": number(row.get("upspeed")), "eta": number(row.get("eta"))} for row in rows[:250]]})
