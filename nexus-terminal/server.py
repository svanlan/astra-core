"""Isolated operator PTY service. Entrypoint binds to the SSH-forwarded loopback."""
import asyncio
from collections import deque
from contextlib import asynccontextmanager, suppress
import fcntl
import hashlib
import hmac
import json
import logging
import os
from pathlib import Path
import pty
import re
import secrets
import signal
import struct
import termios
import time

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse

BASE = Path(__file__).resolve().parent
ORIGIN = "http://127.0.0.1:8767"
STATE = Path(os.environ.get("NEXUS_TERMINAL_STATE", "/var/lib/astra-terminal"))
PROFILES = Path("/etc/astra-terminal/profiles.json")
SESSION_SECONDS = 60 * 60
COOKIE = "astra_terminal_session"
log = logging.getLogger("uvicorn.error")
HEADER = {
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; connect-src 'self' ws://127.0.0.1:8767; frame-ancestors http://127.0.0.1:8766; base-uri 'none'; form-action 'self'",
}


def transport(request, *, verify_origin=False):
    return (request.client is not None and request.client.host == "127.0.0.1"
            and request.headers.get("host") == "127.0.0.1:8767"
            and (not verify_origin or request.headers.get("origin") == ORIGIN)
            and (request.headers.get("sec-fetch-site") not in {"cross-site", "same-site"}
                 or (not verify_origin and request.url.path == "/"
                     and request.headers.get("sec-fetch-site") == "same-site"
                     and request.headers.get("sec-fetch-dest") == "iframe")))


def password_hash(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=65536, r=8, p=1, maxmem=96 * 1024 * 1024)


def enrolled_hash(password):
    if not 14 <= len(password) <= 256:
        raise ValueError("Use 14–256 characters.")
    salt = secrets.token_bytes(32)
    return salt.hex() + ":" + password_hash(password, salt).hex()


def set_password(password, state=STATE):
    encoded = enrolled_hash(password)
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = state / (".password-" + secrets.token_hex(12))
    try:
        descriptor = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w") as out:
            out.write(encoded + "\n")
        tmp.replace(state / "password.scrypt")
    finally:
        tmp.unlink(missing_ok=True)


def profile_config(path=PROFILES):
    if not path.is_file():
        return {}
    raw = json.loads(path.read_text())
    if not isinstance(raw, dict) or len(raw) > 16:
        raise ValueError("Invalid terminal profile file.")
    profiles = {}
    for name, item in raw.items():
        host, user = item["host"], item["user"]
        port = item.get("port", 22)
        key = Path(item["identity"])
        if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._-]{0,39}", name)
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]{0,252}", host)
                or not re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", user)
                or type(port) is not int or not 1 <= port <= 65535
                or ".." in key.parts or not key.is_absolute() or not key.is_relative_to("/var/lib/astra-terminal/keys")):
            raise ValueError("Invalid terminal profile.")
        profiles[name] = dict(host=host, user=user, port=port, identity=str(key), type="SSH")
    return profiles


def ssh_command(profile):
    return ["/usr/bin/ssh", "-F", "/dev/null", "-tt", "-p", str(profile["port"]),
            "-oBatchMode=yes", "-oIdentitiesOnly=yes", "-oStrictHostKeyChecking=yes",
            "-oUserKnownHostsFile=/etc/astra-terminal/known_hosts", "-oGlobalKnownHostsFile=/dev/null",
            "-oForwardAgent=no", "-oForwardX11=no", "-oClearAllForwardings=yes",
            "-oConnectTimeout=8", "-oServerAliveInterval=20", "-oServerAliveCountMax=3",
            "-i", profile["identity"], "--", profile["user"] + "@" + profile["host"]]


class Pty:
    def __init__(self, profile, command):
        self.profile = profile
        self.data = bytearray()
        self.next_offset = 0
        self.live = True
        self.attached = False
        self.changed = asyncio.Event()
        self.loop = asyncio.get_running_loop()
        self.pid, self.fd = pty.fork()
        if self.pid == 0:
            try:
                os.execve(command[0], command, {"HOME": str(STATE), "PATH": "/usr/bin:/bin",
                                                "TERM": "xterm-256color", "LANG": "C.UTF-8"})
            finally:
                os._exit(127)
        os.set_blocking(self.fd, False)
        self.loop.add_reader(self.fd, self.read)

    def read(self):
        try:
            chunk = os.read(self.fd, 8192)
        except BlockingIOError:
            return
        except OSError:
            chunk = b""
        if not chunk:
            self.stop()
            return
        self.next_offset += len(chunk)
        self.data.extend(chunk)
        self.changed.set()
        if len(self.data) > 65536:
            del self.data[:-65536]

    def stop(self):
        if not self.live:
            return
        self.live = False
        self.changed.set()
        self.loop.remove_reader(self.fd)
        os.close(self.fd)
        with suppress(ProcessLookupError):
            os.kill(self.pid, signal.SIGHUP)
        self.loop.create_task(self.reap())

    async def reap(self):
        for _ in range(20):
            with suppress(ChildProcessError):
                if os.waitpid(self.pid, os.WNOHANG)[0]:
                    return
            await asyncio.sleep(.1)
        with suppress(ProcessLookupError):
            os.kill(self.pid, signal.SIGKILL)
        with suppress(ChildProcessError):
            await asyncio.to_thread(os.waitpid, self.pid, 0)


async def small_json(request):
    data = bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data) > 4096:
            raise HTTPException(413)
    try:
        value = json.loads(data)
    except (ValueError, UnicodeError):
        raise HTTPException(400) from None
    if not isinstance(value, dict):
        raise HTTPException(400)
    return value


def create_app(state=STATE, profiles=None, command=ssh_command, clock=time.monotonic):
    profiles = profile_config() if profiles is None else profiles
    sessions, unlocked = {}, {}
    attempts = deque(maxlen=5)
    checking = asyncio.Lock()

    @asynccontextmanager
    async def lifespan(_):
        try:
            yield
        finally:
            for terminal in sessions.values():
                terminal.stop()

    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)

    def guarded(request, mutation=False):
        if not transport(request, verify_origin=mutation):
            raise HTTPException(404)

    def authorized(request):
        token = request.cookies.get(COOKIE, "")
        expiry = unlocked.get(token)
        if not expiry or expiry <= clock():
            unlocked.pop(token, None)
            return None
        return token

    def require(request, mutation=False):
        guarded(request, mutation)
        if not (token := authorized(request)):
            raise HTTPException(401)
        return token

    @app.get("/")
    @app.get("/assets/{file}")
    async def page(request: Request, file: str = "index.html"):
        guarded(request)
        if file not in {"index.html", "terminal.js", "terminal.css", "xterm.js", "xterm.css", "Rajdhani.ttf"}:
            raise HTTPException(404)
        return FileResponse(BASE / "web" / file, headers=HEADER)

    @app.post("/api/unlock")
    async def authenticate(request: Request):
        guarded(request, True)
        data = await small_json(request)
        password = data.get("password")
        if not isinstance(password, str) or not 1 <= len(password) <= 256:
            raise HTTPException(400)
        if checking.locked():
            raise HTTPException(429)
        async with checking:
            now = clock()
            while attempts and attempts[0] < now - 300:
                attempts.popleft()
            if len(attempts) >= 5:
                raise HTTPException(429)
            try:
                salt, digest = (state / "password.scrypt").read_text().strip().split(":")
            except FileNotFoundError:
                raise HTTPException(503, "Master password enrollment required.") from None
            candidate = await asyncio.to_thread(password_hash, password, bytes.fromhex(salt))
            if not hmac.compare_digest(candidate, bytes.fromhex(digest)):
                attempts.append(clock())
                log.warning("Terminal unlock rejected")
                raise HTTPException(401)
            attempts.clear()
            unlocked.clear()
            token = secrets.token_urlsafe(32)
            unlocked[token] = clock() + SESSION_SECONDS
            reply = JSONResponse({"unlocked": True, "remaining": SESSION_SECONDS}, headers=HEADER)
            reply.set_cookie(COOKIE, token, httponly=True, secure=True, samesite="strict", max_age=SESSION_SECONDS)
            log.info("Terminal workspace unlocked")
            return reply

    @app.post("/api/extend")
    async def extend_session(request: Request):
        token = require(request, True)
        unlocked[token] = clock() + SESSION_SECONDS
        reply = JSONResponse({"unlocked": True, "remaining": SESSION_SECONDS}, headers=HEADER)
        reply.set_cookie(COOKIE, token, httponly=True, secure=True, samesite="strict", max_age=SESSION_SECONDS)
        log.info("Terminal workspace session extended")
        return reply

    @app.post("/api/lock")
    async def lock(request: Request):
        token = require(request, True)
        unlocked.pop(token, None)
        response = JSONResponse({"unlocked": False}, headers=HEADER)
        response.delete_cookie(COOKIE, httponly=True, secure=True, samesite="strict")
        log.info("Terminal workspace locked")
        return response

    @app.post("/api/password")
    async def change_password(request: Request):
        token = require(request, True)
        data = await small_json(request)
        previous, new = data.get("previous"), data.get("new")
        if (not isinstance(previous, str) or not 1 <= len(previous) <= 256
                or not isinstance(new, str) or not 14 <= len(new) <= 256):
            raise HTTPException(400)
        if checking.locked():
            raise HTTPException(429)
        async with checking:
            while attempts and attempts[0] < clock() - 300:
                attempts.popleft()
            if len(attempts) >= 5:
                raise HTTPException(429)
            salt, digest = (state / "password.scrypt").read_text().strip().split(":")
            candidate = await asyncio.to_thread(password_hash, previous, bytes.fromhex(salt))
            if not hmac.compare_digest(candidate, bytes.fromhex(digest)):
                attempts.append(clock())
                raise HTTPException(401)
            if authorized(request) != token:
                raise HTTPException(401)
            await asyncio.to_thread(set_password, new, state)
            attempts.clear()
            unlocked.clear()
            response = JSONResponse({"unlocked": False}, headers=HEADER)
            response.delete_cookie(COOKIE, httponly=True, secure=True, samesite="strict")
            log.info("Terminal master password rotated")
            return response

    @app.get("/api/status")
    async def status(request: Request):
        guarded(request)
        token = authorized(request)
        if not token:
            return JSONResponse({"unlocked": False, "enrolled": (state / "password.scrypt").is_file()}, headers=HEADER)
        return JSONResponse({"unlocked": True, "remaining": max(0, unlocked[token] - clock()), "profiles": {
            name: {field: profile[field] for field in ("host", "user", "type")}
            for name, profile in profiles.items()}, "sessions": [
                {"id": key, "profile": terminal.profile, "live": terminal.live, "attached": terminal.attached}
                for key, terminal in sessions.items()]}, headers=HEADER)

    @app.post("/api/sessions")
    async def spawn(request: Request):
        require(request, True)
        data = await small_json(request)
        name = data.get("profile")
        if not isinstance(name, str) or name not in profiles:
            raise HTTPException(422)
        if not authorized(request):
            raise HTTPException(401)
        if len(sessions) >= 6:
            raise HTTPException(429, "End an existing session before opening another.")
        key = secrets.token_urlsafe(18)
        sessions[key] = Pty(name, command(profiles[name]))
        log.info("Terminal session opened for configured profile %s", name)
        return JSONResponse({"id": key}, headers=HEADER)

    @app.delete("/api/sessions/{key}")
    async def terminate(key: str, request: Request):
        require(request, True)
        terminal = sessions.pop(key, None)
        if terminal is None:
            raise HTTPException(404)
        terminal.stop()
        log.info("Terminal session ended for configured profile %s", terminal.profile)
        return JSONResponse({"terminated": True}, headers=HEADER)

    @app.websocket("/ws/{key}")
    async def attach(ws: WebSocket, key: str):
        token = authorized(ws)
        terminal = sessions.get(key)
        if not transport(ws, verify_origin=True) or not token or not terminal or terminal.attached:
            await ws.close(code=1008)
            return
        terminal.attached = True
        try:
            await ws.accept()
            cursor = terminal.next_offset - len(terminal.data)
            async def output():
                nonlocal cursor
                while authorized(ws) == token:
                    start = max(0, cursor - (terminal.next_offset - len(terminal.data)))
                    if cursor < terminal.next_offset:
                        end = terminal.next_offset
                        await asyncio.wait_for(ws.send_bytes(bytes(terminal.data[start:])), timeout=2)
                        cursor = end
                    if not terminal.live and cursor == terminal.next_offset:
                        await ws.close(code=1000, reason="terminated")
                        return
                    terminal.changed.clear()
                    if cursor < terminal.next_offset:
                        continue
                    with suppress(TimeoutError):
                        await asyncio.wait_for(terminal.changed.wait(), timeout=1)
                await ws.close(code=4001, reason="locked")

            async def input_loop():
                while terminal.live and authorized(ws) == token:
                    data = await ws.receive_text()
                    if authorized(ws) != token or not terminal.live:
                        return
                    if len(data) > 32768:
                        await ws.close(code=1009)
                        return
                    packet = json.loads(data)
                    if not isinstance(packet, dict):
                        return
                    if packet.get("kind") == "input" and isinstance(packet.get("data"), str):
                        raw = packet["data"].encode()
                        if os.write(terminal.fd, raw) != len(raw):
                            await ws.close(code=1013, reason="input backpressure")
                            return
                    elif packet.get("kind") == "resize":
                        cols, rows = packet.get("cols"), packet.get("rows")
                        if type(cols) is int and type(rows) is int and 2 <= cols <= 500 and 2 <= rows <= 250:
                            fcntl.ioctl(terminal.fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))

            pool = {asyncio.create_task(output()), asyncio.create_task(input_loop())}
            try:
                await asyncio.wait(pool, return_when=asyncio.FIRST_COMPLETED)
            finally:
                for task in pool:
                    task.cancel()
                await asyncio.gather(*pool, return_exceptions=True)
        except (WebSocketDisconnect, RuntimeError):
            pass
        finally:
            terminal.attached = False

    return app


if __name__ == "__main__":
    import getpass
    import sys
    if sys.argv[1:] != ["enroll"]:
        raise SystemExit("Usage: server.py enroll")
    first = getpass.getpass("New NEXUS terminal master password: ")
    if first != getpass.getpass("Repeat the password: "):
        raise SystemExit("Passwords differ.")
    set_password(first)
    print("Master password enrolled. Restart the terminal service to invalidate prior access.")
