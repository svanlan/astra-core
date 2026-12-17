import asyncio
import sqlite3
import re
import hmac
import io
import logging
import struct
import time
import wave
from collections import deque
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from uuid import UUID

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field, ValidationError, field_validator
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException

from .audio_endpoints import AudioEndpoint, AudioEndpoints
from .config import Config
from .nexus_admin import AdminStore, install_admin_routes
from .speech_text import clean_response, normalize_wake_prefix
from .engines import KokoroWorker, Kokoro, Piper, Whisper
from .conversation import install_routes
from .speech_delivery import encode_wav
from .intelligence import AIConfig, Router
from .operations import check_storage
from .home.client import HomeAssistant, HomeConfig
from .home.lighting import Lighting
from .home.routes import install_home_routes
from .home.tools import LightingTools
from .observatory import Observatory, install_observatory_routes
from .media import MediaSources, install_media_routes

VERSION = "0.8.5"
AUDIO_LIMIT = 12 * 1024 * 1024
JSON_LIMIT = 8192
log = logging.getLogger("astra_core")


class ApiError(Exception):
    def __init__(self, status, code, message):
        self.status, self.code, self.message = status, code, message


class Terminal(BaseModel):
    audio: AudioEndpoint | None = None
    id: UUID
    name: str = Field(min_length=1, max_length=60)
    profile: str = Field(pattern=r"^(Command|Media|Lighting|Bedside|Primary Command|Secondary Command)$")

    @field_validator("name")
    @classmethod
    def clean_name(cls, name):
        if not name.strip() or not name.isprintable():
            raise ValueError("A printable terminal name is required")
        return name.strip()


def prepare_speech(text):
    """Remove display-only markup without introducing unsupported synthesis tags."""
    text = clean_response(text)
    text = re.sub(r"```[\s\S]*?(?:```|$)|~~~[\s\S]*?(?:~~~|$)", " ", text)
    text = re.sub(r"!?\[([^]\n]+)\]\(https?://[^)\s]+\)", r"\1", text)
    text = re.sub(r"https?://[^\s<>]+", " ", text)
    text = re.sub(r"(?m)^\s*(?:#{1,6}\s+|>\s*|[-*]\s+|\d+\.\s+)", "", text)
    text = text.replace("**", "").replace("__", "").replace("`", "")
    text = re.sub(r"(?<!\w)\*([^*\n]+)\*(?!\w)", r"\1", text)
    text = re.sub(r"\b(?=[\w.-]{32,}\b)(?=[\w.-]*[0-9_])[\w.-]+", " ", text)
    units = {"km": "kilometre", "cm": "centimetre", "mm": "millimetre", "kg": "kilogram",
             "ms": "millisecond", "GB": "gigabyte", "MB": "megabyte",
             "GHz": "gigahertz", "MHz": "megahertz", "kHz": "kilohertz"}
    text = re.sub(r"\b(\d+(?:\.\d+)?)\s*(km|cm|mm|kg|ms|GB|MB|GHz|MHz|kHz)(?!\w)",
                  lambda m: m[1] + " " + units[m[2]] + ("" if float(m[1]) == 1 or m[2].endswith("Hz") else "s"), text)
    return re.sub(r"\s+", " ", text).strip()


class Speech(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    voice: str | None = Field(default=None, max_length=64)
    speed: float = Field(default=1.0, ge=0.65, le=1.5)

    @field_validator("text")
    @classmethod
    def clean_text(cls, text):
        if not text.strip() or "\0" in text:
            raise ValueError("Text must contain readable content")
        return text.strip()


async def read_body(request, limit):
    try:
        async with asyncio.timeout(15):
            data = bytearray()
            async for chunk in request.stream():
                if len(chunk) > limit - len(data):
                    raise ApiError(413, "too_large", "Request exceeds the size limit.")
                data.extend(chunk)
            return data
    except TimeoutError:
        raise ApiError(408, "upload_timeout", "The request body took too long to arrive.") from None


async def read_json(request, schema, limit=JSON_LIMIT):
    if request.headers.get("content-type", "").split(";", 1)[0].lower() != "application/json":
        raise ApiError(415, "content_type", "Send application/json.")
    try:
        return schema.model_validate_json(await read_body(request, limit))
    except ValidationError as error:
        fields = sorted({".".join(map(str, item["loc"])) for item in error.errors() if item["loc"]})
        suffix = (" Check " + ", ".join(fields) + ".") if fields else ""
        raise ApiError(422, "invalid_request", "Invalid request." + suffix) from None


def read_pcm(data):
    try:
        if len(data) < 44 or data[:4] != b"RIFF" or struct.unpack_from("<I", data, 4)[0] != len(data) - 8:
            raise ValueError
        with wave.open(io.BytesIO(data), "rb") as file:
            count, rate = file.getnframes(), file.getframerate()
            if file.getnchannels() not in (1, 2) or file.getsampwidth() != 2 or not 8000 <= rate <= 96000:
                raise ValueError
            if not 0 < count <= rate * 60:
                raise ValueError
            pcm = file.readframes(count)
            if len(pcm) != count * 2 * file.getnchannels() or file.readframes(1):
                raise ValueError
            if file.getnchannels() == 2:
                import numpy as np
                stereo = np.frombuffer(pcm, dtype="<i2").reshape(-1, 2).astype(np.int32)
                pcm = (stereo.sum(axis=1) // 2).astype("<i2").tobytes()
    except (wave.Error, EOFError, ValueError, struct.error):
        raise ApiError(422, "invalid_audio", "Expected up to 60 seconds of 16-bit PCM WAV at 8–96 kHz.") from None
    return pcm, rate


def create_app(config=None, recognizer=None, synthesizer=None, router=None, lighting=None, observatory=None):
    config = config or Config.from_env()
    recognizer = recognizer or Whisper(config)
    synthesizer = synthesizer or (KokoroWorker(config.kokoro_socket) if config.tts_engine == "kokoro" and config.kokoro_socket else Kokoro(config) if config.tts_engine == "kokoro" else Piper(config))
    if lighting is None:
        home_config = HomeConfig.from_env()
        lighting = Lighting(home_config, HomeAssistant(home_config))

    @asynccontextmanager
    async def lifespan(app):
        lighting.start()
        monitor_task = asyncio.create_task(app.state.infrastructure.poll())
        for handler in list(app.router.on_startup):
            result = handler()
            if asyncio.iscoroutine(result):
                await result
        try:
            yield
        finally:
            for handler in list(app.router.on_shutdown):
                try:
                    result = handler()
                    if asyncio.iscoroutine(result):
                        await result
                except Exception:
                    pass
            monitor_task.cancel()
            await asyncio.gather(monitor_task, return_exceptions=True)
            await lighting.close()
            await observatory.close()
            music_shutdown = getattr(app.state, "music_shutdown", None)
            if music_shutdown is not None:
                await music_shutdown()

    app = FastAPI(title="ASTRA Core", version=VERSION, docs_url=None, redoc_url=None,
                  openapi_url=None, lifespan=lifespan)
    terminals = {}
    app.state.audio_endpoints = AudioEndpoints()
    speech_gate = asyncio.Lock()
    synthesis_gate = asyncio.Lock()

    @app.exception_handler(ApiError)
    async def api_error(request, error):
        return JSONResponse({"error": {"code": error.code, "message": error.message}},
                            status_code=error.status, headers={"Cache-Control": "no-store"})

    @app.exception_handler(HTTPException)
    async def http_error(request, error):
        return await api_error(request, ApiError(error.status_code, "http_error", str(error.detail)))

    def authenticate(request):
        expected = f"Bearer {config.api_key}".encode()
        if config.api_key and not hmac.compare_digest(
            request.headers.get("authorization", "").encode("utf-8"), expected
        ):
            raise ApiError(401, "unauthorized", "ASTRA Core rejected the API token.")

    async def infer(gate, engine, error_code, *args):
        if gate.locked():
            raise ApiError(503, "busy", "Speech service is busy. Try again shortly.")
        await gate.acquire()
        work = asyncio.create_task(run_in_threadpool(engine, *args))
        # Cancelling HTTP does not stop a native inference thread. Hold the gate
        # until it really ends, including when the waiting terminal disconnects.
        def completed(task):
            gate.release()
            if not task.cancelled(): task.exception()
        work.add_done_callback(completed)
        try:
            return await asyncio.shield(work)
        except Exception as error:
            log.error("%s (%s)", error_code, type(error).__name__)
            raise ApiError(503, error_code, "Speech engine unavailable. Check the Core model setup.") from None

    router = router or Router(AIConfig.from_env())
    tools = LightingTools(lighting) if lighting.config.enabled else None
    observatory = observatory or Observatory(router.config.db.parent / "observatory-cache")
    media_sources = MediaSources(observatory)
    admin = AdminStore(router.config.db.with_name("nexus-admin.sqlite3"), config)
    from .infrastructure import Monitor
    from .nexus_vault import Vault
    app.state.vault = Vault(admin)
    app.state.infrastructure = Monitor(admin, app.state.vault)
    app.state.performance = deque(maxlen=500)

    claim_terminal, identity = install_routes(
        app, router, authenticate, read_json, ApiError, tools, observatory, media_sources,
        household_timezone=config.household_timezone, voice_config=config, admin=admin,
    )
    from .voice_arbitration import install_voice_routes
    app.state.voice_coordinator=install_voice_routes(app,identity,read_json,ApiError)
    install_home_routes(app, lighting, identity, read_json)
    install_observatory_routes(app, observatory, identity)
    install_media_routes(app, media_sources, identity)
    from .downloads import install_downloads_routes
    install_downloads_routes(app, identity, app.state.vault)
    from .music import install_music_routes
    install_music_routes(app, identity, app.state.vault)
    from .youtube import install_youtube_routes
    install_youtube_routes(app, identity, app.state.vault)

    from .nexus import HEADERS as nexus_headers, allowed as nexus_allowed, install_nexus

    async def nexus_ready():
        return await run_in_threadpool(check_storage, router.config.db)

    install_nexus(app, terminals, router, config, VERSION, synthesis_gate, nexus_ready, lighting, admin=admin, infrastructure=app.state.infrastructure)

    @app.get("/health")
    async def health():
        return {"status": "ok"}

    @app.get("/ready")
    async def ready():
        writable = await run_in_threadpool(check_storage, router.config.db)
        return JSONResponse({"status": "ok" if writable else "unavailable"},
                            status_code=200 if writable else 503,
                            headers={"Cache-Control": "no-store"})

    @app.get("/version")
    async def version():
        return {"service": "ASTRA Core", "version": VERSION, "api": 1}

    @app.get("/v1/voices")
    async def voices(request: Request):
        authenticate(request)
        if config.shared_voice:
            _, current = await asyncio.to_thread(admin.settings)
            voice = current.voice or config.shared_voice
            locale = {"a":"en-US","b":"en-GB"}.get(voice[0], config.shared_voice_locale)
            return {"voices": [voice], "default": voice, "engine": config.tts_engine,
                    "language": locale, "speed": current.speed, "shared": True}
        return {"voices": config.voices, "default": config.default_voice, "engine": config.tts_engine}

    @app.post("/v1/terminals")
    async def register(request: Request):
        authenticate(request)
        terminal = await read_json(request, Terminal)
        if terminal.id not in terminals and len(terminals) >= 256:
            raise ApiError(503, "registry_full", "This Core has reached its terminal limit.")
        proof = request.headers.get("x-astra-terminal-secret")
        if terminal.audio is not None and proof is None:
            raise ApiError(403, "terminal_auth", "Audio registration requires a terminal credential.")
        if proof is not None:
            await claim_terminal(str(terminal.id), proof)
        seen = datetime.now(timezone.utc)
        terminals[terminal.id] = terminal, seen
        if proof is not None:
            app.state.audio_endpoints.register(terminal, seen)
        return {"status": "registered", **terminal.model_dump(mode="json", exclude_none=True)}

    @app.post("/v1/stt")
    async def transcribe(request: Request):
        authenticate(request)
        if request.headers.get("content-type", "").split(";", 1)[0].lower() not in {"audio/wav", "audio/x-wav"}:
            raise ApiError(415, "content_type", "Send an audio/wav request body.")
        start = time.perf_counter()
        body = await read_body(request, AUDIO_LIMIT)
        uploaded = time.perf_counter()
        pcm, rate = await run_in_threadpool(read_pcm, body)
        decoded = time.perf_counter()
        hint = request.headers.get("x-astra-transcription-language", "auto")
        if hint not in {"auto", "en"}:
            raise ApiError(422, "invalid_language", "Choose auto or en for transcription.")
        recognize = getattr(recognizer, "transcribe_english", recognizer.transcribe) if hint == "en" else recognizer.transcribe
        coordinator = app.state.voice_coordinator
        terminal = request.headers.get("x-astra-terminal", "")
        wake = coordinator.awaiting_transcription(terminal)
        if wake:
            terminal = await identity(request)
            wake = coordinator.awaiting_transcription(terminal)
        if wake and hasattr(recognizer, "transcribe_wake"):
            text, language = await infer(speech_gate, recognizer.transcribe_wake, "stt_unavailable", pcm, rate, hint == "en")
        else:
            text, language = await infer(speech_gate, recognize, "stt_unavailable", pcm, rate)
        if wake and coordinator.awaiting_transcription(terminal):
            text = normalize_wake_prefix(text)
            # The tablet has already detected the wake word and owns the wake
            # lease. Whisper can omit that word from an otherwise valid turn.
            if text.strip() and not re.match(r"^(?:astra|asdra|astro|aster|asra)(?=$|[\s,.:!?])",
                                             text.strip(), re.I):
                text = "ASTRA, " + text.strip()
        recognized = time.perf_counter()
        spans = dict(getattr(recognizer, "last_metrics", {}))
        origin = await speech_origin(request)
        app.state.performance.append({**origin, "timings":{"upload_ms":round((uploaded-start)*1000,3),
                                      "decode_ms":round((decoded-uploaded)*1000,3)}, "stage": "Recognition", "host": "ASTRA-CORE",
                                      "ms": round((recognized-decoded)*1000), "at": time.time()})
        detail = "".join(f", {name};dur={value:.3f}" for name, value in spans.items())
        return JSONResponse({"status": "ok" if text else "no_speech", "text": text, "language": language},
                            headers={"Cache-Control": "no-store", "Server-Timing":
                                f"upload;dur={(uploaded-start)*1000:.3f}, decode;dur={(decoded-uploaded)*1000:.3f}, stt;dur={(recognized-decoded)*1000:.3f}" + detail})

    async def speech_origin(request):
        # Optional legacy clients remain anonymous. Never trust a caller-supplied label.
        if not request.headers.get("x-astra-terminal-secret"):
            return {}
        try:
            tid = await identity(request)
            _, settings = await asyncio.to_thread(admin.effective, tid)
            junior = getattr(app.state, "junior", None)
            kids = junior and await asyncio.to_thread(junior.get_mode, tid) == "kids"
            name = next((t.name for key,(t,_) in terminals.items() if str(key)==tid), None)
            return {"terminal":name, "profile":"junior" if kids else settings.profile}
        except (ApiError, OSError, sqlite3.Error):
            return {}

    @app.post("/v1/tts")
    async def speak(request: Request):
        authenticate(request)
        speech = await read_json(request, Speech)
        return await render_speech(speech, request.headers.get("accept-encoding", ""), request)

    async def render_speech(speech, accept_encoding="", request=None):
        _, current = await asyncio.to_thread(admin.settings)
        shared_voice = current.voice or config.shared_voice
        voice = shared_voice or speech.voice or config.default_voice
        rate = current.speed if shared_voice else speech.speed
        if not config.shared_voice and voice not in config.voices:
            raise ApiError(422, "unknown_voice", "Choose a voice supplied by this Core.")
        start = time.perf_counter()
        text = prepare_speech(speech.text)
        if text:
            try:
                audio = await infer(synthesis_gate, synthesizer.synthesize, "tts_unavailable", text, voice, rate)
            except ApiError as error:
                if (error.code != "tts_unavailable" or voice != shared_voice
                        or not config.fallback_voice or config.fallback_voice == voice):
                    raise
                voice = config.fallback_voice
                audio = await infer(synthesis_gate, synthesizer.synthesize, "tts_unavailable", text, voice, rate)
        else:
            buffer = io.BytesIO()
            with wave.open(buffer, "wb") as output:
                output.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
                output.writeframes(bytes(1920))
            audio = buffer.getvalue()
        synthesized = time.perf_counter()
        raw_bytes = len(audio)
        audio, delivery_headers = await asyncio.to_thread(encode_wav, audio, accept_encoding)
        encoded = time.perf_counter()
        if text:
            origin = await speech_origin(request) if request else {}
            app.state.performance.append({**origin, "stage": "Synthesis", "host": "ASTRA-CORE",
                                          "ms": round((encoded-start)*1000), "at": time.time(),
                                          "timings": {"tts_generation_ms": round((synthesized-start)*1000,3),
                                                      "audio_encode_ms": round((encoded-synthesized)*1000,3),
                                                      "audio_raw_bytes": raw_bytes, "audio_wire_bytes": len(audio)}})
        return Response(audio, media_type="audio/wav", headers={**delivery_headers,
            "Cache-Control": "no-store", "X-Astra-Voice": voice,
            "Server-Timing": f"tts;dur={(time.perf_counter()-start)*1000:.3f}",
            "X-Astra-Audio-Format": "wav", "X-Astra-Speaking-Rate": str(rate),
        })

    async def audition(text):
        return await render_speech(Speech(text=text))

    install_admin_routes(app, admin, config, router, nexus_allowed, nexus_headers, read_json, ApiError, audition, terminals, identity, lighting, recognizer=recognizer, speech_gate=speech_gate)

    from .mobile_read import install as install_mobile_read
    install_mobile_read(app)
    from .mobile_terminal import install as install_mobile_terminal
    install_mobile_terminal(app, lighting, router, admin)
    return app
