"""Authorized public media discovery; YouTube is embedded, never stream-extracted."""
import asyncio
import html
import json
import os
import re
import secrets
import time
from typing import Literal
from urllib.parse import urljoin, urlsplit, urlencode

import httpx
from fastapi import Request
from pydantic import BaseModel, Field
from fastapi.responses import JSONResponse, Response, StreamingResponse

from .observatory import atomic, stamp, text
from .cinema_discovery import Criteria, candidates
from .plex import browse_plex, continue_watching, discover_plex, plex_artwork, plex_client, plex_details, plex_playback_context, plex_playable_part, plex_playback_config, plex_show_episodes, search_plex

NASA_ISS = "https://eol.jsc.nasa.gov/ESRS/HDEV/"
JOVE = "https://radiojove.gsfc.nasa.gov/"
JOVE_LIBRARY = JOVE + "library/multimedia/"
MBO = "https://rag.mbo.org.au/jove/"
AJ4CO = "https://www.aj4co.org/Live.html"
RECORDINGS = {
    "jove-jupiter-samples": dict(title="Jupiter radio emission samples", file="ufsamples.mp3",
        description="Recorded Jovian radio-emission examples, courtesy University of Florida Astronomy. Not a live receiver.",
        time_label="Recorded examples; observation times not supplied", image="jupiter.php"),
    "jove-solar-2000": dict(title="Solar Type III radio burst / Windward Community College",
        file="wcc0921002304utsolarburst.mp3", image="wcc_typeiii_21sep2000.png",
        description="Authentic 20.1 MHz receiver recording from Windward Community College, 21 September 2000.",
        time_label="Recorded 21 September 2000; not live"),
}


def enabled(name, default=True):
    return os.environ.get(name, "1" if default else "0").lower() in {"1", "true", "yes"}


def embed_allowed(url):
    try:
        p = urlsplit(url)
        return (p.scheme == "https" and p.hostname == "www.youtube.com" and p.port is None
                and not p.username and not p.password and not p.fragment and
                ((re.fullmatch(r"/embed/[A-Za-z0-9_-]{11}", p.path) is not None and not p.query) or
                 (p.path == "/embed/live_stream" and re.fullmatch(r"channel=UC[A-Za-z0-9_-]{22}", p.query) is not None)))
    except (ValueError, TypeError):
        return False


def receiver_allowed(url):
    try:
        p = urlsplit(url)
        return (not p.username and not p.password and not p.fragment and
                ((p.scheme == "http" and p.hostname == "raps.mbo.org.au" and p.port == 8000 and p.path == "/jove.ogg") or
                 (p.scheme == "http" and p.hostname == "aj4co.org" and p.port == 88 and
                  re.fullmatch(r"/[A-Za-z0-9_.-]+\.(m3u|mp3|ogg|wav)", p.path) is not None)))
    except (ValueError, TypeError):
        return False


class MediaSources:
    def __init__(self, observatory):
        self.obs = observatory
        self.lock = asyncio.Lock()
        self.audio_locks = {key: asyncio.Lock() for key in RECORDINGS}
        self.cache = self.obs.cache / "media-sources.json"
        self.last_attempt = 0.0
        self.memory = None

    @staticmethod
    def source(id, title, engine, classification, description, url):
        return dict(id=id, title=title, source_name=title, engine=engine, classification=classification,
                    description=description, provider_url=url, credits=title, thumbnail="", available=False,
                    status="Not verified", checked_at=stamp(), time_label="Observation time not supplied", frames=[])

    async def embedded(self, id, title, page, classification):
        item = self.source(id, title, "youtube", classification,
            "Official embedded player. Broadcast availability is confirmed by the player, not by this catalog. "
            "Night passes, signal loss and provider holding screens are possible.", page)
        try:
            body, _ = await self.obs.fetch(page)
            urls = re.findall(r'<iframe[^>]+src=[\"\']([^\"\']+)', body.decode(), re.I)
            url = next((html.unescape(u) for u in urls if embed_allowed(html.unescape(u))), None)
            if not url:
                raise ValueError("Published embed unavailable")
            if id == "jove-spectrograph":
                preview = re.search(r'<img[^>]+src=[\"\']([^\"\']*RSS_chart_sample\.png)', body.decode(), re.I)
                if preview:
                    item["thumbnail"] = self.obs.media_key(urljoin(page, preview.group(1)))
                    item["description"] += " Thumbnail: the provider's reference spectrogram, not a live frame."
            item.update(available=True, embed_url=url, status="Published embed discovered / tap Play to verify broadcast",
                        checked_at=stamp(), time_label="Live source / acquisition timestamps are supplied by the broadcast")
            if re.fullmatch(r"/embed/[A-Za-z0-9_-]{11}", urlsplit(url).path):
                video = urlsplit(url).path.rsplit("/", 1)[-1]
                try:
                    metadata, _ = await self.obs.fetch("https://www.youtube.com/oembed?" + urlencode(
                        dict(url="https://www.youtube.com/watch?v=" + video, format="json")))
                    thumbnail = json.loads(metadata).get("thumbnail_url", "")
                    if thumbnail:
                        item["thumbnail"] = self.obs.media_key(thumbnail)
                except (httpx.HTTPError, ValueError, KeyError, OSError, TimeoutError):
                    pass
        except (httpx.HTTPError, ValueError, OSError, TimeoutError):
            item["status"] = "Provider page or authorized embed unavailable. Retry discovery."
        return item

    async def receiver_probe(self, url, playlist=False):
        if not receiver_allowed(url):
            raise ValueError("Receiver URL not authorized")
        # These are the exact publicly published receiver endpoints; no Core headers/cookies.
        async with asyncio.timeout(10):
            async with self.obs.client.stream("GET", url, timeout=5, follow_redirects=False) as response:
                response.raise_for_status()
                data = bytearray()
                async for chunk in response.aiter_bytes():
                    data.extend(chunk[:16384 - len(data)])
                    if len(data) >= (8192 if playlist else 2048):
                        break
                if playlist:
                    return bytes(data)
                if not (data.startswith(b"OggS") or data.startswith(b"ID3") or data[:1] == b"\xff"):
                    raise ValueError("Receiver did not return audio")
                return url

    async def receiver(self, id, title, page):
        item = self.source(id, title, "radio", "LIVE DATA",
            "Public radio-astronomy receiver audio. Receiver noise/interference is normal and is not proof of a Jupiter or solar event.", page)
        try:
            body, _ = await self.obs.fetch(page)
            markup = body.decode()
            if id == "mbo-radio":
                match = re.search(r'<source[^>]+src=[\"\']([^\"\']+)', markup, re.I)
                if not match:
                    raise ValueError("Published receiver missing")
                url = html.unescape(match.group(1))
                # MBO also publishes a real instrument-temperature graph and receiver photograph.
                image = re.search(r'<img[^>]+src=[\"\']([^\"\']*jove_temp_10_min\.png)', markup, re.I)
                if image:
                    item["thumbnail"] = self.obs.media_key(urljoin(page, image.group(1)))
                item["description"] += " MBO reports an hourly stream reset; ASTRA reconnects with bounded backoff. Thumbnail: receiver-temperature plot."
            else:
                match = re.search(r'href=[\"\']([^\"\']+\.m3u)[\"\']', markup, re.I)
                if not match:
                    raise ValueError("Published playlist missing")
                playlist = await self.receiver_probe(html.unescape(match.group(1)), True)
                url = next((line.strip() for line in playlist.decode().splitlines() if receiver_allowed(line.strip())), "")
                image = re.search(r'<img[^>]+src=[\"\']([^\"\']+)[\"\']', markup, re.I)
                if image:
                    item["thumbnail"] = self.obs.media_key(urljoin(page, image.group(1)))
            # A published URL may be tried on the terminal even if this host cannot reach its port.
            if not receiver_allowed(url):
                raise ValueError("Receiver link not authorized")
            item["stream_url"] = url
            await self.receiver_probe(url)
            item.update(available=True, stream_url=url, live=True, checked_at=stamp(), status="Receiver audio bytes verified; client playback still required",
                        time_label="Live receiver audio / no event timestamp supplied")
        except (httpx.HTTPError, ValueError, OSError, StopIteration, TimeoutError):
            item["status"] = "Public receiver unreachable or no valid audio returned. Source kept visible; no replacement stream used."
        return item

    async def recordings(self):
        records = []
        try:
            body, _ = await self.obs.fetch(JOVE_LIBRARY)
            markup = body.decode()
        except (httpx.HTTPError, OSError, ValueError, TimeoutError):
            return records
        receiver_photo = ""
        try:
            home, _ = await self.obs.fetch(JOVE)
            photo = re.search(r'<img[^>]+src=[\"\']([^\"\']*/images/rj2\.1\.png)', home.decode(), re.I)
            if photo:
                receiver_photo = self.obs.media_key(urljoin(JOVE, photo.group(1)))
        except (httpx.HTTPError, ValueError, OSError, TimeoutError):
            pass
        for id, info in RECORDINGS.items():
            item = self.source(id, info["title"], "recording", "RECORDED RADIO", info["description"], JOVE_LIBRARY)
            if info["file"] not in markup:
                continue
            item.update(available=True, status="Official NASA archive link verified / recorded audio", checked_at=stamp(),
                        time_label=info["time_label"], live=False, credits="NASA Radio JOVE / University of Florida Astronomy" if "jupiter" in id else
                        "NASA Radio JOVE / Windward Community College")
            if not info["image"].endswith(".php") and info["image"] in markup:
                item["thumbnail"] = self.obs.media_key(JOVE + "library/multimedia/images/" + info["image"])
            if not item["thumbnail"] and receiver_photo:
                item["thumbnail"] = receiver_photo
                item["description"] += " Thumbnail: NASA Radio JOVE receiver photograph, not an observation."
            records.append(item)
        return records

    async def catalog(self):
        async with self.lock:
            cached = self.memory or await asyncio.to_thread(self.obs.read_cache, self.cache)
            try:
                if cached and (not isinstance(cached.get("sources"), list) or cached.get("schema") != 1):
                    cached = None
                fresh = cached and 0 <= time.time() - float(cached.get("epoch", 0)) < 600
            except (ValueError, TypeError):
                cached, fresh = None, False
            if fresh:
                return self.flags(cached)
            if time.monotonic() - self.last_attempt < 60:
                if cached:
                    return self.flags({**cached, "cached": True})
                raise ValueError("Media discovery is backing off")
            self.last_attempt = time.monotonic()
            tasks = [self.receiver("mbo-radio", "MBO Radio JOVE", MBO), self.receiver("aj4co-radio", "AJ4CO Observatory", AJ4CO), self.recordings()]
            if enabled("ASTRA_MEDIA_VIDEO_ENABLED"):
                tasks += [self.embedded("nasa-iss", "NASA ISS Earth camera", NASA_ISS, "LIVE VIDEO"),
                          self.embedded("jove-spectrograph", "Radio JOVE / K4LED spectrograph", JOVE, "LIVE DATA")]
            async with asyncio.timeout(58):
                results = await asyncio.gather(*tasks)
                loops = await self.obs.catalog("goes-east")
                west = await self.obs.catalog("goes-west")
            sources = []
            for result in results:
                sources.extend(result if isinstance(result, list) else [result])
            for observation in loops["items"] + west["items"]:
                sources.append({**observation, "id": "loop:" + observation["source"], "engine": "sequence",
                                "classification": "SATELLITE LOOP", "available": True,
                                "status": "Published satellite frames / prepare before playback", "checked_at": observation["fetched_at"]})
            sources.append(self.source("vlf-pending", "Natural VLF receivers", "pending", "LIVE DATA",
                "No permitted, reachable VLF streaming endpoint has yet been verified. No fabricated signal is displayed.", "https://abelian.org/vlf/"))
            result = dict(schema=1, sources=sources, checked_at=stamp(), epoch=time.time(), cached=False,
                          music=dict(status="not_configured", enabled=False, provider="Music Assistant",
                            message="Music Assistant is not installed/configured. YouTube Music playback has not been proved; browsing and playback stay disabled.",
                            preferred_architecture="Server-owned provider authentication + verified Sendspin client; full native music UI gated on an actual playback proof.",
                            youtube_music_webview=False),
                          features=dict(youtube_embed=enabled("ASTRA_MEDIA_VIDEO_ENABLED"), radio=True, music_assistant=False))
            await asyncio.to_thread(atomic, self.cache, json.dumps(result).encode())
            self.memory = result
            return self.flags(result)

    @staticmethod
    def flags(result):
        result = {**result, "features": {**result.get("features", {}), "youtube_embed": enabled("ASTRA_MEDIA_VIDEO_ENABLED")}}
        if not enabled("ASTRA_MEDIA_VIDEO_ENABLED"):
            result["sources"] = [source for source in result["sources"] if source.get("engine") != "youtube"]
        return result

    async def audio(self, id):
        if id not in RECORDINGS:
            return None
        path = self.obs.cache / "audio" / (id + ".mp3")
        async with self.audio_locks[id]:
            if path.exists() and path.stat().st_size <= 16 * 1024 * 1024:
                cached = await asyncio.to_thread(path.read_bytes)
                if cached.startswith(b"ID3") or cached[:1] == b"\xff":
                    return cached
                path.unlink(missing_ok=True)
            url = JOVE + "library/multimedia/audio/" + RECORDINGS[id]["file"]
            data, _ = await self.obs.fetch(url, 16 * 1024 * 1024)
            if not (data.startswith(b"ID3") or data[:1] == b"\xff"):
                raise ValueError("NASA archive did not return MPEG audio")
            await asyncio.to_thread(atomic, path, data)
            return data


class CinemaProgress(BaseModel):
    position: int = Field(ge=0, le=86400000)
    duration: int = Field(gt=0, le=86400000)
    state: Literal["playing", "paused", "stopped"]


class CinemaSearch(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    offset: int = Field(default=0, ge=0, le=999999999)


def install_media_routes(app, service, identity):
    async def authorize(request, media=False):
        terminal = await identity(request)
        if not service.obs.limit(terminal, media=media):
            from .observatory import ObservatoryRateLimit
            raise ObservatoryRateLimit
        return terminal

    # Playback tickets are short-lived, bound to the requesting terminal's
    # address, and grant access only to the selected part.
    playback = {}

    @app.post("/v1/media/plex/play/{identifier}")
    async def start_playback(request: Request, identifier: str):
        terminal = await authorize(request, media=True)
        try:
            async with asyncio.timeout(10):
                part = await plex_playable_part(identifier)
        except (httpx.HTTPError, httpx.InvalidURL, ValueError, TypeError, AttributeError, KeyError, TimeoutError):
            return JSONResponse({"message": "Plex could not prepare this title."}, 502)
        if not part:
            return JSONResponse({"message": "This title has no supported single-file media version."}, 404)
        now = time.monotonic()
        for key, session in tuple(playback.items()):
            expiry, owner, host, previous_part, previous_id, active = session
            if expiry <= now or (owner == terminal and not active):
                del playback[key]
            elif owner == terminal:
                # Let an in-flight final progress update finish after the stream is replaced.
                playback[key] = (min(expiry, now + 20), owner, host, previous_part, previous_id, False)
        if len(playback) >= 32:
            return JSONResponse({"message": "Too many active playback sessions."}, 503)
        ticket = secrets.token_urlsafe(24)
        playback[ticket] = (now + 4 * 3600, terminal, request.client.host, part, identifier, True)
        return JSONResponse({"path": "/v1/media/plex/stream/" + ticket},
                            headers={"Cache-Control": "no-store"})

    @app.get("/v1/media/plex/playback-context/{identifier}")
    async def playback_context(request: Request, identifier: str):
        await authorize(request, media=True)
        return JSONResponse(await plex_playback_context(identifier), headers={"Cache-Control": "no-store"})

    @app.get("/v1/media/plex/continue")
    async def plex_continue(request: Request):
        await authorize(request, media=True)
        return JSONResponse(await continue_watching(), headers={"Cache-Control": "no-store"})

    @app.post("/v1/media/plex/progress/{ticket}")
    async def plex_progress(request: Request, ticket: str, update: CinemaProgress):
        terminal = await authorize(request, media=True)
        session = playback.get(ticket)
        if not session or session[0] <= time.monotonic() or session[1] != terminal or session[2] != request.client.host:
            return Response(status_code=404)
        try:
            async with plex_client(*plex_playback_config()) as client:
                response = await client.get("/:/timeline", params={
                    "ratingKey": session[4], "key": "/library/metadata/" + session[4],
                    "time": min(update.position, update.duration), "duration": update.duration,
                    "state": update.state, "session": ticket,
                })
                response.raise_for_status()
        except (httpx.HTTPError, httpx.InvalidURL, ValueError):
            return Response(status_code=502)
        return Response(status_code=204)

    @app.api_route("/v1/media/plex/stream/{ticket}", methods=["GET", "HEAD"])
    async def stream_playback(request: Request, ticket: str):
        session = playback.get(ticket)
        if not session or not session[5] or session[0] <= time.monotonic() or session[2] != request.client.host:
            return Response(status_code=404)
        headers = {"Accept": "*/*", "Accept-Encoding": "identity"}
        if byte_range := request.headers.get("range"):
            if not re.fullmatch(r"bytes=(?:[0-9]{1,19}-[0-9]{0,19}|-[0-9]{1,19})", byte_range):
                return Response(status_code=416)
            headers["Range"] = byte_range
        client = None
        try:
            client = plex_client(*plex_playback_config())
            source = await client.send(client.build_request(request.method, session[3], headers=headers), stream=True)
        except (httpx.HTTPError, httpx.InvalidURL, ValueError):
            if client is not None:
                await client.aclose()
            return Response(status_code=502)
        if source.status_code not in (200, 206, 416):
            await client.aclose()
            return Response(status_code=502)
        response_headers = {
            key: source.headers[key] for key in ("content-length", "content-range", "accept-ranges")
            if key in source.headers
        }
        response_headers["Cache-Control"] = "private, no-store"
        response_headers["X-Content-Type-Options"] = "nosniff"
        mime = source.headers.get("content-type", "").split(";", 1)[0].lower()
        mime = mime if re.fullmatch(r"video/[a-z0-9.+-]+", mime) else "application/octet-stream"
        if request.method == "HEAD" or source.status_code == 416:
            await client.aclose()
            if request.method != "HEAD":
                response_headers.pop("content-length", None)
            return Response(status_code=source.status_code, headers=response_headers, media_type=mime)

        async def chunks():
            try:
                async for chunk in source.aiter_raw(chunk_size=128 * 1024):
                    yield chunk
            finally:
                await client.aclose()

        return StreamingResponse(chunks(), status_code=source.status_code,
                                 headers=response_headers, media_type=mime)

    @app.get("/v1/media/plex")
    async def plex(request: Request):
        await authorize(request)
        return JSONResponse(await discover_plex(), headers={"Cache-Control": "no-store"})

    @app.get("/v1/media/plex/browse/{kind}/{key}/{offset}")
    async def plex_browse(request: Request, kind: str, key: str, offset: int):
        await authorize(request)
        return JSONResponse(await browse_plex(kind, key, offset), headers={"Cache-Control": "no-store"})

    @app.get("/v1/media/plex/details/{identifier}")
    async def details(request: Request, identifier: str):
        await authorize(request, media=True)
        return JSONResponse(await plex_details(identifier), headers={"Cache-Control": "no-store"})

    @app.get("/v1/media/plex/episodes/{identifier}")
    async def show_episodes(request: Request, identifier: str):
        await authorize(request, media=True)
        return JSONResponse(await plex_show_episodes(identifier), headers={"Cache-Control": "no-store"})

    @app.post("/v1/media/plex/search")
    async def plex_search(request: Request, query: CinemaSearch):
        await authorize(request, media=True)
        title = query.title.strip()
        if not title:
            return JSONResponse({"status": "connected", "items": [], "more": False})
        field, separator, value = title.partition(":")
        field, value = field.strip().casefold(), value.strip()
        if separator and field in {"actor", "director", "genre", "collection", "year"} and value:
            try:
                filters = ({"first_year": int(value), "last_year": int(value)} if field == "year"
                           else {field: value})
                items, limited = await candidates(Criteria(**filters))
                offset = query.offset + 12
                reply = {"status": "connected", "items": items[query.offset:offset],
                         "more": len(items) > offset, "next_offset": offset, "limited": limited}
            except ValueError:
                reply = {"status": "invalid_selection", "items": []}
            except (httpx.HTTPError, httpx.InvalidURL, OSError, KeyError, TypeError, TimeoutError):
                reply = {"status": "unavailable", "items": []}
        else:
            reply = await search_plex(title, query.offset)
        return JSONResponse(reply, headers={"Cache-Control": "no-store"})

    @app.get("/v1/media/plex/artwork/{reference:path}")
    async def artwork(request: Request, reference: str):
        await authorize(request, media=True)
        image = await plex_artwork(reference)
        if image is None:
            return Response(status_code=404)
        data, mime = image
        return Response(data, media_type=mime, headers={
            "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
        })

    @app.get("/v1/media/catalog")
    async def catalog(request: Request):
        await authorize(request)
        try:
            return JSONResponse(await service.catalog(), headers={"Cache-Control": "no-store"})
        except (httpx.HTTPError, OSError, TimeoutError, ValueError):
            cached = service.memory or await asyncio.to_thread(service.obs.read_cache, service.cache)
            if cached:
                cached = {**cached, "cached": True, "error": "Discovery failed. Cached public source metadata may be old; playback must be checked."}
                return JSONResponse(service.flags(cached), headers={"Cache-Control": "no-store"})
            return JSONResponse({"error": {"code": "media_unavailable", "message": "Media discovery unavailable. Retry shortly."}}, 503)

    @app.get("/v1/media/audio/{source}")
    async def recording(request: Request, source: str):
        await authorize(request)
        try:
            async with asyncio.timeout(40):
                data = await service.audio(source)
            return Response(data, media_type="audio/mpeg", headers={"Cache-Control": "private, max-age=86400"}) if data else Response(status_code=404)
        except (httpx.HTTPError, OSError, TimeoutError, ValueError):
            return JSONResponse({"error": {"code": "recording_unavailable", "message": "Official receiver recording unavailable. No substitute audio used."}}, 503)
