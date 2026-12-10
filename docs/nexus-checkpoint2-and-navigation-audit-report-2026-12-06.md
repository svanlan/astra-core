# NEXUS — Navigation Integrity Audit & Checkpoint 2 Deployment Report

**Date:** December 6, 2026  
**Scope:** Mandatory Navigation & Functional Integrity Correction + Checkpoint 2 (Media & Transfers Consoles, Dependency-Aware Diagnostics, Expanded Multi-Host Logs, Security & SENTINEL)  
**Production Host:** `ASTRA-CORE` (`192.168.68.85`, `/opt/astra/releases/20261204T042810Z-rhOXxX`)  
**Status:** Deployed, 7/7 automated test suites passed, all 19 destinations verified in headless Chromium on `ASTRA-2` (`1440x900`), temporary `sudo` revoked (`CORE_SUDO_REVOKED_OK`)

---

## 1. Root Cause of `Media & Transfers` Defect & Architectural Corrections

- **Root Cause:** In Checkpoint 1, `Media & Transfers` in `NAV_GROUPS` was mapped to legacy route ID `integrations`, which rendered **System Integrations** (`nexus_admin_views.js`). Additionally, `index.html` loaded JS/CSS without cache-busting query strings, `navigate()` did not push browser history states (`pushState`/`popstate`), and unknown routes silently fell back to `overview`.
- **Architectural Corrections Deployed:**
  1. **Single Authoritative 19-Destination Navigation Registry (`nexus.js`):** Every primary destination now has a unique route ID, matching label, and dedicated view implementation (`Media & Transfers` -> `media-hub`; `Security & SENTINEL` -> `security-sentinel`; `System Integrations` -> `integrations` under `ADMINISTRATION`).
  2. **Browser History & Deep Links:** `navigate()` syncs `?view=<id>` via `history.pushState` and handles Back/Forward via `popstate`; explicit `LEGACY_ROUTES` map redirects old bookmarks cleanly; unknown routes render an explicit `Route Not Implemented` error card (zero silent fallback).
  3. **Automatic Asset Cache Busting (`astra_core/nexus.py`):** Serves `index.html` with boot-time `?v=<timestamp>` on all `.js` and `.css` assets so neither `ASTRA-2` kiosk nor macOS Chrome serves stale cached assets across deployments.
  4. **Permanent Navigation Smoke-Test Suite (`tests/test_nexus_navigation_smoke.py`):** Parses `NAV_GROUPS`, blocks deployment on duplicate IDs, missing view implementations, route regressions (`media-hub` vs `integrations`), or missing cache-busting query strings.

---

## 2. Complete 19-Destination Navigation Verification Matrix (Real Chromium on `ASTRA-2`, `1440x900`)

**Totals:** `19` destinations tested · `1` major routing defect (`Media & Transfers -> System Integrations`) corrected · `0` uncaught JS exceptions · `0` missing routes · `3` visual/API polish defects caught by live screenshot inspection and fixed locally (ready for next push).

| Navigation Label | Route ID | Before Correction | After Correction (Chromium `1440x900`) | Status |
| :--- | :--- | :--- | :--- | :--- |
| Live Operations | `command-center` | Functional | Rendered `Live Operations` | **Verified** |
| System Topology | `overview` | Functional | Rendered `System Topology` | **Verified** |
| Home Command | `home-command` | Functional | Rendered `Home Command` | **Verified** |
| All Entities | `ha-entities` | Functional | Rendered `All Entities` (`547` entities) | **Verified** |
| Plex & Analytics | `plex-monitor` | Functional | Rendered `Plex & Analytics` | **Verified** |
| **Media & Transfers** | `media-hub` | **BROKEN: opened `System Integrations`** | Rendered `Media & Transfers` (`Radarr`/`Sonarr`/`Prowlarr`/`Lidarr`/`qBittorrent`/`Maintainerr`/`FlareSolverr`/`Music Assistant`) | **Corrected & Verified** |
| **Security & SENTINEL** | `security-sentinel` | Missing | Rendered `Security & SENTINEL` (`3` live camera snapshots, `5` security devices) | **Implemented & Verified** *(CSS class fix applied locally for CSP snapshot sizing)* |
| ASTRA Workspace | `astra-hub` | Hub rendered, Direct tab blank | Rendered `ASTRA Workspace` | **Verified** *(local fix applied for `NEXUSDirect` export so Direct tab renders inline)* |
| Hosts & DNS | `infrastructure` | Functional | Rendered `Hosts & DNS` | **Verified** |
| Capability Registry | `service-registry` | Functional | Rendered `Capability Registry` (`20` services) | **Verified** |
| Unified Logs | `logs` | Functional | Rendered `Unified Logs` (`astra-core` + `Sonarr`/`Radarr`/`Prowlarr` API logs) | **Verified** |
| Incident Center | `incidents` | Functional (admin-locked) | Rendered `Incident Center` | **Verified** |
| Recovery Library | `recovery` | Functional (admin-locked) | Rendered `Recovery Library` | **Verified** |
| Backup & Recovery | `backup` | Functional (admin-locked) | Rendered `Backup & Recovery` | **Verified** |
| Remote Terminal | `terminal` | Functional | Rendered `Remote Terminal` | **Verified** |
| System Integrations | `integrations` | Collided with Media & Transfers | Rendered `System Integrations` at dedicated route | **Corrected & Verified** |
| Credential Vault | `vault` | Functional (admin-locked) | Rendered `Credential Vault` | **Verified** |
| Audit Log | `activity` | Functional | Rendered `Audit Log` | **Verified** |
| Settings | `settings` | Functional | Rendered `Settings` | **Verified** |

---

## 3. Live Radarr, Prowlarr & Ecosystem Diagnostics Findings

- **Radarr (`v6.4.4.10685`, `degraded`):** Exact underlying warning retrieved via `/nexus-api/investigate/radarr`: **`UpdateCheck (warning): New update is available: v7.0.3.10918`**. Root folder `/movies` (`3.7 TB free`), `qBittorrent`, `Gluetun`, and `AdGuard DNS` are all healthy; `1,460` movies (`1,459` monitored), `3` indexers, `6` quality profiles.
- **Prowlarr (`v2.7.0.5723`, `degraded`):** Exact underlying warning retrieved via `/nexus-api/investigate/prowlarr`: **`UpdateCheck (warning): New update is available: v3.1.0.5799`**. `FlareSolverr` (`v3.5.2`) and `AdGuard DNS` are healthy.
- **Sonarr (`v4.0.20.3014`, `operational`):** `0` health warnings.
- **Lidarr:** Reports `not_configured` cleanly (requires storing the Lidarr API key in Credential Vault under `lidarr`).
- **Maintainerr & FlareSolverr (`v3.5.2`):** Both `operational` on `ASTRA-CORE`.
- **qBittorrent & Gluetun:** VPN isolation verified; live `/app/version` plain-text parsing fix applied locally in `nexus_media_ops.py`.
- **Unified Log Explorer (`FILES` + `ASTRA-CORE`):** Verified live redacted log retrieval across `radarr` (`20` lines), `prowlarr` (`20` lines), `sonarr` (`20` lines), and `astra-core` (`150` lines).
- **Security & SENTINEL:** Discovered `3` cameras (`camera.basement_3d_printer_live_view`, `camera.jensen_s_room_jensens_bed_hd_stream`, `camera.jensen_s_room_jensens_bed_sd_stream`) with live on-demand snapshots proxied on `'self'`, plus `5` Home Assistant security devices.

---

## 4. Automated Test Results & Screenshots

- **7/7 Automated Test Suites Passed on `ASTRA-CORE`:** `test_navigation_registry_integrity`, `test_cache_busting_and_checkpoint2_endpoints`, `test_secret_redaction_in_log_explorer`, `test_plex_monitor_sessions_history_dedupe_and_remote_access`, `test_unified_platform_routes`, `test_action_registry_home_command_and_audit`, `test_astra_direct_streaming_voice_and_timers`.
- **Rendered Kiosk Screenshots (`ASTRA-2`, `1440x900`):**
  - `docs/screenshots/nexus-c2-media-hub.png`
  - `docs/screenshots/nexus-c2-security-sentinel.png`
  - `docs/screenshots/nexus-c2-logs.png`
  - `docs/screenshots/nexus-c2-astra-hub.png`
- **3 Polish Fixes Applied Locally (Ready for Next Push):**
  1. `nexus_ops.js` + `nexus.css`: Moved camera snapshot dimensions from inline `style` (blocked by strict `style-src 'self'` CSP) to `.cam-snap-img` CSS class.
  2. `nexus_platform.js`: Resolved `window.NexusDirect || window.NEXUSDirect` so the `ASTRA Direct` tab inside `ASTRA Workspace` renders immediately.
  3. `nexus_media_ops.py`: Read qBittorrent `/api/v2/app/version` as plain text instead of JSON so transfer rows populate cleanly.
