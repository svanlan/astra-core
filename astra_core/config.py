import json
import os
import re
from dataclasses import dataclass, field
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


@dataclass(frozen=True)
class Config:
    host: str = "localhost"
    port: int = 8765
    api_key: str = field(default="", repr=False)
    whisper_model: str = "base"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"
    tts_engine: str = "kokoro"
    kokoro_socket: str = ""
    kokoro_repo: str = "hexgrad/Kokoro-82M"
    voices: tuple[str, ...] = ("am_michael", "bm_george", "af_heart", "bf_emma", "af_bella")
    default_voice: str = "am_michael"
    shared_voice: str = ""
    shared_speed: float = 1.05
    fallback_voice: str = ""
    household_timezone: str = "America/Chicago"
    piper_command: str = "piper"
    piper_models: dict[str, str] = field(default_factory=dict)

    @property
    def shared_voice_locale(self):
        if self.tts_engine != "kokoro" or not self.shared_voice:
            return ""
        return {"a": "en-US", "b": "en-GB"}.get(self.shared_voice[0], "")

    @classmethod
    def from_env(cls):
        env = os.environ
        engine = env.get("ASTRA_TTS_ENGINE", "kokoro")
        piper_models = json.loads(env.get("ASTRA_PIPER_MODELS", "{}"))
        voices = (tuple(piper_models) if engine == "piper" else tuple(
            part.strip() for part in env.get("ASTRA_KOKORO_VOICES", ",".join(cls.voices)).split(",")
            if part.strip()
        ))
        if engine not in {"piper", "kokoro"} or not voices:
            raise ValueError("Configure a supported TTS engine with at least one voice.")
        default = env.get("ASTRA_DEFAULT_VOICE", voices[0])
        if default not in voices or any(not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", voice) for voice in voices):
            raise ValueError("Invalid voice configuration.")
        key = env.get("ASTRA_API_KEY", "")
        if key and not re.fullmatch(r"[A-Za-z0-9._~+/-]{16,256}", key):
            raise ValueError("ASTRA_API_KEY must contain 16–256 token characters.")
        household_timezone = env.get("ASTRA_HOUSEHOLD_TIMEZONE", cls.household_timezone)
        try:
            ZoneInfo(household_timezone)
        except (ValueError, ZoneInfoNotFoundError):
            raise ValueError("ASTRA_HOUSEHOLD_TIMEZONE must be a valid IANA time zone.") from None
        shared_voice = env.get("ASTRA_SHARED_KOKORO_VOICE", "bf_emma") if engine == "kokoro" else ""
        fallback_voice = env.get("ASTRA_FALLBACK_KOKORO_VOICE", "") if engine == "kokoro" else ""
        shared_speed = float(env.get("ASTRA_SHARED_SPEECH_SPEED", "1.05"))
        if (shared_voice and shared_voice not in cls.voices) or (fallback_voice and fallback_voice not in cls.voices) or not 0.65 <= shared_speed <= 1.5:
            raise ValueError("Invalid shared Kokoro voice or speaking speed.")
        return cls(
            shared_voice=shared_voice, shared_speed=shared_speed, fallback_voice=fallback_voice,
            household_timezone=household_timezone,
            host=env.get("ASTRA_HOST", cls.host), port=int(env.get("ASTRA_PORT", cls.port)),
            api_key=key, whisper_model=env.get("ASTRA_WHISPER_MODEL", cls.whisper_model),
            whisper_device=env.get("ASTRA_WHISPER_DEVICE", cls.whisper_device),
            whisper_compute_type=env.get("ASTRA_WHISPER_COMPUTE_TYPE", cls.whisper_compute_type),
            kokoro_socket=env.get("ASTRA_KOKORO_SOCKET", ""),
            tts_engine=engine, kokoro_repo=env.get("ASTRA_KOKORO_REPO", cls.kokoro_repo),
            voices=voices, default_voice=default, piper_command=env.get("ASTRA_PIPER_COMMAND", "piper"),
            piper_models=piper_models,
        )
