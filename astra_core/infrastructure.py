"""Read-only household media health. Connection secrets stay in Core's environment."""
import asyncio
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


def qbit_host_status():
    try:
        data = json.loads(Path("/run/astra-qbit-status.json").read_text())
        if type(data["checked"]) is not int or not 0 <= time() - data["checked"] <= 150:
            return None
        return QBIT_STATUS.get(data["status"])
    except (ValueError, OSError, KeyError, TypeError):
        return None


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


class Monitor:
    def __init__(self, store, vault=None):
        self.store = store
        self.vault = vault
        self.rows = {}
        self.wake = asyncio.Event()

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
               "auth": "not checked", "details": [], "last_success": None, "last_failure": None}
        host = qbit_host_status() if key == "qbittorrent" and enabled else None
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
            row["details"] = ["Monitoring disabled." if not enabled else
                              "Set the approved Core endpoint." if not url else "Add credentials in NEXUS Credential Vault."]
        else:
            try:
                async with asyncio.timeout(18):
                    if credential and credential["kind"] == "login":
                        async with httpx.AsyncClient(timeout=5, follow_redirects=False, trust_env=False) as session:
                            login = await session.post(url + "/api/v2/auth/login", headers={"Referer": url + "/"},
                                                       data={"username": credential["username"], "password": credential["password"]})
                            login.raise_for_status()
                            if login.text.strip() != "Ok." or not session.cookies.get("SID"):
                                row.update(status="degraded", auth="rejected", details=["Service rejected the login."])
                            else:
                                row["details"] = await self.inspect(session, key, url, "")
                    else:
                        row["details"] = await self.inspect(client, key, url, credential["token"] if credential else token)
                if row["auth"] != "rejected":
                    row["status"] = "degraded" if any(x.startswith("Warning:") for x in row["details"]) else "operational"
                    row["auth"] = "accepted"
                    row["last_success"] = row["checked"]
            except httpx.HTTPStatusError as error:
                code = error.response.status_code
                row.update(status="degraded" if code in (401, 403) or code >= 500 else "unknown",
                           auth="rejected" if code in (401, 403) else "not confirmed",
                           details=[f"API returned HTTP {code}."])
            except (httpx.ConnectError, httpx.TimeoutException, TimeoutError):
                row.update(status="offline", details=["API connection failed or timed out."])
            except (httpx.HTTPError, ValueError, TypeError, AttributeError):
                row.update(status="unknown", details=["API response could not be interpreted."])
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
    async def inspect(client, key, url, token):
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
        groups = {"downloadclient": "Download client", "import": "Import",
                  "diskspace": "Storage", "rootfolder": "Storage",
                  "indexer": "Indexer", "application": "Application synchronization"}
        for item in health:
            source = re.sub(r"[^a-z]", "", str(item.get("source", "")).lower())
            category = next((label for marker, label in groups.items() if marker in source), "Application")
            warning = f"Warning: {category} health notice."
            if warning not in result:
                result.append(warning)
        if key != "prowlarr":
            disks = await request(api + "/diskspace")
            if not isinstance(disks, list):
                raise ValueError("Invalid storage response.")
            if any(0 <= disk.get("freeSpace", -1) < 1024**3 for disk in disks):
                result.append("Warning: Less than 1 GiB free on a reported volume.")
        return result

    async def poll(self):
        from .plex import plex_health
        due = {}
        plex_due = 0
        async with httpx.AsyncClient(timeout=5, follow_redirects=False, trust_env=False) as client:
            while True:
                try:
                    settings = await asyncio.to_thread(self.stored)
                    now = asyncio.get_running_loop().time()
                    if now >= plex_due:
                        plex = await plex_health()
                        self.rows["plex"] = {"id": "plex", "name": "Plex", "checked": timestamp(), **plex}
                        plex_due = now + 180
                    keys = [key for key in SERVICES if due.get(key, 0) <= now]
                    results = await asyncio.gather(*(self.check(client, key, SERVICES[key][1], settings.get(key, {}))
                                                     for key in keys), return_exceptions=True)
                    for key, status in zip(keys, results):
                        delay = settings.get(key, {}).get("interval", 180)
                        due[key] = now + delay * (2 if isinstance(status, Exception) or status == "offline" else 1)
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
