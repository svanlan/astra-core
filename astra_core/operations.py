"""Startup validation and local operational diagnostics."""

import asyncio
import ipaddress
import os
import sqlite3
from contextlib import closing
from dataclasses import dataclass, field

import httpx

from .config import Config
from .home.client import HomeAssistant, HomeConfig, HomeError
from .intelligence import AIConfig, Router, env_flag
from .memory import Memory
from .providers import ProviderError


class ConfigurationError(Exception):
    pass


@dataclass(frozen=True)
class Startup:
    core: Config = field(repr=False)
    ai: AIConfig = field(repr=False)
    home: HomeConfig = field(repr=False)
    router: Router = field(repr=False)


def load_configuration():
    # Environment parsing exceptions can embed the supplied value. Print only known diagnostics.
    try:
        core = Config.from_env()
    except (ValueError, TypeError, AttributeError):
        raise ConfigurationError("Invalid ASTRA_PORT, ASTRA_API_KEY, or speech engine configuration.") from None
    if not core.host or not 1 <= core.port <= 65535:
        raise ConfigurationError("Set ASTRA_HOST and a valid ASTRA_PORT (1–65535).")
    try:
        loopback = ipaddress.ip_address(core.host).is_loopback
    except ValueError:
        loopback = core.host.lower() == "localhost"
    if not loopback and not core.api_key:
        raise ConfigurationError("Set ASTRA_API_KEY before binding ASTRA Core outside loopback.")
    try:
        ai = AIConfig.from_env()
        router = Router(ai)
    except (ValueError, TypeError):
        raise ConfigurationError("Invalid ASTRA AI configuration. Check model, timeout, and Ollama URL settings.") from None
    if env_flag("HOME_ASSISTANT_ENABLED"):
        for name in ("HOME_ASSISTANT_URL", "HOME_ASSISTANT_TOKEN"):
            if not os.environ.get(name, "").strip():
                raise ConfigurationError(f"Set {name} when Home Assistant is enabled.")
    try:
        home = HomeConfig.from_env()
    except (ValueError, TypeError):
        raise ConfigurationError("Invalid Home Assistant configuration. Check URL, token, timeouts, and allowlists.") from None
    return Startup(core, ai, home, router)


def check_storage(path):
    try:
        with closing(Memory(path).connect()) as database:
            database.execute("BEGIN IMMEDIATE")
            database.rollback()
    except (OSError, sqlite3.Error):
        return False
    return True


async def diagnostics(settings, include_integrations=True):
    host = settings.core.host
    host = {"0.0.0.0": "127.0.0.1", "::": "::1"}.get(host, host)
    if ":" in host:
        host = f"[{host}]"
    async with httpx.AsyncClient(timeout=5, trust_env=False, follow_redirects=False) as client:
        async def probe(endpoint):
            try:
                async with asyncio.timeout(6):
                    response = await client.get(f"http://{host}:{settings.core.port}/{endpoint}")
                    return response.status_code == 200 and response.json() == {"status": "ok"}
            except (TimeoutError, httpx.HTTPError, ValueError):
                return False
        live, ready = await asyncio.gather(probe("health"), probe("ready"))
    report = {"configuration": "valid", "liveness": "ok" if live else "unavailable",
              "storage": "writable" if await asyncio.to_thread(check_storage, settings.ai.db) else "unavailable",
              "readiness": "ok" if ready else "unavailable"}
    if not include_integrations:
        return report

    async def home_status():
        if not settings.home.enabled:
            return "disabled"
        assistant = HomeAssistant(settings.home)
        try:
            await assistant.health()
            return "reachable"
        except HomeError as error:
            return error.code
        finally:
            await assistant.close()

    async def local_status():
        if not settings.ai.ollama_model:
            return "not configured"
        try:
            await settings.router.test("ollama", {})
            return "model available"
        except ProviderError as error:
            return error.code

    home, local = await asyncio.gather(home_status(), local_status())
    report.update(home_assistant=home, local_ai=local, cloud_ai=(
        "disabled" if not settings.ai.cloud_enabled
        else "configured (not probed)" if settings.router.configured_cloud else "configuration incomplete"
    ))
    return report
