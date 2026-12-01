"""Read-only Plex library discovery using Core's private configuration."""
import asyncio
import os
import re
from urllib.parse import urlsplit

import httpx


async def discover_plex(transport=None):
    origin = os.environ.get("ASTRA_PLEX_URL", "").strip().rstrip("/")
    token = os.environ.get("ASTRA_PLEX_TOKEN", "").strip()
    if not origin or not token:
        return {"status": "not_configured", "reason": "missing_configuration",
                "message": "Set ASTRA_PLEX_URL and ASTRA_PLEX_TOKEN in Core's private environment.",
                "libraries": []}
    if not re.fullmatch(r"[!-~]+", token):
        return {"status": "not_configured", "reason": "invalid_token",
                "message": "Configure a valid Plex token in ASTRA_PLEX_TOKEN.", "libraries": []}

    try:
        async with asyncio.timeout(10), plex_client(origin, token, transport) as client:
            async def rows(path, field, **options):
                response = await client.get(path, **options)
                response.raise_for_status()
                entries = response.json()["MediaContainer"].get(field, [])
                if not isinstance(entries, list):
                    raise ValueError("Invalid Plex library response")
                return entries

            libraries = []
            for section in await rows("/library/sections", "Directory"):
                key = str(section["key"])
                kind = section["type"]
                if kind not in {"movie", "show"} or not re.fullmatch(r"[0-9]{1,12}", key):
                    continue
                entries = await rows(f"/library/sections/{key}/all", "Metadata", headers={
                    "X-Plex-Container-Start": "0", "X-Plex-Container-Size": "3",
                })
                titles = []
                for entry in entries[:3]:
                    thumb = entry.get("thumb") or ""
                    artwork = "/v1/media/plex/artwork/" + thumb.removeprefix("/library/metadata/") if THUMB.fullmatch(thumb) else None
                    titles.append({"name": entry["title"], "artwork_url": artwork})
                libraries.append({"id": key, "name": section["title"], "type": kind, "sample": titles})
            for library in libraries:
                library["name"] = library["name"].replace(token, "[redacted]")
                for title in library["sample"]:
                    title["name"] = title["name"].replace(token, "[redacted]")
                    if title["artwork_url"] and token in title["artwork_url"]:
                        title["artwork_url"] = None
            return {"status": "connected", "libraries": libraries}
    except httpx.HTTPStatusError as error:
        if error.response.status_code in {401, 403}:
            return {"status": "not_configured", "reason": "access_denied",
                    "message": "Plex rejected the configured token or its library permissions.",
                    "libraries": []}
        reason = "upstream_error"
    except (httpx.HTTPError, TimeoutError):
        reason = "unreachable"
    except (ValueError, TypeError, KeyError, AttributeError, httpx.InvalidURL):
        reason = "invalid_configuration_or_response"
    return {"status": "failed", "reason": reason, "libraries": []}

THUMB = re.compile(r"/library/metadata/[0-9]+/thumb(?:/[0-9]+)?")
PORTRAIT_ORIGIN = "https://metadata-static.plex.tv"
PORTRAIT = re.compile(r"/[a-f0-9]/people/[a-f0-9]{32}\.jpg")
PEOPLE = re.compile(r"/library/people/[0-9]+/thumb(?:/[0-9]+)?")
BACKDROP = re.compile(r"/library/metadata/[0-9]+/art(?:/[0-9]+)?")


def backdrop_url(entry, token):
    for key in ("art", "grandparentArt"):
        path = entry.get(key)
        if isinstance(path, str) and BACKDROP.fullmatch(path) and token not in path:
            return "/v1/media/plex/artwork/" + path.removeprefix("/library/metadata/")
    return ""
IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}


def plex_client(origin, token, transport=None):
    parsed = urlsplit(origin)
    if (parsed.scheme not in {"http", "https"} or not parsed.hostname
            or parsed.username is not None or parsed.path or parsed.query or parsed.fragment):
        raise ValueError("Expected a Plex server origin")
    return httpx.AsyncClient(
        base_url=origin, timeout=4, follow_redirects=False, trust_env=False,
        transport=transport, headers={
            "Accept": "application/json", "X-Plex-Token": token,
            "X-Plex-Client-Identifier": "astra-core", "X-Plex-Product": "ASTRA Core",
        },
    )


async def plex_artwork(reference, transport=None):
    portrait = reference.removeprefix("portrait") if reference.startswith("portrait/") else ""
    path = ("/library/" if reference.startswith("people/") else "/library/metadata/") + reference
    if not (THUMB.fullmatch(path) or BACKDROP.fullmatch(path) or PEOPLE.fullmatch(path) or PORTRAIT.fullmatch(portrait)):
        return None
    origin = os.environ.get("ASTRA_PLEX_URL", "").strip().rstrip("/")
    token = os.environ.get("ASTRA_PLEX_TOKEN", "").strip()
    if not origin or not re.fullmatch(r"[!-~]+", token):
        return None
    try:
        client = (httpx.AsyncClient(base_url=PORTRAIT_ORIGIN, transport=transport,
                                    timeout=4, trust_env=False, follow_redirects=False)
                  if portrait else plex_client(origin, token, transport))
        async with asyncio.timeout(10), client:
            async with client.stream("GET", portrait or path, headers={"Accept": "image/*"}) as reply:
                reply.raise_for_status()
                mime = reply.headers.get("content-type", "").split(";", 1)[0].lower()
                if mime not in IMAGE_TYPES:
                    return None
                data = bytearray()
                async for chunk in reply.aiter_bytes(chunk_size=65536):
                    if len(data) + len(chunk) > 5 * 1024 * 1024:
                        return None
                    data.extend(chunk)
                if data and token.encode() not in data:
                    return bytes(data), mime
    except (httpx.HTTPError, httpx.InvalidURL, ValueError, TimeoutError):
        return None
    return None


def portrait_reference(value, token):
    if isinstance(value, str) and value.startswith(PORTRAIT_ORIGIN) and token not in value:
        path = value.removeprefix(PORTRAIT_ORIGIN)
        if PORTRAIT.fullmatch(path):
            return "/v1/media/plex/artwork/portrait" + path
    return ""


def artwork_reference(value, pattern, token):
    if isinstance(value, str) and pattern.fullmatch(value) and token not in value:
        return "/v1/media/plex/artwork/" + value.removeprefix("/library/").removeprefix("metadata/")
    return ""


def media_item(entry, token):
    identifier, kind = str(entry.get("ratingKey", "")), entry.get("type")
    if (not re.fullmatch(r"[0-9]{1,12}", identifier) or token in identifier
            or kind not in {"movie", "show", "season", "episode"}):
        return None

    def text(key, length=200):
        return str(entry.get(key) or "").replace(token, "[redacted]")[:length]

    def number(key):
        value = entry.get(key)
        return value if type(value) is int and value >= 0 else None

    return {
        "id": identifier, "type": kind, "name": text("title"), "summary": text("summary", 1600),
        "year": number("year"), "episode": number("index") if kind == "episode" else None,
        "season": number("parentIndex") if kind == "episode" else None,
        "aired": aired if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", aired := text("originallyAvailableAt")) else "",
        "artwork_url": artwork_reference(entry.get("thumb"), THUMB, token),
        "backdrop_url": backdrop_url(entry, token),
        "added_at": number("addedAt") or 0,
        "duration": number("duration"), "position": number("viewOffset"),
        "watched": bool(number("viewCount")),
        "episode_count": number("leafCount"), "watched_count": number("viewedLeafCount"),
    }


async def plex_details(identifier, transport=None):
    try:
        origin, token = plex_playback_config()
        if not re.fullmatch(r"[0-9]{1,12}", identifier) or token in identifier:
            return {"status": "invalid_selection"}
        async with plex_client(origin, token, transport) as client:
            reply = await client.get(f"/library/metadata/{identifier}", params={"includeRelated": 1, "includeOnDeck": 1})
            reply.raise_for_status()
            entry = reply.json()["MediaContainer"]["Metadata"][0]
            item = media_item(entry, token)
            if not item or item["id"] != identifier:
                return {"status": "unavailable"}
            on_deck = (entry.get("OnDeck") or {}).get("Metadata", [])
            if item["type"] == "show" and not on_deck and (item["episode_count"] or 0) > (item["watched_count"] or 0):
                try:
                    pending = await client.get(f"/library/metadata/{identifier}/allLeaves",
                                               params={"unwatched": 1}, headers={
                                                   "X-Plex-Container-Start": "0", "X-Plex-Container-Size": "12",
                                               })
                    pending.raise_for_status()
                    on_deck = [row for row in pending.json()["MediaContainer"].get("Metadata", [])[:12]
                               if not row.get("viewCount") or row.get("viewOffset")]
                except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
                    pass

        def label(value):
            return str(value or "").replace(token, "[redacted]")[:200]

        def tags(key):
            return [label(row.get("tag")) for row in entry.get(key, [])[:12] if row.get("tag")]

        item.update(content_rating=label(entry.get("contentRating")), studio=label(entry.get("studio")),
                    genres=tags("Genre"), directors=tags("Director"))
        item["ratings"] = [
            {"label": name, "value": value}
            for field, name in (("audienceRating", "Audience"), ("rating", "Critics"))
            if type(value := entry.get(field)) in (float, int) and 0 <= value <= 10
        ]
        item["cast"] = [
            {"name": label(row.get("tag")), "character": label(row.get("role")),
             "artwork_url": (artwork_reference(row.get("thumb"), PEOPLE, token)
                             or artwork_reference(row.get("thumb"), THUMB, token)
                             or portrait_reference(row.get("thumb"), token))}
            for row in entry.get("Role", [])[:16] if row.get("tag")
        ]
        related = []
        seen = {identifier}
        for hub in (entry.get("Related") or {}).get("Hub", [])[:8]:
            for row in hub.get("Metadata", [])[:12]:
                if (title := media_item(row, token)) and title["type"] == item["type"] and title["id"] not in seen:
                    seen.add(title["id"])
                    related.append(title)
        item["related"] = related[:12]
        item["next_episode"] = next((episode for row in on_deck[:1]
                                     if (episode := media_item(row, token)) and episode["type"] == "episode"), None)
        return {"status": "connected", "item": item}
    except (httpx.HTTPError, httpx.InvalidURL, OSError, ValueError, TypeError, KeyError, AttributeError, IndexError):
        return {"status": "unavailable"}


async def plex_playback_context(identifier, transport=None):
    """Resolve Plex chapter times and adjacent episodes in series order."""
    try:
        origin, token = plex_playback_config()
        if not re.fullmatch(r"[0-9]{1,12}", identifier) or token in identifier:
            return {"status": "invalid_selection"}
        async with asyncio.timeout(12), plex_client(origin, token, transport) as client:
            response = await client.get(f"/library/metadata/{identifier}", params={"includeChapters": 1})
            response.raise_for_status()
            raw = response.json()["MediaContainer"]["Metadata"][0]
            current = media_item(raw, token)
            if not current or current["id"] != identifier:
                return {"status": "unavailable"}
            chapters = [chapter["startTimeOffset"] for chapter in raw.get("Chapter", [])[:80]
                        if type(chapter.get("startTimeOffset")) is int and 0 < chapter["startTimeOffset"]]
            result = {"status": "connected", "item": current, "chapters": sorted(set(chapters)),
                      "previous": None, "next": None}
            series = str(raw.get("grandparentRatingKey", ""))
            if current["type"] != "episode" or not re.fullmatch(r"[0-9]{1,12}", series) or token in series:
                return result

            offset = 0
            found = False
            previous = None
            for _ in range(12):
                reply = await client.get(f"/library/metadata/{series}/allLeaves", headers={
                    "X-Plex-Container-Start": str(offset), "X-Plex-Container-Size": "50",
                })
                reply.raise_for_status()
                container = reply.json()["MediaContainer"]
                rows = container.get("Metadata", [])[:50]
                for row in rows:
                    episode = media_item(row, token)
                    if not episode or episode["type"] != "episode":
                        continue
                    if found and episode["id"] != identifier:
                        result["next"] = episode
                        return result
                    if episode["id"] == identifier:
                        result["previous"] = previous
                        found = True
                    else:
                        previous = episode
                offset += len(rows)
                total = container.get("totalSize")
                if len(rows) < 50 or (type(total) is int and offset >= total):
                    break
            return result
    except (httpx.HTTPError, httpx.InvalidURL, OSError, ValueError, TypeError, KeyError, AttributeError, IndexError, TimeoutError):
        return {"status": "unavailable"}


async def plex_show_episodes(identifier, transport=None):
    """Fetch episodes for a TV show so the client can shuffle them."""
    try:
        origin, token = plex_playback_config()
        if not re.fullmatch(r"[0-9]{1,12}", identifier) or token in identifier:
            return {"status": "invalid_selection", "items": []}
        async with asyncio.timeout(12), plex_client(origin, token, transport) as client:
            items = []
            offset = 0
            for _ in range(10):
                reply = await client.get(f"/library/metadata/{identifier}/allLeaves", headers={
                    "X-Plex-Container-Start": str(offset), "X-Plex-Container-Size": "50",
                })
                reply.raise_for_status()
                container = reply.json()["MediaContainer"]
                rows = container.get("Metadata", [])[:50]
                for row in rows:
                    episode = media_item(row, token)
                    if episode and episode["type"] == "episode":
                        items.append(episode)
                offset += len(rows)
                total = container.get("totalSize")
                if len(rows) < 50 or (type(total) is int and offset >= total):
                    break
            return {"status": "connected", "items": items}
    except (httpx.HTTPError, httpx.InvalidURL, OSError, ValueError, TypeError, KeyError, AttributeError, TimeoutError):
        return {"status": "unavailable", "items": []}


async def browse_plex(kind, key, offset, transport=None, *, title=None):
    """Return a bounded page of sanitized Plex metadata."""
    origin = os.environ.get("ASTRA_PLEX_URL", "").strip().rstrip("/")
    token = os.environ.get("ASTRA_PLEX_TOKEN", "").strip()
    if not origin or not re.fullmatch(r"[!-~]+", token):
        return {"status": "not_configured", "items": []}
    paths = {"library": f"/library/sections/{key}/all",
             "recent": f"/library/sections/{key}/all",
             "picks": f"/library/sections/{key}/all",
             "children": f"/library/metadata/{key}/children"}
    if kind not in paths or not re.fullmatch(r"[0-9]{1,12}", key) or not 0 <= offset <= 999999999:
        return {"status": "invalid_selection", "items": []}
    size = 36 if kind == "picks" else 12
    try:
        async with asyncio.timeout(10), plex_client(origin, token, transport) as client:
            params = {
                "recent": {"sort": "addedAt:desc"},
                "picks": {"unwatched": 1, "sort": "audienceRating:desc,addedAt:desc"},
            }.get(kind)
            if title:
                params = {"title": title}
            reply = await client.get(paths[kind], params=params, headers={
                "X-Plex-Container-Start": str(offset), "X-Plex-Container-Size": str(size),
            })
            reply.raise_for_status()
            container = reply.json()["MediaContainer"]
            entries = container.get("Metadata", [])
            items = []
            for entry in entries[:size]:
                if item := media_item(entry, token):
                    if kind != "picks" or not (item["watched"] or item["position"] or item["watched_count"]):
                        items.append(item)
            if kind == "picks":
                return {"status": "connected", "items": items[:12], "more": False, "next_offset": 0}
            total = container.get("totalSize")
            next_offset = offset + len(entries[:size])
            more = bool(entries) and (next_offset < total if type(total) is int else len(entries) >= size)
            return {"status": "connected", "items": items, "more": more, "next_offset": next_offset}
    except httpx.HTTPStatusError as error:
        return {"status": "access_denied" if error.response.status_code in {401, 403} else "unavailable", "items": []}
    except (httpx.HTTPError, httpx.InvalidURL, OSError, ValueError, TypeError, KeyError, AttributeError):
        return {"status": "unavailable", "items": []}


async def search_plex(title, offset, transport=None):
    """Search each movie/show section on Plex, including separately named libraries."""
    try:
        async with asyncio.timeout(12), plex_client(*plex_playback_config(), transport) as client:
            response = await client.get("/library/sections")
            response.raise_for_status()
            sections = response.json()["MediaContainer"].get("Directory", [])
            keys = [str(section["key"]) for section in sections if section.get("type") in {"movie", "show"}
                    and re.fullmatch(r"[0-9]{1,12}", str(section.get("key", "")))]
            pages = []
            for key in dict.fromkeys(keys):
                page = await browse_plex("library", key, offset, transport, title=title)
                if page["status"] != "connected":
                    return page
                pages.append(page)
        return {"status": "connected", "items": [item for page in pages for item in page["items"]],
                "more": any(page["more"] for page in pages), "next_offset": offset + 12}
    except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError, TypeError, AttributeError, TimeoutError):
        return {"status": "unavailable", "items": []}


async def plex_playable_part(identifier, transport=None):
    """Resolve one movie or episode to its Plex-controlled file path."""
    if not re.fullmatch(r"[0-9]{1,12}", identifier):
        return None
    async with plex_client(*plex_playback_config(), transport) as client:
        reply = await client.get(f"/library/metadata/{identifier}")
        reply.raise_for_status()
        items = reply.json()["MediaContainer"].get("Metadata", [])
        for item in items:
            if str(item.get("ratingKey")) != identifier or item.get("type") not in {"movie", "episode"}:
                continue
            for media in item.get("Media", []):
                parts = media.get("Part", [])
                if len(parts) == 1:
                    path = parts[0].get("key", "")
                    if re.fullmatch(r"/library/parts/[0-9]+/[0-9]+/file(?:\.[A-Za-z0-9]{1,8})?", path):
                        return path
    return None


def plex_playback_config():
    origin = os.environ.get("ASTRA_PLEX_URL", "").strip().rstrip("/")
    token = os.environ.get("ASTRA_PLEX_TOKEN", "").strip()
    if not origin or not re.fullmatch(r"[!-~]+", token):
        raise ValueError("Plex playback is not configured")
    return origin, token


async def continue_watching(transport=None):
    """Use Plex's account-specific resume hub, never its active sessions."""
    try:
        origin, token = plex_playback_config()
        async with plex_client(origin, token, transport) as client:
            reply = await client.get("/hubs/continueWatching", params={"count": 30})
            reply.raise_for_status()
            container = reply.json()["MediaContainer"]
            entries = list(container.get("Metadata", []))
            for hub in container.get("Hub", []):
                entries.extend(hub.get("Metadata", []))
            candidates = []
            for item in entries:
                identifier = str(item.get("ratingKey", ""))
                kind = item.get("type")
                offset, duration = item.get("viewOffset"), item.get("duration")
                if (kind not in {"movie", "episode"} or not re.fullmatch(r"[0-9]{1,12}", identifier)
                        or token in identifier or type(offset) is not int or type(duration) is not int
                        or not 0 < offset < duration):
                    continue
                thumb = next((path for path in (item.get("thumb"), item.get("grandparentThumb"))
                              if isinstance(path, str) and THUMB.fullmatch(path) and token not in path), "")
                name = str(item.get("title", ""))
                if kind == "episode" and item.get("grandparentTitle"):
                    name = str(item["grandparentTitle"]) + " · " + name
                viewed = item.get("lastViewedAt")
                candidates.append((viewed if type(viewed) is int else 0, {
                    "id": identifier, "type": kind, "name": name.replace(token, "[redacted]")[:200],
                    "summary": str(item.get("summary") or "").replace(token, "[redacted]")[:1600],
                    "position": offset, "duration": duration,
                    **({"backdrop_url": backdrop} if (backdrop := backdrop_url(item, token)) else {}),
                    "artwork_url": "/v1/media/plex/artwork/" + thumb.removeprefix("/library/metadata/") if thumb else "",
                }))
        items = []
        seen = set()
        for _, item in sorted(candidates, key=lambda row: row[0], reverse=True):
            if item["id"] not in seen:
                seen.add(item["id"])
                items.append(item)
                if len(items) == 8:
                    break
        return {"status": "connected", "item": items[0] if items else None, "items": items}
    except (httpx.HTTPError, httpx.InvalidURL, OSError, ValueError, TypeError, KeyError, AttributeError):
        return {"status": "unavailable"}


async def plex_health(transport=None):
    """One authenticated application check using the existing Plex transport."""
    try:
        origin, token = plex_playback_config()
        async with asyncio.timeout(6), plex_client(origin, token, transport) as client:
            reply = await client.get("/library/sections")
            if reply.status_code in (401, 403):
                return {"status": "degraded", "auth": "rejected", "details": ["Plex rejected the Core credential."]}
            if reply.status_code == 503 and re.search(r"\b(migrat\w*|maintenance)\b", reply.text[:4096], re.I):
                return {"status": "maintenance", "auth": "not confirmed", "details": ["Plex reports maintenance or database migration."]}
            reply.raise_for_status()
            if not isinstance(reply.json()["MediaContainer"], dict):
                raise ValueError()
            return {"status": "operational", "auth": "accepted", "details": ["Plex library API responded."]}
    except ValueError:
        return {"status": "unknown", "auth": "not confirmed", "details": ["Plex configuration or response is unavailable."]}
    except (httpx.HTTPError, TimeoutError):
        return {"status": "offline", "auth": "not confirmed", "details": ["Plex library API unavailable."]}
    except (KeyError, TypeError):
        return {"status": "unknown", "auth": "not confirmed", "details": ["Unexpected Plex API response."]}
