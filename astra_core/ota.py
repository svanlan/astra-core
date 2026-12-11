"""Staged APK releases in the existing Core service; no device-owner/root privileges."""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import hashlib
import ipaddress
import json
from pathlib import Path
import re
import secrets
import shutil
import sqlite3
import subprocess
import time
from uuid import uuid4

from fastapi import Request
from fastapi.responses import FileResponse, JSONResponse, HTMLResponse, RedirectResponse
from pydantic import BaseModel, ConfigDict, Field

from .nexus_actions import ActionSpec

PACKAGE = "org.astra.terminal"
ROOT = Path("/opt/astra/releases/apk")
ACTIVE = ("awaiting_install", "connecting", "installing", "relaunching", "verifying")


class DeployParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    terminal_id: str = Field(min_length=2, max_length=80)
    build: int = Field(ge=1, le=999999999)
    transport: str = Field(default="app_push", pattern="^(app_push|installer|wireless_adb)$")


class JobParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    job_id: str = Field(pattern=r"^ota_[a-f0-9]{16}$")


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def approved_release(root, build):
    directory = root / f"build-{int(build)}"
    meta = json.loads((directory / "release.json").read_text())
    pin = (root / "trusted-signer.sha256").read_text().strip()
    if (meta.get("package") != PACKAGE or str(meta.get("build")) != str(build)
            or meta.get("signature_verified") is not True
            or not re.fullmatch(r"[a-f0-9]{64}", pin)
            or meta.get("signer_sha256") != pin):
        raise ValueError("Release package or verified signing identity is not approved.")
    apk = directory / f"ASTRA-build-{build}.apk"
    if apk.is_symlink() or sha(apk) != meta.get("sha256"):
        raise ValueError("Release checksum mismatch.")
    return meta, apk


def validate_endpoint(endpoint):
    host, port = endpoint.rsplit(":", 1)
    address = ipaddress.ip_address(host)
    if (address.version != 4 or not address.is_private or address.is_loopback or address.is_link_local
            or not 1024 <= int(port) <= 65535 or int(port) == 5555):
        raise ValueError("An authenticated LAN wireless-debugging endpoint is required.")


def connect_adb(endpoint):
    validate_endpoint(endpoint)
    proc = subprocess.run(["/usr/bin/adb", "connect", endpoint], capture_output=True, text=True, timeout=15)
    if proc.returncode or not any(word in proc.stdout.lower() for word in ("connected to", "already connected")):
        raise ValueError("Paired wireless ADB is unavailable. Check the terminal wireless-debugging address and reconnect.")


def run_adb(endpoint, *args, timeout=20):
    # Only paired TLS endpoints are provisioned; never accept USB IDs or legacy :5555.
    validate_endpoint(endpoint)
    proc = subprocess.run(["/usr/bin/adb", "-s", endpoint, *args], capture_output=True, text=True, timeout=timeout)
    if proc.returncode:
        raise ValueError((proc.stderr or proc.stdout or "Wireless ADB failed")[-400:])
    return proc.stdout


class DeploymentStore:
    def __init__(self, path, root=ROOT):
        self.path, self.root = path, root
        with self.db() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS apk_deployments (
                id TEXT PRIMARY KEY, terminal_id TEXT NOT NULL, build INTEGER NOT NULL,
                transport TEXT NOT NULL, status TEXT NOT NULL, message TEXT NOT NULL,
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL, expires REAL NOT NULL,
                ticket_hash TEXT NOT NULL DEFAULT '', verified_at TEXT)""")

    def db(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        return db

    def update(self, job, status, message, keep_ticket=False):
        with self.db() as db:
            if keep_ticket:
                db.execute("UPDATE apk_deployments SET status=?, message=?, updated_at=? WHERE id=?",
                           (status, message[:500], now(), job))
            else:
                db.execute("UPDATE apk_deployments SET status=?, message=?, updated_at=?, ticket_hash='' WHERE id=?",
                           (status, message[:500], now(), job))

    def jobs(self):
        with self.db() as db:
            db.execute("""UPDATE apk_deployments SET status='expired', ticket_hash='', message='Deployment timed out; inspect terminal and explicitly retry.', updated_at=?
                WHERE expires < ? AND status IN ('awaiting_install','connecting','installing','relaunching','verifying')""", (now(), time.time()))
            return [dict(row) for row in db.execute("SELECT id,terminal_id,build,transport,status,message,created_at,updated_at,expires,verified_at FROM apk_deployments ORDER BY created_at DESC LIMIT 50")]

    def create(self, tid, build, transport):
        # BEGIN IMMEDIATE serializes staged deployment across requests/workers.
        self.jobs()
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            if transport == "app_push":
                # Allow pushing updates to multiple tablets concurrently; only check same terminal
                if db.execute("SELECT 1 FROM apk_deployments WHERE terminal_id=? AND status IN ('connecting','installing','relaunching','verifying')", (tid,)).fetchone():
                    raise ValueError("Finish or cancel the current deployment for this terminal first.")
            else:
                if db.execute("SELECT 1 FROM apk_deployments WHERE status IN ('awaiting_install','connecting','installing','relaunching','verifying')").fetchone():
                    raise ValueError("Finish or cancel the current terminal deployment before staging another.")
            job = "ota_" + uuid4().hex[:16]
            db.execute("INSERT INTO apk_deployments(id,terminal_id,build,transport,status,message,created_at,updated_at,expires) VALUES (?,?,?,?,?,?,?,?,?)",
                       (job, tid, build, transport, "awaiting_install", "Waiting for installation; download is not installation verification.", now(), now(), time.time() + 3600))
        return job

    def ticket(self, job, short=False):
        token = str(secrets.randbelow(90000000)+10000000) if short else secrets.token_urlsafe(32)
        with self.db() as db:
            if short:
                db.execute("UPDATE apk_deployments SET expires=MIN(expires,?) WHERE id=?", (time.time()+900,job))
            result = db.execute("UPDATE apk_deployments SET ticket_hash=? WHERE id=? AND status='awaiting_install' AND expires>?",
                                (hashlib.sha256(token.encode()).hexdigest(), job, time.time()))
            if not result.rowcount:
                raise ValueError("No active installer deployment. Stage a deployment first.")
        return token

    def authorize(self, job, ticket):
        with self.db() as db:
            row = db.execute("SELECT * FROM apk_deployments WHERE id=? AND status='awaiting_install' AND expires>? AND ticket_hash=?",
                             (job, time.time(), hashlib.sha256(ticket.encode()).hexdigest())).fetchone()
        if not ticket or not row:
            raise ValueError("Invalid or expired deployment authorization.")
        return dict(row)


def install_ota(app, store, terminals, check_origin, require_admin, ApiError):
    ota = DeploymentStore(store.path)
    app.state.ota = ota
    tasks = set()

    def queue_diagnostics(tid):
        stamp = now()
        expiry = datetime.fromtimestamp(time.time() + 120, timezone.utc).isoformat(timespec="seconds")
        with ota.db() as db:
            db.execute("INSERT INTO terminal_commands(id,terminal_id,command,args_json,status,created_at,expires_at) VALUES (?,?, 'get_diagnostics','{}','queued',?,?)",
                       ("tcmd_" + uuid4().hex[:12], tid, stamp, expiry))

    def report(tid):
        with ota.db() as db:
            row = db.execute("SELECT state_json,reported_at FROM terminal_reported_state WHERE terminal_id=?", (tid,)).fetchone()
        return (json.loads(row[0]), row[1]) if row else ({}, "")

    def terminal_entry(tid):
        return next((entry for key, entry in terminals.items() if str(key) == str(tid)), None)

    def safe(tid):
        entry = terminal_entry(tid)
        if not entry or (datetime.now(timezone.utc) - entry[1]).total_seconds() > 45:
            raise ValueError("Terminal unavailable. Reconnect and request fresh diagnostics before retrying.")
        state, stamp = report(tid)
        if not stamp or (datetime.now(timezone.utc) - datetime.fromisoformat(stamp)).total_seconds() > 45:
            raise ValueError("Fresh terminal diagnostics required before deployment.")
        sec = state.get("security") or {}
        if sec.get("sentinelArmed") is not False or sec.get("sentinelActive") is not False:
            raise ValueError("SENTINEL armed/active: deployment blocked. Wait for a safe maintenance window.")
        # Event cursors intentionally survive disarm for deduplication/reconnection.
        # Only a current long poll is an independent live monitoring signal.
        waiting = (getattr(app.state, "sentinel_runtime", None) or {}).get("waiting") or {}
        if any(str(key) == str(tid) for key in waiting):
            raise ValueError("SENTINEL listening activity active: deployment blocked.")
        return state

    def verify(job):
        state, stamp = report(job["terminal_id"])
        entry = terminal_entry(job["terminal_id"])
        if (entry and (datetime.now(timezone.utc) - entry[1]).total_seconds() < 45
                and stamp > job["created_at"] and state.get("build_code") == job["build"]):
            with ota.db() as db:
                db.execute("UPDATE apk_deployments SET status='verified', verified_at=?, updated_at=?, ticket_hash='', message='Fresh post-install heartbeat and expected build reported.' WHERE id=?", (now(), now(), job["id"]))
            return True
        return False

    def binding(tid):
        # Provisioned by administrator after Android's authenticated pairing, not browser supplied shell arguments.
        mappings = json.loads((Path(store.path).parent / "ota-wireless.json").read_text())
        item = mappings[tid]
        if item.get("paired_tls") is not True:
            raise ValueError("Authenticated wireless ADB has not been provisioned for this terminal.")
        return item

    async def deploy_wireless(job, tid, build):
        try:
            safe(tid)
            item = binding(tid)
            endpoint = item["endpoint"]
            ota.update(job, "connecting", "Checking authenticated wireless ADB identity and installed package.")
            # Connect only to a provisioned, paired TLS endpoint. No tcpip, root, uninstall, clear, or downgrade.
            await asyncio.to_thread(connect_adb, endpoint)
            await asyncio.to_thread(run_adb, endpoint, "get-state")
            serial = (await asyncio.to_thread(run_adb, endpoint, "shell", "getprop", "ro.serialno")).strip()
            if serial != item["serial"]:
                raise ValueError("Wireless device identity mismatch.")
            installed = await asyncio.to_thread(run_adb, endpoint, "shell", "dumpsys", "package", PACKAGE)
            current = re.search(r"versionCode=(\d+)", installed)
            if not current or int(current[1]) > build:
                raise ValueError("Package missing or downgrade refused; use forward recovery with a higher build number.")
            meta, apk = await asyncio.to_thread(approved_release, ota.root, build)
            sdk = int((await asyncio.to_thread(run_adb, endpoint, "shell", "getprop", "ro.build.version.sdk")).strip())
            abis = (await asyncio.to_thread(run_adb, endpoint, "shell", "getprop", "ro.product.cpu.abilist")).strip().split(",")
            if sdk < meta.get("min_sdk", 1) or (meta.get("abis") and not set(abis).intersection(meta["abis"])):
                raise ValueError("APK is incompatible with the terminal Android version or CPU ABI.")
            safe(tid)
            ota.update(job, "installing", "Installing in place over authenticated wireless ADB; Android enforces existing signer compatibility.")
            result = await asyncio.to_thread(run_adb, endpoint, "install", "-r", str(apk), timeout=180)
            if "Success" not in result:
                raise ValueError("Android did not confirm successful installation. Inspect terminal; data has not been cleared.")
            ota.update(job, "relaunching", "Relaunching ASTRA without clearing application data.")
            await asyncio.to_thread(run_adb, endpoint, "shell", "monkey", "-p", PACKAGE, "-c", "android.intent.category.LAUNCHER", "1")
            ota.update(job, "verifying", "Waiting for post-install heartbeat and build diagnostics.")
            for _ in range(24):
                queue_diagnostics(tid)
                await asyncio.sleep(5)
                row = next(r for r in ota.jobs() if r["id"] == job)
                if row["status"] not in ACTIVE or verify(row):
                    return
            ota.update(job, "verification_failed", "Installer completed but expected fresh build/heartbeat was not verified. Inspect terminal; do not uninstall.")
        except asyncio.CancelledError:
            ota.update(job, "interrupted", "Core restarted during deployment. Inspect installed build before retrying.")
            raise
        except Exception as exc:
            ota.update(job, "failed", str(exc))

    # Restart recovery never silently repeats an install.
    with ota.db() as db:
        db.execute("UPDATE apk_deployments SET status='interrupted',ticket_hash='',message='Core restarted. Inspect terminal and explicitly retry.' WHERE status IN ('connecting','installing','relaunching','verifying')")

    def queue_ota_install(tid: str, job_id: str, build: int, sha256_hex: str, ticket_val: str):
        created = now()
        expires = datetime.fromtimestamp(time.time() + 900, timezone.utc).isoformat(timespec="seconds")
        with ota.db() as db:
            db.execute(
                "INSERT INTO terminal_commands(id,terminal_id,command,args_json,status,created_at,expires_at) VALUES(?,?,?,?, 'queued',?,?)",
                ("tcmd_" + uuid4().hex[:12], tid, "ota_install",
                 json.dumps({"job_id": job_id, "build": build, "sha256": sha256_hex, "ticket": ticket_val}),
                 created, expires),
            )

    def sentinel_clear_for(tid: str):
        waiting = (getattr(app.state, "sentinel_runtime", None) or {}).get("waiting") or {}
        if any(str(key) == str(tid) for key in waiting):
            raise ValueError("SENTINEL is actively listening on this terminal; disarm before updating.")
        state, _ = report(tid)
        sec = state.get("security") or {}
        if sec.get("sentinelArmed") is True or sec.get("sentinelActive") is True:
            raise ValueError("SENTINEL is armed on this terminal; disarm before updating.")
        return state

    async def start(params, target, request):
        tid, build, transport = params["terminal_id"], params["build"], params["transport"]
        try:
            meta, _ = await asyncio.to_thread(approved_release, ota.root, build)
            if transport == "app_push":
                state = sentinel_clear_for(tid)
                # Clear any stale awaiting_install/expired jobs for this terminal so 1-click never jams
                with ota.db() as db:
                    db.execute("UPDATE apk_deployments SET status='canceled',ticket_hash='',message='Superseded by new update.' WHERE terminal_id=? AND status IN ('awaiting_install','expired','failed','interrupted')", (tid,))
            else:
                state = safe(tid)
            if int(state.get("build_code", 0)) > build:
                raise ValueError("Android downgrade refused. Use a higher-numbered forward recovery release.")
            if transport == "wireless_adb":
                binding(tid)
                if not shutil.which("adb"):
                    raise ValueError("Core wireless ADB is unavailable; use 1-Click In-App Update.")
            job = ota.create(tid, build, transport)
            if transport == "app_push":
                tok = ota.ticket(job, short=False)
                queue_ota_install(tid, job, build, meta.get("sha256", ""), tok)
                ota.update(job, "awaiting_install", f"Sent Build {build} directly to terminal over Wi-Fi. Tap Update on the tablet screen when prompted.", keep_ticket=True)
                return {"verified": True, "summary": f"Update Build {build} pushed to tablet over Wi-Fi.", "details": {"job_id": job}}
            if transport == "wireless_adb":
                task = asyncio.create_task(deploy_wireless(job, tid, build))
                tasks.add(task)
                task.add_done_callback(tasks.discard)
            return {"verified": True, "summary": "Deployment staged; installation is not yet verified.", "details": {"job_id": job}}
        except (ValueError, OSError, KeyError) as exc:
            raise ApiError(409, "deployment_blocked", str(exc)) from None

    async def cancel(params, target, request):
        row = next((r for r in ota.jobs() if r["id"] == params["job_id"]), None)
        if not row or row["status"] not in ("awaiting_install", "expired", "verification_failed", "failed", "interrupted"):
            raise ApiError(409, "deployment_busy", "An installation in progress cannot be canceled safely.")
        ota.update(row["id"], "canceled", "Download authorization revoked. Any Android installer already open must be canceled on the terminal.")
        return {"verified": True, "summary": "Deployment authorization revoked."}

    async def refresh(params, target, request):
        for tid in terminals:
            queue_diagnostics(str(tid))
        return {"verified": True, "summary": "Fresh terminal build and health diagnostics requested."}

    for name, model, handler, description in (
        ("deployment.start", DeployParams, start, "Stage one verified APK for one idle, disarmed terminal"),
        ("deployment.cancel", JobParams, cancel, "Revoke a pending deployment download"),
        ("deployment.refresh", None, refresh, "Request fresh build and health diagnostics"),
    ):
        app.state.nexus_actions.register(ActionSpec(name, "astra", "sensitive", True, 20, description, model, handler))

    @app.get("/nexus-api/deployment", include_in_schema=False)
    async def overview(request: Request):
        await require_admin(request)
        releases = []
        for directory in sorted(
            ota.root.glob("build-*"),
            key=lambda d: int(d.name[6:]) if d.name[6:].isdigit() else -1,
            reverse=True,
        ):
            if not re.fullmatch(r"build-[1-9][0-9]{0,8}", directory.name):
                continue
            build = int(directory.name[6:])
            try:
                meta, _ = await asyncio.to_thread(approved_release, ota.root, build)
                releases.append({**meta, "approved": True})
            except (ValueError, OSError, KeyError):
                releases.append({"build": build, "approved": False})
        jobs = ota.jobs()
        for job in jobs:
            if job["status"] in ("awaiting_install", "verifying", "interrupted", "verification_failed"):
                verify(job)
        fleet = []
        for key, (terminal, seen) in terminals.items():
            tid = str(key)
            state, stamp = report(tid)
            try:
                safe(tid)
                gate = "ready"
            except ValueError as exc:
                gate = str(exc)
            try:
                wireless = bool(binding(tid)) and bool(shutil.which("adb"))
            except (ValueError, OSError, KeyError):
                wireless = False
            fleet.append({"id": tid, "name": terminal.name, "seen": seen.isoformat(), "reported_at": stamp,
                          "build": state.get("build_code"), "gate": gate, "wireless_adb": wireless})
        return JSONResponse({"releases": releases, "terminals": fleet, "history": ota.jobs(),
            "recovery": "Never uninstall or clear data. Same-build repair requires the same signer. Android may reject downgrades: retain build 93 as recovery source and publish its known-good code with a higher build number and the same signing identity. Installer-only terminals require Update/Open on-screen; automatic relaunch requires paired wireless ADB."}, headers={"Cache-Control": "no-store"})

    @app.post("/nexus-api/deployment/wireless", include_in_schema=False)
    async def provision_wireless(request: Request):
        await require_admin(request)
        # Pairing codes never enter action audit, URLs or persistent configuration.
        body = await request.body()
        if len(body) > 1024:
            raise ApiError(422, "invalid_pairing", "Pairing request is too large.")
        try:
            params = json.loads(body)
            tid, endpoint, serial = params["terminal_id"], params["endpoint"], params["serial"]
            if not terminal_entry(tid) or not re.fullmatch(r"[A-Za-z0-9_-]{4,80}", serial):
                raise ValueError("Registered terminal and expected hardware serial are required.")
            validate_endpoint(endpoint)
            pairing, code = params.get("pair_endpoint", ""), params.get("code", "")
            if pairing or code:
                validate_endpoint(pairing)
                if pairing.split(":")[0] != endpoint.split(":")[0] or not re.fullmatch(r"[0-9]{6}", code):
                    raise ValueError("Pairing code/address mismatch.")
                proc = await asyncio.to_thread(subprocess.run, ["/usr/bin/adb", "pair", pairing], input=code + "\n", capture_output=True, text=True, timeout=30)
                if proc.returncode or "successfully paired" not in proc.stdout.lower():
                    raise ValueError("Android rejected or timed out pairing. Generate a fresh code on the terminal.")
            await asyncio.to_thread(connect_adb, endpoint)
            actual = (await asyncio.to_thread(run_adb, endpoint, "shell", "getprop", "ro.serialno")).strip()
            if actual != serial:
                raise ValueError("Hardware serial does not match the selected terminal.")
            # Android 11+ TLS wireless pairing only; legacy Android uses the normal installer.
            sdk = int((await asyncio.to_thread(run_adb, endpoint, "shell", "getprop", "ro.build.version.sdk")).strip())
            if sdk < 30:
                raise ValueError("Use Android installer on Android 10 and lower; legacy TCP debugging is not supported.")
            path = Path(store.path).parent / "ota-wireless.json"
            mappings = json.loads(path.read_text()) if path.exists() else {}
            mappings[tid] = {"endpoint": endpoint, "serial": serial, "paired_tls": True}
            temporary = path.with_suffix(".tmp")
            temporary.write_text(json.dumps(mappings))
            temporary.chmod(0o600)
            temporary.replace(path)
            return JSONResponse({"verified": True, "message": "Authenticated wireless identity verified; terminal ready for staged deployment."}, headers={"Cache-Control": "no-store"})
        except (ValueError, KeyError, OSError, subprocess.SubprocessError):
            raise ApiError(409, "wireless_unavailable", "Wireless pairing/identity verification failed. Check Android pairing and connection ports, code and serial; no deployment was started.") from None

    @app.post("/nexus-api/deployment/{job}/download", include_in_schema=False)
    async def ticket(request: Request, job: str):
        await require_admin(request)
        try:
            row = next(r for r in ota.jobs() if r["id"] == job)
            # Issuing/downloading an approved APK does not interrupt the app.
            # Installation staging and wireless install retain the live SENTINEL gate.
            token = ota.ticket(job, short=True)
        except (ValueError, StopIteration) as exc:
            raise ApiError(409, "download_blocked", str(exc)) from None
        return JSONResponse({"path": "/update", "code": token, "expires_at": min(row["expires"],time.time()+900)}, headers={"Cache-Control": "no-store"})

    short_attempts = {}

    @app.get("/update", include_in_schema=False)
    async def update_page(request: Request):
        return HTMLResponse("""<!doctype html><html><meta name="viewport" content="width=device-width,initial-scale=1"><title>ASTRA Update</title>
<style>body{font:22px sans-serif;background:#111;color:#eee;max-width:480px;margin:60px auto;padding:24px}input,button{font:inherit;padding:16px;width:100%;box-sizing:border-box;margin:12px 0}button{background:#ffb13b;border:0}label{display:block}</style>
<h1>ASTRA Update</h1><p>Enter the 8-digit access code issued by NEXUS.</p><form method="post" action="/update"><label>Access code<input name="code" inputmode="numeric" autocomplete="off" required pattern="[0-9]{8}" maxlength="8"></label><button>Download update</button></form><p>Choose Update, then Open. Do not uninstall ASTRA.</p></html>""", headers={"Cache-Control":"no-store","Content-Security-Policy":"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'"})

    @app.post("/update", include_in_schema=False)
    async def update_download(request: Request):
        from urllib.parse import parse_qs
        peer=request.client.host
        if not ipaddress.ip_address(peer).is_private:
            raise ApiError(403,"lan_only","LAN access required.")
        # Bound guessing across all LAN clients as well as each individual address.
        clock=time.monotonic()
        for key in list(short_attempts):
            short_attempts[key]=[at for at in short_attempts[key] if clock-at<60]
            if not short_attempts[key]:short_attempts.pop(key)
        if len(short_attempts.get(peer,[]))>=5 or len(short_attempts.get('*',[]))>=15:
            raise ApiError(429,"try_later","Wait one minute before trying another code.")
        short_attempts.setdefault(peer,[]).append(clock);short_attempts.setdefault('*',[]).append(clock)
        body=await request.body()
        if len(body)>100:raise ApiError(403,"invalid_code","Invalid access code.")
        code=parse_qs(body.decode(errors='replace')).get('code',[''])[0]
        if not re.fullmatch(r'[0-9]{8}',code):raise ApiError(403,"invalid_code","Enter the 8-digit access code.")
        with ota.db() as db:
            row=db.execute("SELECT id FROM apk_deployments WHERE status='awaiting_install' AND expires>? AND ticket_hash=?",(time.time(),hashlib.sha256(code.encode()).hexdigest())).fetchone()
        if not row:raise ApiError(403,"invalid_code","Code expired or rejected. Request a new code in NEXUS.")
        # Keep the code out of subsequent URLs and web access logs; retain Range support.
        reply=RedirectResponse('/v1/apk/'+row[0],status_code=303)
        reply.set_cookie('astra_ota',code,max_age=900,httponly=True,samesite='strict',path='/v1/apk/')
        reply.headers['Cache-Control']='no-store'
        return reply

    @app.api_route("/v1/ota/download/{job}", methods=["GET", "HEAD"], include_in_schema=False)
    @app.api_route("/v1/apk/{job}", methods=["GET", "HEAD"], include_in_schema=False)
    async def download(request: Request, job: str, ticket: str = ""):
        try:
            peer = ipaddress.ip_address(request.client.host)
            if not peer.is_private:
                raise ValueError("LAN access required.")
            row = ota.authorize(job, ticket or request.cookies.get('astra_ota',''))
            _, apk = await asyncio.to_thread(approved_release, ota.root, row["build"])
        except (ValueError, OSError, KeyError):
            raise ApiError(403, "download_rejected", "Invalid, expired, unavailable, or SENTINEL-blocked deployment.") from None
        return FileResponse(apk, media_type="application/vnd.android.package-archive", filename=apk.name,
                            headers={"Cache-Control": "private, no-store", "Referrer-Policy": "no-referrer"})
