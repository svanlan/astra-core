# PROJECT ASTRA: Known Issues and Blockers

**Revision date:** December 1, 2026

---

## 1. Release Blockers (Before Declaring Build 84 `STABLE`)

| ID | Severity | Issue / Blocker | Recommended Resolution |
| --- | --- | --- | --- |
| **BLK-01** | High | **Build 84 APK & matching Core not yet deployed or verified on hardware.** Local repo is at `v0.8.5` build `84`, ahead of deployed Core (`20261129T053105Z-gNvdbi`) and tablets (build `57`). | Run `./tools/build-and-push` from `~/Astra`, install APK on ATLAS (`R5GL94WRD1D`) and SOVEREIGN (`G001KT0614320R44`), and verify all features on-device. |
| **BLK-02** | High | **`tests/test_music.py` fix pending re-run.** Initial run hit 4 test-harness failures (`_FakeAsyncClient` missing `__aenter__`/`__aexit__` and missing terminal auth headers on `/v1/music/diagnostics`); `tests/test_music.py` has been updated and awaits local `pytest` re-run. | Run `build/ubuntu3144-core-check/bin/pytest -v tests/test_music.py tests/test_core_api.py tests/test_plex.py tests/test_cameras.py tests/test_media.py tests/test_deployment.py tests/test_nexus.py` locally. |
| **BLK-03** | Medium | **Live Core storage & post-cleanup growth unverified in this session.** `storage.md` traced 41 GiB to old deployment releases, and `prune-releases.sh` exists, but live `df -h /` and watchdog trends on `ASTRA-CORE` were not queried. | Run `sudo bash deployment/ubuntu/prune-releases.sh --preview` and `df -h /` on `ASTRA-CORE` before/after deployment. |

---

## 2. Blocked Feature Work

| ID | Severity | Issue / Blocker | Recommended Resolution |
| --- | --- | --- | --- |
| **BLK-04** | Medium | **Eufy Smart Lock C220 (`T8506`) blocked on credentials/access.** `ssh 192.168.68.83` (`FILES`) returned `Permission denied` for default user, and no dedicated Eufy guest Admin account exists yet. | Provide Synology NAS SSH username and dedicated Eufy guest Admin credentials, then deploy `bropat/eufy-security-ws:1.9.9` + `fuatakgun/eufy_security` on `FILES`. |
| **BLK-05** | Low | **ASTRA Core Home Assistant integration only discovers `light` and `camera` domains.** `astra_core/home/lighting.py` filters out `lock` and `sensor` entities. | Extend `astra_core/home/` in a dedicated task after C220 is verified in Home Assistant. |

---

## 3. External Dependency Issues & Technical Debt

| ID | Severity | Item | Notes |
| --- | --- | --- | --- |
| **TD-01** | Medium | **`bropat/eufy-security-ws` archived upstream (Sep 12, 2026).** Development moved to `mega-yfue/eufy-sdk`. | Pin `bropat/eufy-security-ws:1.9.9` for C220/T8506; evaluate `mega-yfue/eufy-sdk` later. |
| **TD-02** | Low | **Legacy `YouTubeBrowser.java` / `CoreClient::openYouTube` still in repo.** Superseded by native in-app YouTube (`astra_core/youtube.py`, `CinemaScreen.qml`). | Retain for now; remove in a cleanup task after native YouTube is verified on both tablets. |
| **TD-03** | Low | **External Bluetooth speaker experiment on ATLAS.** Previously did not route audio reliably; top-bar audio output selector (`ConsoleHeader.qml`) is implemented as a secondary control. | Primary multi-room audio direction is network speakers via Music Assistant. |
| **TD-04** | Low | **NEXUS UI does not yet render new `music` diagnostics or multi-day disk growth trends.** `/nexus-api/status` exposes `music` diagnostics, but `nexus_web/nexus.js` needs a widget update in a future NEXUS milestone. | Tracked under NEXUS telemetry backlog. |
| **TD-05** | Low | **Android 9 (`SOVEREIGN`) lacks Android 10+ thermal listener.** | Documented platform limitation; display/dimming relies on battery/clock rules on SOVEREIGN. |
