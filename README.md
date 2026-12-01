# ASTRA

**ASTRA** (*Autonomous System for Telemetry, Reasoning, and Action*) is a local-first voice assistant, smart-home console, and media terminal built for always-on wall/bedside Android tablets and macOS desktops.

It separates sensitive credentials, AI inference, media proxying, and device integrations into a hardened Python backend (**ASTRA Core**) while keeping the **ASTRA Terminal** a fast, native Qt 6.12 / QML application.

---

## Architecture Overview

```text
┌──────────────────────────────────────────────────────────────────────┐
│  ASTRA Terminal (Qt 6.12 / QML / C++ / Android JNI)                  │
│  • On-device Sherpa-ONNX wake word & VAD                             │
│  • Push-to-talk & hands-free voice overlays                          │
│  • Command Deck, Home Control, Live Cameras, Cinema, Audio, NEXUS    │
│  • Android Keystore-backed Core credential storage                   │
└─────────────────────────────────┬────────────────────────────────────┘
                                  │ HTTPS / Bearer + Terminal Secret
┌─────────────────────────────────▼────────────────────────────────────┐
│  ASTRA Core (Python 3.11+ / FastAPI / Uvicorn / SQLite)              │
│  • Whisper STT & Kokoro / Piper TTS                                  │
│  • Hybrid AI Router (Local Ollama + optional Cloud OpenAI)           │
│  • Persistent SQLite Memory, Timers & Tool Execution                 │
│  • Home Assistant Lighting, Cameras & Sound-Event Relay              │
│  • Plex, YouTube, Music Assistant, Loveline & NASA Observatory Proxy │
│  • Downloads (qBittorrent / Radarr / Sonarr) & NEXUS Admin Console   │
└──────────────────────────────────────────────────────────────────────┘
```

---

## Implemented Features

### 1. Voice, Wake Word & Conversational AI
- **On-device Wake Word & VAD (`assets/wake/`, `voice/`)**: Offline Sherpa-ONNX keyword spotting and Silero VAD on the terminal, with multi-terminal wake arbitration (`astra_core/voice_arbitration.py`) so nearby tablets don't double-trigger.
- **Speech-to-Text (`astra_core/engines.py`)**: Faster Whisper (`tiny`, `base`, etc.) running locally on Core. Audio clips are transcribed in memory and never written to disk.
- **Text-to-Speech (`astra_core/engines.py`, `astra_core/voice_worker.py`)**: Neural synthesis via **Kokoro** (multi-voice English/British voices with configurable speaking speed and `KokoroWorker` socket daemon) or **Piper** ONNX fallback.
- **Hybrid AI Routing (`astra_core/intelligence.py`, `astra_core/providers.py`, `astra_core/conversation.py`)**:
  - **Local Only**: Always routes through local Ollama.
  - **Hybrid**: Uses Ollama by default; escalates explicitly approved complex prompts to OpenAI (`store=false`, secret/private-IP screening before cloud egress).
  - **Cloud Preferred**: Uses OpenAI for explicitly approved turns with automatic Ollama fallback.
- **Persistent Memory & Timers (`astra_core/memory.py`, `astra_core/memory_ext.py`, `astra_core/assistant_tools.py`)**: SQLite-backed per-terminal conversation history, semantic/fact memory management, and scheduled timers/reminders with terminal acknowledgment.

### 2. Smart Home, Lighting & Camera Monitoring
- **Home Screen & Zone Control (`screens/LightingScreen.qml`, `astra_core/home/lighting.py`)**:
  - Connects to Home Assistant over REST + WebSocket (`astra_core/home/client.py`).
  - House Summary & Quick Actions (`All Off`, `Evening`, `Night`, `Away`), per-zone cards with brightness sliders and scene/preset pills, and a live `Recent Alerts` + `Infrastructure Status` sidebar.
  - Natural-language lighting control via AI tools (`astra_core/home/tools.py`) with allowlist/denylist enforcement, room aliases, color/Kelvin validation, and post-command state confirmation.
- **Live Cameras & Night Sound Monitoring (`screens/CamerasScreen.qml`, `components/LiveCameraView.qml`, `astra_core/home/cameras.py`, `astra_core/home/tapo_relay.py`)**:
  - Authenticated HLS/RTSP camera streaming and snapshot caching (`Home Assistant` + `Tapo` relay).
  - Featured camera tile on the Command screen with quick inline audio mute (`LIVE · MUTED`) and a compact sound-monitoring toggle switch.
  - **Baby / Sound Monitor Mode (`Main.qml`)**: Automatically wakes to a fullscreen live camera view when sound is detected, and lets you tap anywhere on the screen to dismiss back to normal mode.

### 3. Entertainment & Cinema (`screens/CinemaScreen.qml`)
- **Plex Library Integration (`astra_core/plex.py`, `astra_core/media.py`, `astra_core/cinema_discovery.py`)**:
  - Browse Movies, TV Shows, Wrestling/custom sections, Continue Watching, Recently Added, and Library Picks.
  - Rich detail views (`screens/CinemaDetail.qml`) with cast portraits, ratings, season selector, next-episode tracking, and **TV Show Episode Shuffle** (`/v1/media/plex/episodes/{id}`) for randomized episode playback with Next/Previous/Auto-advance support.
  - Native `MediaPlayer` playback (`screens/CinemaPlayback.qml`) with byte-range seeking, chapter markers, and Plex timeline progress sync.
- **Integrated YouTube (`astra_core/youtube.py`)**:
  - In-app Trending, Subscriptions, Watch Later, Liked feeds, and search with thumbnail caching and native video playback.

### 4. Audio, Music & Observatory (`screens/AudioScreen.qml`, `screens/UnifiedPlayer.qml`)
- **Music Assistant / YouTube Music (`astra_core/music.py`)**:
  - Search tracks, albums, artists, and playlists; play on the tablet or target remote Music Assistant speakers.
  - On-demand streaming ticket issuance (`POST /v1/music/ticket`) with bounded ticket/stream registries, byte-range seeking, artwork caching (`components/MusicArt.qml`), and queue prefetching.
- **Loveline Live & Rewind Buffer (`astra_core/music.py`)**:
  - Continuous Icecast audio ring buffer (up to 60 minutes of rewind), live metadata/episode air-date extraction, and show artwork.
- **Fullscreen Player (`screens/UnifiedPlayer.qml`, `components/MediaSurface.qml`)**:
  - Displays a dimmed full-bleed artwork backdrop, framed cover art, track/episode metadata, and a real-time 64-bin FFT decoded-audio `SignalSpectrum`.
- **NASA Observatory & Space Radio (`astra_core/observatory.py`, `screens/LiveObservatoryScreen.qml`)**:
  - EPIC, NOAA GOES satellite loops, NASA GIBS, Webb/Hubble imagery, and live Radio JOVE / MBO / AJ4CO receiver streams.

### 5. Command Center, Downloads & Top Bar Controls
- **Customizable Command Deck (`screens/CommandScreen.qml`, `widgets/`, `components/CommandEditor.qml`)**: Drag/reorder/toggle dashboard widgets (`FeaturedWidget`, `HomeWidget`, `AudioWidget`, `CinemaWidget`, `ObservatoryWidget`, `AiWidget`, `SystemWidget`, `CommandShortcutsWidget`).
- **Top Command Bar (`components/ConsoleHeader.qml`)**: Displays terminal identity, Core/NEXUS status, clock, quick search (`GlobalSearch.qml`), and a **Bluetooth / Audio Output selector** popup for switching playback devices.
- **Downloads Manager (`screens/DownloadsScreen.qml`, `astra_core/downloads.py`)**: Monitor and control qBittorrent transfers (pause, resume, recheck, delete) and search/add movies & TV shows via Radarr and Sonarr.
- **Night / Clock Mode & Display Settings (`screens/DisplaySettings.qml`)**: Configurable screen-off/clock mode, brightness, and UI scaling.

### 6. NEXUS Operations, Watchdogs & Recovery
- **NEXUS Web Dashboard (`astra_core/nexus.py`, `astra_core/nexus_web/`, `astra_core/nexus_admin.py`)**: Loopback-only (`127.0.0.1:8766`) operations console reporting CPU/RAM/disk telemetry, active terminals, AI node status, music stream diagnostics, and infrastructure health.
- **Vault & Recovery (`astra_core/nexus_vault.py`, `astra_core/aegis.py`, `deployment/recovery/`)**: Encrypted credential storage and automated systemd watchdogs/backups for Core, qBittorrent, and secondary terminals.

---

## Project Structure

```text
├── astra_core/
│   ├── api.py                  # FastAPI app, lifespan, /v1/stt, /v1/tts, /v1/terminals
│   ├── config.py               # Environment-driven Core configuration
│   ├── conversation.py         # /v1/converse streaming, terminal auth & history
│   ├── intelligence.py         # Hybrid Ollama / OpenAI router & tool orchestration
│   ├── engines.py              # Faster Whisper & Kokoro / Piper synthesis wrappers
│   ├── music.py                # Music Assistant, YT Music, Loveline buffer & stream tickets
│   ├── plex.py / media.py      # Plex discovery, episode shuffle, proxy & NASA media
│   ├── youtube.py              # Integrated YouTube feeds, search & stream proxy
│   ├── observatory.py          # NASA EPIC / GOES / GIBS / Webb image proxy & cache
│   ├── downloads.py            # qBittorrent, Radarr & Sonarr bridge
│   ├── nexus.py / nexus_web/   # Local telemetry & admin UI
│   └── home/                   # Home Assistant REST/WS client, lighting, cameras, Tapo relay
├── screens/                    # Main QML screens (Lighting, Cinema, Audio, Cameras, Settings, etc.)
├── widgets/                    # Command Deck dashboard tiles
├── components/                 # Reusable QML controls, MediaSurface, MusicArt, ConsoleHeader
├── media/                      # C++ MediaController (QMediaPlayer + FFT spectrum)
├── voice/                      # C++ CoreClient, WakeDetector, AudioInput/Output
├── android/                    # AndroidManifest & Java bridges (Keystore, AudioFocus, Status)
├── deployment/                 # Ubuntu Core deploy scripts, systemd units & watchdogs
├── docs/                       # Architecture & milestone notes
├── tests/                      # Pytest backend & integration suite
└── tools/                      # build-and-push (APK build + Core deployment)
```

---

## Quick Start

### 1. Run ASTRA Core (Python 3.11+)

```sh
uv venv --python 3.11 .venv
source .venv/bin/activate
uv pip install -r astra_core/requirements-kokoro.txt
python -m spacy download en_core_web_sm
python -m astra_core
```

*(Or use `python3.11 -m venv .venv` and `python -m pip install`.)*  
Core defaults to `http://localhost:8765` (`GET /health`, `GET /ready`, `GET /version`).

### 2. Configure Environment

Copy `.env.example` to a private `.env` (`chmod 600 .env`):

| Variable | Purpose |
| --- | --- |
| `ASTRA_HOST`, `ASTRA_PORT` | Bind host/port (default `localhost`, `8765`) |
| `ASTRA_API_KEY` | Bearer token required for LAN access |
| `ASTRA_WHISPER_MODEL` | Faster Whisper model (`tiny`, `base`, etc.) |
| `ASTRA_TTS_ENGINE` | `kokoro` or `piper` |
| `ASTRA_OLLAMA_MODEL`, `ASTRA_AI_MODE` | Local model and routing (`LOCAL_ONLY`, `HYBRID`, `CLOUD_PREFERRED`) |
| `OPENAI_API_KEY`, `ASTRA_CLOUD_ENABLED` | Optional cloud escalation |
| `HOME_ASSISTANT_ENABLED`, `HOME_ASSISTANT_URL`, `HOME_ASSISTANT_TOKEN` | Home Assistant REST/WebSocket endpoint |
| `HOME_ASSISTANT_LIGHT_ALLOWLIST`, `HOME_ASSISTANT_AREA_ALLOWLIST` | Permitted lighting entities and areas |
| `ASTRA_PLEX_URL`, `ASTRA_PLEX_TOKEN` | Optional Plex server integration |

> **Security**: Never commit `.env`, API tokens, or `*.sqlite3` files. Run Core only on a trusted LAN or behind a TLS reverse proxy, and keep NEXUS bound to loopback (`127.0.0.1`).

### 3. Build the Qt 6.12 Terminal

**macOS:**
```sh
qt-cmake -S . -B build/macos
cmake --build build/macos
```

**Android (ARM64):**
```sh
cmake --build build/milestone1-android --target apk -j4
```

**Build APK + Deploy Core to Linux Host:**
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

## Roadmap / Upcoming Features

- **Smart Lock & Sensor Support (`astra_core/home/`)**: Extend Home Assistant entity discovery beyond `light` and `camera` to support `lock` and battery `sensor` entities (e.g., Eufy Smart Lock C220 via `eufy-security-ws`), with confirmation-gated voice/UI lock controls.
- **Multi-Room Speaker Grouping**: Coordinated playback and group volume controls across Music Assistant targets.
- **Expanded NEXUS Telemetry**: Live visualization of active music streams, ticket utilization, and per-terminal diagnostics in the NEXUS web UI.
- **Additional Media Sources**: Expanded local/network media provider adapters and richer voice-driven media queries.

---

## License

See repository files for component licenses and third-party notices (`assets/wake/NOTICE.txt`, `assets/fonts/Rajdhani-OFL.txt`).
