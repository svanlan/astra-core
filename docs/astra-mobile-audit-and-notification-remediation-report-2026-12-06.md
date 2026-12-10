# ASTRA Mobile Container Audit & Notification Storm Remediation Report

- **Date:** 2026-12-06
- **Hosts:** `ASTRA-CORE` (`192.168.68.85`), `FILES` (`192.168.68.83`), `ASTRA-2` (`192.168.68.81`)
- **Status:** Completed and verified in production

## 1. Notification Storm Root Cause

Auditing `/volume1/docker/astra-mobile-m3/state/push.sqlite3` on `FILES` and `/var/lib/astra/nexus-admin.sqlite3` on `ASTRA-CORE` over the 14-hour overnight window showed:

- **Total push deliveries:** `258` (`258` accepted by push service, `0` delivery failures, `0` VAPID errors, `queue_depth: 0`)
- **Unique incident IDs pushed:** `234` (`193` priority-2 warnings, `65` priority-3 criticals)
- **Device subscriptions:** `1` active, `0` expired/stale
- **Container restarts:** `0` across all `astra-mobile-*` containers

The storm was **not** caused by obsolete containers, container restarts, stale subscriptions, or delivery retries. It was caused by a **telemetry-to-push feedback loop** introduced after deploying `FILES` host resource telemetry:

1. **Un-debounced single-sample host alerts:** `files-host` in `astra_core/infrastructure.py` flipped to `degraded` (`FILES:files-host:configuration_problem`) on any single 1-minute sample crossing a threshold (e.g., `disk_await_ms >= 100 ms` or `iowait_pct >= 30%`) and resolved 60–90 seconds later when the spike cleared.
2. **Warning classified as push-worthy `action_required`:** `astra_core/incidents.py` mapped all `configuration_problem` incidents to `state = "action_required"`, which `push.py` treated as priority-2 push alerts.
3. **New `incident_id` on every oscillation with no `dedup_key` cooldown:** Each 90-second resolve/reopen cycle created a new `incident_id` (`inc-...:1`). Because `push.py` previously deduplicated only by `event_id`/`incident_id` rather than `dedup_key`, every single flap queued a new push notification.
4. **Tight telemetry freshness TTLs:** `FILES_TTL` (`150s`) and `mobile-api` (`90s`) caused `stale_or_unknown_telemetry` flapping (`34–76` resolve cycles overnight) whenever `FILES` disk I/O slowed the 60-second collector.

## 2. ASTRA Mobile Container Audit & Cleanup (`FILES`)

Cross-referencing `docker ps -a`, `docker inspect`, and `tailscale serve status` (port `8443`, tailnet-only) across all 17 `astra-mobile-*` containers (all created `2026-12-03`, `0` restarts, `unless-stopped` policy) identified **4 authoritative production containers** and **13 unrouted legacy milestone containers**.

### Authoritative Production Containers (Retained)

| Container | Image | Listening Endpoint | Tailscale Route | RAM Usage | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `astra-mobile-api` | `astra-mobile-api:m2` | `127.0.0.1:18765` | `/mobile-api` | `21.1 MiB` | Running (`Up 2 days`) |
| `astra-mobile-dispatcher` | `astra-mobile-dispatcher:m3-dedup` | `127.0.0.1:18766` | `/mobile-api/push` | `22.2 MiB` | Rebuilt & redeployed with dedup fix; state/subscriptions preserved |
| `astra-mobile-web-downloads` | `astra-mobile-web:downloads` | `127.0.0.1:18780` | `/` | `904 KiB` | Running (`Up 2 days`) |
| `astra-mobile-terminal-downloads-api` | `astra-mobile-terminal-api:downloads` | `127.0.0.1:18781` | `/mobile-api/terminal` | `556 KiB` | Running (`Up 2 days`) |

### Obsolete Milestone Containers (Removed)

All 13 unrouted milestone containers (ports `18767–18779`) had their restart policies disabled (`docker update --restart=no`), were gracefully stopped, removed, and their 13 unused milestone images were deleted cleanly (no indiscriminate `docker prune`; all persistent volumes preserved):

- `astra-mobile-web` (`astra-mobile-web:m4`)
- `astra-mobile-web-terminal` (`astra-mobile-web:recovery`) & `astra-mobile-terminal-api` (`astra-mobile-terminal-api:recovery`)
- `astra-mobile-web-camera` (`astra-mobile-web:cameras`) & `astra-mobile-terminal-camera-api` (`astra-mobile-terminal-api:cameras`)
- `astra-mobile-web-camera-playback` (`astra-mobile-web:camera-playback`) & `astra-mobile-terminal-camera-playback-api` (`astra-mobile-terminal-api:camera-playback`)
- `astra-mobile-web-camera-safari` (`astra-mobile-web:camera-safari`) & `astra-mobile-terminal-camera-safari-api` (`astra-mobile-terminal-api:camera-safari`)
- `astra-mobile-web-camera-latency` (`astra-mobile-web:camera-latency`) & `astra-mobile-terminal-camera-latency-api` (`astra-mobile-terminal-api:camera-latency`)
- `astra-mobile-web-terminal-expansion` (`astra-mobile-web:terminal-expansion`) & `astra-mobile-terminal-terminal-expansion-api` (`astra-mobile-terminal-api:terminal-expansion`)

### Deployment Script Hardening

- **`deployment/mobile/install-camera-checkpoint.sh`:** Added automatic post-cutover cleanup (`docker update --restart=no`, `stop`, `rm`) of superseded checkpoint containers so future deployments replace old containers instead of accumulating them.

## 3. Notification Lifecycle & NEXUS Visibility Changes

- **`astra_core/infrastructure.py`**
  - Added **3-sample debounce + hysteresis** for `files-host` (breach: `RAM >= 92%`, `swap >= 75%`, `IOwait >= 30%`, `disk_await >= 100 ms`, `load >= 8.0`; recovery: `< 85%`, `< 65%`, `< 15%`, `< 40 ms`, `< 4.5`; configurable via `ASTRA_FILES_HOST_DEBOUNCE=3`).
  - Increased `FILES_TTL` (`150s -> 300s`) and `MOBILE_TTL` (`90s -> 240s`) to eliminate transient stale-telemetry flapping.
  - Surfaced `/run/astra-mobile-dispatcher-status.json` metrics (`dispatcher_status`, `feed_current`, `active_subscriptions_count`, `expired_subscriptions_count`, `queue_depth`, `delivery_failures_1h`, `last_successful_delivery_at`, `deduplicated_count`) onto the `mobile-api` infrastructure row.
- **`astra_core/incidents.py`**
  - Kept non-critical `files-host` warnings in `state = "active"` rather than `action_required`.
  - Included canonical `dedup_key` in every `incident_events` payload so downstream consumers always have a stable identifier across open, escalation, and resolution events.
  - Updated `COMPONENT_HOSTS["plex"]` from `FILES` to `ASTRA-CORE`.
- **`deployment/mobile/push.py` & `deployment/recovery/qbittorrent/collect-status.py`**
  - Updated `Queue.reconcile()` to deduplicate and enforce cooldowns by stable `dedup_key`, persisted in `push.sqlite3` `state.notified` across container restarts (`ASTRA_PUSH_COOLDOWN_SEC=3600` for warnings, `ASTRA_PUSH_CRIT_COOLDOWN_SEC=300` for criticals).
  - Sends 1 notification when a sustained incident opens, 1 update only on material severity escalation, and 1 recovery only for previously notified incidents; critical alerts remain immediate.
  - Exposed `last_successful_delivery_at` and `deduplicated_count` in `Queue.health()` and forwarded them through `collect-status.py` into `/run/astra-mobile-dispatcher-status.json`.
- **`astra_core/nexus_web/nexus.js`**
  - Added an **ASTRA Mobile & Push Health** card in the Infrastructure (`FILES`) view reusing existing card/pill components, displaying dispatcher/feed status, connected push devices, last successful delivery, 1h delivery errors, queue depth, deduplicated count, and active incidents.

## 4. Test & Production Verification

### Automated & Synthetic Tests

Executed `pytest` on `ASTRA-CORE`'s production `.venv` against `tests/test_infrastructure.py`, `tests/test_incidents.py`, and the new controlled synthetic test suite `tests/test_mobile_push.py` (zero real pushes sent to phone):

- **Result:** **19/19 passed in 0.95s**
- Verified 3-sample debounce + hysteresis entry/exit for `files-host`, updated `FILES_TTL=300s`, flapping suppression across distinct `incident_id`s sharing a `dedup_key`, persistence across simulated dispatcher restarts, severity escalation delivery, single recovery delivery, and duplicate recovery suppression.

### Live Production Verification

- **`ASTRA-CORE` (`192.168.68.85`):** `astra-core.service`, `plexmediaserver.service`, `astra-kokoro.service`, `ollama.service`, and `astra-qbit-status.timer` are all `active`. Fresh collector outputs verified at `/run/astra-qbit-status.json`, `/run/astra-mobile-status.json`, and `/run/astra-mobile-dispatcher-status.json`.
- **`FILES` (`192.168.68.83`):** All 4 production `astra-mobile-*` containers are running and verified via Tailscale Serve. `dispatcher.json` reports `status: "ok"`, `core: "online"`, `feed_current: true`, `queue_depth: 0`, `delivery_failures_1h: 0`, `active_subscriptions_count: 1`, `expired_subscriptions_count: 0`.
- **Zero disruption to media & VPN stack:** `gluetun (healthy)`, `qbittorrent`, `sonarr`, `radarr`, `prowlarr`, `flaresolverr`, `adguardhome`, `homeassistant`, `music-assistant`, and `maintainerr (healthy)` remained up continuously.
- **Security cleanup:** Temporary `/etc/sudoers.d/99-astra-mobile-fix` removed and confirmed revoked (`SUDO_REVOKED_OK`) on both `ASTRA-CORE` and `FILES`.

## 5. Remaining `FILES` Resource Contention & Synology Package Audit

Measured post-cleanup on `FILES` (without forcing swap clearing or disabling swap):

| Metric | Pre-Cleanup Baseline | Post-Cleanup |
| :--- | :--- | :--- |
| Available RAM | `695 MiB` | **`921 MiB`** (`2,426 MiB` used / `3,890 MiB` total) |
| Swap Used | `2.4 GiB` (`55.7%`) | **`1,983 MiB`** / `4,383 MiB` (**`45.2%`**) |
| CPU / Avg IOwait | Load `1.90 / 2.57 / 1.91` | `5.98%` user, `7.90%` sys, `8.38%` avg IOwait (`77.08%` idle) |
| Disk Latency (`sata1` / `sata2`) | `31.0 ms` avg | `r_await 47.8–68.6 ms`, `w_await 26.2–29.5 ms`, `32–40%` util |
| ASTRA Mobile Container RAM | 17 containers | 4 containers totaling **`44.7 MiB`** |

### Top Docker Container Memory Consumers (`FILES`)

| Container | Memory Usage | % of Host RAM |
| :--- | :--- | :--- |
| `homeassistant` | `544.5 MiB` | `14.00%` |
| `flaresolverr` | `232.3 MiB` | `5.97%` |
| `maintainerr` | `219.5 MiB` | `5.64%` |
| `sonarr` | `134.6 MiB` | `3.46%` |
| `radarr` | `121.3 MiB` | `3.12%` |
| `prowlarr` | `105.3 MiB` | `2.71%` |
| `matter-server` | `50.8 MiB` | `1.30%` |
| `gluetun` | `47.7 MiB` | `1.23%` |
| `adguardhome` | `45.9 MiB` | `1.18%` |
| `lidarr` | `41.6 MiB` | `1.07%` |
| `music-assistant` | `34.7 MiB` | `0.89%` |

### Synology Package Cleanup Candidates (Approval Required Before Disabling)

None of the following packages were stopped or removed automatically:

| Package | Current Status | Recommendation |
| :--- | :--- | :--- |
| `DownloadStation` | Running | Candidate to disable if qBittorrent/Gluetun handles all downloads |
| `ActiveInsight` | Running | Candidate to disable (Synology cloud telemetry/monitoring agent) |
| `AIConsole` | Running | Candidate to disable if Synology AI Console is unused |
| `HybridShare` | Running | Candidate to disable if Synology C2 Hybrid Share is unused |
| `SynologyDrive` / `SynologyPhotos` / `SynoFinder` | Running | Keep only the ones you actively use; disabling unused ones reclaims RAM and background indexing I/O |
| `PlexMediaServer` | Stopped | Safe to uninstall once you are fully satisfied with Plex on `ASTRA-CORE` |
