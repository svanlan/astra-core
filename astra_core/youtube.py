"""Authenticated YouTube search, feed, thumbnail proxy, and native video stream bridge via yt-dlp."""
import asyncio
import hashlib
import logging
import os
import re
import secrets
import tempfile
import time

import httpx
from fastapi import Request
from fastapi.responses import JSONResponse, Response, StreamingResponse
from pydantic import BaseModel, Field

LOG = logging.getLogger("astra_core.youtube")


class YouTubePlayRequest(BaseModel):
    video_id: str = Field(min_length=6, max_length=32)
    title: str = Field(default="", max_length=200)
    channel: str = Field(default="", max_length=200)


def _format_video_item(entry: dict, register_art) -> dict | None:
    if not isinstance(entry, dict):
        return None
    vid = str(entry.get("id") or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", vid):
        url = str(entry.get("url") or entry.get("webpage_url") or "")
        m = re.search(r"(?:v=|/shorts/|youtu\.be/)([A-Za-z0-9_-]{11})", url)
        vid = m.group(1) if m else ""
    if not vid:
        return None
    title = str(entry.get("title") or "YouTube Video")[:200]
    channel = str(entry.get("channel") or entry.get("uploader") or "")[:140]
    duration = int(entry.get("duration") or 0)
    thumb = ""
    thumbs = entry.get("thumbnails")
    if isinstance(thumbs, list) and thumbs:
        for t in reversed(thumbs):
            if isinstance(t, dict) and str(t.get("url", "")).startswith("http"):
                thumb = str(t["url"])
                break
    if not thumb:
        thumb = f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
    return {
        "id": vid,
        "title": title,
        "channel": channel,
        "duration": duration,
        "artwork_key": register_art(thumb),
        "source": "youtube",
    }


def _yt_cookie_content(vault) -> str:
    if vault:
        try:
            cred = vault.resolve("youtube")
            if cred:
                for key in ("cookies", "token", "secret", "value"):
                    val = str(cred.get(key) or "").strip()
                    if val and ("youtube.com" in val or "\t" in val):
                        return val
        except Exception:
            pass
    for path in ("/etc/astra/youtube-cookies.txt", os.path.expanduser("~/.config/astra/youtube-cookies.txt")):
        try:
            if os.path.isfile(path):
                with open(path, "r", encoding="utf-8") as fh:
                    return fh.read()
        except OSError:
            pass
    return ""


def _yt_extract_list(target: str, limit: int = 24, cookie_text: str = ""):
    import yt_dlp

    cookie_path = None
    try:
        opts = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": "in_playlist",
            "playlistend": limit,
            "ignoreerrors": True,
        }
        if cookie_text:
            fd, cookie_path = tempfile.mkstemp(prefix="astra_yt_", suffix=".txt")
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(cookie_text)
            opts["cookiefile"] = cookie_path
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(target, download=False)
        if not isinstance(info, dict):
            return []
        entries = info.get("entries")
        if isinstance(entries, list):
            return entries
        return [info] if info.get("id") else []
    finally:
        if cookie_path and os.path.exists(cookie_path):
            try:
                os.unlink(cookie_path)
            except OSError:
                pass


def _yt_extract_stream(video_id: str, cookie_text: str = ""):
    import yt_dlp

    cookie_path = None
    try:
        opts = {
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "format": "best[ext=mp4][vcodec!=none][acodec!=none][height<=1080]/best[vcodec!=none][acodec!=none][height<=1080]/best[ext=mp4]/best",
            "extractor_args": {"youtube": {"player_client": ["android", "web"]}},
        }
        if cookie_text:
            fd, cookie_path = tempfile.mkstemp(prefix="astra_yt_", suffix=".txt")
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(cookie_text)
            opts["cookiefile"] = cookie_path
        url = f"https://www.youtube.com/watch?v={video_id}"
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
        if not isinstance(info, dict):
            raise ValueError("No video info returned by yt-dlp")
        stream_url = info.get("url")
        ext = str(info.get("ext") or "mp4").lower()
        headers = {str(k): str(v) for k, v in (info.get("http_headers") or {}).items()}
        if not stream_url:
            for fmt in reversed(info.get("formats") or []):
                if fmt.get("vcodec") not in (None, "none") and fmt.get("acodec") not in (None, "none") and fmt.get("url"):
                    stream_url = fmt["url"]
                    ext = str(fmt.get("ext") or "mp4").lower()
                    headers = {str(k): str(v) for k, v in (fmt.get("http_headers") or headers).items()}
                    break
        if not stream_url:
            raise ValueError("No playable progressive video stream found")
        mime_map = {"mp4": "video/mp4", "webm": "video/webm", "m4v": "video/mp4"}
        return (
            stream_url,
            headers,
            mime_map.get(ext, "video/mp4"),
            str(info.get("title") or "")[:200],
            str(info.get("channel") or info.get("uploader") or "")[:140],
            int(info.get("duration") or 0),
        )
    finally:
        if cookie_path and os.path.exists(cookie_path):
            try:
                os.unlink(cookie_path)
            except OSError:
                pass


def install_youtube_routes(app, identity, vault=None):
    tickets = {}
    stream_cache = {}
    stream_locks = {}
    art_registry = {}
    art_cache = {}

    def _register_art(img_url: str) -> str:
        cleaned = (img_url or "").strip()
        if not (cleaned.startswith("http://") or cleaned.startswith("https://")):
            return ""
        key = hashlib.sha256(cleaned.encode("utf-8")).hexdigest()
        if len(art_registry) >= 2048 and key not in art_registry:
            del art_registry[next(iter(art_registry))]
        art_registry[key] = cleaned
        return key

    def _issue_ticket(now, terminal, host, video_id):
        for k in [k for k, v in tickets.items() if v[0] <= now]:
            del tickets[k]
        if len(tickets) >= 256:
            return None
        ticket = secrets.token_urlsafe(24)
        tickets[ticket] = (now + 4 * 3600, terminal, host, video_id)
        return ticket

    async def _get_video_stream(video_id: str, force: bool = False):
        now = time.monotonic()
        cached = None if force else stream_cache.get(video_id)
        if cached and cached[6] > now:
            return cached[:6]
        lock = stream_locks.setdefault(video_id, asyncio.Lock())
        async with lock:
            now = time.monotonic()
            cached = None if force else stream_cache.get(video_id)
            if cached and cached[6] > now:
                return cached[:6]
            cookie_text = await asyncio.to_thread(_yt_cookie_content, vault)
            result = await asyncio.to_thread(_yt_extract_stream, video_id, cookie_text)
            if len(stream_cache) >= 64:
                oldest = min(stream_cache, key=lambda k: stream_cache[k][6])
                del stream_cache[oldest]
            stream_cache[video_id] = (*result, now + 1800)
            return result

    @app.get("/v1/youtube/art/{key}")
    async def youtube_art(request: Request, key: str):
        await identity(request)
        if not re.fullmatch(r"[a-f0-9]{64}", key):
            return Response(status_code=404)
        now = time.monotonic()
        cached = art_cache.get(key)
        if cached and cached[2] > now:
            return Response(content=cached[0], media_type=cached[1], headers={"Cache-Control": "private, max-age=86400"})
        img_url = art_registry.get(key)
        if not img_url:
            return Response(status_code=404)
        try:
            async with httpx.AsyncClient(timeout=10, follow_redirects=True, trust_env=False) as client:
                r = await client.get(img_url, headers={"User-Agent": "ASTRA-Core/1.0"})
            if r.status_code >= 400 or not r.content or len(r.content) > 6 * 1024 * 1024:
                return Response(status_code=404)
            ct = r.headers.get("content-type", "image/jpeg").split(";", 1)[0].strip().lower()
            if not ct.startswith("image/"):
                ct = "image/jpeg"
            if len(art_cache) >= 256:
                del art_cache[min(art_cache, key=lambda k: art_cache[k][2])]
            art_cache[key] = (r.content, ct, now + 1800)
            return Response(content=r.content, media_type=ct, headers={"Cache-Control": "private, max-age=86400"})
        except httpx.HTTPError:
            return Response(status_code=404)

    @app.get("/v1/youtube/search")
    async def youtube_search(request: Request, q: str = ""):
        await identity(request)
        term = q.strip()
        if not term or len(term) > 120:
            return JSONResponse({"status": "connected", "items": []})
        try:
            cookie_text = await asyncio.to_thread(_yt_cookie_content, vault)
            raw = await asyncio.to_thread(_yt_extract_list, f"ytsearch24:{term}", 24, cookie_text)
            items = [item for entry in raw if (item := _format_video_item(entry, _register_art)) is not None]
            return JSONResponse({"status": "connected", "items": items}, headers={"Cache-Control": "no-store"})
        except Exception as exc:
            LOG.warning("YouTube search failed: %s", exc)
            return JSONResponse({"status": "unavailable", "message": "YouTube search failed.", "items": []})

    @app.get("/v1/youtube/feed")
    async def youtube_feed(request: Request, kind: str = "trending"):
        await identity(request)
        cookie_text = await asyncio.to_thread(_yt_cookie_content, vault)
        auth_feeds = {
            "subscriptions": ":ytsubs",
            "watch_later": ":ytwatchlater",
            "liked": ":ytliked",
            "home": ":ytrec",
        }
        if kind in auth_feeds and not cookie_text:
            return JSONResponse({
                "status": "needs_login",
                "message": "Add YouTube cookies in NEXUS Vault (service: youtube) to load your personal feeds, or use Search / Trending.",
                "items": [],
            }, headers={"Cache-Control": "no-store"})
        target = auth_feeds.get(kind, "https://www.youtube.com/feed/trending")
        try:
            raw = await asyncio.to_thread(_yt_extract_list, target, 24, cookie_text)
            items = [item for entry in raw if (item := _format_video_item(entry, _register_art)) is not None]
            return JSONResponse({"status": "connected", "kind": kind, "signed_in": bool(cookie_text), "items": items},
                                headers={"Cache-Control": "no-store"})
        except Exception as exc:
            LOG.warning("YouTube feed %s failed: %s", kind, exc)
            return JSONResponse({"status": "unavailable", "message": "Could not load YouTube feed.", "items": []})

    @app.post("/v1/youtube/play")
    async def youtube_play(request: Request, body: YouTubePlayRequest):
        terminal = await identity(request)
        vid = body.video_id.strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]{11}", vid):
            return JSONResponse({"ok": False, "message": "Invalid YouTube video ID."}, status_code=400)
        try:
            _, _, _, real_title, real_channel, duration = await _get_video_stream(vid)
        except Exception as exc:
            LOG.warning("YouTube stream extraction failed for %s: %s", vid, exc)
            return JSONResponse({"ok": False, "message": "Could not prepare YouTube video stream."}, status_code=502)
        now = time.monotonic()
        client_host = getattr(request.client, "host", "")
        ticket = _issue_ticket(now, terminal, client_host, vid)
        if not ticket:
            return JSONResponse({"ok": False, "message": "Too many active streams."}, status_code=503)
        return JSONResponse({
            "ok": True,
            "video_id": vid,
            "path": f"/v1/youtube/stream/{ticket}",
            "title": body.title or real_title or "YouTube Video",
            "channel": body.channel or real_channel,
            "duration": duration,
        }, headers={"Cache-Control": "no-store"})

    @app.api_route("/v1/youtube/stream/{ticket}", methods=["GET", "HEAD"])
    async def youtube_stream(request: Request, ticket: str):
        session = tickets.get(ticket)
        client_host = getattr(request.client, "host", "")
        if not session or session[0] <= time.monotonic() or session[2] != client_host:
            return Response(status_code=404)
        vid = session[3]
        byte_range = request.headers.get("range")
        if byte_range and not re.fullmatch(r"bytes=(?:[0-9]{1,19}-[0-9]{0,19}|-[0-9]{1,19})", byte_range):
            return Response(status_code=416)
        try:
            target_url, yt_headers, default_mime, _, _, _ = await _get_video_stream(vid)
        except Exception:
            return Response(status_code=502)
        headers = {**yt_headers, "Accept": "*/*", "Accept-Encoding": "identity"}
        if byte_range:
            headers["Range"] = byte_range

        client = httpx.AsyncClient(timeout=20, follow_redirects=True, trust_env=False)
        try:
            method = request.method
            upstream = await client.send(client.build_request(method, target_url, headers=headers), stream=True)
            if upstream.status_code == 403:
                await upstream.aclose()
                target_url, yt_headers, default_mime, _, _, _ = await _get_video_stream(vid, force=True)
                headers = {**yt_headers, "Accept": "*/*", "Accept-Encoding": "identity"}
                if byte_range:
                    headers["Range"] = byte_range
                upstream = await client.send(client.build_request(method, target_url, headers=headers), stream=True)
            if method == "HEAD" and upstream.status_code == 405:
                await upstream.aclose()
                upstream = await client.send(client.build_request("GET", target_url, headers=headers), stream=True)
            if upstream.status_code >= 400:
                await upstream.aclose()
                await client.aclose()
                return Response(status_code=502)

            response_headers = {
                key: upstream.headers[key]
                for key in ("content-length", "content-range", "accept-ranges")
                if key in upstream.headers
            }
            response_headers["Cache-Control"] = "private, no-store"
            response_headers["X-Content-Type-Options"] = "nosniff"
            mime = upstream.headers.get("content-type", default_mime).split(";", 1)[0].strip() or default_mime

            if method == "HEAD" or upstream.status_code == 416:
                await upstream.aclose()
                await client.aclose()
                if method != "HEAD":
                    response_headers.pop("content-length", None)
                return Response(status_code=upstream.status_code, headers=response_headers, media_type=mime)

            async def chunks():
                try:
                    async for chunk in upstream.aiter_raw(chunk_size=65536):
                        yield chunk
                finally:
                    await upstream.aclose()
                    await client.aclose()

            return StreamingResponse(chunks(), status_code=upstream.status_code, media_type=mime, headers=response_headers)
        except httpx.HTTPError:
            await client.aclose()
            return Response(status_code=502)
