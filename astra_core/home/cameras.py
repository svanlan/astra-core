"""Read-only Home Assistant camera discovery and private HLS relay."""
import asyncio
import re
import secrets
import time

import httpx
from fastapi import Request
from fastapi.responses import JSONResponse, Response

from .client import HomeError
from .tapo_config import credentials_for, load_sources, source_url
from .tapo_relay import TapoRelay, start_relay

ENTITY = re.compile(r"camera\.[a-z0-9_]{1,200}")
RESOURCE = re.compile(r"(?:master_playlist\.m3u8|playlist\.m3u8|init\.mp4|segment/[0-9]+(?:\.[0-9]+)?\.m4s)")
HLS_URL = re.compile(r"(/api/hls/[a-f0-9]{16,128}/)(master_playlist\.m3u8|playlist\.m3u8)")
BEDROOM = "camera.jensen_s_room_jensens_bedroom_camera_live_view"
SOUND_TRIGGERS = {BEDROOM: "binary_sensor.jensen_s_room_jensens_bed_noise"}
MIME = {"image/jpeg", "image/png", "image/webp"}


TICKET_GRACE_SECONDS = 20

LOCAL_RESOURCE = re.compile(r"(?:playlist\.m3u8|segment-[0-9]{1,12}\.ts)")


def latest_segment_playlist(data):
    """Start new local HLS readers at the newest complete segment."""
    lines = data.splitlines()
    segments = [index for index, line in enumerate(lines) if line.startswith(b"#EXTINF:")]
    if len(segments) < 2:
        return data
    for index, line in enumerate(lines[:segments[0]]):
        if line.startswith(b"#EXT-X-MEDIA-SEQUENCE:"):
            try:
                first = int(line.split(b":", 1)[1])
            except ValueError:
                return data
            lines[index] = f"#EXT-X-MEDIA-SEQUENCE:{first + len(segments) - 1}".encode()
            return b"\n".join(lines[:segments[0]] + lines[segments[-1]:]) + b"\n"
    return data


def safe_playlist(data):
    try:
        lines = data.decode("utf-8").splitlines()
    except UnicodeError:
        return False
    if not lines or lines[0] != "#EXTM3U":
        return False
    for line in lines:
        references = re.findall(r'URI="([^"]*)"', line) if line.startswith("#") else [line] if line else []
        if line.count("URI=") > len(references) or any(not RESOURCE.fullmatch(ref.removeprefix("./")) for ref in references):
            return False
    return True


async def bounded_get(http, path, limit, params=None):
    async with http.stream("GET", path, params=params) as reply:
        reply.raise_for_status()
        result = bytearray()
        async for chunk in reply.aiter_bytes(chunk_size=65536):
            if len(result) + len(chunk) > limit:
                raise ValueError("Camera response exceeds limit")
            result.extend(chunk)
        return bytes(result), reply.headers.get("content-type", "").split(";", 1)[0]


def install_camera_routes(app, lighting, identity):
    client = lighting.client
    tickets = {}
    initial_playlists = set()
    relays = {}
    waiting = {}
    last_detection = {}

    def camera_activity(data):
        sensor = data.get("entity_id")
        if sensor not in SOUND_TRIGGERS.values():
            return
        old, new = data.get("old_state"), data.get("new_state")
        if not isinstance(old, dict) or not isinstance(new, dict):
            return
        if old.get("state") != "off" or new.get("state") != "on":
            return
        detection = new.get("last_changed")
        if not detection or detection == last_detection.get(sensor):
            return
        last_detection[sensor] = detection
        for selected, pending in waiting.values():
            if sensor == selected:
                pending.set()

    lighting.camera_activity = camera_activity

    @app.get("/v1/cameras/listen/{entity}")
    async def listen(request: Request, entity: str):
        terminal = await identity(request)
        if entity not in SOUND_TRIGGERS or not lighting.config.enabled:
            return Response(status_code=404)
        if terminal not in waiting and len(waiting) >= 4:
            return Response(status_code=429)
        if previous := waiting.pop(terminal, None):
            previous[1].set()
        pending = asyncio.Event()
        waiting[terminal] = SOUND_TRIGGERS[entity], pending
        async def disconnected():
            while (await request.receive())["type"] != "http.disconnect":
                pass

        tasks = [asyncio.create_task(coro) for coro in (pending.wait(), disconnected())]
        try:
            await asyncio.wait(tasks, timeout=18, return_when=asyncio.FIRST_COMPLETED)
        finally:
            if waiting.get(terminal) == (SOUND_TRIGGERS[entity], pending):
                waiting.pop(terminal, None)
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
        return JSONResponse({"activity": pending.is_set()}, headers={"Cache-Control": "no-store"})

    async def inventory():
        if not lighting.config.enabled:
            raise HomeError("camera_disabled", "Home Assistant is disabled.", 409)
        sources = load_sources()
        direct = {}
        for entity, source in sources.items():
            try:
                if ENTITY.fullmatch(entity):
                    source_url(credentials_for(source, sources))
                    direct[entity] = {
                        "id": entity, "name": "Jensen’s bedroom camera Live view" if entity == BEDROOM else entity,
                        "online": True, "stream": True, "sound": entity in SOUND_TRIGGERS,
                    }
            except (KeyError, ValueError, TypeError, AttributeError):
                continue
        try:
            await lighting.registry()
            states = await client.states()
        except HomeError:
            if not direct:
                raise
            states = []
        direct_devices = {
            lighting.entities.get(entity, {}).get("device_id")
            for entity in direct
            if lighting.entities.get(entity, {}).get("device_id")
        }
        grouped = {}
        ungrouped = []
        for state in states:
            entity = state.get("entity_id", "")
            if not ENTITY.fullmatch(entity):
                continue
            entry = lighting.entities.get(entity, {})
            device_id = entry.get("device_id")
            device = lighting.devices.get(device_id, {})
            platform = str(entry.get("platform", "")).casefold()
            manufacturer = str(device.get("manufacturer", "")).casefold()
            model = str(device.get("model", "")).casefold()
            if ("tapo" not in platform and platform != "tplink"
                    and "tapo" not in manufacturer and "tapo" not in model):
                continue
            if entity in direct:
                direct[entity]["name"] = str((state.get("attributes") or {}).get("friendly_name") or direct[entity]["name"])[:160]
                continue
            if device_id and device_id in direct_devices:
                continue
            if entry.get("disabled_by") or entry.get("hidden_by") or device.get("disabled_by"):
                continue
            attrs = state.get("attributes") or {}
            features = attrs.get("supported_features")
            row = {"id": entity, "name": str(attrs.get("friendly_name") or entity)[:160],
                   "online": state.get("state") not in {"unavailable", "unknown", "off"},
                   "stream": isinstance(features, int) and bool(features & 2),
                   "sound": entity in SOUND_TRIGGERS}
            if not device_id:
                ungrouped.append(row)
                continue
            rank = (0 if entity.endswith("_live_view") else 1 if entity.endswith("_hd_stream") else 2 if entity.endswith("_sd_stream") else 3)
            if device_id not in grouped or rank < grouped[device_id][0]:
                grouped[device_id] = (rank, row)
        rows = [item[1] for item in grouped.values()] + ungrouped
        return sorted([*rows, *direct.values()], key=lambda row: row["name"].casefold())

    async def find(entity):
        if ENTITY.fullmatch(entity):
            return next((row for row in await inventory() if row["id"] == entity), None)
        return None

    @app.get("/v1/cameras")
    async def cameras(request: Request):
        await identity(request)
        return JSONResponse({"cameras": await inventory()}, headers={"Cache-Control": "no-store"})

    @app.get("/v1/cameras/snapshot/{entity}")
    async def snapshot(request: Request, entity: str):
        await identity(request)
        camera = await find(entity)
        if not camera or not camera["online"]:
            return Response(status_code=404)
        try:
            async with asyncio.timeout(10):
                data, mime = await bounded_get(client.http, "/api/camera_proxy/" + entity, 2 * 1024 * 1024, {"width": 480})
            if data and mime in MIME:
                return Response(data, media_type=mime, headers={"Cache-Control": "private, no-store"})
        except (httpx.HTTPError, ValueError, TimeoutError):
            pass
        return Response(status_code=502)

    @app.post("/v1/cameras/play/{entity}")
    async def play(request: Request, entity: str):
        terminal = await identity(request)
        if not ENTITY.fullmatch(entity):
            return Response(status_code=404)
        relay = await start_relay(relays, entity)
        if relay:
            return issue_ticket(request, terminal, relay, "playlist.m3u8")
        camera = await find(entity)
        if not camera or not camera["online"] or not camera["stream"]:
            return Response(status_code=404)
        try:
            async with asyncio.timeout(8), client.socket() as socket:
                import json
                await socket.send(json.dumps({"id": 1, "type": "camera/stream", "entity_id": entity, "format": "hls"}))
                result = await client.receive(socket)
                path = (result.get("result") or {}).get("url", "")
                match = HLS_URL.fullmatch(path) if result.get("id") == 1 and result.get("success") else None
        except (HomeError, ValueError, TypeError, AttributeError, TimeoutError):
            match = None
        if not match:
            return Response(status_code=502)
        return issue_ticket(request, terminal, match[1], match[2])

    def issue_ticket(request, terminal, source, playlist):
        now = time.monotonic()
        owned = []
        for key, (expires, owner, host, relay_source) in tuple(tickets.items()):
            if expires <= now:
                del tickets[key]
                initial_playlists.discard(key)
            elif owner == terminal:
                owned.append(key)
                tickets[key] = min(expires, now + TICKET_GRACE_SECONDS), owner, host, relay_source
        # Leave the preceding request usable while the player opens its replacement.
        for key in owned[:-1]:
            del tickets[key]
            initial_playlists.discard(key)
        if len(tickets) >= 16:
            return Response(status_code=503)
        ticket = secrets.token_urlsafe(24)
        tickets[ticket] = now + 3600, terminal, request.client.host, source
        if isinstance(source, TapoRelay):
            initial_playlists.add(ticket)
        return JSONResponse({"path": f"/v1/cameras/hls/{ticket}/{playlist}"},
                            headers={"Cache-Control": "no-store"})

    @app.get("/v1/cameras/hls/{ticket}/{resource:path}")
    async def hls(request: Request, ticket: str, resource: str):
        now = time.monotonic()
        session = tickets.get(ticket)
        if not session or session[0] <= now or session[2] != request.client.host:
            return Response(status_code=404)
        if session[0] - now > TICKET_GRACE_SECONDS:
            tickets[ticket] = now + 3600, session[1], session[2], session[3]
        source = session[3]
        if isinstance(source, TapoRelay):
            if not LOCAL_RESOURCE.fullmatch(resource) or not (data := source.read(resource)):
                return Response(status_code=404)
            if resource == "playlist.m3u8" and ticket in initial_playlists:
                initial_playlists.discard(ticket)
                data = latest_segment_playlist(data)
            mime = "video/mp2t" if resource.endswith(".ts") else "application/vnd.apple.mpegurl"
            return Response(data, media_type=mime, headers={"Cache-Control": "private, no-store"})
        if not RESOURCE.fullmatch(resource):
            return Response(status_code=404)
        suffix = resource.rsplit(".", 1)[-1]
        try:
            async with asyncio.timeout(12):
                data, _ = await bounded_get(client.http, source + resource, 12 * 1024 * 1024)
            if suffix == "m3u8" and not safe_playlist(data):
                return Response(status_code=502)
            mime = {"m3u8": "application/vnd.apple.mpegurl", "mp4": "video/mp4", "m4s": "video/iso.segment"}[suffix]
            return Response(data, media_type=mime, headers={"Cache-Control": "private, no-store"})
        except httpx.HTTPStatusError as error:
            return Response(status_code=404 if error.response.status_code == 404 else 502)
        except (httpx.HTTPError, ValueError, TimeoutError):
            return Response(status_code=502)
