"""Service-scoped encrypted credentials and write-only NEXUS management."""
import asyncio
import json
import re
from datetime import datetime, timezone

from cryptography.fernet import Fernet, InvalidToken
from fastapi import Request
from pydantic import BaseModel, ConfigDict, Field, SecretStr

from .infrastructure import SERVICES, configured_endpoint
from .vault import service_vault_key

SERVICE_NAME = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")


class Credential(BaseModel):
    model_config = ConfigDict(extra="forbid")
    description: str = Field(default="", max_length=160)
    kind: str = Field(pattern="^(token|login)$")
    token: SecretStr | None = None
    username: SecretStr | None = None
    password: SecretStr | None = None


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Vault:
    def __init__(self, store):
        self.store = store

    def cipher(self):
        key = service_vault_key()
        if key is None:
            return None
        return Fernet(key)

    def list(self):
        with self.store.connection() as db:
            return [dict(row) for row in db.execute(
                "SELECT service, description, kind, created, modified FROM service_credentials ORDER BY service")]

    def resolve(self, service):
        if not SERVICE_NAME.fullmatch(service):
            return None
        with self.store.connection() as db:
            row = db.execute("SELECT ciphertext FROM service_credentials WHERE service=?", (service,)).fetchone()
        if row is None:
            return None
        cipher = self.cipher()
        if cipher is None:
            raise ValueError("Vault key unavailable.")
        value = json.loads(cipher.decrypt(row["ciphertext"]))
        if value.get("service") != service:
            raise ValueError("Credential service mismatch.")
        return value

    def save(self, service, form):
        if not SERVICE_NAME.fullmatch(service):
            raise ValueError("Use lowercase letters, numbers, dots, underscores, or hyphens for service names.")
        cipher = self.cipher()
        if cipher is None:
            raise ValueError("Vault encryption key is unavailable.")
        values = {key: value.get_secret_value() for key in ("token", "username", "password")
                  if (value := getattr(form, key)) is not None}
        if (form.kind == "login" and service in SERVICES and service != "qbittorrent") or any(
                not value or len(value) > 4096 or any(ord(char) < 32 or ord(char) == 127 for char in value)
                for value in values.values()) or ("token" in values and not values["token"].isascii()):
            raise ValueError("Invalid credentials for this service.")
        with self.store.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute("SELECT kind,created FROM service_credentials WHERE service=?", (service,)).fetchone()
            stamp = now()
            if not values:
                if existing is None or existing["kind"] != form.kind:
                    raise ValueError("Enter the new credential value.")
                db.execute("UPDATE service_credentials SET description=?,modified=? WHERE service=?",
                           (form.description, stamp, service))
                operation = "vault.metadata"
            else:
                expected = {"token"} if form.kind == "token" else {"username", "password"}
                if set(values) != expected:
                    raise ValueError("Provide all credential fields for this method.")
                encrypted = cipher.encrypt(json.dumps({"service": service, "kind": form.kind, **values}).encode())
                db.execute("""INSERT INTO service_credentials VALUES(?,?,?,?,?,?) ON CONFLICT(service)
                    DO UPDATE SET description=excluded.description,kind=excluded.kind,
                    modified=excluded.modified,ciphertext=excluded.ciphertext""",
                           (service, form.description, form.kind, stamp, stamp, encrypted))
                operation = "vault.rotate" if existing else "vault.add"
            self.audit(db, operation, service)

    @staticmethod
    def audit(db, operation, service):
        db.execute("INSERT INTO audit(action,target,modified) VALUES(?,?,?)", (operation, service, now()))

    def delete(self, service):
        with self.store.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            if service in SERVICES:
                row = db.execute("SELECT enabled FROM infrastructure_monitor WHERE id=?", (service,)).fetchone()
                if row is None or row["enabled"]:
                    raise ValueError("Disable this service in Infrastructure Settings before deleting its credential.")
            if db.execute("DELETE FROM service_credentials WHERE service=?", (service,)).rowcount:
                self.audit(db, "vault.delete", service)


def install(app, vault, monitor, require, response, read_json, ApiError):
    def service_key(service):
        if not SERVICE_NAME.fullmatch(service):
            raise ApiError(422, "invalid_service", "Use lowercase letters, numbers, dots, underscores, or hyphens for service names.")

    async def change(action, *args):
        try:
            return await asyncio.to_thread(action, *args)
        except (ValueError, InvalidToken) as error:
            raise ApiError(422, "vault_invalid", str(error) if isinstance(error, ValueError) else
                           "Vault credentials cannot be decrypted.") from None

    @app.get("/nexus-admin/vault")
    async def listing(request: Request):
        await require(request)
        return response({"ready": await change(vault.cipher) is not None, "credentials": await change(vault.list),
                         "services": [{"id": key, "name": name, "endpoint": configured_endpoint(key, port)[0]}
                                      for key, (name, port) in SERVICES.items()],
                         "audit": [row for row in await change(vault.store.audit) if row["action"].startswith("vault.")]})

    @app.put("/nexus-admin/vault/{service}")
    async def save(request: Request, service: str):
        await require(request)
        service_key(service)
        form = await read_json(request, Credential, limit=16000)
        await change(vault.save, service, form)
        if service in SERVICES:
            monitor.wake.set()
        return response({"saved": True})

    @app.delete("/nexus-admin/vault/{service}")
    async def delete(request: Request, service: str):
        await require(request)
        service_key(service)
        await change(vault.delete, service)
        if service in SERVICES:
            monitor.wake.set()
        return response({"deleted": True})

    @app.post("/nexus-admin/vault/{service}/test")
    async def test(request: Request, service: str):
        await require(request)
        if service not in SERVICES:
            raise ApiError(422, "untested_service", "Connection testing is only available for built-in monitored services.")
        records = await change(monitor.stored)
        result = await monitor.test(service, records.get(service, {}))
        with vault.store.connection() as db:
            vault.audit(db, "vault.test." + result["status"], service)
        return response(result)
