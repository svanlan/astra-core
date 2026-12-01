import io
import uuid
import wave
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from astra_core.api import AUDIO_LIMIT, JSON_LIMIT, create_app
from astra_core.config import Config


TOKEN = "temporary-test-token"
AUTH = {"Authorization": f"Bearer {TOKEN}"}


def wav(rate=16000, width=2, channels=1, frames=1600):
    data = io.BytesIO()
    with wave.open(data, "wb") as stream:
        stream.setparams((channels, width, rate, 0, "NONE", "not compressed"))
        stream.writeframes(b"\0" * (width * channels * frames))
    return data.getvalue()


class RecognizerStub:
    def transcribe(self, pcm, rate):
        assert rate == 16000
        assert len(pcm) == 3200
        return "Hello ASTRA", "en"


class SynthesizerStub:
    def synthesize(self, text, voice, speed):
        assert text == "Hello, café."
        assert voice == "test"
        assert speed == 1.1
        return wav(rate=24000)


@pytest.fixture
def core():
    config = replace(Config(), api_key=TOKEN, voices=("test",), default_voice="test")
    return TestClient(create_app(config, RecognizerStub(), SynthesizerStub()))


def test_health_version_auth_and_registration(core):
    assert core.get("/health").json() == {"status": "ok"}
    assert core.get("/version").json()["api"] == 1
    assert core.get("/v1/voices").status_code == 401
    assert core.get("/v1/voices", headers=AUTH).json()["voices"] == ["test"]
    terminal = {"id": str(uuid.uuid4()), "name": "Workshop", "profile": "Lighting"}
    assert core.post("/v1/terminals", json=terminal, headers=AUTH).json() == {
        "status": "registered", **terminal,
    }
    terminal["name"] = "Hall"
    assert core.post("/v1/terminals", json=terminal, headers=AUTH).json()["name"] == "Hall"
    terminal["profile"] = "Unknown"
    assert core.post("/v1/terminals", json=terminal, headers=AUTH).status_code == 422


@pytest.mark.parametrize("body", [b"", b"garbage", wav()[:-1], wav(width=1), wav(rate=4000), wav(frames=16000 * 61)])
def test_invalid_audio(core, body):
    reply = core.post("/v1/stt", content=body, headers={**AUTH, "Content-Type": "audio/wav"})
    assert reply.status_code == 422
    assert reply.json()["error"]["code"] == "invalid_audio"


def test_limits_and_content_type(core):
    content = {"Content-Type": "audio/wav", **AUTH}
    reply = core.post("/v1/stt", content=iter([b"x" * (AUDIO_LIMIT // 2)] * 3), headers=content)
    assert reply.status_code == 413
    assert reply.json()["error"]["code"] == "too_large"
    assert core.post("/v1/stt", content=wav(), headers=AUTH).status_code == 415
    reply = core.post("/v1/tts", content=b"x" * (JSON_LIMIT + 1),
                      headers={"Content-Type": "application/json", **AUTH})
    assert reply.status_code == 413


def test_recognition_contract(core):
    reply = core.post("/v1/stt", content=wav(channels=2), headers={**AUTH, "Content-Type": "audio/wav"})
    assert reply.json() == {"status": "ok", "text": "Hello ASTRA", "language": "en"}
    assert reply.headers["cache-control"] == "no-store"


def test_real_silence_needs_no_model():
    with TestClient(create_app(Config())) as core:
        reply = core.post("/v1/stt", content=wav(), headers={"Content-Type": "audio/wav"})
    assert reply.json() == {"status": "no_speech", "text": "", "language": None}


def test_synthesis_contract_and_validation(core):
    reply = core.post("/v1/tts", json={"text": "Hello, café.", "speed": 1.1}, headers=AUTH)
    assert reply.status_code == 200
    assert reply.headers["content-type"] == "audio/wav"
    assert reply.headers["x-astra-voice"] == "test"
    assert reply.headers["x-astra-speaking-rate"] == "1.1"
    with wave.open(io.BytesIO(reply.content)) as speech:
        assert speech.getframerate() == 24000
        assert speech.getnframes() > 0
    for invalid in ({"text": " "}, {"text": "x" * 1001}, {"text": "Hello", "speed": 10},
                    {"text": "Hello", "voice": "../secret"}):
        assert core.post("/v1/tts", json=invalid, headers=AUTH).status_code == 422


def test_engine_failure_hides_internal_details():
    class Unavailable:
        def transcribe(self, pcm, rate):
            raise RuntimeError("private model path")

    core = TestClient(create_app(Config(), Unavailable()))
    reply = core.post("/v1/stt", content=wav(), headers={"Content-Type": "audio/wav"})
    assert reply.status_code == 503
    assert reply.json()["error"]["code"] == "stt_unavailable"
    assert "private model path" not in reply.text


def test_shared_voice_overrides_legacy_client_and_cleans_playback_text():
    class Capture:
        def synthesize(self, text, voice, speed):
            assert text == "Try 2 kilograms. More details."
            assert (voice, speed) == ("bf_emma", 1.05)
            return wav(rate=24000)

    config = replace(Config(), api_key=TOKEN, shared_voice="bf_emma")
    with TestClient(create_app(config, RecognizerStub(), Capture())) as client:
        assert client.get("/v1/voices", headers=AUTH).json()["voices"] == ["bf_emma"]
        reply = client.post("/v1/tts", headers=AUTH, json={
            "voice": "af_heart", "speed": 0.9,
            "text": "**Try** 2 kg. [More details](https://example.com).\n```python\nabc\n```",
        })
        assert reply.status_code == 200
        assert reply.headers["X-Astra-Voice"] == "bf_emma"
        assert reply.headers["X-Astra-Speaking-Rate"] == "1.05"


def test_prepare_speech_removes_decorative_reactions():
    from astra_core.api import prepare_speech

    assert prepare_speech("**Four.** 😂 :joy: [chuckles] <think>internal</think>") == "Four."
    assert prepare_speech("1️⃣ [emoji: smile] 👩‍💻") == ""
    assert prepare_speech("It's 2.5 km away — exactly.") == "It's 2.5 kilometres away — exactly."


def test_spoken_reply_drops_unrequested_tails():
    from astra_core.speech_text import spoken_reply

    assert spoken_reply("Four, love. 🫶 (Or five if you insist.)", "What's two plus two?") == "Four."
    assert spoken_reply("Only on Tuesdays.\nJoke: A spare one.", "Are you smarter?") == "Only on Tuesdays."
    assert spoken_reply("Joke: I caught fog. Mist.\nAnother joke: Spare.", "Tell me a joke.") == "Joke: I caught fog. Mist."
    assert spoken_reply("Plex serves your files. It can transcode for clients.", "Explain Plex.") == "Plex serves your files. It can transcode for clients."


def test_shared_bella_can_fall_back_to_emma():
    calls = []

    class Voice:
        def synthesize(self, text, voice, speed):
            calls.append((text, voice, speed))
            if voice == "af_bella":
                raise RuntimeError("Voice unavailable")
            return wav(rate=24000)

    config = replace(Config(), api_key=TOKEN, shared_voice="af_bella", fallback_voice="bf_emma")
    with TestClient(create_app(config, RecognizerStub(), Voice())) as client:
        response = client.post("/v1/tts", headers=AUTH, json={"text": "Four. 😂"})
    assert response.status_code == 200
    assert response.headers["X-Astra-Voice"] == "bf_emma"
    assert calls == [("Four.", "af_bella", 1.05), ("Four.", "bf_emma", 1.05)]
