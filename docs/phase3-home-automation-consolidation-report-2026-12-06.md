# Phase 3 — Home Automation Infrastructure Consolidation Report

- **Date:** 2026-12-06
- **Hosts:** `ASTRA-CORE` (`192.168.68.85`), `FILES` (`192.168.68.83`)
- **Status:** Completed and verified in production (`19/19` tests passed; temporary `sudo` revoked on both hosts; zero notification storm during cutover)

## 1. Home Assistant Ecosystem Migration Summary

Migrated **Home Assistant**, **Matter Server**, **Mosquitto MQTT**, and **Govee2MQTT** as one coordinated stack from `FILES` to `ASTRA-CORE` with strict zero-overlap cutover (no duplicate Home Assistant, MQTT, or Matter instances ran concurrently).

### Prerequisites Verified on `ASTRA-CORE`
- **Networking:** IPv6 enabled (`net.ipv6.conf.all.disable_ipv6 = 0`, link-local IPv6 active on `wlp2s0` `192.168.68.85/22`), `avahi-daemon.service` (`mDNS`) `active`, `host` networking supported, UFW `inactive`.
- **Hardware:** Verified `FILES` had zero USB dongles passed to Home Assistant (`Devices=null` / `[]`), so no Zigbee/Z-Wave stick relocation was needed.
- **Software:** Installed `docker-compose-v2` (`2.40.3+ds1-0ubuntu1`) and pre-pulled all 4 images before stopping `FILES` containers to minimize cutover downtime.

### Checksum-Verified Backups & Data Preservation
All 4 persistent data directories were stopped cleanly on `FILES`, archived with permissions preserved (`tar -czpf`), streamed to `ASTRA-CORE`, and verified byte-for-byte via SHA256 before extraction:

| Service | Source (`FILES`) | Destination (`ASTRA-CORE`) | Verified SHA256 |
| :--- | :--- | :--- | :--- |
| `homeassistant` | `/volume1/docker/homeassistant` (`281 MiB`) | `/var/lib/astra/homeassistant` | `1e65e80e437d8669381cb3ada7d497b819c5f9483dc82a6af6715839651eb7ff` |
| `matter-server` | `/volume1/docker/matter-server` (`2.1 MiB`) | `/var/lib/astra/matter-server` | `c8ed11a94ea095a297502da14ea32bfb36520e9b49326b0d2db3ca5403c5da73` |
| `mosquitto` | `/volume1/docker/mosquitto` (`16 KiB`) | `/var/lib/astra/mosquitto` | `00d6bfe36d55dd05eb464777e62252ff1e324785254a173d5357e458be626679` |
| `govee2mqtt` | `/volume1/docker/govee2mqtt` (`22 MiB`) | `/var/lib/astra/govee2mqtt` | `5ff2782f8028e58bf7a7f3830eeb03bf5598096fb9b66d74ed9fb067414efb44` |

### Endpoint & Configuration Continuity
- **Home Assistant (`27` config entries, `547` entities preserved):** `mqtt` (`127.0.0.1:1883`), `matter` (`localhost:5580`), `music_assistant` (`192.168.68.83:8095`), `synology_dsm` (`192.168.68.83:5000`), Tapo/TP-Link cameras (`192.168.68.67`, `192.168.68.107`), Roku TV/Soundbar, Floor Lamp, Deco, Tuya, Govee, Xbox, and Mobile App all preserved without device re-pairing.
- **Matter Server:** Updated `PRIMARY_INTERFACE` from `eth0` (`FILES`) to `wlp2s0` (`ASTRA-CORE`); verified `WebSocket connection established` with Home Assistant.
- **Govee2MQTT:** Migrated all `GOVEE_*` and `TZ` environment variables securely into root-only `/etc/astra/govee2mqtt.env` (`0600`); verified `Connected to mqtt broker 127.0.0.1:1883, status=CONNACK code 0: Connection Accepted` and Govee device discovery.
- **ASTRA Core:** Updated `HOME_ASSISTANT_URL` in `/etc/astra/astra-core.env` (with timestamped backup) from `192.168.68.83:8123` to `192.168.68.85:8123` while preserving existing authentication tokens.

## 2. Centralized Docker Compose Architecture (`ASTRA-CORE`)

All 6 Docker services on `ASTRA-CORE` are now managed under one reproducible Compose definition at `/opt/astra/docker/docker-compose.yml` (versioned in `deployment/core-docker/docker-compose.yml`):

| Service | Image | Ports / Network | Memory Cap / Live RSS | Status |
| :--- | :--- | :--- | :--- | :--- |
| `homeassistant` | `ghcr.io/home-assistant/home-assistant:stable` | `host` (`:8123`) | `2048m` / `622.0 MiB` | Running |
| `matter-server` | `ghcr.io/matter-js/matterjs-server:stable` | `host` (`:5580`, `wlp2s0`) | `256m` / `137.7 MiB` | Running (`healthy`) |
| `mosquitto` | `eclipse-mosquitto:2` | `127.0.0.1:1883`, `192.168.68.85:1883` | `128m` / `2.9 MiB` | Running (`healthy`) |
| `govee2mqtt` | `ghcr.io/wez/govee2mqtt:latest` | `host` (`:8056`, MQTT `127.0.0.1:1883`) | `128m` / `3.7 MiB` | Running |
| `flaresolverr` | `ghcr.io/flaresolverr/flaresolverr:latest` | `127.0.0.1:8191`, `192.168.68.85:8191` | `512m` / `35.9 MiB` | Running |
| `maintainerr` | `ghcr.io/maintainerr/maintainerr:latest` | `127.0.0.1:6246`, `192.168.68.85:6246` | `512m` / `122.9 MiB` | Running (`healthy`) |

- **Security & Guardrails:** Zero Docker socket mounts, zero `privileged: true` containers, bounded `json-file` log retention (`max-size: 10m`, `max-file: 3`), `restart: unless-stopped`, and non-host ports bound strictly to loopback + LAN (`192.168.68.85`).

## 3. NEXUS Visibility & Monitoring Updates

- **`astra_core/incidents.py`:** Updated `COMPONENT_HOSTS` to map `home-assistant`, `matter-server`, `mosquitto`, `govee2mqtt`, `flaresolverr`, and `maintainerr` to `ASTRA-CORE`.
- **`deployment/core-docker/collect-core-docker-status.py` + `astra-core-docker-status.timer`:** Collects non-secret container status, uptime, and memory usage every 60s into `/run/astra-core-docker-status.json` so `astra-core` never needs Docker socket access.
- **`astra_core/infrastructure.py` & `astra_core/nexus_web/nexus.js`:** Added `home-assistant` telemetry (availability, API latency, container uptime/memory, MQTT `1883` connectivity, Matter `5580` connectivity, integration errors) and surfaced it in a **Home Assistant (`ASTRA-CORE`)** card in the NEXUS Infrastructure view.
- **Notification Stability:** All debounce, deduplication, escalation, and recovery protections remained intact; dispatcher telemetry confirmed `status: "ok"`, `queue_depth: 0`, `delivery_failures_1h: 0`, `deduplicated_count: 2` with zero alert storm during cutover.

## 4. Verification & Test Results

- **Automated Unit & Synthetic Tests (`pytest` on `ASTRA-CORE` `.venv`):** **`19/19 passed in 1.14s`** (`tests/test_infrastructure.py`, `tests/test_incidents.py`, `tests/test_mobile_push.py`).
- **Live Non-Destructive Integration & Concurrency Checks (zero physical device activation):**
  - **Home Assistant API (`192.168.68.85:8123/api/`):** `HTTP 200`, **`1.7 ms` latency**, **`547` entities** loaded (`53` lights, `90` switches, `3` cameras, `1` climate).
  - **Plex API (`127.0.0.1:32400/identity`, concurrent with HA):** `HTTP 200`, **`3.3 ms` latency**.
  - **Systemd Services (`ASTRA-CORE`):** `astra-core.service`, `plexmediaserver.service`, `astra-kokoro.service`, `ollama.service`, `docker.service`, and `astra-core-docker-status.timer` all `active`.
  - **Services Retained on `FILES`:** `gluetun (healthy)`, `qbittorrent`, `sonarr`, `radarr`, `lidarr`, `prowlarr`, `adguardhome`, `music-assistant`, and all 4 production `astra-mobile-*` containers remained running uninterrupted.
- **Security Cleanup:** Removed `/etc/sudoers.d/99-astra-phase3` and verified `CORE_SUDO_REVOKED_OK` and `FILES_SUDO_REVOKED_OK`.

## 5. Final `FILES` Synology Drive & Photos Usage Audit (All DSM Users & Shares — Not Disabled)

Inspected all DSM user home directories under `/volume1/homes/` and shared volumes on `FILES`:

| Scope | Findings |
| :--- | :--- |
| DSM User Homes (`/volume1/homes/`) | Only 2 user directories exist: `admin` (`0` bytes, no `Drive` or `Photos` folder) and `dadmin` (no `Drive` folder; `Photos` is `0` bytes). |
| Shared Photo Space (`/volume1/photo`) | Directory does not exist (`NO_SHARED_PHOTO_DIR`). |
| Active Sync / Backup | **Zero** active user Drive sync folders and **zero** Photos files detected across all DSM users and shared folders. |
| Recommendation | Both `SynologyDrive` (`36.9 MiB`) and `SynologyPhotos` (`25.3 MiB`) appear completely unused and are safe candidates to stop/disable (without uninstalling) upon your approval. Keep `SynoFinder` (Universal Search) enabled unless you also want DSM file indexing disabled. |

## 6. Before-and-After Resource Utilization

### `FILES` (`192.168.68.83`)

| Metric | Before Phase 3 (10:19 CST) | After Phase 3 (10:52 CST) | Delta |
| :--- | :--- | :--- | :--- |
| **Available RAM** | `1,206 MiB` (`69.0%` used) | **`1,896 MiB`** (`51.4%` used) | **`+690 MiB` available (`-17.6%` used)** |
| **Swap Allocation** | `1,566 MiB` / `4,383 MiB` (`35.7%`) | **`1,290 MiB`** / `4,383 MiB` (`29.4%`) | **`-276 MiB` swap (`-6.3%`)** |
| **Active Swap-In / Out** | `4.0/s` in · `0.0/s` out | **`0.0/s` in · `0.0/s` out** | Zero active swapping |
| **Memory Pressure Score** | `71.0` | **`51.4`** | **`-19.6` pts** |
| **CPU Load / IOwait** | `0.60, 0.63, 0.72` · `2.02%` IOwait | **`0.29, 0.41, 0.64`** · `1.51%` IOwait (`94.71%` idle) | Improved |
| **Live Disk Latency (`iostat`)** | `sata1` `4.0/7.3 ms` (`7.2%` util) | `sata1` `8.0/7.8 ms` (`7.1%` util), `sata2` `8.0 ms` (`7.1%` util) | Healthy / low I/O |

### `ASTRA-CORE` (`192.168.68.85`)

| Metric | Before Phase 3 (10:19 CST) | After Phase 3 (10:52 CST) |
| :--- | :--- | :--- |
| **Available RAM** | `26,399 MiB` / `30,851 MiB` | **`25,588 MiB`** / `30,851 MiB` (`+811 MiB` used for full 6-container stack) |
| **Swap Used** | `89 MiB` / `8,191 MiB` | **`57 MiB`** / `8,191 MiB` |
| **CPU Load** | `0.47, 0.40, 0.38` | **`0.48, 0.50, 0.50`** (negligible load impact) |

## 7. Rollback Procedure (If Ever Needed)

All original containers (`homeassistant`, `matter-server`, `mosquitto`, `govee2mqtt`) and their data directories (`/volume1/docker/*`) remain completely intact on `FILES` (stopped with `--restart=no`):

1. Stop the migrated stack on `ASTRA-CORE`:
   `sudo docker compose -f /opt/astra/docker/docker-compose.yml stop homeassistant govee2mqtt matter-server mosquitto`
2. Revert `HOME_ASSISTANT_URL` in `/etc/astra/astra-core.env` to `192.168.68.83:8123` (or restore `/etc/astra/astra-core.env.bak-*`) and restart `astra-core.service`.
3. Re-enable restart policies and start the 4 original containers on `FILES`:
   `for c in mosquitto matter-server govee2mqtt homeassistant; do sudo /usr/local/bin/docker update --restart=unless-stopped "$c" && sudo /usr/local/bin/docker start "$c"; done`
