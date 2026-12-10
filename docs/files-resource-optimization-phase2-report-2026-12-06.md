# FILES Resource Optimization & Notification Hardening Report (Phase 2 — Completed)

- **Date:** 2026-12-06
- **Hosts:** `FILES` (`192.168.68.83`), `ASTRA-CORE` (`192.168.68.85`)
- **Status:** Completed and verified in production (`19/19` tests passed; temporary `sudo` revoked on both hosts)

## 1. Unused Synology Packages Stopped & Disabled on `FILES` (Not Uninstalled)

All four packages were audited for active processes, memory footprint, and reverse dependencies, then stopped and paused via `synopkg` (retaining packages installed for instant rollback):

| Package | Version | Pre-Stop RSS | Reverse Dependencies | Final Status |
| :--- | :--- | :--- | :--- | :--- |
| `ActiveInsight` | `3.0.6-24124` | `47.9 MiB` (8 daemons incl. `otel-collector` & Python venv) | None | **`stop`** (disabled) |
| `DownloadStation` | `4.1.2-5012` | `4.8 MiB` (+ 3 Postgres workers, `synodlscheduler`) | None | **`stop`** (disabled) |
| `AIConsole` | `1.2.1-0483` | `4.1 MiB` (`pgbouncer`, `redis-server`) | `Spreadsheet` (optional Synology Office AI helper only) | **`stop`** (disabled) |
| `HybridShare` | `1.6.2-2028` | `2.8 MiB` | None | **`stop`** (disabled) |
| `PlexMediaServer` | Retained | `0 MiB` | None | **`stop`** (retained for rollback) |

## 2. Synology Drive, Photos, Universal Search & Indexing Audit (Unchanged — Report Only)

None of the following services were stopped or disabled:

| Service / Package | Version | Active RSS | Dependencies & Daemons | Observed Usage / Data | Recommendation |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `SynologyDrive` | `4.0.4-27894` | `36.9 MiB` | `Node.js_v20`, `SynologyApplicationService`, `SynoFinder`, `UniversalViewer` | `/volume1/homes/dadmin/Drive` not present for `dadmin` | Disable if no other DSM user syncs Drive |
| `SynologyPhotos` | `1.9.1-10928` | `25.3 MiB` | `Node.js_v20`, `SynologyApplicationService`, `pgsql-adapter` (`pgbouncer`, 2 Postgres workers, thumbnailers) | `/volume1/homes/dadmin/Photos` is `0` bytes | Disable if Synology Photos mobile backup is unused |
| `SynoFinder` (Universal Search) | `1.7.1-0800` | `3.8 MiB` | `synoelasticd`, `fileindexd` (required by `SynologyDrive`) | Background file indexing | Keep while `SynologyDrive` is enabled |
| Thumbnail Services (`FileStation` / DSM) | Built-in | `4.4 MiB` | `thumbd`, `synomkthumbd` | On-demand File Station / Photos thumbnails | Keep unless unused |

## 3. FlareSolverr & Maintainerr Migration -> `ASTRA-CORE` (Completed)

- **Docker Engine on `ASTRA-CORE`:** Installed `docker.io` (`29.1.3`), enabled and started `docker.service` (`active`).
- **FlareSolverr (`ghcr.io/flaresolverr/flaresolverr:latest`):**
  - Stopped and disabled restart policy on `FILES` (stopped container retained for rollback).
  - Running on `ASTRA-CORE` (`192.168.68.85:8191`) with `--restart=unless-stopped --memory=512m --cpus=1.5`.
  - Updated **Prowlarr** (`IndexerProxies` ID `1` in `/volume1/docker/prowlarr/prowlarr.db`, with timestamped backup) to point to `192.168.68.85:8191`.
  - Configured `ASTRA_FLARESOLVERR_URL` drop-in on `astra-core.service`, updated `COMPONENT_HOSTS["flaresolverr"] = "ASTRA-CORE"`, and scoped `FILES` container checks so `flaresolverr` is monitored on `ASTRA-CORE`.
- **Maintainerr (`ghcr.io/maintainerr/maintainerr:latest`):**
  - Stopped and disabled restart policy on `FILES` (stopped container and `/volume1/docker/maintainerr` retained for rollback).
  - Checksum-verified transfer of `/volume1/docker/maintainerr` -> `/var/lib/astra/maintainerr` on `ASTRA-CORE` (`SHA256: 8388545dbb509a05e7c52b8cefca610ee9daad08660d28e31f1253d74468b04e` matched).
  - Running on `ASTRA-CORE` (`192.168.68.85:6246`) as **`Up (healthy)`** with `--restart=unless-stopped --memory=512m --cpus=1.0`, co-located with Plex (`192.168.68.85:32400`) and connected to Sonarr/Radarr over LAN (`192.168.68.83`).

## 4. Future-Phase Evaluation: Home Assistant & Dependent Stack -> `ASTRA-CORE` (Not Migrated)

- **Scope:** `homeassistant` (`557.0 MiB`), `matter-server` (`68.3 MiB`), `govee2mqtt` (`20.7 MiB`), `mosquitto` (`0.8 MiB`) — **`~646.8 MiB`** total RAM on `FILES`.
- **Considerations for a dedicated future phase:** Requires `--network=host` + IPv6 multicast/mDNS/SSDP on `ASTRA-CORE` for Matter/Thread discovery, updating `ASTRA_HA_URL` and MQTT broker endpoints, checksum-verified backup of `/volume1/docker/{homeassistant,mosquitto,matter-server,govee2mqtt}`, and strict zero-overlap cutover to prevent duplicate automations or Matter fabric conflicts.

## 5. Services Explicitly Retained on `FILES`

- **Running untouched on `FILES`:** `sonarr` (`158.2 MiB`), `radarr` (`180.9 MiB`), `lidarr` (`66.7 MiB`), `prowlarr` (`130.1 MiB`), `qbittorrent` (`14.4 MiB`), `gluetun` (`48.1 MiB`, healthy VPN kill switch), `adguardhome` (`51.9 MiB`), `music-assistant` (`41.6 MiB`), `homeassistant` stack, and all 4 production `astra-mobile-*` containers.
- **Media & Plex:** Zero original media files moved, copied, or modified. Plex remains on `ASTRA-CORE` (`active`) with original stopped `PlexMediaServer` retained on `FILES`.

## 6. Notification Edge-Case Hardening & Deployment Script Safety

- **`astra_core/infrastructure.py` (deployed to `ASTRA-CORE`):**
  - Allocated swap (`swap_used_pct >= 75%`) no longer triggers incidents without accompanying active pressure (`swap_in_per_sec >= 20`, `swap_out_per_sec >= 20`, `mem_used_pct >= 88%`, `iowait_pct >= 20%`, or `disk_await_ms >= 60 ms`).
  - Debounce counts only genuinely distinct collector samples (`checked != files_host_last_checked`).
  - Debounce state (`degraded`, `breach_streak`, `clear_streak`, `last_checked`) persists across `astra-core.service` restarts in `nexus-admin.sqlite3` (`monitor_state` table).
- **`deployment/mobile/push.py` (deployed as `astra-mobile-dispatcher:m3-dedup2` on `FILES`):**
  - Enforces bounded critical cooldown (`ASTRA_PUSH_CRIT_COOLDOWN_SEC=300s`) without permanently suppressing legitimate recurring critical incidents.
  - Stale telemetry (`unknown_or_stale`) stays visible in NEXUS without generating push notifications.
  - Live dispatcher telemetry confirms `status: "ok"`, `queue_depth: 0`, `delivery_failures_1h: 0`, `deduplicated_count: 2`, `active_subscriptions_count: 1`.
- **`deployment/mobile/install-camera-checkpoint.sh`:**
  - Verified with `sh -n`; now queries `tailscale serve status --json` before container removal and refuses to touch any actively routed port or protected production container (`astra-mobile-api`, `astra-mobile-dispatcher`, or active web/API targets).

## 7. Automated Tests & Security Verification

- **Unit & Synthetic Tests (`pytest` on `ASTRA-CORE` `.venv`):** **`19/19 passed in 0.82s`** (`tests/test_infrastructure.py`, `tests/test_incidents.py`, `tests/test_mobile_push.py`).
- **Temporary `sudo` Revocation:** Removed `/etc/sudoers.d/99-astra-phase2` and verified `CORE_SUDO_REVOKED_OK` and `FILES_SUDO_REVOKED_OK`.

## 8. `FILES` Resource Utilization — Before vs. After

Measured without forced swap clearing or disabling swap:

| Metric | Before (09:32 CST) | After (09:58 CST) | Delta |
| :--- | :--- | :--- | :--- |
| **Available RAM** | `847 MiB` (`78.2%` used) | **`1,210 MiB`** (`69.0%` used) | **`+363 MiB` available (`-9.2%` used)** |
| **Swap Allocation** | `1,920 MiB` / `4,383 MiB` (`43.9%`) | **`1,551 MiB`** / `4,383 MiB` (`35.4%`) | **`-369 MiB` swap (`-8.5%`)** |
| **Active Swap-In / Out** | `8.0/s` in · `0.0/s` out | **`4.0/s` in · `0.0/s` out** | Reduced |
| **Memory Pressure Score** | `82.2` | **`71.0`** | **`-11.2` pts** |
| **CPU Load / IOwait** | Load `1.14, 0.99, 1.00` · `1.01%` live IOwait | Load `1.35, 1.40, 1.15` · `1.76%` live IOwait (`80.35%` idle) | Healthy / low I/O |
| **Live Disk Latency (`iostat`)** | `sata1` `1.5/4.7 ms` (`5.4%` util) | `sata1` `15.6/6.4 ms` (`8.4%` util), `sata2` `28.0/10.4 ms` (`11.0%` util) | Normal |
