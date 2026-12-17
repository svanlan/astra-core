"""Volatile terminal audio advertisements. Selection never dispatches playback."""
from datetime import datetime, timezone
from typing import Annotated
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StrictBool, field_validator


def terminal_online(seen, now):
    return (now - seen).total_seconds() < 45


class RoomRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    room: str | None = Field(default=None, min_length=1, max_length=60)

    @field_validator("room")
    @classmethod
    def clean_room(cls, value):
        if value is None:
            return None
        if not value.isprintable() or not value.strip():
            raise ValueError("A printable room name is required")
        return " ".join(value.split())


def unique_rooms(rooms):
    unique = {}
    for name in rooms:
        room = RoomRequest(room=name).room
        unique.setdefault(room.casefold(), room)
    if len(unique) < 2:
        raise ValueError("Choose at least two distinct rooms.")
    return list(unique.values())


RoomList = Annotated[list[str], Field(min_length=2, max_length=16), AfterValidator(unique_rooms)]


class RoomGroup(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rooms: RoomList


class Microphone(BaseModel):
    model_config = ConfigDict(extra="forbid")
    available: StrictBool
    aec: StrictBool


class AudioEndpoint(RoomRequest):
    microphone: Microphone | None = None
    room: str = Field(min_length=1, max_length=60)
    available: StrictBool


class Destination(RoomRequest):
    source: UUID | None = None
    terminal: UUID | None = None


class AudioEndpoints:
    def __init__(self):
        self.entries = {}

    def register(self, terminal, seen):
        # Only credential-verified heartbeats can refresh or withdraw an endpoint.
        if terminal.audio is None:
            self.entries.pop(terminal.id, None)
        else:
            self.entries[terminal.id] = (terminal, seen)

    def microphone(self, tid, now=None):
        entry = self.entries.get(UUID(tid))
        if not entry or not entry[0].audio.microphone:
            return None  # Legacy or unassigned terminal.
        terminal, seen = entry
        mic = terminal.audio.microphone
        online = terminal_online(seen, now or datetime.now(timezone.utc))
        return dict(room=terminal.audio.room, online=online,
                    available=online and mic.available, aec=online and mic.aec)

    def resolve(self, target, now=None):
        """Return the selected terminal and its advertised room for delivery."""
        chosen, _ = self._select(target, now)
        if chosen is None:
            return None
        return str(chosen), self.entries[chosen][0].audio.room

    def resolve_rooms(self, source, rooms, now=None):
        now = now or datetime.now(timezone.utc)
        return {room: self.resolve(Destination(source=source, room=room), now) for room in rooms}

    def preview(self, target, now=None):
        if isinstance(target, RoomGroup):
            now = now or datetime.now(timezone.utc)
            result = self.preview(Destination(), now)
            result["destinations"] = {room: match[0] if match else None
                                      for room, match in self.resolve_rooms(None, target.rooms, now).items()}
            return result
        chosen, rows = self._select(target, now, include_rows=True)
        return {"endpoints": sorted(rows, key=lambda row: row["id"]),
                "destination": str(chosen) if chosen else None}

    def _select(self, target, now, include_rows=False):
        now = now or datetime.now(timezone.utc)
        rows = []
        candidates = []
        source = self.entries.get(target.source)
        room = target.room
        if room is None and target.terminal is None and source and terminal_online(source[1], now):
            room = source[0].audio.room
        for tid, (terminal, seen) in self.entries.items():
            audio = terminal.audio
            online = terminal_online(seen, now)
            available = online and audio.available
            if include_rows:
                rows.append(dict(id=str(tid), name=terminal.name, room=audio.room,
                                 seen=seen.isoformat(), online=online, available=available))
            if not available or (target.terminal and tid != target.terminal):
                continue
            if room and audio.room.casefold() != room.casefold():
                continue
            if room or target.terminal:
                candidates.append(tid)
        # Prefer the caller, then stable UUID order independent of heartbeat order.
        chosen = target.source if target.source in candidates else min(candidates, default=None)
        return chosen, rows
