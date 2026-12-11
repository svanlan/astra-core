"""Read-only Home Assistant camera discovery and private HLS relay."""
import asyncio
import re
import secrets
import time
from collections import deque
from dataclasses import dataclass

import httpx
from fastapi import Request
from fastapi.responses import JSONResponse, Response

from .client import HomeError
from .tapo_config import credentials_for, load_sources, source_url
from .tapo_relay import SafariRelay, TapoRelay, start_relay

ENTITY = re.compile(r"camera\.[a-z0-9_]{1,200}")
RESOURCE = re.compile(r"(?:master_playlist\.m3u8|playlist\.m3u8|init\.mp4|segment/[0-9]+(?:\.[0-9]+)?\.m4s)")
HLS_URL = re.compile(r"(/api/hls/[a-f0-9]{16,128}/)(master_playlist\.m3u8|playlist\.m3u8)")
BEDROOM = "camera.jensen_s_room_jensens_bedroom_camera_live_view"
SOUND_TRIGGERS = {BEDROOM: "binary_sensor.jensen_s_room_jensens_bed_noise"}
MIME = {"image/jpeg", "image/png", "image/webp"}


TICKET_GRACE_SECONDS = 20
VIDEO_HEALTH_AGE = 12
SOUND_HEALTH_AGE = 30


def observed(sample, now, limit):
    if sample is None:
        return {"status": "unknown", "age_seconds": None}
    status, checked = sample
    age = max(0, now - checked)
    return {"status": "stale" if age >= limit else status, "age_seconds": round(age, 1)}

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


EVENT_LIMIT = 64
EVENT_TTL = 30
ARM_LIMIT = 256
WIRE_TOKEN = re.compile(r"[0-9a-f]{32}")
WIRE_CURSOR = re.compile(r"[0-9]{1,19}")


@dataclass
class ArmedCursor:
    sensor: str
    acknowledged: int
    offered: int | None = None


class CameraEvents:
    def __init__(self):
        self.session = secrets.token_hex(16)
        self.sequence = 0
        self.buffers = {sensor: deque() for sensor in SOUND_TRIGGERS.values()}
        self.last_detection = {}
        self.timers = {}
        self.cursors = {}
        self.counts = dict.fromkeys(("received", "delivered", "buffered_retrieved",
                                    "duplicates_suppressed", "expired", "overflows"), 0)

    def count(self, key):
        self.counts[key] = min(self.counts[key] + 1, (1 << 63) - 1)

    def expire(self, sensor):
        buffer = self.buffers[sensor]
        now = time.monotonic()
        while buffer and now - buffer[0][1] >= EVENT_TTL:
            buffer.popleft()
            self.count("expired")

    def schedule_expiration(self, sensor):
        self.timers.pop(sensor, None)
        self.expire(sensor)
        if buffer := self.buffers[sensor]:
            delay = EVENT_TTL - (time.monotonic() - buffer[0][1])
            self.timers[sensor] = asyncio.get_running_loop().call_later(
                max(0.001, delay), self.schedule_expiration, sensor)

    def receive(self, sensor, detection):
        self.count("received")
        self.expire(sensor)
        buffer = self.buffers[sensor]
        if detection == self.last_detection.get(sensor) or any(item[2] == detection for item in buffer):
            self.count("duplicates_suppressed")
            return False
        self.last_detection[sensor] = detection
        self.sequence += 1
        if len(buffer) == EVENT_LIMIT:
            buffer.popleft()
            self.count("overflows")
        buffer.append((self.sequence, time.monotonic(), detection))
        if sensor not in self.timers:
            self.schedule_expiration(sensor)
        return True

    def arm(self, terminal, sensor, token):
        key = terminal, token, sensor
        cursor = self.cursors.get(key)
        if cursor is None:
            if len(self.cursors) == ARM_LIMIT:
                self.cursors.pop(next(iter(self.cursors)))
            cursor = self.cursors[key] = ArmedCursor(sensor, self.sequence)
        return cursor

    def reply(self, cursor, buffered=True, allow_event=True):
        result = {"activity": False, "core_session": self.session, "cursor": str(cursor.acknowledged)}
        if allow_event:
            self.expire(cursor.sensor)
            event = next((number for number, _, _ in self.buffers[cursor.sensor]
                          if number > cursor.acknowledged), None)
            if event is not None:
                if buffered and event != cursor.offered:
                    self.count("buffered_retrieved")
                cursor.offered = event
                result.update(activity=True, event_id=str(event))
        return result

    def acknowledge(self, cursor, ack):
        if cursor.offered is not None and ack == cursor.offered:
            cursor.acknowledged, cursor.offered = ack, None
            self.count("delivered")


def install_camera_routes(app, lighting, identity):
    client = lighting.client
    tickets = {}
    initial_playlists = set()
    relays = {}
    safari_relays = {}
    waiting = {}
    shutdown = asyncio.Event()
    events = CameraEvents()

    def close_listeners():
        shutdown.set()
        for timer in events.timers.values():
            timer.cancel()
        events.timers.clear()

    app.state.close_camera_listeners = close_listeners
    app.state.sentinel_runtime = {"events": events, "waiting": waiting, "relays": relays}
    sound_health = {}

    def _sentinel_hook(name, *args):
        hooks = getattr(app.state, "sentinel_hooks", None)
        if isinstance(hooks, dict) and callable(hooks.get(name)):
            try:
                hooks[name](*args)
            except Exception:
                pass

    def camera_activity(data):
        sensor = data.get("entity_id")
        if shutdown.is_set() or sensor not in SOUND_TRIGGERS.values():
            return
        old, new = data.get("old_state"), data.get("new_state")
        if not isinstance(old, dict) or not isinstance(new, dict):
            return
        if old.get("state") != "off" or new.get("state") != "on":
            return
        detection = new.get("last_changed")
        if not isinstance(detection, str) or not detection or len(detection) > 128:
            return
        if not events.receive(sensor, detection):
            _sentinel_hook("on_duplicate", sensor)
            return
        for selected, pending in waiting.values():
            if sensor == selected:
                pending.set()

    lighting.camera_activity = camera_activity

    async def listen_for(request: Request, terminal: str, entity: str, arm=None, session="", ack="0"):
        if entity not in SOUND_TRIGGERS or not lighting.config.enabled:
            return Response(status_code=404)
        if shutdown.is_set():
            return Response(status_code=503)
        if terminal not in waiting and len(waiting) >= 4:
            return Response(status_code=429)
        sensor = SOUND_TRIGGERS[entity]
        cursor = None
        if arm is not None:
            if not WIRE_TOKEN.fullmatch(arm) or (session and not WIRE_TOKEN.fullmatch(session)) or not WIRE_CURSOR.fullmatch(ack):
                return Response(status_code=400)
            cursor = events.arm(terminal, sensor, arm)
            if session != events.session:
                # Initialize at the arm floor. Lost initialization replies can
                # retry the same arm without moving that floor.
                return JSONResponse(events.reply(cursor, allow_event=False), headers={"Cache-Control": "no-store"})
            events.acknowledge(cursor, int(ack))
            result = events.reply(cursor)
            if result["activity"]:
                _sentinel_hook("on_delivery", sensor, terminal)
                return JSONResponse(result, headers={"Cache-Control": "no-store"})
        if previous := waiting.pop(terminal, None):
            previous[1].set()
        pending = asyncio.Event()
        waiting[terminal] = SOUND_TRIGGERS[entity], pending

        async def disconnected():
            while (await request.receive())["type"] != "http.disconnect":
                pass

        tasks = [asyncio.create_task(coro) for coro in (pending.wait(), disconnected(), shutdown.wait())]
        try:
            await asyncio.wait(tasks, timeout=18, return_when=asyncio.FIRST_COMPLETED)
        finally:
            owns_poll = waiting.get(terminal) == (sensor, pending)
            if owns_poll:
                waiting.pop(terminal, None)
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
        if cursor is not None:
            current = owns_poll and events.cursors.get((terminal, arm, sensor)) is cursor
            result = events.reply(cursor, buffered=False, allow_event=current and not shutdown.is_set())
        else:
            result = {"activity": pending.is_set() and not shutdown.is_set()}
        if result.get("activity"):
            _sentinel_hook("on_delivery", sensor, terminal)
        return JSONResponse(result, headers={"Cache-Control": "no-store"})

    @app.get("/v1/cameras/listen/{entity}")
    async def listen(request: Request, entity: str):
        terminal = await identity(request)
        return await listen_for(
            request,
            terminal,
            entity,
            arm=request.query_params.get("arm"),
            session=request.query_params.get("core_session", ""),
            ack=request.query_params.get("ack", "0"),
        )

    def health(entity, direct, ha_state, now):
        relay = relays.get(entity) if direct else None
        reachability = getattr(relay, "reachability", None)
        if not direct and ha_state in {"off", "unavailable"}:
            reachability = "unavailable", now
        sound = observed(sound_health.get(SOUND_TRIGGERS.get(entity)), now, SOUND_HEALTH_AGE)
        if entity not in SOUND_TRIGGERS:
            sound["status"] = "not_configured"
        elif sound["status"] == "available" and not getattr(lighting, "live", False):
            sound["status"] = "unavailable"
        return {"configured": True, "source": "rtsp" if direct else "home_assistant",
                "reachability": observed(reachability, now, VIDEO_HEALTH_AGE),
                "video": observed(getattr(relay, "video", None), now, VIDEO_HEALTH_AGE),
                "sound": sound}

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
                        "stream": True, "sound": entity in SOUND_TRIGGERS,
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
        else:
            sensor_states = {state.get("entity_id"): state.get("state") for state in states
                             if state.get("entity_id") in SOUND_TRIGGERS.values()}
            for sensor in SOUND_TRIGGERS.values():
                state = sensor_states.get(sensor)
                status = "available" if state in {"on", "off"} else "unknown" if state == "unknown" else "unavailable"
                sound_health[sensor] = status, time.monotonic()
        now = time.monotonic()
        for entity, row in direct.items():
            row["health"] = health(entity, True, None, now)
            # Legacy clients use online to decide whether they can try playback.
            # An idle relay is intentionally unknown and must remain selectable.
            row["online"] = row["health"]["reachability"]["status"] != "unavailable"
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
                   "sound": entity in SOUND_TRIGGERS, "health": health(entity, False, state.get("state"), now)}
            if not device_id:
                ungrouped.append(row)
                continue
            rank = (0 if entity.endswith("_live_view") else 1 if entity.endswith("_hd_stream") else 2 if entity.endswith("_sd_stream") else 3)
            if device_id not in grouped or rank < grouped[device_id][0]:
                grouped[device_id] = (rank, row)
        rows = [item[1] for item in grouped.values()] + ungrouped
        combined = [*direct.values(), *rows]

        def _norm_cam_name(name: str, entity_id: str) -> str:
            raw = (name or entity_id or "").lower()
            raw = re.sub(r"\b(live\s*view|hd\s*stream|sd\s*stream|main\s*stream|sub\s*stream|stream|camera|bedroom|bed|room)\b", "", raw)
            raw = re.sub(r"[^a-z0-9]+", " ", raw).strip()
            return raw or entity_id

        def _is_secondary_stream(row: dict) -> bool:
            eid = (row.get("id") or "").lower()
            nm = (row.get("name") or "").lower()
            return eid.endswith(("_hd_stream", "_sd_stream")) or "hd stream" in nm or "sd stream" in nm

        def _cam_rank(row: dict) -> tuple:
            h = row.get("health") or {}
            is_rtsp = h.get("source") == "rtsp"
            eid = row.get("id", "")
            return (
                0 if (row.get("online") and row.get("stream")) else 1,
                0 if not _is_secondary_stream(row) else 1,
                0 if is_rtsp else 1,
                0 if row.get("sound") else 1,
                0 if eid.endswith("_live_view") else 1,
                eid,
            )

        deduped = {}
        for row in combined:
            key = _norm_cam_name(row.get("name", ""), row.get("id", ""))
            if key not in deduped or _cam_rank(row) < _cam_rank(deduped[key]):
                deduped[key] = row
        working = [r for r in deduped.values() if r.get("online") and r.get("stream") and not _is_secondary_stream(r)]
        if not working:
            working = [r for r in deduped.values() if r.get("online") and r.get("stream")]
        final_rows = working if working else list(deduped.values())
        return sorted(final_rows, key=lambda row: row["name"].casefold())

    async def find(entity):
        if ENTITY.fullmatch(entity):
            return next((row for row in await inventory() if row["id"] == entity), None)
        return None

    @app.get("/v1/cameras")
    async def cameras(request: Request):
        await identity(request)
        return JSONResponse({"cameras": await inventory(), "event_delivery": events.counts.copy()}, headers={"Cache-Control": "no-store"})

    @app.get("/v1/cameras/snapshot/{entity}")
    async def snapshot(request: Request, entity: str):
        await identity(request)
        camera = await find(entity)
        if not camera or (not camera["online"] and camera["health"]["source"] != "rtsp"):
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
        return await play_for(request, terminal, entity)

    async def play_for(request, terminal, entity, *, trim_initial=True, safari=False):
        if not ENTITY.fullmatch(entity):
            return Response(status_code=404)
        if safari:
            relay = await start_relay(safari_relays, entity, relay_cls=SafariRelay)
        else:
            relay = await start_relay(relays, entity)
        if relay:
            _sentinel_hook("on_playback", entity, "relay_started", terminal)
            return issue_ticket(request, terminal, relay, "playlist.m3u8", trim_initial=trim_initial)
        camera = await find(entity)
        if not camera or (not camera["online"] and camera["health"]["source"] != "rtsp") or not camera["stream"]:
            _sentinel_hook("on_playback", entity, "unavailable", terminal)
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
            _sentinel_hook("on_playback", entity, "stream_failed", terminal)
            return Response(status_code=502)
        _sentinel_hook("on_playback", entity, "ha_hls_started", terminal)
        return issue_ticket(request, terminal, match[1], match[2])

    def issue_ticket(request, terminal, source, playlist, *, trim_initial=True):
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
        if trim_initial and isinstance(source, TapoRelay):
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

    app.state.mobile_camera_relay = (inventory, play_for, hls, listen_for)
