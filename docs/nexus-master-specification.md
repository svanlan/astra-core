# PROJECT NEXUS — Master Specification & Living Platform Tracker

**Date:** December 6, 2026  
**Operational Model:** `OBSERVE → INVESTIGATE → DIAGNOSE → ACT → VERIFY`  
**Scope:** Centralized administration, monitoring, configuration, diagnostics, control, maintenance, deployment, and recovery platform for the entire household technology ecosystem (`ASTRA-CORE`, `ASTRA-2`, `FILES`, ASTRA Terminals, Network/DNS, Home Assistant, Plex, Media Automation, Transfers/VPN, Security/SENTINEL, Backup & Recovery).

---

## SENTINEL volume requirement — December 7, 2026

SENTINEL automatically activates live camera video and audio while preserving the terminal's current user-selected media volume. SENTINEL must never automatically override the user's volume preference.

Build 93 retires monitoring-specific volume escalation, saved-volume restoration and any monitoring volume mode. NEXUS must describe the fixed preserve-volume behavior; general remote volume commands remain explicit administrator actions. See [SENTINEL requirements](sentinel-requirements.md) and [terminal settings registry](terminal-settings-registry.md). Earlier requirements to force 100% are permanently superseded.

## 1. Authoritative Ecosystem Inventory

| Host / Tier | IP / Role | Managed Services & Responsibilities |
| :--- | :--- | :--- |
| **ASTRA-CORE** | `192.168.68.85` (Ubuntu NVMe, 30.8 GiB RAM, Radeon 680M VA-API) | ASTRA Core, NEXUS backend & web UI, Plex Media Server (`:32400`), Home Assistant (`:8123`), Matter Server (`:5580`), Mosquitto MQTT (`:1883`), Govee2MQTT, Maintainerr (`:6246`), FlareSolverr (`:8191`), Secondary AdGuard Home (`:53`/`:8082`), `adguardhome-sync` (`127.0.0.1:8084`), Kokoro TTS, Whisper STT, Ollama CPU fallback, Encrypted NAS Backup (`astra-nas-backup.timer`), Recovery Watchdog |
| **ASTRA-2** | `192.168.68.81` (Ubuntu, NVIDIA GTX 1060 6GB `580.196.07`) | Ollama GPU inference (`:11434`), NEXUS fullscreen Chromium kiosk (`1440x900` via `127.0.0.1:8766/nexus`), remote recovery history sync |
| **FILES** | `192.168.68.83` (Synology DS923+, `/volume1` + `/volume2`) | All original media & NFS exports, Primary AdGuard Home (`--network host`, `:53`/`:8082`), Sonarr (`:8989`), Radarr (`:7878`), Lidarr (`:8686`), Prowlarr (`:9696`), qBittorrent (`:8080`, VPN-isolated), Gluetun (PIA VPN), Music Assistant (`:8095`), `bgutil-provider`, ASTRA Mobile production stack (4 containers + `push.sqlite3`), Encrypted Backup Vault (`/volume2/Backup/ASTRA-Backups`) |
| **Terminals** | LAN / Mobile | `ATLAS` (Android `v0.8.5 build-88`), `SOVEREIGN` (Android `v0.8.5 build-88`), ASTRA Mobile PWA |
| **Network** | `192.168.68.0/22`, GW `192.168.68.1` | TP-Link Deco XE75 Pro (3 nodes, `hw 2.0`, fw `1.3.1`), Redundant AdGuard DNS (`192.168.68.83` primary / `192.168.68.85` secondary, 5-min sync, 7-day logs); 2x TP-Link TL-SG105E switches *(tracked separately as planned/unverified until installed)* |

---

## 2. Navigation Architecture (Unified Ecosystem Shell)

1. **COMMAND CENTER:** Live Operations (`command-center`), System Topology (`overview`)
2. **HOME ASSISTANT:** Home Command (`home-command`), All Entities & Inspector (`ha-entities`)
3. **MEDIA & TRANSFERS:** Plex & Analytics (`plex-monitor`), Media & Transfers (`integrations` — Sonarr, Radarr, Prowlarr, qBittorrent, Autonomy)
4. **ASTRA MANAGEMENT:** Consolidated ASTRA Workspace (`astra-hub` — tabs: ASTRA Direct, Terminal Fleet, Intelligence & Voice, Personality Lab, Knowledge Library)
5. **INFRASTRUCTURE & NET:** Hosts & DNS (`infrastructure` — `ASTRA-CORE`, `ASTRA-2`, `FILES`, `DNS & Protection`), Capability Registry (`service-registry`), Service Detail (`service-detail`)
6. **OPERATIONS & LOGS:** Unified Logs (`logs`), Incident Center (`incidents`), Recovery Library (`recovery`), Backup & Recovery (`backup`), Remote Terminal (`terminal`)
7. **ADMINISTRATION:** Credential Vault (`vault`), Audit Log (`activity`), Settings (`settings`)

---

## 3. Living Implementation Roadmap & Phase Status

| Phase | Scope | Status |
| :--- | :--- | :--- |
| **Phase A** | New Unified Application Shell, 7-Group Ecosystem Navigation, Live `⌘K` Global Search, Universal Capability Registry (`20` services), Universal Service Detail (`OBSERVE → INVESTIGATE → DIAGNOSE → ACT → VERIFY`), Live Operations Command Center | **Implemented (Checkpoint 1)** |
| **Phase B** | Dependency Graph, Unified Secret-Redacted Log Explorer (`journalctl` + Audit + Incidents), Incident/Recovery drill-down from Command Center & Service Detail | **Implemented (Checkpoint 1)** |
| **Phase C** | Home Command (Rooms/Lights/Switches/Climate/Fans/Scenes/Automations) + Full Home Assistant Entity Explorer & Attribute Inspector across all discovered domains | **Implemented (Checkpoint 1)** |
| **Phase D** | Live Plex Sessions, Persistent Viewing History Collector (`plex-history.sqlite3` with deduplication), Per-User & Household Analytics, Plex Remote Access Diagnostics, Libraries & Scan | **Implemented (Checkpoint 1)** |
| **Phase E** | Deep Sonarr/Radarr/Lidarr/Prowlarr/Maintainerr/FlareSolverr/qBittorrent/Gluetun/Music Assistant interactive consoles | **Partial** (Sonarr/Radarr/Prowlarr/qBit/Autonomy live in `integrations`; Lidarr/Maintainerr/Gluetun deep consoles queued next) |
| **Phase F** | Consolidated ASTRA Management Hub (live!) + Signed Core->Terminal remote command protocol (`ATLAS`/`SOVEREIGN` remote nav/screenshot/APK push) | **Hub Live; Remote Protocol Queued** |
| **Phase G** | Dedicated Security & SENTINEL live HLS camera wall, arm/disarm controls, lock/sensor dashboard | **Queued** (Core `/v1/cameras/*` ready to proxy) |
| **Phase H** | Cross-host Docker broker lifecycle actions, Synology DSM/SMART/RAID telemetry, Storage Growth Intelligence, Network Topology/Deco/TL-SG105E | **Queued** |
| **Phase I & J** | Allowlisted Config Editor, Operational Workflows, Backup Gap Closure (`FILES` `*arr`/Mobile/Plex history), WCAG 2.2 AA & Security Sign-off | **Queued** |
