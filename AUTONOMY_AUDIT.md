# PROJECT AUTONOMY — Phase 1: Read-Only Architecture Audit

**Media and Indexer Reliability Update (2026-12-03):** Implemented `astra_core/media_autonomy.py` (`MediaAutonomy`) integrated with `Monitor.poll()` and `/nexus-admin/autonomy*` for continuous media profile/size/HEVC compliance, Prowlarr FlareSolverr `requestTimeout <= 60s` + CF indexer tag enforcement, 8-class indexer/dependency failure distinction, bounded `ApplicationIndexerSync` recovery, silent audit logging + rollback snapshots (`autonomy_snapshots`), and report-only download remediation candidates.

**Date:** 2026-12-03  
**Scope:** Read-only architecture audit of ASTRA (`CORE`, `CORTEX`, `NEXUS`, `TERMINAL`, `FILES`, `SENTINEL`). No production configurations, code, services, or databases were modified.

---

## 1. Existing Watchdog Services

- **What Exists:**
  - **CORE & CORTEX Independent Observation Watchdogs:** `astra-core-watchdog.timer` + `astra-core-watchdog.service` (on `CORE`) and `astra-2-watchdog.timer` + `astra-2-watchdog.service` (user unit on `CORTEX`) run every 2 minutes via `watchdog.py`, observing service states, root disk capacity (hourly samples retained 168h, thresholds `80/90/95%` or `10/5/2 GiB`), hardware/GPU metrics, and recording consecutive failures and open/closed `recovery_incidents` in SQLite (`core-recovery-history.sqlite3` and `~/.local/state/astra-recovery/recovery-history.sqlite3`).
  - **Escalation Evaluator:** `escalation.py` evaluates `watchdog_state` against `procedures.json` and `approved_automation`, applying a 240s native grace period for `nexus-tunnel` and `qbittorrent` (`FILES watchdog`), without executing automated remediation.
  - **FILES qBittorrent/Gluetun Watchdog:** `deployment/recovery/qbittorrent/watchdog.py` (`astra-qbit-watchdog.timer`) inspects `gluetun` health and `qbittorrent` container namespace (`container:<vpn_id>`), recovering only the specific Docker `ExitCode 128` (`cannot join network of a non running container`) failure up to `MAX_ATTEMPTS = 2` with `COOLDOWN = 300s`. `collect-status.py` (`astra-qbit-status.timer`) syncs status to `/run/astra-qbit-status.json` on `CORE`.
  - **CORTEX Snapshot Sync:** `astra-recovery-snapshot.timer` + `collect-astra2.sh` pulls `CORTEX`'s SQLite snapshot to `/run/astra-recovery-astra2.sqlite3` on `CORE` (marked stale after 360s).
- **What Is Missing:**
  - No watchdog or correlation for **FILES** \*arr stack (`Prowlarr`, `Radarr`, `Sonarr`, `FlareSolverr`, `AdGuard DNS`) beyond basic API/health checks in `astra_core/infrastructure.py`.
  - No distinction in `watchdog_state` between external provider/upstream failures, local \*arr exponential backoff cooldowns, DNS failures, and actual service crashes.
  - No watchdog or active health verification for **SENTINEL** (RTSP stream liveness, audio track presence, or Home Assistant noise sensor availability).
  - No automated alerting/notification channel when `recovery_incidents` opens an incident requiring administrator attention.
- **Relevant Files:**
  - `deployment/recovery/watchdogs/watchdog.py`, `deployment/recovery/watchdogs/escalation.py`
  - `deployment/recovery/watchdogs/astra-core-watchdog.{service,timer}`, `deployment/recovery/watchdogs/astra-2-watchdog.{service,timer}`
  - `deployment/recovery/watchdogs/astra-recovery-snapshot.{service,timer}`, `deployment/recovery/watchdogs/collect-astra2.sh`
  - `deployment/recovery/qbittorrent/watchdog.py`, `deployment/recovery/qbittorrent/collect-status.py`, `deployment/recovery/qbittorrent/astra-qbit-*.{service,timer}`

---

## 2. Automatic Restart Policies

- **What Exists:**
  - `astra-core.service`: `Restart=on-failure`, `RestartPreventExitStatus=2` (config/preflight error prevents restart loop), `RestartSec=5s`, `StartLimitIntervalSec=120`, `StartLimitBurst=4`, `TimeoutStopSec=45s`.
  - `astra-nexus-tunnel.service` (on `CORTEX`): SSH keepalive (`ServerAliveInterval 15`, `ServerAliveCountMax 2`) + systemd restart spaced >= 30s.
  - `qBittorrent` on `FILES`: bounded container start (`MAX_ATTEMPTS = 2`, `COOLDOWN = 300s`) only when `gluetun` is healthy and `ExitCode == 128`.
- **What Is Missing:**
  - No documented/audited restart policy coverage in ASTRA for `astra-kokoro.service`, `astra-nas-backup.service`, or `FILES` Docker containers (`prowlarr`, `radarr`, `sonarr`, `flaresolverr`, `plex`, `homeassistant`).
  - No guard preventing `astra-core` or container restarts when an upstream dependency (e.g., `Home Assistant` or `CORTEX` Ollama) is temporarily offline.
- **Relevant Files:**
  - `deployment/ubuntu/astra-core.service`
  - `deployment/recovery/nexus/astra-nexus-tunnel.service`, `deployment/recovery/nexus/recover.sh`
  - `deployment/recovery/qbittorrent/watchdog.py`

---

## 3. Recovery Library Procedures

- **What Exists:**
  - Fixed catalog in `deployment/recovery/procedures.json` (16 procedures: `nexus`, `core`, `inference`, `ollama`, `fallback`, `home-assistant`, `tapo`, `plex`, `files`, `backup`, `tablets`, `sonarr`, `radarr`, `prowlarr`, `qbittorrent`, `music-assistant`) validated by strict schema in `deployment/recovery/runner.py`.
  - `runner.py` supports `list`, `diagnose`, and `recover --confirm` with `fcntl.flock` serialization, cooldown tracking in `recovery-history.sqlite3`, and operator check (`astra-2` non-root user with active D-Bus session).
  - Only `nexus` (`action: "nexus-restart"`) and `qbittorrent` (`action: "files-watchdog"`) have `auto: true`; all others are diagnostic-only (`action: null`).
  - `astra_core/nexus_recovery.py` exposes `GET /nexus-admin/recovery`, `PUT /nexus-admin/recovery/maintenance/{service}`, `PUT /nexus-admin/recovery/settings`, `PUT /nexus-admin/recovery/storage-thresholds`, and `POST /nexus-admin/recovery/diagnose/{procedure}` (which delegates `plex` to `plex_health()` and media apps to `Monitor.test()`). `POST /nexus-admin/recovery/execute/{procedure}` intentionally returns `403 local_recovery_only`.
- **What Is Missing:**
  - No `procedures.json` entries or `PROBES` for `flaresolverr`, `adguard-dns`, `gluetun` (independent of `qbittorrent`), or `sentinel` (Tapo RTSP + HA noise sensor).
  - `nexus-admin/recovery/diagnose/{procedure}` returns `409 local_diagnostics_only` for `core`, `inference`, `ollama`, `home-assistant`, `tapo`, `files`, `backup`, and `tablets` instead of surfacing Core-side diagnostic details.
  - No bounded, authorized recovery actions for safe, non-destructive tasks (e.g., triggering Prowlarr `ApplicationIndexerSync` or clearing stale \*arr backoff only after FlareSolverr/DNS verify healthy).
- **Relevant Files:**
  - `deployment/recovery/procedures.json`, `deployment/recovery/runner.py`, `deployment/recovery/README.md`
  - `astra_core/nexus_recovery.py`

---

## 4. Service Startup Mechanisms

- **What Exists:**
  - `astra_core/__main__.py` parses `--check-config`, `--check-ready`, `--diagnostics`, validates environment & SQLite writability via `operations.py`, then starts `uvicorn` (`limit_concurrency=16`, `timeout_keep_alive=5`, `timeout_graceful_shutdown=30`).
  - `astra-core.service` runs `ExecStartPre=... --check-config` before `ExecStart` and enforces strict sandboxing (`NoNewPrivileges=yes`, `PrivateTmp=yes`, `ProtectSystem=strict`, `StateDirectory=astra`, `UMask=0077`).
  - `api.py` `lifespan` starts `lighting.start()` (Home Assistant WebSocket event listener) and `app.state.infrastructure.poll()` (180s background service poller), and cleanly cancels/closes them plus `music_shutdown()` on exit.
- **What Is Missing:**
  - `astra-core` startup does not pre-warm or verify `TapoRelay` / `SENTINEL` camera health on boot; cameras are only discovered on demand via `/v1/cameras`.
  - No startup self-check of `/run/astra-qbit-status.json` staleness or `tapo-rtsp.json` reachability.
- **Relevant Files:**
  - `astra_core/__main__.py`, `astra_core/operations.py`, `astra_core/api.py`
  - `deployment/ubuntu/astra-core.service`, `deployment/ubuntu/install.sh`

---

## 5. Subsystem Dependencies

- **What Exists (Observed Dependency Graph):**
  - `CORE` (`192.168.68.85:8765`) depends on:
    - Local SQLite (`conversations.sqlite3`, `nexus-admin.sqlite3`, `core-recovery-history.sqlite3`) + systemd `CREDENTIALS_DIRECTORY` (`astra-vault-key`, `aegis-home-assistant`).
    - `CORTEX` (`192.168.68.81:11434`) for primary GPU Ollama inference (with local CPU fallback).
    - `FILES` (`192.168.68.83`) for Home Assistant (`:8123`), Plex (`:32400`), Music Assistant (`:8095`), Radarr (`:7878`), Sonarr (`:8989`), Prowlarr (`:9696`), qBittorrent (`:8080`).
    - `Tapo Cameras` (`192.168.68.107`, `192.168.68.67`) directly via RTSP (`tapo-rtsp.json`) **and** via Home Assistant (`:8123`) for `binary_sensor.jensen_s_room_jensens_bed_noise`.
  - Inside `FILES`:
    - `qBittorrent` depends on `Gluetun` (`network_mode: container:<gluetun_id>`).
    - `Radarr` & `Sonarr` depend on `qBittorrent` (download client) and `Prowlarr` (Torznab indexers).
    - `Prowlarr` depends on `FlareSolverr` (`:8191`) for Cloudflare-protected indexers (`ExtraTorrent.st`, `EZTV`, `Uindex`, and now `YTS`) and `AdGuard Home` (`:80` / `:53`) for DNS.
- **What Is Missing:**
  - Explicit dependency modeling in `astra_core/infrastructure.py` (`Monitor` polls `SERVICES` flatly with no parent-child dependency awareness; e.g., when `Gluetun` is down, `qBittorrent` is reported as offline without linking `Prowlarr`/`Radarr`/`Sonarr` impact, and when `FlareSolverr` or `DNS` fails, `Prowlarr`/`Radarr`/`Sonarr` indexers are flagged individually without root-cause attribution).
- **Relevant Files:**
  - `astra_core/infrastructure.py`, `astra_core/downloads.py`, `astra_core/home/cameras.py`, `astra_core/home/lighting.py`
  - `FILES_MEDIA_MAINTENANCE_REPORT.md`

---

## 6. Failure Isolation

**Task 4:** CORE raises the shared Uvicorn admission limit to 64 and releases waiting camera polls before Uvicorn drains active requests. A shutdown release returns the existing `{"activity": false}` shape and does not deliver a detection. This is capacity mitigation. Heavy traffic, slow upstreams and the shared worker can still affect SENTINEL. A local Uvicorn regression verified readiness and graceful camera poll completion with 17 concurrent streams and two waiting polls.

- **What Exists:**
  - `astra_core/api.py` uses dedicated `asyncio.Lock` gates (`speech_gate`, `synthesis_gate`) and `asyncio.shield` so disconnected STT/TTS HTTP clients do not corrupt native inference threads.
  - `astra_core/music.py` bounds tickets (`MAX_TICKETS = 512`, `MAX_TICKETS_PER_TERMINAL = 8`), active streams (`MAX_ACTIVE_STREAMS = 16`, `4` per terminal), and caches (`art_cache` 256, `stream_cache` 128).
  - `astra_core/home/tapo_relay.py` isolates RTSP-to-HLS muxing per camera in daemon threads (`MAX_RELAYS = 4`, `IDLE_SECONDS = 20`), keeping FFmpeg/PyAV errors isolated from FastAPI.
  - `TERMINAL` (`Main.qml`) wraps entertainment suspension/restoration (`cinema`, `media`) in `try/catch` so entertainment failures cannot block `SENTINEL` camera takeover.
- **What Is Missing:**
  - **Historical Task 4 finding:** Uvicorn ran with `limit_concurrency=16`; each armed tablet holds a long-poll `GET /v1/cameras/listen/{entity}` (18s timeout) open, consuming 2 of 16 concurrency slots continuously (`ATLAS` + `SOVEREIGN`). If multiple HLS/music streams or stalled upstream requests occur simultaneously, `limit_concurrency=16` risks starving **SENTINEL**'s long-poll or HLS requests.
  - `infrastructure.py` `Monitor.inspect()` uses a single shared `18s` timeout per service; no per-subsystem circuit breaker exists for slow upstreams.
- **Relevant Files:**
  - `astra_core/__main__.py`, `astra_core/api.py`, `astra_core/music.py`, `astra_core/home/tapo_relay.py`, `astra_core/infrastructure.py`
  - `Main.qml`

---

## 7. SENTINEL Dependencies

**Task 3 update (December 3):** The camera inventory now includes independent configured, reachability, video and sound observations. RTSP readiness comes from the existing relay opening its source and producing fresh HLS. Inventory starts no health-only streams. The Home Assistant state read and existing event subscription supply the sound observation. Relay samples expire after 12 seconds and sound snapshots after 30 seconds. An idle camera can be unknown. Home Assistant proxy video has no direct stream verification. An RTSP open failure means the RTSP source was unavailable and does not identify the underlying network or authentication cause. Six camera tests passed. Event delivery and tablet behavior were outside this change.


- **What Exists:**
  - **Video stream:** `astra_core/home/cameras.py` + `tapo_relay.py` reads RTSP credentials from `/var/lib/astra/tapo-rtsp.json` (`tapo_config.py`) and muxes H.264 + AAC into local HLS (`/v1/cameras/hls/{ticket}/playlist.m3u8`).
  - **Sound trigger:** `cameras.py` registers `lighting.camera_activity` on `Lighting.event()` (`lighting.py`), listening for Home Assistant WebSocket `state_changed` events on `binary_sensor.jensen_s_room_jensens_bed_noise` (`old == "off"` and `new == "on"`).
  - **Client:** `CoreClient::listenForCameraSound()` long-polls `/v1/cameras/listen/{entity}` (18s server timeout, 24s client timeout, exponential retry 1s–30s); `Main.qml` `onCameraSoundDetected` opens `LiveCameraView.qml` fullscreen and calls `CoreClient::setMonitorVolume(true)`.
- **What Is Missing (Critical Reliability Gaps):**
  - **Historical finding (addressed in Task 3): Hardcoded `"online": True`:** `cameras.py` `inventory()` sets `"online": True, "stream": True` for every entry in `tapo-rtsp.json` without verifying RTSP reachability, frame freshness, or audio track presence.
  - **Single point of failure on Home Assistant noise sensor:** If Home Assistant's Tapo integration loses the camera (e.g., IP change or `unavailable` state) or the sensor is already `on`/`unknown`, `camera_activity` (`old == "off" and new == "on"`) silently never triggers while `TERMINAL` still displays `Listening for sound`.
  - **Long-poll gap:** Between `/v1/cameras/listen/{entity}` returning `{"activity": false}` at 18s and the client re-subscribing, `waiting[terminal]` is empty and events are not buffered.
  - **No audible/visual failure alarm on TERMINAL:** If `m_cameraListenerReady` drops persistently or RTSP fails while `cameraMonitoring` is armed, `TERMINAL` only updates small status text in Settings without a prominent visual/audible alert.
- **Relevant Files:**
  - `astra_core/home/cameras.py`, `astra_core/home/lighting.py`, `astra_core/home/tapo_config.py`, `astra_core/home/tapo_relay.py`
  - `voice/CoreClient.cpp`, `components/LiveCameraView.qml`, `Main.qml`

---

## 8. Existing Health Probes

- **What Exists:**
  - `GET /health` (`{"status": "ok"}`), `GET /ready` (checks SQLite `check_storage()`), `GET /version` in `astra_core/api.py`.
  - `deployment/ubuntu/healthcheck.sh` (`--config`, `--dependencies`, `--diagnostics` via `operations.py`).
  - `astra_core/infrastructure.py` `Monitor`: polls `sonarr`, `radarr`, `prowlarr`, `qbittorrent`, `music-assistant` every 180s (plus `plex` via `plex_health()`), checks `/system/status`, `/health`, `/diskspace` (`< 1 GiB` warning), and `/run/astra-qbit-status.json` (150s freshness window).
  - `GET /v1/music/diagnostics` (ticket/stream counts).
  - `deployment/recovery/watchdogs/watchdog.py` (`observe("core")` and `observe("astra-2")`).
- **What Is Missing:**
  - `Monitor.inspect()` intentionally redacts raw `/health` notices into generic buckets (`"Warning: Indexer health notice."`), discarding which specific indexer, cooldown timestamp, or download client failed—blocking root-cause correlation in NEXUS.
  - No health probes for **FlareSolverr** (`:8191`), **AdGuard Home / DNS**, **SENTINEL** RTSP/HA noise sensor health, or \*arr local indexer backoff state.
- **Relevant Files:**
  - `astra_core/api.py`, `astra_core/operations.py`, `astra_core/infrastructure.py`, `astra_core/plex.py`, `astra_core/music.py`
  - `deployment/ubuntu/healthcheck.sh`, `deployment/recovery/watchdogs/watchdog.py`

---

## 9. Deployment Retention

- **What Exists:**
  - `deployment/ubuntu/prune-releases.sh` (`ASTRA_RELEASES_KEEP=5` default, bounded `3..50`), invoked automatically by `deploy.sh` after `--check-ready` passes (`prune_releases --apply "$prior"`).
  - Protects both `current` symlink target and explicit `$prior` rollback target, skips non-matching/unverified/mounted directories, and supports `--preview` and `--apply`.
  - `astra_core/nexus.py` `release_summary()` exposes active and up to 12 retained releases to NEXUS.
- **What Is Missing:**
  - `deploy.sh` runs retention on `CORE`, but `prune-releases.sh --preview` live verification and multi-day storage trend confirmation remain open (`VER-03` in `KNOWN_ISSUES.md`).
  - No retention/pruning visibility for `FILES` media/download staging or `/var/lib/astra/backups` local archive count.
- **Relevant Files:**
  - `deployment/ubuntu/deploy.sh`, `deployment/ubuntu/prune-releases.sh`, `deployment/recovery/storage.md`
  - `astra_core/nexus.py`, `astra_core/nexus_web/nexus_admin_views.js`

---

## 10. Rollback Capabilities

- **What Exists:**
  - **Code/Release Rollback (`deploy.sh`):** Stops `astra-core`, runs online SQLite backup via `astra_core.state backup` before switching `current`, and automatically restores `$prior` symlink + restarts `astra-core` if `--check-config` or `--check-ready` fails.
  - **Database Backup & Offline Restore (`astra_core/state.py`, `restore.sh`):** Atomic SQLite online backup with `PRAGMA integrity_check` + `PRAGMA foreign_key_check`, and `restore.sh` (refuses while `astra-core` is active, snapshots current DB to `before-restore-*.sqlite3` before replacing).
  - **Encrypted NAS Backups (`nexus_backup.py`, `astra-nas-backup.service`):** Nightly + pre-deploy `.tar.gz.age` archives with status/start/verify via `/run/astra-nexus-backup.sock`.
  - **NEXUS Personality Rollback:** Revisioned personality history with `POST /nexus-admin/personality/rollback`.
  - **Media Stack Config Backup:** Pre-maintenance Radarr/Sonarr snapshot saved on `CORE` at `/tmp/arr_backup_1796309571.json`.
- **What Is Missing:**
  - Isolated end-to-end DR restore test from `.tar.gz.age` has not been executed (`VER-04`).
  - Manual/scripted release rollback (`select_release <prior>`) is embedded in `deploy.sh` rather than exposed as a standalone documented `rollback.sh` command.
- **Relevant Files:**
  - `deployment/ubuntu/deploy.sh`, `deployment/ubuntu/restore.sh`, `deployment/ubuntu/backup.sh`
  - `astra_core/state.py`, `astra_core/nexus_backup.py`, `astra_core/nexus_admin.py`

---

## 11. Existing NEXUS Diagnostic Functionality

- **What Exists:**
  - **NEXUS 3.0: APEX UI (`astra_core/nexus_web/`):** Overview KPIs, `1h/24h/7d` telemetry trends, interactive topology, Integrations (Home Automation, Music & Media Diagnostics, Media Management, Monitor Intervals), Recovery Center (host watchdogs, open/closed incidents, failure & storage thresholds, maintenance toggles, diagnostic procedure runner), Backup/Storage/Releases, Remote Terminal (`127.0.0.1:8767`), and Activity & Audit.
  - **Backend APIs:** `/nexus-api/status`, `/nexus-api/aegis`, `/nexus-admin/recovery*`, `/nexus-admin/infrastructure*`, `/nexus-admin/vault*`, `/nexus-admin/backup*`, `/nexus-admin/media/*`, `/nexus-admin/audit`.
- **What Is Missing:**
  - No **NEXUS Incident Center** classification distinguishing `Application unavailable`, `API unhealthy`, `Indexer unavailable`, `Indexer cooldown active`, `Authentication failure`, `DNS failure`, `Shared dependency failure`, `Download client unavailable`, `VPN protection unavailable`, `Configuration conflict`, and `Storage capacity issue` (as specified in `FILES_MEDIA_MAINTENANCE_REPORT.md` Section 12).
  - `Monitor.inspect()` does not surface sanitized per-indexer failure details, cooldown expiry timestamps, or FlareSolverr/DNS dependency status to NEXUS.
  - Live `CORE` deployment is still on `20261202T014501Z-WGJ6EL` while NEXUS 3.0 changes in `~/Astra` await deploy/kiosk verification (`TD-04`).
- **Relevant Files:**
  - `astra_core/nexus.py`, `astra_core/nexus_admin.py`, `astra_core/nexus_recovery.py`, `astra_core/nexus_media.py`, `astra_core/infrastructure.py`
  - `astra_core/nexus_web/index.html`, `astra_core/nexus_web/nexus.js`, `astra_core/nexus_web/nexus_admin_views.js`

---

## 12. Prioritized Implementation Plan for Codex

Execute in order; each task is small, independently testable, and preserves all working `SENTINEL` and VPN protections.

1. **Task 1 — Harden SENTINEL Health, RTSP Verification & Terminal Failure Alerts (P0)**
   - **Files:** `astra_core/home/cameras.py`, `astra_core/home/tapo_relay.py`, `voice/CoreClient.cpp`, `components/LiveCameraView.qml`, `Main.qml`.
   - **Scope:** Replace hardcoded `"online": True` in `cameras.py` with real RTSP/relay health + HA noise sensor state; buffer sound events for 5s across the 18s `/v1/cameras/listen` boundary; add prominent visual + audible alert on `TERMINAL` when armed monitoring persistently fails; add regression tests in `tests/`.
   - **Test:** `pytest` unit tests for sensor transitions/poll-gap buffering + on-device **ATLAS** verification before **SOVEREIGN**.

2. **Task 2 — Raise `uvicorn` Concurrency & Isolate Long-Poll Slots (P0)**
   - **Files:** `astra_core/__main__.py`.
   - **Scope:** Review and increase `limit_concurrency` (e.g., `16` -> `64`) so armed tablet `/v1/cameras/listen` long-polls and HLS/music streams cannot starve each other.
   - **Test:** `pytest` + `astra_core --check-config` / `--check-ready`.

3. **Task 3 — Enrich `Monitor.inspect()` with Sanitized Root-Cause Signals & Shared Dependencies (P1)**
   - **Files:** `astra_core/infrastructure.py`, `astra_core/nexus_recovery.py`.
   - **Scope:** Add read-only probes for `FlareSolverr` (`:8191`) and `AdGuard/DNS`; extend `Monitor.inspect()` for `prowlarr`, `radarr`, `sonarr`, and `qbittorrent` to emit structured, secret-free incident classifications (`Indexer unavailable` vs. `Indexer cooldown active` with cooldown expiry, `Authentication failure`, `Shared dependency failure`, `VPN protection unavailable`, `Configuration conflict`).
   - **Test:** `pytest` with mocked HTTP responses covering Prowlarr healthy + Radarr/Sonarr cooldown, FlareSolverr down, and qBittorrent `403`.

4. **Task 4 — Expand Recovery Library Catalog & Safe Bounded Diagnostics (P1)**
   - **Files:** `deployment/recovery/procedures.json`, `deployment/recovery/runner.py`, `astra_core/nexus_recovery.py`.
   - **Scope:** Add diagnostic entries for `flaresolverr`, `adguard-dns`, `gluetun`, and `sentinel`; allow `POST /nexus-admin/recovery/diagnose/{procedure}` to return Core-observed diagnostics for `core`, `ollama`, `home-assistant`, and `sentinel` without triggering restarts.
   - **Test:** `python3 deployment/recovery/runner.py list` + `pytest` on `/nexus-admin/recovery/diagnose/*`.

5. **Task 5 — Surface Incident Classifications & Dependency Status in NEXUS Incident Center (P1)**
   - **Files:** `astra_core/nexus_web/nexus_admin_views.js`, `astra_core/nexus_web/nexus.js`.
   - **Scope:** Display the structured incident payload (`observed_failure`, `component`, `timestamp`, `last_success`, `sanitized_error`, `dependency_status`, `recovery_eligible`, `recovery_attempts`, `admin_action_required`) in Recovery Center.
   - **Test:** Deploy to `CORE` and verify rendering in `NEXUS` (`127.0.0.1:8766/nexus`) and `CORTEX` kiosk.

6. **Task 6 — Verify Deployment Retention & Isolated DR Restore (P2)**
   - **Files:** `deployment/ubuntu/prune-releases.sh`, `deployment/ubuntu/restore.sh`.
   - **Scope:** Run `prune-releases.sh --preview` on `CORE` and perform a controlled, offline DR restore test of `astra-20261202T014338Z.tar.gz.age` into an isolated temporary directory; document standalone `rollback.sh` if needed.
   - **Test:** `astra_core.state verify` passes on restored SQLite DBs without touching live `/var/lib/astra`.

---

## CORE Concurrency

### 1. Long-Polling & Long-Lived Streaming Endpoints
- **Long-polling:** `GET /v1/cameras/listen/{entity}` (`astra_core/home/cameras.py`) holds the HTTP request open for up to `18s` (`asyncio.wait(..., timeout=18)`) waiting for `pending.wait()` or `request.receive()` disconnect, and is immediately re-issued (`m_cameraListenerRetry.start(0)`) by every armed terminal.
- **Long-lived HTTP streaming (`StreamingResponse`):**
  - `POST /v1/ai/turn/stream` (`astra_core/conversation.py`) — NDJSON LLM token stream.
  - `GET /v1/music/stream/{ticket}` (`astra_core/music.py`) — continuous audio/Loveline Icecast proxy (`MAX_ACTIVE_STREAMS = 16`, `4` per terminal).
  - `GET /v1/media/plex/stream/{ticket}` (`astra_core/media.py`) — Plex video/audio proxy.
  - `GET /v1/youtube/stream/{ticket}` (`astra_core/youtube.py`) — YouTube video/audio proxy.
  - Note: `GET /v1/cameras/hls/{ticket}/{resource:path}` (`cameras.py`) serves short-lived `.m3u8` / `.ts` / `.m4s` segments (`Response`), not a single persistent stream, though `LiveCameraView.qml` polls it continuously while live.

### 2. Normal Concurrent Connections per TERMINAL
- Each `CoreClient` instance uses a single `QNetworkAccessManager` (`voice/CoreClient.h`), which maintains up to **6** persistent HTTP/1.1 keep-alive connections per host (`CORE` `:8765`), plus Qt `MediaPlayer` connections for HLS/music/Plex streams:
  - **Idle armed terminal:** `1` continuous `/v1/cameras/listen/{entity}` long-poll + `1–3` keep-alive/HLS connections (`ss -tnp` on `CORE` at idle showed **ATLAS** holding `4 ESTAB` + `1 FIN-WAIT-2`, **SOVEREIGN** holding `1 ESTAB`, and loopback **NEXUS**/watchdog holding `2 ESTAB` = `7` active connections at idle).
  - **Active browsing/playback:** `observationImage` allows up to `8` queued/concurrent fetches (`CoreClientObservatory.cpp`), `startNextMusicArt` allows up to `6` concurrent fetches, `LiveCameraView` fetches HLS `.m3u8`/`.ts`, `refreshHome` polls `/v1/home` every `5s` when visible, and `MediaPlayer` holds `1` stream. Across `ATLAS` + `SOVEREIGN` + `NEXUS` (`5s` polling) + `watchdog.py` (`2m` polling), concurrent connections/tasks routinely spike into the `12–18+` range.

### 3. Shared Concurrency Budget & Live Evidence of Exhaustion
- **Shared budget:** `astra_core/__main__.py` launches `uvicorn.run(..., limit_concurrency=16, timeout_keep_alive=5, timeout_graceful_shutdown=30)`. In `uvicorn`, `limit_concurrency` gates **all** endpoints globally (long-polls, HLS/music/Plex streams, artwork fetches, API calls, health probes, and NEXUS loopback traffic) against a single `16`-slot ceiling, immediately rejecting excess requests with `HTTP 503`.
- **Confirmed rejections in CORE logs:** `journalctl -u astra-core` recorded **5 consecutive `WARNING: Exceeded concurrency limit.` rejections** at `Dec 02 08:18:50` (`PID 149951`), as well as `ERROR: Cancel 1 running task(s), timeout graceful shutdown exceeded` during service restarts (`Dec 02 09:32:58` and `11:06:38`) from held long-poll/stream tasks.

### 4. Impact on SENTINEL & Multi-Terminal Scalability
- **SENTINEL impact:** Because `/v1/cameras/listen/{entity}` shares the global `limit_concurrency=16` pool, a burst of artwork/HLS/music/Plex requests (or a stalled upstream proxy) can cause `uvicorn` to reject SENTINEL's `/v1/cameras/listen/{entity}` reconnect or `/v1/cameras/play/{entity}` / `/v1/cameras/hls/...` segment fetch with `HTTP 503`. `CoreClient::listenForCameraSound()` then backs off exponentially (`1s -> 2s -> 4s ... -> 30s`), leaving `m_cameraListenerReady = false` (`Armed · connecting`) and delaying sound-alert delivery.
- **Scalability:** With `2` tablets + `NEXUS`, idle baseline is already ~`7 / 16` (`44%`). Adding `1–2` more terminals or concurrent Plex/YouTube/Music streams + artwork loads will regularly saturate `16` and trigger `503` rejections.

### 5. Comparison of Architectural Corrections (Smallest Safe Fix)
- **Option A — Unlimited concurrency (`limit_concurrency=None`):** **Rejected.** Unbounded concurrency risks memory/FD exhaustion from stalled upstream proxies or runaway clients.
- **Option B — Bounded concurrency increase + keep-alive tuning (Smallest Safe Correction):**
  - Raise `limit_concurrency` from `16` to a bounded `64` (matching realistic `2–4` terminals × `6` `QNetworkAccessManager` sockets + active streams + NEXUS/watchdogs, while still protecting `CORE` from unbounded load) and keep `timeout_keep_alive=5`.
  - Optionally add a small per-app concurrency/rate guard on heavy media/artwork endpoints if needed later, and ensure `cameras.py` `/v1/cameras/listen` cancels cleanly on shutdown (`lifespan` shutdown event) so `uvicorn` exits without hitting `timeout_graceful_shutdown=30`.
- **Option C — Asynchronous event delivery (WebSocket / SSE push) or dedicated listener port:**
  - Moving `CoreClient` + `cameras.py` to WebSocket/SSE or a separate `uvicorn` worker/port eliminates 18s long-poll churn, but requires coordinated changes across `CoreClient.cpp`, `cameras.py`, `systemd`, and `NEXUS` tunnel/firewall rules—larger blast radius than Option B and unnecessary before `limit_concurrency` is raised from `16` to `64`.
- **Recommended path:** Apply **Option B** first (`limit_concurrency=64` in `astra_core/__main__.py` + clean shutdown signal for `waiting` listeners in `astra_core/home/cameras.py`), then consider WebSocket/SSE push only if terminal count grows beyond `4–6` devices.

### 6. Relevant Files & Targeted Regression Tests
- **Source / Config Files:** `astra_core/__main__.py` (`uvicorn.run` `limit_concurrency=16`), `astra_core/home/cameras.py` (`/v1/cameras/listen/{entity}`, `/v1/cameras/hls/...`), `astra_core/api.py` (`lifespan`), `voice/CoreClient.cpp` (`listenForCameraSound`, `QNetworkAccessManager`), `voice/CoreClientObservatory.cpp` (artwork/media concurrency caps), `deployment/ubuntu/astra-core.service` (`TimeoutStopSec=45s`).
- **Targeted Regression Tests:** `tests/test_cameras.py` (long-poll behavior + concurrent listeners), `tests/test_core_api.py` (Core API readiness/concurrency), `tests/test_music.py` (`MAX_ACTIVE_STREAMS` / `MAX_TICKETS` bounds), `tests/test_streaming_voice.py` (concurrent voice/stream handling).

---

## SENTINEL Event Delivery

**Task 6 warning states:** TERMINAL now distinguishes disarmed, listening, reconnecting, degraded, unavailable and unknown/stale. The persistent visual warning and one delayed notification use existing health data and listener results. No new server or detection mechanism was added. Failure transitions and notification suppression were verified in simulation, without interrupting the bedroom feed.


**Task 5 implementation:** The findings below describe the earlier listener. Opt-in polls now use an arm token, a CORE session ID and an acknowledgement cursor. CORE retains 64 events per sensor for up to 30 seconds. Each terminal arm has its own cursor. Compatible TERMINAL builds acknowledge after the synchronous QML handler returns. The counters distinguish accepted input and deduplication, acknowledged processing, buffered offers, expiry and eviction. An acknowledgement is not proof of physical playback. Build 85 continues to receive the original live-only response. CORE restarts reset the buffer and handshake baseline. Events CORE never receives, or which expire or are evicted before delivery, cannot be recovered.


### 1. How Detection Events Enter CORE
- `Lighting.monitor()` (`astra_core/home/lighting.py`) maintains a Home Assistant WebSocket subscription (`subscribe_events`, `event_type="state_changed"`).
- Each `state_changed` frame invokes `Lighting.event(message)` → `lighting.camera_activity(data)`.
- `camera_activity(data)` (`astra_core/home/cameras.py`) filters for `entity_id` in `SOUND_TRIGGERS.values()` (`binary_sensor.jensen_s_room_jensens_bed_noise`), requires `old_state["state"] == "off"` and `new_state["state"] == "on"`, deduplicates against `last_detection[sensor]` (`new_state["last_changed"]`), and calls `pending.set()` on every currently active `waiting.values()` `asyncio.Event`.

### 2. Event Loss & Short-Lived Detection Gaps
- **Between long-poll requests:** `GET /v1/cameras/listen/{entity}` registers `waiting[terminal] = (sensor, pending)` for `18s` and removes it in `finally:`. Any `off -> on` transition arriving in the gap after an `18s` `{"activity": false}` response and before `CoreClient::listenForCameraSound()` (`m_cameraListenerRetry.start(0)`) re-opens the next GET is **dropped** because `waiting[terminal]` does not exist and `cameras.py` keeps no event buffer.
- **Short-lived sound events:** Brief sounds that occur during the inter-poll gap, during a `CORE` `HTTP 503` concurrency backoff (`1s–30s`), or while `CoreClient` is reconnecting are lost. Furthermore, if Home Assistant transitions `unavailable`/`unknown` → `on` (e.g., after a camera/HA reconnect), `old_state["state"] != "off"` ignores the event.

### 3. Reconnecting Terminals, Multi-Terminal Delivery & Duplicate Suppression
- **Reconnecting terminals:** Cannot retrieve missed events; `cameras.py` stores no event IDs, timestamps, or per-terminal cursors.
- **Multiple armed terminals:** `waiting` is keyed by `terminal` UUID (up to `4` before `429`), so `ATLAS` and `SOVEREIGN` both wake independently **only if** both have an active `/v1/cameras/listen/{entity}` request in flight at the exact instant `camera_activity` runs.
- **Duplicate suppression:** `CORE` deduplicates identical `last_changed` timestamps via `last_detection[sensor]`, and `Main.qml` (`onCameraSoundDetected`) guards against repeated takeovers (`if (window.automaticCamera && window.liveCameraEntity === entity) { automaticCameraTimeout.restart(); return }`), so duplicate events extend the `60s` timeout rather than stacking overlays or re-capturing `sentinelSnapshot`.
- **Temporary CORE / network interruptions:** `CoreClient::restartCameraListener()` resets `m_cameraListenerReady = false` and retries with `1s–30s` exponential backoff; `Lighting.monitor()` reconnects HA WebSocket with `1s–30s` backoff. Events during either outage are lost.

### 4. Recommended Smallest Reliable Correction
- **Bounded event retention (`deque(maxlen=16)` per sensor):** Store recent detection records `{id, monotonic_ts, sensor}` in `cameras.py` whenever `camera_activity` fires.
- **Monotonic event IDs & per-terminal delivery cursor:** Accept `?since=<last_event_id>` on `GET /v1/cameras/listen/{entity}` (plus server-side `last_delivered[terminal]` fallback). If an unseen event exists, return `{"activity": true, "event_id": id}` immediately instead of waiting.
- **Stale event expiry (`TTL = 15s`):** Ignore buffered events older than `15s` (`time.monotonic() - ev["ts"] > 15.0`) so a terminal reconnecting after a longer outage never triggers an unexpected late takeover on an old sound.
- **Client duplicate suppression:** Track `m_lastCameraEventId` per `(address, entity)` in `CoreClient` (cleared on disarm/Core change), send `?since=<m_lastCameraEventId>` on each poll, and ignore responses with `event_id <= m_lastCameraEventId` (preserving fallback compatibility when `event_id` is absent).

### 5. Relevant Source Files & Targeted Regression Tests
- **Source Files:** `astra_core/home/cameras.py` (`camera_activity`, `listen`), `astra_core/home/lighting.py` (`event`, `monitor`), `voice/CoreClient.h` / `voice/CoreClient.cpp` (`listenForCameraSound`, `restartCameraListener`), `Main.qml` (`onCameraSoundDetected`).
- **Targeted Regression Tests (`tests/test_cameras.py`):**
  - Buffered delivery when `camera_activity` fires between `/v1/cameras/listen/{entity}` polls (`since` cursor).
  - Independent delivery to two armed terminals (`ATLAS` and `SOVEREIGN`) at different poll offsets.
  - Duplicate suppression (same `event_id` / `since` does not re-trigger `activity: true`).
  - Stale event expiry (`> 15s` monotonic age returns no activity on reconnect).

---

## Existing Watchdog Recovery Coverage Audit

### Task 14 recovery verification

- **Verified live:** CORE readiness on `20261203T174404Z-dfM1ir`, both tablet heartbeats, Incident Center summary availability, FlareSolverr/Prowlarr policy markers, healthy Gluetun, and pinned rollback artifacts.
- **Verified in simulation:** 35 existing targeted tests passed. Coverage included sustained local failure, dependency/authentication blocking, execution locking, recovery and failed verification, retry exhaustion, cooldown, incident lifecycle and bounded diagnostic reports.
- **Unverified in production:** A watchdog-triggered FlareSolverr restart and the resulting recovery record in the authenticated Incident Center. The operator approved a single process-only fault. The NAS preflight stopped before any signal because Radarr had a relevant job due within five minutes. The prepared fail-safe deadline was four minutes, with a manual identity-checked SIGCONT path. No process was suspended.

### Task 13 recovery coverage

| Service | Coverage and gate |
| --- | --- |
| FlareSolverr | Existing in-container readiness recovery remains enabled. |
| Music Assistant | Candidate uses the in-container `/info` response and a writable `/data` check. In-container loopback `/info` did not produce a verified readiness result, and the `test -w /data` prerequisite did not pass. The LAN API response alone does not isolate local application failure. Existing Docker crash recovery only. |
| Prowlarr | Candidate uses in-container `/ping`, FlareSolverr readiness and a direct AdGuard DNS answer. Production probes passed again after authenticated CORE outcome reporting was verified. The root-owned Prowlarr approval marker is active. Existing Docker crash recovery remains enabled. |
| Radarr and Sonarr | Observation-only for local application hangs. Local `/ping` responds for both apps, but FILES lacks a verified independent authenticated qBittorrent dependency check. A VPN namespace check and Web UI authentication challenge do not establish download API health. Existing Docker crash recovery remains enabled. |
| Ollama and Kokoro | Existing systemd crash recovery. The observation account lacks a scoped grant to restart the Ollama system units. A reachable `/api/version` response does not establish successful inference. |
| Plex | Observation-only. The existing API check observes Plex from CORE. No verified narrow DSM Plex package recovery action and independent local readiness/dependency checks are in place. |
| Home Assistant | Observation-only. No independently verified safe transition for armed SENTINEL. |
| Gluetun and qBittorrent | Existing VPN and namespace guards and qBittorrent startup recovery. No additional VPN or container recovery policy. |

The candidates share the existing FILES lock and budget, with at most two actions per failure episode and five minutes between attempts. Authentication failures, unknown readings and healthy local endpoints cannot trigger a restart. Tests simulate failure and recovery. CORE reporting was activated in release `20261203T174404Z-dfM1ir` with one authorized restart. Independent bedroom monitoring was confirmed beforehand.

### Remaining Recovery Blockers (Post-Task 13 Read-Only Investigation)

- **Music Assistant (`FILES` `:8095`):**
  - **Existing mechanism & live state:** `deployment/recovery/qbittorrent/watchdog.py` defines `LOCAL_ENDPOINTS["music-assistant"] = ("8095/info", "server_version")` and `local_dependencies()` checks `docker exec <id> test -w /data`. Live `FILES` check showed `127.0.0.1:8095/info` returns `HTTP 200` on the host, while Task 13's in-container `docker exec <id> curl ...` probe returned `unknown`.
  - **Exact blockers:** (1) `local_probe()` assumes `curl` exists inside the `music-assistant` container image; (2) `test -w /data` has not been verified against the container's actual persistent volume path; (3) `/usr/local/etc/astra-qbit-recovery/approve-music-assistant` is absent.
  - **Smallest safe solution:** Probe `127.0.0.1:8095/info` from the `FILES` host (or use in-container `python -c` like `FLARE_PROBE`) instead of `docker exec ... curl`, verify the container's real writable data mount via `docker inspect` before creating `approve-music-assistant`, and keep external music provider failures (`astra_core/infrastructure.py`) strictly observation-only.

- **Plex (`FILES` `:32400`):**
  - **Existing mechanism & live state:** `astra_core/plex.py` `plex_health()` checks authenticated `GET /library/sections` from `CORE` (distinguishing `200`, `401/403`, and `503` maintenance/migration). On `FILES`, `127.0.0.1:32400/identity` returns `HTTP 200` unauthenticated.
  - **Exact blockers:** (1) Plex runs as a native Synology DSM package (`PlexMediaServer`), not Docker, so `watchdog.py` (`docker restart`) does not apply; (2) `503` responses during database migrations must never be interrupted by a restart; (3) no narrowly scoped `synopkg` restart grant, lock/cooldown budget, or functional SQLite/library check exists on `FILES`.
  - **Smallest safe solution:** Keep Plex observation-only unless a DSM-native `synopkg status PlexMediaServer` + `127.0.0.1:32400/identity` (excluding `503` migration/maintenance) probe is paired with a maintenance-gated `synopkg restart PlexMediaServer` policy under the existing 3-streak / 2-attempt / 300s cooldown budget.

- **Radarr (`:7878`) and Sonarr (`:8989`) Application-Level Failures (`FILES`):**
  - **Existing mechanism & live state:** Both expose unauthenticated `GET /ping` (`200 {"status": "OK"}` verified live on `FILES`). `CORE` `Monitor.inspect()` checks `/api/v3/system/status`, `/api/v3/health`, and `/api/v3/diskspace` using Vault keys.
  - **Exact blockers:** (1) External indexer/sync/download-client warnings in `/api/v3/health` must never trigger container restarts; (2) `FILES` `watchdog.py` has no independent authenticated `qBittorrent` API check (and should not store Vault secrets on `FILES`); (3) `procedures.json` marks `radarr` and `sonarr` `auto: false`.
  - **Smallest safe solution:** Separate local HTTP/process hangs from `/health` warnings by adding `radarr` (`7878/ping`) and `sonarr` (`8989/ping`) to `FILES` `LOCAL_ENDPOINTS` in `watchdog.py`, gated by local `prowlarr`/`adguardhome` readiness and the 3-streak / 2-attempt / 300s cooldown budget—restarting only when `/ping` itself fails while the container is running.

- **Ollama Inference Readiness (`CORTEX` `:11434` & `CORE` fallback):**
  - **Existing mechanism:** `deployment/recovery/watchdogs/watchdog.py` checks `GET /api/version` (plus `/api/ps` and `nvidia-smi` in `hardware_sample()`). `astra_core/providers.py` `Ollama.test()` checks `GET /api/tags` for the configured model (`qwen3:4b-instruct-2507-q4_K_M`).
  - **Exact blockers:** (1) `/api/version` succeeds even if the model is missing, VRAM is wedged, or `/api/chat` hangs; (2) the observation account lacks a scoped `sudo` grant to restart `ollama.service`; (3) `CORE` already falls back to local CPU inference, so unguarded restarts risk interrupting active fallback or legitimate slow inference.
  - **Smallest safe solution:** Upgrade `watchdog.py`'s `ollama` probe from `/api/version` to `/api/tags` (verifying the configured model is present without running inference) and keep remediation on systemd `Restart=on-failure` + `CORE` CPU fallback unless a `nvidia-smi` / `/api/ps`-idle-gated `ollama.service` restart grant is explicitly added.

- **Kokoro Synthesis Readiness (`CORE` `astra-kokoro.service`):**
  - **Existing mechanism & live state:** `astra-kokoro.service` runs `astra_core.voice_worker --socket /run/astra-kokoro/kokoro.sock` as `User=astra` (`Restart=on-failure`). `watchdog.py` checks only `systemctl show -p ActiveState`.
  - **Exact blockers:** (1) `ActiveState=active` does not verify `/run/astra-kokoro/kokoro.sock` responsiveness; (2) `astra_core/voice_worker.py` exposes only `POST /synthesize` (no lightweight `GET /health` endpoint), and `/run/astra-kokoro` is `0700` owned by `astra`; (3) the observation account lacks a scoped `systemctl restart astra-kokoro.service` grant.
  - **Smallest safe solution:** Add a lock-free `GET /health` endpoint in `astra_core/voice_worker.py` (checking worker loop and `en_core_web_sm`/pipeline readiness without synthesizing audio), surface that readiness via `CORE` or a scoped socket helper, and pair `astra-kokoro.service` `Restart=on-failure` with an optional 3-failure / idle-`synthesis_gate` restart grant.

- **Gluetun Recovery Without Weakening VPN Protection (`FILES`):**
  - **Existing mechanism:** `FILES` `watchdog.py` inspects `gluetun` (`State.Running` and `State.Health.Status == "healthy"`) and strictly gates `qbittorrent` on `gluetun` healthy + exact `container:<vpn_id>` namespace match.
  - **Exact blockers:** (1) `gluetun` owns `qbittorrent`'s network namespace, so restarting `gluetun` breaks `qbittorrent`'s `container:<id>` attachment; (2) `gluetun` `unhealthy` typically reflects upstream VPN/WAN outages where restart loops add churn and risk transient routing gaps.
  - **Smallest safe solution:** Keep `gluetun` `unhealthy` observation-only (`vpn_unavailable` / `action_required`). If bounded recovery is ever added for a stopped (`Running == False`) `gluetun` container, it must stop `qbittorrent` first, restart `gluetun`, wait for `gluetun` `Health == "healthy"`, and let the existing `qbittorrent` watchdog re-attach and start `qbittorrent` only after `identity_matches()` passes.


### Task 9 recovery coverage

| Target | Recovery owner and scope |
| --- | --- |
| FlareSolverr | Existing FILES watchdog. A root-owned approval marker enables in-container loopback readiness checks. Three fresh failures, an unchanged running container, a five-minute cooldown and at most two attempts per failure episode gate restart. Each attempt is validated locally. |
| Ollama (CORE / ASTRA-2) | Existing native systemd restart policies and configured inference fallback. Added watchdog behavior remains observation-only. |
| Kokoro TTS | Existing native systemd crash restart. Added watchdog behavior remains observation-only. |
| Music Assistant, Prowlarr, Radarr, Sonarr | Existing Docker crash policy. Application-level recovery remains observation-only because no reliable local probe or credential-free restart condition was established. |
| Plex | Observation-only. No supported host-local action was established for the Synology package. |
| CORE, NEXUS tunnel, qBittorrent | Existing recovery owners and policies. |

No external indexer or provider query grants restart permission. FlareSolverr checks are host-local and continue with CORE offline. Maintenance takes precedence and unknown probes reset the confirmation streak. FILES durably records attempts before execution and exports sanitized results to the existing infrastructure incident response. Production restart behavior was exercised only in simulations.


**Task 7 update:** Existing FILES status reports now include an allowlisted Docker running/health snapshot. CORE independently observes the FlareSolverr local readiness endpoint, queries AdGuard directly for a DNS A answer, and reuses fresh Ollama and Kokoro watchdog observations. The existing health API separates service failure, API failure, authentication, VPN dependency and freshness. No recovery actions or escalation changes were added.

**Task 8 update:** `astra_core/infrastructure.py` now parses Prowlarr, Radarr, and Sonarr `/health` payloads into sanitized findings (`parse_arr_health`) and runs `classify_infrastructure()` across `Monitor.snapshot()` and `/nexus-api/status` (`infrastructure_incidents`), distinguishing all 10 diagnostic failure categories with all 9 required fields, verified dependency correlation (`gluetun` -> `qbittorrent`, `flaresolverr`/`adguard-dns` -> `prowlarr`, `prowlarr`/`qbittorrent`/`adguard-dns` -> `sonarr`/`radarr`), and secret redaction. `deployment/recovery/watchdogs/escalation.py` also correlates explicit upstream dependency states without adding new auto-execution.

**Task 10 update:** `astra_core/incidents.py` (`IncidentStore`) consolidates `Monitor.snapshot()` classifications and `CORE`/`ASTRA-2` watchdog records into persistent, deduplicated incidents in `nexus-admin.sqlite3` (`incidents` and `incident_events` tables, bounded to `500` resolved incidents / `2000` events / 30-day retention). Supports all five lifecycle states (`active`, `recovering`, `action_required`, `resolved`, `unknown_or_stale`), emits immutable transition events with stable `event_id`s (`<incident_id>:<seq>`) for independent future notification dispatchers, correlates `related_dependency_incidents` without hiding individual components, and exposes authenticated `/nexus-admin/incidents*` endpoints alongside backward-compatible `/nexus-api/status` (`incident_summary`).

**Task 11 update:** Added the **Incident Center** view (`incidents`) to NEXUS 3.0 APEX (`astra_core/nexus_web/nexus.js`, `nexus_admin_views.js`, `nexus.css`) under `OPERATIONS` with a live open-incident badge. Displays critical, action-required, active, recovering, unknown/stale, and resolved history filters; prioritizes SENTINEL-related incidents; groups correlated infrastructure dependencies without hiding individual affected components; answers what broke, affected functionality, confirmed vs. suspected/unknown cause, ASTRA recovery attempts/outcomes, whether action is needed, and exact administrator instructions; and renders an unmistakable disconnected/unavailable state whenever Core telemetry cannot be retrieved.

**Task 12 update:** Added sanitized, bounded (`32768` char cap) diagnostic report generation in `astra_core/incidents.py` (`build_incident_report`, `build_system_report`, `redact_report_text`) and authenticated endpoints `GET /nexus-admin/incidents/report` and `GET /nexus-admin/incidents/{incident_id}/report`. Wired **Copy Diagnostic Report**, **Copy System Diagnostic Report**, and Markdown (`.md`) download actions with clipboard/download toast feedback directly into the NEXUS Incident Center (`astra_core/nexus_web/nexus_admin_views.js`).


### 1. Per-Watchdog & Native Recovery Profiles

1. **CORE Observation Watchdog (`deployment/recovery/watchdogs/watchdog.py` `role="core"` + `escalation.py` + `astra-core-watchdog.{service,timer}`)**
   - **Monitored:** `core-service`, `core-readiness`, `core-database`, `astra-2-ollama`, `encrypted-backup`, `nexus-backend`, `speech`, `home-assistant`, `plex`, `sonarr`, `radarr`, `prowlarr`, `qbittorrent`, `music-assistant`, `ATLAS`, `SOVEREIGN`, `disk-capacity`.
   - **Health probes:** `systemctl show` (`ActiveState`/`Result`), `127.0.0.1:8765/ready`, `192.168.68.81:11434/api/version`, `127.0.0.1:8765/nexus-api/status` (Host `127.0.0.1:8766`), `/nexus-api/aegis`, `os.statvfs("/")`, `/proc/stat`, `/proc/meminfo`, `/proc/uptime`.
   - **Auto-restart:** None (`observe`-only; `escalation.py` returns `native-owner-attention`, `diagnostic-only`, or `no-executor-authorized`).
   - **Thresholds / Limits / Cooldown:** `failure_threshold = 3` default (`2–10`, configurable via `core.json` or `nexus-admin.sqlite3`); `GRACE = 240s` for `qbittorrent`; no retry/cooldown execution (observer only).
   - **Dependency checks & post-recovery validation:** None in `watchdog.py`; `escalation.py` checks `dependency` only for `(astra-2, nexus-tunnel)` -> `core-link`.
   - **Startup & CORE-unavailable behavior:** Timer `OnBootSec=90s`, `OnUnitInactiveSec=2min`. If `CORE` (`127.0.0.1:8765`) is down, `core-readiness` records `degraded`, `nexus-backend` records `offline`, and dependent rows (`sonarr`, `radarr`, `prowlarr`, `qbittorrent`, `music-assistant`, `home-assistant`, `ATLAS`, `SOVEREIGN`) fall back to `unknown` (not counted in `FAILURES`).
   - **Output:** Writes `watchdog_state`, `watchdog_events` (90d), `recovery_incidents`, `storage_samples` (168h), and `hardware_latest` to `core-recovery-history.sqlite3` + stdout JSON.

2. **CORTEX Observation Watchdog (`watchdog.py` `role="astra-2"` + `astra-2-watchdog.{service,timer}` + `collect-astra2.sh`)**
   - **Monitored:** `core-link`, `ollama`, `gpu-route`, `nexus-tunnel-unit`, `nexus-tunnel`, `nexus-kiosk`, `recovery-library`, `disk-capacity` (+ GPU/VRAM via `nvidia-smi` and Ollama `/api/ps`).
   - **Health probes:** `192.168.68.85:8765/ready`, `192.168.68.81:11434/api/version`, `127.0.0.1:8766/nexus-api/status`, `systemctl --user show`, `procedures.json` file check.
   - **Auto-restart / Thresholds / Startup:** Observe-only (`failure_threshold = 3`, `GRACE = 240s` for `nexus-tunnel`). Timer `OnStartupSec=90s`, `OnUnitInactiveSec=2min`.
   - **CORE-unavailable behavior:** `core-link` becomes `unknown`, `nexus-tunnel` becomes `unknown` (instead of `degraded`), `gpu-route` becomes `unknown`—preventing false `nexus-tunnel` incidents when `CORE` is down.
   - **Output:** Local `~/.local/state/astra-recovery/recovery-history.sqlite3`, synced to `CORE` `/run/astra-recovery-astra2.sqlite3` by `astra-recovery-snapshot.timer` (stale after `360s`).

3. **FILES qBittorrent/Gluetun Watchdog (`deployment/recovery/qbittorrent/watchdog.py` + `astra-qbit-watchdog.{service,timer}` + `collect-status.py`)**
   - **Monitored:** `gluetun` container + `qbittorrent` container on `FILES`.
   - **Health probes:** `docker inspect` (container ID, `HostConfig.NetworkMode`, `State.Running`, `Health.Status`, `ExitCode`, `Error`) + `curl 127.0.0.1:8080/api/v2/app/version`.
   - **Auto-restart:** **Yes (narrowly scoped):** starts existing `qbittorrent` container **only** on `Status == "exited"`, `ExitCode == 128`, and `"cannot join network of a non running container"` in `Error`.
   - **Thresholds / Limits / Cooldown:** Immediate (`1` failure), `MAX_ATTEMPTS = 2` per container ID, `COOLDOWN = 300s`, `fcntl.flock` serialized, skips if `/usr/local/etc/astra-qbit-recovery/maintenance` exists.
   - **Dependency checks & post-recovery validation:** Verifies `gluetun` Running + `Health.Status == "healthy"` and exact `container:<vpn_id>` match **both before and after** `docker start`, then polls Web UI HTTP `200`/`401`/`403` up to `3` times (`2s` apart).
   - **Startup & CORE-unavailable behavior:** Timer `OnBootSec=1min`, `OnUnitInactiveSec=1min`. Completely independent of `CORE`; writes `/usr/local/etc/astra-qbit-recovery/status.json`, which `CORE` pulls via `collect-status.py` (`astra-qbit-status.timer`) to `/run/astra-qbit-status.json`.

4. **NEXUS Loopback Tunnel & Recovery Runner (`astra-nexus-tunnel.service` + `nexus/recover.sh` + `runner.py`)**
   - **Monitored / Probes:** `astra-nexus-tunnel.service` (`ServerAliveInterval 15`, `ServerAliveCountMax 2`, `ExitOnForwardFailure=yes`); `recover.sh` probes `192.168.68.85:8765/ready` + `127.0.0.1:8766/nexus` + `/nexus-api/status` + `127.0.0.1:8767/`.
   - **Auto-restart:** Systemd `Restart=always`, `RestartSec=30s` on tunnel drop. Operator-invoked `runner.py recover nexus --confirm` restarts `astra-nexus-tunnel.service` (`timeout=55s`, `attempts=1`, `cooldown=120s`) **only** when `core-ready == "pass"` and `nexus-route == "fail"`, then verifies `nexus-route` up to `3` times (`2s` apart).
   - **CORE-unavailable behavior:** `recover.sh` / `runner.py` checks `core-ready` first and refuses to restart the tunnel if `CORE` is unreachable.

5. **CORE Service & In-Process Infrastructure Poller (`astra-core.service` + `astra_core/infrastructure.py` `Monitor`)**
   - **`astra-core.service`:** Native systemd restart (`Restart=on-failure`, `RestartPreventExitStatus=2`, `RestartSec=5s`, `StartLimitBurst=4/120s`, `ExecStartPre --check-config`).
   - **`Monitor`:** Polls `sonarr`, `radarr`, `prowlarr`, `qbittorrent`, `music-assistant`, and `plex` every `180s` (`360s` on `offline`), storing `rows` in memory for `/nexus-api/status` and `last_success`/`last_failure` in `nexus-admin.sqlite3`. **Report-only** (never restarts services).

---

### 2. Recovery Coverage Matrix

| Component | Host | Health Probe | Auto-Recovery | Threshold / Retry / Cooldown | Dependency Check |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`astra-core.service`** | CORE | `ExecStartPre` + `/ready` | **Yes** (systemd `on-failure`) | `5s` delay, `4 / 120s` burst | `network-online.target` |
| **`astra-nexus-tunnel`** | CORTEX | SSH keepalive + `recover.sh` | **Yes** (systemd `always` + `runner.py`) | `30s` systemd / `120s` runner | `core-ready` (`runner.py`) |
| **`qbittorrent`** | FILES | `docker inspect` + `:8080` HTTP | **Partial** (`ExitCode 128` only) | `2` attempts / `300s` cooldown | `gluetun` healthy + net match |
| **`gluetun`** | FILES | `docker inspect` Health | **Report only** (`vpn-unhealthy`) | `3` fails (CORE watchdog) | None |
| **`prowlarr` / `radarr` / `sonarr`** | FILES | `/system/status` + `/health` | **Report only** (redacted warning) | `180s` poll + `3` fails | None (no FlareSolverr/DNS check) |
| **`flaresolverr` / `AdGuard DNS`** | FILES | **None** | **None** | — | — |
| **`plex` / `music-assistant`** | FILES | `/identity` / `/api` | **Report only** | `180s` poll + `3` fails | None |
| **`home-assistant` / `SENTINEL`** | CORE/FILES | WS `live` + Task 3 `health` | **Report only** (WS reconnect only) | `1–30s` WS backoff | None (no RTSP/HA correlation) |
| **`ollama` / `astra-kokoro`** | CORTEX/CORE | `/api/version` / `systemctl` | **Fallback only** (CPU fallback) | `3` fails (report only) | None |

---

### 3. Smallest Dependency-Aware Extensions (Reusing Existing Architecture)

1. **Reuse `astra_core/infrastructure.py` (`Monitor`) + `nexus_recovery.py`:** Add lightweight read-only probes for `flaresolverr` (`:8191`) and `adguard-dns` (`socket.getaddrinfo` / `:80`) inside `Monitor`, and extract structured, secret-free `/health` + `/indexerstatus` + backoff notices for `prowlarr`, `radarr`, and `sonarr` instead of collapsing them to `"Warning: Indexer health notice."`.
2. **Reuse `deployment/recovery/watchdogs/escalation.py`:** Add parent-dependency mappings in `LOCAL_NATIVE` / `MAPPING` (`prowlarr` -> `adguard-dns`/`flaresolverr`; `radarr`/`sonarr` -> `prowlarr`/`qbittorrent`; `qbittorrent` -> `gluetun`) so `escalation.py` classifies downstream failures as `dependency-unavailable` rather than opening false \*arr container incidents.
3. **Reuse `deployment/recovery/procedures.json` + `runner.py`:** Register bounded, non-destructive `prowlarr-sync` (`ApplicationIndexerSync`) and diagnostic-only entries for `flaresolverr`, `adguard-dns`, `gluetun`, and `sentinel` without building a new watchdog daemon.
4. **Reuse `deployment/recovery/qbittorrent/watchdog.py`:** Extend `status.json` + `collect-status.py` to also report `prowlarr`/`radarr`/`sonarr`/`flaresolverr` container `Running`/`Health` states from `FILES` to `CORE` (read-only) so `CORE` can distinguish a stopped container from an upstream indexer error.

---

### 4. Recommended Small Codex Implementation Tasks

1. **Task A — Expose FILES Container & Shared Dependency States to CORE:** Extend `deployment/recovery/qbittorrent/collect-status.py` (or a sibling `FILES` read-only status check) + `astra_core/infrastructure.py` to probe `flaresolverr` (`:8191`) and `AdGuard DNS`, plus report `gluetun` explicitly in `Monitor.rows`.
2. **Task B — Structured \*arr Health & Backoff Correlation:** Update `Monitor.inspect()` in `astra_core/infrastructure.py` to parse Radarr/Sonarr/Prowlarr `/health` (`IndexerStatusCheck`, `IndexerLongTermStatusCheck`, `DownloadClientCheck`) into sanitized `Incident` fields (`observed_failure`, `component`, `dependency_status`, `admin_action_required`) without exposing URLs or secrets.
3. **Task C — Dependency-Aware Escalation in `escalation.py` & `procedures.json`:** Add `flaresolverr`, `adguard-dns`, `gluetun`, and `sentinel` to `deployment/recovery/procedures.json` and dependency rules to `deployment/recovery/watchdogs/escalation.py`, with unit tests in `tests/test_watchdog_escalation.py` and `tests/test_infrastructure.py`.
4. **Task D — Bounded Recovery Gate for Safe \*arr Sync:** Add an opt-in, cooldown-protected `ApplicationIndexerSync` trigger in `astra_core/nexus_recovery.py` (or `runner.py`) that runs **only** when `prowlarr`, `flaresolverr`, and `adguard-dns` all verify `operational`, tested via `tests/test_nexus_recovery.py`.
