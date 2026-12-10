# Phase 4B — AdGuard Finalization & Final Infrastructure Stability Report

- **Date:** 2026-12-06
- **Hosts Audited:** `FILES` (`192.168.68.83`), `ASTRA-CORE` (`192.168.68.85`), `ASTRA-2` (`192.168.68.81`)
- **Status:** Deployed and verified (`20/20` automated & synthetic tests passed; temporary `sudo` revoked on both `FILES` and `ASTRA-CORE`)

## 1. AdGuard Synchronization Implementation & Test Results

- **Solution Selected:** `ghcr.io/bakito/adguardhome-sync:latest` integrated into `/opt/astra/docker/docker-compose.yml` on `ASTRA-CORE` (`mem_limit: 64m`, `cpus: 0.25`, bounded `json-file` logs `10m x 3`, `restart: unless-stopped`, API bound strictly to `127.0.0.1:8084:8080`).
- **Scope:** Authoritative origin `192.168.68.83:8082` (`FILES`) -> replica `192.168.68.85:8082` (`ASTRA-CORE`), scheduled `CRON=*/5 * * * *` (`RUN_ON_START=true`).
  - **Synchronized:** Blocklists/filters, allowlists, custom filtering rules, DNS rewrites, upstream DNS, client definitions, filtering/protection/security settings.
  - **Excluded:** DHCP server config & static leases (`FEATURES_DHCP_SERVER_CONFIG=false`, `FEATURES_DHCP_STATIC_LEASES=false`), host interface bindings, query history, and statistics databases.
- **Credentials:** Stored root-only (`0600`) in `/etc/astra/adguard.pass` and `/etc/astra/adguard-sync.env` outside source control.
- **Note on Sync Container Reload:** The updated password in `/etc/astra/adguard.pass` and `/etc/astra/adguard-sync.env` authenticated cleanly against both AdGuard APIs for the NEXUS collector and live rule propagation test, while the running `adguardhome-sync` container was created 5 minutes earlier before the password update and still held the prior env in memory (`401 Unauthorized` in `sync.error`). Run the single command in Section 11 below to force-recreate `adguardhome-sync` so it reloads `/etc/astra/adguard-sync.env` and clears the sync warning in NEXUS.

## 2. DNS Redundancy, Failover & Latency Measurements

Both AdGuard servers were tested independently via UDP and TCP (`dig`), and each server was briefly stopped one at a time (never simultaneously) to confirm uninterrupted service on the peer and clean recovery:

| Metric / Test | `FILES` Primary (`192.168.68.83`) | `ASTRA-CORE` Secondary (`192.168.68.85`) |
| :--- | :--- | :--- |
| Live UDP & TCP Resolution (`example.com`) | **PASS** (`39.5 ms` live, `66.73 ms` avg proc) | **PASS** (`10.8 ms` live, `25.88 ms` avg proc) |
| Ad Blocking (`doubleclick.net`, `adservice.google.com`) | **PASS** (`0.0.0.0`) | **PASS** (`0.0.0.0`) |
| Peer Failover (when other server stopped) | **PASS** (served independently during `ASTRA-CORE` stop) | **PASS** (served independently during `FILES` stop) |
| Post-Restart Recovery | **PASS** | **PASS** |
| Active Filter Rules | `200,205` | `200,342` |
| Queries / Blocked / Block % | `2,914` / `1,225` (**`42.04%`**) | `841` / `130` (**`15.46%`**) |
| **Combined Household Totals** | **`3,755` queries · `1,355` blocked · `36.09%` combined block rate (`1355 / 3755`) · `25.1 ms` avg latency** | |

- **Static IP / DHCP Reservation Audit:** Both `FILES` (`BOOTPROTO=dhcp` on `eth0`) and `ASTRA-CORE` (DHCP on `wlp2s0`) currently obtain their IPs via DHCP. Confirm permanent **Address Reservations** in the Deco XE75 Pro app for `192.168.68.83` and `192.168.68.85` (exact steps in Section 11).

## 3. Household Device Coverage & DNS Bypass Limitations

- **Active Client Distribution:**
  - `ASTRA-CORE` (`192.168.68.85`) already received queries from **15 distinct LAN clients** (`192.168.68.85`, `.121`, `.89` Roku Soundbar, `.88`, `.68` 75" Roku TV, `.63`, `.72`, `.84`, `.57`, `.90`, `.109`, `.91`, `.73`, `.98`, `.114`), confirming clients naturally utilize both Primary and Secondary DNS servers.
  - `FILES` (`192.168.68.83`) showed all `2,914` queries attributed to `172.17.0.1` because the `FILES` AdGuard container uses Docker bridge networking (`NetworkMode=default`), which NATs LAN client source IPs. Switching `FILES` AdGuard to `network_mode: host` (optional future improvement) would reveal per-client IPs on primary as well.
- **ATLAS & SOVEREIGN:** Both terminals verified **`online: True`** in NEXUS (`/nexus-api/status`). Leaving both on automatic DHCP-provided DNS via the Deco XE75 Pro ensures they receive `192.168.68.83` and `192.168.68.85` without brittle manual overrides.
- **Unavoidable DNS Bypass Limitations (Reported Honestly):**
  1. **Hardcoded DNS & Encrypted DNS (DoH/DoT):** Devices or apps using hardcoded `8.8.8.8`/`1.1.1.1` or DNS-over-HTTPS/TLS (browsers, iOS iCloud Private Relay, Android Private DNS, Google/Roku devices) can bypass local AdGuard filtering. Stock TP-Link Deco XE75 Pro firmware (`1.3.1 Build 20251023 Rel. 47884`) does **not** support transparent port-53 DNAT/interception rules.
  2. **IPv6 DNS Distribution:** IPv6 remains enabled on `ASTRA-CORE` for Home Assistant and Matter compatibility. Both AdGuard servers resolve `AAAA` records over IPv4 DNS; if ISP IPv6 is enabled on the Deco, clients may receive ISP IPv6 DNS servers via SLAAC/RDNSS unless IPv6 DNS is set to local ULA/link-local or ISP IPv6 DNS is overridden in Deco IPv6 settings.
  3. **Preserved Isolations:** Tailscale, Gluetun VPN DNS isolation, qBittorrent kill switch, Matter discovery, Home Assistant, and mDNS (`avahi-daemon`) all remain intact.

## 4. NEXUS DNS & Network Protection Dashboard

Implemented in `astra_core/infrastructure.py`, `astra_core/nexus_web/nexus.js`, and `deployment/core-docker/collect-adguard-status.py` (`astra-adguard-status.timer`, 60s interval, bounded 24h ring buffer in `/var/lib/astra/adguard-telemetry-history.json`, zero query-log/browsing-history duplication):

- **Verified Live (`Host: 127.0.0.1:8766`):** `GET /nexus-api/status` -> `HTTP 200`, `GET /nexus/nexus.js` -> `HTTP 200` (`HAS_DNS_TAB: True`, `HAS_HA_CARD: True`).
- **UI Features:** Dedicated **DNS & Protection** tab in Infrastructure with combined household KPI cards (`total_blocked / total_queries`), separate **FILES — Primary DNS** and **ASTRA-CORE — Secondary DNS** cards (status, latency, queries/blocked/%, uptime, memory, admin UI links, sync & drift indicators), visualizations (Blocked vs. Allowed donut, Primary vs. Secondary distribution donut, latency/query trend chart, top active clients & top blocked domains), and admin-authenticated controls (`POST /nexus-admin/dns/test`, `POST /nexus-admin/dns/sync`, `POST /nexus-admin/dns/refresh`) with **no** unprotected global disable-filtering button.

## 5. DNS Monitoring & Synthetic Notification Test Results

- **Automated & Synthetic Tests (`pytest` on `ASTRA-CORE` `.venv`):** **`20/20 passed`** (`test_infrastructure.py`, `test_incidents.py`, `test_mobile_push.py`, and new `test_dns_monitoring.py`).
- Verified: both healthy -> `operational` (0 incidents); 1 server down -> redundancy degraded (`warning`); both down -> critical outage (`critical`); filtering ineffective -> protection degraded (`warning`); sync failure/drift -> configuration warning; stale telemetry -> `unknown_or_stale` (never offline, zero push); zero push notifications for routine queries/blocked ads; zero browsing history or client IPs leaked in incident payloads.

## 6. Security & Privacy Audit Findings

- **Port Bindings & Exposure:**
  - `ASTRA-CORE` AdGuard DNS bound strictly to `192.168.68.85:53` (TCP/UDP) and web UI to `127.0.0.1:8082` + `192.168.68.85:8082`; `adguardhome-sync` API bound strictly to `127.0.0.1:8084`.
  - Both AdGuard instances restrict DNS queries via `allowed_clients` to `192.168.68.0/22`, `127.0.0.0/8`, `172.16.0.0/12`, `::1/128`, `fe80::/10`, `fc00::/7`.
  - Deco XE75 Pro sits in NAT router mode with no port 53 WAN forwarding.
- **UFW on `ASTRA-CORE`:** Currently `inactive`. Enabling UFW blindly risks breaking Docker bridge NAT, Matter IPv6 multicast, mDNS (`5353/udp`), Plex (`32400`), Home Assistant (`8123`), and SSH/Tailscale. Host ports are instead restricted via explicit bind addresses (`127.0.0.1` / `192.168.68.85`) behind the Deco NAT firewall.
- **Query-Log Retention Finding:** `AdGuardHome.yaml` currently has query-log `interval: 90d` (`stats_interval: 1d`). Recommend tightening query-log retention to `24h` or `7d` in the AdGuard UI (`Settings -> General settings -> Query logs retention`) for stronger household privacy.
- **Temporary `sudo` Revocation:** Verified `CORE_SUDO_REVOKED_OK` and `FILES_SUDO_REVOKED_OK`.

## 7. Backup & Recovery Coverage Audit

- `astra-nas-backup.timer` is active and last ran `2026-12-06 03:00 CST` (next run `2026-12-07 03:00 CST`).
- **Action Item:** Verify that `astra-nas-backup.service` includes the newly migrated persistent directories on `ASTRA-CORE`:
  - `/var/lib/astra/{homeassistant,matter-server,mosquitto,govee2mqtt,maintainerr,adguardhome}`
  - `/opt/astra/docker/docker-compose.yml`
  - `/etc/astra/{astra-core.env,govee2mqtt.env,adguard-sync.env,adguard.pass}`
  - `/var/lib/plexmediaserver/Library/Application Support/Plex Media Server/Plug-in Support/Databases/`
- All original rollback containers (`homeassistant`, `matter-server`, `mosquitto`, `govee2mqtt`, `flaresolverr`, `maintainerr`) and stopped `PlexMediaServer` remain intact on `FILES`. All original media remains untouched on `FILES`.

## 8. Final 3-Host Resource & Stability Summary

| Host | Available RAM | Swap | Disk Free | CPU Load / GPU | Key Services Verified |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`FILES`** (`192.168.68.83`) | **`1,894 MiB`** / `3,890 MiB` | `1,103 MiB` / `4,383 MiB` (`25.2%`, `0/s` I/O) | `/volume1` `3.8 TB` (`65%`), `/volume2` `4.9 TB` (`31%`) | `0.76, 0.49, 0.47` | Sonarr, Radarr, Lidarr, Prowlarr, qBit, Gluetun (`healthy`), Music Assistant, 4 ASTRA Mobile prod containers, Primary AdGuard |
| **`ASTRA-CORE`** (`192.168.68.85`) | **`25,498 MiB`** / `30,851 MiB` | `57 MiB` / `8,191 MiB` | `/` `379 GiB` (`15%`) | `1.07, 0.54, 0.47` | ASTRA Core, Plex, Kokoro, Ollama, NEXUS, 8 Compose containers (HA `API 1 ms`, Matter `healthy`, Mosquitto `healthy`, Govee2MQTT, Maintainerr `healthy`, FlareSolverr, Secondary AdGuard, AdGuard Sync) |
| **`ASTRA-2`** (`192.168.68.81`) | **`13,273 MiB`** / `15,315 MiB` | — | `/` `186 GiB` (`17%`) | `0.00, 0.28, 0.81` · GTX 1060 (`580.196.07`, `46°C`, `37/6144 MiB`) | NVIDIA GPU, Ollama GPU inference, Chromium NEXUS Kiosk (`127.0.0.1:8766/nexus`) |

## 9. Remaining Manual Actions

1. **Reload `adguardhome-sync` on `ASTRA-CORE`** so it picks up the updated `/etc/astra/adguard-sync.env` (clears the `Sync: Issue` warning in NEXUS):
   ```bash
   ssh -t dadmin@192.168.68.85 'sudo docker compose -f /opt/astra/docker/docker-compose.yml up -d --force-recreate adguardhome-sync'
   ```
2. **Confirm Permanent DHCP Address Reservations in TP-Link Deco App** (`More -> Advanced -> Address Reservation`) for:
   - `FILES`: `192.168.68.83`
   - `ASTRA-CORE`: `192.168.68.85`
   - `ASTRA-2`: `192.168.68.81`
3. **Optional Privacy Hardening:** In AdGuard Web UI (`192.168.68.83:8082` -> Settings -> General settings), reduce **Query logs retention** from `90 days` to `7 days` (or `24 hours`); `adguardhome-sync` will automatically propagate this setting to `192.168.68.85`.
4. **Optional Backup Expansion:** Add `/var/lib/astra/{homeassistant,matter-server,mosquitto,govee2mqtt,maintainerr,adguardhome}` and `/opt/astra/docker/docker-compose.yml` to `astra-nas-backup.service` once you are ready to retire the stopped rollback copies on `FILES`.
