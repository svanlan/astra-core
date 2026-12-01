"""Device-gated browser bookmarks. Core never fetches or proxies website content."""
import asyncio
import ipaddress
import json
import re
from urllib.parse import urlsplit, urlunsplit
from uuid import uuid4

from fastapi import Request
from fastapi.responses import JSONResponse
from pydantic import Field, field_validator

from .memory import timestamp


def install(app, store, terminals, identity, require, commit, response, read_json, ApiError, Form):
    defaults = [
        {"id":"pornhub", "name":"Pornhub", "url":"https://www.pornhub.com", "enabled":True},
        {"id":"myfreecams", "name":"MyFreeCams", "url":"https://www.myfreecams.com", "enabled":True},
    ]

    class Site(Form):
        id: str = Field(default="", pattern=r"^(?:[a-z0-9-]{1,40})?$")
        name: str = Field(min_length=1, max_length=70)
        url: str = Field(min_length=9, max_length=700)
        enabled: bool = True

        @field_validator("url")
        @classmethod
        def validate_https(cls, value):
            url = urlsplit(value)
            host = (url.hostname or "").lower()
            if (url.scheme != "https" or url.netloc.lower() not in {host, host + ":443"}
                    or not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", host)
                    or host.endswith((".local", ".localhost", ".internal", ".test", ".invalid", ".example", ".onion", ".home"))
                    or url.query or url.fragment or "\\" in value or any(c.isspace() for c in value)):
                raise ValueError("Use a public HTTPS URL without credentials, query strings or fragments.")
            try:
                ipaddress.ip_address(host)
            except ValueError:
                return urlunsplit(("https", host, url.path, "", ""))
            raise ValueError("Use a public HTTPS domain.")

    class Catalog(Form):
        revision: int = Field(ge=0)
        sites: list[Site] = Field(max_length=30)

    class Access(Form):
        enabled: bool

    def settings(db):
        row = db.execute("SELECT revision, sites FROM adult_browser_catalog WHERE id=1").fetchone()
        return (row[0], json.loads(row[1])) if row else (0, defaults)

    def browser_state(terminal=None):
        with store.connection() as db:
            db.execute("BEGIN")
            enabled = bool(db.execute("SELECT 1 FROM adult_browser_devices WHERE id=?", (terminal,)).fetchone())
            if terminal is not None and not enabled:
                return None
            revision, sites = settings(db)
            if terminal is not None:
                return [site for site in sites if site["enabled"]]
            grants = {row[0] for row in db.execute("SELECT id FROM adult_browser_devices")}
        return {"revision":revision, "sites":sites, "devices":[
            {"id":str(key), "name":item.name, "enabled":str(key) in grants}
            for key, (item, _) in tuple(terminals.items())
        ]}

    def save_catalog(form):
        from .nexus_admin import Conflict
        sites = [{**site.model_dump(), "id":site.id or uuid4().hex} for site in form.sites]
        if len({site["id"] for site in sites}) != len(sites):
            raise ValueError("Website entries must have unique IDs.")
        with store.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            revision, _ = settings(db)
            if revision != form.revision:
                raise Conflict
            db.execute("INSERT OR REPLACE INTO adult_browser_catalog VALUES(1,?,?)",
                       (revision+1, json.dumps(sites)))
            db.execute("INSERT INTO audit(action,target,modified) VALUES(?,?,?)",
                       ("adult_browser.catalog", str(revision+1), timestamp()))

    def set_access(terminal, enabled):
        with store.connection() as db:
            if enabled:
                db.execute("INSERT OR IGNORE INTO adult_browser_devices VALUES(?)", (terminal,))
            else:
                db.execute("DELETE FROM adult_browser_devices WHERE id=?", (terminal,))
            db.execute("INSERT INTO audit(action,target,modified) VALUES(?,?,?)",
                       ("adult_browser.enable" if enabled else "adult_browser.disable", terminal, timestamp()))

    @app.get("/nexus-admin/adult-browser")
    async def catalog(request: Request):
        await require(request)
        return response(await asyncio.to_thread(browser_state))

    @app.put("/nexus-admin/adult-browser")
    async def update_catalog(request: Request):
        await require(request)
        form = await read_json(request, Catalog, limit=32000)
        await commit(save_catalog, form)
        return response(await asyncio.to_thread(browser_state))

    @app.put("/nexus-admin/adult-browser/devices/{terminal}")
    async def device_access(request: Request, terminal: str):
        await require(request)
        if terminal not in {str(key) for key in terminals}:
            raise ApiError(404, "unknown_device", "This terminal has not registered with Core.")
        form = await read_json(request, Access)
        await commit(set_access, terminal, form.enabled)
        return response(await asyncio.to_thread(browser_state))

    async def authorized_sites(request):
        terminal = await identity(request)
        sites = await asyncio.to_thread(browser_state, terminal)
        if sites is None:
            raise ApiError(403, "adult_browser_disabled", "Adult browsing is disabled for this device.")
        return sites

    @app.get("/v1/adult/sites")
    async def sites(request: Request):
        return JSONResponse({"sites":await authorized_sites(request)}, headers={"Cache-Control":"no-store"})

    @app.get("/v1/adult/sites/{identifier}")
    async def launch(request: Request, identifier: str):
        for site in await authorized_sites(request):
            if site["id"] == identifier:
                return JSONResponse({"url":site["url"]}, headers={"Cache-Control":"no-store"})
        raise ApiError(404, "site_unavailable", "This website is disabled or no longer available.")
