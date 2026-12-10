# Phase 4C — Final Infrastructure Corrections, Backup Expansion & Stability Verification Report

**Date:** December 6, 2026  
**Scope:** Finalization of Phases 1–4B across `FILES` (`192.168.68.83`), `ASTRA-CORE` (`192.168.68.85`), and `ASTRA-2` (`192.168.68.81`)  
**Status:** Completed and verified; temporary `sudo` revoked on both `ASTRA-CORE` and `FILES`

---

## 1. Executive Summary

Phase 4C completed all remaining infrastructure corrections, backup/recovery expansion, and final three-host stability verification without interrupting household DNS filtering or altering any existing administrator credentials or router DHCP settings:

- **AdGuard Sync (`401 Unauthorized`) Resolved:** Root-caused to a stale `adguardhome-sync` container created before `/etc/astra/adguard.pass` was updated. Force-recreating only `adguardhome-sync` restored automated 5-minute synchronization (`Sync done in 1.287s`), verified live rule add/remove propagation, and cleared the NEXUS synchronization warning. Existing AdGuard credentials were preserved untouched.
- **Primary AdGuard Client Identification Fixed:** Switched primary `adguardhome` on `FILES` (`192.168.68.83`) from Docker bridge NAT (`172.17.0.1`) to host networking (`--network host`, web UI bound to `0.0.0.0:8082`), restoring individual LAN client IP attribution while preserving zero DNS outage (secondary AdGuard on `ASTRA-CORE` remained online throughout).
- **Query-Log Retention Tightened:** Reduced AdGuard query-log retention from `90d` to `7d` (`168h` / `604,800,000 ms`) on primary `FILES` and confirmed propagation to secondary `ASTRA-CORE`.
- **Household Device Naming & Client Deduplication:** Updated `collect-adguard-status.py` to enrich client IPs with Home Assistant device inventory, separate infrastructure hosts (`192.168.68.1`, `.81`, `.83`, `.85`), and deduplicate real LAN clients across both DNS servers.
- **Expanded Encrypted Backup & Recovery Operational:** Extended `/usr/local/sbin/astra-nas-backup` to back up all consolidated `ASTRA-CORE` services (ASTRA Core, NEXUS, Home Assistant, Matter Server, Mosquitto, Govee2MQTT, Plex databases + `Preferences.xml` + `Metadata`, Maintainerr, FlareSolverr/Docker Compose, Secondary AdGuard + Sync config, systemd/fstab) using application-consistent online SQLite snapshots, `manifest.json` SHA-256 digests, isolated recovery verification (`1,107` files verified), and `age` encryption to `FILES /volume2/Backup/ASTRA-Backups`. Updated `nexus-backup-broker.py` and the NEXUS **Backup & Restore** UI.
- **Visual Kiosk Inspection & Stability Verified:** Captured and visually inspected the live rendered NEXUS dashboard on `ASTRA-2` (`1440x900`), confirmed `ATLAS` and `SOVEREIGN` online (`2/2` terminals), verified notification storm suppression, and confirmed clean three-host resource/latency baselines.
- **Temporary Privileges Revoked:** Removed `/etc/sudoers.d/99-astra-phase4c` on both `ASTRA-CORE` and `FILES` and verified non-interactive `sudo` revocation (`CORE_SUDO_REVOKED_OK`, `FILES_SUDO_REVOKED_OK`).

---

## 2. AdGuard Synchronization & Authentication Investigation

### Root Cause
Investigation confirmed the user's AdGuard administrator username and password were valid on both `FILES` (`192.168.68.83:8082`) and `ASTRA-CORE` (`192.168.68.85:8082`). The `401 Unauthorized` error occurred because the `adguardhome-sync` container had been created prior to `/etc/astra/adguard.pass` being updated and was never force-recreated to pick up the updated environment file.

### Remediation & Verification
- **Credentials Preserved:** No AdGuard administrator username or password was reset, rotated, or modified on either server. No credentials were written to logs, terminal output, source control, or this report.
- **Container Recreation:** Force-recreated only `adguardhome-sync` via `/opt/astra/docker/docker-compose.yml` on `ASTRA-CORE`.
- **Live Sync Output:**
  - Origin connected: `192.168.68.83:8082` (`v0.107.80`, authoritative)
  - Replica connected: `192.168.68.85:8082` (`v1.0.1`)
  - Manual sync completed cleanly: `Sync done in 1.287s`
  - Scheduled cron active: `*/5 * * * *` (every 5 minutes)
- **Propagation & Drift Resolution Test:** Added harmless test rule `||astra-sync-4c.invalid^` on `FILES`, triggered sync, verified propagation on `192.168.68.85` via `dig`, removed the test rule on `FILES`, re-synced, and confirmed clean removal.
- **NEXUS Warning Cleared:** Confirmed the AdGuard synchronization warning cleared from NEXUS Priority Alerts.

---

## 3. Primary AdGuard Client Identification (`FILES` Host Networking)

### Root Cause
Primary `adguardhome` on `FILES` (`192.168.68.83`) was previously running on Docker's default bridge network, causing inbound LAN DNS queries to be source-NATed to `172.17.0.1`.

### Safe Cutover & Verification
1. Created a full pre-change configuration backup on `FILES`: `/volume1/docker/adguardhome.bak-pre-hostnet-*`.
2. Updated `http.address` in `/volume1/docker/adguardhome/conf/AdGuardHome.yaml` to `0.0.0.0:8082` so host networking would not conflict with Synology DSM web ports (`80`/`443`/`5000`/`5001`).
3. Recreated only the `adguardhome` container on `FILES` with `--network host` while secondary AdGuard (`192.168.68.85`) remained continuously active.
4. Verified post-cutover operation:
   - UDP and TCP resolution operational on `192.168.68.83:53`
   - Ad-blocking confirmed: `doubleclick.net` -> `0.0.0.0`
   - Post-hostnet synchronization check: `POST_HOSTNET_SYNC_HTTP: 200`
   - **Individual LAN Client IPs Restored:** Primary AdGuard immediately began attributing queries to real LAN clients (including `192.168.68.50`, `.57`, `.85`, `.98`, `.102`, `.103`, `.114`) instead of `172.17.0.1`.

---

## 4. Query-Log Retention & Client Name Identification

- **Query-Log Retention:** Reduced from `90d` to `7d` (`604,800,000 ms` / `168h`) on primary AdGuard (`192.168.68.83`) and verified automatic propagation to secondary AdGuard (`192.168.68.85`).
- **Device Identification & Deduplication:** Updated `/Users/sheavanlaningham/Astra/deployment/core-docker/collect-adguard-status.py` (deployed to `/usr/local/lib/astra/collect-adguard-status.py`) to:
  - Enrich client IP addresses using existing Home Assistant device/network inventory.
  - Explicitly distinguish infrastructure hosts (`192.168.68.1` TP-Link Deco Gateway, `192.168.68.81` `ASTRA-2`, `192.168.68.83` `FILES`, `192.168.68.85` `ASTRA-CORE`).
  - Deduplicate real household clients across primary and secondary servers while excluding legacy Docker bridge NAT (`172.17.x`) artifacts.
- **Combined DNS Telemetry Baseline:** `redundancy: "redundant"`, `8,137` queries (24h), `3,954` blocked (`48.59%`), `18` unique clients, `11.3 ms` average latency, `200,342` active rules (`11.6 ms` primary / `10.8 ms` secondary).
- **IP Addressing & DHCP Notes:** Both `FILES` (`192.168.68.83/22`, `eth0`) and `ASTRA-CORE` (`192.168.68.85/22`, `wlp2s0`) currently obtain their addresses via DHCP from the TP-Link Deco XE75 Pro (`192.168.68.1`). Existing DHCP reservations / address assignments should remain pinned on the Deco for `.81`, `.83`, and `.85` so DNS and service endpoints remain invariant across router reboots.

---

## 5. Expanded Backup & Recovery Architecture

### Implementation
Updated `/Users/sheavanlaningham/Astra/deployment/ubuntu/astra-nas-backup-expanded.sh` and deployed it to `/usr/local/sbin/astra-nas-backup` on `ASTRA-CORE` (preserving the prior script as a backup).

- **Destination & Encryption:** `FILES /volume2/Backup/ASTRA-Backups`, encrypted prior to transfer with `age -R /etc/astra/backup/recipient.txt`, transferred over SSH using `/home/dadmin/.ssh/astra_backup_ed25519` with remote `sha256sum` verification and atomic rename.
- **Schedule & Retention:** `astra-nas-backup.timer` daily at `03:00 CST` (next run `Mon 2026-12-07 03:00:00 CST`), bounded 30-day rolling retention.
- **Application-Consistent Snapshots:** Uses Python `sqlite3` online `.backup()` API for live databases (`PRAGMA quick_check` on standard SQLite databases; `sqlite_master` schema verification on Plex's custom-tokenizer databases).
- **Included Services (16 verified bundles):**
  1. `astra-core-db` (`conversations.sqlite3`)
  2. `astra-core-env` (`/etc/astra/astra-core.env`)
  3. `nexus-admin-db` (`nexus-admin.sqlite3`)
  4. `core-recovery-history` (`core-recovery-history.sqlite3`)
  5. `astra-2-recovery-history` (`recovery-history.sqlite3` pulled from `ASTRA-2`)
  6. `home-assistant` (online `home-assistant_v2.db` snapshot, `.storage`, YAML, automations, scripts, scenes, dashboards, HACS)
  7. `matter-server` (fabric credentials and persistent data)
  8. `mosquitto` (configuration and persistent state)
  9. `govee2mqtt` (data and environment configuration)
  10. `plex-db-and-metadata` (`com.plexapp.plugins.library.db`, `com.plexapp.plugins.library.blobs.db`, `Preferences.xml`, and `Metadata` artwork/posters)
  11. `maintainerr` (online SQLite snapshot and config)
  12. `adguard-secondary` (`AdGuardHome.yaml`)
  13. `adguard-sync` (`adguard-sync.env` and credential file, encrypted inside `age` payload)
  14. `docker-compose` (`/opt/astra/docker/docker-compose.yml`)
  15. `flaresolverr-config` (Compose definition)
  16. `systemd-and-mounts` (`astra-*` units/timers/overrides, `plexmediaserver.service.d`, `/etc/fstab`)
- **Explicit Exclusions:** Original media libraries on `FILES`, downloads/torrents, Plex transcode temp/caches/`*.bif`, Docker image layers, and AdGuard DNS query logs/statistics databases.
- **Primary AdGuard Backup Note:** Primary AdGuard's full filtering/rewrite/client configuration is mirrored to `adguard-secondary` every 5 minutes and preserved in `/volume1/docker/adguardhome.bak-pre-hostnet-*` on `FILES`.

### Live Backup & Isolated Recovery Verification
Two full expanded encrypted backups ran end-to-end and landed on `FILES /volume2/Backup/ASTRA-Backups`:

| Field | Verified Run 1 (Summary JSON) | Verified Run 2 (Wave 2 Test) |
| :--- | :--- | :--- |
| Archive Name | `astra-20261206T184444Z.tar.gz.age` | `astra-20261206T185117Z.tar.gz.age` |
| Archive Size | `11,426,419,277` bytes (`10.64 GiB`) | `11,446,742,066` bytes (`10.66 GiB`) |
| Duration | `1,346 s` (`22m 26s`) | `950 s` (`15m 50s`) |
| Isolated Recovery Check | Passed (`conversations.sqlite3`, HA DB, Plex DB) | Passed (`ISOLATED_RECOVERY_VERIFY_OK files=1107`) |
| Encrypted SHA-256 | `c2522035fd39340d83e355e1cba07414d7d0a3257eeb450410f608e2d7fa255c` | `ed3131573d304fa44ae2130042f25ef5532c8853444cf3f094bab7f9754fb158` |
| Encryption & Verification | `age`, remote SHA-256 matched | `age`, remote SHA-256 matched |
| Failed Components | `[]` (none) | `[]` (none) |

### NEXUS Backup Broker & UI Updates
- Updated `/usr/local/lib/astra/nexus-backup-broker.py` on `ASTRA-CORE` to return `/var/lib/astra/last-backup-summary.json` and `nas_free_bytes` (`5,304,071,438,336` bytes / `~4.82 TiB` free on `/volume2`).
- Updated `/Users/sheavanlaningham/Astra/astra_core/nexus_web/nexus_admin_views.js` so the NEXUS **Backup & Restore** view surfaces last backup timestamp, next scheduled run, duration, archive size, available NAS space, encryption/verification status, included services, failed components, and recovery readiness.

---

## 6. NEXUS Visual Inspection & UI Verification (`ASTRA-2`)

Captured a live rendered screenshot directly from the `ASTRA-2` NEXUS kiosk endpoint (`127.0.0.1:8766/nexus` at `1440x900`) and visually inspected the rendered output:

- **Layout & Rendering:** Clean rendering across header, sidebar navigation, KPI cards, topology canvas, Priority Alerts, and Recent Activity with zero clipping, overlap, or console breakage.
- **Live Status Confirmed Visually:**
  - `ASTRA Command Center` (`Core v0.8.5`), status `Operational`, `2/2` Connected Terminals (`ATLAS · SOVEREIGN`, both `Online` with current heartbeats), `Storage Health: 15%` (`398 GB free`).
  - Topology renders all 5 nodes cleanly: `ASTRA-2 (GPU Node)`, `Home Asst (Connected)`, `FILES (Media NAS)`, `ASTRA-CORE (99% IDLE)`, `ATLAS (Online)`, `SOVEREIGN (Online)`.
  - **AdGuard DNS Warning Cleared:** No DNS or `adguardhome-sync` alerts remain in Priority Alerts.
  - **Observed Non-DNS Alerts:** `Prowlarr is degraded` (`WARN`) and `Radarr is degraded` (`WARN`) were visible in Priority Alerts during inspection (both containers are `Up` on `FILES`; worth checking their internal indexer/health status in Prowlarr/Radarr UI if persistent).

---

## 7. Security Audit, Notification Stability & 3-Host Metrics

### Security & Port Exposure Audit
- **Port Bindings (`ASTRA-CORE`):**
  - `adguardhome-sync` UI (`:8084`) bound strictly to `127.0.0.1:8084` (not LAN-exposed).
  - Secondary AdGuard DNS (`:53` UDP/TCP) and web UI (`:8082`) bound to `192.168.68.85` (and `127.0.0.1:8082`).
  - FlareSolverr (`:8191`), Maintainerr (`:6246`), and Mosquitto (`:1883`) bound to `192.168.68.85` and `127.0.0.1`.
  - No Docker socket exposed to any container; no unnecessary privileged containers introduced.
- **Temporary Sudo Revocation:**
  - `ASTRA-CORE`: `/etc/sudoers.d/99-astra-phase4c` deleted and verified (`CORE_SUDO_REVOKED_OK`).
  - `FILES`: `/etc/sudoers.d/99-astra-phase4c` deleted and verified (`FILES_SUDO_REVOKED_OK`).
- **Notification Storm Verification:** Confirmed `push.sqlite3` on `FILES` recorded `1` delivery in the preceding 2 hours (compared to 258 pre-remediation); no storm recurrence.

### Final 3-Host Stability & Performance Metrics

| Host | IP | RAM Available / Total | Swap Used / Total | Primary Disk Free | Key Service Latencies / GPU |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **ASTRA-CORE** | `192.168.68.85` | `25,503 / 30,851 MiB` | `121 / 8,191 MiB` (`1.5%`) | `/` `374 GiB` free (`16%` used) | Core `/health`: `6.9 ms` (`200`), Plex `/identity`: `0.8 ms` (`200`), HA `/api/`: `2.4 ms`, AdGuard-2: `1.0 ms` |
| **FILES** | `192.168.68.83` | `1,958 / 3,890 MiB` | `1,235 / 4,383 MiB` (`28.2%`) | `/volume1` `3.8 TB` free (`65%`), `/volume2` `4.9 TB` free (`31%`) | 13/13 expected containers `Up` (`adguardhome`, `astra-mobile-*` x4, `music-assistant`, `*arr`, `qbittorrent`, `gluetun`, `bgutil-provider`) |
| **ASTRA-2** | `192.168.68.81` | `13,274 / 15,315 MiB` | `0 / 4,095 MiB` (`0%`) | `/` `186 GiB` free (`17%` used) | GTX 1060 (`580.196.07`), `40°C`, `37 / 6,144 MiB` VRAM, `2%` util; Ollama GPU `/api/tags`: `94.5 ms` (`200`) |

---

## 8. Rollback & Preservation Summary

- All original media remains untouched on `FILES`.
- Stopped `PlexMediaServer` and disabled DSM packages (`ActiveInsight`, `DownloadStation`, `AIConsole`, `HybridShare`, `SynologyDrive`, `SynologyPhotos`) remain installed on `FILES` for rollback; `SynoFinder` remains active.
- Pre-hostnet primary AdGuard backup preserved at `/volume1/docker/adguardhome.bak-pre-hostnet-*` on `FILES`.
- Encrypted recovery backups are stored on `FILES /volume2/Backup/ASTRA-Backups` with offline decryption instructions embedded in `RESTORE.txt` inside each archive.
