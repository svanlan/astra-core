"""Authenticated Music Assistant bridge for search, playlists, speaker control, and tablet playback."""
import asyncio
from collections import OrderedDict, deque
from datetime import datetime
import hashlib
import logging
import random
import re
import secrets
import time
from urllib.parse import quote

import httpx
from fastapi import Request
from fastapi.responses import JSONResponse, Response, StreamingResponse
from pydantic import BaseModel, Field

from .audio_endpoints import RoomList
from .infrastructure import configured_endpoint

LOG = logging.getLogger("astra_core.music")


class PlayRequest(BaseModel):
    uri: str = Field(min_length=3, max_length=500)
    title: str = Field(default="", max_length=200)
    artist: str = Field(default="", max_length=200)
    player_id: str = Field(default="tablet", max_length=200)
    rooms: RoomList | None = None
    media_type: str = Field(default="", max_length=40)
    shuffle: bool = False
    start_index: int = Field(default=0, ge=0, le=500)


class TicketRequest(BaseModel):
    uri: str = Field(min_length=3, max_length=500)
    title: str = Field(default="", max_length=200)
    artist: str = Field(default="", max_length=200)
    player_id: str = Field(default="tablet", max_length=200)


class ControlRequest(BaseModel):
    player_id: str = Field(min_length=1, max_length=200)
    command: str = Field(pattern=r"^(play_pause|next|previous|stop|volume_set)$")
    volume_level: int | None = Field(default=None, ge=0, le=100)


LOVELINE_HOST = "104-248-57-128" + ".sslip.io"
LOVELINE_URL = "https://" + LOVELINE_HOST + "/stream"
LOVELINE_STATUS_URL = "https://" + LOVELINE_HOST + "/status-json.xsl"


class LovelinePlayRequest(BaseModel):
    offset_seconds: float = Field(default=0.0, ge=0.0, le=3600.0)


def _parse_loveline_metadata(title: str, description: str = ""):
    text = f"{title} {description}".strip()
    episode_date = ""
    aired_label = ""
    patterns = (
        (r"\b((?:19|20)\d{2})[-/.](\d{1,2})[-/.](\d{1,2})\b", "ymd"),
        (r"(?<!\d)((?:199\d|20[0-2]\d))(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])(?!\d)", "ymd_compact"),
        (r"\b(\d{1,2})[-/.](\d{1,2})[-/.]((?:19|20)\d{2})\b", "mdy"),
        (r"\b(9\d|0\d|1\d)[-.](\d{1,2})[-.](\d{1,2})\b", "y2md"),
        (r"\b(\d{1,2})[-/.](\d{1,2})[-/.](\d{2})\b", "mdy2"),
        (r"\b((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2},?\s+(?:19|20)\d{2})\b", "text"),
        (r"\b(\d{1,2}[-\s]+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?[-\s]+(?:19|20)\d{2})\b", "dmy_text"),
    )
    for pattern, kind in patterns:
        m = re.search(pattern, text, re.I)
        if not m:
            continue
        try:
            dt = None
            if kind in ("ymd", "ymd_compact"):
                dt = datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            elif kind == "mdy":
                dt = datetime(int(m.group(3)), int(m.group(1)), int(m.group(2)))
            elif kind == "y2md":
                yy = int(m.group(1))
                year = 1900 + yy if yy >= 90 else 2000 + yy
                dt = datetime(year, int(m.group(2)), int(m.group(3)))
            elif kind == "mdy2":
                yy = int(m.group(3))
                year = 1900 + yy if yy >= 90 else 2000 + yy
                dt = datetime(year, int(m.group(1)), int(m.group(2)))
            elif kind == "text":
                cleaned = re.sub(r"\s+", " ", m.group(1).replace(",", "").replace(".", "").replace("Sept ", "Sep "))
                for fmt in ("%B %d %Y", "%b %d %Y"):
                    try:
                        dt = datetime.strptime(cleaned, fmt)
                        break
                    except ValueError:
                        dt = None
            else:
                cleaned = re.sub(r"[-\s]+", " ", m.group(1).replace(",", "").replace(".", "").replace("Sept ", "Sep "))
                for fmt in ("%d %B %Y", "%d %b %Y"):
                    try:
                        dt = datetime.strptime(cleaned, fmt)
                        break
                    except ValueError:
                        dt = None
            if dt is None:
                continue
            episode_date = dt.strftime("%Y-%m-%d")
            aired_label = dt.strftime("%B %d, %Y").replace(" 0", " ")
            break
        except ValueError:
            continue
    if not aired_label:
        ym_mon = re.search(r"\b((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+(?:199\d|20[0-2]\d))\b", text, re.I)
        if ym_mon:
            cleaned = re.sub(r"\s+", " ", ym_mon.group(1).replace(".", "").replace("Sept ", "Sep "))
            for fmt in ("%B %Y", "%b %Y"):
                try:
                    dt = datetime.strptime(cleaned, fmt)
                    episode_date = dt.strftime("%Y-%m")
                    aired_label = dt.strftime("%B %Y")
                    break
                except ValueError:
                    pass
    if not aired_label:
        ym = re.search(r"\b((?:199\d|200\d|201\d))\b", text)
        if ym:
            episode_date = ym.group(1)
            aired_label = f"Originally aired in {ym.group(1)}"
    return episode_date, aired_label


def _find_icestats_fields(node):
    found = {}
    if isinstance(node, dict):
        for k, v in node.items():
            kl = str(k).lower()
            if isinstance(v, (str, int, float)) and str(v).strip():
                if kl in ("title", "yp_currently_playing", "song", "songtitle", "artist", "server_name",
                          "server_description", "genre", "bitrate", "listeners", "artwork", "stream_art", "logo"):
                    found.setdefault(kl, str(v).strip())
            elif isinstance(v, (dict, list)):
                sub = _find_icestats_fields(v)
                for sk, sv in sub.items():
                    found.setdefault(sk, sv)
    elif isinstance(node, list):
        for item in node:
            sub = _find_icestats_fields(item)
            for sk, sv in sub.items():
                found.setdefault(sk, sv)
    return found


class _LovelineBuffer:
    def __init__(self, register_art_fn, max_seconds: float = 3600.0):
        self.max_seconds = max_seconds
        self.register_art = register_art_fn
        self.chunks = deque()  # (mono_ts, bytes)
        self.cond = asyncio.Condition()
        self.ready = asyncio.Event()
        self.task = None
        self.last_access = 0.0
        self.content_type = "audio/mpeg"
        self.icy_name = "Loveline"
        self.icy_description = ""
        self.icy_genre = ""
        self.bitrate = ""
        self.raw_title = ""
        self.episode_date = ""
        self.aired_label = ""
        self.listeners = None
        self.artwork_key = ""
        self._art_lookup_done = False
        self.connected = False
        self.error = ""

    def buffered_seconds(self) -> float:
        if len(self.chunks) < 2:
            return 0.0
        return max(0.0, self.chunks[-1][0] - self.chunks[0][0])

    def _update_title(self, raw_title: str):
        cleaned = raw_title.strip()
        if not cleaned:
            return
        changed = cleaned != self.raw_title
        self.raw_title = cleaned
        ep_date, aired = _parse_loveline_metadata(cleaned, f"{self.icy_name} {self.icy_description}")
        if changed or ep_date:
            self.episode_date = ep_date
            self.aired_label = aired
        if changed:
            LOG.info("Loveline metadata: title=%r desc=%r -> date=%r", cleaned, self.icy_description, aired)

    def metadata(self) -> dict:
        self.last_access = time.monotonic()
        return {
            "status": "connected" if self.connected else ("buffering" if self.task and not self.task.done() else "idle"),
            "connected": self.connected,
            "error": self.error,
            "stream_title": self.raw_title or self.icy_name or "Loveline Stream",
            "icy_name": self.icy_name,
            "icy_description": self.icy_description,
            "icy_genre": self.icy_genre,
            "bitrate": self.bitrate,
            "episode_date": self.episode_date,
            "originally_aired": self.aired_label,
            "artwork_key": self.artwork_key,
            "buffered_seconds": round(self.buffered_seconds(), 1),
            "content_type": self.content_type,
            "listeners": self.listeners,
        }

    def ensure_running(self):
        self.last_access = time.monotonic()
        if self.task is None or self.task.done():
            self.task = asyncio.create_task(self._run())

    async def _ensure_artwork(self):
        if self.artwork_key or self._art_lookup_done:
            return
        self._art_lookup_done = True
        try:
            async with httpx.AsyncClient(timeout=6, follow_redirects=True, trust_env=False) as client:
                r = await client.get("https://itunes.apple.com/search", params={"term": "Loveline", "media": "podcast", "limit": 5})
                if r.status_code == 200:
                    for item in (r.json().get("results") or []):
                        art = str(item.get("artworkUrl600") or item.get("artworkUrl100") or "").strip()
                        if art.startswith("https://") or art.startswith("http://"):
                            self.artwork_key = self.register_art(art, False)
                            break
        except Exception:
            pass

    async def _poll_status_json(self):
        try:
            async with httpx.AsyncClient(timeout=5, follow_redirects=True, trust_env=False) as client:
                r = await client.get(LOVELINE_STATUS_URL)
                title = ""
                if r.status_code == 200:
                    data = r.json()
                    src = (data.get("icestats") or {}).get("source")
                    if isinstance(src, list):
                        src = next((s for s in src if isinstance(s, dict) and str(s.get("listenurl", "")).endswith("/stream")), src[0] if src else None)
                    fields = _find_icestats_fields(src if isinstance(src, dict) else data)
                    if fields.get("server_name"):
                        self.icy_name = fields["server_name"][:160]
                    if fields.get("server_description"):
                        self.icy_description = fields["server_description"][:240]
                    if fields.get("genre"):
                        self.icy_genre = fields["genre"][:100]
                    if fields.get("bitrate"):
                        self.bitrate = fields["bitrate"][:20]
                    if fields.get("listeners"):
                        try:
                            self.listeners = int(float(fields["listeners"]))
                        except ValueError:
                            pass
                    art = fields.get("artwork") or fields.get("stream_art") or fields.get("logo") or ""
                    if art.startswith("http://") or art.startswith("https://"):
                        self.artwork_key = self.register_art(art, False)
                    title = (fields.get("title") or fields.get("yp_currently_playing") or fields.get("song") or fields.get("songtitle") or "").strip()
                    if fields.get("artist") and title and fields["artist"].lower() not in title.lower():
                        title = f"{fields['artist']} - {title}"
                if not title:
                    for path in ("/currentsong?sid=1", "/7.html"):
                        try:
                            sr = await client.get("https://" + LOVELINE_HOST + path)
                            if sr.status_code == 200 and sr.text.strip():
                                txt = sr.text.strip()
                                if path == "/7.html":
                                    m = re.search(r"<body>(.*?)</body>", txt, re.I | re.S)
                                    csv_line = (m.group(1) if m else txt).strip()
                                    parts = csv_line.split(",", 6)
                                    if len(parts) >= 7 and parts[6].strip():
                                        title = parts[6].strip()
                                        break
                                else:
                                    title = txt.splitlines()[0].strip()
                                    break
                        except Exception:
                            pass
                if title:
                    self._update_title(title)
                elif self.icy_description and not self.episode_date:
                    ep_date, aired = _parse_loveline_metadata(self.icy_name, self.icy_description)
                    if ep_date:
                        self.episode_date = ep_date
                        self.aired_label = aired
        except Exception as exc:
            LOG.debug("Loveline status poll error: %s", exc)

    async def _append_audio(self, data: bytes):
        if not data:
            return
        now = time.monotonic()
        async with self.cond:
            self.chunks.append((now, data))
            cutoff = now - self.max_seconds
            while len(self.chunks) > 2 and self.chunks[0][0] < cutoff:
                self.chunks.popleft()
            self.ready.set()
            self.cond.notify_all()

    async def _run(self):
        last_status_poll = 0.0
        asyncio.create_task(self._ensure_artwork())
        while True:
            if time.monotonic() - self.last_access > 7200:
                self.connected = False
                return
            try:
                async with httpx.AsyncClient(timeout=httpx.Timeout(15.0, read=30.0), follow_redirects=True, trust_env=False) as client:
                    async with client.stream("GET", LOVELINE_URL, headers={"Icy-MetaData": "1", "User-Agent": "ASTRA-Core/1.0"}) as resp:
                        if resp.status_code >= 400:
                            self.connected = False
                            self.error = f"Loveline upstream returned HTTP {resp.status_code}."
                            await asyncio.sleep(3)
                            continue
                        self.connected = True
                        self.error = ""
                        ct = resp.headers.get("content-type", "audio/mpeg").split(";", 1)[0].strip()
                        if ct:
                            self.content_type = ct
                        if resp.headers.get("icy-name"):
                            self.icy_name = resp.headers["icy-name"][:160]
                        if resp.headers.get("icy-description"):
                            self.icy_description = resp.headers["icy-description"][:240]
                        if resp.headers.get("icy-genre"):
                            self.icy_genre = resp.headers["icy-genre"][:100]
                        if resp.headers.get("icy-br"):
                            self.bitrate = resp.headers["icy-br"][:20]
                        icy_logo = resp.headers.get("icy-logo", "").strip()
                        if icy_logo.startswith("http://") or icy_logo.startswith("https://"):
                            self.artwork_key = self.register_art(icy_logo, False)
                        metaint = int(resp.headers.get("icy-metaint") or 0)
                        await self._poll_status_json()
                        last_status_poll = time.monotonic()

                        buf = bytearray()
                        need_meta_len = False
                        meta_remaining = 0
                        audio_remaining = metaint
                        meta_buf = bytearray()

                        async for raw in resp.aiter_raw(chunk_size=16384):
                            if time.monotonic() - self.last_access > 7200:
                                self.connected = False
                                return
                            if time.monotonic() - last_status_poll > 15:
                                last_status_poll = time.monotonic()
                                asyncio.create_task(self._poll_status_json())
                            if metaint <= 0:
                                await self._append_audio(raw)
                                continue
                            buf.extend(raw)
                            out_audio = bytearray()
                            pos = 0
                            n = len(buf)
                            while pos < n:
                                if need_meta_len:
                                    meta_remaining = buf[pos] * 16
                                    pos += 1
                                    need_meta_len = False
                                    meta_buf.clear()
                                    if meta_remaining == 0:
                                        audio_remaining = metaint
                                elif meta_remaining > 0:
                                    take = min(meta_remaining, n - pos)
                                    meta_buf.extend(buf[pos:pos + take])
                                    pos += take
                                    meta_remaining -= take
                                    if meta_remaining == 0:
                                        meta_text = bytes(meta_buf).rstrip(b"\x00").decode("utf-8", errors="replace")
                                        m = re.search(r"StreamTitle=(['\"])(.*?)(?:\1;|\1$)", meta_text)
                                        if m and m.group(2).strip():
                                            self._update_title(m.group(2))
                                        audio_remaining = metaint
                                else:
                                    take = min(audio_remaining, n - pos)
                                    out_audio.extend(buf[pos:pos + take])
                                    pos += take
                                    audio_remaining -= take
                                    if audio_remaining == 0:
                                        need_meta_len = True
                            buf.clear()
                            if out_audio:
                                await self._append_audio(bytes(out_audio))
            except asyncio.CancelledError:
                self.connected = False
                raise
            except Exception as exc:
                self.connected = False
                self.error = f"Loveline stream reconnecting ({type(exc).__name__})."
                LOG.warning("Loveline reader error: %s", exc)
                await asyncio.sleep(2)

    async def stream_from(self, offset_seconds: float):
        self.ensure_running()
        try:
            await asyncio.wait_for(self.ready.wait(), timeout=10.0)
        except TimeoutError:
            return
        async with self.cond:
            if not self.chunks:
                return
            latest_ts = self.chunks[-1][0]
            target_ts = latest_ts - max(0.0, offset_seconds)
            start_idx = 0
            for i, (ts, _) in enumerate(self.chunks):
                if ts >= target_ts:
                    start_idx = i
                    break
            else:
                start_idx = max(0, len(self.chunks) - 1)
            snapshot = list(self.chunks)[start_idx:]
            last_sent_ts = snapshot[-1][0]

        first = True
        for _, chunk in snapshot:
            if first:
                first = False
                if "mpeg" in self.content_type:
                    for j in range(len(chunk) - 1):
                        if chunk[j] == 0xFF and (chunk[j + 1] & 0xE0) == 0xE0:
                            chunk = chunk[j:]
                            break
            if chunk:
                yield chunk

        while True:
            self.last_access = time.monotonic()
            async with self.cond:
                while not any(ts > last_sent_ts for ts, _ in self.chunks):
                    await asyncio.wait_for(self.cond.wait(), timeout=25.0)
                pending = [(ts, c) for ts, c in self.chunks if ts > last_sent_ts]
                if pending:
                    last_sent_ts = pending[-1][0]
            for _, chunk in pending:
                yield chunk


async def _ma_config(vault):
    url, token = configured_endpoint("music-assistant", 8095)
    if not url:
        return "", "", "Music Assistant endpoint is not configured."
    if vault:
        try:
            cred = await asyncio.to_thread(vault.resolve, "music-assistant")
            if cred and cred.get("token"):
                token = cred["token"]
        except Exception:
            pass
    if not token:
        return "", "", "Add Music Assistant API token in NEXUS Vault."
    return url, token, None


async def _ma_command(client, url, token, command, args=None):
    reply = await client.post(
        url + "/api",
        headers={"Authorization": "Bearer " + token},
        json={"command": command, "args": args or {}},
    )
    reply.raise_for_status()
    data = reply.json()
    return data.get("result", data) if isinstance(data, dict) else data


def _player_room(player):
    return " ".join(str(player.get("display_name") or player.get("name") or "").split())


def _room_player(players, room):
    matches = [pid for pid, player in players.items()
               if player.get("type", "player") == "player"
               and _player_room(player).casefold() == room.casefold()]
    return matches[0] if len(matches) == 1 and _available(players[matches[0]]) else None


def _members(player):
    members = set(player.get("group_members") or []) | set(player.get("static_group_members") or [])
    if members and player.get("type", "player") == "player":
        # A sync leader is itself an output, unlike a dedicated group queue.
        members.add(player["player_id"])
    return members


def _available(player):
    return player.get("enabled", True) and player.get("available") is True


def _room_queues(players, rooms, preferred=None):
    """Only use an existing group when its entire output set is authorized."""
    outputs, skipped = {}, []
    for room in rooms:
        pid = _room_player(players, room)
        if not pid:
            skipped.append(f"{room}: no unique available Music Assistant player.")
            continue
        outputs[pid] = room

    def safe_output(pid, leader):
        player = players[pid]
        return (not (_members(player) - {pid}) or pid == leader) and all(
            not player.get(key) or player[key] == leader for key in ("synced_to", "active_group"))

    if len(outputs) > 1:
        for pid in sorted(players, key=lambda key: (key != preferred, key)):
            player = players[pid]
            if (_available(player) and _members(player) == set(outputs)
                    and not player.get("synced_to") and not player.get("active_group")
                    and all(safe_output(child, pid) for child in outputs)):
                return {pid: list(outputs.values())}, skipped
    queues = {}
    for pid, room in outputs.items():
        if safe_output(pid, None):
            queues[pid] = [room]
        else:
            skipped.append(f"{room}: player belongs to another group.")
    return queues, skipped


async def _play_speakers(app, source, body, client, url, token):
    async def command(name, args=None):
        result = await _ma_command(client, url, token, name, args)
        if isinstance(result, dict) and ("error" in result or "error_code" in result):
            raise ValueError("Music Assistant rejected the command.")
        return result

    async def play(queue, destinations=None):
        if body.shuffle:
            try:
                await command("player_queues/shuffle", {"queue_id": queue, "shuffle_enabled": True})
            except (httpx.HTTPError, ValueError):
                pass
        if destinations:
            # Shuffle can take time. Never redirect to newly registered recipients.
            relay.eligible(source, "playback")
            current, _ = relay.audio_targets(source, destinations, "playback")
            if current != {tid: room for tid, room in selected.items() if room in destinations}:
                raise ValueError("Room eligibility changed.")
        await command("player_queues/play_media", {"queue_id": queue, "media": [body.uri]})

    rows = await command("players/all")
    if not isinstance(rows, list):
        raise ValueError("Player discovery failed.")
    players = {p["player_id"]: p for p in rows if isinstance(p, dict) and p.get("player_id")}
    # Providers may report a follower before the leader refreshes its member list.
    # Include both directions so an apparently standalone queue cannot reach extra rooms.
    for pid, player in players.items():
        for key in ("synced_to", "active_group"):
            leader = player.get(key)
            if leader in players and leader != pid:
                parent = players[leader]
                players[leader] = {**parent, "group_members": list(_members(parent) | {pid})}
    rooms = body.rooms
    if rooms is None:
        player = players.get(body.player_id)
        if not player:
            raise ValueError("Unknown player.")
        members = _members(player)
        if (not members or members == {body.player_id}) and player.get("type") != "group":
            if player.get("synced_to") or player.get("active_group"):
                raise ValueError("Choose the group instead of a grouped player.")
            await play(body.player_id)
            return JSONResponse({"ok": True, "mode": "speaker", "message": f"Playing {body.title or 'music'} on speaker."})
        # Existing Android clients select a group by its Music Assistant player id.
        if not members or len(members) > 16 or not members <= players.keys():
            raise ValueError("Unknown group membership.")
        rooms = [_player_room(players[pid]) for pid in sorted(members)]
        if not all(rooms) or len({room.casefold() for room in rooms}) != len(rooms):
            raise ValueError("Ambiguous group membership.")

    relay = app.state.relay
    try:
        relay.eligible(source, "playback")
        selected, skipped = relay.audio_targets(source, rooms, "playback")
    except ValueError as exc:
        return JSONResponse({"ok": False, "message": str(exc)}, status_code=409)
    queues, unavailable = _room_queues(players, selected.values(), body.player_id)
    skipped.extend(unavailable)
    results = await asyncio.gather(
        *(play(queue, destinations) for queue, destinations in queues.items()), return_exceptions=True
    )
    delivered = []
    for destinations, result in zip(queues.values(), results):
        if isinstance(result, Exception):
            skipped.extend(f"{room}: playback failed." for room in destinations)
        else:
            delivered.extend(destinations)
    message = "Playing in " + ", ".join(delivered) + "." if delivered else "No rooms started playback."
    if skipped:
        message += " " + " ".join(skipped)
    return JSONResponse({"ok": bool(delivered), "mode": "speaker", "rooms": delivered,
                         "grouped": len(delivered) > 1 and len(queues) == 1,
                         "skipped": skipped, "message": message},
                        status_code=200 if delivered else (502 if queues else 409))


def _parse_uri(uri):
    parts = uri.split("://", 1)
    provider = parts[0] if len(parts) == 2 else ""
    rest = parts[1] if len(parts) == 2 else uri
    item_id = rest.rsplit("/", 1)[-1]
    return provider, item_id


def _mapping_target(row):
    if not isinstance(row, dict):
        return None
    mappings = row.get("provider_mappings") or []
    for preferred in (True, False):
        for m in mappings:
            if not isinstance(m, dict):
                continue
            if preferred and not m.get("available", True):
                continue
            p_inst = str(m.get("provider_instance") or m.get("provider_domain") or "")
            p_id = str(m.get("item_id") or "")
            if p_inst and p_id and p_inst != "library":
                return p_inst, p_id
    return None


async def _resolve_track_target(client, url, token, uri, row=None):
    target = _mapping_target(row)
    if target:
        return target
    provider, item_id = _parse_uri(uri)
    if provider and provider != "library":
        return provider, item_id
    if provider == "library" and item_id:
        try:
            track = await _ma_command(client, url, token, "music/tracks/get_track", {
                "item_id": item_id,
                "provider_instance_id_or_domain": "library",
            })
            target = _mapping_target(track)
            if target:
                return target
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            pass
    return provider, item_id


def _extract_ytmusic_stream(video_id: str):
    import yt_dlp

    opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "format": "bestaudio[ext=m4a]/bestaudio[acodec^=mp4a]/bestaudio/best",
        "extractor_args": {"youtube": {"player_client": ["android_music", "android", "web"]}},
    }
    url = f"https://music.youtube.com/watch?v={video_id}"
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)
    if not isinstance(info, dict):
        raise ValueError("No info returned by yt-dlp")
    stream_url = info.get("url")
    ext = str(info.get("ext") or "m4a").lower()
    headers = {str(k): str(v) for k, v in (info.get("http_headers") or {}).items()}
    if not stream_url:
        for fmt in reversed(info.get("formats") or []):
            if fmt.get("acodec") not in (None, "none") and fmt.get("url"):
                stream_url = fmt["url"]
                ext = str(fmt.get("ext") or "m4a").lower()
                headers = {str(k): str(v) for k, v in (fmt.get("http_headers") or headers).items()}
                break
    if not stream_url:
        raise ValueError("No playable audio URL found")
    mime_map = {"m4a": "audio/mp4", "mp4": "audio/mp4", "mp3": "audio/mpeg", "ogg": "audio/ogg", "opus": "audio/opus", "webm": "audio/webm"}
    return stream_url, headers, mime_map.get(ext, "audio/mp4")


def _extract_yt_id(row, p_inst: str = "", p_id: str = "") -> str:
    if (p_inst.startswith("ytmusic") or p_inst == "youtube") and re.fullmatch(r"[A-Za-z0-9_-]{11}", p_id):
        return p_id
    if isinstance(row, dict):
        target = _mapping_target(row)
        if target and (target[0].startswith("ytmusic") or target[0] == "youtube") and re.fullmatch(r"[A-Za-z0-9_-]{11}", target[1]):
            return target[1]
        prov, item_id = _parse_uri(str(row.get("uri") or ""))
        if (prov.startswith("ytmusic") or prov == "youtube") and re.fullmatch(r"[A-Za-z0-9_-]{11}", item_id):
            return item_id
    return ""


def _image_path_from_obj(obj) -> str:
    if isinstance(obj, str):
        return obj.strip()
    if isinstance(obj, dict):
        return str(obj.get("path") or obj.get("url") or "").strip()
    if isinstance(obj, list):
        for preferred in ("thumb", "poster", "landscape", ""):
            for item in obj:
                if not isinstance(item, dict):
                    continue
                if preferred and str(item.get("type") or "").lower() != preferred:
                    continue
                p = str(item.get("path") or item.get("url") or "").strip()
                if p:
                    return p
    return ""


MAX_TICKETS = 512
TICKET_TTL_SECONDS = 4 * 3600
MAX_TICKETS_PER_TERMINAL = 8
MAX_ACTIVE_STREAMS = 16
MAX_ACTIVE_STREAMS_PER_TERMINAL = 4


class SpeechDucking:
    """Temporary per-output attenuation. Never write a group's master volume."""

    def __init__(self, vault):
        self.vault = vault
        self.lock = asyncio.Lock()
        self.outputs = {}
        self.sessions = {}
        self.failures = 0

    async def _players(self, client, url, token):
        rows = await _ma_command(client, url, token, "players/all")
        if not isinstance(rows, list):
            raise ValueError("Player list unavailable.")
        return {p["player_id"]: p for p in rows if isinstance(p, dict) and p.get("player_id")}

    async def _set(self, client, url, token, pid, level):
        result = await _ma_command(client, url, token, "players/cmd/volume_set",
                                   {"player_id": pid, "volume_level": level})
        if isinstance(result, dict) and ("error" in result or "error_code" in result):
            raise ValueError("Volume change rejected.")

    async def begin(self, session, eligible):
        sid = session["id"]
        if sid in self.sessions:
            return
        stop = asyncio.Event()
        ready = asyncio.Event()
        task = asyncio.create_task(self._run(session, eligible, stop, ready))
        self.sessions[sid] = (stop, task)
        await ready.wait()

    def finish(self, sid):
        if sid in self.sessions:
            stop, task = self.sessions[sid]
            stop.set()
            return task

    async def shutdown(self):
        await asyncio.gather(*(self.finish(sid) for sid in list(self.sessions)))

    async def _run(self, session, eligible, stop, ready):
        sid = session["id"]
        key = None
        try:
            url, token, error = await _ma_config(self.vault)
            if error:
                self.failures += 1
                return
            async with httpx.AsyncClient(timeout=2, trust_env=False) as client:
                try:
                    async with self.lock:
                        players = await self._players(client, url, token)
                        pid = _room_player(players, session["audio_room"])
                        if not pid or stop.is_set() or not eligible():
                            return
                        player = players[pid]
                        key = (url, pid)
                        if key in self.outputs:
                            self.outputs[key]["owners"].add(sid)
                        else:
                            level = player.get("volume_level")
                            playing = any(p.get("playback_state", p.get("state")) == "playing"
                                          and (other == pid or pid in _members(p)
                                               or other in (player.get("active_group"), player.get("synced_to")))
                                          for other, p in players.items())
                            if not playing or type(level) is not int or not 1 < level <= 100:
                                return
                            reduced = max(1, level // 4)
                            # A transport error can occur after the speaker accepted the write.
                            self.outputs[key] = dict(original=level, reduced=reduced, owners={sid}, overridden=False)
                            await self._set(client, url, token, pid, reduced)
                    ready.set()
                    try:
                        await asyncio.wait_for(stop.wait(), max(0, session["expires"] - time.monotonic()))
                    except asyncio.TimeoutError:
                        pass  # Recover even if the terminal never acknowledges completion.
                finally:
                    if key is not None:
                        async with self.lock:
                            state = self.outputs.get(key)
                            if state:
                                state["owners"].discard(sid)
                                if not state["owners"]:
                                    self.outputs.pop(key)
                                    if not state["overridden"]:
                                        await self._restore(client, url, token, pid, state)
        except (httpx.HTTPError, ValueError, TypeError, asyncio.TimeoutError):
            self.failures += 1
        finally:
            ready.set()
            self.sessions.pop(sid, None)

    async def _restore(self, client, url, token, pid, state):
        for attempt in range(3):
            try:
                player = (await self._players(client, url, token)).get(pid)
                if not player or not _available(player) or player.get("volume_level") is None:
                    raise ValueError("Player unavailable.")
                if player.get("volume_level") == state["reduced"]:
                    await self._set(client, url, token, pid, state["original"])
                return
            except (httpx.HTTPError, ValueError):
                if attempt == 2:
                    raise
                await asyncio.sleep(0.2 * (attempt + 1))


def install_music_routes(app, identity, vault=None):
    ducking = app.state.speech_ducking = SpeechDucking(vault)
    tickets = OrderedDict()
    active_streams = {}
    terminal_queues = OrderedDict()
    stream_cache = {}
    stream_locks = {}
    art_registry = {}
    art_cache = {}
    prefetch_sem = asyncio.Semaphore(2)
    prefetch_tasks = set()
    stats = {"expired": 0, "revoked": 0, "failed_streams": 0}

    def _register_art(img_url: str, needs_ma_auth: bool = False) -> str:
        cleaned = (img_url or "").strip()
        if not (cleaned.startswith("http://") or cleaned.startswith("https://")):
            return ""
        key = hashlib.sha256(cleaned.encode("utf-8")).hexdigest()
        if len(art_registry) >= 2048 and key not in art_registry:
            oldest = next(iter(art_registry))
            del art_registry[oldest]
        art_registry[key] = (cleaned, needs_ma_auth)
        return key

    def _artwork_for_row(row, ma_url: str, p_inst: str = "", p_id: str = "") -> str:
        if isinstance(row, dict):
            candidates = [
                _image_path_from_obj((row.get("metadata") or {}).get("images") if isinstance(row.get("metadata"), dict) else None),
                _image_path_from_obj(row.get("image")),
            ]
            album = row.get("album")
            if isinstance(album, dict):
                candidates.append(_image_path_from_obj((album.get("metadata") or {}).get("images") if isinstance(album.get("metadata"), dict) else None))
                candidates.append(_image_path_from_obj(album.get("image")))
            base = ma_url.rstrip("/")
            for raw_path in candidates:
                if not raw_path:
                    continue
                if raw_path.startswith("/"):
                    return _register_art(base + raw_path, True)
                if raw_path.startswith("http://") or raw_path.startswith("https://"):
                    return _register_art(raw_path, bool(base and raw_path.startswith(base)))
        vid = _extract_yt_id(row, p_inst, p_id)
        if vid:
            return _register_art(f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg", False)
        return ""

    loveline = _LovelineBuffer(_register_art)

    def _prune_tickets(now: float):
        expired = [k for k, v in tickets.items() if v["expires_at"] <= now]
        for k in expired:
            del tickets[k]
            stats["expired"] += 1

    def _revoke_ticket(ticket_id: str):
        if ticket_id in tickets:
            del tickets[ticket_id]
            stats["revoked"] += 1

    def _issue_ticket(now, terminal, host, uri, provider="", item_id="", upcoming_yt=()):
        _prune_tickets(now)
        in_use_tickets = {s["ticket"] for s in active_streams.values()}
        terminal_tickets = [k for k, v in tickets.items() if v["terminal"] == terminal and k not in in_use_tickets]
        while len(terminal_tickets) >= MAX_TICKETS_PER_TERMINAL:
            oldest_key = terminal_tickets.pop(0)
            _revoke_ticket(oldest_key)
        if len(tickets) >= MAX_TICKETS:
            return None
        ticket = secrets.token_urlsafe(24)
        tickets[ticket] = {
            "expires_at": now + TICKET_TTL_SECONDS,
            "created_at": now,
            "last_used_at": now,
            "terminal": terminal,
            "host": host,
            "uri": uri,
            "provider": provider,
            "item_id": item_id,
            "upcoming_yt": tuple(upcoming_yt),
            "revoked": False,
        }
        return ticket

    def _diagnostics() -> dict:
        _prune_tickets(time.monotonic())
        by_terminal = {}
        for s in active_streams.values():
            t = s["terminal"] or "unknown"
            by_terminal[t] = by_terminal.get(t, 0) + 1
        return {
            "allocated_tickets": len(tickets),
            "ticket_capacity": MAX_TICKETS,
            "ticket_utilization": round(len(tickets) / MAX_TICKETS, 4),
            "active_streams": len(active_streams),
            "stream_capacity": MAX_ACTIVE_STREAMS,
            "active_streams_by_terminal": by_terminal,
            "expired_tickets": stats["expired"],
            "revoked_tickets": stats["revoked"],
            "failed_streams": stats["failed_streams"],
        }

    async def _shutdown():
        await ducking.shutdown()
        if loveline.task and not loveline.task.done():
            loveline.task.cancel()
            await asyncio.gather(loveline.task, return_exceptions=True)
        for task in list(prefetch_tasks):
            task.cancel()
        if prefetch_tasks:
            await asyncio.gather(*list(prefetch_tasks), return_exceptions=True)
        for stream_info in list(active_streams.values()):
            upstream = stream_info.get("upstream")
            client = stream_info.get("client")
            if upstream is not None:
                try:
                    await upstream.aclose()
                except Exception:
                    pass
            if client is not None:
                try:
                    await client.aclose()
                except Exception:
                    pass
        active_streams.clear()

    app.state.music_diagnostics = _diagnostics
    app.state.music_shutdown = _shutdown

    async def _get_yt_stream(item_id: str, force: bool = False):
        now = time.monotonic()
        cached = None if force else stream_cache.get(item_id)
        if cached and cached[3] > now:
            return cached[0], cached[1], cached[2]
        lock = stream_locks.setdefault(item_id, asyncio.Lock())
        async with lock:
            now = time.monotonic()
            cached = None if force else stream_cache.get(item_id)
            if cached and cached[3] > now:
                return cached[0], cached[1], cached[2]
            stream_url, headers, mime = await asyncio.to_thread(_extract_ytmusic_stream, item_id)
            if len(stream_cache) >= 128:
                oldest = min(stream_cache, key=lambda k: stream_cache[k][3])
                del stream_cache[oldest]
            stream_cache[item_id] = (stream_url, headers, mime, now + 1800)
            return stream_url, headers, mime

    def _schedule_prefetch(item_ids):
        ids = [i for i in item_ids if i and re.fullmatch(r"[A-Za-z0-9_-]{6,32}", i)]
        if not ids:
            return

        async def _worker():
            async with prefetch_sem:
                for vid in ids:
                    try:
                        await _get_yt_stream(vid)
                    except Exception:
                        pass

        task = asyncio.create_task(_worker())
        prefetch_tasks.add(task)
        task.add_done_callback(prefetch_tasks.discard)

    @app.get("/v1/music/diagnostics")
    async def music_diagnostics(request: Request):
        await identity(request)
        return JSONResponse(_diagnostics(), headers={"Cache-Control": "no-store"})

    @app.get("/v1/music/art/{key}")
    async def music_art(request: Request, key: str):
        await identity(request)
        if not re.fullmatch(r"[a-f0-9]{64}", key):
            return Response(status_code=404)
        now = time.monotonic()
        cached = art_cache.get(key)
        if cached and cached[2] > now:
            return Response(content=cached[0], media_type=cached[1], headers={"Cache-Control": "private, max-age=86400"})
        entry = art_registry.get(key)
        if not entry:
            return Response(status_code=404)
        img_url, needs_auth = entry
        headers = {"User-Agent": "ASTRA-Core/1.0"}
        if needs_auth:
            _, token, err = await _ma_config(vault)
            if err:
                return Response(status_code=502)
            headers["Authorization"] = "Bearer " + token
        try:
            async with httpx.AsyncClient(timeout=10, follow_redirects=True, trust_env=False) as client:
                r = await client.get(img_url, headers=headers)
            if r.status_code >= 400 or not r.content or len(r.content) > 8 * 1024 * 1024:
                return Response(status_code=404)
            ct = r.headers.get("content-type", "image/jpeg").split(";", 1)[0].strip().lower()
            if not ct.startswith("image/"):
                ct = "image/jpeg"
            if len(art_cache) >= 256:
                oldest = min(art_cache, key=lambda k: art_cache[k][2])
                del art_cache[oldest]
            art_cache[key] = (r.content, ct, now + 1800)
            return Response(content=r.content, media_type=ct, headers={"Cache-Control": "private, max-age=86400"})
        except httpx.HTTPError:
            return Response(status_code=404)

    async def _browse_ytmusic_playlists(client, url, token):
        found = []
        try:
            roots = await _ma_command(client, url, token, "music/browse", {})
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            return found
        yt_roots = [
            str(r.get("path") or "")
            for r in (roots if isinstance(roots, list) else [])
            if isinstance(r, dict) and r.get("path") and (
                "ytmusic" in str(r.get("path", "")).lower()
                or "youtube" in str(r.get("name", "")).lower()
            )
        ]
        for root_path in yt_roots[:3]:
            try:
                children = await _ma_command(client, url, token, "music/browse", {"path": root_path})
            except (httpx.HTTPError, ValueError, KeyError, TypeError):
                continue
            pl_paths = [
                str(c.get("path") or "")
                for c in (children if isinstance(children, list) else [])
                if isinstance(c, dict) and c.get("path") and "playlist" in (
                    str(c.get("name", "")) + " " + str(c.get("path", ""))
                ).lower()
            ]
            for pl_path in pl_paths[:3]:
                try:
                    items = await _ma_command(client, url, token, "music/browse", {"path": pl_path})
                except (httpx.HTTPError, ValueError, KeyError, TypeError):
                    continue
                for row in (items if isinstance(items, list) else []):
                    if isinstance(row, dict) and row.get("uri") and (
                        row.get("media_type") == "playlist" or "://playlist/" in str(row.get("uri"))
                    ):
                        found.append(row)
        return found

    @app.get("/v1/music/status")
    async def music_status(request: Request):
        await identity(request)
        url, token, error = await _ma_config(vault)
        if error:
            return JSONResponse({"status": "unconfigured", "message": error, "players": [], "playlists": [], "recommendations": []})
        try:
            async with httpx.AsyncClient(timeout=12, follow_redirects=False, trust_env=False) as client:
                players_raw, playlists_raw, recs_raw, browsed_playlists = await asyncio.gather(
                    _ma_command(client, url, token, "players/all"),
                    _ma_command(client, url, token, "music/playlists/library_items", {"limit": 100}),
                    _ma_command(client, url, token, "music/recommendations"),
                    _browse_ytmusic_playlists(client, url, token),
                    return_exceptions=True,
                )
                if isinstance(players_raw, Exception):
                    raise players_raw
                players = []
                for p in (players_raw if isinstance(players_raw, list) else []):
                    if not isinstance(p, dict) or not p.get("enabled", True):
                        continue
                    players.append({
                        "player_id": str(p.get("player_id", "")),
                        "name": str(p.get("display_name") or p.get("name") or p.get("player_id", "")),
                        "available": bool(p.get("available")),
                        "state": str(p.get("state", "idle")),
                        "volume": int(p.get("volume_level") or 0),
                    })
                playlists = []
                seen_uris = set()
                merged_rows = []
                if isinstance(browsed_playlists, list):
                    merged_rows.extend(browsed_playlists)
                if isinstance(playlists_raw, list):
                    merged_rows.extend(playlists_raw)
                # Put provider playlists (e.g. YouTube Music) before MA built-in dynamic playlists.
                merged_rows.sort(key=lambda r: (
                    1 if (isinstance(r, dict) and (
                        str(r.get("provider", "")) == "builtin"
                        or str(r.get("uri", "")).startswith("builtin://")
                    )) else 0
                ))
                for row in merged_rows:
                    if not isinstance(row, dict) or not row.get("uri"):
                        continue
                    uri = str(row["uri"])
                    if uri in seen_uris:
                        continue
                    seen_uris.add(uri)
                    playlists.append({
                        "uri": uri,
                        "item_id": str(row.get("item_id", "")),
                        "provider": str(row.get("provider", "")),
                        "title": str(row.get("name", ""))[:200],
                        "owner": str(row.get("owner") or "")[:120],
                        "media_type": "playlist",
                        "artwork_key": _artwork_for_row(row, url),
                    })
                    if len(playlists) >= 100:
                        break
                recommendations = []
                seen_rec_uris = set()
                if isinstance(recs_raw, list):
                    for folder in recs_raw:
                        if not isinstance(folder, dict):
                            continue
                        section_name = str(folder.get("name") or folder.get("translation_key") or "Recommended")[:80]
                        for row in (folder.get("items") or []):
                            if not isinstance(row, dict) or not row.get("uri"):
                                continue
                            uri = str(row["uri"])
                            mtype = str(row.get("media_type") or "")
                            if mtype not in ("playlist", "album", "track"):
                                continue
                            if uri in seen_rec_uris:
                                continue
                            seen_rec_uris.add(uri)
                            artists = ", ".join(
                                a.get("name", "") for a in (row.get("artists") or [])
                                if isinstance(a, dict) and a.get("name")
                            )
                            recommendations.append({
                                "uri": uri,
                                "item_id": str(row.get("item_id", "")),
                                "provider": str(row.get("provider", "")),
                                "media_type": mtype,
                                "title": str(row.get("name", ""))[:200],
                                "artist": (artists or str(row.get("owner") or "") or section_name)[:200],
                                "section": section_name,
                                "artwork_key": _artwork_for_row(row, url),
                            })
                            if len(recommendations) >= 30:
                                break
                        if len(recommendations) >= 30:
                            break
                return JSONResponse(
                    {"status": "connected", "players": players, "playlists": playlists, "recommendations": recommendations},
                    headers={"Cache-Control": "no-store"},
                )
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            return JSONResponse({"status": "unavailable", "message": "Music Assistant is unreachable.", "players": [], "playlists": [], "recommendations": []})

    @app.post("/v1/music/sync")
    async def music_sync(request: Request):
        await identity(request)
        url, token, error = await _ma_config(vault)
        if error:
            return JSONResponse({"ok": False, "message": error}, status_code=502)
        try:
            async with httpx.AsyncClient(timeout=15, follow_redirects=False, trust_env=False) as client:
                await _ma_command(client, url, token, "music/sync", {
                    "media_types": ["playlist", "album", "artist", "track"],
                })
            return JSONResponse({"ok": True, "message": "Music Assistant sync started."}, headers={"Cache-Control": "no-store"})
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code in (401, 403):
                return JSONResponse(
                    {"ok": False, "message": "Music Assistant token lacks sync permission. Use an Admin token in NEXUS Vault or sync in Music Assistant."},
                    status_code=403,
                )
            return JSONResponse({"ok": False, "message": f"Music Assistant sync failed (HTTP {exc.response.status_code})."}, status_code=502)
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            return JSONResponse({"ok": False, "message": "Could not trigger Music Assistant sync."}, status_code=502)

    @app.get("/v1/music/search")
    async def music_search(request: Request, q: str = ""):
        await identity(request)
        term = q.strip()
        if not term or len(term) > 120:
            return JSONResponse({"status": "connected", "items": []})
        url, token, error = await _ma_config(vault)
        if error:
            return JSONResponse({"status": "unconfigured", "message": error, "items": []})
        try:
            async with httpx.AsyncClient(timeout=12, follow_redirects=False, trust_env=False) as client:
                raw = await _ma_command(client, url, token, "music/search", {
                    "search_query": term,
                    "media_types": ["track", "album", "artist", "playlist"],
                    "limit": 15,
                })
                items = []
                if isinstance(raw, dict):
                    for bucket, kind in (("tracks", "track"), ("playlists", "playlist"), ("albums", "album"), ("artists", "artist")):
                        for row in (raw.get(bucket) or [])[:10]:
                            if not isinstance(row, dict) or not row.get("uri"):
                                continue
                            artists = ", ".join(a.get("name", "") for a in (row.get("artists") or []) if isinstance(a, dict) and a.get("name"))
                            items.append({
                                "uri": str(row["uri"]),
                                "item_id": str(row.get("item_id", "")),
                                "provider": str(row.get("provider", "")),
                                "media_type": str(row.get("media_type") or kind),
                                "title": str(row.get("name", ""))[:200],
                                "artist": artists[:200],
                                "duration": int(row.get("duration") or 0),
                                "artwork_key": _artwork_for_row(row, url),
                            })
                return JSONResponse({"status": "connected", "items": items[:30]}, headers={"Cache-Control": "no-store"})
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            return JSONResponse({"status": "unavailable", "message": "Music search failed.", "items": []})

    @app.get("/v1/music/playlist")
    async def music_playlist(request: Request, uri: str = "", media_type: str = "playlist"):
        await identity(request)
        target_uri = uri.strip()
        if not target_uri or len(target_uri) > 500:
            return JSONResponse({"status": "invalid", "tracks": []}, status_code=400)
        url, token, error = await _ma_config(vault)
        if error:
            return JSONResponse({"status": "unconfigured", "message": error, "tracks": []})
        provider, item_id = _parse_uri(target_uri)
        cmd = "music/albums/album_tracks" if (media_type == "album" or "://album/" in target_uri) else "music/playlists/playlist_tracks"
        try:
            async with httpx.AsyncClient(timeout=20, follow_redirects=False, trust_env=False) as client:
                tracks_raw = await _ma_command(client, url, token, cmd, {
                    "item_id": item_id,
                    "provider_instance_id_or_domain": provider,
                })
            tracks = []
            for idx, row in enumerate((tracks_raw if isinstance(tracks_raw, list) else [])[:200]):
                if not isinstance(row, dict) or not row.get("uri"):
                    continue
                artists = ", ".join(a.get("name", "") for a in (row.get("artists") or []) if isinstance(a, dict) and a.get("name"))
                tracks.append({
                    "index": idx,
                    "uri": str(row["uri"]),
                    "title": str(row.get("name", ""))[:200],
                    "artist": artists[:200],
                    "duration": int(row.get("duration") or 0),
                    "media_type": str(row.get("media_type") or "track"),
                    "artwork_key": _artwork_for_row(row, url),
                })
            return JSONResponse({"status": "connected", "uri": target_uri, "tracks": tracks},
                                headers={"Cache-Control": "no-store"})
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            return JSONResponse({"status": "unavailable", "message": "Could not load playlist tracks.", "tracks": []})

    @app.post("/v1/music/play")
    async def music_play(request: Request, body: PlayRequest):
        terminal = await identity(request)
        url, token, error = await _ma_config(vault)
        if error:
            return JSONResponse({"ok": False, "message": error}, status_code=502)
        speaker = body.player_id and body.player_id != "tablet"
        if body.rooms and speaker:
            return JSONResponse({"ok": False, "message": "Choose rooms or a player."}, status_code=422)
        if body.rooms or speaker:
            try:
                async with httpx.AsyncClient(timeout=10, follow_redirects=False, trust_env=False) as client:
                    return await _play_speakers(app, terminal, body, client, url, token)
            except (httpx.HTTPError, ValueError):
                return JSONResponse({"ok": False, "message": "Could not start playback on speaker."}, status_code=502)

        now = time.monotonic()
        client_host = getattr(request.client, "host", "")
        is_playlist = body.media_type == "playlist" or "://playlist/" in body.uri
        is_album = body.media_type == "album" or "://album/" in body.uri
        if is_playlist or is_album:
            provider, item_id = _parse_uri(body.uri)
            cmd = "music/playlists/playlist_tracks" if is_playlist else "music/albums/album_tracks"
            try:
                async with httpx.AsyncClient(timeout=20, follow_redirects=False, trust_env=False) as client:
                    tracks_raw = await _ma_command(client, url, token, cmd, {
                        "item_id": item_id,
                        "provider_instance_id_or_domain": provider,
                    })
                    raw_list = [row for row in (tracks_raw if isinstance(tracks_raw, list) else [])[:200]
                                if isinstance(row, dict) and row.get("uri")]
                    if body.shuffle:
                        random.shuffle(raw_list)
                    elif 0 < body.start_index < len(raw_list):
                        raw_list = raw_list[body.start_index:] + raw_list[:body.start_index]
                    resolved = []
                    for row in raw_list:
                        p_inst, p_id = await _resolve_track_target(client, url, token, str(row["uri"]), row)
                        resolved.append((row, p_inst, p_id))
                    if not resolved:
                        return JSONResponse({"ok": False, "message": "No playable tracks found."}, status_code=404)
                    yt_ids = [
                        p_id if (p_inst.startswith("ytmusic") or p_inst == "youtube") else ""
                        for _, p_inst, p_id in resolved
                    ]
                    if len(terminal_queues) >= 32 and terminal not in terminal_queues:
                        oldest_t = next(iter(terminal_queues))
                        del terminal_queues[oldest_t]
                    terminal_queues[terminal] = [(str(r["uri"]), pi, pid) for r, pi, pid in resolved]
                    terminal_queues.move_to_end(terminal)

                    first_row, first_inst, first_id = resolved[0]
                    first_upcoming = [vid for vid in yt_ids[1:5] if vid]
                    first_ticket = _issue_ticket(now, terminal, client_host, str(first_row["uri"]), first_inst, first_id, first_upcoming)
                    if not first_ticket:
                        return JSONResponse({"ok": False, "message": "Music ticket capacity reached."}, status_code=503)

                    tracks = []
                    for idx, (row, p_inst, p_id) in enumerate(resolved):
                        artists = ", ".join(a.get("name", "") for a in (row.get("artists") or []) if isinstance(a, dict) and a.get("name"))
                        tracks.append({
                            "uri": str(row["uri"]),
                            "path": f"/v1/music/stream/{first_ticket}" if idx == 0 else "",
                            "title": str(row.get("name", ""))[:200],
                            "artist": artists[:200] or body.title,
                            "artwork_key": _artwork_for_row(row, url, p_inst, p_id),
                        })
                _schedule_prefetch([vid for vid in yt_ids[:5] if vid])
                return JSONResponse({"ok": True, "mode": "playlist_tablet", "title": body.title, "shuffled": body.shuffle, "tracks": tracks},
                                    headers={"Cache-Control": "no-store"})
            except (httpx.HTTPError, ValueError, KeyError, TypeError):
                return JSONResponse({"ok": False, "message": "Could not load tracks."}, status_code=502)

        track_row = None
        async with httpx.AsyncClient(timeout=10, follow_redirects=False, trust_env=False) as client:
            prov, iid = _parse_uri(body.uri)
            try:
                track_row = await _ma_command(client, url, token, "music/tracks/get_track", {
                    "item_id": iid,
                    "provider_instance_id_or_domain": prov or "library",
                })
            except (httpx.HTTPError, ValueError, KeyError, TypeError):
                track_row = None
            p_inst, p_id = await _resolve_track_target(client, url, token, body.uri, track_row)
        ticket = _issue_ticket(now, terminal, client_host, body.uri, p_inst, p_id)
        if not ticket:
            return JSONResponse({"ok": False, "message": "Music ticket capacity reached."}, status_code=503)
        return JSONResponse({
            "ok": True,
            "mode": "tablet",
            "path": f"/v1/music/stream/{ticket}",
            "title": body.title or "YouTube Music",
            "artist": body.artist,
            "artwork_key": _artwork_for_row(track_row, url, p_inst, p_id),
        }, headers={"Cache-Control": "no-store"})

    @app.post("/v1/music/ticket")
    async def music_ticket(request: Request, body: TicketRequest):
        terminal = await identity(request)
        now = time.monotonic()
        client_host = getattr(request.client, "host", "")
        p_inst, p_id = "", ""
        upcoming_yt = ()
        queue_entries = terminal_queues.get(terminal) or []
        for idx, (q_uri, q_inst, q_id) in enumerate(queue_entries):
            if q_uri == body.uri:
                p_inst, p_id = q_inst, q_id
                upcoming_yt = tuple(
                    nid for _, ni, nid in queue_entries[idx + 1 : idx + 5]
                    if (ni.startswith("ytmusic") or ni == "youtube") and nid
                )
                break
        if not p_inst or p_inst == "library" or not p_id:
            url, token, error = await _ma_config(vault)
            if error:
                return JSONResponse({"ok": False, "message": error}, status_code=502)
            async with httpx.AsyncClient(timeout=10, follow_redirects=False, trust_env=False) as client:
                p_inst, p_id = await _resolve_track_target(client, url, token, body.uri)
        ticket = _issue_ticket(now, terminal, client_host, body.uri, p_inst, p_id, upcoming_yt)
        if not ticket:
            return JSONResponse({"ok": False, "message": "Music ticket capacity reached."}, status_code=503)
        if upcoming_yt:
            _schedule_prefetch(upcoming_yt)
        return JSONResponse({
            "ok": True,
            "uri": body.uri,
            "path": f"/v1/music/stream/{ticket}",
        }, headers={"Cache-Control": "no-store"})

    @app.post("/v1/music/control")
    async def music_control(request: Request, body: ControlRequest):
        await identity(request)
        url, token, error = await _ma_config(vault)
        if error:
            return JSONResponse({"ok": False, "message": error}, status_code=502)
        cmd_map = {
            "play_pause": ("players/cmd/play_pause", {"player_id": body.player_id}),
            "next": ("players/cmd/next", {"player_id": body.player_id}),
            "previous": ("players/cmd/previous", {"player_id": body.player_id}),
            "stop": ("players/cmd/stop", {"player_id": body.player_id}),
            "volume_set": ("players/cmd/volume_set", {"player_id": body.player_id, "volume_level": body.volume_level or 0}),
        }
        cmd, args = cmd_map[body.command]
        try:
            async with httpx.AsyncClient(timeout=8, follow_redirects=False, trust_env=False) as client:
                if body.command == "volume_set":
                    async with ducking.lock:
                        await _ma_command(client, url, token, cmd, args)
                        state = ducking.outputs.get((url, body.player_id))
                        if state:
                            state["overridden"] = True
                else:
                    await _ma_command(client, url, token, cmd, args)
            return JSONResponse({"ok": True})
        except (httpx.HTTPError, ValueError):
            return JSONResponse({"ok": False, "message": "Player command failed."}, status_code=502)

    @app.get("/v1/music/loveline/status")
    async def loveline_status(request: Request):
        await identity(request)
        loveline.ensure_running()
        return JSONResponse(loveline.metadata(), headers={"Cache-Control": "no-store"})

    @app.post("/v1/music/loveline/play")
    async def loveline_play(request: Request, body: LovelinePlayRequest):
        terminal = await identity(request)
        loveline.ensure_running()
        try:
            await asyncio.wait_for(loveline.ready.wait(), timeout=8.0)
        except TimeoutError:
            return JSONResponse({"ok": False, "message": loveline.error or "Loveline stream is still connecting."}, status_code=503)
        now = time.monotonic()
        client_host = getattr(request.client, "host", "")
        offset = min(float(body.offset_seconds or 0.0), max(0.0, loveline.buffered_seconds()))
        ticket = _issue_ticket(now, terminal, client_host, "loveline://live", "loveline", f"{offset:.2f}")
        if not ticket:
            return JSONResponse({"ok": False, "message": "Music ticket capacity reached."}, status_code=503)
        meta = loveline.metadata()
        return JSONResponse({
            "ok": True,
            "path": f"/v1/music/stream/{ticket}",
            "offset_seconds": round(offset, 1),
            **meta,
        }, headers={"Cache-Control": "no-store"})

    @app.api_route("/v1/music/stream/{ticket}", methods=["GET", "HEAD"])
    async def music_stream(request: Request, ticket: str):
        now = time.monotonic()
        session = tickets.get(ticket)
        client_host = getattr(request.client, "host", "")
        if not session:
            return Response(status_code=404)
        if session["expires_at"] <= now:
            del tickets[ticket]
            stats["expired"] += 1
            return Response(status_code=404)
        if session["revoked"] or session["host"] != client_host:
            return Response(status_code=404)

        session["last_used_at"] = now
        terminal = session["terminal"]
        provider = session["provider"]
        item_id = session["item_id"]

        if request.method != "HEAD":
            terminal_active = sum(1 for s in active_streams.values() if s["terminal"] == terminal)
            if len(active_streams) >= MAX_ACTIVE_STREAMS or terminal_active >= MAX_ACTIVE_STREAMS_PER_TERMINAL:
                stats["failed_streams"] += 1
                return JSONResponse({"ok": False, "message": "Too many concurrent active music streams."}, status_code=503)

        if provider == "loveline":
            try:
                offset = float(item_id or 0.0)
            except ValueError:
                offset = 0.0
            headers = {
                "Cache-Control": "private, no-store",
                "X-Content-Type-Options": "nosniff",
                "Accept-Ranges": "none",
            }
            if request.method == "HEAD":
                return Response(status_code=200, headers=headers, media_type=loveline.content_type)
            stream_id = secrets.token_hex(8)
            active_streams[stream_id] = {
                "ticket": ticket,
                "terminal": terminal,
                "uri": session["uri"],
                "provider": "loveline",
                "started_at": now,
                "upstream": None,
                "client": None,
            }

            async def loveline_chunks():
                try:
                    async for chunk in loveline.stream_from(offset):
                        if await request.is_disconnected():
                            break
                        yield chunk
                finally:
                    active_streams.pop(stream_id, None)

            return StreamingResponse(loveline_chunks(), media_type=loveline.content_type, headers=headers)

        url, token, error = await _ma_config(vault)
        if error:
            stats["failed_streams"] += 1
            return Response(status_code=502)
        if not provider or provider == "library" or not item_id:
            async with httpx.AsyncClient(timeout=10, follow_redirects=False, trust_env=False) as resolver:
                provider, item_id = await _resolve_track_target(resolver, url, token, session["uri"])

        byte_range = request.headers.get("range")
        if byte_range and not re.fullmatch(r"bytes=(?:[0-9]{1,19}-[0-9]{0,19}|-[0-9]{1,19})", byte_range):
            return Response(status_code=416)

        is_yt = provider.startswith("ytmusic") or provider == "youtube"
        target_url = f"{url}/preview?provider={quote(provider)}&item_id={quote(item_id)}"
        headers = {"Authorization": "Bearer " + token, "Accept": "*/*", "Accept-Encoding": "identity"}
        default_mime = "audio/mpeg"

        if is_yt:
            if not re.fullmatch(r"[A-Za-z0-9_-]{6,32}", item_id):
                return Response(status_code=404)
            if session["upcoming_yt"]:
                _schedule_prefetch(session["upcoming_yt"])
            try:
                target_url, yt_headers, default_mime = await _get_yt_stream(item_id)
                headers = {**yt_headers, "Accept": "*/*", "Accept-Encoding": "identity"}
            except Exception as exc:
                stats["failed_streams"] += 1
                LOG.warning("YouTube Music stream extraction failed for %s: %s", item_id, exc)
                return Response(status_code=502)

        if byte_range:
            headers["Range"] = byte_range

        client = httpx.AsyncClient(timeout=20, follow_redirects=True, trust_env=False)
        upstream = None
        try:
            method = request.method
            req = client.build_request(method, target_url, headers=headers)
            upstream = await client.send(req, stream=True)
            if is_yt and upstream.status_code == 403:
                await upstream.aclose()
                upstream = None
                target_url, yt_headers, default_mime = await _get_yt_stream(item_id, force=True)
                headers = {**yt_headers, "Accept": "*/*", "Accept-Encoding": "identity"}
                if byte_range:
                    headers["Range"] = byte_range
                upstream = await client.send(client.build_request(method, target_url, headers=headers), stream=True)
            if method == "HEAD" and upstream.status_code == 405:
                await upstream.aclose()
                upstream = None
                upstream = await client.send(client.build_request("GET", target_url, headers=headers), stream=True)
            if upstream.status_code >= 400:
                stats["failed_streams"] += 1
                LOG.warning("Music upstream returned %s for %s", upstream.status_code, item_id)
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

            stream_id = secrets.token_hex(8)
            active_streams[stream_id] = {
                "ticket": ticket,
                "terminal": terminal,
                "uri": session["uri"],
                "provider": provider,
                "started_at": now,
                "upstream": upstream,
                "client": client,
            }

            async def chunks():
                try:
                    async for chunk in upstream.aiter_raw(chunk_size=65536):
                        if await request.is_disconnected():
                            break
                        yield chunk
                finally:
                    active_streams.pop(stream_id, None)
                    try:
                        await upstream.aclose()
                    except Exception:
                        pass
                    try:
                        await client.aclose()
                    except Exception:
                        pass

            return StreamingResponse(chunks(), status_code=upstream.status_code, media_type=mime, headers=response_headers)
        except Exception as exc:
            stats["failed_streams"] += 1
            LOG.warning("Music stream failed for %s: %s", item_id, exc)
            if upstream is not None:
                try:
                    await upstream.aclose()
                except Exception:
                    pass
            try:
                await client.aclose()
            except Exception:
                pass
            return Response(status_code=502)
