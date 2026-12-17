# PROJECT ASTRA: Master Roadmap

## Production rollout — December 17, 2026

- **iPad Explore gateway fix deployed on FILES.** The private gateway now allows GET and POST for `/kids-api/explore`. The container reached all 14 categories and 224 entries. Unauthenticated access remained blocked. Physical iPad testing is pending.

- **Build 146 published, tablet installation pending.** Core release `20261217T142332Z-qTF8cu` passed the maintenance gate and readiness checks. The approved APK passed SHA-256 verification and matches the local combined build. ATLAS and SOVEREIGN were last verified on 145. Neither tablet has been staged for 146 from this session.
- **Explore and speech.** Kids Web and JUNIOR deployed. Production returned 14 categories and 224 discoveries. Guide script and sampled artwork returned HTTP 200. Native Explore and the client speech changes await OTA. Long narration passed local checks. Live audio, voice and physical tablet interaction remain unverified.
- **Channels.** Core and NEXUS deployed. Unauthenticated guide and management requests returned HTTP 401. Entertainment guide, live Plex tuning, cross-terminal timing and voice verification await tablet updates.

## Production rollout — December 16, 2026

- **PROJECT FORGE and Retro Arcade — live on Core, NEXUS and ASTRA-KIDS web** in release `20261217T003910Z-P1tO4j`. NEXUS → FORGE · Kids Library manages games, media, artwork, availability, saves, achievements, scores and terminal playtime. Production readiness, 17 catalog entries and eight file checksums passed.
- **Retro Arcade touchscreen controls — web live, OTA 145 verified** in release `20261217T005019Z-5HlKe5`. The APK and both live controller scripts passed checksum verification. All eight games passed simulated landscape multitouch tests on Qt and web. NEXUS verified fresh heartbeats and build 145 on ATLAS at 00:52:46 UTC and SOVEREIGN at 00:55:58 UTC on December 17. Physical playtesting remains pending.
- **Earlier rollout — Jensen’s World deployed** with Core release `20261216T182555Z-fbathQ`. Core readiness passed. The live launcher referenced the game and all 18 launcher, script and audio file checksums matched.
- **Android OTA build 143 published** with a verified APK checksum. NEXUS reported build 138 on both tablets before rollout. ATLAS reported build 143 with a fresh heartbeat at 20:04 UTC after a diagnostics refresh. The original OTA job had expired before verification. SOVEREIGN subsequently reported build 143 with a fresh heartbeat. Game launch, landscape multitouch and progress reload await on-device confirmation on both tablets.
- **Local verification** covered nine levels and all nine golden bones. A 1024 × 576 native Qt test confirmed simultaneous movement and jumping and restored a level unlock, gem score and bone after reopening with disposable storage. Build 144 adds child-scoped synchronization of level records to local saves.
- Bugatti Rainbow and Cardboard Crusher passed the local arcade test. On-device gameplay, audio and RESONANCE room playback remain unverified.

## Approved development sequence — December 8, 2026

1. **PROJECT ECHO — in progress:** continuous follow-up voice interaction, cancellation/barge-in with hardware echo-cancellation gating, sentence speech streaming, contextual references and NEXUS settings/diagnostics. Preserve Bella, personality, privacy/routing, asynchronous memory, SENTINEL and user volume. OTA-only Android rollout; physical acoustic and install acceptance required. Deployment hardening is the current prerequisite: authenticated Core release distribution, NEXUS Deployment Center, staged wireless/Android installer updates, retained build 93 and post-install health verification. ATLAS and SOVEREIGN follow-up/context tests passed physically; adult history persistence repaired. Hands-free barge-in/AEC hardware acceptance remains separate from the approved push-to-talk RELAY intercom.
2. **PROJECT RELAY — in progress:** consent-based conversation/display/playback handoff, two-way push-to-talk intercom (administrator selected), announcements, shared timers/availability and NEXUS permissions/quiet hours/diagnostics. Reuse wake arbitration; preserve SENTINEL and volume. Build 96 deployed OTA and verified by fresh heartbeat/build reports on both terminals. Two-way intercom audio passed on build 95; build 96 repairs refresh/release handling and improves guidance. Family-profile conversation handoff passed physically (COMET); structured agenda handoff passed physically in both directions. Playback, announcements, shared-timer display, wake arbitration and build-96 microphone-release hardware checks remain in progress.
3. **PROJECT CORTEX — deployed; physical acceptance pending:** reviewed multi-action plans, verified-result conditions/dependencies, per-step confirmation, cancellation, profile-scoped routines and native/NEXUS administration. Existing APK 97 and frozen matching Core bundle deployed without rebuilding. ATLAS installed through paired wireless ADB; SOVEREIGN through authenticated Core OTA and normal Android approval. Both have verified build 97, fresh heartbeat/Core connectivity and retained settings; temporary sudo revoked. Outstanding CORTEX and RELAY physical tests remain in `docs/cortex-requirements.md`. PROJECT CORTEX is distinct from the ASTRA-2/CORTEX host alias.


**Revision date:** December 15, 2026 (22:22 CST)
**Audit scope:** Reconciled against current repository implementation (`CMakeLists.txt` `v0.9.38` / `ASTRA_BUILD_CODE 144`), `DEPLOYMENT_STATUS.md`, `docs/impulse-results.md` (Android build `138` baseline), `docs/impulse-phase4.md` (Core `20261210T204012Z-RilcDM`), `docs/horizon-design-specification.md`, `docs/nexus-master-specification.md`, `ASTRA_MOBILE_ARCHITECTURE.md`, `deployment/mobile/web/app.js` (`2100 · Parity v7`), `astra_core/kids_web/`, `astra_core/nexus_web/`, and `tests/`.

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

- **`VERIFIED (PHYSICALLY)`**: Implemented, tested, deployed, and physically confirmed working on target hardware/environment.
- **`DEPLOYED`**: Implemented and deployed (with automated tests where noted), awaiting full physical or end-to-end verification.
- **`IMPLEMENTED (TESTED)`**: Code exists in the canonical repository and passes automated tests, not yet deployed/verified on target devices.
- **`IMPLEMENTED (UNVERIFIED)`**: Code exists in the canonical repository, not yet covered by automated tests, deployed, or physically verified.
- **`IN PROGRESS`**: Partially implemented in code or active investigation/verification.
- **`PLANNED`**: Approved future work not yet started.
- **`BLOCKED`**: Cannot proceed due to an external dependency, missing credentials, or technical limitation.
- **`PROPOSED`**: Idea/scope not yet formally approved for implementation.
- **`SUPERSEDED`**: Replaced by a different implementation or architectural decision.
- **`UNKNOWN`**: Insufficient evidence in the repository to determine live runtime status.

---

## 1. Summary of Recent Changes Missing from Earlier Roadmaps

1. **HORIZON 2051 Terminal Shell & Components (`components/HorizonDock.qml`, `ActivityStrip.qml`, `ApplicationsHub.qml`, `AstraOrb.qml`, `AmbientClock.qml`, `CMakeLists.txt` `v0.9.38` build `143`)**:
   - Implemented 5-destination fixed bottom dock (`Home`, `Environment`, `ASTRA`, `Entertainment`, `Applications`), persistent top `ActivityStrip`, unified `ApplicationsHub` launcher, 6-state `AstraOrb`, and full-screen `AmbientClock`.
2. **ASTRA-KIDS / JUNIOR (`screens/Kids*.qml`, `astra_core/junior*.py`, `astra_core/kids_web/`, `kids_web_routes.py`, `deployment/mobile/kids_gateway.py`)**:
   - Implemented native QML Kids mode (`KidsModeShell` + 12 Kids screens including `KidsHypercar3DStudio`, `KidsExtremeBuildStudio`, `KidsMonsterStuntGame`, `KidsChallengesScreen`) and standalone Kids Web PWA with parent-child voice messaging (`KidsMessagePopup.qml`).
3. **IMPULSE Voice Latency & Cinema Routing (`docs/impulse-results.md`, `docs/impulse-phase4.md`, `astra_core/cinema_discovery.py`)**:
   - Deterministic literal Plex search and objective filter routing deployed on Core (`20261210T204012Z-RilcDM`, 43/43 tests passed); adaptive voice endpointing/telemetry (`build 99` withdrawn, baseline restored on `build 138`).
4. **RESONANCE through Phase 6**
   - Android terminals advertise their assigned rooms on authenticated heartbeats. Core routes announcements and Music Assistant playback to explicit rooms. NEXUS RELAY administration now offers per-terminal music ducking for room announcements.
5. **NEXUS 3.0: APEX Expansion (`astra_core/nexus_web/`, `nexus-terminal/`)**:
   - Expanded to 32 registered views (`command-center`, `home-command`, `ha-entities`, `plex-monitor`, `media-hub`, `security-sentinel`, `astra-hub`, `junior-hub`, `junior-challenges`, `incidents`, `ops-automation`, `ioc-hub`, `knowledge-center`, `infra-ops`, `updates-center`, `reliability`, etc.).
6. **ASTRA MOBILE / VANGUARD PWA (`deployment/mobile/web/app.js`, `2100 · Parity v7`)**:
   - Implemented Home, Environment (rooms/lights/cameras), ASTRA text command, Entertainment (Plex Cinema, Loveline, NASA Space Radio, Transfers), Clock Studio + Ambient Art Clock, RELAY Push-to-Talk Intercom + Jensen Voice Messaging, Apps launcher, and 11-category Settings.
7. **Music Streaming Ticket Lifecycle, Loveline, Native YouTube, TV Shuffle & Eufy C220 Research**:
   - Retained from Dec 2 baseline; Eufy C220 (`T8506`) remains `BLOCKED` on Synology NAS (`FILES`) SSH user and dedicated Eufy guest Admin account.

---

## 2. Corrections to Historical Roadmap Statements

| Item | Earlier Roadmap Statement | Actual State in Canonical Repo (Dec 15, 2026) |
| --- | --- | --- |
| **ASTRA Terminal Version** | `0.8.5, build 84` | Repo `CMakeLists.txt` is **`0.9.38`, `ASTRA_BUILD_CODE 144`**; last documented IMPULSE baseline for ATLAS & SOVEREIGN was **build `138`** (`docs/impulse-results.md`). |
| **NEXUS 3.0: APEX** | Listed as `IMPLEMENTED` / pending deploy | **32 views** implemented in `astra_core/nexus_web/` (`DEPLOYED` on Core, including `security-sentinel` Phase G and `incidents` Task 11/12). |
| **ASTRA-KIDS / JUNIOR** | Not tracked in `MASTER_ROADMAP.md` | **Implemented & tested** in QML (`12` screens), Core (`junior*.py`), Kids Web PWA (`astra_core/kids_web/`), and NEXUS (`junior-hub`, `junior-challenges`). |
| **ASTRA MOBILE** | Listed only M1–M5 + `DOWNLOADS` | `deployment/mobile/web/app.js` (`2100 · Parity v7`) also implements **Clock Studio**, **Ambient Art**, **Plex Cinema**, **Loveline/Space Radio**, **RELAY PTT Intercom**, **Jensen Voice Messaging**, and **11-category Settings**. `VOICE` (Safari mic STT/TTS), full `MUSIC` (Music Assistant/YT Music), `GLOBAL SENTINEL`, and dedicated NEXUS `Status`/`Alerts` views remain unimplemented. |
| **RESONANCE** | Unstarted | **`IMPLEMENTED (TESTED)`** through Phase 6 in the workspace. Live tablet and speaker verification remains pending. Dedicated Nest Audio support and far-field hardware acceptance remain **`PLANNED`**. |

---

## 3. Current Infrastructure & Versions

| System | Responsibility | Version / Evidence | Status |
| --- | --- | --- | --- |
| **ASTRA-CORE** | Central orchestration, APIs, STT/TTS, proxies | Release `20261210T204012Z-RilcDM` (IMPULSE Phase 4 + HORIZON/JUNIOR checkpoint); `deploy.sh` & backups active | `DEPLOYED` |
| **ASTRA-2** | GPU inference (`qwen3:4b-instruct-2507-q4_K_M`), NEXUS kiosk | `keep_alive=-1m` GPU-resident verified Dec 10; NEXUS kiosk & watchdog active | `DEPLOYED` |
| **FILES** | Synology DS923+ NAS, Plex, Docker, HA, backups, Mobile PWA | Nightly encrypted backups & Mobile M1–M3 + Terminal Expansion staged/live; SSH `Permission denied` for Eufy | `VERIFIED (PHYSICALLY)` (backups/M1-M2) / `BLOCKED` (Eufy SSH) |
| **ATLAS** | Android touchscreen terminal (`R5GL94WRD1D`) | Build `145` verified by NEXUS diagnostics and heartbeat; Clock/RELAY/CORTEX/SENTINEL partial physical checks | `DEPLOYED` |
| **SOVEREIGN** | Android touchscreen terminal (`G001KT0614320R44`) | Build `145` verified by NEXUS diagnostics and heartbeat; SENTINEL build 93 & RELAY agenda checks passed | `DEPLOYED` |
| **NEXUS** | Loopback admin console (`127.0.0.1:8766`) | **3.0 APEX** (32 views) bundled in Core + `nexus-terminal/` | `DEPLOYED` |
| **Home Assistant** | Smart-home REST/WS backend | Connected via `astra_core/home/client.py` | `VERIFIED (PHYSICALLY)` (lighting/cameras; Eufy pending) |
| **Music Assistant** | Music/YT Music backend | `tests/test_music.py` passing | `DEPLOYED` (sustained tablet playback pending) |

---

## 4. Consolidated Master Roadmap

### 4.1 Critical Stability & Infrastructure (Priority 0)

| Item | Status | Notes |
| --- | --- | --- |
| **Storage growth root-cause identification** | `VERIFIED (PHYSICALLY)` | `deployment/recovery/storage.md`: 41 GiB from accumulated deployment releases/venvs. |
| **Release pruning & retention (`deploy.sh` / `prune-releases.sh`)** | `DEPLOYED` | `deploy.sh` active; standalone `prune-releases.sh --preview` & multi-day trend pending. |
| **Disk thresholds & watchdog sampling (`168h`)** | `VERIFIED (PHYSICALLY)` | Core watchdog and ASTRA-2 recovery snapshot services completed cleanly. |
| **Display disk growth trends in NEXUS** | `IMPLEMENTED (TESTED)` | Implemented in NEXUS 3.0 Backup/Storage & Overview trend views; full Storage Growth Intelligence (Phase H) `PLANNED`. |
| **Bounded media/artwork caches** | `DEPLOYED` | `art_cache` (256), `stream_cache` (128), `art_registry` (2048), `cinema-v1` (96 MB) bounded. |
| **On-demand music streaming tickets (`POST /v1/music/ticket`)** | `DEPLOYED` | `tests/test_music.py` passing; sustained live tablet verification pending. |
| **Separate `active_streams` vs `tickets` + disconnect cleanup** | `DEPLOYED` | Verified in `pytest`; sustained live tablet verification pending. |
| **Infrastructure failure classification & Incident Center (Tasks 7–12)** | `DEPLOYED` | `astra_core/incidents.py`, `infrastructure.py`, `nexus_admin_views.js` live on Core. |
| **Dependency-aware recovery & Prowlarr auto-recovery (Tasks 9, 13–14)** | `DEPLOYED` | 35+ tests passed; live watchdog-triggered recovery & DR restore test (`Task 14`) pending. |

### 4.2 Intelligence, Voice & Automation (Priority 1)

| Item | Status | Notes |
| --- | --- | --- |
| **Distributed inference (ASTRA-2 GPU + Core CPU fallback)** | `VERIFIED (PHYSICALLY)` | Ollama `Qwen3 4B` (`keep_alive=-1m`) + automatic fallback operational. |
| **Bella TTS voice & Kokoro/Piper engines** | `VERIFIED (PHYSICALLY)` | Supported in `engines.py` and `voice_worker.py`. |
| **Personality Lab & revision history in NEXUS** | `VERIFIED (PHYSICALLY)` | Implemented in `nexus_admin.py` and `prompts/`. |
| **PROJECT ECHO (follow-up, adult history, sentence streaming)** | `IN PROGRESS` | Follow-up/context passed physically on ATLAS & SOVEREIGN; adult history repaired; hands-free barge-in/AEC hardware acceptance pending. |
| **PROJECT RELAY (intercom, handoffs, announcements, shared timers)** | `IN PROGRESS` | Build 96 deployed OTA; intercom audio (b95) & conversation/agenda handoffs passed physically; playback, announcements, shared-timer display, wake arbitration & b96 mic-release checks pending. |
| **PROJECT CORTEX (multi-action plans & routines)** | `DEPLOYED` | Build 97 deployed; 85 automated tests passed; physical plan review/execution/preemption acceptance pending (`docs/cortex-requirements.md`). |
| **IMPULSE Phase 4 (deterministic Plex search & filter routing)** | `DEPLOYED` | Deployed on `20261210T204012Z-RilcDM`, 43 tests passed, 6 live metadata checks passed; physical playback/interruption acceptance open. |
| **Persistent SQLite memory & NEXUS Knowledge Library** | `DEPLOYED` | `memory.py`, `memory_ext.py`, `nexus_knowledge.js`. |
| **Interactive actions (Notes, Lists, Weather, Vault)** | `PLANNED` | Timers & lighting tools implemented; Notes, Lists, Weather, and Vault actions remain `PLANNED`. |

### 4.3 ASTRA Terminal UI & HORIZON (Priority 1)

| Item | Status | Notes |
| --- | --- | --- |
| **HORIZON Shell (`HorizonDock`, `ActivityStrip`, `ApplicationsHub`, `AstraOrb`, `AmbientClock`)** | `IMPLEMENTED (UNVERIFIED)` | Compiled in `CMakeLists.txt` (`v0.9.38` build 144); historical IMPULSE baseline was build 138; full HORIZON OTA & physical acceptance pending. |
| **Clock Studio & Categorized Settings (build 98)** | `DEPLOYED` | 67 backend + Clock/UI tests passed; ATLAS native Clock/timer/stopwatch checks passed; physical sleep/snooze/notification acceptance pending (`docs/clock-requirements.md`). |
| **HOME / Lighting screen redesign (`LightingScreen.qml`)** | `DEPLOYED` | House Summary, Quick Actions, uniform zone cards, alerts/infra sidebar. |
| **Top bar cleanup & Bluetooth/audio output selector (`ConsoleHeader.qml`)** | `DEPLOYED` | Needs sustained on-device verification across audio outputs. |
| **Fullscreen music & Loveline artwork (`MediaSurface.qml`)** | `DEPLOYED` | Album art + metadata + `SignalSpectrum` implemented. |
| **Recipes (Standalone App)** | `IN PROGRESS` | `RecipeViewer.qml` exists as contextual/voice overlay; standalone `recipes` route in `NavigationState.qml` & tile in `ApplicationsHub.qml` `PLANNED` (`docs/horizon-design-specification.md` §1). |
| **Updates App (`Applications → Updates`)** | `PLANNED` | Missing from `NavigationState.qml` and `ApplicationsHub.qml` (exists in NEXUS `updates-center`). |
| **Device-specific home screens & non-Fire / portrait Android support** | `PLANNED` | Currently tuned for 16:10 landscape tablets (`ATLAS` / `SOVEREIGN`). |

### 4.4 Home Automation (Priority 1)

| Item | Status | Notes |
| --- | --- | --- |
| **Home Assistant REST/WS lighting discovery & control** | `VERIFIED (PHYSICALLY)` | Allowlist/denylist, areas, colors, Kelvin, confirmation loop operational. |
| **Eufy Smart Lock C220 (`T8506`) compatibility research** | `VERIFIED (PHYSICALLY)` | `eufy-security-ws:1.9.9` + `fuatakgun/eufy_security` confirmed; `eufy-mega-security` read-only. |
| **Eufy C220 deployment on FILES + HA discovery** | `BLOCKED` | Blocked on Synology NAS (`FILES`) SSH credentials and dedicated Eufy guest Admin account. |
| **Expose HA `lock`, `sensor`, `switch`, `climate` & scenes to ASTRA** | `PLANNED` | `astra_core/home/lighting.py` currently filters to `light` (+ `allow_scenes`). |

### 4.5 Entertainment, Cinema, RESONANCE & SPECTRA (Priority 2)

| Item | Status | Notes |
| --- | --- | --- |
| **Plex library discovery, search, Continue Watching, playback** | `VERIFIED (PHYSICALLY)` | Operational; `test_plex.py` & `test_cinema_routing.py` cover discovery/playback/context. |
| **TV Show Episode Shuffle & Native In-App YouTube** | `DEPLOYED` | `/v1/media/plex/episodes/{id}`, `youtube.py`, `CinemaScreen.qml`. |
| **Music Assistant, YouTube Music & Loveline rewind** | `IN PROGRESS` | Implemented & deployed; awaiting sustained live tablet playback verification. |
| **Media acquisition (`DownloadsScreen.qml`, `MediaAutonomy`)** | `IMPLEMENTED (TESTED)` | `astra_core/downloads.py` + `media_autonomy.py` + `DownloadsScreen.qml` + mobile `DOWNLOADS`. |
| **RESONANCE — Room Audio Endpoint Registry (`audio_endpoints.py`)** | `IMPLEMENTED (TESTED)` | Volatile room advertisements, terminal/room selection, `/nexus-admin/audio/preview` (`tests/test_resonance.py` passing). |
| **RESONANCE — Android registration and multi-room delivery** | `IMPLEMENTED (TESTED)` | Authenticated room updates and reconnects, one announcement endpoint per room, and playback through matching Music Assistant groups. Independent players start without a synchronization guarantee. |
| **RESONANCE — Phase 5 TTS ducking** | `IMPLEMENTED (TESTED)` | Opt in per terminal under NEXUS → RELAY. Targeted announcements lower local media and matching active Music Assistant group members to about 25% of their prior levels. Completion, cancellation and failure release ducking while preserving user volume changes and SENTINEL priority. Targeted Qt and Core tests only. No deployment or hardware verification. |
| **RESONANCE — Phase 6 room microphones** | `IMPLEMENTED (TESTED)` | Authenticated Android heartbeats report room microphone availability and active-session AEC. Metadata expires after 45 seconds. NEXUS → RELAY shows status. Existing hands-free controls remain authoritative. The strongest eligible wake detection selects the room, then priority applies within 3 dB for one group lease. RELAY and SENTINEL take precedence. Targeted Core and Qt tests passed locally. No deployment or hardware verification. |
| **RESONANCE — Nest Audio and far-field acceptance** | `PLANNED` | Dedicated Nest Audio integration and physical room microphone, AEC and arbitration checks. |
| **SPECTRA — Dynamic Ambient Mood Sync** | `PLANNED` | Coordinating Home Assistant / Govee lighting palettes with Ambient Art Clock and Cinema dimming (`docs/horizon-design-specification.md` §4.5). |
| **ASTRA CHANNELS (Reddit/NASA/Plex continuous TV)** | `PROPOSED` | Phases A–D unstarted. |

### 4.6 ASTRA Security & Cameras (Priority 2–3)

| Item | Status | Notes |
| --- | --- | --- |
| **Tapo / HA live camera feeds & snapshot caching** | `VERIFIED (PHYSICALLY)` | `cameras.py` + `LiveCameraView.qml`. |
| **SENTINEL P0 sound-triggered takeover & preserve-volume (build 93)** | `VERIFIED (PHYSICALLY)` | All 26 hardware volume checks passed across ATLAS & SOVEREIGN; tap-to-dismiss & compact `Switch` active. |
| **Camera account privacy separation (Tapo guest share)** | `PLANNED` | Household account configuration change pending. |
| **Frigate / go2rtc, Amcrest/Reolink, NVR recording, security modes** | `PROPOSED` | Architectural expansion unstarted. |

### 4.7 NEXUS 3.0 APEX, Observatory, Satellites & Proactive Intelligence (Priority 2–4)

| Item | Status | Notes |
| --- | --- | --- |
| **NEXUS 3.0: APEX Core Shell & 32 Views (`astra_core/nexus_web/`)** | `DEPLOYED` | Includes Command Center, Home Command, HA Entities, Plex Monitor, Media Hub, Security & SENTINEL (Phase G), ASTRA Hub, KIDS Hub/Challenges, Incidents, Recovery, Backup, Vault, Logs, Updates, and `nexus-terminal/`. |
| **NEXUS Phase E (Deep Consoles: Lidarr, Maintainerr, Gluetun, Music Assistant)** | `PLANNED` | Sonarr, Radarr, Prowlarr, qBittorrent, and Autonomy are live; deep consoles for remaining services queued. |
| **NEXUS Phase F (Signed Core → Terminal Remote Command Protocol)** | `PLANNED` | Hub UI is live; signed remote nav, screenshot, and APK push protocol queued. |
| **NEXUS Phase H (Docker Lifecycle, Synology DSM/SMART/RAID, Storage Intelligence, Network Command Center)** | `PLANNED` | Includes cross-host Docker actions, disk growth intelligence, and TP-Link Deco XE75 Pro mesh + TL-SG105E switches dashboard (`docs/backlog.md`). |
| **NEXUS Phase I & J (Allowlisted Config Editor, Backup Gap Closure, WCAG 2.2 AA Sign-off)** | `PLANNED` | `FILES` `*arr`/Mobile/Plex history backup gaps & accessibility sign-off queued. |
| **ASTRA Observatory (NASA EPIC/GOES/GIBS/Webb & Space Radio)** | `VERIFIED (PHYSICALLY)` | Operational; live telescope hardware & sky conditions `PROPOSED`. |
| **ASTRA Satellites (Echo Show 5 / screenless room nodes)** | `PROPOSED` | Multi-terminal wake arbitration exists; satellite hardware/software endpoints unstarted. |
| **Proactive Intelligence (briefings, weather, calendar, energy)** | `PROPOSED` | `nexus_briefing.py` implemented in manual-only mode (`proactive_enabled` off). |

### 4.8 ASTRA-KIDS / JUNIOR (Priority 1–2)

| Item | Status | Notes |
| --- | --- | --- |
| **Retro Arcade** | `WEB DEPLOYED / OTA VERIFIED` | Block Blitz, Frog Hop, Astro Blast, Neon Breaker, Maze Munch, Galaxy Defense, Turbo Sprint and Pinball Panic. Native simulated touch checks passed for all eight. Browser gamepad input and native keyboard/D-pad controls implemented. |
| **Jensen’s World** | `WEB DEPLOYED / OTA VERIFIED` | [Controls and saves](docs/jensens-world.md). Build 145 verified on both tablets. Gameplay checks pending on both devices. |
| **Native QML Kids Mode (`KidsModeShell` + 12 Kids screens)** | `IMPLEMENTED (TESTED)` | Includes Bedtime, Listen, Watch, Games, Monster Stunt Game, Create, Learn, Build, Hypercar 3D Studio, Extreme Build Studio, Discover, Challenges (`tests/test_junior*.py` passing). |
| **Kids Web PWA (`astra_core/kids_web/`, `kids_web_routes.py`, `kids_gateway.py`)** | `IMPLEMENTED (TESTED)` | `tests/test_kids_delivery.py` & `tests/test_kids_gateway.py` passing; physical iPad acceptance pending. |
| **Kids ↔ Parent Voice Messaging (`KidsMessagePopup.qml`, VANGUARD banner)** | `IMPLEMENTED (TESTED)` | Implemented across Core, QML, and Mobile PWA; end-to-end physical test pending. |

### 4.9 ASTRA MOBILE / VANGUARD PWA (Priority 2)

| Item | Status | Notes |
| --- | --- | --- |
| **M1–M3 (Tailscale Private HTTPS, Restricted Mobile API, Web Push Dispatcher)** | `DEPLOYED` | M1/M2 verified over iPhone cellular; M3 dispatcher healthy on `FILES`; physical iPhone push delivery pending M4/M5 activation. |
| **M4–M5 PWA Shell & Portrait `2100 · Parity v7` UI (`deployment/mobile/web/app.js`)** | `IMPLEMENTED (TESTED)` | Includes Home, Environment (rooms/lights/cameras), ASTRA text command, Entertainment (Plex Cinema, Loveline, Space Radio, `DOWNLOADS`), Clock Studio + Ambient Art, RELAY PTT Intercom, Jensen Voice Messaging, and 11-category Settings. |
| **Mobile `VOICE` (Safari Mic STT & TTS Playback)** | `PLANNED` | `renderAstra()` currently supports typed text only (`/mobile-api/terminal/command`); foreground Safari mic STT & TTS playback unstarted. |
| **Mobile `MUSIC` (Music Assistant, YT Music, Artwork, Output Selector)** | `PLANNED` | Currently limited to Loveline & NASA Space Radio; Music Assistant, YT Music, artwork, and output selection unstarted. |
| **Mobile `GLOBAL SENTINEL` (`NURSERY`, `SURVEILLANCE`, `GUARDIAN`, Motion/Person)** | `PLANNED` | Single-camera live stream + sound-triggered takeover implemented; multi-camera profiles & motion/person detection unstarted. |
| **Mobile NEXUS `Status` & `Alerts` Dedicated Views** | `IN PROGRESS` | `renderDock()` defines `Overview`, `Incidents`, `Status`, and `Alerts` tabs, but all currently route to `renderNexusHome()`. |
| **PROJECT STARK / ASTRA LINK** | `PLANNED` | Future companion link, remote orchestration, and cross-device continuity integration. |

---

## 5. Technical Debt, Outstanding Bugs & Blockers

1. **Physical Acceptance Backlog (ECHO, RELAY, CORTEX, Clock, IMPULSE, Mobile)**:
   - Automated backend/UI tests pass, but physical hardware checks remain open for: ECHO hands-free barge-in/AEC; RELAY playback handoff, announcements, shared-timer display, wake arbitration, and build-96 mic release; CORTEX plan execution/cancellation/preemption (`docs/cortex-requirements.md`); Clock sleep/snooze/notification delivery (`docs/clock-requirements.md`); IMPULSE physical speaker feedback/interruption (`docs/impulse-results.md`); and iPhone PWA install/push/HLS playback.
2. **Repo-to-Device Build Delta**: `CMakeLists.txt` is at `0.9.38` (`ASTRA_BUILD_CODE 144`), with device installation tracked above separately from OTA publication.
3. **Multi-Day Storage & DR Restore Verification**: Standalone `prune-releases.sh --preview`, multi-day disk growth stability, live watchdog fault-injection (`Task 14`), and isolated `.tar.gz.age` DR restore remain untested.
4. **Eufy C220 Blocker**: Cannot inspect `/volume1/docker` on `FILES` (`Permission denied` for `192.168.68.83`) and no dedicated Eufy guest Admin account exists yet (`bropat/eufy-security-ws` archived Sep 12, 2026; v1.9.9 viable).
5. **Single-Domain Home Filtering**: `astra_core/home/lighting.py` hardcodes `light` domain discovery; locks, sensors, switches, and climate require extending `home/models.py` and `lighting.py`.
6. **Leftover WebView Code**: `android/src/org/astra/terminal/YouTubeBrowser.java` and `CoreClient::openYouTube` remain in the codebase after switching YouTube to native in-app playback.

---

## 6. Prioritized Next Development & Verification Tasks

1. **Complete Physical Acceptance Backlog** across **ECHO** (AEC/barge-in), **RELAY** (playback/announcements/shared timers/mic release), **CORTEX** (plan execution/preemption), **Clock** (sleep/snooze/notifications), and **IMPULSE** (speaker feedback/interruption).
2. **Verify landscape gameplay and saved progress** on ATLAS and SOVEREIGN (build 145) and check Kids Web PWA (`kids_gateway.py`) on iPad.
3. **Verify Multi-Day Core Storage Stability, Run `prune-releases.sh --preview`, & Execute Controlled DR Restore Test**.
4. **Unblock & Deploy Eufy C220 Integration on `FILES`** and extend `astra_core/home/` for `lock`, `sensor`, `switch`, and `climate` entities.
5. **Complete ASTRA Terminal Missing Launchers**: Add standalone `Recipes` route/tile and `Applications → Updates` screen.
6. **Complete ASTRA MOBILE Missing Apps**: Implement Safari `VOICE` (STT/TTS), full `MUSIC` (Music Assistant/YT Music/output selector), `GLOBAL SENTINEL` profiles, and dedicated mobile NEXUS `Status`/`Alerts` views.
7. **Build NEXUS Phase E/F/H Consoles**: Deep Lidarr/Maintainerr/Gluetun/Music Assistant consoles, signed Core → Terminal remote command protocol, Docker lifecycle/Synology DSM/Storage Intelligence, and Network Command Center (Deco XE75 Pro + TL-SG105E).
8. **Advance RESONANCE & SPECTRA** — Verify group playback and ducking on physical devices, verify room wake selection and AEC on hardware, then add dedicated Nest Audio support. Coordinate lighting and Ambient Clock mood presets for SPECTRA.
9. **Clean Up Legacy `YouTubeBrowser.java` / `openYouTube`** and separate Tapo camera guest account permissions.
10. **Scope Future Platforms**: **ASTRA CHANNELS** (Phase A), **ASTRA Satellites**, **PROJECT STARK / ASTRA LINK**, and **Proactive Intelligence**.

---

## 7. Dependencies Between Major Tasks

- **Physical Acceptance (`ECHO` / `RELAY` / `CORTEX` / `Clock`) → `v0.9.38` (`build 143`) HORIZON Rollout**: Keep `ECHO → RELAY → CORTEX` sequence intact while preserving SENTINEL P0 volume/preemption.
- **Eufy C220 on `FILES` → ASTRA `lock`/`sensor` Support**: ASTRA cannot discover or display lock entities until Home Assistant exposes them.
- **Deco XE75 Pro HA Entities → NEXUS Network Command Center**: Network dashboard depends on verified mesh client/status entities from the three Deco units.
- **`audio_endpoints.py` → `RESONANCE`** — Room routing and opt-in ducking use the authenticated endpoint registry. Room microphones share authenticated heartbeats and feed existing wake arbitration without transmitting audio in registration.
- **Mobile `M4/M5` Activation on `FILES` → Mobile `VOICE`, `MUSIC`, `GLOBAL SENTINEL`**: iPhone Home Screen PWA & TLS playback acceptance gates subsequent mobile app expansions.
- **Tapo Account Separation → Expanded ASTRA Security / NVR**: Camera privacy should be settled before adding multi-camera security grids or Frigate/NVR recording.

---

## 8. Handoff Summary & Milestones

### ASTRA MOBILE SENTINEL

Phase 1 gates mobile SENTINEL on physical iPhone acceptance of fitted, stable camera video with live audio. Phase 2 reuses buffered CORE sound events with independent device cursors, explicit audio activation, foreground expanded takeover, and clear loss-of-monitoring states. Push fallback requires explicit per-device subscription authorization and privacy-safe payloads.

Future operating profiles:

- **NURSERY** — Dedicated baby monitoring with a selected camera and explicit armed state.
- **SURVEILLANCE** — Multiple selected cameras, configurable sound and motion detection, and independent per-camera health.
- **GUARDIAN** — Verified whole-house security events with separately authorized, controlled household responses. Whole-house automation is outside the current milestone.

### ASTRA MOBILE Milestones

- **DOWNLOADS (`IMPLEMENTED (TESTED)` / `DEPLOYED`):** Mobile `DOWNLOADS` screen implemented in `deployment/mobile/web/` and scoped encrypted `mobile_terminal` / `terminal_api` endpoints reusing `astra_core/downloads.py` (qBittorrent queue/VPN/progress/pause/resume/stop/recheck, Radarr & Sonarr options/lookup/library status/add with explicit confirmation).
- **CLOCK, PLEX, RELAY INTERCOM, KIDS MESSAGING & 11-CATEGORY SETTINGS (`IMPLEMENTED (TESTED)`):** Implemented in `deployment/mobile/web/app.js` (`2100 · Parity v7`).
- **VOICE (`PLANNED`):** Foreground Safari microphone capture, STT transcription, and TTS spoken reply playback.
- **MUSIC (`PLANNED`):** Music Assistant, YouTube Music, artwork, and audio output selection (beyond Loveline & NASA Space Radio).
- **GLOBAL SENTINEL (`PLANNED`):** Multi-camera monitoring profiles (`NURSERY`, `SURVEILLANCE`, `GUARDIAN`), motion/person detection modes, and cross-room alert orchestration.
- **PROJECT STARK / ASTRA LINK (`PLANNED`):** Future companion link, remote orchestration, and cross-device continuity integration.

### Clock and Settings expansion — build 98

Native Clock/timers/alarms/stopwatch, optional COMMAND widget, categorized persistent Settings and NEXUS Clock administration implemented. Targeted automated verification passed; build 98 and matching Core deployed, both terminal heartbeats verified. ATLAS native timer/alarm/stopwatch checks passed. Physical background/sleep alert acceptance remains pending; see `docs/clock-requirements.md`. ECHO → RELAY → CORTEX order and existing physical acceptance backlog are unchanged.
