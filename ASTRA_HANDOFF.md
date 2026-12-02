# ASTRA development handoff

Status as of December 1, 2026 (20:00 CST), America/Chicago. **Build 84 (`c52ea90`) is deployed to ASTRA-CORE (`20261202T014501Z-WGJ6EL`), ATLAS (`R5GL94WRD1D`), and SOVEREIGN (`G001KT0614320R44`) — both tablets confirmed on build 84 via ADB.** All 67 targeted regression tests passed in `1.31s`. See `DEPLOYMENT_STATUS.md`, `KNOWN_ISSUES.md`, `MASTER_ROADMAP.md`, and `CHANGELOG.md` for current tracking.

## Identity and topology

**ASTRA** (*Autonomous System for Telemetry, Reasoning, and Action*) is a native household terminal for voice and typed assistance, home control, camera monitoring, and entertainment. **NEXUS** is its web-based administration and operations console. The Mac is a development device and an optional NEXUS client. Production must operate with the Mac offline.

The working source tree is `~/Astra` (Git `main` branch, `origin` configured for `https://github.com/svanlan/astra-core.git`). Target release in `CMakeLists.txt` is **v0.8.5, Android `QT_ANDROID_VERSION_CODE 84`**. Follow [AGENTS.md](AGENTS.md) and [README.md](README.md). The client uses C++ with CMake, Qt Quick/QML, Qt Multimedia, and Java Android bridges (Qt 6.12). Core uses Python, FastAPI/Uvicorn, SQLite, HTTP and event streams. NEXUS uses HTML, CSS and JavaScript served by Core.

| Host | Role and verified baseline |
|---|---|
| ASTRA-CORE | Ubuntu at `192.168.68.85:8765`. Latest release installed with Python 3.14 and the Ubuntu Core profile. Exact OS point release and CPU SKU unverified. Root NVMe filesystem 468 GiB, about 45 GiB used and 400 GiB available after cleanup. Runs Core, local Ollama fallback, speech, backup and the host watchdog. |
| ASTRA-2 | Ubuntu at `192.168.68.81`, SSH user `astra-2`, hostname `astra-2-Predator-PH315-51`. GTX 1060 with 6 GiB VRAM, about 15 GiB RAM and a 233 GiB root filesystem. Ollama serves the GPU model on port 11434. Runs the fullscreen Chromium NEXUS kiosk, SSH forwarding and authoritative ASTRA-2 watchdog history. Exact Ubuntu version unverified. |
| FILES | Synology DS923+ at `192.168.68.83`. Runs Plex on 32400 and hosts encrypted backups. Media services include Sonarr, Radarr, Prowlarr, Gluetun and qBittorrent. Confirm DSM version, mount paths and individual service placement from authorized host records. |
| ATLAS | Samsung Galaxy Tab A11+ SM-X230, Android 16, TFT LCD. USB ADB serial `R5GL94WRD1D` on the Mac. ASTRA is its Android Home app and was verified launching after unlock on reboot. |
| SOVEREIGN | Fire HD 10 KFTRWI, Android 9, IPS LCD. USB ADB serial `G001KT0614320R44`, previously connected to ASTRA-2. Android 9 lacks the Android 10 thermal listener used by ATLAS. |

Core service configuration is root-owned at `/etc/astra/astra-core.env`. Code uses `/opt/astra/current` and versioned `/opt/astra/releases`. Persistent service data lives in `/var/lib/astra`. The NEXUS loopback origin is [http://127.0.0.1:8766/nexus](http://127.0.0.1:8766/nexus) on ASTRA-2. Its systemd user tunnel forwards to Core independently of the Mac. A Mac loopback URL requires its own tunnel. Tablets connect directly to Core over the LAN.

## Source map

| Area | Start here |
|---|---|
| App composition, routes and theme | [Main.qml](Main.qml), [main.cpp](main.cpp), [CMakeLists.txt](CMakeLists.txt), [screens](screens), [components](components), [theme](theme) |
| Device native integration | [Android manifest](android/AndroidManifest.xml), [Java bridges](android/src/org/astra/terminal), [display settings](screens/DisplaySettings.qml) |
| Wake word, capture and Core client | [voice](voice), especially [WakeWordEngine](voice/WakeWordEngine.cpp), [HandsFreeController](voice/HandsFreeController.cpp), [VoiceController](voice/VoiceController.cpp) and [CoreClient](voice/CoreClient.cpp) |
| Core and speech | [api.py](astra_core/api.py), [config.py](astra_core/config.py), [engines.py](astra_core/engines.py), [voice_worker.py](astra_core/voice_worker.py), [voice_arbitration.py](astra_core/voice_arbitration.py) |
| Inference and data | [intelligence.py](astra_core/intelligence.py), [providers.py](astra_core/providers.py), [conversation.py](astra_core/conversation.py), [memory.py](astra_core/memory.py), [memory_schema.py](astra_core/memory_schema.py), [state.py](astra_core/state.py) |
| NEXUS and admin data | [nexus.py](astra_core/nexus.py), [nexus_web](astra_core/nexus_web), [nexus_admin.py](astra_core/nexus_admin.py) for auth, Personality Lab, Knowledge Library and settings schema |
| Home and cameras | [home](astra_core/home), especially [client](astra_core/home/client.py), [lighting](astra_core/home/lighting.py), [camera APIs](astra_core/home/cameras.py) and [Tapo relay](astra_core/home/tapo_relay.py), plus [CamerasScreen](screens/CamerasScreen.qml) |
| Cinema and media | [plex.py](astra_core/plex.py), [media.py](astra_core/media.py), [cinema_discovery.py](astra_core/cinema_discovery.py), [CinemaPlayback](screens/CinemaPlayback.qml), [media](media), [nexus_media.py](astra_core/nexus_media.py), [infrastructure.py](astra_core/infrastructure.py) |
| Vault, adult feature | [nexus_vault.py](astra_core/nexus_vault.py), [vault.py](astra_core/vault.py), [adult_browser.py](astra_core/adult_browser.py), [AdultBrowser.java](android/src/org/astra/terminal/AdultBrowser.java) |
| Recovery, telemetry and backup | [nexus_recovery.py](astra_core/nexus_recovery.py), [Recovery Library](deployment/recovery), [watchdogs](deployment/recovery/watchdogs), [nexus_backup.py](astra_core/nexus_backup.py), [backup broker and coverage](deployment/ubuntu/nexus-backup) |
| Deployment and tests | [Ubuntu deployment](deployment/ubuntu), [Android deployment](deployment/android), [tools](tools), [tests](tests) |

## Data flow and security boundaries

- Tablet identity uses persistent UUID and device credentials. Android Keystore protects the stored Core token. Core authenticates requests and verifies device identity for device-scoped operations. Preserve package identity and app data during updates.
- Wake word and capture run on the tablet. Core accepts WAV, runs Faster Whisper, constructs the effective personality and retrieves eligible knowledge, then routes deterministic intents or model requests. The preferred local inference target is ASTRA-2 Ollama using `qwen3:4b-instruct-2507-q4_K_M`. Core CPU fallback is configured. Provider availability and the last actual inference route are separate from configured preference.
- Core synthesizes speech via Kokoro with Bella `af_bella` configured. Audio returns to the tablet for playback. Retain the existing fallback voice. Keep prompts, audio and transcripts out of telemetry. Existing conversation memory is distinct from the planned durable episodic-memory administration.
- Home Assistant is authoritative for device state. Core owns authenticated commands, websocket events and confirmation. Preserve event tracking, bounded direct state verification and reconnect behavior. Camera feeds use existing Core proxy/relay paths. Configured Tapo RTSP sources can copy H.264 and convert G.711 A-law audio to AAC for HLS, with video-only fallback. Jensen’s confirmed sound trigger is `binary_sensor.jensen_s_room_jensens_bed_noise`. Keep the conflicting TP-Link integration disabled. Home Assistant browser WebRTC SD was observed around 1–2 seconds by the user. That result does not establish native ASTRA WebRTC support.
- Plex supplies metadata, artwork, playback and resume state via Core. Core holds the master token and owns authenticated access. Preserve direct play, transcoding when needed, and progress reporting. Tablet Cinema uses existing native playback and overlays. Avoid changes to NAS media, Plex permissions or database during app development.
- NEXUS uses the shared master-password unlock with a 30-minute admin session. Persistent device permissions and personality assignments are separate from session expiry. Family-safe is the default. Adult access must be enabled for a specific authenticated device. Voice requests do not confer administrator authorization.
- Vault entry is write-only through the administrative boundary. Use existing encrypted storage and service-scoped credential resolution. Never print secrets or put them in prompts, URLs, logs, APKs or source. Use approved restricted operations for backup and corrective actions. Keep qBittorrent attached to healthy Gluetun with its VPN isolation intact.
- Local systemd and container recovery own normal restarts. Watchdogs record bounded observations and incidents. ASTRA-2 retains its authoritative recovery SQLite database. Core receives a restricted read-only snapshot at `/run/astra-recovery-astra2.sqlite3`. Registry/runner checks, authorization, cooldown and verification govern corrective actions. Avoid duplicate recovery loops.
- Existing root-owned backup uses SQLite online snapshots, age encryption and SHA-256 verification, then publishes to FILES. Decryption keys stay offline. Coverage code includes additional NEXUS and recovery data categories. Verify each archive manifest before asserting coverage. The backup UI uses a bounded privileged broker. Keep dashboard and model processes unprivileged.

## Deployment and operational verification

Follow [build-and-push](docs/build-and-push.md), [Ubuntu operations](deployment/ubuntu/README.md), [backup and emergency restore](deployment/ubuntu/nexus-backup/README.md), and [Recovery Library](deployment/recovery/README.md).

- From the Mac workspace, run `./tools/build-and-push --deploy-only` for Core and the bundled NEXUS frontend. The workflow stages runtime files only, runs configuration and dependency checks, snapshots database state, and switches the release pointer with readiness-gated rollback. Use the existing private authentication path. Before repeating a failed deploy, inspect `readlink -f /opt/astra/current`, local readiness and the kiosk route. A post-activation diagnostic can fail briefly while the release itself remains active.
- For a normal Android build run `./tools/build-and-push`. Use the established Qt Android configuration and existing approved signing identity. Local-only verification uses `ASTRA_AUTO_DEPLOY_CORE=OFF` in a separate build. Install only with authorization. On the host with the tablet attached, run `adb devices -l`, inspect the installed package and signer, then use `adb -s SERIAL install -r APK`. Fire previously needed `--no-streaming`. Verify version code, app launch, connection and preserved identity. Never uninstall or clear data during an ordinary update.
- Inspect Core with `systemctl status astra-core`, `journalctl -u astra-core`, and `curl -fsS http://127.0.0.1:8765/ready`. On ASTRA-2, inspect `systemctl --user status astra-nexus-tunnel nexus-kiosk astra-2-watchdog.timer` and check the local NEXUS URL. Use the installed host units and the [watchdog deployment files](deployment/recovery/watchdogs) for host changes. Verify the fullscreen kiosk and fresh snapshot separately.
- Release retention uses [prune-releases.sh](deployment/ubuntu/prune-releases.sh). After a healthy deployment, preserve the five newest eligible completed releases, the active release and the explicit rollback target. Eligibility and locking exclude APKs and unrelated data. Preview before an authorized manual cleanup. See the [storage recovery procedure](deployment/recovery/storage.md).
- Back up through authorized NEXUS controls, verify publication, checksum and manifest. Restore only with explicit authorization and a verified pre-restore snapshot. Follow the offline decryption and isolated verification steps in the backup guide. For recovery, use the registry and documented runner in diagnostic mode before a separately authorized correction.

## Production status and gaps

| Area | Deployed or verified | Remaining |
|---|---|---|
| Core and NEXUS | Core API 0.8.5, active release `20261202T014501Z-WGJ6EL` (since Dec 1 `19:45:28 CST`, 0 restarts). Readiness and NEXUS HTTP verified. | Next major milestone: **NEXUS 3.0** redesign (independent, modern, futuristic, uncluttered left-nav admin UI) after build 84 smoke testing. |
| Storage and telemetry | Core disk `45 GB / 468 GB` (`11%`, `399 GB` free), `~3.8 GB` release storage (5 prior releases ~646 MB each), `64 MB` journals. `deploy.sh` protects active + prior release. | Multi-day storage growth trend, standalone `prune-releases.sh --preview`, and NEXUS disk-trend UI. |
| Intelligence and voice | Provider/fallback diagnostics deployed; Whisper, Bella, and GPU preference configured. | End-to-end spoken request latency correlation and NEXUS telemetry view. |
| Tablet builds and display | **Build 84** confirmed installed via ADB on both **ATLAS** and **SOVEREIGN** (upgraded from build 83). 67/67 targeted regression tests passed. | Complete critical build 84 on-device functional smoke testing on ATLAS and SOVEREIGN. |
| Home, cameras and network | Existing Home Assistant controls, Tapo video/audio relay, compact monitoring switch, and HOME redesign deployed. | On-device verification of HOME redesign & compact monitor switch; Eufy C220 (`T8506`) blocked on NAS SSH + Eufy guest Admin account. |
| Media and backups | Music ticket fix (`tests/test_music.py` 4/4 passing), fullscreen artwork, TV shuffle, native YouTube, Loveline deployed. Nightly (`03:00:45 CST`) + pre-deploy (`19:43:41 CST`, `astra-20261202T014338Z.tar.gz.age`) backups verified. | Sustained live music playback verification on tablets; full DR restoration test. |

## UI and development rules

The current tablet source of truth is [Theme.qml](theme/Theme.qml), [Main.qml](Main.qml) and the live shared controls. Use Rajdhani, graphite surfaces, amber selection, cyan telemetry, familiar left rail and compact command bar. Keep current card spacing, visible focus, accessible names, touch targets and per-device settings. NEXUS uses [nexus.css](astra_core/nexus_web/nexus.css) and the existing navigation and widgets. Treat [visual references](docs/visual-system.md) as historical context where they differ from live source. Do not reuse the original flat controls, prototype dashboard styling, slogan copy or reference art as a runtime background.

Every subsystem should expose appropriate administration and operational visibility through NEXUS. Prefer existing services, native resilience and deterministic allowlisted recovery. Record verified failure procedures where appropriate. Never allow arbitrary AI-generated privileged commands. Bound caches and history, include new persistent data in backup coverage and verify actual deployed behavior before reporting success. Use focused tests, minimal rebuilds, existing dependencies and signed in-place tablet upgrades.

## Roadmap

Near term, finish storage management and intelligence/voice verification, resolve Core network resilience, and close production verification gaps in NEXUS media, appliance/display and voice latency. Then prioritize persistent episodic memory with NEXUS administration, reminders/tasks/scheduling, weather and web intelligence, native Sonarr/Radarr and Music Assistant, broader Home Assistant and verified motion monitoring, media handoff, advanced Plex playback, Bluetooth switching, centralized terminal configuration, Observatory improvements and the [Deco dashboard backlog](docs/backlog.md). NEXUS 3.0 Unified Command Center is a separate redesign.

## Immediate continuation

**Last completed:** Build 84 (`c52ea90`) deployed to ASTRA-CORE (`20261202T014501Z-WGJ6EL`), ATLAS, and SOVEREIGN (both ADB-confirmed on build 84), with 67/67 targeted regression tests passing (`1.31s`) and pre-deploy encrypted backup verified. **Immediate next step:** Complete critical on-device functional smoke testing on ATLAS and SOVEREIGN (including sustained live music playback). **Next major milestone:** **NEXUS 3.0** — an independent, modern, futuristic, uncluttered administration interface (preserving left-hand navigation without needing to match ASTRA's retro-futuristic terminal theme).
