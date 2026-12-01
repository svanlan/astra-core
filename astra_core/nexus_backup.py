"""Authenticated NEXUS access to the local backup adapter."""
import asyncio
import json
import re

from fastapi import Request

SOCKET = "/run/astra-nexus-backup.sock"


async def request_backup(payload):
    async with asyncio.timeout(24):
        reader, writer = await asyncio.open_unix_connection(SOCKET, limit=65536)
        try:
            writer.write(json.dumps(payload).encode() + b"\n")
            await writer.drain()
            return json.loads(await reader.readline())
        finally:
            writer.close()


def install(app, require, response, ApiError):
    async def dispatch(payload):
        try:
            result = await request_backup(payload)
        except (OSError, TimeoutError, ValueError):
            raise ApiError(503, "backup_unavailable", "The Core backup service is unavailable.") from None
        if "error" in result:
            raise ApiError(502, "backup_failed", result["error"])
        return response(result)

    @app.get("/nexus-admin/backup")
    async def status(request: Request):
        await require(request)
        return await dispatch({"action": "status"})

    @app.post("/nexus-admin/backup/start")
    async def start(request: Request):
        await require(request)
        return await dispatch({"action": "start"})

    @app.post("/nexus-admin/backup/verify/{name}")
    async def verify(request: Request, name: str):
        await require(request)
        if not re.fullmatch(r"astra-\d{8}T\d{6}Z\.tar\.gz\.age", name, re.ASCII):
            raise ApiError(422, "invalid_backup", "Invalid archive name.")
        return await dispatch({"action": "verify", "name": name})
