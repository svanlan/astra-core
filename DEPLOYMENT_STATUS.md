# PROJECT ASTRA: Deployment Status

**Revision date:** December 1, 2026 (20:00 CST)  
**Repository branch / HEAD (pre-doc update):** `main` at `c52ea90`  
**Overall release classification:** **`STABLE WITH KNOWN LIMITATIONS`** (Core deployed, 67/67 targeted regression tests passed, ATLAS and SOVEREIGN both confirmed on build 84 via ADB; full on-device smoke testing of all build 84 features, sustained music playback, multi-day storage monitoring, and DR restoration remain open).

---

## Component Status

| Component | Deployed Version / Release | Verified Evidence (Dec 1, 2026) | Status | Notes |
| --- | --- | --- | --- | --- |
| **Git Repository (`~/Astra`)** | `v0.8.5` (`QT_ANDROID_VERSION_CODE 84`) | `c52ea90`; 67/67 targeted `pytest` tests passed in `1.31s` | `VERIFIED` | Clean tree; no production code changes in corrective test commits `2f7b7dd`, `c52ea90`. |
| **ASTRA-CORE (`192.168.68.85`)** | `v0.8.5`, release `20261202T014501Z-WGJ6EL` | Active since `2026-12-01 19:45:28 CST`, `0` restarts; disk `45 GB / 468 GB` (`11%`, `399 GB` free); journals `64 MB`; release storage `~3.8 GB` (5 prior releases ~646 MB each) | `DEPLOYED` | Deployed via `build-and-push`; `deploy.sh` pruning protects active + prior release. |
| **ASTRA-2 (`192.168.68.81`)** | Ollama `qwen3:4b-instruct-2507-q4_K_M` + NEXUS kiosk | ASTRA-2 recovery snapshot & Core watchdog completed successfully | `DEPLOYED` | Fullscreen kiosk rendering of latest telemetry still needs visual check. |
| **NEXUS (`127.0.0.1:8766`)** | Bundled in `20261202T014501Z-WGJ6EL` | `/nexus-api/status` includes `"music"` diagnostics | `DEPLOYED` | Next major milestone: **NEXUS 3.0** (after build 84 on-device smoke testing). |
| **ATLAS (`R5GL94WRD1D`)** | `0.8.5`, Android build `84` | Confirmed installed via ADB | `DEPLOYED` | Critical build 84 on-device smoke testing pending. |
| **SOVEREIGN (`G001KT0614320R44`)** | `0.8.5`, Android build `84` | Upgraded from build 83 to build 84, confirmed via ADB | `DEPLOYED` | Critical build 84 on-device smoke testing pending. |
| **FILES (`192.168.68.83`)** | Synology DS923+ (Plex, Docker, HA, backups) | Nightly backup `03:00:45 CST` + pre-deploy encrypted backup `19:43:41 CST` (`astra-20261202T014338Z.tar.gz.age`, SHA256 `13f9e00ed5ce65fd854436fb7d136b912b491c7fa45c467ba4fe2ac3b4da3d99`) | `VERIFIED` (backups/Plex) / `BLOCKED` (Eufy SSH) | Needs NAS SSH user + Eufy guest Admin account for C220 lock work. |
| **Home Assistant** | Existing REST/WS integration | Connected | `VERIFIED` (prior) | Eufy C220 (`T8506`) pending NAS/Eufy credentials. |
| **Music Assistant** | Existing API + YT Music + Loveline | 67/67 unit/integration tests pass (`test_music.py` 4/4) | `DEPLOYED` | Sustained live playback & ticket lifecycle on tablets still pending hardware verification. |

---

## Remaining Verification Limitations

- Full disaster recovery restoration from `.tar.gz.age` has not been tested.
- Multi-day storage growth stability has not yet been established (current baseline: 45 GB / 11% used).
- `deploy.sh` release pruning logic was reviewed, but an independent live `prune-releases.sh --preview` was not executed.
- Full functional smoke testing of all build 84 features (HOME redesign, compact camera switch, fullscreen music/Loveline artwork, TV episode shuffle, native YouTube, Bluetooth output selector) and sustained live music playback remain pending on ATLAS and SOVEREIGN.
