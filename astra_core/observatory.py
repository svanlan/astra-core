"""Public scientific imagery adapters. No Core credentials are sent upstream.

Provider metadata and opaque media mappings are cached outside the conversation DB.
See docs/observatory.md for contracts, provenance, bounds and provider dependencies.
"""
import asyncio
import hashlib
import html
import json
import os
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlencode, urljoin, urlsplit

import httpx
from fastapi import Request
from fastapi.responses import JSONResponse, Response

UTC = timezone.utc
SOURCES = [
    dict(id="epic", name="NASA DSCOVR / EPIC", category="Earth", kind="Delayed satellite observations",
         url="https://epic.gsfc.nasa.gov/about/api", ttl=3600),
    dict(id="goes-east", name="NOAA GOES-East", category="Earth", kind="Near-real-time satellite imagery",
         url="https://www.star.nesdis.noaa.gov/GOES/fulldisk_band.php?sat=G19&band=GEOCOLOR&length=12", ttl=600),
    dict(id="goes-west", name="NOAA GOES-West", category="Earth", kind="Near-real-time satellite imagery",
         url="https://www.star.nesdis.noaa.gov/GOES/fulldisk_band.php?sat=G18&band=GEOCOLOR&length=12", ttl=600),
    dict(id="gibs", name="NASA GIBS / MODIS Terra", category="Earth", kind="Daily satellite composite",
         url="https://worldview.earthdata.nasa.gov/", ttl=21600),
    dict(id="webb", name="NASA / ESA / CSA Webb releases", category="Space", kind="Archived telescope release",
         url="https://esawebb.org/images/", ttl=21600),
    dict(id="hubble", name="NASA / ESA Hubble releases", category="Space", kind="Archived telescope release",
         url="https://esahubble.org/images/", ttl=21600),
    dict(id="nasa-library", name="NASA Image and Video Library", category="Space", kind="Archived astronomy imagery",
         url="https://images.nasa.gov/", ttl=21600),
    dict(id="telescope-live", name="Space Telescope Live", category="Space", kind="Observation metadata — pending",
         url="https://spacetelescopelive.org/user-guide", ttl=21600,
         pending="No documented public machine feed verified. Provider site offers observation schedules, not live telescope video."),
]
HOSTS = frozenset({"epic.gsfc.nasa.gov", "www.star.nesdis.noaa.gov", "cdn.star.nesdis.noaa.gov",
                   "gibs.earthdata.nasa.gov", "esawebb.org", "cdn.esawebb.org", "esahubble.org",
                   "cdn.esahubble.org", "images-api.nasa.gov", "images-assets.nasa.gov",
                   "eol.jsc.nasa.gov", "radiojove.gsfc.nasa.gov", "rag.mbo.org.au", "raps.mbo.org.au",
                   "www.aj4co.org", "aj4co.org", "www.youtube.com", "i.ytimg.com", "img.youtube.com"})
MAX_MEDIA = 12 * 1024 * 1024
MAX_METADATA = 8 * 1024 * 1024


def stamp():
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def safe_url(url):
    try:
        parts = urlsplit(url)
        return (parts.scheme == "https" and parts.hostname in HOSTS and parts.port in (None, 443)
                and not parts.username and not parts.password and not parts.fragment)
    except (ValueError, TypeError, AttributeError):
        return False


def text(value, limit=6000):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", " ", str(value or "")))).strip()[:limit]


def xml(data):
    if b"<!DOCTYPE" in data.upper() or b"<!ENTITY" in data.upper():
        raise ValueError("Unsupported XML declarations")
    return ET.fromstring(data)


def atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with open(temporary, "wb") as stream:
        os.chmod(temporary, 0o600)
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


class ObservatoryRateLimit(Exception):
    pass


class Observatory:
    def __init__(self, cache, client=None):
        self.cache = Path(cache)
        self.client = client or httpx.AsyncClient(timeout=httpx.Timeout(12, connect=4), follow_redirects=False,
                                                 headers={"User-Agent": "ASTRA-Observatory/0.6 (public imagery browser)"})
        self.owned_client = client is None
        self.gate = asyncio.Semaphore(4)
        self.locks = {source["id"]: asyncio.Lock() for source in SOURCES}
        self.failed = {}
        self.buckets = {}
        self.media_locks = [asyncio.Lock() for _ in range(32)]

    async def close(self):
        if self.owned_client:
            await self.client.aclose()

    def limit(self, terminal, media=False):
        now = time.monotonic()
        key = (terminal, media)
        start, count = self.buckets.get(key, (now, 0))
        if now - start >= 60:
            start, count = now, 0
        if count >= (240 if media else 30):
            return False
        if len(self.buckets) >= 512 and key not in self.buckets:
            self.buckets.pop(next(iter(self.buckets)))
        self.buckets[key] = start, count + 1
        return True

    async def fetch(self, url, limit=MAX_METADATA):
        # Validate every redirect. Never accept caller-supplied URLs or forward Core headers.
        for attempt in range(2):
            try:
                current = url
                async with self.gate:
                    async with asyncio.timeout(25):
                        for _ in range(4):
                            if not safe_url(current):
                                raise ValueError("Unsupported upstream URL")
                            async with self.client.stream("GET", current) as response:
                                if response.is_redirect:
                                    current = urljoin(current, response.headers.get("location", ""))
                                    continue
                                response.raise_for_status()
                                data = bytearray()
                                async for chunk in response.aiter_bytes():
                                    if len(data) + len(chunk) > limit:
                                        raise ValueError("Provider response exceeds limit")
                                    data.extend(chunk)
                                return bytes(data), response.headers.get("content-type", "").split(";")[0]
                        raise ValueError("Too many upstream redirects")
            except (httpx.TransportError, TimeoutError):
                if attempt:
                    raise
            except httpx.HTTPStatusError as error:
                if attempt or error.response.status_code not in (429, 500, 502, 503, 504):
                    raise
            await asyncio.sleep(0.35)
        raise ValueError("Provider unavailable")

    def media_key(self, url):
        if not safe_url(url):
            raise ValueError("Unsupported image host")
        key = hashlib.sha256(url.encode()).hexdigest()
        mapping = self.cache / "media" / (key + ".json")
        if not mapping.exists():
            atomic(mapping, json.dumps({"url": url}).encode())
        return key

    def item(self, source, identifier, title, description, thumbnail, full, credits,
             provider_url=None, observed_at=None, released_at=None, time_label=None, frames=None):
        return dict(id=source["id"] + ":" + identifier, source=source["id"], source_name=source["name"],
                    category=source["category"], kind=source["kind"], title=text(title, 300),
                    target=text(title, 300), description=text(description), credits=text(credits, 2500),
                    provider_url=provider_url or source["url"], observed_at=observed_at,
                    released_at=released_at, time_label=time_label or ("Observed UTC: " + observed_at if observed_at else
                        "Observation time not supplied by provider"), thumbnail=self.media_key(thumbnail),
                    full=self.media_key(full), original_url=full, frames=frames or [])

    async def epic(self, source):
        body, _ = await self.fetch("https://epic.gsfc.nasa.gov/api/natural")
        records = json.loads(body)
        items = []
        for row in records[-24:]:
            date = datetime.strptime(row["date"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=UTC)
            name = row["image"]
            if not re.fullmatch(r"epic_[A-Za-z0-9_]+", name):
                continue
            base = "https://epic.gsfc.nasa.gov/archive/natural/" + date.strftime("%Y/%m/%d/")
            items.append(self.item(source, name, "Sunlit Earth — DSCOVR EPIC", row["caption"],
                                   base + "thumbs/" + name + ".jpg", base + "png/" + name + ".png",
                                   "NASA / NOAA DSCOVR EPIC", observed_at=date.isoformat().replace("+00:00", "Z")))
        items.sort(key=lambda item: item["observed_at"])
        frames = [{"media": item["full"], "observed_at": item["observed_at"]} for item in items]
        for item in items:
            item["frames"] = frames
        return list(reversed(items))

    async def goes(self, source):
        body, _ = await self.fetch(source["url"])
        satellite = "19" if source["id"] == "goes-east" else "18"
        pattern = (r"https://cdn\.star\.nesdis\.noaa\.gov/GOES" + satellite +
                   r"/ABI/FD/GEOCOLOR/(\d{11})_GOES" + satellite + r"-ABI-FD-GEOCOLOR-1808x1808\.jpg")
        matches = sorted(set(re.findall(pattern, body.decode("utf-8"))))[-12:]
        frames = []
        for value in matches:
            date = datetime.strptime(value, "%Y%j%H%M").replace(tzinfo=UTC)
            url = (f"https://cdn.star.nesdis.noaa.gov/GOES{satellite}/ABI/FD/GEOCOLOR/"
                   f"{value}_GOES{satellite}-ABI-FD-GEOCOLOR-1808x1808.jpg")
            frames.append(dict(media=self.media_key(url), observed_at=date.isoformat().replace("+00:00", "Z")))
        if not frames:
            raise ValueError("NOAA viewer no longer exposes the supported frame product")
        url = json.loads((self.cache / "media" / (frames[-1]["media"] + ".json")).read_bytes())["url"]
        return [self.item(source, matches[-1], f"GOES-{satellite} — Earth full disk / GeoColor",
                          "Near-real-time GeoColor product. Daytime true colour transitions to infrared-based night imagery. "
                          "Sequence frames come from the NOAA viewer; imagery may be delayed or interrupted.",
                          url, url, "CIRA / NOAA", observed_at=frames[-1]["observed_at"], frames=frames)]

    async def gibs(self, source):
        root = "https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi"
        body, _ = await self.fetch(root + "?SERVICE=WMS&REQUEST=GetCapabilities&VERSION=1.3.0")
        name = "MODIS_Terra_CorrectedReflectance_TrueColor"
        ns = {"w": "http://www.opengis.net/wms"}
        layer = next((layer for layer in xml(body).findall(".//w:Layer", ns)
                      if layer.findtext("w:Name", namespaces=ns) == name), None)
        if layer is None:
            raise ValueError("GIBS layer unavailable")
        dimension = next((d for d in layer.findall("w:Dimension", ns) if d.attrib.get("name") == "time"), None)
        if dimension is None:
            raise ValueError("GIBS composite time unavailable")
        # The advertised default can be tomorrow and return an empty raster. Select a
        # complete UTC day within a published interval, and label it as a requested day.
        latest = datetime.now(UTC).date() - timedelta(days=1)
        candidates = []
        for interval in (dimension.text or "").split(","):
            parts = interval.strip().split("/")
            if not parts[0]:
                continue
            if len(parts) > 2 and parts[2] != "P1D":
                raise ValueError("Unsupported GIBS composite interval")
            start = datetime.strptime(parts[0], "%Y-%m-%d").date()
            end = datetime.strptime(parts[1], "%Y-%m-%d").date() if len(parts) > 1 else start
            if start <= latest:
                candidates.append(min(end, latest))
        if not candidates:
            raise ValueError("No completed GIBS date advertised")
        day = max(candidates).isoformat()
        def image(width):
            return root + "?" + urlencode(dict(SERVICE="WMS", REQUEST="GetMap", VERSION="1.1.1", LAYERS=name,
                       STYLES="", SRS="EPSG:4326", BBOX="-180,-90,180,90", WIDTH=width, HEIGHT=width // 2,
                       FORMAT="image/jpeg", TIME=day))
        return [self.item(source, day, "Earth — MODIS Terra true-colour composite",
                          "Global daily composite; orbital gaps and cloud cover are expected. "
                          "Requested composite day is not a single observation instant; coverage can have gaps.", image(512), image(1536),
                          "NASA EOSDIS GIBS / MODIS Terra", time_label="Requested composite day: " + day + " (UTC day; not an observation instant)")]

    async def telescope(self, source):
        site = "https://esawebb.org" if source["id"] == "webb" else "https://esahubble.org"
        body, _ = await self.fetch(site + "/images/feed/")
        records = xml(body).findall("./channel/item")[:8]
        async def normalize(row):
            try:
                if re.search(r"artist|illustration", row.findtext("title", ""), re.I):
                    return None
                page = row.findtext("link", "")
                if urlsplit(page).hostname != urlsplit(site).hostname or not safe_url(page):
                    return None
                enclosure = row.find("enclosure")
                if enclosure is None or enclosure.attrib.get("type") != "image/jpeg":
                    return None
                full = enclosure.attrib["url"]
                description = row.findtext("description", "")
                preview = re.search(r'<img[^>]+src=[\"\']([^\"\']+)', description)
                details, _ = await self.fetch(page)
                credit = re.search(r'<div class="credit">(.*?)</div>', details.decode("utf-8"), re.S)
                if not credit:  # Respect the provider's mandatory full credit line.
                    return None
                released = parsedate_to_datetime(row.findtext("pubDate")).astimezone(UTC).isoformat().replace("+00:00", "Z")
                return self.item(source, page.rstrip("/").split("/")[-1], row.findtext("title"), description,
                                 html.unescape(preview.group(1)) if preview else full, full, credit.group(1),
                                 provider_url=page, released_at=released,
                                 time_label="Released UTC: " + released + "; observation time not supplied by feed")
            except (httpx.HTTPError, ValueError, KeyError, TypeError, TimeoutError):
                return None
        items = [item for item in await asyncio.gather(*(normalize(row) for row in records)) if item]
        if not items:
            raise ValueError("No credited release images available")
        return items

    async def library(self, source):
        body, _ = await self.fetch("https://images-api.nasa.gov/search?" + urlencode(
            dict(q="nebula", media_type="image", page_size=12)))
        items = []
        for row in json.loads(body)["collection"]["items"][:12]:
            data = row["data"][0]
            if re.search(r"artist|illustration", data.get("title", ""), re.I):
                continue
            links = row.get("links", [])
            preview = next((link["href"] for link in links if link.get("rel") == "preview"), None)
            if not preview:
                continue
            full = next((link["href"] for link in links if link.get("rel") == "canonical"), preview)
            identifier = data["nasa_id"]
            items.append(self.item(source, identifier, data["title"], data.get("description_508") or data.get("description"),
                                   preview, full, data.get("secondary_creator") or data.get("photographer") or
                                   ("NASA / " + data.get("center", "Image and Video Library") + "; full credit on provider page"),
                                   provider_url="https://images.nasa.gov/details/" + identifier,
                                   released_at=None, time_label="Library asset date: " + data.get("date_created", "not supplied") +
                                   "; observation time not supplied"))
        return items

    def read_cache(self, path, limit=MAX_METADATA):
        try:
            if path.stat().st_size > limit:
                return None
            result = json.loads(path.read_bytes())
            return result if isinstance(result, dict) else None
        except (OSError, ValueError):
            return None

    async def provider(self, source):
        async with self.locks[source["id"]]:
            path = self.cache / (source["id"] + ".json")
            cached = await asyncio.to_thread(self.read_cache, path)
            try:
                age = time.time() - float(cached["epoch"]) if cached else float("inf")
                if cached and (not isinstance(cached.get("items"), list) or not cached["items"]
                               or not all(isinstance(item, dict) for item in cached["items"]) or not -60 <= age <= 30 * 86400):
                    cached = None
            except (ValueError, TypeError, KeyError):
                cached, age = None, float("inf")
            if cached and age < source["ttl"]:
                return {**cached, "stale": False, "error": ""}
            if self.failed.get(source["id"], 0) > time.monotonic():
                return {**(cached or {"items": [], "fetched_at": None}), "stale": True,
                        "error": "Provider unavailable; retry after one minute. Cached observations may be old."}
            try:
                adapter = (self.epic if source["id"] == "epic" else self.goes if source["id"].startswith("goes-")
                           else self.gibs if source["id"] == "gibs" else self.telescope if source["id"] in ("webb", "hubble")
                           else self.library)
                async with asyncio.timeout(55):
                    items = await adapter(source)
                if not items:
                    raise ValueError("Empty provider result")
                result = {"items": items, "fetched_at": stamp(), "epoch": time.time()}
                await asyncio.to_thread(atomic, path, json.dumps(result).encode())
                return {**result, "stale": False, "error": ""}
            except (httpx.HTTPError, ValueError, KeyError, TypeError, IndexError, StopIteration,
                    ET.ParseError, OSError, TimeoutError):
                self.failed[source["id"]] = time.monotonic() + 60
                if cached and age > 30 * 86400:
                    cached = None
                return {**(cached or {"items": [], "fetched_at": None}), "stale": True,
                        "error": "Provider unavailable or format changed. Showing cached data if available; retry after one minute."}

    async def catalog(self, selected="all"):
        sources = [source for source in SOURCES if selected == "all" or source["id"] == selected]
        active = [source for source in sources if not source.get("pending")]
        results = await asyncio.gather(*(self.provider(source) for source in active))
        status = [{**source, "status": "pending", "error": source["pending"], "stale": False, "fetched_at": None}
                  for source in sources if source.get("pending")]
        items = []
        for source, result in zip(active, results):
            status.append({**source, **{k: v for k, v in result.items() if k not in ("items", "epoch")},
                           "status": "cached" if result["stale"] and result["items"] else
                           "unavailable" if result["stale"] else "available"})
            items.extend({**item, "stale": result["stale"], "fetched_at": result["fetched_at"]} for item in result["items"])
        await asyncio.to_thread(self.prune)
        return dict(items=items, sources=status, fetched_at=stamp())

    def prune(self):
        # Bound disk use, retaining mappings for recent favorites; old cached favorites remain viewable on tablet.
        folder = self.cache / "media"
        def entries(pattern):
            rows = []
            for path in folder.glob(pattern):
                try:
                    rows.append((path.stat(), path))
                except OSError:
                    pass
            return sorted(rows, key=lambda row: row[0].st_mtime, reverse=True)
        total = 0
        for index, (stat, path) in enumerate(entries("*.bin")):
            total += stat.st_size
            if total > 128 * 1024 * 1024 or index >= 512:
                path.unlink(missing_ok=True)
        for _, path in entries("*.json")[2048:]:
            path.unlink(missing_ok=True)

    async def media(self, key):
        mapping = await asyncio.to_thread(self.read_cache, self.cache / "media" / (key + ".json"), 4096)
        if not mapping or not safe_url(mapping.get("url", "")):
            return None
        path = self.cache / "media" / (key + ".bin")
        # Coalesce concurrent requests for the same key; bound all upstream work globally.
        async with self.media_locks[int(key[:2], 16) % len(self.media_locks)]:
            try:
                if path.stat().st_size <= MAX_MEDIA:
                    data = await asyncio.to_thread(path.read_bytes)
                    return self.image(data)
            except OSError:
                pass
            data, _ = await self.fetch(mapping["url"], MAX_MEDIA)
            result = self.image(data)
            if not result:
                raise ValueError("Provider did not return JPEG or PNG")
            await asyncio.to_thread(atomic, path, data)
            await asyncio.to_thread(self.prune)
            return result

    @staticmethod
    def image(data):
        if data.startswith(b"\xff\xd8\xff"):
            return data, "image/jpeg"
        if data.startswith(b"\x89PNG\r\n\x1a\n"):
            return data, "image/png"
        return None


def install_observatory_routes(app, service, identity):
    @app.exception_handler(ObservatoryRateLimit)
    async def rate_error(request, error):
        return JSONResponse({"error": {"code": "observatory_rate_limit", "message": "Observatory rate limit reached. Retry after one minute."}},
                            429, headers={"Retry-After": "60", "Cache-Control": "no-store"})

    async def authorized(request, media=False):
        terminal = await identity(request)
        if not service.limit(str(terminal), media):
            raise ObservatoryRateLimit

    @app.get("/v1/observatory/sources")
    async def sources(request: Request):
        await authorized(request)
        return {"sources": SOURCES}

    @app.get("/v1/observatory/catalog")
    async def catalog(request: Request, source: str = "all"):
        await authorized(request)
        if source != "all" and source not in {item["id"] for item in SOURCES}:
            return JSONResponse({"error": {"code": "unknown_source", "message": "Choose an observatory source."}}, 404)
        return JSONResponse(await service.catalog(source), headers={"Cache-Control": "no-store"})

    @app.get("/v1/observatory/media/{key}")
    async def media(request: Request, key: str):
        await authorized(request, True)
        if not re.fullmatch(r"[a-f0-9]{64}", key):
            return Response(status_code=404)
        try:
            # Include both queueing and retries in the public route's time budget.
            async with asyncio.timeout(35):
                result = await service.media(key)
            if result:
                data, content_type = result
                return Response(data, media_type=content_type, headers={"Cache-Control": "private, max-age=86400",
                                                                        "X-Content-Type-Options": "nosniff"})
            return Response(status_code=404)
        except (httpx.HTTPError, OSError, ValueError, TimeoutError):
            return JSONResponse({"error": {"code": "image_unavailable", "message": "Provider image unavailable or exceeds the 12 MiB limit."}}, 503)
