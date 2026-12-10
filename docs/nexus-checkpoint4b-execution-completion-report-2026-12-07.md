# PROJECT ASTRA & NEXUS — Consolidated Checkpoint 4B Final Production Closeout & Central Primary School Integration Report

**Date:** December 7, 2026  
**Target Hosts:** `ASTRA-CORE` (`192.168.68.85`), `ASTRA-2` (`192.168.68.81`), `FILES` (`192.168.68.83`)  
**Verified APK Artifact:** `build/ASTRA-build-91.apk` (`119 MB`, `versionCode=91`, `versionName=0.8.5`, SHA-256 `8271bb98924d096f83fe41bc0db98f34770f98ca399b0010d1c943810c016fb6` — checksum verified `MATCH=OK`; rollback `build/ASTRA-SENTINEL-known-good-build-88.apk` preserved).

## 1. Knowledge Center Locked by Default (Live-Verified)

- **API Enforcement (`401 Unauthorized` while locked):** Every `/nexus-api/knowledge/*` and `/nexus-api/memory/*` endpoint is gated behind `require_admin(request)` (30-minute master-password session unlock). Live verification on `ASTRA-CORE` confirmed `GET /nexus-api/knowledge/overview -> 401` and `GET /nexus-api/memory/activity -> 401` when locked.
- **Global Search Isolation (`⌘K`):** `/nexus-api/search` omits all personal Knowledge Center hits while the session is locked.
- **UI Lock Gate & Visual Proof:** `Knowledge Center` is marked `admin: true` in `nexus.js` (golden lock icon in sidebar) and renders a dedicated lock banner in `nexus_knowledge.js` (`Knowledge Center Locked — Unlock with the ASTRA master password to view or manage personal knowledge`) without exposing any personal entries. Visually inspected via headless Chromium (`1440×900`) on `ASTRA-2`: `docs/screenshots/nexus-c4b-knowledge-locked.png`.

## 2. Central Primary School (Central School District 51) Live Integration

- **School Profile:** Central Primary School (`CPS`, PreK–4), Central School District 51, Washington, Illinois 61571 (`America/Chicago`).
- **Official Public Endpoints Configured & Verified Live (`200 OK` from `ASTRA-CORE`):**
  - `c51_thrillshare_events` (`thrillshare_events`): Apptegy/Thrillshare v4 JSON Events API (org `1891`) — live sync returned **20** upcoming events (`2026-12-07` through `2026-12-18`).
  - `c51_thrillshare_live_feed` (`thrillshare_live_feed`): Apptegy/Thrillshare v4 JSON Live Feed API (org `1891`) — live sync returned **4** substantive district feed posts (`Upcoming Events for December 7-12`, `Holiday Season Project`, prior weekly recaps).
  - `c51_district_calendars` (`html_calendar`): District calendars reference page (`/page/calendars/`).
  - `c51_lunch_menu` (`lunch_menu`): District school lunch information portal (`/page/school-lunch-information`).
  - *(Note: The blank `generate_ical?filter_ids=&section_ids=` URL returned HTTP `200` with `0` VEVENTs, so the official Thrillshare v4 JSON APIs were wired as the authoritative structured feeds.)*
- **CPS vs. CIS Applicability Filtering (Live-Verified on `ASTRA-CORE`):**
  - Across the 14-day District 51 window (`2026-12-07` – `2026-12-21`), **20/20** structured Thrillshare calendar events were middle-school (`Central Intermediate School`, 5th–8th grade) athletics/arts activities (e.g., *Boys Basketball vs Dunlap Valley*, *Volleyball Tryouts - 7th/8th Grade*, *Wrestling Meet vs Logan*, *Wrestling vs DeeMack*, *Winter Band/Choir Concert & 8th Grade Art show*, *8th Grade Girls Basketball State Tournament*, *PACC Festival Chorus 7th/8th*).
  - **Live Verification (`2026-12-07T19:46:10Z`):** **20/20** CIS middle-school events are now suppressed as `cis_only` (`UPCOMING_CPS_COUNT: 0`, `UPCOMING_ALL_COUNT: 20`; `3` suppressed on Dec 7, `2` on Dec 8), `stale_sources: []`, and `TODAY_CPS` / `TOMORROW_CPS` both report `regular_school_day` (`has_school: true`, `closure: null`).
  - **Live Daily Briefing Output:** `"Good afternoon, Shea. It's a regular school day today. Heads up: 1 critical infrastructure alert(s) need attention in NEXUS."`
- **Image OCR Transparency:** `pdftotext` and `python3` are installed on `ASTRA-CORE`, while local `tesseract` is not installed (`local_ocr_available: false`). Discovered live-feed announcement images are tracked and deduplicated in `school_images` with `ocr_status: "ocr_unavailable_locally"` rather than fabricating text.
- **Current-Day & 7-Day CPS Summary (`America/Chicago`, Monday, Dec 7, 2026):**
  - **Today (Mon, Dec 7):** Regular school day for Central Primary School (no CPS closure, no early dismissal; 3 CIS-only middle-school athletics events suppressed; 1 district live-feed post *"Upcoming Events for December 7-12"*).
  - **Next 7 Days (Dec 8 – Dec 14):** Regular weekday schedule for CPS; all published District 51 calendar entries in this window are CIS-only middle-school sports/concerts and are filtered out of Jensen's ordinary CPS briefing.

## 3. Terminal Build & Hardware Status

| Terminal | Installed Build | Status | Verification Evidence |
| :--- | :--- | :--- | :--- |
| **SOVEREIGN** (`KFTRWI`, `G001KT0614320R44`) | **`build-91`** (`versionCode=91`) | **Installed & Launched via `ASTRA-2` USB ADB** | Upgraded in place (`adb install -r`), `dumpsys` confirmed `versionCode=91`, `versionName=0.8.5`, launched cleanly. |
| **ATLAS** (`Android 16.0 arm64`) | **`build-90`** (`versionCode=90`; `build-91` ready) | **Online & Hardware-Verified on `build-90`; Awaiting Physical USB/Wi-Fi Install of `build-91`** | Live-verified `get_diagnostics`, `navigate -> lighting`, `navigate -> command`, `SENTINEL: Armed · listening` preserved undisturbed. Not attached to `ASTRA-2` USB during closeout; install `build/ASTRA-build-91.apk` in place (do not uninstall). |

## 4. Live 9-Category Personal Knowledge Retrieval Benchmark (Production `ASTRA-CORE`)

Measured live (read-only) against your **33** real Knowledge Center entries (`4` legacy preserved, `1` person profile) without modifying any personal data:

| Category | Hits | Context Chars | Latency | Local-Only Cloud Isolation | Top Retrieved Entries |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Preferences** | 2 | 953 | **2.19 ms** | `cloud_hits=0` (`35` excluded) | `How ASTRA should communicate with Shea`, `Plex and media automation preferences` |
| **Entertainment** | 3 | 1,197 | **2.18 ms** | `cloud_hits=0` (`35` excluded) | `movies and entertainment preferences`, `Going out, bars, and shopping` |
| **Food** | 2 | 738 | **2.01 ms** | `cloud_hits=0` (`35` excluded) | `Personal Profile`, `Important technical troubleshooting history` |
| **Recipes** | 4 | 1,081 | **2.75 ms** | `cloud_hits=0` (`35` excluded) | `Shea's Championship Chili`, `Pizza Hut Copycat Seasoning Mix` |
| **Household** | 2 | 930 | **2.14 ms** | `cloud_hits=0` (`34` excluded) | `Home and household equipment`, `Going out, bars, and shopping` |
| **Family** | 5 | 1,153 | **2.13 ms** | `cloud_hits=0` (`35` excluded) | `Jensen`, `Jensen and family` |
| **Infrastructure** | 2 | 932 | **2.20 ms** | `cloud_hits=0` (`34` excluded) | `Plex and media automation preferences`, `Networking and DNS` |
| **Professional** | 2 | 957 | **2.42 ms** | `cloud_hits=0` (`35` excluded) | `Professional background and accessibility`, `How ASTRA should communicate with Shea` |
| **Projects** | 2 | 321 | **2.37 ms** | `cloud_hits=0` (`35` excluded) | `read me`, `Personal Profile` |

## 5. Cross-Host Execution Brokers, Backups, Tests & Security

- **All 3 Cross-Host Brokers Live (`ok=True`):**
  - `ASTRA-CORE`: `astra-broker.service` (`active`, Unix socket `/run/astra-broker/broker.sock`, `0660 root:astra`, **zero `sudoers` rules** — temporary `/etc/sudoers.d/99-astra-closeout` removed and verified `CORE_TEMP_SUDO_REVOKED_OK`, `NoNewPrivileges=true` preserved).
  - `ASTRA-2`: `/usr/local/sbin/astra-2-broker` (`ping`, `GTX 1060` `52°C`, systemd service controls).
  - `FILES`: `/volume1/homes/dadmin/.local/lib/astra/files-broker.py` (`sonarr` running, `qbittorrent` VPN-isolated `container:<gluetun_id>`, `gluetun` redacted logs, **4/4 SMART `PASSED`** `29–31°C`, **4/4 healthy RAID arrays**, **28 DSM packages**).
- **Backup Coverage (`astra-nas-backup.timer` `active`):**
  - `/usr/local/sbin/astra-nas-backup` backs up `nexus-admin.sqlite3` (including `school_sources`, `school_events`, `school_images`, Knowledge Center, `memory_jobs`, `calendar_*`, `briefing_config`, and encrypted `service_credentials`), `conversations.sqlite3`, `plex-history.sqlite3`, Plex/HA/AdGuard/Matter/Mosquitto/Govee2MQTT/Maintainerr, and non-media `FILES` configs with `age` encryption and SHA-256 verification.
- **Automated Tests:** **17/17** passed on `ASTRA-CORE` across all 7 test suites (`test_nexus_navigation_smoke`, `test_nexus_checkpoint4b_full`, `test_nexus_checkpoint4b`, `test_nexus_checkpoint4`, `test_nexus_checkpoint3`, `test_nexus_platform`, `test_nexus_m1_m2`).
- **Rendered Screenshots Visually Inspected (`ASTRA-2` Chromium `1440×900`):**
  - `docs/screenshots/nexus-c4b-knowledge-locked.png` *(new — confirms default locked state)*
  - `docs/screenshots/nexus-c4b-knowledge-memory.png`
  - `docs/screenshots/nexus-c4b-astra-workspace.png`
  - `docs/screenshots/nexus-c4b-service-detail.png`
  - `docs/screenshots/nexus-c4b-ops-automation.png`

## 6. Remaining Operator Steps

### A. Upgrade ATLAS to `build-91` (In-Place — Preserves All Data & SENTINEL)
- **USB via Mac:** `~/Library/Android/sdk/platform-tools/adb install -r /Users/sheavanlaningham/Astra/build/ASTRA-build-91.apk`
- **Or Wi-Fi:** `python3 -m http.server 8899 --directory /Users/sheavanlaningham/Astra/build` and open `ASTRA-build-91.apk` on ATLAS, then tap **Update**.

### B. Connect Google Calendar (Not Configured Yet — Matches `astra_core/nexus_calendar.py`)
1. In Google Cloud Console, enable **Google Calendar API** (**APIs & Services → Library**).
2. Configure **OAuth consent screen** (`External`, `Testing` mode), add your Google email under **Test users**, and add the read-only scope `calendar.readonly`.
3. Under **Credentials → Create Credentials → OAuth client ID**, create a **Web application** client and add Authorized Redirect URI `developers.google.com/oauthplayground`.
4. Open Google OAuth 2.0 Playground, click the gear icon, check **Use your own OAuth credentials**, paste your `Client ID` and `Client secret`, authorize `calendar.readonly`, and click **Exchange authorization code for tokens** to obtain your `refresh_token`.
5. Save `client_id`, `client_secret`, `refresh_token`, `account_email`, and `calendar_id` (`primary`) via NEXUS (`PUT /nexus-api/calendar/config` — stored encrypted inside Credential Vault; never logged or returned to frontend), then click **Sync Now** in `ASTRA Workspace → Calendar, School & Briefing`.
   *(Note: Google Cloud apps in `Testing` status expire refresh tokens after 7 days; publishing the app to `In production` removes the 7-day expiry.)*
