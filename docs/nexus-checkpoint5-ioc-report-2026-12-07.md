# PROJECT NEXUS — Checkpoint 5: Intelligent Operations Center & Plex User History Report

**Date:** December 7, 2026  
**Scope:** Priorities 1–9 + Plex Per-User Watch History Expansion (ORACLE & CIPHER intentionally deferred; Google Calendar auth untouched; no Android rebuild required).

## 1. Root Cause Found — Why SENTINEL Events Weren't Appearing in NEXUS

1. `astra_core/nexus_media_ops.py` (`/nexus-api/security/overview`) queried `app.state.incidents` (which only holds infrastructure monitor outages) instead of camera/SENTINEL detections.
2. `astra_core/home/cameras.py` (`CameraEvents`) only kept an in-memory 30-second deque for `binary_sensor.jensen_s_room_jensens_bed_noise` — with zero SQLite persistence, zero motion-sensor capture, zero suppression tracking, and zero exposure to NEXUS.

## 2. Implemented Functionality

### Priority 1: SENTINEL Security Center (`astra_core/nexus_sentinel.py`, `home/cameras.py`, `nexus_ops.js`)
- **Persistent SQLite History (`sentinel_events` + `sentinel_config` in `nexus-admin.sqlite3`):** Captures **all** Home Assistant camera sound & motion detections (even unarmed or non-trigger sensors), recording timestamp, camera, sensor, trigger type (`sound`, `motion`, `person`, `occupancy`, `door`), armed state, armed terminals, activated vs suppressed outcome, exact suppression reason (`no_armed_terminal`, `non_trigger_sensor`, `duplicate`), terminal delivery/ack, and playback result (`relay_started`, `ha_hls_started`, `stream_failed`).
- **Active vs. Historical Separation:** Active incidents resolve automatically when the sensor returns `on -> off` (or via manual Resolve), while the full historical record remains preserved.
- **UI & Retention:** Dedicated **SENTINEL Security Center** with active incidents panel, live armed terminal status, 24h hourly + 14d daily activity charts, searchable/filterable history table, and admin-configurable retention defaulting to **90 days** (`PUT /nexus-api/sentinel/config`). Metadata-only — never records audio or video; preserves existing SENTINEL wake/volume behavior.

### Plex & Analytics Expansion (`astra_core/nexus_plex.py`, `nexus_registry.py`, `nexus_platform.js`)
- **Expanded Schema (`plex-history.sqlite3`):** Adds `ip_address`, `geo_location` (with local `plex_geo_cache` labeling RFC1918 IPs as `Local Network (LAN)` and resolving WAN IPs to city/region/country/ISP), `video_resolution`, `video_codec`, `audio_codec`, `bitrate_kbps`, `bandwidth_kbps`, `progress_pct`, `season`, `episode`, and `session_length_seconds`.
- **Native Plex History Backfill (`POST /nexus-api/plex/sync-history`):** Pulls existing server watch history from `/status/sessions/history/all` + `/accounts` + `/devices` automatically on startup and on demand.
- **Per-User Watch History (`GET /nexus-api/plex/user-history`):** Clicking any user in **Plex & Analytics** opens their detailed history table showing date, title/episode (`Show — S02E05 · Episode`), progress bar + watch time vs duration, session length, IP address, geographic location, player/platform, and stream decision/resolution.

### Priorities 2–9: Intelligent Operations Center (`astra_core/nexus_ioc.py`, `nexus_web/nexus_ioc.js`)
- **#2 Unified Activity Timeline (`/nexus-api/timeline`):** Aggregates SENTINEL, Plex, Infrastructure Incidents, Home Assistant, Automation, AUTONOMY, and Admin Audit events with search, source/severity/date filters, and deep links.
- **#3 Historical Telemetry (`/nexus-api/telemetry/history`):** 5-minute bounded SQLite rollups (30-day retention) of CPU, RAM, Disk, Network, GPU/VRAM, inference latency, and healthy service counts.
- **#4 Interactive Infrastructure Topology (`/nexus-api/topology/graph`):** Live dependency map of Hosts, Services/Containers, Terminals, and Network Gateway; highlights failure cascades (`IMPACTED`); clicking any node opens its management console.
- **#5 Network Observatory (`/nexus-api/network/observatory`):** Combines AdGuard DNS analytics with local ARP neighbor discovery, tracks newly connected 24h devices (`network_known_devices`), flags high block-rate clients, and explicitly labels Deco XE75 Pro WAN/mesh metrics as unavailable.
- **#6 Operational Intelligence (`/nexus-api/intelligence/correlations`):** Correlates outages, upstream dependency cascades, and storage pressure into plain-English root-cause findings, evidence, and recommended actions.
- **#7 Automation Studio (`/nexus-api/automation/workflows*`):** Visual workflow builder with triggers (`manual`, `schedule`, `incident`, `sentinel`), conditions, allowlisted registered actions, approval gate, Dry Run, Run, and execution history.
- **#8 PROJECT AUTONOMY (`/nexus-api/autonomy/*`):** Per-service `observe_only`, `approval_required`, and `auto_low_risk` policies with restart-loop protection (`max_restarts_30m` → `loop_prevented`) and verification audit trail.
- **#9 Workspace Customization (`/nexus-api/workspace/preferences`):** Persists pinned services, favorite views, and dashboard widget visibility in `nexus-admin.sqlite3`.

## 3. Living Roadmap Status
- **Checkpoints 1–4B:** Complete & live (Knowledge Center locked by default, Central Primary School live sync, Google Calendar OAuth live, 3 cross-host brokers live, SOVEREIGN on `build-91`).
- **Checkpoint 5 (Intelligent Operations Center + Plex User History):** Implemented, syntax-verified, automated acceptance suite added (`tests/test_nexus_checkpoint5.py`), bundle staged at `ASTRA-CORE:/tmp/nexus_c5_bundle.tar.gz` awaiting deploy + live verification.
- **Deferred (Next Phases):** ORACLE, CIPHER, ATLAS `build-91` in-place upgrade.
