"""NEXUS read model for local and synchronized recovery records."""
import asyncio
from datetime import datetime, timezone
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import time

from fastapi import Request
from pydantic import BaseModel, Field, model_validator

from .plex import plex_health

REGISTRY = Path("/usr/local/lib/astra/recovery/procedures.json")
REMOTE = Path("/run/astra-recovery-astra2.sqlite3")
CORE = "core"
MANAGED = {"core-service", "core-readiness", "core-database", "nexus-backend", "home-assistant",
           "plex", "speech", "encrypted-backup", "sonarr", "radarr", "prowlarr", "qbittorrent",
           "music-assistant", "ATLAS", "SOVEREIGN", "astra-2-ollama"}


class Maintenance(BaseModel):
    enabled: bool


class Threshold(BaseModel):
    failure_threshold: int = Field(ge=2, le=10)


class StorageThresholds(BaseModel):
    warning: int = Field(gt=0, lt=100, strict=True)
    critical: int = Field(gt=0, lt=100, strict=True)
    emergency: int = Field(gt=0, lt=100, strict=True)

    @model_validator(mode="after")
    def ordered(self):
        if not self.warning < self.critical < self.emergency:
            raise ValueError("Warning, critical, and emergency must increase in order.")
        return self


def query(db, statement, *values):
    try:
        return [dict(row) for row in db.execute(statement, values)]
    except sqlite3.OperationalError as error:
        if "no such table" in str(error):
            return []
        raise


def host_data(path, host):
    empty = {"host": host, "source": "local" if host == CORE else "synchronized",
             "last_check": None, "stale": True, "interval": 120, "services": [],
             "storage": None, "hardware": None, "incidents": [], "executions": [], "eligible_approvals": [], "threshold": None}
    try:
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=2)) as db:
            db.row_factory = sqlite3.Row
            services = query(db, "SELECT * FROM watchdog_state WHERE host=? ORDER BY service", host)
            incidents = query(db, """SELECT id,host,service,opened,updated,closed,evidence FROM recovery_incidents
                                      WHERE host=? ORDER BY closed IS NOT NULL, updated DESC LIMIT 200""", host)
            executions = query(db, """SELECT started,procedure,attempts,report FROM recovery_execution
                                       ORDER BY started DESC LIMIT 100""")
            samples = query(db, """SELECT checked,total,used,available,percent,severity FROM storage_samples
                                    WHERE host=? ORDER BY hour DESC LIMIT 25""", host)
            hardware_rows = query(db, "SELECT checked,payload FROM hardware_latest WHERE host=?", host)
            policy = query(db, "SELECT approved FROM recovery_automation_policy WHERE host=?", host)
            config = query(db, "SELECT threshold FROM watchdog_configuration WHERE host=?", host)
    except (OSError, sqlite3.Error):
        return empty
    hardware = None
    if hardware_rows:
        hardware = json.loads(hardware_rows[0]["payload"])
        hardware.pop("cpu_ticks", None)
        hardware["stale"] = time.time() - hardware_rows[0]["checked"] > 360
    storage = samples[0].copy() if samples else None
    if storage:
        baseline = samples[-1]
        elapsed = storage["checked"] - baseline["checked"]
        storage["growth_per_day"] = (storage["used"] - baseline["used"]) * 86400 / elapsed if elapsed >= 21600 else None
        storage["history"] = samples
        storage["stale"] = time.time() - storage["checked"] > 360
    last = max((row["checked"] for row in services), default=None)
    for item in incidents:
        item["evidence"] = json.loads(item["evidence"])
    for item in executions:
        item["report"] = json.loads(item["report"])
    return {**empty, "last_check": last, "stale": last is None or time.time() - last > 360,
            "services": services, "storage": storage, "hardware": hardware, "incidents": incidents, "executions": executions,
            "eligible_approvals": json.loads(policy[0]["approved"]) if policy else [],
            "threshold": config[0]["threshold"] if config else None}


def overview(store):
    hosts = [host_data(store.path.with_name("core-recovery-history.sqlite3"), CORE), host_data(REMOTE, "astra-2")]
    try:
        procedures = json.loads(REGISTRY.read_text())
    except (OSError, ValueError):
        procedures = []
    with store.connection() as db:
        maintenance = {row["id"]: bool(row["enabled"]) for row in db.execute("SELECT * FROM recovery_maintenance")}
        threshold = db.execute("SELECT value FROM recovery_settings WHERE id='failure_threshold'").fetchone()
        storage = db.execute("SELECT value FROM recovery_settings WHERE id='storage_thresholds'").fetchone()
    return {"storage_thresholds": json.loads(storage[0]) if storage else None, "hosts": hosts, "procedures": procedures, "maintenance": maintenance,
            "threshold": int(threshold[0]) if threshold else None}


def store_setting(store, table, key, value):
    with store.connection() as db:
        if table == "maintenance":
            db.execute("INSERT OR REPLACE INTO recovery_maintenance VALUES(?,?)", (key, value))
        else:
            db.execute("INSERT OR REPLACE INTO recovery_settings VALUES(?,?)", (key, value))
        db.execute("INSERT INTO audit(action,target,modified) VALUES(?,?,?)",
                   ("recovery." + table, key, datetime.now(timezone.utc).isoformat()))


def install(app, store, require, response, read_json, ApiError):
    async def state():
        return await asyncio.to_thread(overview, store)

    @app.get("/nexus-admin/recovery")
    async def status(request: Request):
        await require(request)
        return response(await state())

    @app.put("/nexus-admin/recovery/maintenance/{service}")
    async def maintenance(request: Request, service: str):
        await require(request)
        if service not in MANAGED:
            raise ApiError(404, "unsupported_service", "Only Core-observed services support this control.")
        form = await read_json(request, Maintenance)
        await asyncio.to_thread(store_setting, store, "maintenance", service, form.enabled)
        return response({"saved": True})

    @app.put("/nexus-admin/recovery/settings")
    async def settings(request: Request):
        await require(request)
        form = await read_json(request, Threshold)
        await asyncio.to_thread(store_setting, store, "settings", "failure_threshold", form.failure_threshold)
        return response({"saved": True})

    @app.put("/nexus-admin/recovery/storage-thresholds")
    async def storage_thresholds(request: Request):
        await require(request)
        form = await read_json(request, StorageThresholds)
        await asyncio.to_thread(store_setting, store, "settings", "storage_thresholds", form.model_dump_json())
        return response({"saved": True})

    @app.post("/nexus-admin/recovery/diagnose/{procedure}")
    async def diagnose(request: Request, procedure: str):
        await require(request)
        data = await state()
        if not any(item["id"] == procedure for item in data["procedures"]):
            raise ApiError(404, "unknown_procedure", "Recovery procedure is not registered.")
        if procedure == "plex":
            return response(await plex_health())
        monitor = app.state.infrastructure
        if procedure in {"sonarr", "radarr", "prowlarr", "qbittorrent", "music-assistant"}:
            records = await asyncio.to_thread(monitor.stored)
            return response(await monitor.test(procedure, records.get(procedure, {})))
        raise ApiError(409, "local_diagnostics_only", "Use the Recovery Library on its owning host for this diagnostic.")

    @app.post("/nexus-admin/recovery/execute/{procedure}")
    async def execute(request: Request, procedure: str):
        await require(request)
        raise ApiError(403, "local_recovery_only", "The native service or its local operator owns this corrective action.")
