# NEXUS Command Center — Milestones 1 & 2 Completion Report

**Date:** December 6, 2026  
**Scope:** Milestone 1 (Shared Administrative Action Architecture, Frontend Interaction Framework & Searchable Audit Log) + Milestone 2 (Home Command & ASTRA Direct)  
**Production Release:** `ASTRA-CORE` (`192.168.68.85`, `/opt/astra/releases/20261204T042810Z-rhOXxX`)  
**Status:** Deployed, tested, visually verified on `ASTRA-2` (`1440x900`), temporary `sudo` revoked (`CORE_SUDO_REVOKED_OK`)

---

## 1. Shared Administrative Action Architecture (`astra_core/nexus_actions.py`)

Implemented a centralized, risk-tiered action framework reusing existing in-process ASTRA Core services (`Lighting`, `HomeEntities`, `Conversation`, `Whisper`, `Kokoro`, `AdminStore`) with zero duplicated business logic and zero unrestricted shell endpoints:

- **Centralized Action Registry (`ActionRegistry`):** 10 explicitly registered actions (`GET /nexus-api/actions`, `POST /nexus-api/actions/execute`) with Pydantic strict parameter validation (`extra="forbid"`), target validation, per-target `asyncio.Lock` concurrency protection, configurable timeouts (`5–15s`), and in-flight + idempotency-key replay prevention (`409 duplicate_inflight` / `duplicate_replay`).
- **Risk-Tier Enforcement:**
  - `read_only` / `routine`: Authorized via NEXUS loopback + `check_origin` (`127.0.0.1:8766`) so routine household lighting, scenes, climate, chat, voice, and timers work immediately without repeatedly entering the master password.
  - `sensitive` / `destructive`: Enforces unlocked 30-minute master-password session (`401 locked`) + explicit `confirmed: true` (`409 confirmation_required`). Dynamic escalation automatically upgrades hazardous Home Assistant entities (`heater`, `garage`, `lock`, `alarm`, `cover`, `automation`), all-lights bulk actions, and enabling cloud AI privacy routing.
- **Structured Results & State Verification:** Every execution returns `{ok, action_id, correlation_id, action, category, target, risk_tier, status, verified, summary, details, error, duration_ms, timestamp}` backed by real Home Assistant state confirmation/readback.

---

## 2. Shared Frontend Interaction Framework (`astra_core/nexus_web/nexus_actions.js`)

Built reusable, accessible APEX 3.0 UI primitives exposed via `window.NexusActions`:
- `execute(...)`: Automatic idempotency key generation, duplicate-click locking, loading (`aria-busy`), contextual `<dialog>` confirmation modal on sensitive/409 actions, automatic admin unlock modal on `401 locked`, rollback hooks, and status-bar ARIA live announcements.
- Reusable controls: `actionButton`, `toggleSwitch` (`role="switch"`, `aria-checked`), `rangeSlider` (native `<input type="range">` with debounced commit + live readout), `colorControl` (text-labeled presets + native `<input type="color">` so controls never depend exclusively on color), `confirmDialog`, `riskBadge`, and `verifiedBadge`.

---

## 3. Home Command (`astra_core/home/entities.py`, `astra_core/nexus_web/nexus_home.js`)

Built an interactive household operations console backed by Home Assistant on `ASTRA-CORE` (`GET /nexus-api/home/overview`):
- **Supported Home Assistant Domains:**
  - `light` (via existing `Lighting` service: power, brightness, RGB color, Kelvin color temperature, effects, room-wide and all-lights control with confirmation)
  - `switch` (smart plugs/outlets vs switches, with automatic `sensitive` escalation for heaters/garage/security devices)
  - `climate` (current & target temperature, HVAC modes, HVAC action)
  - `fan` (power & percentage speed), `cover` & `lock` (strictly `sensitive`), `scene`, `script`, and `automation` (enable/disable/trigger with `sensitive` confirmation)
  - Diagnostic/config entities (`entity_category: diagnostic/config`, LED indicators, firmware toggles) are filtered out automatically.
- **Live Household Discovery Verified:** `7` rooms (`Dad's bedroom`, `Guest bedroom`, `Jensen's Room`, `Kitchen`, `Living Room`, `Theater`, `Unassigned`), `36` lights (`29` on), `52` active switches/plugs, `1` active climate device, and `14` unavailable devices cleanly separated into a collapsible drawer.
- **Favorites & Recent Actions:** Persistent server-side favorites (`nexus_favorites` table in `nexus-admin.sqlite3`) with one-click pin (`★`), execute, and delete, plus a live recently-controlled strip.

---

## 4. ASTRA Direct (`astra_core/nexus_web/nexus_direct.js`)

Built a full 3-column conversational and voice workspace reusing ASTRA Core's exact `conversation.py`, `router`, `memory`, `assistant_tools`, `Whisper`, and `Kokoro` pipelines (`terminal_id = "nexus-console"`):
- **Text & Streaming:** Multi-turn conversation history (`GET /nexus-api/direct/conversations`, `POST /conversations/new`), NDJSON streaming replies (`POST /nexus-api/direct/turn/stream`), `AbortController` stop/interrupt, safe Markdown + fenced code block rendering with one-click copy, and structured tool-execution feedback cards.
- **Voice Pipeline (STT + Kokoro TTS):** Client-side WebAudio 16kHz mono 16-bit PCM WAV encoder posting to `POST /nexus-api/direct/stt` (Whisper) and playing ASTRA's configured Kokoro voice (`af_bella`, `1.2x`) via `POST /nexus-api/direct/tts` (`audio/wav` blob playback; zero browser fallback voice). Clear `IDLE / LISTENING / PROCESSING / SPEAKING` states and `Auto-speak` / `Mute` controls. Verified `window.isSecureContext` is `true` on `127.0.0.1:8766` (both `ASTRA-2` kiosk and Mac SSH loopback tunnel) without any insecure Chrome flags.
- **Timers & Intelligence Controls:** Live countdown timers (`+1m / +5m / +10m / +25m`, cancel, `DUE` indicator) backed by `assistant_timer`; active provider/model/voice diagnostics (`qwen3:4b-instruct-2507-q4_K_M`, `af_bella`, `Local Only`), privacy-gated provider policy selector, and saved memory management. Reminders are not falsely exposed.

---

## 5. Searchable Audit Log (`Activity & Audit`)

Extended `nexus-admin.sqlite3` with `nexus_action_audit` (bounded to 2,000 rows) and merged legacy `audit` rows seamlessly (`GET /nexus-api/audit`, upgraded `GET /nexus-admin/audit`):
- Displays timestamp, actor, action, target, risk-tier badge, verification badge, summary, error details, duration, and correlation ID.
- Supports live filtering by free-text search, category (`home`, `direct`, `admin`), risk tier, outcome (`ok`/`failed`), and date range.
- Never stores passwords, tokens, raw audio, or private conversation bodies.

---

## 6. Security, Accessibility & Automated Test Verification

- **Security:** Minimal CSP adjustment (`media-src 'self' blob:` in `astra_core/nexus.py`), strict `Host: 127.0.0.1:8766` + `Origin` checks, zero Home Assistant tokens or internal secrets exposed to browser JS, zero unrestricted shell endpoints, and temporary `sudo` revoked (`CORE_SUDO_REVOKED_OK`). Pre-deployment rollback archive saved at `/var/tmp/astra-core-pre-m12.tar.gz` on `ASTRA-CORE`.
- **Accessibility:** Native semantic `<button>`, `<select>`, `<input type="range">`, `<input type="color">`, `<dialog>`, `role="switch"` with `aria-checked`, `aria-live="polite"` status/transcript regions, `:focus-visible` outlines, keyboard `Enter`/`Space` room selection, and `prefers-reduced-motion` support.
- **Automated Tests (`tests/test_nexus_m1_m2.py` on `ASTRA-CORE` venv):**
  - `PASS: test_action_registry_home_command_and_audit` (static assets + CSP, registry, diagnostic filtering, routine lighting + state verification, duplicate replay `409`, sensitive garage heater `401`, climate temp + scene verification, all-lights `409` confirmation, searchable audit log).
  - `PASS: test_astra_direct_streaming_voice_and_timers` (direct state, streaming NDJSON turn, Kokoro `audio/wav` TTS, Whisper STT, timer create & cancel).
- **Live Production Checks (`ASTRA-CORE`):**
  - `ASTRA_CORE_HEALTHY_AFTER_2s`, `/nexus-api/status` `200 health=operational`, `/nexus-api/actions` `200 count=10`, `/nexus-api/home/overview` `200 connected`, `/nexus-api/direct/state` `200 voice_avail=True`, `/nexus-api/direct/tts` `200 audio/wav 90044 bytes`, `/nexus-api/audit` `200`.

---

## 7. Visual Inspection — Actual Rendered Kiosk Screenshots (`ASTRA-2`, `1440x900`)

All three views were captured live from `ASTRA-2` (`127.0.0.1:8766/nexus`) and visually inspected:
- **Home Command:** `docs/screenshots/nexus-m2-home-command.png` — Confirmed room cards, KPI strip (`29/36` lights, `52` switches, `1` climate, `14` unavailable), `Dad's bedroom` brightness slider, 8 individual light cards with live Kelvin/brightness and toggle switches, and zero layout clipping.
- **ASTRA Direct:** `docs/screenshots/nexus-m2-astra-direct.png` — Confirmed 3-column layout, conversation rail, quick timers, `qwen3:4b-instruct-2507-q4_K_M` + `af_bella` + `Local Only` header, `🎙 Speak` mic button (`Mic Context: Secure (Ready)`), and composer.
- **Activity & Audit Log:** `docs/screenshots/nexus-m1-audit-log.png` — Confirmed filter bar, `65 entries` merged with legacy admin history, `SENSITIVE` / `✓ VERIFIED` badges, and correlation IDs.

---

## 8. Remaining Technical Limitations & Recommended Next Milestone

- **HA Area Assignment for Unassigned Switches:** Home Assistant currently has `87` switches/plugs and `1` climate device in `Unassigned` (no HA Area assigned). Assigning them to Rooms inside Home Assistant will immediately surface them inside their respective Room cards in Home Command.
- **Provider Policy Dropdown Styling:** In `ASTRA Direct`, the native `<select>` for `Provider Policy` renders cleanly and functions, though matching dark `<option>` background styling can be refined in a minor CSS tweak.
- **Recommended Next Milestone (`Milestone 3`):** **Entertainment, Media Acquisition & Downloads** — unified Plex Cinema browser/player, Music Assistant + YouTube Music + Loveline persistent audio dock, YouTube player, and full qBittorrent/Sonarr/Radarr/Prowlarr/Maintainerr controls.
