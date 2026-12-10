# NEXUS — Full Command Center Expansion: Capability Audit & Architecture

**Date:** December 6, 2026  
**Status:** Read-Only Capability Audit & Architecture Plan (No Production Changes Made)  
**Production Baseline Verified:**
- **ASTRA Core (`ASTRA-CORE`, `192.168.68.85`):** Release `20261204T042810Z-rhOXxX` (`version 0.8.5`, `api: 1`, plus Phase 3–4C live DNS/HA/backup updates)
- **ASTRA Terminal APK Published (`/opt/astra/releases/apk/latest`):** `org.astra.terminal` `v0.8.5`, **`build-88`** (SHA-256 `2cd6d78383417446d2fb5c5fa7dca215c53ec7c977698e0d75feda07f0896ddf`)
- **Local Repository (`CMakeLists.txt`):** `v0.8.5`, **`QT_ANDROID_VERSION_CODE 89`** (1 build ahead of published `build-88`; git `HEAD` `e01f7de` is the Dec 1 baseline with Dec 2–6 uncommitted local/deployed work)
- **Connected Production Terminals:** `ATLAS` and `SOVEREIGN` (`2/2` online)

---

## 1. Executive Summary

NEXUS (`ASTRA APEX 3.0`) already possesses a strong administrative foundation—master-password sessions, an append-only audit log, a credential vault, a Recovery Center with privileged brokers, an Incident Center, an expanded `age`-encrypted Backup & Restore system, DNS & Protection telemetry, and partial media/light admin endpoints. However, its interactive operational surface lags far behind what **ASTRA Core already implements** for `ATLAS` and `SOVEREIGN`.

The single most important finding of this audit is that **over 75% of ASTRA Terminal's interactive capabilities are already implemented as clean Python services inside `astra_core`** (Home Assistant lighting/scenes, AI text/voice/streaming turns + memory + timers, Plex cinema browse/search/playback/continue-watching, Music Assistant + YouTube Music + Loveline, YouTube search/feed/stream, qBittorrent/Sonarr/Radarr downloads, Tapo/HA camera snapshots + HLS + audio listen, and 7 live Observatory Earth/Space feeds).

Exposing these in NEXUS **does not require duplicating business logic or modifying the Android tablet apps**. Instead, NEXUS can add a thin, risk-tiered **Shared Administrative Action Architecture** inside `astra_core` that invokes the exact same in-process service instances behind NEXUS's loopback + master-password session guard, while preserving strict CSP (`default-src 'none'`, `'self'` proxied media/HLS) and zero unrestricted shell endpoints.

---

## 2. Comprehensive ASTRA Terminal Capability Inventory

Inspected all QML screens (`screens/*.qml`, `Main.qml`), shared components (`components/*.qml`), dashboard widgets (`widgets/*.qml`), C++ bridges (`voice/*.h`, `media/*.h`, `ui/*.h`), and backing `astra_core` modules.

### 2.1 Implemented & Deployed Production Capabilities (`v0.8.5`, `build-88` / local `build-89`)

| Domain | Capability | Source Implementation | Core Backing Endpoints / Modules | Deployed vs. Source Status |
| :--- | :--- | :--- | :--- | :--- |
| **HOME / Command** | Modular HOME Dashboard & Clock Idle | `screens/CommandScreen.qml`, `widgets/*Widget.qml`, `Main.qml` | Aggregates `/v1/home`, `/v1/ai/state`, `/v1/media/plex/continue`, `/v1/observatory/catalog` | **Deployed** (`build-88`) |
| **HOME / Shortcuts** | Quick Actions (Quick Lights & Pinned Routes) | `widgets/CommandShortcutsWidget.qml`, `components/CommandEditor.qml`, `theme/DashboardRegistry.qml` | Local `Settings` storage per terminal (up to 3 lights + 4 favorite routes); no server sync | **Deployed** (local-only per tablet) |
| **Smart Home** | Room Navigation & Lighting Control | `screens/LightingScreen.qml`, `screens/LightControl.qml`, `components/LightingBrightness.qml` | `GET /v1/home`, `/v1/home/lights`, `/v1/home/areas`, `/v1/home/lights/{id}`, `POST /v1/home/control` (`home/lighting.py`) | **Deployed** — supports `light.*` (on/off/toggle/brightness/RGB/HS/Kelvin), area grouping, large-group confirmation, and HA `scene.*` activation via AI tool |
| **Voice & Text AI** | Voice Interaction (PTT + Hands-Free Wake Word + TTS) | `screens/VoiceScreen.qml`, `components/HandsFreeOverlay.qml`, `voice/VoiceController.h`, `WakeWordEngine.h`, `MicrophoneCapture.h` | `POST /v1/stt`, `POST /v1/tts`, `GET /v1/voices`, `POST /v1/voice/claim`, `POST /v1/voice/release` | **Deployed** (Kokoro TTS + Whisper STT + multi-terminal voice arbitration) |
| **Voice & Text AI** | Text Chat, Streaming, History & Memory | `screens/VoiceScreen.qml`, `voice/CoreClient.h` | `GET /v1/ai/state`, `POST /v1/ai/turn`, `POST /v1/ai/turn/stream`, `GET/POST /v1/ai/memory`, `POST /v1/ai/preferences`, `POST /v1/ai/operation`, `POST /v1/ai/action-ack` | **Deployed** (local GPU Ollama on `ASTRA-2`, CPU fallback, cloud toggle, per-terminal memory dialog) |
| **Voice & Text AI** | Assistant Tool Execution | `astra_core/assistant_tools.py`, `astra_core/home/tools.py` | Tools: `lighting`, `entity_status`, `scenes`, `observatory`, `media`, `plex`, `cameras`, `timers`, `weather`, `xbox`, `capabilities`, `handoff` (stub) | **Deployed** |
| **Entertainment** | Plex Cinema (Browse, Search, Details, Episodes, Continue Watching, Playback, Progress) | `screens/CinemaScreen.qml`, `CinemaLanding.qml`, `CinemaDetail.qml`, `CinemaPlayback.qml`, `UnifiedPlayer.qml`, `media/EmbeddedVideo.h` | `/v1/media/plex`, `/browse/{kind}/{key}/{offset}`, `/details/{id}`, `/episodes/{id}`, `/search`, `/continue`, `/play/{id}`, `/playback-context/{id}`, `/progress/{ticket}`, `/stream/{ticket}`, `/artwork/{ref}` | **Deployed** (`ASTRA-CORE` Plex + VA-API) |
| **Entertainment** | Global Media Search | `components/GlobalSearch.qml` | Queries Plex, Music, YouTube, Observatory | **Deployed** |
| **Audio** | Music Assistant & YouTube Music | `screens/AudioScreen.qml`, `components/MediaDock.qml`, `media/MediaController.h` | `/v1/music/status`, `/diagnostics`, `/sync`, `/search`, `/playlist`, `/play`, `/ticket`, `/control`, `/stream/{ticket}`, `/art/{key}` | **Deployed** (`music-assistant` on `FILES` + Core proxy) |
| **Audio** | Loveline Radio / Buffered Stream & Seek | `screens/AudioScreen.qml` (`seekLoveline`), `voice/CoreClient.h` | `GET /v1/music/loveline/status`, `POST /v1/music/loveline/play` | **Deployed** (discovered in audit) |
| **Video** | YouTube Search, Feed & Stream Playback | `screens/AudioScreen.qml` / `UnifiedPlayer.qml` | `GET /v1/youtube/search`, `/feed`, `/art/{key}`, `POST /v1/youtube/play`, `/stream/{ticket}` | **Deployed** |
| **Audio** | Audio Output Selection | `screens/CinemaScreen.qml`, `voice/VoiceController.h` (`audioOutput`) | Local Qt/Android audio output routing | **Deployed** (device-local) |
| **Downloads** | qBittorrent Queue + Sonarr/Radarr Search & Add | `screens/DownloadsScreen.qml` | `GET /v1/downloads/status`, `POST /v1/downloads/torrent/{hash}/{action}`, `GET /v1/downloads/{service}/options`, `/lookup`, `POST /v1/downloads/{service}/add` | **Deployed** (`build-88` + Dec 3 mobile downloads) |
| **Cameras / SENTINEL** | Live Camera Feeds (HLS), Snapshots, Audio Listen & Sound Alerts | `screens/CamerasScreen.qml`, `components/LiveCameraView.qml`, `CameraFrame.qml`, `Main.qml` (`sentinelWarning`, Cinema suspend/restore), `voice/SentinelHealth.h` | `GET /v1/cameras`, `/snapshot/{entity}`, `POST /v1/cameras/play/{entity}`, `GET /v1/cameras/hls/{ticket}/{resource}`, `GET /v1/cameras/listen/{entity}` (`home/tapo_relay.py`, `cameras.py`) | **Deployed** (Tapo/HA cameras + sound monitoring) |
| **Observatory** | Earth & Space Observation Viewer | `screens/MediaScreen.qml`, `LiveObservatoryScreen.qml`, `ObservationViewer.qml`, `ObservationImage.qml`, `widgets/ObservatoryWidget.qml` | `GET /v1/observatory/sources`, `/catalog`, `/media/{key}` — **7 live sources** (`epic`, `goes-east`, `goes-west`, `gibs`, `webb`, `hubble`, `nasa-library`) | **Deployed** (`telescope-live` source is marked `pending`) |
| **Time & Alerts** | Timers & Timer Due Alerts | `Main.qml` (`timerAlert`), `astra_core/conversation.py`, `memory_ext.py` | `GET /v1/ai/timers`, `POST /v1/ai/timers` | **Deployed** (voice/tool-driven timers) |
| **Settings & Policy** | Terminal Settings, Display, Voice, AI, Core, Feature Permissions | `screens/SettingsScreen.qml`, `DisplaySettings.qml`, `VoicePreferences.qml`, `AiSettings.qml`, `CoreSettings.qml`, `AdultBrowserScreen.qml` | `POST /v1/terminals` (registration/heartbeat), `GET /v1/adult/sites` (policy-gated per terminal via NEXUS) | **Deployed** |

### 2.2 Partially Implemented, Planned, or Not Implemented in ASTRA Terminal (Do Not Treat as Complete)

| Capability | Actual Status in Source Code | Evidence |
| :--- | :--- | :--- |
| **Non-Light Smart Home Controls** (switches, smart plugs, climate/heaters, fans, automations) | **Partial / Read-only via AI** | `home/lighting.py` & `/v1/home/*` handle `light.*` and `scene.*` only; `assistant_tools.py` has `entity_status` and `xbox`, but no structured interactive UI or REST control for `switch.*`, `climate.*`, or `automation.*`. |
| **Media Handoff / Multi-Terminal Control** | **Planned (Not Implemented)** | `screens/DevicesScreen.qml` explicitly renders: *"Terminal handoff is upcoming. No remote terminals or transfer progress are simulated."* `assistant_tools.py` has a stub `handoff` parser only. |
| **Bluetooth Audio Management** | **Not Implemented** | `0` source files reference Bluetooth across QML, C++, or `astra_core`. Only OS-level `audioOutput` selection exists. |
| **Reminders** | **Stub / Not Implemented** | Mentioned once in `assistant_tools.py`; no dedicated Reminders schema, scheduler, endpoint, or QML UI (unlike Timers, which are implemented). |
| **Notifications Center** | **Split / Partial** | Camera sound alerts (`sentinelWarning`) run on tablets; push notifications run in `FILES` `astra-mobile-dispatcher` (`push.sqlite3`), with no unified in-app notification inbox on tablets or NEXUS. |
| **Observatory `telescope-live`** | **Pending** | Defined in `astra_core/observatory.py` as `"Observation metadata — pending"`. |
| **Local `build-89` vs. Deployed `build-88`** | **1 Build Ahead Locally** | `CMakeLists.txt` is at `QT_ANDROID_VERSION_CODE 89`, while `/opt/astra/releases/apk/latest` serves `build-88`. |

---

## 3. Comprehensive NEXUS Capability Inventory

Inspected `astra_core/nexus.py`, `nexus_admin.py`, `nexus_backup.py`, `nexus_media.py`, `nexus_recovery.py`, `nexus_vault.py`, `infrastructure.py`, `incidents.py`, `media_autonomy.py`, `adult_browser.py`, and `astra_core/nexus_web/{index.html,nexus.js,nexus_admin_views.js,nexus.css}`.

### 3.1 Architecture & Security Foundation
- **Transport:** Served by ASTRA Core on loopback (`127.0.0.1:8765/nexus`), exposed to `ASTRA-2` kiosk (`127.0.0.1:8766/nexus`) and Mac Chrome via authenticated SSH loopback forwarding.
- **CSP:** Strict `default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; connect-src 'self'; img-src 'self'; media-src blob:; frame-src 127.0.0.1:8767; base-uri 'none'; frame-ancestors 'none'; form-action 'none'`.
- **Authentication:** Two-tier model:
  - *Read-only observability (`/nexus-api/status`, `/nexus-api/aegis`):* Loopback/SSH-tunnel gated, works while NEXUS is **Locked**.
  - *Administrative mutations & sensitive reads (`/nexus-admin/*`):* Requires master-password unlock (`POST /nexus-admin/session`), sets `astra_terminal_session` cookie (43-char token), enforces `check_origin`, and writes to SQLite `audit(action, target, modified)` in `nexus-admin.sqlite3`.

### 3.2 Current NEXUS Views & Control Classification (14 Views Total)

| Section | View Key | Current Status | Available Controls & Endpoints | Gaps / Limitations |
| :--- | :--- | :--- | :--- | :--- |
| **COMMAND** | `overview` | **Read-only** | KPI cards (Infrastructure Health, AI Performance, Connected Terminals, Storage Health), interactive 5-node Topology SVG, Priority Alerts, Recent Activity, Performance Trends, Workload by Stage (`/nexus-api/status`) | No direct quick-actions, lighting toggles, or AI prompt bar |
| **COMMAND** | `infrastructure` | **Monitoring + Targeted Actions** | Host tabs (`ASTRA-CORE`, `FILES`, `ASTRA-2`, `DNS & Protection`), service health cards (including Home Assistant & ASTRA Mobile), DNS sync/test buttons (`/nexus-admin/dns/sync`, `/dns/test`, `/dns/refresh`), service metadata edit (`PUT /nexus-admin/infrastructure/{key}`) | No interactive Docker container restart/logs, Plex scan, AdGuard toggle/rules, or Ollama model management |
| **COMMAND** | `intelligence` | **Read-only** | Provider status, active route/model (`qwen3:4b-instruct-q4_K_M`), latency/stage telemetry | No live chat/voice console, no conversation history, no model switcher |
| **COMMAND** | `devices` | **Read-only + Policy Links** | Lists `ATLAS` & `SOVEREIGN` online status, heartbeat recency, profile/identity | No remote navigation, screenshot capture, volume/display control, or APK update trigger |
| **ADMIN** | `personality` | **Fully Interactive** | Edit global personality, adult mode policy, per-device overrides (`ATLAS`/`SOVEREIGN`), prompt preview, Kokoro voice preview, rollback (`/nexus-admin/personality*`, `/preview`, `/voice-preview`) | Complete — preserve as-is |
| **ADMIN** | `knowledge` | **Fully Interactive** | Search, create, edit, delete Knowledge Library documents (`/nexus-admin/documents*`) | Complete — preserve as-is |
| **ADMIN** | `vault` | **Fully Interactive** | Store/update/delete/test service credentials (`token` or `login`) with audit logging (`/nexus-admin/vault*`) | Complete — preserve as-is |
| **ADMIN** | `integrations` | **Partially Interactive** | Sonarr/Radarr library browse/lookup/add/monitor/refresh, Prowlarr indexers, qBittorrent transfers (`/nexus-admin/media/*`), Adult Browser global/per-device policy (`/nexus-admin/adult-browser*`), **single light test control** (`POST /nexus-admin/home/light`), Project Autonomy audit/run/rollback (`/nexus-admin/autonomy/*`) | Media admin is tucked inside `integrations` rather than a dedicated Entertainment/Media Command view; qBittorrent pause/resume/delete not wired into NEXUS UI; home light control is minimal |
| **OPS** | `incidents` | **Fully Interactive (Read + Export)** | Active & historical incidents, Sentinel correlation, severity/cause filters, Markdown diagnostic report copy/download (`/nexus-admin/incidents*`) | Complete — preserve as-is |
| **OPS** | `recovery` | **Fully Interactive** | Maintenance mode toggles, recovery settings, storage thresholds, run safe diagnostics & brokered recovery procedures (`/nexus-admin/recovery*`) | Complete — expand with additional brokered service actions |
| **OPS** | `backup` | **Fully Interactive** | Trigger encrypted NAS backup, verify archives, view Phase 4C summary (size, duration, NAS free space, 16 included services, recovery readiness) (`/nexus-admin/backup*`) | Complete — preserve as-is |
| **OPS** | `terminal` | **Interactive (Embedded)** | Quick-drawer & full-page embedded SSH terminal (`127.0.0.1:8767`) | Preserve as break-glass admin tool; do not rely on it for routine UI actions |
| **OPS** | `activity` | **Read-only (Filterable)** | Audit log viewer (`/nexus-admin/audit?limit=80`) | Expand with search, risk-tier badges, actor/target filters, and structured result payloads |
| **SYSTEM** | `settings` | **Interactive (UI Prefs)** | Theme/density/polling preferences, session lock/unlock | Preserve as-is |

---

## 4. Feature Parity Matrix (ASTRA Terminal vs. NEXUS)

| Capability | Terminal Status | NEXUS Status | Existing Core API / Tool | Auth Req (NEXUS) | Frontend Work | Backend Work | Dependencies | Feasibility | Priority |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Lighting & Room Controls** | Deployed | Minimal (`home/light`) | `/v1/home`, `/v1/home/control` (`lighting.dashboard()`, `lighting.control()`) | Routine (Unlocked) | High — Room cards, brightness/color/kelvin sliders, bulk confirmation | Low — Expose `/nexus-admin/home/*` facade to `app.state.lighting` | HA on `ASTRA-CORE` | **High** | **P1 (Immediate)** |
| **Scenes & Quick Actions** | Scenes (AI); Quick Actions (local) | Unavailable | `lighting.scene_choices()`, `activate_scene()` | Routine (Unlocked) | Medium — Scene buttons + customizable NEXUS quick-action bar | Low — Add `/nexus-admin/home/scenes` & server-saved Quick Actions table | HA + `nexus-admin.sqlite3` | **High** | **P1 (Immediate)** |
| **Switches, Plugs, Climate, Automations** | Partial (AI status only) | Unavailable | `home/client.py` (HA REST/WS client already connected!) | Routine (Unlocked) | Medium — Domain controls (switch toggle, climate temp/mode, automation trigger) | Medium — Extend `home/client.py` + `home/entities.py` for allowlisted domains (`switch`, `climate`, `fan`, `automation`, `script`) | HA API token | **High** | **P1** |
| **ASTRA Direct (Text + Streaming + History + Memory)** | Deployed | Unavailable | `/v1/ai/turn`, `/turn/stream`, `/state`, `/memory`, `/preferences` | Routine (Unlocked) | Medium — Chat workspace, SSE stream renderer, tool-call trace cards, provider badge, memory editor | Low — Add `/nexus-admin/ai/*` facade reusing `conversation.py` with `terminal="nexus"` | Ollama / Cloud providers | **High** | **P1 (Immediate)** |
| **ASTRA Direct (Browser Voice Input & TTS)** | Deployed | Voice preview only | `/v1/stt`, `/v1/tts`, `/v1/voices`, `/nexus-admin/voice-preview` | Routine (Unlocked) | Medium — WebAudio `MediaRecorder` mic capture -> `/stt` -> `/turn/stream` -> `<audio>` blob playback | Low — Proxy `/nexus-admin/ai/stt` & `/tts` (CSP already allows `media-src blob:`) | HTTPS or `127.0.0.1` secure context (both satisfied!) | **High** | **P1** |
| **Timers** | Deployed | Unavailable | `/v1/ai/timers` (`memory_ext.py`) | Routine (Unlocked) | Low — Live countdown list + create/cancel controls | Low — Proxy `/nexus-admin/ai/timers` | SQLite memory DB | **High** | **P1** |
| **Plex Cinema (Browse, Search, Continue Watching, Playback)** | Deployed | Unavailable | `/v1/media/plex/*` (12 endpoints already built!) | Read / Routine | High — Poster shelves, search, detail modal, HTML5 `<video>` player via `/stream/{ticket}`, progress sync | Low — Proxy `/nexus-admin/plex/*` to `app.state.plex` + allow `media-src 'self' blob:` in CSP | Plex on `ASTRA-CORE` | **High** | **P2** |
| **Music Assistant, YouTube Music & Loveline** | Deployed | Unavailable | `/v1/music/*` (12 endpoints incl. Loveline!) | Read / Routine | High — Persistent bottom audio dock, search, playlists, queue, player destination selector, Loveline scrubber | Low — Proxy `/nexus-admin/music/*` to `app.state.music` | `music-assistant` on `FILES` | **High** | **P2** |
| **YouTube Search, Feed & Playback** | Deployed | Unavailable | `/v1/youtube/*` (5 endpoints) | Read / Routine | Medium — Search/feed grid + embedded `<video>` via `/stream/{ticket}` | Low — Proxy `/nexus-admin/youtube/*` | `bgutil-provider` / yt-dlp | **High** | **P2** |
| **Downloads & Media Admin (qBit, Sonarr, Radarr, Prowlarr, Maintainerr)** | Deployed (`DownloadsScreen`) | Partial (in `integrations`) | `/v1/downloads/*` + `/nexus-admin/media/*` + `/nexus-admin/autonomy/*` | Routine / Sensitive | Medium — Unified Downloads & Acquisition console with qBit pause/resume/recheck/delete & Maintainerr rules | Low–Med — Add qBit torrent actions + Maintainerr API proxy (`192.168.68.85:6246`) | `*arr`, qBit, Maintainerr | **High** | **P2 (Immediate)** |
| **SENTINEL & Live Cameras (HLS + Snapshots + Audio)** | Deployed | Incident correlation only | `/v1/cameras`, `/snapshot/{e}`, `/play/{e}`, `/hls/{t}/{r}`, `/listen/{e}` | Read / Routine | Medium — Multi-cam grid, live HLS player (bundled `hls.js` on `'self'`), audio listen toggle, sound-monitor mode switch | Low — Proxy `/nexus-admin/cameras/*` + expose sound-monitor arm/disarm state | Tapo/HA relay on `ASTRA-CORE` | **High** | **P3 (Immediate)** |
| **Observatory (7 Earth & Space Feeds)** | Deployed (7 active, 1 pending) | Unavailable | `/v1/observatory/sources`, `/catalog`, `/media/{key}` | Read-only (Locked OK) | Medium — Source filter, full-disk GeoColor frame scrubber/loop, Webb/Hubble high-res lightbox | Low — Proxy `/nexus-api/observatory/*` (read-only!) | NASA/NOAA feeds | **High** | **P3 (Immediate)** |
| **Device Command (Inventory, Policies, Personality)** | Deployed | Partial (`devices` + `personality` + `adult-browser`) | `/nexus-api/status`, `/nexus-admin/personality/devices/*`, `/adult-browser/devices/*` | Sensitive | Medium — Unified per-terminal drawer for `ATLAS` & `SOVEREIGN` | Low — Aggregate existing device data into `/nexus-admin/devices/{id}` | Existing Core DB | **High** | **P4** |
| **Remote Terminal Actions (Navigate, Screenshot, Volume/Display, APK Push)** | Not Implemented | Unavailable | **Missing** (Terminals only POST heartbeats today) | Sensitive / Destructive | Medium — Remote action buttons, screenshot viewer, APK rollout status | High — Add authenticated Core->Terminal command queue / WebSocket + Android client handler (`build-90+`) | Requires Terminal APK update (`ATLAS`/`SOVEREIGN`) | **Medium** | **P4** |
| **Infrastructure Service Controls (Docker, AdGuard, Plex, HA, Ollama, FILES)** | N/A (NEXUS-only) | Partial (Recovery + DNS sync) | `/nexus-admin/recovery/*`, `/nexus-admin/dns/*`, `/nexus-admin/infrastructure/*` | Sensitive / Destructive | Medium — Contextual service drawers (restart, logs, Plex scan, AdGuard toggle/rules, Ollama models) | Medium — Extend allowlisted systemd/broker actions (no raw shell, no exposed Docker socket) | Broker scripts on `ASTRA-CORE` / `FILES` | **High** | **P5** |
| **Bluetooth Audio / Reminders** | Not Implemented | Unavailable | None | N/A | Defer until Terminal/Core support exists | New feature (out of parity scope) | Android BT API / Reminder engine | **Low / Deferred** | **Deferred** |

### Low-Effort, High-Value "Immediate Wins" (Zero Tablet Changes, Existing Core Logic)
1. **Home Lighting & Scenes** (`lighting.dashboard()`, `lighting.control()`, `activate_scene()` already exist in-process)
2. **ASTRA Direct Text/Streaming Chat + Timers + Memory** (`conversation.py` already exists in-process)
3. **Observatory 7-Source Viewer** (`observatory.py` is 100% read-only and ready to proxy)
4. **SENTINEL Live Camera Grid & Snapshots** (`cameras.py` already serves snapshots, HLS tickets, and audio)
5. **qBittorrent Controls & Unified Media Acquisition** (`/v1/downloads/*` and `/nexus-admin/media/*` already exist)

---

## 5. Proposed NEXUS Command Center Architecture & Navigation

### 5.1 Preserved UX & Visual Identity
- Keep the existing **ASTRA APEX 3.0** dark glassmorphic visual language, `Rajdhani` typography, left-hand collapsible navigation rail, top command palette (`⌘K`), status pill, Lock/Unlock session pill, and Quick Terminal drawer.
- **Persistent Global Bars:**
  - **Topbar:** Global Command Palette (`⌘K` — now able to execute quick actions like *"Lights off Living Room"*, *"Ask ASTRA..."*, *"Restart Maintainerr"*), Live Lock/Unlock state, Active Timers badge, Quick Terminal drawer.
  - **Bottom Mini-Media Dock (contextual):** Appears whenever Plex, Music Assistant, YouTube, or Loveline is playing from NEXUS (play/pause, seek, volume, output target, expand to Entertainment).
- **Dual-Form-Factor Support:**
  - `ASTRA-2` Fullscreen Kiosk (`1440x900` / `1920x1080`): Touch/mouse-friendly hit targets, zero-overflow layouts, optional kiosk read-only mode when locked.
  - Mac Chrome Standalone PWA (`--app` / installed web app via SSH tunnel): Full keyboard shortcuts (`⌘K`, `Esc` to close drawers/modals, arrow-key list navigation, visible `:focus-visible` rings, WCAG AA contrast, ARIA labels).

### 5.2 Proposed Navigation Structure (Left Rail)

Consolidates existing 14 views with the new interactive command domains into 4 clean groups (zero decorative or dead entries):

1. **COMMAND**
   - **Overview** *(Enhanced)* — Topology + KPIs + Quick Actions strip (pinned lights/scenes, active timers, ASTRA quick-ask bar, Priority Alerts)
   - **Home Command** *(New)* — Rooms, Lights (brightness/color/Kelvin), Switches/Plugs, Climate/Heaters, Scenes, Routines/Automations, Quick Actions editor
   - **ASTRA Direct** *(New)* — Text & Voice (PTT) chat, streaming replies, tool-execution inspector, provider/model diagnostics, conversation history, memory & timers
   - **Entertainment** *(New — promotes & expands media from `integrations`)* — Sub-tabs: **Plex Cinema**, **Music & Loveline**, **YouTube**, **Downloads & Acquisition** (qBittorrent, Sonarr, Radarr, Prowlarr, Maintainerr, Autonomy)
   - **SENTINEL** *(New)* — Live Camera Wall (HLS + snapshots + audio listen), Sound-Monitoring mode toggle, Sentinel Event Timeline & correlated incidents
   - **Observatory** *(New)* — Earth (DSCOVR EPIC, GOES-East/West GeoColor loops, MODIS Terra) & Space (Webb, Hubble, NASA Library)
2. **FLEET & INFRASTRUCTURE**
   - **Device Command** *(Upgraded `devices`)* — `ATLAS`, `SOVEREIGN`, and future terminals: live health, per-device personality & feature permissions, remote actions & APK deployment panel (Milestone 4)
   - **Infrastructure** *(Upgraded)* — Host & service drawers (`ASTRA-CORE`, `FILES`, `ASTRA-2`, `DNS & Protection`) with contextual safe actions (restart, bounded log viewer, AdGuard protection/sync/rules, Plex library scan, Ollama GPU/model status)
   - **Intelligence** *(Preserved)* — AI provider routing, latency telemetry, GPU/CPU fallback visibility
3. **ADMINISTRATION** *(Preserved & Integrated)*
   - **Personality Lab** · **Knowledge Library** · **Credential Vault** · **Integrations & Policy** (Adult Browser policy, service endpoints)
4. **OPERATIONS & SYSTEM** *(Preserved & Integrated)*
   - **Incident Center** · **Recovery Center** · **Backup & Restore** · **Remote Terminal** · **Activity & Audit** *(Upgraded with search/filters/structured results)* · **Settings**

### 5.3 Frontend Modularization
`nexus.js` (1,575 lines) and `nexus_admin_views.js` (1,662 lines) should not grow into monolithic 6,000-line files. Keep vanilla ES modules served from `/nexus/` (zero heavy build pipeline required, preserving `'self'` CSP):
- `nexus_home.js` (Home Command)
- `nexus_direct.js` (ASTRA Direct + WebAudio mic/TTS + Timers)
- `nexus_entertainment.js` (Plex, Music/Loveline, YouTube, Downloads/Media Admin)
- `nexus_sentinel.js` (Cameras + bundled self-hosted `hls.js` + Sentinel events)
- `nexus_observatory.js` (Earth/Space viewer + GeoColor frame player)
- `nexus_devices.js` (Device Command + remote action drawers)
- `nexus_actions.js` (Shared confirmation dialog, risk-tier badges, structured action result toast/drawer, keyboard shortcuts)

---

## 6. Shared Administrative Action & Security Architecture

### 6.1 Core Architectural Principle: In-Process Reuse + Allowlisted Brokers
1. **No Duplicate Business Logic:** New `/nexus-admin/*` (and read-only `/nexus-api/*`) routes call the existing in-process `app.state` services (`lighting`, `cameras`, `conversation`, `plex`, `music`, `youtube`, `downloads`, `observatory`, `infrastructure`, `media_autonomy`) directly.
2. **No Unrestricted Shell or Exposed Docker Socket:** Host/container operations (restarting a specific container, reading bounded logs, running backup/recovery) MUST execute exclusively through **strictly allowlisted broker scripts** (extending the proven `/usr/local/lib/astra/nexus-backup-broker.py` and `nexus_recovery.py` pattern) with fixed parameter validation—never arbitrary command strings, never mounting `/var/run/docker.sock` into containers, and never running `astra-core` as `root`.
3. **CSP Adjustment (Minimal & Strict):** Update `astra_core/nexus.py` CSP from `media-src blob:` to `media-src 'self' blob:` so proxied Plex/Music/YouTube/Camera streams play natively from `'self'` without weakening `default-src 'none'`, `script-src 'self'`, or `frame-ancestors 'none'`.

### 6.2 Operation Risk Classification & Authorization Matrix

| Risk Tier | Examples | Authentication Required | UX Safeguard | Audit & Structured Result |
| :--- | :--- | :--- | :--- | :--- |
| **Tier 0: Read-Only** | Overview, Infrastructure metrics, Observatory feeds, Camera snapshots, Plex/Music browsing, Incident viewing | Loopback / SSH tunnel (works when NEXUS is **Locked**) | None | No audit row required |
| **Tier 1: Routine Reversible** | Toggle/dim lights, activate scene, send ASTRA Direct message, play/pause media, start/stop timer, pause/resume torrent, run DNS sync, trigger Plex library scan | Unlocked NEXUS admin session (`astra_terminal_session` cookie + `check_origin`) | Inline optimistic/loading state + real backend verification (never assume HTTP 200 = device changed; e.g., `lighting.control()` already confirms HA state) | Logged to `audit` table with structured result |
| **Tier 2: Sensitive Administrative** | Edit AdGuard protection/rules, toggle HA automations, add/remove Sonarr/Radarr titles, modify personality/knowledge/vault/credentials, arm/disarm Sentinel monitoring, restart a single service/container, remote terminal navigation/settings | Unlocked NEXUS admin session | Explicit confirmation modal showing exact target, parameters, and reversible impact | Full structured audit record (timestamp, action, target, tier, status, summary) |
| **Tier 3: Destructive / High-Impact** | Delete torrent + files, delete library item, delete Vault secret, rollback Autonomy/Personality, execute host recovery/reboot, push remote APK update, stop critical stack | Unlocked NEXUS admin session + **explicit typed confirmation or master-password re-verification** (for destructive deletes/reboots) | High-contrast warning modal detailing side effects and rollback availability | Full structured audit record + pre-change snapshot where supported |

### 6.3 Standardized Structured Action Response Contract
Every interactive NEXUS action endpoint returns a uniform envelope so the UI never guesses whether an operation succeeded:

```json
{
  "ok": true,
  "action_id": "act_20261206T230500Z_8f2a",
  "action": "home.control",
  "target": "light.living_room_lamp",
  "risk_tier": "routine",
  "status": "verified",
  "summary": "Living Room Lamp set to 45% (2700K).",
  "details": { "previous_state": "on", "current_state": "on", "brightness": 45 },
  "warnings": [],
  "timestamp": "2026-12-06T23:05:00Z"
}
```

---

## 7. Prioritized, Dependency-Aware Implementation Roadmap

| Milestone | Scope & Key Deliverables | Dependencies | Estimated Complexity | Tablet App Changes? |
| :--- | :--- | :--- | :--- | :--- |
| **M1: Shared Action Architecture & Audit Upgrade** *(Recommended First Milestone)* | Unified `nexus_actions.py` risk-tier router, structured result contract, upgraded searchable Audit Log (`/nexus-admin/audit`), frontend `nexus_actions.js` confirmation/feedback/keyboard framework, CSP `media-src 'self' blob:`. | None (pure additive Core + NEXUS web) | **Low–Medium** (2–3 days) | **No** |
| **M2: Home Command & ASTRA Direct** | Full `Home Command` view (rooms, lights, scenes, Quick Actions + new HA domain adapter for switches/plugs/climate/automations) AND `ASTRA Direct` view (streaming text chat, WebAudio voice PTT + Kokoro TTS playback, tool-call trace, memory editor, live timers). | M1 | **Medium** (4–5 days) | **No** |
| **M3: Entertainment, Media Acquisition & Downloads** | Unified `Entertainment` hub: Plex Cinema browse/search/continue-watching/HTML5 playback, Music Assistant + YouTube Music + Loveline persistent bottom dock, YouTube search/feed/playback, full qBittorrent queue actions (pause/resume/recheck/delete), Sonarr/Radarr/Prowlarr/Maintainerr management, Autonomy controls. | M1 | **Medium–High** (5–6 days) | **No** |
| **M4: SENTINEL & Observatory Parity** | `SENTINEL` multi-camera live HLS wall (self-hosted `hls.js`), snapshots, audio listen toggle, sound-monitor mode control, correlated incident timeline; `Observatory` 7-source Earth/Space viewer with GeoColor animation scrubber and high-res lightbox. | M1 | **Low–Medium** (3–4 days) | **No** |
| **M5: Expanded Infrastructure Service Controls** | Contextual interactive drawers on `Infrastructure` for Docker services (allowlisted restart + bounded tail logs via broker), AdGuard protection/filter/rewrite/client toggles, Plex library scan, Ollama GPU/model status & unload, Home Assistant config check/reload, and `FILES` health/container status via existing SSH broker pattern. | M1 | **Medium** (4–5 days) | **No** |
| **M6: Remote Device Command (`ATLAS` & `SOVEREIGN`)** | Signed Core->Terminal command/event channel (WebSocket or long-poll queue) + Android client support (`build-90+`): remote screen navigation, on-demand screenshot capture, volume/brightness/display settings, live diagnostics, media handoff, and staged APK update push from `/opt/astra/releases/apk/`. | M1 + Terminal APK build (`build-90+`) | **High** (6–8 days) | **Yes** |

### Why This Ordering Is Optimal
- **M1 -> M2 -> M3 -> M4 -> M5** deliver ~85% of the full Command Center vision **without touching `ATLAS` or `SOVEREIGN` APKs** and **without disrupting any Phase 1–4C infrastructure**.
- **M6** is intentionally placed last because it is the only milestone requiring a new bidirectional Core-to-Terminal protocol and an Android APK rollout (`build-90+`).

---

## 8. Existing Functionality That Must Be Preserved

All newly built NEXUS capabilities must strictly preserve:
- **Infrastructure Placement:** Plex on `ASTRA-CORE` (`VA-API`), all original media on `FILES`, Home Assistant/Matter/Mosquitto/Govee2MQTT/Maintainerr/FlareSolverr on `ASTRA-CORE`, redundant AdGuard (`FILES` primary host-net + `ASTRA-CORE` secondary + 5-min `adguardhome-sync`), qBittorrent + Gluetun VPN isolation on `FILES`, `ASTRA-2` GTX 1060 Ollama GPU inference + fullscreen kiosk.
- **Reliability & Safety Systems:** Phase 4C expanded `age`-encrypted NAS backups (`astra-nas-backup.timer`), `files-host` debounce + `push.sqlite3` notification storm protections, Recovery Center brokers, and rollback packages on `FILES`.
- **Existing NEXUS Views & Auth:** Master-password session lock/unlock, Personality Lab, Knowledge Library, Credential Vault, Incident Center, Recovery Center, Backup & Restore, Remote SSH Terminal drawer, DNS & Protection tab, and `ATLAS`/`SOVEREIGN` production stability.

---

## 9. Technical Limitations & Unresolved Questions

1. **Browser Voice Input Context:** Browser microphone capture (`navigator.mediaDevices.getUserMedia`) requires a **secure context**. Accessing NEXUS via `127.0.0.1:8766/nexus` (SSH loopback tunnel on Mac Chrome and `ASTRA-2` kiosk) qualifies as a secure context in Chromium, so PTT voice works out of the box—however, accessing NEXUS over plain LAN IP (`192.168.68.85`) without TLS would block microphone access.
2. **Plex & Camera Browser Codec Compatibility:** HTML5 `<video>` in Chrome/Chromium natively plays H.264/AAC (and HLS via self-hosted `hls.js`). HEVC/AC3/DTS Plex media must request a browser-compatible transcode/remux profile from Plex's existing `/v1/media/plex/stream/{ticket}` endpoint (leveraging `ASTRA-CORE` Radeon 680M VA-API).
3. **Home Assistant Non-Light Scope:** Need to confirm which specific non-light HA entities (e.g., garage heater, smart outlets, climate thermostats, specific automations) should be allowlisted for direct NEXUS control versus hidden from the default Home Command view.
4. **Remote Terminal Control Policy (`ATLAS` / `SOVEREIGN`):** For Milestone 6, decide whether remote screenshots and remote APK updates should require on-device consent/indicator banners or silent admin execution when NEXUS is unlocked.
5. **Local Git Sync Before M1:** Local `/Users/sheavanlaningham/Astra` currently has uncommitted Dec 2–6 production work (ahead of `e01f7de` and `build-88`). Committing a clean baseline tag before starting Milestone 1 will ensure clean rollback for NEXUS expansion work.
