# ASTRA

**ASTRA** (Autonomous System for Telemetry, Reasoning, and Action) is a local-first smart-home, media, and voice-assistant platform consisting of:

- **ASTRA Core** (`astra_core/`): A Python/FastAPI backend providing speech recognition (Faster Whisper), neural speech synthesis (Kokoro / Piper), hybrid local/cloud AI routing (Ollama + OpenAI), SQLite memory, Home Assistant lighting and camera integration, Plex/YouTube/Music Assistant/Loveline media proxying, and the NEXUS web diagnostics console.
- **ASTRA Terminal** (`Main.qml`, `screens/`, `components/`, `voice/`, `media/`): A native Qt 6.12 / QML client for macOS and Android tablets with on-device wake-word detection, push-to-talk voice, live camera feeds & sound monitoring, smart-home controls, and integrated media playback.

---

## Key Capabilities

- **Voice & AI**: On-device wake word + VAD, Faster Whisper STT, Kokoro/Piper TTS, and hybrid AI routing between local Ollama models and optional cloud models with persistent SQLite memory.
- **Home Automation**: Home Assistant integration over REST and WebSocket with allowlist-scoped lighting control, room/zone presets, Tapo/Home Assistant live camera streaming, and night-time sound-triggered camera monitoring.
- **Media & Entertainment**:
  - **Plex**: Library browsing, search, resume/continue watching, chapter/episode navigation, and show episode shuffle.
  - **Music & Radio**: Music Assistant / YouTube Music streaming with on-demand playback tickets, artwork caching, Loveline live/buffered rewind stream, and Space Radio / NASA Observatory feeds.
  - **YouTube**: Integrated feed, search, and playback proxy.
- **Operations & Diagnostics**: NEXUS local web dashboard, systemd service templates, and automated Core/APK packaging scripts.

---

## Project Layout

```text
├── astra_core/          # FastAPI backend, voice engines, AI router, Home/Media/NEXUS modules
├── android/             # Android manifest & native Java bridges
├── assets/              # Fonts, wake-word ONNX models, UI imagery
├── components/          # Reusable Qt Quick / QML UI components
├── deployment/          # Ubuntu systemd units, deploy/healthcheck scripts, watchdogs
├── docs/                # Architecture notes and milestone documentation
├── media/               # Native C++ Qt Multimedia controller
├── screens/             # Top-level QML application screens
├── tests/               # Backend & integration test suite (pytest)
├── tools/               # Build and deployment helpers (e.g., build-and-push)
├── voice/               # C++ CoreClient, wake-word, and audio I/O
├── widgets/             # Command/Home screen dashboard widgets
├── CMakeLists.txt       # Qt 6.12 build configuration (macOS & Android)
└── Main.qml             # Application entry point
```

---

## Quick Start

### 1. Start ASTRA Core (Python 3.11+)

Using [uv](https://docs.astral.sh/uv/):

```sh
uv venv --python 3.11 .venv
source .venv/bin/activate
uv pip install -r astra_core/requirements-kokoro.txt
python -m spacy download en_core_web_sm
python -m astra_core
```

Or with standard `venv` and `pip`:

```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r astra_core/requirements-kokoro.txt
python -m spacy download en_core_web_sm
python -m astra_core
```

Core listens on `http://localhost:8765` by default (`GET /health`, `GET /ready`, `GET /version`).

### 2. Configure Environment

Copy `.env.example` to a private `.env` file (`chmod 600 .env`) and set only the integrations you use:

| Variable | Purpose |
| --- | --- |
| `ASTRA_HOST`, `ASTRA_PORT` | Bind address and port (default `localhost`, `8765`) |
| `ASTRA_API_KEY` | Bearer token required for LAN/non-loopback access |
| `ASTRA_WHISPER_MODEL` | Faster Whisper model (default `base`) |
| `ASTRA_TTS_ENGINE` | `kokoro` or `piper` |
| `ASTRA_OLLAMA_MODEL`, `ASTRA_AI_MODE` | Local Ollama model and routing (`LOCAL_ONLY`, `HYBRID`, `CLOUD_PREFERRED`) |
| `OPENAI_API_KEY`, `ASTRA_CLOUD_ENABLED` | Optional cloud AI escalation |
| `HOME_ASSISTANT_ENABLED`, `HOME_ASSISTANT_URL`, `HOME_ASSISTANT_TOKEN` | Home Assistant REST/WebSocket connection |
| `HOME_ASSISTANT_LIGHT_ALLOWLIST`, `HOME_ASSISTANT_AREA_ALLOWLIST` | Permitted lights/areas |
| `ASTRA_PLEX_URL`, `ASTRA_PLEX_TOKEN` | Optional Plex server integration |

> **Security**: Never commit `.env`, API tokens, or `*.sqlite3` databases. Keep ASTRA Core on a private LAN or behind a trusted TLS reverse proxy.

### 3. Build the Qt Terminal

Requires **Qt 6.12** (Quick, Multimedia, Network).

**macOS:**

```sh
qt-cmake -S . -B build/macos
cmake --build build/macos
```

**Android (ARM64):**

Configure with the Qt 6.12 Android ARM64 kit (`qt-cmake`), Android SDK, and NDK, then build the `apk` target:

```sh
cmake --build build/milestone1-android --target apk -j4
```

To build the Android APK and deploy matching Core to a remote Linux host:

```sh
./tools/build-and-push --host <user>@<core-host>
```

---

## Testing

```sh
uv pip install -r astra_core/requirements-test.txt
python -m pytest -q
```

---

## License

See repository files for component licenses and third-party notices (`assets/wake/NOTICE.txt`, `assets/fonts/Rajdhani-OFL.txt`).
