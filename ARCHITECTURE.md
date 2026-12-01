# PROJECT ASTRA: Architecture Overview

## Topology

- **ASTRA-CORE (Ubuntu)**: Central FastAPI/Uvicorn backend (`astra_core/`, port `8765`), Faster Whisper STT, Kokoro/Piper TTS, SQLite conversation/memory store, Home Assistant REST/WS bridge, Plex/YouTube/Music Assistant/Loveline/Observatory proxies, and NEXUS web server.
- **ASTRA-2 (Ubuntu, GTX 1060)**: Primary local Ollama GPU inference (`qwen3:4b-instruct-2507-q4_K_M` on port `11434`), fullscreen Chromium NEXUS kiosk (`http://127.0.0.1:8766/nexus` via systemd loopback SSH tunnel), and ASTRA-2 recovery watchdog.
- **FILES (Synology DS923+ NAS)**: Plex Media Server (`32400`), Home Assistant Container, download stack (Sonarr, Radarr, Prowlarr, qBittorrent behind Gluetun VPN), and encrypted ASTRA backup target.
- **ATLAS & SOVEREIGN (Android Tablets)**: Native Qt 6.12 / QML / C++ terminals with on-device Sherpa-ONNX wake word + Silero VAD, Android Keystore token storage, and native `QMediaPlayer` / `MediaController` playback.

## Key Subsystems

- **Voice & AI (`voice/`, `astra_core/engines.py`, `intelligence.py`, `conversation.py`)**: On-device wake word -> Core wake arbitration -> WAV upload to `/v1/stt` -> AI router (ASTRA-2 Ollama primary, Core CPU Ollama fallback, optional consent-gated OpenAI) -> `/v1/tts` audio response.
- **Home & Cameras (`astra_core/home/`, `screens/LightingScreen.qml`, `LiveCameraView.qml`)**: Home Assistant REST + WebSocket state sync for allowlisted lights and cameras; Tapo RTSP-to-HLS relay and sound-triggered baby monitor takeover.
- **Music & Audio (`astra_core/music.py`, `media/MediaController.cpp`, `screens/AudioScreen.qml`)**:
  - Playlist/album loads issue 1 initial ticket; subsequent tracks request tickets on demand via `POST /v1/music/ticket`.
  - `active_streams` tracks live `GET` connections independently from `tickets` and cleans up upstream `httpx.AsyncClient` instances on disconnect, error, or Core shutdown.
  - Loveline maintains a bounded Icecast ring buffer (`_LovelineBuffer`) with metadata/air-date parsing.
- **Cinema & YouTube (`astra_core/plex.py`, `media.py`, `youtube.py`, `screens/CinemaScreen.qml`)**: Authenticated Plex discovery, byte-range streaming proxy, progress sync, TV episode shuffle (`/v1/media/plex/episodes/{id}`), and native in-app YouTube feeds/search/playback.
- **Operations & Recovery (`astra_core/nexus*.py`, `deployment/`)**: Loopback-only NEXUS admin UI, encrypted Credential Vault, Personality Lab, Knowledge Library, `age`-encrypted backups to FILES, systemd watchdogs, and bounded release retention (`prune-releases.sh`).
