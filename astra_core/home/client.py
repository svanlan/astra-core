"""Scoped Home Assistant transport. Home Assistant credentials stay here."""

import asyncio
import json
import math
import os
import re
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from urllib.parse import urlsplit, urlunsplit

import httpx
from websockets.asyncio.client import connect
from websockets.exceptions import WebSocketException

from ..intelligence import env_flag
from ..providers import local_url


ENTITY_ID = re.compile(r"light\.[a-z0-9_]{1,200}\Z")
AREA_ID = re.compile(r"[a-z0-9_]{1,200}\Z")


class HomeError(Exception):
    def __init__(self, code, message, status=503):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


@dataclass(frozen=True)
class HomeConfig:
    enabled: bool = False
    url: str = ""
    token: str = field(default="", repr=False)
    timeout: float = 10
    confirmation: float = 5
    allow_lights: frozenset[str] = frozenset()
    allow_scenes: frozenset[str] = frozenset()
    allow_areas: frozenset[str] = frozenset()
    deny_lights: frozenset[str] = frozenset()
    show_unavailable: bool = False
    aliases: dict = field(default_factory=dict)
    zones: dict = field(default_factory=dict)

    @classmethod
    def from_env(cls):
        if not env_flag("HOME_ASSISTANT_ENABLED"):
            return cls()

        def ids(name, pattern):
            values = frozenset(filter(None, (item.strip() for item in os.getenv(name, "").split(","))))
            if any(not pattern.fullmatch(value) for value in values):
                raise ValueError(f"Invalid identifier in {name}.")
            return values

        def target(value):
            return isinstance(value, str) and (
                (value.startswith("area:") and AREA_ID.fullmatch(value[5:]) is not None)
                or ENTITY_ID.fullmatch(value) is not None
            )

        try:
            aliases = json.loads(os.getenv("HOME_ASSISTANT_ALIASES", "{}"))
            zones = json.loads(os.getenv("HOME_ASSISTANT_ZONES", "{}"))
        except json.JSONDecodeError:
            raise ValueError("Home Assistant aliases and zones must be JSON objects.") from None
        if not isinstance(aliases, dict) or any(not key.strip() or not target(value) for key, value in aliases.items()):
            raise ValueError("Invalid Home Assistant aliases.")
        if not isinstance(zones, dict) or any(
            not key.strip() or not isinstance(values, list) or not values
            or any(not target(value) for value in values) for key, values in zones.items()
        ):
            raise ValueError("Invalid Home Assistant zones.")
        timeout = float(os.getenv("HOME_ASSISTANT_TIMEOUT_SECONDS", "10"))
        confirmation = float(os.getenv("HOME_ASSISTANT_CONFIRM_SECONDS", "5"))
        if not math.isfinite(timeout) or not 1 <= timeout <= 30 or not 0.1 <= confirmation <= 30:
            raise ValueError("Invalid Home Assistant timeout configuration.")
        from ..vault import home_assistant_token
        enrolled = home_assistant_token()
        token = enrolled if enrolled is not None else os.getenv("HOME_ASSISTANT_TOKEN", "").strip()
        if not token or any(not 33 <= ord(char) <= 126 for char in token):
            raise ValueError("Set a valid HOME_ASSISTANT_TOKEN in Core's environment.")
        return cls(
            enabled=True, url=local_url(os.getenv("HOME_ASSISTANT_URL", "")), token=token,
            timeout=timeout, confirmation=confirmation,
            allow_scenes=ids("HOME_ASSISTANT_SCENE_ALLOWLIST", re.compile(r"scene\.[a-z0-9_]{1,200}\Z")),
            allow_lights=ids("HOME_ASSISTANT_LIGHT_ALLOWLIST", ENTITY_ID),
            allow_areas=ids("HOME_ASSISTANT_AREA_ALLOWLIST", AREA_ID),
            deny_lights=ids("HOME_ASSISTANT_LIGHT_DENYLIST", ENTITY_ID),
            show_unavailable=env_flag("HOME_ASSISTANT_SHOW_UNAVAILABLE"), aliases=aliases, zones=zones,
        )


class NoRedirectSocket(connect):
    def process_redirect(self, exc):
        # The HA token is sent as the first message after the handshake.
        # Never authenticate a different endpoint following a redirect.
        return exc


class HomeAssistant:
    def __init__(self, config, transport=None, socket_factory=NoRedirectSocket):
        self.config = config
        self.socket_factory = socket_factory
        self.http = httpx.AsyncClient(
            base_url=config.url, timeout=config.timeout, trust_env=False, follow_redirects=False,
            headers={"Authorization": f"Bearer {config.token}"}, transport=transport,
        )

    async def close(self):
        await self.http.aclose()

    async def _rest(self, method, path, expected, **kwargs):
        try:
            async with asyncio.timeout(self.config.timeout):
                response = await self.http.request(method, path, **kwargs)
            response.raise_for_status()
            result = response.json()
        except (TimeoutError, httpx.TimeoutException):
            raise HomeError("ha_timeout", "Home Assistant did not respond in time.", 504) from None
        except httpx.HTTPStatusError as error:
            status = error.response.status_code
            if status in (401, 403):
                raise HomeError("ha_auth", "Home Assistant rejected Core's credentials.", 502) from None
            if status == 404:
                raise HomeError("ha_missing", "Home Assistant did not find this resource.", 502) from None
            if status == 429:
                raise HomeError("ha_rate_limited", "Home Assistant is rate limiting requests.") from None
            raise HomeError("ha_rejected", "Home Assistant rejected the request.", 502) from None
        except httpx.RequestError:
            raise HomeError("ha_unreachable", "Home Assistant is unreachable.") from None
        except ValueError:
            raise HomeError("ha_response", "Home Assistant returned malformed JSON.", 502) from None
        if not isinstance(result, expected):
            raise HomeError("ha_response", "Home Assistant returned an unexpected response.", 502)
        return result

    async def health(self):
        return await self._rest("GET", "/api/", dict)

    async def states(self):
        return await self._rest("GET", "/api/states", list)

    async def state(self, entity):
        self._light_id(entity)
        result = await self._rest("GET", f"/api/states/{entity}", dict)
        if result.get("entity_id") != entity or not isinstance(result.get("state"), str):
            raise HomeError("ha_response", "Home Assistant returned an invalid light state.", 502)
        return result

    async def configuration(self):
        return await self._rest("GET", "/api/config", dict)

    async def services(self):
        return await self._rest("GET", "/api/services", list)

    @staticmethod
    def _light_id(entity):
        if not ENTITY_ID.fullmatch(entity):
            raise HomeError("invalid_light", "Invalid light identifier.", 422)

    async def set_light(self, power, entities, attributes):
        for entity in entities:
            self._light_id(entity)
        action = "turn_on" if power else "turn_off"
        return await self._rest("POST", f"/api/services/light/{action}", list,
                                json={"entity_id": entities, **attributes})

    @asynccontextmanager
    async def socket(self):
        url = urlsplit(self.config.url)
        endpoint = urlunsplit(("wss" if url.scheme == "https" else "ws", url.netloc, "/api/websocket", "", ""))
        try:
            async with self.socket_factory(endpoint, open_timeout=self.config.timeout, close_timeout=2,
                                           max_size=8 * 1024 * 1024, proxy=None) as ws:
                async with asyncio.timeout(self.config.timeout):
                    greeting = await self.receive(ws)
                    if greeting.get("type") != "auth_required":
                        raise HomeError("ha_registry", "Home Assistant did not request WebSocket authentication.", 502)
                    await ws.send(json.dumps({"type": "auth", "access_token": self.config.token}))
                    if (await self.receive(ws)).get("type") != "auth_ok":
                        raise HomeError("ha_auth", "Home Assistant rejected WebSocket authentication.", 502)
                yield ws
        except TimeoutError:
            raise HomeError("ha_timeout", "Home Assistant WebSocket timed out.", 504) from None
        except (ValueError, WebSocketException, OSError):
            raise HomeError("ha_ws_unavailable", "Home Assistant WebSocket is unavailable.") from None

    @staticmethod
    async def receive(ws):
        value = json.loads(await ws.recv())
        if not isinstance(value, dict):
            raise ValueError("Unexpected WebSocket message")
        return value

    async def registries(self):
        registry_types = ("area", "device", "entity", "floor")
        async with self.socket() as ws, asyncio.timeout(self.config.timeout):
            bundles = {}
            for index, registry in enumerate(registry_types, 1):
                await ws.send(json.dumps({"id": index, "type": f"config/{registry}_registry/list"}))
                payload = await self.receive(ws)
                values = payload.get("result")
                if (payload.get("id") != index or payload.get("success") is not True
                        or not isinstance(values, list) or any(not isinstance(item, dict) for item in values)):
                    if registry == "floor" and payload.get("id") == index and payload.get("success") is False:
                        continue
                    raise HomeError("ha_registry", "Home Assistant did not provide its lighting registries.", 502)
                bundles[registry] = values
            return bundles

    @asynccontextmanager
    async def events(self):
        async with self.socket() as ws:
            async with asyncio.timeout(self.config.timeout):
                await ws.send(json.dumps({"id": 1, "type": "subscribe_events", "event_type": "state_changed"}))
                result = await self.receive(ws)
                if result.get("id") != 1 or result.get("success") is not True:
                    raise HomeError("ha_events", "Home Assistant did not accept the state subscription.", 502)
            yield ws
