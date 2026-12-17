# ASTRA Ecosystem — Applications Still Needed (Roadmap & Documentation Audit)

**Audit Date:** December 15, 2026  
**Sources Audited:** `MASTER_ROADMAP.md`, `DEPLOYMENT_STATUS.md`, `ASTRA_HANDOFF.md`, `ASTRA_MOBILE_ARCHITECTURE.md`, `CMakeLists.txt`, `components/NavigationState.qml`, `components/ApplicationsHub.qml`, `screens/`, `astra_core/nexus_web/`, `astra_core/kids_web/`, `deployment/mobile/web/app.js`, `docs/horizon-design-specification.md`, `docs/nexus-master-specification.md`, `docs/cortex-requirements.md`, `docs/clock-requirements.md`, `docs/impulse-results.md`, and `docs/backlog.md`.

---

## 1. Current Baseline (Already Implemented)

Before listing what remains, several major applications from earlier roadmaps have already been built in the repository:
- **ASTRA Terminal (`v0.9.38`, build `141`):** HORIZON shell (`HorizonDock`, `ActivityStrip`, `ApplicationsHub`, `AstraOrb`, `AmbientClock`), 13 core routes (`command`, `lighting`, `cameras`, `voice`, `cinema`, `audio`, `clock`, `agenda`, `downloads`, `media`/Observatory, `devices`, `settings`, `adult`), plus `RecipeViewer`, `RelayPanel`, `CortexPanel`, and `KidsMessagePopup`.
- **ASTRA-KIDS / JUNIOR:** Native QML (`KidsModeShell` + 12 Kids screens including `KidsHypercar3DStudio`, `KidsExtremeBuildStudio`, `KidsMonsterStuntGame`, `KidsChallengesScreen`) and standalone Kids Web PWA (`astra_core/kids_web/`).
- **NEXUS 3.0 APEX (`astra_core/nexus_web/`):** 31 registered views including `command-center`, `overview`, `home-command`, `ha-entities`, `plex-monitor`, `integrations`, `media-hub`, `security-sentinel`, `astra-hub`, `junior-hub`, `junior-challenges`, `incidents`, `recovery`, `backup`, `terminal`, `vault`, `logs`, `ops-automation`, `ioc-hub`, and `nexus-terminal/`.
- **ASTRA MOBILE / VANGUARD PWA (`deployment/mobile/web/app.js`):** Portrait `2100` UI with Home, Environment (rooms/lights/cameras), ASTRA text command, Entertainment (Plex Cinema, Loveline, NASA Space Radio, Transfers), Clock Studio + Ambient Art Clock, RELAY Intercom + Jensen Voice Messaging, Apps launcher, 11-category Settings, and NEXUS incident overview.

---

## 2. New / Standalone Applications Still to Develop

| Application / Initiative | Status | What Needs to Be Built | Primary Reference |
| :--- | :--- | :--- | :--- |
| **ASTRA CHANNELS** | `PROPOSED` | Continuous TV-style streaming channels (authorized Reddit video, NASA, Plex continuous playback); Phases A–D unstarted. | `MASTER_ROADMAP.md` §4.5 |
| **ASTRA Satellites** | `PROPOSED` | Screenless/secondary room nodes (e.g., Echo Show 5 or dedicated room audio/mic endpoints). Wake arbitration exists in `voice_arbitration.py`, but satellite endpoints are unstarted. | `MASTER_ROADMAP.md` §4.7 |
| **PROJECT STARK / ASTRA LINK** | `PLANNED` | Companion link, remote orchestration, and cross-device continuity integration. | `MASTER_ROADMAP.md` |
| **RESONANCE (Distributed Audio & Room Mics)** | `PLANNED` | Synchronized whole-house speaker grouping (Nest Audio / Music Assistant zones), TTS ducking, and far-field AEC room mic status endpoints. | `MASTER_ROADMAP.md` §4.5, `docs/horizon-design-specification.md` §4.5 |
| **SPECTRA (Ambient Mood Sync)** | `PLANNED` | Unified ambient mood presets coordinating Home Assistant / Govee room lighting palettes with Ambient Art Clock themes and Cinema dimming. | `docs/horizon-design-specification.md` §4.5 |
| **Proactive Intelligence** | `PROPOSED` | Automated proactive briefings, weather, calendar, and energy orchestration (`nexus_briefing.py` is currently manual-only with proactive mode off). | `MASTER_ROADMAP.md` §4.7, `nexus_life.js` |

---

## 3. ASTRA Terminal (`screens/` & `ApplicationsHub.qml`) Missing Applications

| Missing / Incomplete App | Current State | Remaining Work |
| :--- | :--- | :--- |
| **Recipes (Standalone App)** | `RecipeViewer.qml` exists only as a contextual/voice overlay. | Add a dedicated `recipes` route in `NavigationState.qml` and tile in `ApplicationsHub.qml` per `docs/horizon-design-specification.md` §1. |
| **Updates App** | Not present in `NavigationState.qml` or `ApplicationsHub.qml`. | Add dedicated `Applications → Updates` terminal screen for OTA status/installs (currently only in NEXUS `updates-center`). |
| **Expanded Home Control (Locks, Climate, Plugs, Sensors)** | `astra_core/home/lighting.py` filters strictly to `light` (+ `allow_scenes`). | Deploy `eufy-security-ws` on `FILES` (blocked on NAS SSH + Eufy guest Admin account) and extend `astra_core/home/` for `lock`, battery `sensor`, `switch`, and `climate` entities. |
| **Interactive Assistant Actions (Notes, Lists, Weather, Vault)** | Timers and lighting tools are implemented. | Build native/Core actions and UI surfaces for Notes, Lists, Weather, and Vault queries. |
| **Security & NVR Expansion** | Live Tapo/HA feeds and sound-triggered baby monitor are implemented. | Tapo guest account separation (`PLANNED`), plus Frigate/go2rtc, Amcrest/Reolink, NVR recording, and security modes (`PROPOSED`). |
| **Device-Specific & Non-Fire Layouts** | Tuned for 16:10 landscape tablets (`ATLAS` / `SOVEREIGN`). | Responsive layouts for non-Fire Android devices and portrait/phone form factors. |

---

## 4. ASTRA MOBILE (VANGUARD PWA) Missing Applications

| Missing / Incomplete App | Current State in `deployment/mobile/web/app.js` | Remaining Work |
| :--- | :--- | :--- |
| **Mobile VOICE** | `renderAstra()` (`voice` route) only supports typed text commands (`POST /mobile-api/terminal/command`). | Implement foreground Safari microphone capture (`MediaRecorder`), STT transcription, and TTS spoken reply playback. |
| **Mobile MUSIC** | `renderEntertainment()` only streams **Loveline** and **NASA Space Radio**. | Integrate **Music Assistant**, **YouTube Music**, album/track artwork, and **audio output selection**. |
| **Mobile GLOBAL SENTINEL** | Single-camera live stream + sound-triggered takeover exist. | Implement multi-camera monitoring profiles (`NURSERY`, `SURVEILLANCE`, `GUARDIAN`), motion/person detection modes, and cross-room alert orchestration. |
| **Mobile NEXUS Sub-Views** | `renderDock()` defines `Overview`, `Incidents`, `Status`, and `Alerts` tabs, but all route to `renderNexusHome()`. | Build dedicated `Status` (service/dispatcher health) and `Alerts` (editable notification preferences & quiet hours) views. |

---

## 5. NEXUS 3.0 APEX (`astra_core/nexus_web/`) Queued Applications & Consoles

Per `docs/nexus-master-specification.md` and `docs/backlog.md` (Phase G `security-sentinel` is already implemented in `nexus_ops.js`):

| Phase | Queued Application / Console | Remaining Work |
| :--- | :--- | :--- |
| **Phase E (Partial)** | **Deep Media Consoles** | Build dedicated interactive consoles for **Lidarr**, **Maintainerr**, **Gluetun**, and **Music Assistant** (Sonarr/Radarr/Prowlarr/qBit/Autonomy are already live). |
| **Phase F (Queued)** | **Signed Core → Terminal Remote Protocol** | Implement signed remote navigation, screenshot capture, and APK push from NEXUS to `ATLAS`/`SOVEREIGN`. |
| **Phase H (Queued)** | **Infrastructure & Network Dashboards** | Build cross-host **Docker broker lifecycle actions**, **Synology DSM/SMART/RAID telemetry**, **Storage Growth Intelligence** (disk growth trends), and **Network Command Center** (TP-Link Deco XE75 Pro mesh + TL-SG105E switches from `docs/backlog.md`). |
| **Phase I & J (Queued)** | **Config Editor & Backup/Compliance** | Build **Allowlisted Config Editor**, close **Backup Gaps** (`FILES` `*arr`/Mobile/Plex history), and complete **WCAG 2.2 AA & Security Sign-off**. |
