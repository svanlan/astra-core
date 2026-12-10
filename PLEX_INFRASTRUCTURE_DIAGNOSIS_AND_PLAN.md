# Plex Infrastructure Performance Overhaul — Diagnosis, Architecture Evaluation & Migration Plan

**Date:** 2026-12-05  
**Scope:** End-to-end investigation of ~15s native Plex playback startup latency, ASTRA vs. native Plex playback discrepancy, `FILES` NAS resource exhaustion, `ASTRA-2` GPU driver mismatch, Option D (`ASTRA-CORE`) architecture evaluation, and NEXUS telemetry expansion.

---

## 1. Executive Summary

- **Why ASTRA on `ATLAS` loads Plex faster than native Plex clients:** ASTRA bypasses Plex's `playQueues`, `checkFiles=1`, Media Decision Engine (`/video/:/transcode/universal/decision`), `ultrablur`, and thumbnail transcode storms—resolving the file path in a single lightweight `GET /library/metadata/{id}` request and proxying HTTP `Range` requests directly to `/library/parts/.../file.ext`. Native Plex clients issue 15+ concurrent thumbnail transcodes + `playQueues` + `checkFiles=1` + MDE + `ultrablur` before requesting the first video byte, incurring **4–6+ seconds** of server-side API latency on a swap-thrashing NAS before client buffering even begins.
- **Primary Root Cause on `FILES` (`192.168.68.83`, Synology DS923+):** Severe **RAM exhaustion (3.8 GiB total)** causing **3.1–3.2 GiB / 4.3 GiB swap thrashing** (`zram0`/`zram1` 100% full + `820 MB` on 4-disk HDD RAID1 `md1` swap with `w_await = 370.44 ms` and `122.66%` utilization), compounded by **CPU-only software transcoding & subtitle burn-in** (`180%` CPU, `302 MB` RSS) on the Ryzen R1600 (no GPU/iGPU) and **uncheckpointed SQLite WALs** (`187 MB` `library.db-wal` + `333 MB` `blobs.db-wal`) on spinning HDDs.
- **Recommended Architecture:** **Option D — Migrate Plex Media Server to `ASTRA-CORE` (`192.168.68.85`)** (Ryzen 7 6800H 16 threads, 30 GiB RAM / `25 GiB` available, `394 GB` free NVMe SSD, Radeon 680M VCN 3.1 iGPU, current load `0.15–0.25`) while keeping all media files on `FILES` via a read-only NFS/SMB mount. This avoids adding the gaming PC as a 24/7 infrastructure dependency and relieves `FILES` of its heaviest RAM/CPU/IO consumer.
- **`ASTRA-2` (`192.168.68.81`) NVIDIA Mismatch:** Confirmed kernel module `580.178.04` (loaded at boot) vs. on-disk kernel module & userspace libraries `580.196.07` (upgraded Dec 4; `/var/run/reboot-required` present). **A reboot alone resolves it.**
- **NEXUS Telemetry Implemented (Local Repo):** Expanded `astra_core/plex.py`, `astra_core/infrastructure.py`, `astra_core/incidents.py`, `astra_core/nexus_web/nexus.js`, and `deployment/recovery/qbittorrent/{watchdog.py,collect-status.py}` to monitor Plex active streams/Direct Play/Direct Stream/Transcoding/HW accel/API latency and `FILES` RAM/Swap/CPU/IOwait/Disk latency.

---

## 2. Priority Investigation: ASTRA on `ATLAS` vs. Native Plex Clients

### ASTRA Playback Path (`astra_core/plex.py` & `astra_core/media.py`)
1. `POST /v1/media/plex/play/{identifier}` calls `plex_playable_part(identifier)` -> **one** `GET /library/metadata/{identifier}` request to extract `/library/parts/{id}/{ts}/file.{ext}`.
2. `GET /v1/media/plex/stream/{ticket}` proxies HTTP `GET`/`HEAD` with `Range` headers directly to Plex's raw `/library/parts/...` endpoint (`128 KiB` chunks).
3. Progress is reported asynchronously via `/:/timeline`.
4. **No** `playQueues`, **no** `checkFiles=1`, **no** `/video/:/transcode/universal/decision` (MDE), **no** `ultrablur`, and **no** concurrent `/photo/:/transcode` thumbnail storm.

### Native Plex Client Path (Measured in `Plex Media Server.log`, `192.168.68.72`, `18:43:01–18:43:09`)
Before requesting the first byte of `GET /library/parts/49662/1796240585/file.mp4` (even for a Direct Play item):
- **15+ concurrent `/photo/:/transcode` requests:** `621–2,726 ms` each (triggering `SLOW QUERY: 400 ms` on single-item SQLite lookups)
- **`POST /playQueues?...`:** `2,112 ms`
- **`GET /library/metadata/27890?checkFiles=1&includeChapters=1&includeMarkers=1`:** `1,207 ms`
- **`GET /video/:/transcode/universal/decision?...`:** `719 ms` (logged 5 `ClientProfileExtra: missing or invalid type parameter` warnings before reaching `MDE=1000, Direct play OK`)
- **`GET /service/ultrablur/colors?...`:** `1,434 ms`
- **Result:** Even when Direct Play succeeds, native Plex clients wait **4–6+ seconds** on server-side SQLite/metadata/thumbnail/MDE overhead before client buffering begins. When transcoding or subtitle burn-in is triggered on `FILES`, startup climbs to **15+ seconds**.

---

## 3. Baseline Diagnostics & Confirmed Root Causes on `FILES` (`192.168.68.83`)

### Hardware & System State
- **Host:** Synology DS923+ (`synology_r1000_923+`, AMD Ryzen R1600 4 threads, **no GPU/iGPU**, **3.8 GiB RAM**)
- **Storage:** 4x spinning HDDs (`sata1–sata4`, `rotational=1`), RAID1 arrays: `md2` (`/volume1`, 11T, 65% used), `md3` (`/volume2`, 7.0T, 31% used), `md0` (root), `md1` (2.0 GiB 4-disk RAID1 swap). No NVMe SSDs installed.
- **Network:** `eth0` `1000Mb/s Full Duplex`, `Link detected: yes`, `0` RX/TX errors/drops, `0.18%` TCP retransmissions (healthy).

### Confirmed Bottlenecks
1. **Severe RAM Exhaustion & HDD Swap Thrashing:**
   - Memory: `3.8 GiB` total, `2.4–2.5 GiB` used, `394–536 MiB` free, `749–847 MiB` available.
   - Swap: **`3.1–3.2 GiB / 4.3 GiB` used** (`zram0` `1.19 GiB` 100% full, `zram1` `1.19 GiB` 100% full, `/dev/md1` HDD swap `820 MB` used).
   - Kernel swap daemon `[kswapd0:0]` consuming **`21.8%` CPU** continuously.
   - Load average: **`7.64, 8.41, 8.35`** (`IO: 6.72–7.57`) -> later **`8.04, 8.91, 8.99`** (`CPU: 6.17`, `IO: 1.86–3.98`).
   - Disk I/O (`iostat -xd`): `md1` swap **`w_await = 370.44 ms`**, `aqu-sz = 165.89`, **`%util = 122.66%`**; `sata1` `%util = 122.76%` (`w_await = 149.92 ms`); `sata2` `%util = 114.35%`; `sata4` `r_await = 202.02 ms`.
   - Under this load, even SSH to `FILES` timed out during banner exchange on a 5-second timeout.
2. **CPU-Only Software Transcoding & Subtitle Burn-In:**
   - Observed active remote stream (`Plex for Vizio`, `Street Fighter`) burning subtitles (`inlineass` + `libx264` + `ac3 -> aac`) at **`180%` CPU and `285–302 MB` RSS**.
   - `Preferences.xml` had `HardwareAcceleratedCodecs="1"` and `HardwareAcceleratedEncoders="1"` enabled despite no GPU hardware.
3. **Uncheckpointed Plex SQLite WALs & HDD Metadata:**
   - `com.plexapp.plugins.library.db`: `184 MB` (`21,124` metadata items, `39,275` media parts) with an uncheckpointed **`187 MB` `-wal`**.
   - `com.plexapp.plugins.library.blobs.db`: `325 MB` with an uncheckpointed **`333 MB` `-wal`**.
   - `Metadata/`: **`11 GB`**, `Cache/`: **`1.0 GB`**, all on spinning HDD (`/volume1`).
4. **LAN Classification & Pre-Roll Settings:**
   - `CinemaTrailersFromBluRay="1"` and `CinemaTrailersFromTheater="1"` were enabled.
   - `LanNetworksBandwidth` was unset. (After verification, `192.168.68.72` Fire TV was correctly classified as `(Subnet)` / `local=True`; the `local=False` Fire TV session was from WAN IP `209.113.248.42`.)

### Immediate Safe Optimizations Applied on `FILES`
- **Backup created:** `/volume1/homes/dadmin/plex_backups/Preferences.xml.pre-opt` (`chmod 600`)
- Applied via Plex HTTP API (`PUT /:/prefs`, `HTTP 200`):
  - `HardwareAcceleratedCodecs=0`, `HardwareAcceleratedEncoders=0`
  - `CinemaTrailersFromBluRay=0`, `CinemaTrailersFromTheater=0`
  - `LanNetworksBandwidth=192.168.68.0/255.255.255.0`
- Triggered `PUT /library/optimize?async=1` (`HTTP 200`). Confirmed completion via log (`19:42:53.700: database schema has changed`); `library.db` compacted `186 MB -> 183 MB`, while `-wal` remained `187 MB` due to active sessions.

### Measured Plex API Latencies on `FILES` (`127.0.0.1:32400`)

| Endpoint | Baseline | Post-Optimize (under swap thrashing + active SW transcode) |
| :--- | :---: | :---: |
| `GET /identity` | `208.6 ms` | `238.2–306.7 ms` |
| `GET /library/sections` | `2.1 ms` | — |
| `GET /library/sections/1/all` (24 items) | **`11,697.5 ms`** | **`>20,000 ms` (timeout)** |
| `GET /library/metadata/27890` | `388.0 ms` | — |
| `GET /status/sessions` | `74.1 ms` | — |
| `GET /:/timeline` (from log) | `17–1,166 ms` | up to `2,738 ms` |

**Takeaway:** Tuning Plex preferences alone cannot fix `FILES` while 20+ services compete for `3.8 GiB` RAM and software transcoding saturates the CPU/HDDs.

---

## 4. `FILES` Container & Synology Package Audit

### Live Top Memory Consumers on `FILES`
- **Plex:** `Plex Transcoder` (`302 MB`) + `Plex Media Server` (`122 MB`) = **`424 MB` RSS** (plus heavy CPU/IO)
- **Docker containers:** Home Assistant (`181 MB`), Radarr (`165 MB`), Prowlarr (`102 MB`), Sonarr (`80 MB`), Lidarr (`58 MB`), AdGuardHome (`43 MB`), Matter Server (`40 MB`), Music Assistant (`35 MB`), Gluetun (`35 MB`), Maintainerr (`33 MB`), `astra-mobile-m2` (`27 MB`), `astra-mobile-m3` (`21 MB`), qBittorrent (`13 MB`), FlareSolverr (`11 MB`), Govee2MQTT (`11 MB`).
- **Synology background daemons running:**
  - `synoelasticd` (`12.6 MB` — SynoFinder / Universal Search)
  - `synomibresourcemonitor` + `synomibexecutor` + `otel-collector` (`29 MB` — ActiveInsight)
  - `syncd` + `cloud-workerd` + `syno-cloud-clientd` (`30 MB` — SynologyDrive / HybridShare)
  - Additional installed packages in `/var/packages/` to review in DSM Package Center (none stopped/removed without confirmation): `ActiveInsight`, `SynologyDrive`, `HybridShare`, `SynoFinder`, `SynologyPhotos`, `DownloadStation`, `UniversalViewer`, `Spreadsheet`, `AIConsole`.

### Recommended Sustainable Workload Distribution
- **Relocate to `ASTRA-CORE`:**
  1. **Plex Media Server** (Phase 1 — eliminates ~424 MB RAM, all transcode CPU, and all SQLite/metadata HDD I/O on `FILES`).
  2. **Optional Phase 2 lightweight services** (if `FILES` swap remains non-zero after Plex moves): `astra-mobile-m2`, `astra-mobile-m3`, `flaresolverr`, `maintainerr`, `music-assistant` (~127 MB combined, zero VPN dependency).
- **Retain on `FILES`:** `gluetun` + `qbittorrent` (preserves VPN kill switch and local download disk), `sonarr`/`radarr`/`prowlarr`/`lidarr` (keeps atomic hardlinks on `/volume1`), `adguardhome` (LAN DNS), `homeassistant`/`matter-server`/`govee2mqtt` (IoT/SENTINEL integrations).

---

## 5. `ASTRA-2` (`192.168.68.81`) NVIDIA Driver Mismatch Diagnosis

- **Symptom:** `nvidia-smi` fails with `Failed to initialize NVML: Driver/library version mismatch (NVML library version: 580.196)`.
- **Verified Root Cause:**
  - Loaded kernel module (`/proc/driver/nvidia/version`): **`580.178.04`** (loaded at boot 8 days ago)
  - On-disk kernel module (`modinfo nvidia`): **`580.196.07`**
  - Installed userspace packages (`nvidia-driver-580`, `libnvidia-compute-580`, `nvidia-utils-580`): **`580.196.07-0ubuntu0.26.04.1`**
  - `/var/run/reboot-required` exists (timestamp `Dec 4 06:09`).
- **Resolution:** **A reboot of `ASTRA-2` alone resolves the mismatch** by loading the `580.196.07` kernel module already on disk. No driver reinstall is required. (Not rebooted yet pending approval.)

---

## 6. Hosting Architecture Comparison (Options A, B, C, and D)

### Option A: Keep Plex on `FILES` (Synology DS923+) — *Not Recommended*
- Cannot meet `<1s` metadata / `1–3s` startup targets without adding 16–32 GB ECC RAM + M.2 NVMe SSDs and offloading containers.
- Even with hardware upgrades, the Ryzen R1600 has **no hardware video transcoding**, so remote clients or subtitle burn-in will continue to peg CPU.

### Option B: Move Plex to `ASTRA-2` (`192.168.68.81`) — *Not Recommended*
- `14 GiB` RAM (`8.9 GiB` available) and GTX 1060 are shared with `ollama serve`, voice inference, and the fullscreen NEXUS Chromium kiosk.
- Plex transcoding/VRAM spikes risk degrading ASTRA responsiveness.

### Option C: Move Plex to Always-On Gaming PC — *Viable Fallback, Not Preferred*
- Strongest raw NVIDIA NVENC/NVDEC transcoding capacity (including 4K HEVC encode).
- Drawbacks: introduces a desktop gaming PC into 24/7 household infrastructure, gaming workloads contend with Plex, Windows updates/reboots interrupt playback, and cross-OS Windows/NTFS migration is more fragile than Linux-to-Linux.

### Option D: Move Plex to `ASTRA-CORE` (`192.168.68.85`) — *Recommended*
- **Verified Hardware:** AMD Ryzen 7 6800H (16 threads), 30 GiB RAM (`25 GiB` available), `512 GB` NVMe SSD (`394 GB` free), integrated **AMD Rembrandt Radeon 680M (RDNA 2 / VCN 3.1)**.
- **Verified Linux GPU / VA-API State:**
  - `amdgpu` kernel module loaded and active.
  - `/dev/dri/card0` (`root:video`) and `/dev/dri/renderD128` (`root:render`) present.
  - `libva2`, `libva-drm2`, `libva-x11-2`, `libdrm-amdgpu1` installed.
  - Needs `mesa-va-drivers`, `vainfo`, and `nfs-common` (or `cifs-utils`) installed.
- **Plex AMD GPU Transcoding Compatibility (Linux):**
  - Standard Plex Linux supports VA-API H.264/HEVC/AV1 hardware decode + H.264 hardware encode via `/dev/dri/renderD128` (requires active **Plex Pass**).
  - Plex's November 2026 FFmpeg 8.1 + AMD GPU upgrade adds **GPU HDR tone mapping**, **GPU image-based subtitle burn-in (PGS/VOBSUB)**, and GPU scaling/deinterlacing on AMD VCN engines (Ryzen 2000+ APUs, including Radeon 680M). Note: HEVC *encoding* is limited to RDNA 3+ (Ryzen 7000/8000), so 680M hardware-encodes H.264 (Plex's default).
- **Protecting ASTRA Voice & CPU Fallback:**
  - Current `ASTRA-CORE` load is only **`0.15, 0.22, 0.25`** (`astra-core`, `astra-kokoro`, `astra-terminal`, `ollama.service`).
  - Applying systemd resource guardrails to `plexmediaserver.service` (`Nice=10`, `IOSchedulingClass=best-effort`, `CPUQuota=600%`, `MemoryHigh=4G`, `MemoryMax=6G`) reserves 10+ CPU threads and ~19 GiB RAM exclusively for ASTRA/Kokoro/Ollama even under worst-case software transcoding.
- **Persistent Read-Only NAS Media Mounts:**
  - Enable NFSv4 (or SMB3 `ro`) on `FILES` for media folders; mount on `ASTRA-CORE` via systemd `.mount` + `.automount` (`_netdev,ro,soft,timeo=30,retrans=2`) so Plex has read-only media access and automatically recovers if `FILES` reboots.

---

## 7. NEXUS Telemetry Enhancements Implemented (Local Repo)

All changes are in `/Users/sheavanlaningham/Astra` and passed `python3 -m py_compile` (ready to deploy to `ASTRA-CORE` and `FILES`):

1. **Expanded Plex Health & Playback Telemetry (`astra_core/plex.py`):**
   - Measures `/library/sections` API latency (`latency_ms`).
   - Polls `/status/sessions` for sanitized counts: `active_streams`, `direct_play`, `direct_stream`, `transcoding`, `hw_transcoding`, `local_streams`, `remote_streams`, `relayed_streams`, `playback_errors` (zero tokens, titles, or usernames exposed).
   - Reads `/:/prefs` for `hw_acceleration_enabled`.
   - Marks Plex `degraded` if API latency `>= 2000 ms` or active playback errors occur.
2. **NAS (`FILES`) Resource Pressure Monitoring (`deployment/recovery/qbittorrent/watchdog.py` & `collect-status.py`):**
   - Added pure-`/proc` `observe_host_resources()` capturing `mem_used_pct`, `mem_available_mb`, `swap_used_pct`, `swap_used_mb`, `cpu_pct`, `iowait_pct`, `disk_await_ms`, `disk_util_pct`, `load_1m`, `load_5m`.
   - Sanitized numeric pass-through into `/run/astra-qbit-status.json`.
3. **Incident Center & Infrastructure Classification (`astra_core/infrastructure.py`, `astra_core/incidents.py`):**
   - Publishes `files-host` row and raises warnings/incidents when `swap >= 60%`, `RAM >= 90%`, `IOwait >= 25%`, `disk await >= 50 ms`, or `load >= 6.0`.
   - Classifies elevated Plex latency or playback errors.
4. **NEXUS UI (`astra_core/nexus_web/nexus.js`):**
   - Added **FILES NAS Resource Pressure** meters (RAM, Swap, CPU/IOwait, Disk Await/Load) and **Plex Media Server Telemetry** card to the existing `FILES (NAS)` Infrastructure tab.
5. **Unit Tests (`tests/test_plex.py`, `tests/test_infrastructure.py`):**
   - Added tests verifying expanded Plex session/HW/latency telemetry and `files-host` resource exhaustion classification.

---

## 8. Pre-Migration Checklist & Rollback Plan (Option D — Awaiting Approval)

1. **Disable automatic trash emptying** (`autoEmptyTrash=0`) on `FILES` Plex before touching any mounts or paths.
2. **Prepare `ASTRA-CORE`:** Install `mesa-va-drivers`, `vainfo`, and `nfs-common`/`cifs-utils`; verify `vainfo` on `/dev/dri/renderD128`; configure and test persistent read-only NAS media mounts.
3. **Clean shutdown & verified backup on `FILES`:** During an idle window (0 active streams), stop Plex on `FILES`, confirm SQLite WAL checkpointing (`library.db-wal` and `blobs.db-wal` truncated), and create a checksum-verified archive on `/volume2/Backup/plex-migration-20261205/` of `/volume1/PlexMediaServer/AppData/Plex Media Server/`.
4. **OS-aware migration to `ASTRA-CORE`:** Install Plex Media Server on Ubuntu, restore `Plug-in Support/Databases`, `Metadata`, `Media`, and `Preferences.xml` (validating Linux paths, `plex:plex` ownership, `video`/`render` group access to `/dev/dri/renderD128`, NVMe `TranscoderTempDirectory`, and systemd CPU/RAM limits).
5. **Update dependent services:** Update `ASTRA_PLEX_URL` on `ASTRA-CORE`, update Plex host in Sonarr/Radarr/Maintainerr, and repoint router port forward `32400` to `192.168.68.85`.
6. **End-to-end verification:** Benchmark cold & warm playback startup (1080p, 4K, H.264, HEVC, multi-audio, subtitles), verify `<1s` library/metadata, `1–3s` startup, HW transcoding (`(hw)`), ASTRA playback on `ATLAS`/`SOVEREIGN`, and zero ASTRA inference regression. Re-enable `autoEmptyTrash` only after verification.
7. **Rollback:** Keep `FILES` Plex intact (stopped/disabled) until cutover is fully verified. Rollback is stopping Plex on `ASTRA-CORE`, starting Plex on `FILES`, and restoring `ASTRA_PLEX_URL` + router port `32400`.
