# PROJECT NEXUS — Checkpoint 4 & Knowledge Center Restoration Report

**Date:** December 7, 2026  
**Target Production Host:** `ASTRA-CORE` (`192.168.68.85`, release `/opt/astra/releases/20261204T042810Z-rhOXxX`)  
**Verification Host:** `ASTRA-2` (`192.168.68.81`, Headless Chromium `1440x900` via SSH loopback `127.0.0.1:8766`)  
**Status:** Deployed, Verified (**11/11** automated tests passed, **23/23** Chromium views verified, temporary `sudo` revoked)

---

## 1. Executive Summary

Checkpoint 4 completes the **Operational Execution Layer** and delivers the **Knowledge Center Restoration & Personalized Intelligence** system across NEXUS and ASTRA Core:

- **Knowledge Center Restored & Expanded (`knowledge-center`):** Prominent first-class destination under `ASTRA MANAGEMENT`, embedded inside `ASTRA Workspace`, and indexed in Command Palette (`⌘K`) search. All **4** existing legacy `documents` rows in `nexus-admin.sqlite3` are seamlessly preserved and displayed alongside structured `knowledge_entries`, `personal_profile`, `knowledge_people`, revision history/rollback, Bulk Import, and a live Retrieval Inspector.
- **Active Conversational Intelligence (`conversation.py`):** Every turn across `ATLAS`, `SOVEREIGN`, and `ASTRA Direct` now runs relevance-ranked, privacy-scoped knowledge retrieval (`retrieve_for_turn`) — including cinema discovery preferences — while strictly keeping `local_only` entries out of cloud context. Explicit conversational teaching (`"Remember that ..."`) saves directly to the centralized Knowledge Center so all terminals share learned facts immediately.
- **Allowlisted Configuration Editor (`ops-automation`):** Syntax validation (YAML/JSON + redacted-token rejection), unified diff preview (`/nexus-api/config/diff`), backup revision snapshots (`config_revisions`), atomic writes (`config.save`), and 1-click rollback (`config.rollback`), verified end-to-end on an isolated YAML fixture (`nexus-fixture`).
- **Operational Automation Workflows (`ops-automation`):** Five registered diagnostic workflows (`dns-redundancy-check`, `plex-remote-access-check`, `vpn-isolation-check`, `storage-threshold-check`, `backup-health-check`) with cooldown protection, auto-remediation disabled by default, and durable `workflow_runs` execution history.
- **Notification Governance & Storm Guard (`ops-automation`):** Live visibility into ASTRA Mobile push health and storm-protection guardrails (`files_host_3_sample_debounce`, `push_dedup_cooldown_sqlite`, `update_notices_separated_from_alerts`).
- **Authenticated Tablet Remote Command Polling & Acknowledgment:** Live Core endpoints `GET /v1/terminals/commands` and `POST /v1/terminals/commands/{id}/ack` with automatic 5-minute TTL expiration, paired with the `terminal.command.queue` action and persistent `terminal_settings` / `terminal_commands` tables.
- **Expanded Backup Coverage:** Added online SQLite snapshot coverage for `/var/lib/astra/plex-history.sqlite3` to `deployment/ubuntu/astra-nas-backup-expanded.sh` and installed it to `/usr/local/sbin/astra-nas-backup.sh` (`nexus-admin.sqlite3`, which houses Knowledge Center, config revisions, workflow runs, and terminal settings/commands, is already backed up and verified on every run).

---

## 2. Deployed Architecture & Files

### Backend (`astra_core/`)
| File | Role |
| :--- | :--- |
| `astra_core/nexus_knowledge.py` | `KnowledgeStore` (`knowledge_entries`, `knowledge_revisions`, `personal_profile`, `knowledge_people`), legacy `documents` preservation, secret-rejection guard, bulk text organizer, relevance-ranked `retrieve_for_turn`, `try_conversational_teach`, and `/nexus-api/knowledge/*` routes. |
| `astra_core/nexus_exec.py` | Allowlisted Config Editor (`config.save`, `config.rollback`, `/nexus-api/config/diff`, `/revisions/{id}`), 5 Operational Workflows (`workflow.run`, `/nexus-api/workflows`), Notification Administration (`/nexus-api/notifications/overview`), and authenticated tablet polling/ack (`/v1/terminals/commands`, `/v1/terminals/commands/{id}/ack`). |
| `astra_core/conversation.py` | Wired `try_conversational_teach` before legacy `parse_command`, injected local-only knowledge into local `context` and cinema discovery, and strictly filtered `local_only` entries out of `cloud_context`. |
| `astra_core/nexus_admin.py` | Installed `install_nexus_knowledge` and `install_nexus_exec`. |
| `astra_core/nexus.py` | Added `nexus_knowledge.js` and `nexus_exec.js` to the static allowlist with boot-time `?v=<timestamp>` cache busting. |
| `astra_core/nexus_registry.py` | Indexed Knowledge Center entries in `/nexus-api/search` (`⌘K` Command Palette). |

### Frontend (`astra_core/nexus_web/`)
| File | Role |
| :--- | :--- |
| `astra_core/nexus_web/nexus_knowledge.js` | **Knowledge Center** view (`knowledge-center`) with 5 tabs (`Knowledge Library`, `Personal Profile`, `People & Family`, `Bulk Import`, `Retrieval Inspector`), `+ Add Knowledge` modal, Edit, Rollback, and confirmation-gated Delete. |
| `astra_core/nexus_web/nexus_exec.js` | **Ops Automation & Config** view (`ops-automation`) with 3 tabs (`Operational Workflows`, `Config Editor (Diff & Rollback)`, `Notifications & Storm Guard`). |
| `astra_core/nexus_web/nexus.js` | Added `knowledge-center` under `ASTRA MANAGEMENT` and `ops-automation` under `OPERATIONS & LOGS` (23 verified destinations total); mapped legacy `knowledge` route to `knowledge-center`. |
| `astra_core/nexus_web/nexus_platform.js` | Connected the `Knowledge Center` tab inside `ASTRA Workspace` (`astra-hub`) directly to `NexusKnowledge.renderKnowledgeCenter`. |
| `astra_core/nexus_web/index.html` | Loaded `nexus_knowledge.js` and `nexus_exec.js`. |

### Backup & Tests
| File | Role |
| :--- | :--- |
| `deployment/ubuntu/astra-nas-backup-expanded.sh` | Added online SQLite snapshot of `/var/lib/astra/plex-history.sqlite3` (`plex-viewing-history`), deployed to `/usr/local/sbin/astra-nas-backup.sh`. |
| `tests/test_nexus_checkpoint4.py` | End-to-end acceptance tests for Knowledge CRUD/rollback/privacy/conversational teaching/retrieval, Config Diff/Save/Rollback, Workflows, Notifications, and `/v1/terminals/commands` poll & ack. |
| `tests/test_nexus_navigation_smoke.py` | Updated permanent navigation smoke test to guard `knowledge-center`, `ops-automation`, and cache-busting on all Checkpoint 4 assets. |

---

## 3. Verification & Production Evidence

### Automated Test Suites (`11/11` Passed on `ASTRA-CORE` Active Venv)
- `tests.test_nexus_navigation_smoke.test_cache_busting_and_checkpoint2_endpoints` — **PASS**
- `tests.test_nexus_navigation_smoke.test_navigation_registry_integrity` — **PASS**
- `tests.test_nexus_checkpoint4.test_config_editor_workflows_notifications_and_terminal_commands` — **PASS**
- `tests.test_nexus_checkpoint4.test_knowledge_center_crud_privacy_and_conversational_retrieval` — **PASS**
- `tests.test_nexus_checkpoint3.test_checkpoint3_endpoints_and_security` — **PASS**
- `tests.test_nexus_checkpoint3.test_checkpoint3_navigation_21_destinations` — **PASS**
- `tests.test_nexus_platform.test_plex_monitor_sessions_history_dedupe_and_remote_access` — **PASS**
- `tests.test_nexus_platform.test_secret_redaction_in_log_explorer` — **PASS**
- `tests.test_nexus_platform.test_unified_platform_routes` — **PASS**
- `tests.test_nexus_m1_m2.test_action_registry_home_command_and_audit` — **PASS**
- `tests.test_nexus_m1_m2.test_astra_direct_streaming_voice_and_timers` — **PASS**

### Live Production Checks (`ASTRA-CORE` `127.0.0.1:8765`)
- `astra-core.service`: `active`, `/health` `200`, `/ready` `200`.
- `/nexus-api/knowledge/overview`: `entries=4`, `legacy=4`, `people=0` (all 4 legacy documents preserved).
- `/nexus-api/workflows`: `5` registered diagnostic workflows.
- Live `workflow.run` (`dns-redundancy-check`): `ok=True`, `status=verified`, `DNS Redundancy & Sync Verification: PASSED` (`0 ms`).
- Live `workflow.run` (`plex-remote-access-check`): `ok=True`, `status=verified`, `Plex Remote Access & VA-API Check: PASSED` (`12 ms`).
- Live `/nexus-api/config/diff` (`nexus-fixture`): `valid=True`, `has_changes=True`.
- Live `/nexus-api/notifications/overview`: `files_host_3_sample_debounce=True`, `push_dedup_cooldown_sqlite=True`, `update_notices_separated_from_alerts=True`.
- Temporary `sudo` revoked cleanly: `/etc/sudoers.d/99-astra-c4` removed (`CORE_SUDO_REVOKED_OK`).

### Real Headless Chromium Audit (`ASTRA-2`, `1440x900`)
- All **23/23** navigation destinations verified with zero `Route Not Implemented` errors and full shell rendering (`ha-entities` verified `547` entities across `25` domains; `logs` verified live redacted systemd logs).
- Rendered screenshots captured and visually inspected:
  - `docs/screenshots/nexus-c4-knowledge-center.png` (`353 KB`) — confirmed Knowledge Center sidebar highlight, 5-tab navigation, `+ Add Knowledge`, and all 4 legacy preserved cards.
  - `docs/screenshots/nexus-c4-ops-automation.png` (`318 KB`) — confirmed Ops Automation & Config 3-tab navigation, all 5 diagnostic workflows with `Auto-remediate Off by Default`, and both live `PASSED` workflow runs in history.

---

## 4. Honest Remaining Gaps (Not Marked Complete)

- **Android Terminal On-Device Command Execution (`ATLAS` & `SOVEREIGN`):** Core-side polling (`GET /v1/terminals/commands`), acknowledgment (`POST /v1/terminals/commands/{id}/ack`), TTL expiration, and centralized `terminal_settings` persistence are live and verified. On-device execution of `navigate`, `set_volume`, `set_brightness`, `restart_app`, and `capture_screenshot` still requires building and installing Android Terminal APK `build-90+` (incrementing `QT_ANDROID_VERSION_CODE` in `CMakeLists.txt`).
- **Cross-Host Scoped Execution Brokers (`FILES` / `ASTRA-2`):** Read-only Docker/host inventory and service API controls remain strictly isolated without exposing Docker sockets or arbitrary shell execution. Full cross-host container restart/start/stop brokers on `FILES` and `ASTRA-2` and Synology SMART/DSM administration remain scoped for a dedicated broker rollout.
- **Root-Owned System Config Writes:** `config.save` and `config.rollback` work end-to-end on `astra`-writable allowlisted configs (verified on `nexus-fixture`); editing root-owned files (`/etc/fstab`, `/etc/systemd/system/*`, `/opt/astra/docker/docker-compose.yml`) remains safely blocked (`403 config_readonly`) until a dedicated root helper broker is approved.
