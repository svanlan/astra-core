# CHANGELOG

All notable changes in the ASTRA repository are documented in this file.

## [0.8.5] - Build 85 Maintenance & SENTINEL Media Recovery (Deployed to CORE & ATLAS — Pending ATLAS SENTINEL Interruption Test & SOVEREIGN Rollout)

### Added & Fixed (Dec 2, 2026)
- **Project Terminology (`MASTER_ROADMAP.md`, `ASTRA_HANDOFF.md`)**: Standardized logical aliases (`ASTRA`, `TERMINAL`, `CORE`, `CORTEX`, `NEXUS`, `FILES`, `ATLAS`, `SOVEREIGN`, `SENTINEL`) without altering technical identifiers, services, routes, or network config.
- **DOWNLOADS / qBittorrent Repair (`astra_core/downloads.py`, `astra_core/infrastructure.py`, `screens/DownloadsScreen.qml`, `voice/CoreClientObservatory.cpp`)**:
  - Diagnosed silent `403` / missing-session failures in `_qbit_session` when Vault credentials were absent or rejected, and fixed `DownloadsScreen.qml` treating `unconfigured` as `"VPN PROTECTED"` and clearing cached queues on transient errors.
  - Added explicit `filter="all"` torrent retrieval covering all qBittorrent v4/v5 states (`downloading`, `uploading`, `seeding`, `queuedDL/UP`, `pausedDL/UP`, `stoppedDL/UP`, `stalledDL/UP`, `checking*`, `moving`, `error`, `missingFiles`, etc.) with `downloaded`, `size`, `dlspeed`, `upspeed`, `eta`, `state_label`, and `error` details.
  - Distinguished `ok` (empty vs populated), `auth_required`, `auth_failed`, `timeout`, `unreachable`, and `stale` cached inventory in `DownloadsScreen.qml`, added `qbit_host_report()` so `"VPN PROTECTED"` only renders when Gluetun is verified healthy, and added non-destructive `start`/`stop`/`pause`/`resume`/`recheck` actions (excluding destructive delete).
- **COMMAND Screen Cleanup (`screens/CommandScreen.qml`, `screens/LightingScreen.qml`, `screens/SettingsScreen.qml`, `components/ConsoleHeader.qml`, `widgets/AudioWidget.qml`)**:
  - Removed the redundant `Customize COMMAND` row from `CommandScreen.qml`, reclaimed its vertical space, and moved the `Customize` entry point to the `HOME` hero header (`LightingScreen.qml` → `Main.qml` `commandEditor.open()`).
  - Increased global header page-label left margin in `ConsoleHeader.qml` (`brandWidth + 32`, +14px) so section titles clear the angled divider across all screens.
  - Fixed `AudioWidget.qml` (`NOW PLAYING`) artwork/text sizing, clipping, and bottom control-row height so playback buttons never overlap the bottom border.
- **SENTINEL Media Interruption & Restoration (`Main.qml`, `screens/CinemaScreen.qml`, `media/MediaController.h`, `media/MediaController.cpp`, `voice/CoreClient.h`, `voice/CoreClient.cpp`)**:
  - Added single-capture `sentinelSnapshot` in `Main.qml` (never overwritten by repeated triggers during the same takeover) capturing active screen, `mediaExpanded`, `CinemaScreen` Plex/YouTube session (`playingEntry`, `wasPlaying`, `position`, `floating`, `shuffleQueue`, `shuffleIndex`), and `MediaController` state (`id`, `engine`, `wasPlaying`, `position`, `live`, `volume`, `outputIndex`, `shuffle`, `repeat`, `queue`).
  - Added `CinemaScreen.suspendForSentinel()` / `restoreFromSentinel()` so Plex/YouTube sessions pause in-place instead of being destroyed by `closePlayback()`, and `MediaController::captureSentinelState()` / `suspendForSentinel()` / `restoreFromSentinel()` so Music Assistant, YouTube Music, Radio, and Recordings resume at their exact saved position/queue only if they were playing before takeover.
  - Implemented Android `AudioManager` (`STREAM_MUSIC`) volume escalation and restoration in `CoreClient::setMonitorVolume(bool active)`, wrapped capture/restoration in `try/catch` so entertainment errors never interrupt `SENTINEL`, and incremented `QT_ANDROID_VERSION_CODE` to `85` in `CMakeLists.txt`.

## [0.8.5] - NEXUS 3.0: APEX & Dec 2, 2026 Operational Updates

### Operational Recovery & Governance (Dec 2, 2026)
- **Permanent P0 Directive (`MASTER_ROADMAP.md`, `ASTRA_HANDOFF.md`)**: Added **P0 — Critical Bedroom Monitoring Reliability** at the top of both documents—making Jensen's bedroom monitoring ASTRA's highest-priority production capability with mandatory auto-recovery, loud/visual failure alerts, architectural isolation, and regression-stop rules.
- **ATLAS Tablet Connectivity (`SM-X230`, Android 16, `R5GL94WRD1D`)**: Diagnosed Deco mesh L2 ARP failure (`No route to host` between BSSID `f0:09:0d:0c:45:bf` and `astra-core` `f0:09:0d:0c:45:10`); cycled ATLAS Wi-Fi (`192.168.68.57`) to restore `Core: Connected` and `HA: connected` without rebuilding APKs.
- **Tapo Camera RTSP Recovery (`/var/lib/astra/tapo-rtsp.json` on `astra-core`)**: Diagnosed `ConnectionRefusedError: [Errno 111]` on port `554` caused by stale DHCP IPs (`.77` / `.99`). Rebooted Jensen's bedroom camera, atomically updated `/var/lib/astra/tapo-rtsp.json` (`root:astra` `0640`, no service restart required) to `192.168.68.107` (Jensen's camera, MAC `7C:F1:7E:91:46:F4`) and `192.168.68.67` (ASTRA-Core camera, MAC `3C:6A:D2:82:FC:32`), verified port `554`, and reserved both IPs in TP-Link Deco **Address Reservation**.
- **Mac SSH Tunnel**: Replaced stale `ssh` tunnel (`PID 47056`) with fresh tunnel (`PID 47287`) forwarding `127.0.0.1:8766 → 127.0.0.1:8765` (`/nexus`) and `127.0.0.1:8767 → 127.0.0.1:8767` (Remote Terminal).

### Added & Redesigned (`astra_core/nexus_web/`, `astra_core/nexus.py`, `astra_core/nexus_admin.py`, `astra_core/nexus_vault.py`, `astra_core/api.py`, `tools/build-and-push`, `deployment/ubuntu/deploy.sh`, `tests/test_nexus*.py`)
- **NEXUS 3.0 ("APEX") Console Redesign**:
  - Replaced legacy floating-window layout with a deep midnight-navy glassmorphic shell (`nexus.css`, `index.html`), persistent grouped left navigation (`COMMAND`, `ADMINISTRATION`, `OPERATIONS`, `SYSTEM`) with collapsible compact mode, minimal top command bar (`⌘K` / `Ctrl K` Command Palette, Core status, admin session unlock with automatic `#unlock-password` focus, priority alerts popover, Quick Terminal drawer toggle `Ctrl+\``, live clock), and responsive mobile drawer.
  - Built **Overview** Bento dashboard: 4 KPI cards with inline SVG sparklines (Infrastructure Health, AI Performance, Connected Terminals, Storage Health), **System Overview** holographic wireframe wave mesh + central orb centerpiece with curved horizon glow and `Topology / Utilization / Pipeline / Music & Media` tabs, Priority Alerts, Recent Activity feed, Performance Trends (`1h / 24h / 7d`), and Stage Workload donut chart.
  - Implemented full parity views in `nexus.js` and `nexus_admin_views.js` for **Infrastructure** (`ASTRA-CORE`, `ASTRA-2` GPU/VRAM/Ollama, `FILES` NAS/Docker), **Intelligence** (6-stage voice pipeline + stage timings), **Devices** (`ATLAS`, `SOVEREIGN`), **Personality Lab**, **Knowledge Library**, write-only **Credential Vault** (supporting both built-in services and arbitrary custom credentials), **Integrations** (Home Automation, Entertainment & Music Diagnostics, Sonarr/Radarr/Prowlarr/qBittorrent Media Management, Monitor Intervals), **Recovery Center** (reading `s.state || s.status` watchdog states, maintenance toggles, thresholds, diagnostics), **Backup & Restore + Storage/Release Retention**, **Remote Terminal** (full view + persistent drawer), **Activity & Audit**, and **Settings** (UI preferences + Adult Browser device permissions & catalog).
- **Backend, Vault & Packaging Updates**:
  - Expanded `app.state.performance` buffer from 60 to 500 items (`astra_core/api.py`).
  - Added bounded `telemetry_history` (`maxlen=2016`), terminal `id` in `terminals`, read-only `/opt/astra/releases` summary, 7-day `performance` window, and `nexus_admin_views.js` static allowlist (`astra_core/nexus.py`).
  - Added `GET /nexus-admin/audit` (`astra_core/nexus_admin.py`) and arbitrary custom service credential support (`SERVICE_NAME` regex) in `astra_core/nexus_vault.py`.
  - Added `nexus_admin_views.js` to both `tools/build-and-push` and `deployment/ubuntu/deploy.sh` packaging allowlists, plus tests in `tests/test_nexus.py` and `tests/test_nexus_vault.py` (pending `pytest` execution & `./tools/build-and-push --deploy-only` if not yet run).

## [0.8.5] - Build 84 (Deployed Dec 1, 2026 — Core `20261202T014501Z-WGJ6EL`)

### Verified & Deployed
- **Deployment & Regression Baseline**:
  - Deployed ASTRA Core release `20261202T014501Z-WGJ6EL` via `build-and-push` (active `19:45:28 CST`, `0` automatic restarts, Core disk `45 GB / 468 GB` / `11%`).
  - Pre-deployment encrypted backup completed (`19:43:41 CST`, `astra-20261202T014338Z.tar.gz.age`).
  - All **67 targeted regression tests** passed in `1.31s` (`tests/test_music.py`, `test_core_api.py`, `test_plex.py`, `test_cameras.py`, `test_media.py`, `test_deployment.py`, `test_nexus.py`).
  - Installed build 84 on both **ATLAS** and **SOVEREIGN** (upgraded from build 83), both confirmed via ADB (full on-device functional smoke testing pending).

### Fixed
- **Music Streaming Ticket Exhaustion (`astra_core/music.py`, `astra_core/api.py`, `astra_core/nexus.py`, `voice/CoreClient*`, `media/MediaController.cpp`)**:
  - Replaced 200-track playlist ticket preallocation with on-demand ticket issuance (`POST /v1/music/ticket`).
  - Separated `active_streams` (`MAX_ACTIVE_STREAMS = 16`, `MAX_ACTIVE_STREAMS_PER_TERMINAL = 4`) from `tickets` (`MAX_TICKETS = 512`, `MAX_TICKETS_PER_TERMINAL = 8`).
  - Added client disconnect detection (`request.is_disconnected()`), `try/finally` upstream/HTTP client cleanup, clean Core shutdown hook (`music_shutdown()`), and `/v1/music/diagnostics` + `/nexus-api/status` `music` telemetry.
  - Added `tests/test_music.py` regression suite (4/4 passing).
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
