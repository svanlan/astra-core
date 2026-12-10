# PROJECT ASTRA: Known Issues and Blockers

**Revision date:** December 3, 2026

---

## P0 SENTINEL playback regression (fixed on ATLAS build 88)

ATLAS build 87 passed sound-trigger delivery and failed physical playback acceptance. The reported symptoms were an initial black frame and recurring frame-rate jumps. Build 85 media libraries match build 87. The committed relay already contains timestamp normalization, keyframe gating and live-edge startup; no separate Gemini commit was found in this history. The active CORE retains those controls. The client allowed simultaneous views of one entity to accept each other's stream setup responses. ATLAS logs showed decoder teardown and reinitialization. Build 88 scopes replies to the requesting player and releases the covered preview. The operator physically confirmed two successful sound alerts and smooth playback. ADB confirmed monitoring stayed armed. CORE buffered delivery remains active and SOVEREIGN remains on build 85.

## 1. Remaining Verification & Operational Gaps

| ID | Severity | Issue / Gap | Recommended Resolution |
| --- | --- | --- | --- |
| **VER-01** | Medium | **Build 85 is installed on both terminals.** ATLAS live feed was physically verified. Real alert-triggered interruption and restoration remain unverified. | Verify a real alert and media restoration on the existing installation before considering a rebuild. |
| **VER-02** | Medium | **Sustained live music playback & ticket lifecycle unverified on hardware.** All 4 `tests/test_music.py` automated tests pass, but prolonged live playlist playback on ATLAS and SOVEREIGN needs hardware verification. | Play multi-track playlists on both tablets and inspect `/v1/music/diagnostics`. |
| **VER-03** | Low | **Multi-day storage growth & live `prune-releases.sh --preview` unverified.** Current Core baseline is healthy (`45 GB / 468 GB`, `11%`, `~3.8 GB` releases, `64 MB` journals), but multi-day trend and standalone preview execution remain open. | Monitor Core disk usage over several days and run `prune-releases.sh --preview` when convenient. |
| **VER-04** | Medium | **Full disaster recovery restoration untested.** Nightly (`03:00:45 CST`) and pre-deploy (`19:43:41 CST`, `astra-20261202T014338Z.tar.gz.age`) encrypted backups succeeded, but offline decryption + restore has not been exercised. | Perform a controlled isolated restore test when scheduled. |

*(Previously open blockers `BLK-01` Core/APK deployment and `BLK-02` `pytest` execution are **RESOLVED** as of `c52ea90` / `20261202T014501Z-WGJ6EL`.)*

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
| **TD-04** | Low | **NEXUS 3.0: APEX served in production. Fullscreen kiosk rendering remains to be verified.** `astra_core/nexus_web/` now renders `music` diagnostics, `1h/24h/7d` trends, interactive topology, GPU/VRAM, and `/nexus-admin/audit`. | Verify the existing ASTRA-2 fullscreen kiosk. |
| **TD-05** | Low | **Android 9 (`SOVEREIGN`) lacks Android 10+ thermal listener.** | Documented platform limitation; display/dimming relies on battery/clock rules on SOVEREIGN. |
