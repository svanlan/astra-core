# CHANGELOG

All notable changes in the ASTRA repository are documented in this file.

## [0.8.5] - Build 84 (Pending Deployment & On-Device Verification)

### Fixed
- **Music Streaming Ticket Exhaustion (`astra_core/music.py`, `astra_core/api.py`, `astra_core/nexus.py`, `voice/CoreClient*`, `media/MediaController.cpp`)**:
  - Replaced 200-track playlist ticket preallocation with on-demand ticket issuance (`POST /v1/music/ticket`).
  - Separated `active_streams` (`MAX_ACTIVE_STREAMS = 16`, `MAX_ACTIVE_STREAMS_PER_TERMINAL = 4`) from `tickets` (`MAX_TICKETS = 512`, `MAX_TICKETS_PER_TERMINAL = 8`).
  - Added client disconnect detection (`request.is_disconnected()`), `try/finally` upstream/HTTP client cleanup, clean Core shutdown hook (`music_shutdown()`), and `/v1/music/diagnostics` + `/nexus-api/status` `music` telemetry.
  - Added `tests/test_music.py` regression suite (compile-checked; awaiting `pytest` execution).
- **HOME Screen Layout (`screens/LightingScreen.qml`)**: Fixed uneven card heights and overlapping header text; added uniform zone cards, brightness sliders, presets, House Summary, Quick Actions, and Recent Alerts / Infrastructure Status sidebar.
- **Fullscreen Music Metadata (`screens/UnifiedPlayer.qml`)**: Replaced `"No observation time supplied"` with artist / air-date subtitle for music items.

### Added
- **Fullscreen Music & Loveline Artwork (`components/MediaSurface.qml`)**: Added dimmed artwork backdrop, framed `MusicArt` cover, track/episode metadata, and live 64-bin `SignalSpectrum` for `engine === "music"`.
- **TV Show Episode Shuffle (`astra_core/plex.py`, `astra_core/media.py`, `screens/CinemaDetail.qml`, `screens/CinemaScreen.qml`)**: Added `GET /v1/media/plex/episodes/{identifier}` and `Shuffle` button on TV show details with Next/Previous/Auto-advance shuffle queue support.
- **Native In-App YouTube (`astra_core/youtube.py`, `screens/CinemaScreen.qml`)**: Integrated Trending, Subscriptions, Watch Later, Liked feeds, search, and native playback.
- **Loveline Rewind Buffer, Air-Date & Artwork (`astra_core/music.py`, `screens/AudioScreen.qml`, `components/MusicArt.qml`, `components/MediaDock.qml`)**: Added Icecast ring buffer, air-date extraction, and artwork caching across Music Assistant, YouTube Music, and Loveline.
- **Baby Monitor & Camera Preview Controls (`Main.qml`, `components/LiveCameraView.qml`)**: Added tap-anywhere dismissal on sound-triggered fullscreen camera takeover and a compact, label-free monitoring `Switch` beside `LIVE · MUTED`.
- **Top Bar Audio Output Selector (`components/ConsoleHeader.qml`, `components/Glyph.qml`)**: Added quick Bluetooth / audio output selector pill and popup.
- **Project Documentation & Git Hygiene**: Initialized Git on `main`, updated `.gitignore`, generalized paths in docs, expanded `README.md`, and added `MASTER_ROADMAP.md`, `DEPLOYMENT_STATUS.md`, `KNOWN_ISSUES.md`, `ARCHITECTURE.md`, and `CHANGELOG.md`.
