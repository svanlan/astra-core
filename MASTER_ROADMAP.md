# PROJECT ASTRA: Master Roadmap

## Approved development sequence — December 8, 2026

1. **PROJECT ECHO — in progress:** continuous follow-up voice interaction, cancellation/barge-in with hardware echo-cancellation gating, sentence speech streaming, contextual references and NEXUS settings/diagnostics. Preserve Bella, personality, privacy/routing, asynchronous memory, SENTINEL and user volume. OTA-only Android rollout; physical acoustic and install acceptance required. Deployment hardening is the current prerequisite: authenticated Core release distribution, NEXUS Deployment Center, staged wireless/Android installer updates, retained build 93 and post-install health verification. ATLAS and SOVEREIGN follow-up/context tests passed physically; adult history persistence repaired. Hands-free barge-in/AEC hardware acceptance remains separate from the approved push-to-talk RELAY intercom.
2. **PROJECT RELAY — in progress:** consent-based conversation/display/playback handoff, two-way push-to-talk intercom (administrator selected), announcements, shared timers/availability and NEXUS permissions/quiet hours/diagnostics. Reuse wake arbitration; preserve SENTINEL and volume. Build 96 deployed OTA and verified by fresh heartbeat/build reports on both terminals. Two-way intercom audio passed on build 95; build 96 repairs refresh/release handling and improves guidance. Family-profile conversation handoff passed physically (COMET); structured agenda handoff passed physically in both directions. Playback, announcements, shared-timer display, wake arbitration and build-96 microphone-release hardware checks remain in progress.
3. **PROJECT CORTEX — deployed; physical acceptance pending:** reviewed multi-action plans, verified-result conditions/dependencies, per-step confirmation, cancellation, profile-scoped routines and native/NEXUS administration. Existing APK 97 and frozen matching Core bundle deployed without rebuilding. ATLAS installed through paired wireless ADB; SOVEREIGN through authenticated Core OTA and normal Android approval. Both have verified build 97, fresh heartbeat/Core connectivity and retained settings; temporary sudo revoked. Outstanding CORTEX and RELAY physical tests remain in `docs/cortex-requirements.md`. PROJECT CORTEX is distinct from the ASTRA-2/CORTEX host alias.


**Revision date:** December 2, 2026 (09:33 CST)
**Audit scope:** Reconciled against `main` (`c52ea90`), Dec 1 Core deployment (`20261202T014501Z-WGJ6EL`), 67/67 passing regression tests (`1.31s`), and ADB-confirmed build 84 on both ATLAS and SOVEREIGN.

---

## P0 — Critical Bedroom Monitoring Reliability

**December 7, 2026 — authoritative volume correction (build 93):** SENTINEL automatically activates live camera video and audio while preserving the terminal's current user-selected media volume. SENTINEL must never automatically override the user's volume preference. Earlier maximum-volume and volume-restoration requirements are permanently superseded. Camera-stream unmuting remains automatic; system mute and volume are untouched, including reconnects and subsequent events.


Jensen's bedroom monitoring is ASTRA's single highest-priority production capability.

Its availability and reliability take precedence over all other features, visual improvements, performance optimizations, and development milestones.

Every future development task must preserve existing monitoring functionality.

Monitoring must automatically recover from network interruptions, camera disconnections, expired streaming sessions, Core restarts, tablet restarts, and multimedia player failures.

Armed monitoring must never silently fail. Persistent failures must generate prominent visual and audible alerts.

A successful network connection or HTTP response alone does not constitute successful monitoring. Actual video frame freshness, audio availability, event detection, automatic fullscreen activation, and preservation of the user-selected volume must be verified.

Prioritize architectural isolation so unrelated failures in AI, media, integrations, or NEXUS cannot interrupt bedroom monitoring.

Any development that introduces a bedroom monitoring regression must stop until that regression is resolved.

This requirement is permanent and supersedes all lower-priority roadmap work.

---

## Project Terminology (Logical Aliases)

- **ASTRA**: The entire ecosystem.
- **TERMINAL**: The Android touchscreen application.
- **CORE**: `ASTRA-CORE` backend (`192.168.68.85:8765`).
- **CORTEX**: `ASTRA-2` GPU inference server (`192.168.68.81`).
- **NEXUS**: Administration web application (`127.0.0.1:8766/nexus`).
- **FILES**: Synology NAS (`192.168.68.83`).
- **ATLAS**: Upstairs terminal (`SM-X230`, Android 16, `R5GL94WRD1D`).
- **SOVEREIGN**: Downstairs terminal (`KFTRWI`, Android 9, `G001KT0614320R44`).
- **SENTINEL**: Critical bedroom camera monitoring subsystem.

*(Logical aliases only; hostnames, systemd services, packages, directories, API routes, device IDs, credentials, and network configuration remain unchanged.)*

---

## Status Classification Key

- **`VERIFIED`**: Implemented, deployed, and confirmed working on target hardware/environment.
- **`DEPLOYED`**: Implemented and deployed, awaiting full end-to-end verification.
- **`IMPLEMENTED`**: Code exists in the canonical repository, not yet built/deployed/verified on target devices.
- **`IN PROGRESS`**: Partially implemented in code or active investigation.
- **`PLANNED`**: Approved future work not yet started.
- **`BLOCKED`**: Cannot proceed due to an external dependency, missing credentials, or technical limitation.
- **`PROPOSED`**: Idea/scope not yet formally approved for implementation.
- **`SUPERSEDED`**: Replaced by a different implementation or architectural decision.
- **`UNKNOWN`**: Insufficient evidence in the repository to determine live runtime status.

---

## 1. Summary of Recent Changes Missing from ChatGPT's Roadmap

1. **Music Streaming Ticket Lifecycle & Diagnostics (`astra_core/music.py`, `api.py`, `nexus.py`, `CoreClient`, `MediaController.cpp`, `tests/test_music.py`)**:
   - Refactored `POST /v1/music/play` so playlists/albums issue only 1 initial ticket instead of up to 200 preallocated tickets.
   - Added on-demand `POST /v1/music/ticket`, separate `active_streams` tracking (`MAX_ACTIVE_STREAMS = 16`, `MAX_ACTIVE_STREAMS_PER_TERMINAL = 4`) vs `tickets` (`MAX_TICKETS = 512`, `MAX_TICKETS_PER_TERMINAL = 8`), disconnect cleanup (`request.is_disconnected()`), clean `music_shutdown()` in `api.py`, and `GET /v1/music/diagnostics` + `"music"` key in `/nexus-api/status`.
2. **Loveline Metadata, Rewind Buffer & Artwork (`astra_core/music.py`, `AudioScreen.qml`, `MusicArt.qml`, `MediaDock.qml`)**:
   - Added Icecast ring buffer (`_LovelineBuffer`), air-date parsing, and album/show artwork caching across Music Assistant, YouTube Music, and Loveline.
3. **Fullscreen Music & Loveline Artwork (`components/MediaSurface.qml`, `screens/UnifiedPlayer.qml`)**:
   - Replaced blank black screen for `engine === "music"` with dimmed full-bleed artwork backdrop, framed `MusicArt`, track/episode metadata, and live 64-bin `SignalSpectrum`.
4. **Native In-App YouTube Integration (`astra_core/youtube.py`, `screens/CinemaScreen.qml`)**:
   - Replaced external browser launch with native in-app Trending, Subscriptions, Watch Later, Liked feeds, search, and playback.
5. **TV Show Episode Shuffle (`astra_core/plex.py`, `astra_core/media.py`, `screens/CinemaDetail.qml`, `screens/CinemaScreen.qml`)**:
   - Added `GET /v1/media/plex/episodes/{identifier}` and a `Shuffle` button on TV show detail views with Next/Previous/Auto-advance shuffle queue routing.
6. **HOME Screen Redesign (`screens/LightingScreen.qml`)**:
   - Redesigned with uniform zone cards (`196px` height), non-overlapping `TapHandler` headers, House Summary + Quick Actions (`All Off`, `Evening`, `Night`, `Away`), brightness sliders, preset pills, and `Recent Alerts` + `Infrastructure Status` sidebar.
7. **Top Bar Bluetooth / Audio Output Selector (`components/ConsoleHeader.qml`, `components/Glyph.qml`)**:
   - Added quick audio/Bluetooth output switcher pill and popup in the top command bar.
8. **Baby / Sound Monitor UX (`Main.qml`, `components/LiveCameraView.qml`)**:
   - Added tap-anywhere-to-dismiss on automatic sound-triggered camera takeover and a compact, label-free `Switch` next to `LIVE · MUTED` on the featured Home camera preview.
9. **Eufy Smart Lock C220 (`T8506`) Compatibility Investigation**:
   - Determined `bropat/eufy-security-ws` (v1.9.9 / `eufy-security-client` 3.7.0, archived Sep 12, 2026) + `fuatakgun/eufy_security` (HACS) is the viable path with confirmed C220/T8506 lock/unlock + battery + drain fix, whereas `mscodemonkey/eufy-mega-security` is experimental read-only. Blocked on Synology NAS (`FILES`) SSH user and dedicated Eufy guest Admin account.
10. **Repository & Documentation Hygiene (`.gitignore`, `README.md`, `ASTRA_HANDOFF.md`, `docs/`)**:
    - Initialized Git repository on `main`, excluded `*.apk`/`.env`/`*.sqlite3`/`/build/`, scrubbed user-specific paths, and expanded `README.md`.

---

## 2. Corrections to Inaccurate or Outdated Roadmap Statements

| Item | ChatGPT Roadmap Statement | Actual State in Canonical Repo |
| --- | --- | --- |
| **ASTRA Terminal Version** | "Last known ASTRA Terminal version: **0.8.5, build 45**" | `CMakeLists.txt` is **`0.8.5`, `QT_ANDROID_VERSION_CODE 84`** (live tablet build unverified from sandbox). |
| **Storage Growth Cause** | "Consuming ~10 GB/day; identify actual sources" | `deployment/recovery/storage.md` already identified **41 GiB in accumulated deployment releases** and per-release Python venvs; `prune-releases.sh` & disk watchdogs exist in repo. |
| **Music Ticket Fix** | "Gemini reportedly implemented a fix" | **Implemented** in `astra_core/music.py` + `MediaController.cpp` (build 83+), but **not yet executed with `pytest`** (missing `pytest` in Mac system Python) and **not yet deployed/verified on tablets**. |
| **HOME Screen Redesign** | "Recently requested; Gemini status unknown" | **Implemented** in `screens/LightingScreen.qml` (pending on-device visual verification). |
| **YouTube Integration** | Only Music Assistant / YT Music listed | Native in-app YouTube (`astra_core/youtube.py`, `CinemaScreen.qml`) is also **implemented**; leftover `YouTubeBrowser.java` from earlier WebView iteration still exists in repo. |
| **Bluetooth Audio** | "Bluetooth speaker experiment... did not produce audio" | Retained as a secondary feature; top-bar audio output selector (`ConsoleHeader.qml`) is **implemented**. |

---

## 3. Current Infrastructure & Versions

| System | Responsibility | Version / Evidence | Status |
| --- | --- | --- | --- |
| **ASTRA-CORE** | Central orchestration, APIs, STT/TTS, proxies | `0.8.5`, release `20261202T014501Z-WGJ6EL` (active `19:45:28 CST`, `0` restarts, `11%` disk) | `DEPLOYED` |
| **ASTRA-2** | GPU inference (Ollama), NEXUS kiosk | Recovery snapshot & Core watchdog completed successfully | `DEPLOYED` |
| **FILES** | Synology DS923+ NAS, Plex, Docker, HA, backups | Nightly (`03:00:45 CST`) & pre-deploy (`19:43:41 CST`) encrypted backups verified; SSH `Permission denied` | `VERIFIED` (backups) / `BLOCKED` (Eufy SSH) |
| **ATLAS** | Android touchscreen terminal (`R5GL94WRD1D`) | `0.8.5` build `84` confirmed installed via ADB | `DEPLOYED` |
| **SOVEREIGN** | Android touchscreen terminal (`G001KT0614320R44`) | `0.8.5` build `84` (upgraded from 83) confirmed via ADB | `DEPLOYED` |
| **NEXUS** | Loopback admin console (`127.0.0.1:8766`) | Bundled in `20261202T014501Z-WGJ6EL` | `DEPLOYED` |
| **Home Assistant** | Smart-home REST/WS backend | Connected via `astra_core/home/client.py` | `VERIFIED` (prior session; Eufy pending) |
| **Music Assistant** | Music/YT Music backend | `tests/test_music.py` 4/4 passing (`67/67` total) | `DEPLOYED` (sustained live tablet playback pending) |

---

## 4. Consolidated Master Roadmap

### 4.1 Critical Stability & Infrastructure (Priority 0)

| Item | Status | Notes |
| --- | --- | --- |
| **Storage growth root-cause identification** | `VERIFIED` | `deployment/recovery/storage.md`: 41 GiB from accumulated deployment releases/venvs. |
| **Release pruning & retention (`deploy.sh` / `prune-releases.sh`)** | `DEPLOYED` | `45 GB / 468 GB` (`11%`), `~3.8 GB` releases, `64 MB` journals; live `--preview` & multi-day trend pending. |
| **Disk thresholds & watchdog sampling (`168h`)** | `VERIFIED` | Core watchdog and ASTRA-2 recovery snapshot services completed cleanly. |
| **Display disk growth trends in NEXUS** | `IMPLEMENTED` | Implemented in **NEXUS 3.0** Backup/Storage & Overview trend views; pending Core deploy. |
| **Bounded media/artwork caches** | `DEPLOYED` | `art_cache` (256), `stream_cache` (128), `art_registry` (2048), `cinema-v1` (96 MB) bounded. |
| **On-demand music streaming tickets (`POST /v1/music/ticket`)** | `DEPLOYED` | `tests/test_music.py` 4/4 passing; sustained live tablet verification pending. |
| **Separate `active_streams` vs `tickets` + disconnect cleanup** | `DEPLOYED` | Verified in `pytest`; live tablet verification pending. |
| **Expose active streams & ticket metrics in `/nexus-api/status`** | `IMPLEMENTED` | Exposed in `app.state.music_diagnostics()` and rendered in **NEXUS 3.0** Overview & Integrations; pending Core deploy. |
| **Verify prolonged playback, ATLAS/SOVEREIGN independence** | `IN PROGRESS` | Build 84 confirmed on both tablets; live sustained test pending. |
| **Infrastructure reliability (DHCP, recovery, backup/restore tests)** | `IN PROGRESS` | Watchdogs & systemd units exist in `deployment/`; live post-restart audit pending. |

### 4.2 Intelligence & Voice (Priority 1)

| Item | Status | Notes |
| --- | --- | --- |
| **Distributed inference (ASTRA-2 GPU + Core CPU fallback)** | `VERIFIED` | Ollama routing + automatic fallback implemented and previously verified. |
| **Expanded inference performance telemetry (TTFT, tok/s)** | `IN PROGRESS` | Basic recognition/synthesis ms tracked in `app.state.performance`; TTFT/tok/s pending. |
| **Bella TTS voice & Kokoro/Piper engines** | `VERIFIED` | Supported in `engines.py` and `voice_worker.py`. |
| **Personality Lab & revision history in NEXUS** | `VERIFIED` | Implemented in `nexus_admin.py` and `prompts/`. |
| **Speech cleanup (no emojis, no unsolicited jokes/tails)** | `IMPLEMENTED` | Verified by `tests/test_core_api.py` (`prepare_speech`, `spoken_reply`). |
| **On-device wake word + multi-terminal wake arbitration** | `IMPLEMENTED` | `WakeWordEngine.cpp` + `astra_core/voice_arbitration.py`. |
| **Voice interruption, cancellation & pipeline latency in NEXUS** | `IN PROGRESS` | Cancel/interrupt supported; full E2E latency breakdown in NEXUS pending. |
| **Persistent SQLite memory & NEXUS Knowledge Library** | `IMPLEMENTED` | `memory.py`, `memory_ext.py`, `nexus_admin.py`. |
| **Interactive actions (timers/reminders)** | `IN PROGRESS` | Timers & lighting tools implemented; notes, lists, weather, vault actions `PLANNED`. |

### 4.3 ASTRA Terminal UI (Priority 1)

| Item | Status | Notes |
| --- | --- | --- |
| **HOME / Lighting screen redesign (`LightingScreen.qml`)** | `IMPLEMENTED` | House Summary, Quick Actions, uniform zone cards, alerts/infra sidebar. |
| **Top bar cleanup & Bluetooth/audio output selector** | `IMPLEMENTED` | `ConsoleHeader.qml` updated; needs on-device visual verification. |
| **Fullscreen music & Loveline artwork (`MediaSurface.qml`)** | `IMPLEMENTED` | Album art + metadata + `SignalSpectrum` added (build 84). |
| **Device-specific home screens & non-Fire Android support** | `PLANNED` | Currently shared layout tuned for landscape tablets. |

### 4.4 Home Automation (Priority 1)

| Item | Status | Notes |
| --- | --- | --- |
| **Home Assistant REST/WS lighting discovery & control** | `VERIFIED` | Allowlist/denylist, areas, colors, Kelvin, confirmation loop operational. |
| **Smart plugs, scenes, climate, routine management** | `PLANNED` | `astra_core/home/lighting.py` currently filters to `light` domain (+ `allow_scenes`). |
| **Eufy Smart Lock C220 (`T8506`) compatibility research** | `VERIFIED` | `eufy-security-ws:1.9.9` + `fuatakgun/eufy_security` confirmed; `eufy-mega-security` read-only. |
| **Eufy C220 deployment on FILES + HA discovery** | `BLOCKED` | Blocked on Synology NAS SSH credentials and dedicated Eufy guest Admin account. |
| **Expose HA `lock` & battery `sensor` entities to ASTRA** | `PLANNED` | Requires extending `astra_core/home/` beyond `light` and `camera`. |

### 4.5 Entertainment & Cinema (Priority 2)

| Item | Status | Notes |
| --- | --- | --- |
| **Plex library discovery, search, Continue Watching, playback** | `VERIFIED` | Operational; `test_plex.py` covers discovery/playback/context. |
| **TV Show Episode Shuffle (`CinemaDetail.qml`, `plex.py`)** | `IMPLEMENTED` | `/v1/media/plex/episodes/{id}` + Shuffle queue in `CinemaScreen.qml` (build 84). |
| **Integrated YouTube (`astra_core/youtube.py`, `CinemaScreen.qml`)** | `IMPLEMENTED` | Feeds, search, and native playback (build 84). |
| **Music Assistant, YouTube Music & Loveline rewind** | `IN PROGRESS` | Implemented; awaiting live verification of ticket-exhaustion fix. |
| **Whole-house audio (Nest Audio, speaker grouping, ducking)** | `PLANNED` | Remote speaker target selection exists; grouping and TTS ducking unstarted. |
| **Media acquisition (qBittorrent, Radarr, Sonarr UI)** | `IMPLEMENTED` | `astra_core/downloads.py` + `DownloadsScreen.qml` + mobile `DOWNLOADS`; `MediaAutonomy` (`astra_core/media_autonomy.py`) enforces continuous compliance & indexer reliability. |
| **ASTRA CHANNELS (Reddit/NASA/Plex continuous TV)** | `PROPOSED` | Phases A–D unstarted. |

### 4.6 ASTRA Security & Cameras (Priority 2–3)

| Item | Status | Notes |
| --- | --- | --- |
| **Tapo / HA live camera feeds & snapshot caching** | `VERIFIED` | `cameras.py` + `LiveCameraView.qml`. |
| **Sound-triggered baby monitor + tap-anywhere dismiss** | `IMPLEMENTED` | `Main.qml` tap-to-dismiss + `LiveCameraView.qml` compact monitoring `Switch` (build 82+). |
| **Camera account privacy separation (Tapo guest share)** | `PLANNED` | Household account configuration change pending. |
| **Frigate / go2rtc, Amcrest/Reolink, NVR recording, modes** | `PROPOSED` | Architectural expansion unstarted. |

### 4.7 NEXUS, Observatory, Satellites & Proactive Intelligence (Priority 2–4)

| Item | Status | Notes |
| --- | --- | --- |
| **NEXUS 2.0 kiosk, Vault, Recovery, Backups, Remote Terminal** | `DEPLOYED` | Superseded in repo by **NEXUS 3.0: APEX** (`astra_core/nexus_web/`); live Core still serves `20261202T014501Z-WGJ6EL`. |
| **NEXUS 3.0: APEX UI redesign & expanded GPU/stream/disk telemetry** | `IMPLEMENTED` | Redesigned glassmorphic left-nav UI, interactive topology, 1h/24h/7d trends, Music & Media diagnostics, and `/nexus-admin/audit` implemented in repo; pending Core deploy & kiosk verification. |
| **ASTRA Observatory (NASA EPIC/GOES/GIBS/Webb & Space Radio)** | `VERIFIED` | Operational; live telescope hardware & sky conditions `PROPOSED`. |
| **ASTRA Satellites (Echo Show 5 / screenless nodes / multi-device)** | `PROPOSED` | Multi-terminal wake arbitration exists; hardware satellites unstarted. |
| **Proactive Intelligence (briefings, weather, calendar, energy)** | `PROPOSED` | Long-term roadmap. |

---

## 5. Technical Debt, Outstanding Bugs & Blockers

1. **On-Device Build 84 Smoke Testing & Sustained Music Playback**: Core (`20261202T014501Z-WGJ6EL`) and build 84 APKs (ATLAS & SOVEREIGN confirmed via ADB) are deployed and 67/67 regression tests pass, but full on-device functional smoke testing and sustained live music playback remain open.
2. **Multi-Day Storage & DR Restore Verification**: Current Core disk is healthy (`11%`, `399 GB` free), and encrypted backups succeeded (`astra-20261202T014338Z.tar.gz.age`), but multi-day growth stability, standalone `prune-releases.sh --preview`, and isolated DR restore remain untested.
3. **Eufy C220 Blocker**: Cannot inspect `/volume1/docker` on `FILES` (`Permission denied` for `192.168.68.83`) and no dedicated Eufy guest Admin account exists yet.
4. **Leftover WebView Code**: `android/src/org/astra/terminal/YouTubeBrowser.java` and `CoreClient::openYouTube` remain in the codebase after switching YouTube to native in-app playback.
5. **Single-Domain Home Filtering**: `astra_core/home/lighting.py` hardcodes `light` domain discovery; locks, sensors, switches, and climate require extending `home/models.py` and `lighting.py`.
6. **Archived Upstream Dependency**: `bropat/eufy-security-ws` was archived Sep 12, 2026 (successor `mega-yfue/eufy-sdk`), though v1.9.9 remains functional for C220/T8506.

---

## 6. Prioritized Next 10 Development Tasks

1. **Complete Critical Build 84 On-Device Smoke Testing on ATLAS & SOVEREIGN** (verify HOME redesign, compact camera switch, fullscreen music/Loveline artwork, TV shuffle, native YouTube, Bluetooth selector, and sustained music playback).
2. **Deploy & Verify NEXUS 3.0: APEX (`./tools/build-and-push --deploy-only`)** — Implemented in `~/Astra` (`astra_core/nexus_web/`, `nexus.py`, `nexus_admin.py`, `api.py`); run `pytest` and deploy to `ASTRA-CORE`, then verify fullscreen Chromium kiosk on `ASTRA-2`.
3. **Verify Multi-Day Core Storage Stability & Run `prune-releases.sh --preview`** on `ASTRA-CORE`.
4. **Perform Controlled DR Restore Test** using `astra-20261202T014338Z.tar.gz.age` in an isolated environment.
5. **Unblock & Deploy Eufy C220 Integration on `FILES`** (obtain NAS SSH user + Eufy guest Admin account, deploy `eufy-security-ws:1.9.9` + `fuatakgun/eufy_security`, verify lock/battery state).
6. **Extend `astra_core/home/` for `lock` & `sensor` Entities** (expose Eufy C220 status/battery to ASTRA HOME; gate any future voice unlock behind explicit confirmation).
7. **Clean Up Legacy `YouTubeBrowser.java` / `openYouTube`** once native in-app YouTube playback is verified on both tablets.
8. **Separate Tapo Camera Account Permissions** for bedroom monitoring privacy.
9. **Evaluate Whole-House Network Audio** (Google Nest Audio / Music Assistant grouping and TTS ducking).
10. **Scope ASTRA Channels Phase A** (authorized Reddit video feasibility & cache bounds).

---

## 7. Dependencies Between Major Tasks

- **Task 1 (Build/Deploy) → Tasks 2, 3, 8**: On-device verification of music tickets, fullscreen artwork, TV shuffle, and YouTube cleanup all depend on deploying Core + APK build 84.
- **Task 5 (Eufy C220 in HA) → Task 6 (ASTRA `lock`/`sensor` support)**: ASTRA cannot discover or display lock entities until Home Assistant exposes them.
- **Task 4 (Core storage verification) → Task 7 (NEXUS storage trends)**: Historical disk trend UI depends on verified retention/sampling behavior.
- **Task 9 (Tapo account separation) → Expanded ASTRA Security**: Camera privacy should be settled before adding multi-camera security grids or NVR recording.

---

## 8. Handoff Summary for ChatGPT & Codex

`~/Astra` is now a clean, initialized Git repository (`main` branch, secrets/APKs/builds excluded via `.gitignore`, personal paths scrubbed). The repo is at **v0.8.5 (Android build 84)** and includes implemented fixes for music streaming ticket exhaustion, fullscreen music/Loveline artwork, TV show episode shuffle, native YouTube integration, HOME screen redesign, top-bar Bluetooth output selection, and compact baby-monitor controls. **Immediate priority** is running `./tools/build-and-push`, installing build 84 on ATLAS and SOVEREIGN, running `pytest` on `tests/test_music.py`, verifying Core disk pruning, and providing NAS SSH + Eufy guest credentials to finish the C220 lock integration.

### ASTRA MOBILE SENTINEL

Phase 1 gates mobile SENTINEL on physical iPhone acceptance of fitted, stable camera video with live audio. Phase 2 will reuse buffered CORE sound events with independent device cursors, explicit audio activation, foreground expanded takeover, and clear loss-of-monitoring states. Push fallback requires explicit per-device subscription authorization and privacy-safe payloads.

Future operating profiles:

- **NURSERY** — Dedicated baby monitoring with a selected camera and explicit armed state.
- **SURVEILLANCE** — Multiple selected cameras, configurable sound and motion detection, and independent per-camera health.
- **GUARDIAN** — Verified whole-house security events with separately authorized, controlled household responses. Whole-house automation is outside the current milestone.

### ASTRA MOBILE Upcoming Milestones (Documented Only — Not Yet Implemented)

- **DOWNLOADS (`DEPLOYED / IMPLEMENTED`):** Mobile `DOWNLOADS` screen implemented in `deployment/mobile/web/` and scoped encrypted `mobile_terminal` / `terminal_api` endpoints reusing `astra_core/downloads.py` (qBittorrent queue/VPN/progress/pause/resume/stop/recheck, Radarr & Sonarr options/lookup/library status/add with explicit confirmation).
- **VOICE (`PLANNED`):** Foreground Safari microphone capture, STT transcription, and TTS spoken reply playback.
- **MUSIC (`PLANNED`):** Music Assistant, YouTube Music, Loveline playback, artwork, and audio output selection.
- **GLOBAL SENTINEL (`PLANNED`):** Multi-camera monitoring profiles (`NURSERY`, `SURVEILLANCE`, `GUARDIAN`), motion/person detection modes, and cross-room alert orchestration.
- **PROJECT STARK / ASTRA LINK (`PLANNED`):** Future companion link, remote orchestration, and cross-device continuity integration.

### Clock and Settings expansion — build 98

Native Clock/timers/alarms/stopwatch, optional COMMAND widget, categorized persistent Settings and NEXUS Clock administration implemented. Targeted automated verification passed; build 98 and matching Core deployed, both terminal heartbeats verified. ATLAS native timer/alarm/stopwatch checks passed. Physical background/sleep alert acceptance remains pending; see `docs/clock-requirements.md`. ECHO → RELAY → CORTEX order and existing physical acceptance backlog are unchanged.
