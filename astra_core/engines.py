"""Local inference adapters. Models load on first use and stay in memory."""

import io
import time
from importlib.util import find_spec
import subprocess
import tempfile
import wave
from pathlib import Path


def pcm_wav(samples, sample_rate):
    import numpy as np

    pcm = (np.clip(samples, -1.0, 1.0) * 32767).astype("<i2")
    stream = io.BytesIO()
    with wave.open(stream, "wb") as file:
        file.setparams((1, 2, sample_rate, 0, "NONE", "not compressed"))
        file.writeframes(pcm.tobytes())
    return stream.getvalue()


class Whisper:
    def __init__(self, config):
        self.config = config
        self.model = None
        self.english_model = None
        self.fast_unavailable = False

    def transcribe(self, pcm, sample_rate):
        return self._transcribe(pcm, sample_rate)

    def transcribe_english(self, pcm, sample_rate):
        return self._transcribe(pcm, sample_rate, english=True)

    def transcribe_wake(self, pcm, sample_rate, english=False):
        return self._transcribe(pcm, sample_rate, english=english, wake=True)

    def _transcribe(self, pcm, sample_rate, english=False, wake=False):
        started = time.perf_counter()
        self.last_metrics = {}
        import numpy as np
        from faster_whisper import WhisperModel
        from scipy.signal import resample_poly
        from math import gcd

        audio = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768
        if np.max(np.abs(audio)) < 0.003:
            return "", None
        if sample_rate != 16000:
            divisor = gcd(sample_rate, 16000)
            audio = resample_poly(audio, 16000 // divisor, sample_rate // divisor)
        initialized = time.perf_counter()
        fast = english and not self.fast_unavailable
        if fast and self.english_model is None:
            try:
                self.english_model = WhisperModel("tiny.en", device=self.config.whisper_device,
                    compute_type=self.config.whisper_compute_type, local_files_only=True)
            except (OSError, ValueError, RuntimeError):
                self.fast_unavailable = True
                fast = False
        cold = self.model is None and not fast
        if cold:
            self.model = WhisperModel(
                self.config.whisper_model, device=self.config.whisper_device,
                compute_type=self.config.whisper_compute_type,
            )
        inference = time.perf_counter()
        model = self.english_model if fast else self.model
        segments, info = model.transcribe(
            audio, vad_filter=True, condition_on_previous_text=False,
            **({"hotwords": "ASTRA"} if wake else {}),
        )
        text = " ".join(segment.text.strip() for segment in segments if segment.text.strip())
        self.last_metrics = {"audio_preprocessing_ms": (initialized-started)*1000,
                             "model_initialization_ms": (inference-initialized)*1000,
                             "transcription_ms": (time.perf_counter()-inference)*1000}
        return text, info.language if text else None


class Kokoro:
    def __init__(self, config):
        self.config = config
        self.pipelines = {}

    def synthesize(self, text, voice, speed):
        import numpy as np
        from kokoro import KPipeline

        language = voice[0]
        if language in {"a", "b"} and find_spec("en_core_web_sm") is None:
            raise RuntimeError("Install en_core_web_sm before using Kokoro English voices")
        if language not in self.pipelines:
            self.pipelines[language] = KPipeline(
                lang_code=language, repo_id=self.config.kokoro_repo, device="cpu",
            )
        chunks = [result.audio.numpy() for result in
                  self.pipelines[language](text, voice=voice, speed=speed)
                  if result.audio is not None]
        if not chunks:
            raise ValueError("Kokoro produced no speech")
        return pcm_wav(np.concatenate(chunks), 24000)


class Piper:
    def __init__(self, config):
        self.config = config

    def synthesize(self, text, voice, speed):
        # Voice paths are operator configuration. The API accepts only allowlisted names.
        model = self.config.piper_models[voice]
        with tempfile.TemporaryDirectory(prefix="astra-tts-") as directory:
            output = Path(directory) / "speech.wav"
            subprocess.run(
                [self.config.piper_command, "--model", model, "--output_file",
                 str(output), "--length_scale", str(1 / speed)],
                input=text.encode("utf-8"), stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, timeout=60, check=True,
            )
            return output.read_bytes()


class KokoroWorker:
    """Synchronous bounded UDS transport, invoked inside Core's speech thread gate."""
    def __init__(self, socket, transport=None):
        if not Path(socket).is_absolute():
            raise ValueError('Kokoro worker socket must be an absolute local path.')
        self.socket, self.transport = socket, transport

    def synthesize(self, text, voice, speed):
        import httpx
        transport = self.transport or httpx.HTTPTransport(uds=self.socket, retries=0)
        with httpx.Client(transport=transport,trust_env=False,timeout=90,follow_redirects=False) as client:
            with client.stream('POST','http://localhost/synthesize',json={'text':text,'voice':voice,'speed':speed}) as response:
                response.raise_for_status()
                chunks=[];size=0
                for chunk in response.iter_bytes():
                    size+=len(chunk)
                    if size>12*1024*1024:
                        raise RuntimeError('Voice worker returned oversized audio.')
                    chunks.append(chunk)
            audio=b''.join(chunks)
            if audio[:4]!=b'RIFF':
                raise RuntimeError('Voice worker returned invalid audio.')
            return audio
