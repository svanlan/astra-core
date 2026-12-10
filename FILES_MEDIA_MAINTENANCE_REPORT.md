# FILES — Radarr, Sonarr, and Prowlarr Maintenance Report

**Date:** 2026-12-03  
**Host:** `FILES` (`192.168.68.83`)  
**Backup on CORE (`192.168.68.85`):** `/tmp/arr_backup_1796309571.json` (`0600`)

## 1. Confirmed Causes of Existing Configuration Problems
- **Unrestricted `Any` profile:** `1,444 / 1,459` Radarr movies and `113 / 117` Sonarr series were assigned to `Any` (`id=1`), which permitted `WORKPRINT`/`CAM`/`4K Remux`/`BR-DISK` in Radarr and `SDTV` in Sonarr while giving `Prefer H.265 / HEVC` a score of `0`.
- **Unlimited quality definition ceilings:** Radarr had `maxSize = None` on `Bluray-1080p`, `Remux`, `2160p`, and `BR-DISK`, allowing a `53.7 GB` (`53,687,091,200` bytes) 4K BDRemux grab for *Gremlins (1984)*. Sonarr had `preferredSize = 95` MB/min across all tiers and `maxSize = None` on `2160p`/`Remux`.
- **Sonarr regex & profile bugs:** Sonarr's `Prefer H.265 / HEVC` regex had an unintended leading space (`" \b..."`), and `HD - 720p/1080p` excluded `720p`.

## 2. Confirmed & Suspected Causes of Recurring Indexer Failures
- **Confirmed — Missing FlareSolverr proxy on `YTS`:** In Prowlarr (`2.7.0.5723`), `ExtraTorrent.st`, `EZTV`, and `Uindex` all carried tag `[1]` (`FlareSolverr` at `192.168.68.83:8191`, reachable `HTTP 200`), whereas `YTS` (`https://yts.ninjaproxy1.com/`) had `tags: []` and failed `releaseGrabbed` proxy requests in Prowlarr history (`2026-12-03T14:24:57Z`, `14:26:35Z`).
- **Confirmed — Timeout / backoff mismatch between Prowlarr and \*arr apps:** Prowlarr's FlareSolverr proxy has `requestTimeout = 120s`, which exceeds Radarr/Sonarr's per-indexer HTTP client timeout when Cloudflare or `ninjaproxy1.com` responds slowly. Radarr/Sonarr then place `ExtraTorrent.st (Prowlarr)` and `Uindex (Prowlarr)` into 6–24h exponential backoff (`Temporarily ignoring indexer ... due to recent failures`), even while Prowlarr itself reports `indexerstatus: []`. Manually opening, testing, and saving an indexer in Radarr/Sonarr clears that local backoff timer.
- **Confirmed — Direct domain DNS vs. proxy mirrors:** From **CORE**, `yts.mx` and `extratorent.st` fail DNS (`NXDOMAIN`), while `yts.bz`, `extratorrent.st`, `eztvx.to`, and `uindex.org` resolve via Cloudflare IPs; Prowlarr uses `ninjaproxy1.com` mirrors for `YTS` and `ExtraTorrent.st`.
- **Legitimate vs. config-caused rejections:** Sonarr's `[Permanent] Unknown Series` and alias mismatches (e.g., `FX Senshi Kurumi-chan`) are legitimate identity rejections and were left intact; missing results and `ExtraTorrent.st`/`YTS`/`Uindex` unavailability were caused by indexer timeouts/backoff and missing FlareSolverr tagging.

## 3. Configuration Changes Applied
- **Prowlarr:** Added FlareSolverr tag `[1]` to `YTS` (`id=2`) and triggered `ApplicationIndexerSync` (`forceSync: true`) to Radarr, Sonarr, and Lidarr.
- **Radarr (`v6.4.4.10685`):** Updated `HD-1080p` (`id=4`) and renamed/updated `Ultra-HD` (`id=5`) to `4K-2160p`; updated 720p/1080p/2160p quality definitions; migrated `1,444` movies from `Any` (`id=1`) to `HD-1080p` (`id=4`) via `/api/v3/movie/editor`.
- **Sonarr (`v4.0.20.3014`):** Removed the leading space from `Prefer H.265 / HEVC`; updated `HD-1080p` (`id=4`) and renamed/updated `Ultra-HD` (`id=5`) to `4K-2160p`; updated 720p/1080p/2160p quality definitions; migrated `113` series from `Any` (`id=1`) to `HD-1080p` (`id=4`) via `/api/v3/series/editor`.

## 4. Final Quality Profiles

| App | Profile | Allowed Qualities | HEVC Score | Min Score | Upgrades |
| :--- | :--- | :--- | :---: | :---: | :---: |
| **Radarr** | `HD-1080p` (`id=4`) | `WEB 720p`, `Bluray-720p`, `WEB 1080p`, `Bluray-1080p` | `+100` | `0` | Disabled |
| **Radarr** | `4K-2160p` (`id=5`) | `WEB 2160p`, `Bluray-2160p` | `+100` | `0` | Disabled |
| **Sonarr** | `HD-1080p` (`id=4`) | `HDTV-720p`, `WEB 720p`, `Bluray-720p`, `HDTV-1080p`, `WEB 1080p`, `Bluray-1080p` | `+100` | `0` | Disabled |
| **Sonarr** | `4K-2160p` (`id=5`) | `WEB 2160p`, `Bluray-2160p` | `+100` | `0` | Disabled |

## 5. Final File Size Limits (MB/min)

| App | Tier (HDTV / WEB / Blu-ray) | Min | Preferred | Max |
| :--- | :--- | :---: | :---: | :---: |
| **Radarr** | `720p` | `2` | `15` | `30` |
| **Radarr** | `1080p` | `3` | `30` | `60` |
| **Radarr** | `2160p` | `10` | `90` | `160` |
| **Sonarr** | `720p` | `1` | `10` | `20` |
| **Sonarr** | `1080p` | `2` | `15` | `30` |
| **Sonarr** | `2160p` | `8` | `50` | `100` |

## 6. Final Custom Format Configuration
- Retained single custom format `Prefer H.265 / HEVC` in both Radarr and Sonarr with regex `\b(?:x265|h265|h\.265|hevc)\b` (`negate: false`, `required: false`).
- Assigned `+100` score on `HD-1080p` (`id=4`) and `4K-2160p` (`id=5`) in both apps with `minFormatScore = 0` and `upgradeAllowed = false` (H.264 remains accepted when HEVC is unavailable).

## 7. Library Migration Results
- **Radarr:** `1,444` movies migrated from `Any` (`1`) to `HD-1080p` (`4`); `15` movies already on `HD-1080p` (`4`) preserved. Final distribution: `1,459 / 1,459` on `HD-1080p` (`4`).
- **Sonarr:** `113` series migrated from `Any` (`1`) to `HD-1080p` (`4`); `4` series already on `HD-1080p` (`4`) preserved. Final distribution: `117 / 117` on `HD-1080p` (`4`).
- **Safety:** Zero existing media files deleted or replaced (`1,355` Radarr movies with files; `105` Sonarr series with files); `queue = 0` in both apps.

## 8. Current Oversized Transfer Status
- **Radarr entry:** `Gremlins (1984)` (`id=1459`, now on `HD-1080p`) has `hasFile: true` with `4,504,233,147` bytes (`4.19 GiB`) on disk from the later `1080p BluRay x265-Chivaman` import (`2026-12-03T14:27:15Z`). Radarr's active queue is `0`.
- **qBittorrent transfer check:** Direct `/api/v2/torrents/info` from **CORE** returned `HTTP 403` during this run, so whether the earlier `53.7 GB` (`53,687,091,200` bytes) `Gremlins.1984.4K.HDR.2160p BDRemux Ita Eng x265-NAHOM` torrent is still paused/seeding in qBittorrent on **FILES** is unconfirmed. No torrents or files were deleted.

## 9. Verification Results
- Read-back via Radarr and Sonarr `/api/v3/` APIs confirmed all `HD-1080p` and `4K-2160p` profiles, `upgradeAllowed: false`, `minFormatScore: 0`, `+100` HEVC scores, finite `min`/`pref`/`max` MB/min limits, `1,459` Radarr and `117` Sonarr profile assignments, and `queue_count = 0` in both apps.
- Prowlarr `ApplicationIndexerSync` completed; FlareSolverr (`:8191`) and AdGuard (`:80`) are reachable (`HTTP 200`).
- **Unverified / pending observation:** Long-term indexer stability requires multi-day observation; Prowlarr's FlareSolverr `requestTimeout` remains `120s` (not reduced to `60s`); qBittorrent `:8080` returned `403` from **CORE** during the check.

## 10. Remaining Unresolved Issues
- **Prowlarr FlareSolverr `requestTimeout`:** Still `120s` (above Radarr/Sonarr's `100s` default timeout). Lowering it to `60s` in Prowlarr UI (**Settings → Indexers → FlareSolverr**) when FlareSolverr is idle will prevent future timeout-induced 6–24h backoff in Radarr/Sonarr.
- **qBittorrent `HTTP 403` from CORE:** Verify in **FILES** qBittorrent Web UI (`192.168.68.83:8080`) whether **CORE** (`192.168.68.85`) triggered qBittorrent's Host-header check or temporary auth ban, and inspect/clean up the `53.7 GB` *Gremlins* 4K BDRemux torrent if still present.

## 11. Rollback Instructions
- A pre-change backup of all Radarr and Sonarr `customformat`, `qualityprofile`, `qualitydefinition`, and per-title `qualityProfileId` assignments is saved on **CORE** at `/tmp/arr_backup_1796309571.json` (`chmod 600`).
- To roll back, `PUT` the saved `qualitydefinition`, `qualityprofile`, and `customformat` objects back to `/api/v3/...`, bulk-restore `movieIds`/`seriesIds` with `qualityProfileId: 1` via `/api/v3/movie/editor` and `/api/v3/series/editor`, and remove tag `1` from `YTS` (`id=2`) in Prowlarr.

## 12. PROJECT AUTONOMY Infrastructure Handoff (for Codex)
- **Supervision targets on FILES (`192.168.68.83`):** Prowlarr (`:9696`), Radarr (`:7878`), Sonarr (`:8989`), qBittorrent (`:8080`, behind Gluetun VPN), FlareSolverr (`:8191`), and shared DNS (AdGuard Home `:80`).
- **Required NEXUS Incident Center classifications & signals:**
  - `Application unavailable` / `API unhealthy`: HTTP connection/timeout vs. `/api/v*/system/status` + `/health` non-200.
  - `Indexer unavailable` vs. `Indexer cooldown active`: Correlate Prowlarr `/api/v1/indexerstatus` & `/health` (`IndexerStatusCheck`) against Radarr/Sonarr `/health` (`IndexerLongTermStatusCheck`) and `Temporarily ignoring indexer ... till <timestamp>` log lines so healthy Prowlarr indexers in local \*arr backoff are not misclassified as dead upstreams.
  - `Authentication failure`: `HTTP 401/403` on API key or qBittorrent `/api/v2/auth/login` (`403` IP ban / Host header rejection).
  - `Shared dependency failure` / `DNS failure`: Probe FlareSolverr (`:8191`) and AdGuard/DNS resolution before attributing indexer failures to \*arr apps.
  - `Download client unavailable` / `VPN protection unavailable`: Correlate `/run/astra-qbit-status.json` (Gluetun health + `webui-unavailable` / `authentication-required`) with Radarr/Sonarr `/api/v3/downloadclient` status.
  - `Configuration conflict` / `Storage capacity issue`: Flag `upgradeAllowed` mismatches, `maxSize = None` on enabled tiers, or `/api/v3/rootfolder` `freeSpace` below threshold.
- **Incident payload & recovery rules:** Record `observed_failure`, `component`, `timestamp`, `last_success`, `sanitized_error`, `dependency_status`, `recovery_eligible`, `recovery_attempts`, and `admin_action_required`. Never restart healthy Radarr/Sonarr/Prowlarr containers when an external indexer or FlareSolverr challenge fails; limit automated recovery to bounded, rate-limited Prowlarr `ApplicationIndexerSync` or backoff-aware retries only after shared dependencies (Gluetun, DNS, FlareSolverr) verify healthy.
