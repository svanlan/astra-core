"""ASTRA-KIDS Web (iPad 9.7" PWA) — LAN-only routes hosted directly on ASTRA Core."""
from __future__ import annotations

import asyncio
import base64
from datetime import datetime, timezone
import ipaddress
import json
from pathlib import Path
import re
import secrets
import time
from uuid import uuid4

import httpx
from fastapi import Request
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse

from .home.models import Change, Control
from .junior import DEFAULT_JUNIOR_PROFILE, _now_iso
from .plex import plex_client, plex_playable_part, plex_playback_config, plex_show_episodes

KIDS_WEB_DIR = Path(__file__).resolve().parent / "kids_web"

KIDS_WEB_ASSETS = {
    "index.html": "text/html; charset=utf-8",
    "manifest.webmanifest": "application/manifest+json; charset=utf-8",
    "kids.css": "text/css; charset=utf-8",
    "kids_core.js": "application/javascript; charset=utf-8",
    "retro.js": "application/javascript; charset=utf-8",
    "retro_web.js": "application/javascript; charset=utf-8",
    "jw_art.js": "application/javascript; charset=utf-8",
    "jw_engine.js": "application/javascript; charset=utf-8",
    "jw_font.js": "application/javascript; charset=utf-8",
    "jw_input.js": "application/javascript; charset=utf-8",
    "jw_levels.js": "application/javascript; charset=utf-8",
    "jw_save.js": "application/javascript; charset=utf-8",
    "jw_view.js": "application/javascript; charset=utf-8",
    "jw_web.js": "application/javascript; charset=utf-8",
    "jw_0.wav": "audio/wav",
    "jw_1.wav": "audio/wav",
    "jw_2.wav": "audio/wav",
    "jw_bounce.wav": "audio/wav",
    "jw_flag.wav": "audio/wav",
    "jw_gem.wav": "audio/wav",
    "jw_hurt.wav": "audio/wav",
    "jw_jump.wav": "audio/wav",
    "jw_win.wav": "audio/wav",
    "twin_arcade.js": "application/javascript; charset=utf-8",
    "arc_star.wav": "audio/wav",
    "arc_jump.wav": "audio/wav",
    "arc_boost.wav": "audio/wav",
    "arc_thump.wav": "audio/wav",
    "arc_rip.wav": "audio/wav",
    "arc_pop.wav": "audio/wav",
    "arc_win.wav": "audio/wav",
    "kids_games.js": "application/javascript; charset=utf-8",
    "kids_create.js": "application/javascript; charset=utf-8",
    "garage_drive.js": "application/javascript; charset=utf-8",
    "kids_hypercar3d.js": "application/javascript; charset=utf-8",
    "kids_build_extreme.js": "application/javascript; charset=utf-8",
    **{f"field{i}.jpg":"image/jpeg" for i in range(14)},
    **{f"field{i}.wav":"audio/wav" for i in range(1,9)},
    "field_guide.js":"application/javascript; charset=utf-8",
    "kids_explore.js": "application/javascript; charset=utf-8",
    "kids_universe.js": "application/javascript; charset=utf-8",
    "kids_lbd.js": "application/javascript; charset=utf-8",
    "kids_challenges.js": "application/javascript; charset=utf-8",
    "icon.svg": "image/svg+xml",
    "apple-touch-icon.png": "image/png",
    "kids_night_bg.jpg": "image/jpeg",
    "kids_bedtime_bg.jpg": "image/jpeg",
    "kids_garage_bg.jpg": "image/jpeg",
    "kids_launchpad_bg.jpg": "image/jpeg",
    "adventure.jpg": "image/jpeg",
    "kids_space_bg.jpg": "image/jpeg",
}


def _is_lan_client(request: Request) -> bool:
    host = request.client.host if request.client else ""
    if not host:
        return False
    try:
        ip = ipaddress.ip_address(host)
        return ip.is_loopback or ip.is_private or ip.is_link_local or (
            ip.version == 4 and ip in ipaddress.ip_network("100.64.0.0/10")
        )
    except ValueError:
        return host in ("localhost", "127.0.0.1", "::1")


def _build_jensen_light_groups(areas: list[dict], permitted_ids: list[str]) -> list[dict]:
    """Group Jensen's bedroom lights into CEILING (4 candle bulbs), LAMP, and STRIP."""
    jensen_lights = []
    perm_set = {str(x).lower() for x in (permitted_ids or []) if x}
    for area in (areas or []):
        aname = str(area.get("name") or area.get("id") or "").lower()
        in_jensen = "jensen" in aname
        for l in (area.get("lights") or []):
            eid = str(l.get("entity_id") or l.get("id") or "").lower()
            lname = str(l.get("name") or "").lower()
            if in_jensen or "jensen" in lname or "jensen" in eid or (perm_set and eid in perm_set):
                jensen_lights.append({
                    "id": str(l.get("entity_id") or l.get("id") or ""),
                    "name": str(l.get("name") or eid),
                    "on": bool(l.get("on") or str(l.get("state") or "").lower() == "on"),
                    "brightness": int(l.get("brightness") or (100 if l.get("on") else 0)),
                })

    ceiling_ids, lamp_ids, strip_ids = [], [], []
    ceiling_on, lamp_on, strip_on = False, False, False
    for l in jensen_lights:
        text = (l["name"] + " " + l["id"]).lower()
        if "strip" in text or "led" in text or "accent" in text:
            strip_ids.append(l["id"])
            strip_on = strip_on or l["on"]
        elif "lamp" in text or "night" in text or "bedside" in text:
            lamp_ids.append(l["id"])
            lamp_on = lamp_on or l["on"]
        else:
            ceiling_ids.append(l["id"])
            ceiling_on = ceiling_on or l["on"]

    return [
        {"key": "ceiling", "label": "CEILING", "icon": "💡", "ids": ceiling_ids, "on": ceiling_on, "count": len(ceiling_ids)},
        {"key": "lamp", "label": "LAMP", "icon": "🛋️", "ids": lamp_ids, "on": lamp_on, "count": len(lamp_ids)},
        {"key": "strip", "label": "STRIP", "icon": "🌈", "ids": strip_ids, "on": strip_on, "count": len(strip_ids)},
    ]


def install_kids_web_routes(app, store, router, terminals: dict, lighting, ApiError):
    junior = getattr(app.state, "junior", None)
    if junior is None:
        return

    asset_version = str(int(time.time()))
    plex_tickets: dict[str, tuple[float, str, str, str]] = {}

    def require_lan(request: Request):
        if not _is_lan_client(request):
            raise ApiError(404, "unavailable", "ASTRA-KIDS Web is only available on the home network.")

    async def _get_lights_groups(profile: dict) -> list[dict]:
        if lighting is None:
            return _build_jensen_light_groups([], profile.get("permitted_devices") or [])
        try:
            dash = await lighting.dashboard()
            areas = dash.get("areas") if isinstance(dash, dict) else []
            return _build_jensen_light_groups(areas or [], profile.get("permitted_devices") or [])
        except Exception:
            return _build_jensen_light_groups([], profile.get("permitted_devices") or [])

    async def _full_kids_state() -> dict:
        payload = junior.terminal_payload("IPAD-KIDS", terminal_name="IPAD")
        resolver = getattr(app.state, "junior_resolve_plex", None)
        if callable(resolver):
            try:
                payload["approved_plex"] = await resolver(False)
            except Exception:
                pass
        payload["lights"] = await _get_lights_groups(payload.get("profile") or {})
        return payload

    @app.get("/kids", include_in_schema=False)
    @app.get("/kids/", include_in_schema=False)
    @app.get("/kids/{asset}", include_in_schema=False)
    async def kids_web_static(request: Request, asset: str = "index.html"):
        require_lan(request)
        if asset not in KIDS_WEB_ASSETS:
            return Response(status_code=404)
        fpath = KIDS_WEB_DIR / asset
        if not fpath.is_file():
            return Response(status_code=404)
        if asset == "index.html":
            html = fpath.read_text(encoding="utf-8")
            html = html.replace(".css\"", f".css?v={asset_version}\"").replace(".js\"", f".js?v={asset_version}\"")
            return Response(html, media_type="text/html; charset=utf-8", headers={"Cache-Control": "no-store"})
        cache = "public, max-age=3600" if fpath.suffix in (".jpg", ".png", ".svg") else "no-store"
        return FileResponse(fpath, media_type=KIDS_WEB_ASSETS[asset], headers={"Cache-Control": cache})

    @app.get("/kids-api/state", include_in_schema=False)
    async def kids_web_state(request: Request, force: int = 0):
        require_lan(request)
        payload = junior.terminal_payload("IPAD-KIDS", terminal_name="IPAD")
        resolver = getattr(app.state, "junior_resolve_plex", None)
        if callable(resolver):
            try:
                payload["approved_plex"] = await resolver(bool(force))
            except Exception:
                pass
        payload["lights"] = await _get_lights_groups(payload.get("profile") or {})
        return JSONResponse(payload, headers={"Cache-Control": "no-store"})

    @app.post("/kids-api/routines/toggle", include_in_schema=False)
    async def kids_web_toggle_routine(request: Request):
        require_lan(request)
        body = await request.json()
        rid = str(body.get("id") or "").strip()
        junior.toggle_routine(rid)
        return JSONResponse(await _full_kids_state(), headers={"Cache-Control": "no-store"})

    @app.post("/kids-api/artwork", include_in_schema=False)
    async def kids_web_save_artwork(request: Request):
        require_lan(request)
        body = await request.json()
        title = str(body.get("title") or "My Drawing").strip()[:100]
        raw_b64 = str(body.get("png_base64") or "")
        if "," in raw_b64:
            raw_b64 = raw_b64.split(",", 1)[1]
        try:
            png_bytes = base64.b64decode(raw_b64) if raw_b64 else b""
        except Exception:
            raise ApiError(422, "invalid_artwork", "Invalid artwork PNG data.") from None
        if not png_bytes or len(png_bytes) > 6 * 1024 * 1024:
            raise ApiError(413, "artwork_too_large", "Drawing must be under 6 MB.")
        art = await asyncio.to_thread(junior.save_artwork, title, png_bytes, "IPAD-KIDS")
        state = await _full_kids_state()
        return JSONResponse({"ok": True, "artwork": art, "state": state}, headers={"Cache-Control": "no-store"})

    @app.post("/kids-api/artwork/magic", include_in_schema=False)
    async def kids_web_magic_artwork(request: Request):
        require_lan(request)
        from .junior_magic_art import bring_drawing_to_life
        body = await request.json()
        title = str(body.get("title") or "My Drawing").strip()[:90] or "My Drawing"
        style = str(body.get("style") or "pixar").strip().lower()
        raw_b64 = str(body.get("png_base64") or "")
        if "," in raw_b64:
            raw_b64 = raw_b64.split(",", 1)[1]
        try:
            png_bytes = base64.b64decode(raw_b64) if raw_b64 else b""
        except Exception:
            raise ApiError(422, "invalid_artwork", "Invalid drawing image data.") from None
        if not png_bytes or len(png_bytes) > 6 * 1024 * 1024:
            raise ApiError(413, "artwork_too_large", "Drawing must be under 6 MB.")
        vault = getattr(app.state, "vault", None)
        try:
            magic_bytes, _mime = await bring_drawing_to_life(png_bytes, style=style, title=title, vault=vault)
        except ValueError as exc:
            raise ApiError(422, "magic_art_config", str(exc)) from None
        except Exception as exc:
            raise ApiError(502, "magic_art_failed", str(exc)) from None
        orig_art = await asyncio.to_thread(junior.save_artwork, title, png_bytes, "IPAD-KIDS")
        magic_art = await asyncio.to_thread(junior.save_artwork, f"✨ {title} (Magic!)", magic_bytes, "IPAD-KIDS")
        state = await _full_kids_state()
        return JSONResponse({"ok": True, "original": orig_art, "magic": magic_art, "state": state}, headers={"Cache-Control": "no-store"})

    @app.post("/kids-api/lights/toggle", include_in_schema=False)
    async def kids_web_toggle_light(request: Request):
        require_lan(request)
        if lighting is None:
            raise ApiError(503, "ha_unavailable", "Home lighting is currently offline.")
        body = await request.json()
        group_key = str(body.get("group") or "").strip().lower()
        action = str(body.get("action") or "on").strip().lower()
        if action not in ("on", "off"):
            raise ApiError(422, "invalid_action", "Action must be 'on' or 'off'.")
        prof = junior.get_profile(include_pin=False)
        groups = await _get_lights_groups(prof)
        target = next((g for g in groups if g["key"] == group_key), None)
        if not target or not target["ids"]:
            raise ApiError(404, "no_lights", "No permitted bedroom lights found for that group.")
        try:
            await lighting.control("kids-web", Control(entities=target["ids"], change=Change(action=action)))
        except Exception as exc:
            raise ApiError(502, "light_error", f"Could not update bedroom light: {exc}") from None
        updated = await _get_lights_groups(prof)
        return JSONResponse({"ok": True, "lights": updated}, headers={"Cache-Control": "no-store"})

    @app.get("/kids-api/plex/episodes/{show_id}", include_in_schema=False)
    async def kids_web_plex_episodes(request: Request, show_id: str):
        require_lan(request)
        if not re.fullmatch(r"[0-9]{1,12}", show_id):
            raise ApiError(422, "invalid_show", "Invalid Plex show id.")
        res = await plex_show_episodes(show_id)
        return JSONResponse(res, headers={"Cache-Control": "no-store"})

    @app.post("/kids-api/plex/play/{media_id}", include_in_schema=False)
    async def kids_web_plex_play(request: Request, media_id: str):
        require_lan(request)
        if not re.fullmatch(r"[0-9]{1,12}", media_id):
            raise ApiError(422, "invalid_media", "Invalid Plex media id.")
        try:
            async with asyncio.timeout(10):
                part = await plex_playable_part(media_id)
        except Exception:
            raise ApiError(502, "plex_error", "Plex could not prepare this title.") from None
        if not part:
            raise ApiError(404, "not_playable", "This title has no supported video file.")
        now = time.monotonic()
        for k, v in list(plex_tickets.items()):
            if v[0] <= now:
                plex_tickets.pop(k, None)
        ticket = secrets.token_urlsafe(24)
        client_host = request.client.host if request.client else ""
        plex_tickets[ticket] = (now + 4 * 3600, client_host, part, media_id)
        return JSONResponse({"stream_url": f"/kids-api/plex/stream/{ticket}"}, headers={"Cache-Control": "no-store"})

    @app.api_route("/kids-api/plex/stream/{ticket}", methods=["GET", "HEAD"], include_in_schema=False)
    async def kids_web_plex_stream(request: Request, ticket: str):
        require_lan(request)
        session = plex_tickets.get(ticket)
        client_host = request.client.host if request.client else ""
        if not session or session[0] <= time.monotonic() or (session[1] and session[1] != client_host):
            return Response(status_code=404)
        part = session[2]
        req_headers = {"Accept": "*/*", "Accept-Encoding": "identity"}
        if byte_range := request.headers.get("range"):
            if re.fullmatch(r"bytes=(?:[0-9]{1,19}-[0-9]{0,19}|-[0-9]{1,19})", byte_range):
                req_headers["Range"] = byte_range

        try:
            origin, token = plex_playback_config()
        except Exception:
            return Response(status_code=503)

        if request.method == "HEAD":
            try:
                async with plex_client(origin, token) as cli:
                    r = await cli.head(part, headers=req_headers)
                out_h = {"Accept-Ranges": "bytes", "Cache-Control": "private, no-store"}
                for h in ("content-length", "content-range"):
                    if r.headers.get(h):
                        out_h[h.title()] = r.headers[h]
                ct = r.headers.get("content-type") or "video/mp4"
                return Response(status_code=r.status_code if r.status_code in (200, 206) else 200, media_type=ct, headers=out_h)
            except Exception:
                return Response(status_code=502)

        cli = plex_client(origin, token)
        try:
            cm = cli.stream("GET", part, headers=req_headers)
            up = await cm.__aenter__()
        except Exception:
            await cli.aclose()
            return Response(status_code=502)

        out_h = {"Accept-Ranges": "bytes", "Cache-Control": "private, no-store"}
        for h in ("content-length", "content-range"):
            if up.headers.get(h):
                out_h[h.title()] = up.headers[h]
        ct = up.headers.get("content-type") or "video/mp4"
        code = up.status_code if up.status_code in (200, 206) else 200

        async def _chunks():
            try:
                async for c in up.aiter_bytes(chunk_size=65536):
                    yield c
            finally:
                try:
                    await cm.__aexit__(None, None, None)
                finally:
                    await cli.aclose()

        return StreamingResponse(_chunks(), status_code=code, media_type=ct, headers=out_h)

    @app.post("/kids-api/chat", include_in_schema=False)
    async def kids_web_chat(request: Request):
        require_lan(request)
        body = await request.json()
        text = str(body.get("text") or "").strip()[:500]
        if not text:
            raise ApiError(422, "empty_message", "Ask ASTRA a question first!")
        # 1. Check JUNIOR story/song playback command first
        vh = getattr(app.state, "junior_voice_handler", None)
        if callable(vh):
            handled = vh(text, "IPAD-KIDS", caller_profile="family")
            if handled and handled.get("handled"):
                return JSONResponse(handled, headers={"Cache-Control": "no-store"})
        # 2. Answer using JUNIOR kid-safe local AI personality (strictly isolated from adult mode!)
        prof = junior.get_profile(include_pin=False)
        child = str(prof.get("child_name") or "Jensen")
        sys_inst = str(prof.get("personality_instructions") or DEFAULT_JUNIOR_PROFILE["personality_instructions"])
        sys_inst += f" You are speaking with {child} on ASTRA-KIDS. Keep replies joyful, curious, short (2-3 sentences), and 100% kid-safe."
        try:
            _, current = await asyncio.to_thread(store.settings)
            kids_p = current.model_copy(update={"profile": "family", "family_instructions": sys_inst})
            prefs = {"mode": "LOCAL_ONLY", "cloud_allowed": False, "verbosity": "concise"}
            ans = await router.answer(prefs, [], text, False, spoken=True, personality=kids_p)
            reply_text = str(getattr(ans, "text", "") or "").strip() or f"Hi {child}! Let's explore something fun together!"
        except Exception:
            reply_text = f"Hi {child}! I'm right here with you. Try asking me about space, dinosaurs, or supercars!"
        return JSONResponse({"handled": False, "response": reply_text}, headers={"Cache-Control": "no-store"})

    @app.post("/kids-api/talk-to-dad", include_in_schema=False)
    async def kids_web_talk_to_dad(request: Request):
        require_lan(request)
        body = await request.json()
        msg = str(body.get("message") or "").strip()[:240]
        from .junior_messages import _decode_audio_b64, dispatch_kid_message
        msg_store = getattr(app.state, "junior_messages", None)
        audio_bytes = _decode_audio_b64(body.get("audio_b64"))
        if msg_store is not None:
            res = dispatch_kid_message(
                msg_store, junior, terminals,
                text=msg,
                audio_bytes=audio_bytes,
                audio_mime=str(body.get("audio_mime") or "audio/wav"),
                duration_ms=int(body.get("duration_ms") or 0),
                source_label="iPad",
            )
            return JSONResponse(res, headers={"Cache-Control": "no-store"})
        raise ApiError(503, "messaging_unavailable", "Kids messaging store is unavailable.")

    @app.post("/kids-api/verify-pin", include_in_schema=False)
    async def kids_web_verify_pin(request: Request):
        require_lan(request)
        body = await request.json()
        ok = junior.verify_pin(str(body.get("pin") or ""))
        return JSONResponse({"ok": ok}, headers={"Cache-Control": "no-store"})

    @app.get("/kids-api/tts", include_in_schema=False)
    async def kids_web_tts(request: Request, text: str = ""):
        require_lan(request)
        fn = getattr(app.state, "kids_tts", None)
        if fn is None:
            raise ApiError(503, "tts_unavailable", "Voice synthesis is unavailable.")
        return await fn(text)

    @app.get("/kids-api/nasa", include_in_schema=False)
    async def kids_web_nasa(request: Request):
        require_lan(request)
        obs = getattr(app.state, "observatory", None)
        items = []
        if obs and hasattr(obs, "cached"):
            try:
                data = obs.cached()
                items = (data.get("items") or [])[:8] if isinstance(data, dict) else []
            except Exception:
                items = []
        return JSONResponse({"items": items}, headers={"Cache-Control": "private, max-age=300"})
