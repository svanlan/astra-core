# PROJECT ASTRA: Deployment Status

**Revision date:** December 1, 2026  
**Repository branch:** `main`  
**Overall release classification:** `NOT READY` (build 84 is `IMPLEMENTED` in the local repository; live Core deployment, `pytest` execution, and on-device ATLAS/SOVEREIGN verification are pending execution outside the sandbox).

---

## Component Status

| Component | Target Version / Release | Last Observed Live State | Current Status | Notes |
| --- | --- | --- | --- | --- |
| **Git Repository (`~/Astra`)** | `v0.8.5` (`QT_ANDROID_VERSION_CODE 84`) | Local `main` branch (`b13875b`+) | `IMPLEMENTED` | Clean working tree; secrets, `*.apk`, `*.sqlite3`, and `/build/` excluded via `.gitignore`. |
| **ASTRA-CORE (`192.168.68.85`)** | `v0.8.5` (with music ticket fix, YouTube, Plex shuffle) | Last documented release `20261129T053105Z-gNvdbi` (Nov 29) | `UNKNOWN` (live SSH blocked in sandbox) | Needs `./tools/build-and-push` from Mac terminal; rollback target preserved via `deploy.sh`. |
| **ASTRA-2 (`192.168.68.81`)** | Ollama `qwen3:4b-instruct-2507-q4_K_M` + NEXUS kiosk | Last documented operational Nov 29 | `UNKNOWN` (live SSH blocked in sandbox) | Needs live check of `systemctl --user status astra-nexus-tunnel nexus-kiosk astra-2-watchdog.timer`. |
| **NEXUS (`127.0.0.1:8766`)** | Bundled in `astra_core/nexus_web/` + `nexus.py` | Last documented operational Nov 29 | `DEPLOYED` (stale until Core deploy) | `/nexus-api/status` updated in repo to include `"music"` diagnostics. |
| **ATLAS (`R5GL94WRD1D`)** | `0.8.5`, Android build `84` | Last documented verified build `57` | `UNKNOWN` (ADB blocked in sandbox) | Needs `adb -s R5GL94WRD1D install -r build/milestone1-android/android-build/build/outputs/apk/debug/android-build-debug.apk`. |
| **SOVEREIGN (`G001KT0614320R44`)** | `0.8.5`, Android build `84` | Last documented verified build `57` | `UNKNOWN` (ADB blocked in sandbox) | Needs `scp` + `adb -s G001KT0614320R44 install -r /tmp/astra.apk` via ASTRA-2. |
| **FILES (`192.168.68.83`)** | Synology DS923+ (Plex, Docker, HA, backups) | Plex & backups operational; SSH `Permission denied` | `BLOCKED` (for SSH inspection) | Needs Synology SSH username to inspect `/volume1/docker` for Eufy C220. |
| **Home Assistant** | Existing REST/WS integration | Connected (~350 entities) | `VERIFIED` (prior session) | Eufy C220 (`T8506`) integration pending NAS SSH + Eufy guest Admin account. |
| **Music Assistant** | Existing API + YT Music + Loveline | Connected; pre-fix hit 512-ticket limit | `IN PROGRESS` | Ticket lifecycle fix `IMPLEMENTED` in repo; awaiting Core deploy + live test. |

---

## Verification & Rollback Record

- **Static checks passed in sandbox:**
  - `python3 -m py_compile astra_core/*.py astra_core/home/*.py tests/test_music.py tests/test_core_api.py` (exit `0`)
  - `/Users/sheavanlaningham/Qt/6.12.0/macos/bin/qmllint` on `Main.qml`, `LiveCameraView.qml`, `MediaSurface.qml`, `ConsoleHeader.qml`, `UnifiedPlayer.qml`, `CinemaDetail.qml`, `CinemaScreen.qml`, `LightingScreen.qml`, `AudioScreen.qml` (exit `0`)
- **Checks blocked in sandbox (must run locally):**
  - `pytest` (`build/ubuntu3144-core-check/bin/pytest` interpreter outside sandbox-connected folders)
  - `./tools/build-and-push` (LAN SSH denied by sandbox policy)
  - `adb` device inspection & APK install (`tcp:5037` smartsocket denied in sandbox)
- **Rollback readiness:** `deployment/ubuntu/deploy.sh` preserves the prior `/opt/astra/current` release target and `prune-releases.sh` protects active + rollback + 5 newest completed releases.
