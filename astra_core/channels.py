"""Shared Plex programme clock. Only metadata is read until Cinema tunes a title."""
import asyncio
import base64
import hashlib
import json
import random
import re
import sqlite3
import time
from bisect import bisect_right
from collections import defaultdict, deque
from datetime import datetime, timedelta
from itertools import accumulate
from typing import Literal
from zoneinfo import ZoneInfo

import httpx
from fastapi import Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .plex import media_item, plex_client, plex_playback_config


class Rule(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=80)
    number: int = Field(ge=1, le=99999)
    logo: str = Field(default="", max_length=33000)
    match: str = Field(default="", max_length=200)
    kind: Literal["all", "movie", "episode"] = "all"
    ratings: str = Field(default="", max_length=200)
    exclude: str = Field(default="", max_length=300)
    month: int = Field(default=0, ge=0, le=12)
    block: str = Field(default="", max_length=150)
    hour: int = Field(default=18, ge=0, le=23)
    hours: int = Field(default=3, ge=1, le=24)
    date: str = ""
    marathon: bool = False
    children: bool = False
    enabled: bool = True

    @model_validator(mode="after")
    def validate_schedule(self):
        if self.date:
            datetime.strptime(self.date, "%Y-%m-%d")
        if self.logo:
            if not self.logo.startswith("data:image/png;base64,") or not base64.b64decode(
                    self.logo[22:], validate=True).startswith(b"\x89PNG\r\n\x1a\n"):
                raise ValueError("Invalid logo")
        return self


class Edit(BaseModel):
    op: Literal["save", "delete", "reset", "regenerate"]
    key: str = Field(default="", pattern=r"^(?:[ac][a-f0-9]{16})?$")
    rule: Rule | None = None


def tags(row, field):
    return [t["tag"] for t in row.get(field, []) if t.get("tag")]


async def catalog():
    origin, token = plex_playback_config()
    result = {}
    async with asyncio.timeout(120), plex_client(origin, token) as client:
        async def scan(key, kind):
            offset = 0
            while True:
                resp = await client.get(f"/library/sections/{key}/all", params={"type": kind},
                                        headers={"X-Plex-Container-Start": str(offset),
                                                 "X-Plex-Container-Size": "300"})
                resp.raise_for_status()
                page = resp.json()["MediaContainer"]
                rows = page.get("Metadata", [])
                for row in rows:
                    yield row
                offset += len(rows)
                if not rows or offset >= page.get("totalSize", offset):
                    break

        sections = await client.get("/library/sections")
        sections.raise_for_status()
        for section in sections.json()["MediaContainer"].get("Directory", []):
            key = str(section.get("key"))
            if not key.isdigit() or section.get("type") not in ("movie", "show"):
                continue
            shows = {}
            if section["type"] == "show":
                async for row in scan(key, 2):
                    shows[str(row["ratingKey"])] = row
            async for row in scan(key, 4 if section["type"] == "show" else 1):
                item = media_item(row, token)
                if not item or (item["duration"] or 0) < 60000 or item["type"] not in ("movie", "episode"):
                    continue
                parent = shows.get(str(row.get("grandparentRatingKey")), {})
                series = str(row.get("grandparentTitle") or parent.get("title") or "").replace(token, "")
                rating = str(row.get("contentRating") or parent.get("contentRating") or "").replace(token, "")
                groups = {"Movies" if item["type"] == "movie" else "TV Shows"}
                year = item["year"] or parent.get("year")
                if year:
                    groups.add(f"{year // 10 * 10}s")
                    if year < 1980:
                        groups.add("Classics")
                for entry in (row, parent):
                    for genre in tags(entry, "Genre"):
                        groups.add({"Science Fiction": "Sci-Fi", "Animation": "Cartoons",
                                    "Documentary": "Documentaries"}.get(genre, genre))
                    groups.update(tags(entry, "Collection"))
                if series:
                    groups.add(series)
                    item["name"] = f"{series}  S{item['season'] or 0} E{item['episode'] or 0} · {item['name']}"
                elif ":" in item["name"]:
                    groups.add(item["name"].split(":")[0])
                if rating.upper() in SAFE:
                    groups.add("Kids")
                item.update(rating=rating, series=series, groups=sorted(g[:80] for g in groups if g.strip() and token not in g))
                result[item["id"]] = item
    return result


SAFE = {"G", "TV-Y", "TV-Y7", "TV-G"}


def terms(value):
    return [s.strip().casefold() for s in value.split(",") if s.strip()]


def matches(item, rule, child=False):
    if child and (not rule.children or item["rating"].upper() not in SAFE):
        return False
    if rule.kind != "all" and item["type"] != rule.kind:
        return False
    if rule.ratings and item["rating"].casefold() not in terms(rule.ratings):
        return False
    text = " ".join([item["name"], *item["groups"]]).casefold()
    return not any(t in text for t in terms(rule.exclude)) and (
        not rule.match or any(t in text for t in terms(rule.match)))


def rotation(items, seed, marathon=False):
    ordered = sorted(items, key=lambda i: (i["year"] or 0, i["aired"], i["name"], i["id"]))
    if marathon:
        return ordered
    queues = defaultdict(deque)
    for item in sorted(ordered, key=lambda i: (i["season"] or 0, i["episode"] or 0)):
        queues[item["series"] or item["id"]].append(item)
    active = list(queues.values())
    random.Random(seed).shuffle(active)
    result = []
    while active:
        result.extend(q.popleft() for q in active)
        active = [q for q in active if q]
    return result


def schedule(pool, rule, seed, now, zone):
    # Anchor normal rotation in Unix time. Each timed block starts at its first title.
    base = rotation(pool, seed)
    ends = list(accumulate(i["duration"] for i in base))
    blocks = []
    if rule.block or rule.marathon:
        special = rotation([i for i in pool if (not rule.marathon or i["type"] == "movie")
                            and (not rule.block or any(t in " ".join([i["name"], *i["groups"]]).casefold()
                                                       for t in terms(rule.block)))], seed, rule.marathon)
        if special:
            for day in (-1, 0, 1):
                local = datetime.fromtimestamp(now / 1000, zone) + timedelta(days=day)
                if rule.date and local.date().isoformat() != rule.date:
                    continue
                start = int(local.replace(hour=rule.hour, minute=0, second=0, microsecond=0).timestamp()*1000)
                blocks.append((start, start + rule.hours*3600000, special,
                               list(accumulate(i["duration"] for i in special))))
    slots = []
    cursor = now
    while cursor < now + 10800000 or len(slots) < 2:
        low, high, sequence, totals, anchor = 0, 10**15, base, ends, 0
        for a, b, seq, durations in blocks:
            if a <= cursor < b:
                low, high, sequence, totals, anchor = a, b, seq, durations, a
                break
            if b <= cursor:
                low = b
            elif a > cursor:
                high = a
                break
        phase = (cursor - anchor) % totals[-1]
        idx = bisect_right(totals, phase)
        item = sequence[idx]
        end = min(high, cursor + totals[idx] - phase)
        start = cursor - (phase - (totals[idx-1] if idx else 0))
        slots.append(dict(id=item["id"], start=max(start, low), offset=max(0, low-start), end=end))
        cursor = end
    return slots


class Channels:
    def __init__(self, path, zone):
        self.path, self.zone = path, ZoneInfo(str(zone))
        self.items, self.updated, self.error = {}, 0, False
        self.lock = asyncio.Lock()
        self.task = None
        self.cached = None

    async def refresh(self):
        try:
            items = await catalog()
            self.items, self.error = items, False
            self.cached = None
        except (httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError, AttributeError, RuntimeError):
            self.error = True
        finally:
            self.updated = time.monotonic()

    def build(self, items, edit, admin, child, now):
        groups = defaultdict(list)
        for item in items.values():
            for name in item["groups"]:
                groups[name].append(item)
        featured = ["Movies", "TV Shows", "Horror", "Comedy", "Action", "Sci-Fi", "Classics",
                    "Cartoons", "Kids", "Documentaries"]
        names = sorted(groups, key=lambda n: (featured.index(n) if n in featured else 99, n))
        auto = {"a"+hashlib.sha256(n.encode()).hexdigest()[:16]: n for n in names}
        with sqlite3.connect(self.path) as db:
            db.execute("CREATE TABLE IF NOT EXISTS rules (key TEXT PRIMARY KEY, value TEXT)")
            saved = dict(db.execute("SELECT key,value FROM rules"))
            generation = int(saved.pop("generation", "0"))
            numbers = {k: Rule.model_validate_json(v).number for k,v in saved.items() if v}
            if edit:
                key = edit.key
                if key and key not in auto and key not in saved:
                    raise ValueError("Unknown channel")
                if edit.op == "regenerate":
                    generation += 1
                    db.execute("REPLACE INTO rules VALUES ('generation',?)", (str(generation),))
                elif edit.op == "save" and edit.rule:
                    key = key or "c"+hashlib.sha256(str(time.time_ns()).encode()).hexdigest()[:16]
                    if any(v == edit.rule.number and k != key for k,v in numbers.items()):
                        raise ValueError("Channel number already saved")
                    numbers[key] = edit.rule.number
                    saved[key] = edit.rule.model_dump_json()
                    db.execute("REPLACE INTO rules VALUES (?,?)", (key, saved[key]))
                elif key and edit.op in ("delete", "reset"):
                    saved.pop(key, None)
                    numbers.pop(key, None)
                    db.execute("DELETE FROM rules WHERE key=?", (key,))
                    if key.startswith("a") and edit.op == "delete":
                        saved[key] = None
                        db.execute("INSERT INTO rules VALUES (?,NULL)", (key,))
                else:
                    raise ValueError("Choose a channel and action")
        used = set(numbers.values())
        rows, titles = [], {}
        number = 100
        for key in dict.fromkeys([*auto, *saved]):
            name = auto.get(key)
            if key in saved and not saved[key]:
                if admin:
                    rows.append(dict(key=key, deleted=True, name=name or key))
                continue
            if key in saved:
                rule = Rule.model_validate_json(saved[key])
            else:
                while number in used:
                    number += 1
                rule = Rule(name=name, number=number)
                number += 1
            if not admin and (not rule.enabled or (child and not rule.children)):
                continue
            source = groups.get(name, []) if key.startswith("a") else items.values()
            pool = [i for i in source if matches(i, rule, child)]
            active = rule.enabled and (not rule.month or rule.month == datetime.fromtimestamp(now/1000, self.zone).month)
            if not admin and (not active or not pool):
                continue
            slots = schedule(pool, rule, key+str(generation), now, self.zone) if pool and active else []
            for slot in slots:
                item = items[slot["id"]]
                titles[item["id"]] = {f:item[f] for f in ("name","id","type","duration","rating","artwork_url","year")}
                titles[item["id"]]["summary"] = item["summary"][:420]
            row = dict(key=key, name=rule.name, number=rule.number, logo=rule.logo, slots=slots)
            if admin:
                row.update(rule=rule.model_dump(), count=len(pool), group=name)
            rows.append(row)
        return dict(now=now, channels=sorted(rows, key=lambda r:r.get("number", 100000)),
                    titles=titles, zone=str(self.zone))

    async def guide(self, edit=None, admin=False, child=False):
        async with self.lock:
            if edit and edit.op == "regenerate":
                if self.task and not self.task.done():
                    await asyncio.shield(self.task)
                await self.refresh()
                if self.error:
                    raise ValueError("Plex refresh failed. Guide retained.")
            elif not self.updated or time.monotonic()-self.updated > (60 if self.error else 1800):
                if not self.task or self.task.done():
                    self.task = asyncio.create_task(self.refresh())
                if not self.items:
                    await asyncio.wait([self.task], timeout=6)
            if edit:
                self.cached = None
            items = self.items
            now = int(time.time()*1000)
            if not admin and not child and self.cached and 0 <= now-self.cached["now"] < 30000:
                return {**self.cached, "now": now, "status": "unavailable" if self.error else "ok"}
            result = await asyncio.to_thread(self.build, items, edit, admin, child, now)
            result["now"] = int(time.time()*1000)
            if not admin and not child and items is self.items and self.updated and items:
                self.cached = result
            result["status"] = "unavailable" if self.error else "loading" if not self.updated else "ok"
            return result


def install_channels(app, path, zone, identity, require, read_json, ApiError, headers):
    service = Channels(path, zone)

    @app.get("/v1/media/plex/channels")
    async def guide(request: Request):
        terminal = await identity(request)
        junior = getattr(app.state, "junior", None)
        if not junior or await asyncio.to_thread(junior.get_mode, terminal) == "kids":
            raise ApiError(403, "restricted", "Channels is unavailable in Kids Mode.")
        return JSONResponse(await service.guide(), headers={"Cache-Control":"no-store"})

    @app.get("/nexus-api/channels", include_in_schema=False)
    @app.post("/nexus-api/channels", include_in_schema=False)
    async def manage(request: Request):
        await require(request)
        edit = await read_json(request, Edit, 48000) if request.method == "POST" else None
        try:
            return JSONResponse(await service.guide(edit, admin=True), headers=headers)
        except ValueError as exc:
            raise ApiError(422, "channels", str(exc)) from None
