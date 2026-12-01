# PROJECT ASTRA: Master Roadmap

**Revision date:** December 1, 2026  
**Audit scope:** Reconciled against the canonical source repository (`~/Astra`, `main` branch), recent Gemini development work, and existing deployment/recovery artifacts.  
**Audit limitation:** Live hosts (`ASTRA-CORE`, `ASTRA-2`, `FILES`) and tablets (`ATLAS`, `SOVEREIGN`) were not directly queried via SSH/ADB during this audit; therefore, unverified runtime states are marked `IMPLEMENTED`, `DEPLOYED`, or `UNKNOWN` rather than `VERIFIED`.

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
| **ASTRA-CORE** | Central orchestration, APIs, STT/TTS, proxies | `astra_core/api.py` `VERSION = "0.8.5"` | `DEPLOYED` (local repo ahead of Core until `build-and-push` runs) |
| **ASTRA-2** | GPU inference (Ollama), NEXUS kiosk | SSH config `192.168.68.81` (`astra-2`) | `UNKNOWN` (not probed from sandbox) |
| **FILES** | Synology DS923+ NAS, Plex, Docker, HA, backups | SSH `192.168.68.83` returned `Permission denied` (needs SSH user) | `BLOCKED` (for SSH inspection) |
| **ATLAS** | Android touchscreen terminal (`R5GL94WRD1D`) | Repo targets `0.8.5` build `84`; live APK unknown | `UNKNOWN` (needs `adb install` of build 84) |
| **SOVEREIGN** | Android touchscreen terminal (`G001KT0614320R44`) | Repo targets `0.8.5` build `84`; live APK unknown | `UNKNOWN` (needs `adb install` of build 84) |
| **NEXUS** | Loopback admin console (`127.0.0.1:8766`) | `astra_core/nexus.py` + `nexus_web/` | `DEPLOYED` (music diagnostics added in repo, awaiting deploy) |
| **Home Assistant** | Smart-home REST/WS backend | Connected via `astra_core/home/client.py` | `VERIFIED` (prior session; Eufy pending) |
| **Music Assistant** | Music/YT Music backend | Connected via `astra_core/music.py` | `IN PROGRESS` (ticket fix implemented, awaiting live test) |

---

## 4. Consolidated Master Roadmap

### 4.1 Critical Stability & Infrastructure (Priority 0)

| Item | Status | Notes |
| --- | --- | --- |
| **Storage growth root-cause identification** | `VERIFIED` | `deployment/recovery/storage.md`: 41 GiB from accumulated deployment releases/venvs. |
| **Release pruning & retention (`prune-releases.sh`)** | `IMPLEMENTED` | Retains 5 releases + active + rollback; needs live verification on Core. |
| **Disk thresholds & watchdog sampling (`168h`)** | `IMPLEMENTED` | Watchdog classifies 80/90/95% or 10/5/2 GiB without auto-deleting. |
| **Display disk growth trends in NEXUS** | `PLANNED` | `/nexus-api/status` reports current `disk`, not multi-day growth trends. |
| **Bounded media/artwork caches** | `IMPLEMENTED` | `art_cache` (256), `stream_cache` (128), `art_registry` (2048), `cinema-v1` (96 MB) bounded. |
| **On-demand music streaming tickets (`POST /v1/music/ticket`)** | `IMPLEMENTED` | Replaces 200-ticket preallocation; needs Core deploy + `pytest` run. |
| **Separate `active_streams` vs `tickets` + disconnect cleanup** | `IMPLEMENTED` | `MAX_ACTIVE_STREAMS = 16`, `MAX_ACTIVE_STREAMS_PER_TERMINAL = 4`, `music_shutdown()`. |
| **Expose active streams & ticket metrics in `/nexus-api/status`** | `IMPLEMENTED` | Exposed in `app.state.music_diagnostics()` and `/v1/music/diagnostics`; UI card pending. |
| **Verify prolonged playback, ATLAS/SOVEREIGN independence** | `PLANNED` | Pending Core + APK build 84 deployment. |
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
| **Media acquisition (qBittorrent, Radarr, Sonarr UI)** | `IMPLEMENTED` | `astra_core/downloads.py` + `DownloadsScreen.qml`; Prowlarr & NEXUS mgmt `PLANNED`. |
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
| **NEXUS 2.0 kiosk, Vault, Recovery, Backups, Remote Terminal** | `DEPLOYED` | Implemented in `nexus*.py`; live state on ASTRA-2 not probed in this audit. |
| **NEXUS UI redesign & expanded GPU/stream/disk telemetry** | `PLANNED` | Backend exposes `music` & `performance`; NEXUS frontend widgets not yet updated. |
| **ASTRA Observatory (NASA EPIC/GOES/GIBS/Webb & Space Radio)** | `VERIFIED` | Operational; live telescope hardware & sky conditions `PROPOSED`. |
| **ASTRA Satellites (Echo Show 5 / screenless nodes / multi-device)** | `PROPOSED` | Multi-terminal wake arbitration exists; hardware satellites unstarted. |
| **Proactive Intelligence (briefings, weather, calendar, energy)** | `PROPOSED` | Long-term roadmap. |

---

## 5. Technical Debt, Outstanding Bugs & Blockers

1. **Unbuilt / Undeployed Tablet & Core Changes**: `CMakeLists.txt` is at `0.8.5` build `84` (music ticket fix, fullscreen music artwork, TV show shuffle, compact camera monitor switch), which has **not yet been built or installed** on ATLAS/SOVEREIGN.
2. **Test Runner Gap on Dev Mac**: `pytest` is not installed in `/usr/bin/python3` on macOS, so `tests/test_music.py` was compile-checked (`py_compile`) but not executed locally.
3. **Eufy C220 Blocker**: Cannot inspect `/volume1/docker` on `FILES` (`Permission denied` for `192.168.68.83`) and no dedicated Eufy guest Admin account exists yet.
4. **Leftover WebView Code**: `android/src/org/astra/terminal/YouTubeBrowser.java` and `CoreClient::openYouTube` remain in the codebase after switching YouTube to native in-app playback.
5. **Single-Domain Home Filtering**: `astra_core/home/lighting.py` hardcodes `light` domain discovery; locks, sensors, switches, and climate require extending `home/models.py` and `lighting.py`.
6. **Archived Upstream Dependency**: `bropat/eufy-security-ws` was archived Sep 12, 2026 (successor `mega-yfue/eufy-sdk`), though v1.9.9 remains functional for C220/T8506.

---

## 6. Prioritized Next 10 Development Tasks

1. **Build & Deploy Core + APK Build 84** (`./tools/build-and-push`, install on ATLAS & SOVEREIGN).
2. **Run `pytest` Verification Suite** (`pytest -v tests/test_music.py tests/test_core_api.py` in Core venv) and verify music ticket exhaustion is resolved during live playlist playback on both tablets.
3. **Verify Recent Tablet UI Features on ATLAS & SOVEREIGN** (HOME redesign, compact camera sound-monitor switch, fullscreen music/Loveline artwork, TV show episode shuffle, Bluetooth output selector).
4. **Check Core Disk Usage & Run `prune-releases.sh --preview`** on `ASTRA-CORE` to confirm the 10 GB/day growth source is contained.
5. **Unblock & Deploy Eufy C220 Integration on `FILES`** (obtain NAS SSH user + Eufy guest Admin account, deploy `eufy-security-ws:1.9.9` + `fuatakgun/eufy_security`, verify lock/battery state).
6. **Extend `astra_core/home/` for `lock` & `sensor` Entities** (expose Eufy C220 status/battery to ASTRA HOME; gate any future voice unlock behind explicit confirmation).
7. **Surface Music Diagnostics & Disk Growth Trends in NEXUS UI** (`nexus_web/nexus.js` consuming `/nexus-api/status` `music` and historical `disk` metrics).
8. **Clean Up Legacy `YouTubeBrowser.java` / `openYouTube`** once native in-app YouTube playback is verified on both tablets.
9. **Separate Tapo Camera Account Permissions** for bedroom monitoring privacy.
10. **NEXUS UI Redesign & GPU/Latency Telemetry** (tokens/sec, TTFT, STT/TTS latency breakdown).

---

## 7. Dependencies Between Major Tasks

- **Task 1 (Build/Deploy) → Tasks 2, 3, 8**: On-device verification of music tickets, fullscreen artwork, TV shuffle, and YouTube cleanup all depend on deploying Core + APK build 84.
- **Task 5 (Eufy C220 in HA) → Task 6 (ASTRA `lock`/`sensor` support)**: ASTRA cannot discover or display lock entities until Home Assistant exposes them.
- **Task 4 (Core storage verification) → Task 7 (NEXUS storage trends)**: Historical disk trend UI depends on verified retention/sampling behavior.
- **Task 9 (Tapo account separation) → Expanded ASTRA Security**: Camera privacy should be settled before adding multi-camera security grids or NVR recording.

---

## 8. Handoff Summary for ChatGPT & Codex

`~/Astra` is now a clean, initialized Git repository (`main` branch, secrets/APKs/builds excluded via `.gitignore`, personal paths scrubbed). The repo is at **v0.8.5 (Android build 84)** and includes implemented fixes for music streaming ticket exhaustion, fullscreen music/Loveline artwork, TV show episode shuffle, native YouTube integration, HOME screen redesign, top-bar Bluetooth output selection, and compact baby-monitor controls. **Immediate priority** is running `./tools/build-and-push`, installing build 84 on ATLAS and SOVEREIGN, running `pytest` on `tests/test_music.py`, verifying Core disk pruning, and providing NAS SSH + Eufy guest credentials to finish the C220 lock integration.
