"""Fixed, encrypted FILES-to-CORE operations for the mobile TERMINAL."""
import asyncio
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import time
from typing import Literal
from urllib.parse import unquote
from uuid import UUID, uuid5, NAMESPACE_DNS

from cryptography.fernet import Fernet, InvalidToken
from fastapi import Request
from fastapi.responses import Response, StreamingResponse
import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .downloads import ARR_SERVICES, HASH_RE, TORRENT_ACTIONS, AddMediaRequest
from .home.cameras import ENTITY, LOCAL_RESOURCE, RESOURCE
from .home.client import HomeError
from .home.models import Control
from .mobile_read import SOURCE
from .providers import ProviderError

PATH = "/v1/mobile/terminal"
KEY = Path("/opt/astra/mobile-terminal.key")


class Operation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: UUID
    action: Literal[
        "home", "light", "command", "cameras", "camera_play", "camera_hls", "camera_listen",
        "downloads_status", "downloads_control", "downloads_options", "downloads_lookup", "downloads_add"
    ]
    arguments: dict


class LightChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    entity_id: str = Field(pattern=r"^light\.[a-z0-9_]{1,128}$")
    power: bool | None = Field(None, strict=True)
    brightness: int | None = Field(None, strict=True, ge=1, le=100)


class TextCommand(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    text: str = Field(min_length=1, max_length=2000)


def install(app, lighting, router, admin):
    replay = {}
    ai = asyncio.Lock()
    camera_slots = asyncio.Semaphore(4)

    @app.post(PATH, include_in_schema=False)
    async def mobile_terminal(request: Request):
        if request.client is None or request.client.host != SOURCE:
            return Response(status_code=403)
        if not re.fullmatch(r"[0-9]{1,5}", request.headers.get("content-length", "")):
            return Response(status_code=411)
        if int(request.headers["content-length"]) > 12288:
            return Response(status_code=413)
        try:
            cipher = Fernet(KEY.read_bytes().strip())
        except (OSError, ValueError):
            return Response(status_code=503)
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > 12288:
                return Response(status_code=413)
        try:
            message = Operation.model_validate_json(cipher.decrypt(bytes(body), ttl=30))
        except InvalidToken:
            return Response(status_code=401)
        except ValidationError:
            return Response(status_code=400)
        now = time.monotonic()
        while replay and next(iter(replay.values())) <= now - 65:
            del replay[next(iter(replay))]
        if message.id in replay:
            return Response(status_code=409)
        if len(replay) >= 1024:
            return Response(status_code=429)
        replay[message.id] = now

        def reply(value, status=200):
            payload = json.dumps({"id": str(message.id), "data": value}, separators=(",", ":")).encode()
            if len(payload) > 512 * 1024:
                return Response(status_code=503)
            return Response(cipher.encrypt(payload), status_code=status, media_type="application/octet-stream",
                            headers={"Cache-Control": "no-store"})

        try:
            if message.action == "home":
                if message.arguments:
                    return reply({"error": "invalid_request"}, 400)
                current = await lighting.dashboard()
                return reply(current.model_dump(mode="json"))
            if message.action in {"cameras", "camera_play", "camera_hls", "camera_listen"}:
                inventory, play, hls, listen_for = app.state.mobile_camera_relay
                if message.action == "cameras" and not message.arguments:
                    cameras = await inventory()
                    return reply({"cameras": [{key: row[key] for key in ("id", "name", "stream", "sound", "health")}
                                              for row in cameras]})
                if message.action == "camera_play" and set(message.arguments) == {"entity", "owner"}:
                    entity, owner = (message.arguments[key] for key in ("entity", "owner"))
                    if (isinstance(entity, str) and ENTITY.fullmatch(entity) and isinstance(owner, str)
                            and re.fullmatch(r"mobile-camera-[a-f0-9]{32}", owner)):
                        async with camera_slots:
                            opened = await play(request, owner, entity, trim_initial=False, safari=True)
                        if opened.status_code != 200:
                            return reply({"error": "camera_unavailable"}, opened.status_code)
                        path = json.loads(opened.body)["path"]
                        return reply({"path": path})
                if message.action == "camera_listen" and set(message.arguments) == {"entity", "owner", "arm", "core_session", "ack"}:
                    entity, owner, arm, core_session, ack = (
                        message.arguments[key] for key in ("entity", "owner", "arm", "core_session", "ack")
                    )
                    if (isinstance(entity, str) and ENTITY.fullmatch(entity)
                            and isinstance(owner, str) and re.fullmatch(r"mobile-camera-[a-f0-9]{32}", owner)
                            and isinstance(arm, str) and re.fullmatch(r"[0-9a-f]{32}", arm)
                            and isinstance(core_session, str) and (not core_session or re.fullmatch(r"[0-9a-f]{32}", core_session))
                            and isinstance(ack, str) and re.fullmatch(r"[0-9]{1,19}", ack)):
                        res = await listen_for(request, owner, entity, arm=arm, session=core_session, ack=ack)
                        if res.status_code != 200:
                            return reply({"error": "sentinel_unavailable"}, res.status_code)
                        return reply(json.loads(res.body))
                if message.action == "camera_hls" and set(message.arguments) == {"ticket", "resource"}:
                    ticket, resource = (message.arguments[key] for key in ("ticket", "resource"))
                    if (isinstance(ticket, str) and re.fullmatch(r"[A-Za-z0-9_-]{32}", ticket)
                            and isinstance(resource, str) and len(resource) <= 80
                            and (LOCAL_RESOURCE.fullmatch(resource) or RESOURCE.fullmatch(resource))):
                        if camera_slots.locked():
                            return reply({"error": "camera_busy"}, 503)
                        async with camera_slots:
                            media = await hls(request, ticket, resource)
                            if media.status_code != 200 or len(media.body) > 12 * 1024 * 1024:
                                return reply({"error": "camera_media_unavailable"}, 404 if media.status_code == 404 else 502)
                            encrypted = await asyncio.to_thread(cipher.encrypt, message.id.bytes + media.body)
                        return Response(encrypted, media_type="application/octet-stream", headers={"Cache-Control": "no-store"})
                return reply({"error": "invalid_request"}, 400)
            if message.action in {"downloads_status", "downloads_control", "downloads_options", "downloads_lookup", "downloads_add"}:
                downloads_api = getattr(app.state, "mobile_downloads", None)
                if not downloads_api:
                    return reply({"error": "downloads_unavailable"}, 503)
                get_status, control_torrent_action, get_arr_options, lookup_arr_media, add_arr_media = downloads_api
                if message.action == "downloads_status":
                    if message.arguments:
                        return reply({"error": "invalid_request"}, 400)
                    return reply(await get_status())
                if message.action == "downloads_control":
                    if set(message.arguments) != {"hash", "action"}:
                        return reply({"error": "invalid_request"}, 400)
                    torrent_hash = message.arguments.get("hash")
                    act = message.arguments.get("action")
                    if not isinstance(torrent_hash, str) or not HASH_RE.fullmatch(torrent_hash) or act not in TORRENT_ACTIONS:
                        return reply({"error": "invalid_request"}, 400)
                    code, payload = await control_torrent_action(torrent_hash, act)
                    return reply(payload, code)
                if message.action == "downloads_options":
                    if set(message.arguments) != {"service"}:
                        return reply({"error": "invalid_request"}, 400)
                    service = message.arguments.get("service")
                    if service not in ARR_SERVICES:
                        return reply({"error": "invalid_request"}, 400)
                    code, payload = await get_arr_options(service)
                    return reply(payload, code)
                if message.action == "downloads_lookup":
                    if set(message.arguments) != {"service", "query"}:
                        return reply({"error": "invalid_request"}, 400)
                    service = message.arguments.get("service")
                    query = message.arguments.get("query")
                    if service not in ARR_SERVICES or not isinstance(query, str) or not 1 <= len(query.strip()) <= 120:
                        return reply({"error": "invalid_request"}, 400)
                    code, payload = await lookup_arr_media(service, query)
                    return reply(payload, code)
                if message.action == "downloads_add":
                    service = message.arguments.get("service")
                    if service not in ARR_SERVICES:
                        return reply({"error": "invalid_request"}, 400)
                    body_dict = {k: v for k, v in message.arguments.items() if k != "service"}
                    req = AddMediaRequest.model_validate(body_dict)
                    code, payload = await add_arr_media(service, req)
                    return reply(payload, code)
            if message.action == "light":
                change = LightChange.model_validate(message.arguments)
                if (change.power is None) == (change.brightness is None):
                    return reply({"error": "select_one_light_action"}, 400)
                action = {"action": "brightness", "brightness": change.brightness} if change.brightness is not None else {
                    "action": "on" if change.power else "off"}
                result = await lighting.control("mobile-terminal", Control(
                    request_id=str(message.id), change=action, entities=[change.entity_id]))
                return reply(result.model_dump(mode="json"))
            turn = TextCommand.model_validate(message.arguments)
            if ai.locked():
                return reply({"error": "command_busy"}, 409)
            async with ai:
                _, profile = await asyncio.to_thread(admin.effective, "mobile-terminal")
                # This path bypasses the tool planner, device actions, cloud and shared chat history.
                async with asyncio.timeout(55):
                    answer = await router.answer({"mode": "LOCAL_ONLY", "cloud_allowed": False,
                                                  "verbosity": "Concise"}, [], turn.text, False,
                                                 personality=profile.model_copy(update={"profile": "family"}))
            return reply({"response": answer.text.strip()[:6000]})
        except ValidationError:
            return reply({"error": "invalid_request"}, 400)
        except HomeError as exc:
            return reply({"error": exc.code}, exc.status)
        except ProviderError as exc:
            return reply({"error": exc.code}, exc.status)
        except TimeoutError:
            return reply({"error": "command_timeout"}, 504)

    BRIDGE_PREFIXES = (
        "v1/media/plex",
        "v1/media/audio/",
        "v1/music/",
        "v1/relay/",
        "v1/observatory/",
    )
    bridge_registered = {"at": 0.0, "name": ""}

    def mobile_credentials(raw_key: bytes):
        tid = str(uuid5(NAMESPACE_DNS, "astra-mobile-terminal.local"))
        secret = hmac.new(raw_key, b"astra-mobile-terminal-secret-v1", hashlib.sha256).hexdigest()
        return tid, secret

    async def ensure_mobile_registered(client: httpx.AsyncClient, api_key: str, tid: str, secret: str, tname: str):
        now_m = time.monotonic()
        if bridge_registered["at"] and now_m - bridge_registered["at"] < 120 and bridge_registered["name"] == tname:
            return
        headers = {"X-Astra-Terminal-Secret": secret, "Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        try:
            r = await client.post("http://127.0.0.1:8765/v1/terminals",
                                  headers=headers,
                                  json={"id": tid, "name": tname, "profile": "Command"})
            if r.status_code in (200, 201, 409):
                bridge_registered["at"] = now_m
                bridge_registered["name"] = tname
        except httpx.HTTPError:
            pass

    @app.api_route("/v1/mobile/bridge/{subpath:path}", methods=["GET", "HEAD", "POST"], include_in_schema=False)
    async def mobile_bridge(request: Request, subpath: str):
        if request.client is None or request.client.host != SOURCE:
            return Response(status_code=403)
        clean = subpath.lstrip("/")
        if ".." in clean or not any(clean == p or clean.startswith(p) for p in BRIDGE_PREFIXES):
            return Response(status_code=404)
        token = request.headers.get("x-astra-mobile-bridge", "")
        if not token:
            return Response(status_code=401)
        try:
            raw_key = KEY.read_bytes().strip()
            cipher = Fernet(raw_key)
            meta = json.loads(cipher.decrypt(token.encode("ascii"), ttl=45))
            if unquote(str(meta.get("path", ""))) != unquote(clean):
                return Response(status_code=403)
        except (OSError, ValueError, InvalidToken):
            return Response(status_code=401)

        api_key = os.environ.get("ASTRA_API_KEY", "").strip()
        tid, secret = mobile_credentials(raw_key)
        tname = re.sub(r"[^A-Za-z0-9 _-]", "", str(meta.get("tname") or "VANGUARD")).strip()[:32] or "VANGUARD"
        headers = {
            "X-Astra-Terminal": tid,
            "X-Astra-Terminal-Secret": secret,
        }
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        for hdr in ("range", "content-type", "accept"):
            val = request.headers.get(hdr)
            if val:
                headers[hdr] = val

        target = f"http://127.0.0.1:8765/{clean}"
        if request.url.query:
            target = f"{target}?{request.url.query}"
        body = await request.body() if request.method == "POST" else None

        client = httpx.AsyncClient(timeout=httpx.Timeout(30.0, read=120.0))
        try:
            await ensure_mobile_registered(client, api_key, tid, secret, tname)
            req = client.build_request(request.method, target, headers=headers, content=body)
            upstream = await client.send(req, stream=True)
        except httpx.HTTPError:
            await client.aclose()
            return Response(status_code=502)

        resp_headers = {"Cache-Control": "private, no-store"}
        for hdr in ("content-type", "content-length", "content-range", "accept-ranges", "x-relay-sequence", "x-relay-talker"):
            val = upstream.headers.get(hdr)
            if val:
                resp_headers[hdr] = val

        async def body_iter():
            try:
                async for chunk in upstream.aiter_bytes(65536):
                    yield chunk
            finally:
                await upstream.aclose()
                await client.aclose()

        return StreamingResponse(body_iter(), status_code=upstream.status_code, headers=resp_headers)
