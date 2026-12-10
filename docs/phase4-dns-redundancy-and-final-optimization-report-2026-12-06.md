# Phase 4 — Redundant AdGuard DNS, `/22` Subnet Correction & Final `FILES` Optimization Report

- **Date:** 2026-12-06
- **Hosts:** `ASTRA-CORE` (`192.168.68.85/22`), `FILES` (`192.168.68.83/22`)
- **Status:** Completed and verified in production (both AdGuard servers passed independent resolution, IPv6, and filtering tests; temporary `sudo` revoked on both hosts; household router DHCP/DNS left untouched for your manual cutover)

## 1. Router Ecosystem & Verified LAN Subnet

- **Router Model:** **TP-Link Deco XE75 Pro** (`hw_version: 2.0`), 3-node mesh (`Living Room Deco`, `Office Deco`, `Main Bedroom Deco`)
- **Firmware Version:** **`1.3.1 Build 20251023 Rel. 47884`**
- **Verified LAN Subnet:** **`192.168.68.0/22`** (`192.168.68.1 – 192.168.71.254`, gateway `192.168.68.1`)
  - Confirmed on `ASTRA-CORE` (`wlp2s0`: `192.168.68.85/22`, route `192.168.68.0/22`) and `FILES` (`eth0`: `192.168.68.83/22`).
- **IPv6 Compatibility:** IPv6 remains enabled on `ASTRA-CORE` (`fe80::933d:7ece:a048:efc2/64` on `wlp2s0`, `avahi-daemon` `active`, `matter-server` `Up (healthy)`).

## 2. Redundant AdGuard Home Deployment & `/22` Client Permissions

### Primary (`FILES` — `192.168.68.83`) & Secondary (`ASTRA-CORE` — `192.168.68.85`) Configuration
- **Client Access Control (`allowed_clients`):** Updated on **both** primary (`FILES`, backed up `AdGuardHome.yaml.bak-*`) and secondary (`ASTRA-CORE`) from unrestricted `[]` to:
  - `192.168.68.0/22` (verified household LAN subnet)
  - `127.0.0.0/8` and `::1/128` (loopback)
  - `172.16.0.0/12` (local Docker bridges)
  - `fe80::/10` and `fc00::/7` (IPv6 link-local & ULA for Home Assistant/Matter/LAN IPv6 clients)
- **Centralized Docker Compose Integration (`ASTRA-CORE`):**
  - Added `adguardhome` (`adguard/adguardhome:latest`) to `/opt/astra/docker/docker-compose.yml` (versioned in `deployment/core-docker/docker-compose.yml`) and started with `--no-recreate` so all 6 existing Phase 3 containers stayed up continuously.
  - Persistent config/work stored at `/var/lib/astra/adguardhome/{conf,work}` with cloned filtering lists, rules, and credentials from `FILES`.
  - Added `adguardhome` to `deployment/core-docker/collect-core-docker-status.py` (`44.8 MiB` RAM).

### Independent DNS Resolution, IPv6 & Filtering Verification

| Test Query | Primary (`192.168.68.83`) | Secondary (`192.168.68.85`) | Result |
| :--- | :--- | :--- | :--- |
| `example.com` (`A`) | `104.20.23.154`, `172.66.147.243` | `104.20.23.154`, `172.66.147.243` | **PASS** |
| `example.com` (`AAAA` IPv6) | `2606:4700:10::ac42:93f3`, `2606:4700:10::6814:179a` | `2606:4700:10::ac42:93f3`, `2606:4700:10::6814:179a` | **PASS** |
| `doubleclick.net` (`A`) | `0.0.0.0` (blocked) | `0.0.0.0` (blocked) | **PASS** |
| `adservice.google.com` (`A`) | `0.0.0.0` (blocked) | `0.0.0.0` (blocked) | **PASS** |

## 3. Plex `/22` Subnet Correction (`ASTRA-CORE`)

- Audited `/var/lib/plexmediaserver/Library/Application Support/Plex Media Server/Preferences.xml`.
- Detected a `/24` LAN subnet entry (`192.168.68.0/24` / `255.255.255.0`), backed up `Preferences.xml`, updated it to **`192.168.68.0/22`** (`255.255.252.0`), and restarted `plexmediaserver.service` (`active`).

## 4. Synology Drive & Synology Photos Optimization (`FILES`)

- Final reverse-dependency check confirmed only `Spreadsheet` and `UniversalViewer` referenced `SynologyDrive`, with zero production ASTRA/Docker/media dependencies.
- Stopped and paused (without uninstalling):
  - `SynologyDrive`: **`stop`**
  - `SynologyPhotos`: **`stop`**
- Kept operational:
  - `SynoFinder` (Universal Search): **`running`**

## 5. DNS Security, Port Bindings & Firewall Audit

- **`ASTRA-CORE` (`192.168.68.85`):**
  - Secondary AdGuard DNS is bound strictly to **`192.168.68.85:53`** (TCP/UDP), avoiding any conflict with Ubuntu `systemd-resolved` (`127.0.0.53:53`, `127.0.0.54:53`) and restricting exposure to the LAN interface.
  - AdGuard Web UI is bound strictly to `127.0.0.1:8082` and `192.168.68.85:8082`.
  - UFW is `inactive` (host sits behind the Deco XE75 Pro NAT firewall; all non-host Docker ports are explicitly bound to loopback/LAN IP only, and AdGuard enforces `allowed_clients` at the application layer).
- **`FILES` (`192.168.68.83`):**
  - Primary AdGuard listens on port `53` (TCP/UDP) and web UI `8082`/`3000`, now restricted via `allowed_clients` to `192.168.68.0/22` + local/Docker/IPv6-local ranges.
  - All Phase 3 services, rollback containers on `FILES`, and original media files remain untouched.
- **Security Cleanup:** Removed `/etc/sudoers.d/99-astra-phase4` and verified `CORE_SUDO_REVOKED_OK` and `FILES_SUDO_REVOKED_OK`.

## 6. Post-Phase-4 Resource Utilization

| Host | Available RAM | Swap Used | Active Swap-In/Out | CPU Load | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`FILES`** (`192.168.68.83`) | **`1,933 MiB`** / `3,890 MiB` (`50.4%` used) | **`1,121 MiB`** / `4,383 MiB` (`25.6%`) | **`0.0/s` in · `0.0/s` out** | `0.93, 0.67, 0.58` | Down from `695 MiB` avail / `55.7%` swap at start of remediation |
| **`ASTRA-CORE`** (`192.168.68.85`) | **`25,498 MiB`** / `30,851 MiB` | **`57 MiB`** / `8,191 MiB` | `0.0/s` | `1.07, 0.54, 0.47` | All 7 Compose containers + Core + Plex + Kokoro + Ollama `active` |

## 7. Ready for Manual Deco XE75 Pro DNS Configuration (Not Changed Automatically)

Because both AdGuard servers passed independent resolution, IPv6, and filtering tests, you can safely configure redundant household DNS in the **TP-Link Deco app**:

1. Open **Deco App -> More -> Advanced -> DHCP Server** (or **Internet Connection -> IPv4 -> DNS**).
2. Set **Primary DNS:** `192.168.68.83` (`FILES`)
3. Set **Secondary DNS:** `192.168.68.85` (`ASTRA-CORE`)
4. Save and let clients renew DHCP leases (or toggle Wi-Fi on one test device first to verify).
5. Manage either AdGuard Web UI at `192.168.68.83:8082` (primary) or `192.168.68.85:8082` (secondary).
