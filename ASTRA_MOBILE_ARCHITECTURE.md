# ASTRA MOBILE — Architecture Proposal

**Status:** M1–M3 deployed on `FILES`; M4–M5 PWA & portrait UI implemented (`deployment/mobile/web/`), tested (`tests/test_mobile_web.py`), and staged on `FILES` (`/tmp/astra-mobile-web-stage`) awaiting interactive `sudo` activation.  
**Host Platform:** `FILES` (Synology DS923+, `192.168.68.83`)  
**Initial Release Scope:** Remote incident viewing and Web Push notifications for iPhone (`iOS 16.4+` standalone PWA). Full `TERMINAL` functionality is deferred to a later phase.

---

## 1. High-Level Topology

`ASTRA MOBILE` separates **observation & dispatch** onto `FILES` from **primary backend execution** on `CORE` (`192.168.68.85:8765`), so alerts still fire when `CORE` goes down or becomes unreachable.

```text
+-------------------------------------------------------------------+
| iPhone (Tailscale iOS App + Standalone PWA on Home Screen)        |
|  - Service Worker (sw.js): Push API + NotificationClick + Cache   |
|  - Portrait TERMINAL UI (Rajdhani, #030708 / #FFAC45 / #57DDDA)   |
+-------------------------------+-----------------------------------+
                                | Private HTTPS (Tailscale MagicDNS)
                                | https://<files>.<tailnet>.ts.net
                                v  (Zero public/router ports open)
+-------------------------------------------------------------------+
| FILES — Synology DS923+ (192.168.68.83)                           |
|  1. Tailscale Serve / Reverse Proxy (TLS termination, tailnet-only)
|  2. astra-mobile-api (Restricted Read-Only + Push Preferences API)|
|  3. astra-mobile-dispatcher (Independent Poller + Web Push Engine)|
|     - SQLite state: subscriptions, dedupe, retry queue, prefs     |
|     - Reads local FILES watchdog (/usr/local/etc/astra-qbit-...)  |
|  4. Static PWA Bundle (index.html, manifest.webmanifest, sw.js)   |
+-------------------------------+-----------------------------------+
                                | LAN Poll (Read-Only, Restricted Token)
                                v
+-------------------------------------------------------------------+
| CORE (192.168.68.85:8765)                                         |
|  - /ready, /health                                                |
|  - /nexus-admin/incidents, /nexus-admin/incidents/history         |
|  - /nexus-admin/incidents/events?since_seq=<n>                    |
|  - /nexus-admin/incidents/{id}, /nexus-admin/incidents/*/report   |
+-------------------------------------------------------------------+
```

---

## 2. iOS Home-Screen PWA Requirements (`iOS 16.4+`)

Per [Apple Developer Web Push documentation](https://developer.apple.com/documentation/usernotifications/sending-web-push-notifications-in-web-apps-and-browsers) and [Mobile Safari Web Push guidelines](https://academy.insiderone.com/docs/web-push-support-for-mobile-safari):

1. **Trusted HTTPS Origin:** iOS Safari blocks service workers and `PushManager` on untrusted or plain HTTP origins. `ASTRA MOBILE` must be served over valid TLS (`https://<files>.<tailnet>.ts.net`).
2. **Web App Manifest (`manifest.webmanifest`):**
   - `"display": "standalone"` (required so iOS treats the app as a Home Screen web app).
   - `"name": "ASTRA MOBILE"`, `"short_name": "ASTRA"`, `"start_url": "/"`, `"scope": "/"`.
   - `"background_color": "#030708"`, `"theme_color": "#030708"`.
   - PNG icons (`192x192` and `512x512`) plus `<link rel="apple-touch-icon" href="/icons/apple-touch-icon-180.png">` in `index.html`.
   - `<meta name="apple-mobile-web-app-capable" content="yes">` and `<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">`.
3. **Home Screen Installation Flow:**
   - The user must open the Tailscale HTTPS URL in Safari, tap **Share -> Add to Home Screen**, and launch `ASTRA MOBILE` from the Home Screen icon. `window.PushManager` is only exposed inside the standalone Home Screen context, not in a regular Safari tab.
4. **User-Gesture Permission Prompt:**
   - `Notification.requestPermission()` and `registration.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey })` must be triggered directly inside an explicit user tap handler (e.g., an **"Enable Push Alerts"** button), never on page load.
5. **No Apple Developer Account Required:**
   - Safari Web Push on iOS/iPadOS uses standard W3C Push API + VAPID (`webpush`) routed through Apple Push Notification service (`web.push.apple.com`) without needing an Apple Developer Program membership or `GCM_SENDER_ID`.

---

## 3. Web Push & Service Worker Requirements

1. **Service Worker (`sw.js`) Responsibilities:**
   - Registered at root scope (`/sw.js`) with `updateViaCache: "none"` so security/UI updates propagate promptly.
   - `push` event listener: parses the encrypted JSON payload, respects user quiet/severity state, and **always** calls `self.registration.showNotification(...)` (Apple revokes push permissions if a `push` event does not display a visible notification).
   - `notificationclick` event listener: focuses an existing standalone `ASTRA MOBILE` window or opens `/?incident=<id>&ack=<notification_id>` so tapping an alert jumps straight to the incident detail view and records user confirmation (`POST /mobile-api/push/ack`).
   - `pushsubscriptionchange` listener: re-subscribes with the cached VAPID public key and POSTs the rotated endpoint/keys to `astra-mobile-api`.
2. **VAPID & Push Delivery Constraints:**
   - Standard `ECDSA P-256` VAPID keys with `sub: "mailto:..."` (or an internal `https://` contact URI).
   - **Apple VAPID JWT Rule:** Reuse cached VAPID authorization JWTs for up to ~50 minutes (Apple rejects or throttles JWTs regenerated more than once per hour for the same push service).
   - **Topic Coalescing:** Set the HTTP `Topic` header (e.g., `incident-<incident_id>`) on Web Push requests so Apple's push service replaces superseded state updates for the same incident rather than flooding the lock screen.

---

## 4. VAPID Key Management

- **Generation & Storage:**
  - Generate one `ECDSA P-256` VAPID keypair (`private_key.pem`, `public_key_b64url`) during Codex's infrastructure setup on `FILES` (never committed to Git).
  - Store the private key in a root/service-owned directory on `FILES` (e.g., `/usr/local/etc/astra-mobile/secrets/vapid_private.pem`, mode `0600`, readable only by the `astra-mobile` service user).
  - Expose **only** the Base64URL public key via an authenticated endpoint (`GET /mobile-api/push/vapid-public-key`).
- **Rotation Plan:**
  - Support a `key_id` field on stored push subscriptions so if a VAPID key must be rotated, `ASTRA MOBILE` detects the public-key mismatch on launch and prompts/re-subscribes cleanly.

---

## 5. Private HTTPS Access via Tailscale (Synology + iPhone)

**M1 checkpoint (December 3, 2026):** FILES runs the checksum-verified official DSM 7 Tailscale 1.106.3 package. FILES enrolled under `tag:astra-mobile`. The tailnet grants only the enrolled iPhone’s IPv4 and IPv6 addresses TCP 8443 to this tag, with all other traffic denied. Port 443 was already occupied by an existing NAS listener and was excluded before enrollment.

Tailscale Serve publishes only the static [M1 check](https://astra-mobile-check.tail20dd8b.ts.net:8443/m1-check). MagicDNS and trusted HTTPS certificates are enabled. The NAS has no LAN listener on 8443, and Serve reports no Funnel. Subnet routing, exit-node use, Tailscale SSH, and tailnet DNS changes on FILES are off. No existing NAS service is proxied.

On iPhone, sign in with the same account in Tailscale and connect. Turn Wi-Fi off in Settings and load the M1 check in Safari. The expected response is `ASTRA MOBILE private connectivity OK`. The operator confirmed the expected response during the Safari cellular test. A separate iPhone test with Tailscale disconnected was not performed.

Per [Tailscale Synology documentation](https://tailscale.com/docs/integrations/synology) and [Tailscale Serve documentation](https://tailscale.com/docs/features/tailscale-serve):

1. **Synology Package:** Install Tailscale on `FILES` using Tailscale's official SPK feed (not the outdated Synology Package Center package), with MagicDNS and HTTPS Certificates enabled in the Tailscale admin console.
2. **Private-Only Exposure (`tailscale serve`):**
   - Bind `astra-mobile-api` and static PWA assets to `127.0.0.1:<mobile_port>` on `FILES`.
   - Use `tailscale serve` (mapping HTTPS `/` to local loopback `127.0.0.1:<mobile_port>`) or Synology Reverse Proxy restricted to the Tailscale interface with `tailscale configure synology-cert`.
   - **Hard Rule:** **Never** enable `tailscale funnel` or forward router ports (`80`/`443`/`8765`). All access remains strictly inside the private tailnet.
3. **Tailscale ACLs:**
   - Restrict the iPhone device tag/user to reach **only** `FILES` on HTTPS (`443`), blocking direct iPhone access to `CORE:8765`, SSH (`22`), SMB (`445`), or DSM admin ports (`5000`/`5001`).

---

## 6. Independent Notification Dispatcher Hosted on `FILES`

Because `CORE` itself can crash, hang, or lose power, the notification dispatcher **must run on `FILES`**, independent of `CORE`.

### Architecture (`astra-mobile-dispatcher`)
- **Runtime:** Lightweight Python service (or single-container/DSM daemon) running on `FILES` alongside a small SQLite database (`/usr/local/etc/astra-mobile/mobile.sqlite3`).
- **Polling Loop (every 15–30 seconds):**
  1. **Probe `CORE` liveness directly** (`GET 192.168.68.85:8765/ready` over LAN HTTP with a short `3s` timeout).
  2. **Poll `CORE` Incident Events** (when `CORE` is reachable):
     - `GET /nexus-admin/incidents/events?since_seq=<last_seq>&limit=100` using a **dedicated, narrowly scoped, read-only service credential** (never full `NEXUS` administrator credentials).
     - Persist `last_seq`, `db_instance_id`, and a reconciled snapshot of active incident states atomically in SQLite after event evaluation/enqueueing succeeds.
  3. **Read Local `FILES` Watchdog State:**
     - Read `/usr/local/etc/astra-qbit-recovery/status.json` directly on `FILES` so NAS media/VPN/storage failures are still visible even if `CORE` is down.
  4. **Emit Dispatcher Heartbeat & Health Telemetry:**
     - Update `last_heartbeat_at`, `queue_depth`, `oldest_queued_at`, `delivery_failures_1h`, and `expired_subscriptions_count` in `mobile.sqlite3` and `/usr/local/etc/astra-mobile/status.json` every cycle.

### PROJECT AUTONOMY Supervision, Startup & Bounded Recovery
- **Automatic Startup & Supervision:** `astra-mobile-api` and `astra-mobile-dispatcher` run under `FILES` service supervision (Synology DSM / `systemd` / `supervisord` unit) as a dedicated non-privileged `astra-mobile` user with automatic startup on boot and `Restart=on-failure`.
- **Bounded Recovery:** Enforce a strict local restart budget (e.g., max `3` restarts within `15 minutes` with exponential backoff). If the budget is exhausted, halt restart loops and mark the component `action_required` in `/usr/local/etc/astra-mobile/status.json`.
- **Incident Reporting Integration:** `CORE` and `FILES` `PROJECT AUTONOMY` watchdogs consume `/usr/local/etc/astra-mobile/status.json` and `GET /mobile-api/health` so dispatcher stalls (stale heartbeat `> 90s`), repeated push delivery failures, or service crashes are classified as structured incidents in NEXUS Incident Center without granting new recovery privileges.

### Detecting `CORE` Outages Without Relying on `CORE`
- Track consecutive `/ready` probe failures from `FILES -> CORE`:
  - **1 failure:** Mark `core_probe = degraded` (absorb transient single-packet/restart blips).
  - **2–3 consecutive failures (~45–60s):** Synthesize a local `CORE` outage incident (`core-unreachable`) inside `FILES`'s own SQLite store with `severity: critical`, `affected_component: "CORE"`, `event_id: "core-unreachable:<epoch_or_seq>"`, and immediately dispatch a Web Push alert.
  - **Recovery:** When `/ready` returns `200` for 2 consecutive checks, transition `core-unreachable` to `resolved`, emit a recovery notification (if enabled in user preferences), and resume `since_seq` polling from `CORE`.
- **Note on `SENTINEL`:** `FILES` must **not** probe cameras directly or touch `SENTINEL` streams; `SENTINEL` incidents are consumed via `CORE`'s sanitized `incident_events` stream, and if `CORE` is unreachable, the `core-unreachable` alert already warns that `CORE`-hosted services (including `SENTINEL` monitoring) may be impacted.

---

## 7. Incident Lifecycle Event Consumption

`ASTRA MOBILE` reuses Task 10's `incident_events` table and `/nexus-admin/incidents/events` endpoint on `CORE`:

- **Cursor:** `since_seq` (monotonic `INTEGER` primary key in `incident_events`).
- **Stable Event ID:** `event_id` (`"<incident_id>:<seq>"`), used as the primary deduplication key on `FILES`.
- **Tracked Transitions:**
  - `detected` -> Notify immediately for `critical` / `high` (or per user severity filter).
  - `state_changed` (`active -> action_required`, `recovering -> active`) -> Notify if escalation requires admin action.
  - `resolved` -> Notify only if **"Notify on resolution"** is enabled (default: enabled for `critical` and `core-unreachable`, optional for lower severities).
  - `reopened` -> Notify if outside cooldown window.
- **Catch-Up Guard:** If `FILES` was offline for an extended period and `since_seq` has a large backlog (>20 events), summarize/notify only incidents that are **still unresolved** rather than replaying stale historical transitions.

### Cursor Expiration, `CORE` Restarts & Database Restoration
To prevent silently losing incident transitions across bounded `incident_events` pruning, `CORE` restarts, or SQLite database restores:
- **Feed Metadata Contract:** `/nexus-admin/incidents/events` returns `db_instance_id` (UUID generated per SQLite DB initialization), `min_available_seq`, and `max_seq` alongside `events`.
- **CORE Restarts:** `last_seq` persists in `FILES`'s SQLite across `CORE` restarts; once `/ready` returns `200`, polling resumes seamlessly from `last_seq`.
- **Cursor Expiration (`since_seq < min_available_seq`):** If bounded retention on `CORE` pruned events older than `FILES`'s `last_seq`, `FILES` detects the gap (`min_available_seq > last_seq + 1` or `cursor_expired: true`), fetches the full current snapshot (`GET /nexus-admin/incidents`), diffs it against `FILES`'s cached `known_incidents` table, dispatches notifications for any new, `SENTINEL`-priority, or escalated unresolved incidents, and advances `last_seq = max_seq`.
- **Database Restoration / Sequence Regression (`db_instance_id` changed or `last_seq > max_seq`):** If `CORE`'s database is restored from backup or recreated, `FILES` detects the `db_instance_id` mismatch or sequence regression, performs an immediate full snapshot reconciliation via `GET /nexus-admin/incidents`, notifies on any unacknowledged active/critical/escalated incidents under the new epoch, and resets `last_seq = max_seq`.

---

## 8. Notification Deduplication, Retry Policies & Preferences

### Deduplication & Cooldown Bypass
- **Event-Level:** Unique index on `sent_notifications(event_id, subscription_id)` guarantees an `event_id` is never pushed twice to the same device.
- **Incident Cooldown:** Per `(incident_id, subscription_id)` routine cooldown (e.g., 15 minutes) applies **only** to repeated same-severity `reopened` or `state_changed` flaps on non-`SENTINEL` components.
- **Mandatory Cooldown Bypass:** Routine notification cooldowns **must never suppress**:
  - Any new `critical` `SENTINEL` incident (`priority == "sentinel"` or `SENTINEL`-tagged component),
  - Any **severity escalation** (e.g., `medium -> high`, `high -> critical`, or transition into `action_required`),
  - `core-unreachable` outage alerts.
- **Web Push `Topic` Header:** Set `Topic: <incident_id>` (<=32 URL-safe chars) so iOS collapses superseded updates for the same incident.

### Delivery Lifecycle, Acceptance vs. User Confirmation & Retry Policies
- **Explicit Delivery States (`sent_notifications.status`):**
  1. `queued` / `retrying`: Waiting in `FILES` SQLite queue.
  2. `accepted_by_push_service`: APNs/Web Push endpoint returned `201 Created` (confirms the push service accepted the encrypted payload, **not** that the user saw or read it).
  3. `confirmed_by_user`: Recorded only when the user taps the notification (`notificationclick` -> `POST /mobile-api/push/ack`) or explicitly acknowledges/opens the incident in the authenticated PWA.
  4. `failed_expired` / `dropped`: Permanent subscription failure (`404`/`410`) or `45m` retry window exhausted.
- **Transient Failures (`429`, `500`, `502`, `503`, network timeout):** Exponential backoff (`30s -> 2m -> 10m -> 30m`, max 5 attempts over ~45 minutes). Drop after expiry to avoid stale alert storms.
- **Permanent Failures (`404 Not Found`, `410 Gone`):** Immediately mark the push subscription `expired` in SQLite, increment `expired_subscriptions_count`, and surface a re-subscription prompt in the PWA.
- **Auth/Key Failures (`401`, `403`):** Log error, increment `vapid_error` counter, and surface a warning banner in the PWA UI.

### Dispatcher & Queue Health Telemetry
`GET /mobile-api/health` and `/usr/local/etc/astra-mobile/status.json` expose:
- **Dispatcher Heartbeat Freshness:** `last_heartbeat_at` and `heartbeat_age_sec` (flagged `stale` if `> 90s`).
- **Queue Health:** `queue_depth` (queued + retrying count) and `oldest_queued_age_sec`.
- **Notification Delivery Failures:** `delivery_failures_1h`, `last_delivery_error_at`, and `vapid_errors`.
- **Subscription Expiration:** `active_subscriptions_count`, `expired_subscriptions_count`, and per-device `subscription_status` (`active` | `expired` | `unsubscribed`).

### User Preferences & User-Triggered Test Notification
- **Minimum Severity:** `critical` | `high` | `medium` | `all`.
- **Event Types:** `action_required` only vs. `active + action_required`, plus `resolved` toggle.
- **Quiet Hours:** Optional local time window (e.g., `23:00–07:00 America/Chicago`) that suppresses non-critical notifications while **always** allowing `critical`, `SENTINEL`-priority, and `core-unreachable` overrides (configurable).
- **User-Triggered Test Notification (`POST /mobile-api/push/test`):** Authenticated, CSRF-protected, rate-limited (e.g., 1 per `15s` per subscription) endpoint that bypasses quiet hours/cooldowns and sends a lock-screen-safe test push (`Title: ASTRA TEST — NOTIFICATION`, `Body: Push delivery check — tap to confirm in ASTRA MOBILE.`), allowing the user to verify both `accepted_by_push_service` and `confirmed_by_user` status.

---

## 9. Secure Authentication & Restricted API Access

`ASTRA MOBILE` must **never** expose full `nexus-admin` write routes, Remote Terminal, Credential Vault, or raw camera/conversation data.

1. **Dedicated Mobile Proxy (`astra-mobile-api` on `FILES`):**
   - Exposes **only** a strict allowlist of endpoints:
     - `GET /mobile-api/health` (returns `FILES` status, `CORE` reachability, dispatcher heartbeat freshness, queue health, delivery failure counts, and subscription expiration status)
     - `GET /mobile-api/incidents` (proxied & sanitized active/recovering/action-required incidents + local `core-unreachable` / `FILES` watchdog state)
     - `GET /mobile-api/incidents/history` (bounded resolved history)
     - `GET /mobile-api/incidents/{incident_id}` (sanitized detail + recovery timeline)
     - `GET /mobile-api/incidents/{incident_id}/report` & `/mobile-api/incidents/report` (sanitized Markdown diagnostic report, reusing Task 12 redaction)
     - `GET /mobile-api/push/vapid-public-key`
     - `POST /mobile-api/push/subscribe`, `DELETE /mobile-api/push/subscribe`, `PUT /mobile-api/push/preferences`, `POST /mobile-api/push/test`, `POST /mobile-api/push/ack`
   - **Explicitly Excluded (All Remote Admin Restrictions Preserved):** All `/nexus-admin/recovery/*` execution routes, `/nexus-admin/vault/*`, `/nexus-admin/terminal/*`, `/nexus-admin/settings/*`, host shell/SSH, and any `SENTINEL` camera streams, snapshots, or media endpoints.
2. **Authentication & Session Model:**
   - **Layer 1 (Network):** Tailscale identity + ACLs (only authorized tailnet user/iPhone can reach `FILES:443`).
   - **Layer 2 (Application):** `ASTRA MOBILE` requires a dedicated, scoped bearer/session token (minted via a one-time setup pairing token or Passkey/PIN login stored as an Argon2id/scrypt hash on `FILES`), issued as an `HttpOnly`, `Secure`, `SameSite=Strict` cookie (plus CSRF header on `POST`/`PUT`/`DELETE`).
   - **Layer 3 (`FILES -> CORE` Read-Only Service Credential):** `astra-mobile-api` and `astra-mobile-dispatcher` authenticate to `CORE` using a **dedicated, narrowly scoped, read-only credential** (`mobile-dispatcher` / `ASTRA_MOBILE_READONLY_TOKEN`) authorized solely for `GET /ready`, `GET /health`, and `GET /nexus-admin/incidents*`. Full `NEXUS` administrator credentials must **never** be stored on `FILES` or used by the dispatcher, and `CORE` must reject all write/admin routes if presented with this token.

---

## 10. Notification Privacy on the iPhone Lock Screen

Because iOS displays push notification titles and bodies on the lock screen by default:

- **Minimal Lock-Screen Payloads:**
  - **Title:** `ASTRA ALERT — CRITICAL` (or `ASTRA — ACTION REQUIRED`, `ASTRA — RESOLVED`, `ASTRA TEST — NOTIFICATION`)
  - **Body:** Component + generic category only, e.g., `CORE unreachable from FILES`, `SENTINEL: Critical alert — open ASTRA MOBILE for details.`, or `Plex: Service offline — open ASTRA MOBILE for details.`
- **Strict Redaction Rules:**
  - **Never** include IP addresses, hostnames, file paths, media titles, user names, camera snapshots/descriptions, error stack traces, tokens, or diagnostic report snippets inside the Web Push payload.
  - Full sanitized incident details and diagnostic reports are fetched **only** after the user unlocks the iPhone and opens the authenticated PWA.

---

## 11. NAS (`FILES`) Resource Requirements

`FILES` (Synology DS923+, AMD Ryzen R1600 dual-core/4-thread, ECC DDR4) already runs Docker media containers, native Plex, and `astra-qbit-watchdog.timer`. `ASTRA MOBILE` must remain lightweight:

- **Memory:** `~40–70 MB` RSS total for `astra-mobile-api` + `astra-mobile-dispatcher` (Python `aiohttp`/`FastAPI` or `stdlib http.server` + `pywebpush` + `sqlite3`).
- **CPU:** `< 1%` average (periodic `15–30s` LAN HTTP poll + SQLite read/write).
- **Disk:** `< 20 MB` for static PWA assets and bounded SQLite database (prune `sent_notifications` older than 30 days).
- **Power/Thermal Impact:** Negligible; no background media transcoding, no browser automation, and no continuous WebSocket fan-out required in Phase 1.

---

## 12. Offline & Disconnected Behavior

The PWA must **never** show a false "All Systems Operational" green state when offline or unable to reach `FILES` / `CORE`:

1. **iPhone Offline (No Cellular/Wi-Fi or Tailscale Disconnected):**
   - Service worker serves the app shell from Cache Storage (`astra-mobile-shell-v1`) and displays the last cached incident snapshot from `IndexedDB`/`localStorage` with a prominent amber/red **`DISCONNECTED — LAST SYNC <timestamp>`** banner.
   - Disable stale action buttons (e.g., "Refresh", "Test Push") with clear offline messaging.
2. **`FILES` Reachable, `CORE` Unreachable:**
   - PWA displays `CORE OFFLINE / UNREACHABLE` as the top-priority banner/card, alongside any locally collected `FILES` watchdog status (`gluetun`, `qbittorrent`, `*arr`, `plex`), clearly distinguishing **unknown `CORE` telemetry** from healthy services.
3. **Stale Data:**
   - Any incident payload older than `2 minutes` without a fresh sync displays a `STALE TELEMETRY` badge.

---

## 13. Limitations During Whole-House Internet or Power Outages

- **Whole-House Internet Outage (Power On):**
  - `FILES` and `CORE` remain running on the LAN, and `astra-mobile-dispatcher` detects incidents locally, **but** Web Push delivery requires Apple's APNs (`web.push.apple.com`) and Tailscale coordination/DERP relays. While home internet is down, **no push notifications can leave the house**, and the iPhone on cellular cannot reach `FILES`. Queued alerts within the `45m` retry window will deliver once internet returns; older alerts are dropped and visible upon opening the app.
- **Whole-House Power Outage (Without UPS):**
  - Both `CORE` and `FILES` go offline immediately; `FILES` cannot detect or push a power-loss alert because it loses power simultaneously.
  - **Mitigation (Optional Future Hardware):** Putting the ISP modem/router + `FILES` on a UPS allows `FILES` to send a `CORE unreachable` (and optional UPS-on-battery) push alert before battery exhaustion.

---

## 14. Visual Alignment Plan (`TERMINAL` Portrait Identity)

`ASTRA MOBILE` will adapt `theme/Theme.qml` tokens into CSS custom properties (`mobile.css`) for a `390x844` (iPhone) portrait layout with `48px` minimum touch targets and `safe-area-inset-*` support:

- **Palette (`theme/Theme.qml`):**
  - Background: `#030708` | Rail/Header: `#070D10` | Panel: `#09141A` | Card Surface: `#132229`
  - Borders: `#354A52` (default), `#70869A` (interactive control)
  - Typography: `#E7EEF1` (primary), `#ACBEC7` (muted)
  - Accents & Status: `#FFAC45` (amber primary), `#C98543` (amber edge), `#38200D` (amber fill), `#57DDDA` (cyan), `#89D6B4` (success), `#FFCB7D` (warning), `#FF9E9E` (danger)
- **Typography:** Self-hosted `Rajdhani-Regular.ttf`, `Rajdhani-Medium.ttf`, and `Rajdhani-SemiBold.ttf` (copied from `TERMINAL` assets so offline rendering matches).
- **Portrait Layout Structure:**
  - **Top Telemetry Bar:** `ASTRA MOBILE` wordmark, `CORE` / `FILES` connection pills, last sync timestamp.
  - **Primary Feed (`Incidents`):** `SENTINEL` priority banner (if active), `CORE` outage banner (if unreachable), `Action Required`, `Active`, `Recovering`, and collapsible `Resolved History`.
  - **Incident Detail Sheet/View:** Plain-language 7-question summary (What broke, Why, Recovery attempts, Action needed), expandable technical evidence, and Copy/Download sanitized Markdown diagnostic report.
  - **Bottom Navigation Bar (2 tabs in Phase 1, expandable for Phase 2 `TERMINAL`):** `Incidents` | `Alerts & Settings`.

---

## 15. Phased Implementation Task Breakdown (Codex vs. Gemini)

**Ownership Rule:** **Codex** handles all security-sensitive infrastructure, networking, key management, authentication, and `FILES` daemon deployment. **Gemini** handles frontend PWA components, portrait UI, offline UX, and non-privileged client tests.

| Task | Owner | Scope & Deliverables |
| :--- | :--- | :--- |
| **M1 — Tailscale & Private HTTPS on `FILES`** | **Codex** | Install official Tailscale SPK on `FILES`, enable MagicDNS + HTTPS certs, configure `tailscale serve` (no Funnel/open ports), and apply the iPhone-only Tailscale grant to the dedicated endpoint on TCP 8443. |
| **M2 — Restricted Mobile API and Authentication** | **Codex** | FILES-hosted incident and health API, scoped CORE export, mobile sessions, and freshness telemetry. |
| **M3 — Supervised Dispatcher (`astra-mobile-dispatcher`)** | **Codex** | Build `FILES` polling daemon (`15–30s`) with `PROJECT AUTONOMY` supervision, auto-start, bounded restart recovery, and `status.json` reporting; `CORE /ready` outage detector; `since_seq` / `db_instance_id` cursor reconciliation; `SENTINEL`/escalation cooldown bypass; `accepted_by_push_service` vs. `confirmed_by_user` tracking; `45m` backoff retry queue; and privacy-redacted Web Push sender. |
| **M4 — PWA Shell, Manifest & Service Worker** | **Gemini** | Create `manifest.webmanifest`, iOS icons (`180x180`, `192x192`, `512x512`), `sw.js` (app-shell cache, `push`, `notificationclick` with `/mobile-api/push/ack`, `pushsubscriptionchange`), and user-gesture `PushManager` subscription flow. |
| **M5 — Portrait `TERMINAL` Incident UI** | **Gemini** | Build responsive portrait UI using `Theme.qml` colors and `Rajdhani` fonts: telemetry header (including dispatcher heartbeat & queue health), `SENTINEL` priority & `CORE` outage banners, plain-language incident cards, detail view, and sanitized diagnostic report copy/download. |
| **M6 — Preferences, Test Push, Offline Guards & Verification** | **Gemini** | Implement notification preferences UI (severity filter, quiet hours, resolution toggle), user-triggered Test Push button with accepted vs. confirmed status readout, subscription-expiration re-subscribe prompt, offline/stale-telemetry banners, and automated frontend unit/DOM tests. |
| **M7 — End-to-End iPhone Verification** | **Joint** | **Codex** verifies Tailscale ACL isolation, read-only `CORE` token enforcement, cursor-reset reconciliation, and lock-screen redaction; **User + Gemini** verify Home Screen install, `PushManager` subscription, Test Push confirmation, `CORE` outage alert, and offline behavior on iPhone. |

## M2 Mobile API Contract

Use the verified FILES Tailscale HTTPS origin on TCP 8443 with the `/mobile-api` prefix. The listener binds to FILES loopback. The DSM Container Manager restart policy is `unless-stopped`. The container runs as UID/GID 65532, with a read-only image, no added capabilities, and limits of 128 MiB, 32 processes, and eight HTTP workers. FILES uses 128 Docker CPU shares for relative scheduling because DSM does not support a hard CPU quota.

- `POST /login` accepts JSON `{"password":"…"}` from the exact HTTPS origin. The response sets a Secure, HttpOnly, SameSite=Strict session cookie and returns `csrf_token`. Sessions expire after 30 minutes and on API restart. Login is limited to five attempts per minute. `GET /session` returns the CSRF token for an active session. `POST /logout` requires JSON, the exact origin, and `X-CSRF-Token`.
- `GET /health` reports FILES API availability, independent CORE readiness (`core: online|offline|unknown`), cache state (`data_state: current|stale|disconnected`), and `observed_at` (Unix seconds, or null). FILES polls every 20 seconds. Cached results become stale after 60 seconds or a failed fetch. Incident endpoints return 503 until there is a snapshot, then mark cached results explicitly.
- `GET /incidents` returns active incidents, `db_instance_id`, and `snapshot_cursor`. `GET /incidents/history` returns resolved incidents from the bounded snapshot. `GET /incidents/{id}` includes the incident and up to four recent recovery attempts. CORE exports up to 100 incident records, with active ones first.
- `GET /incidents/events?db_instance_id=<epoch>&since_seq=<cursor>` returns ordered events plus `min_available_seq`, `max_seq`, `next_seq`, `cursor_expired`, and `resync_required`. The window retains up to 100 events. On `resync_required`, discard the old cursor and load the snapshot again. Advance after processing, deduplicate by event ID, and retry from the stored cursor after disconnect.
- Unauthenticated reads return 401. Unlisted routes return 404 and there is no generic forwarding. Push endpoints and reports are outside M2. The CORE service key authorizes only the fixed encrypted snapshot export from the FILES LAN address. The separate readiness check requires no service credential. FILES sends sanitized health through the existing infrastructure collector, with a 90-second heartbeat freshness limit.

Production verification (December 3, 2026): iPhone cellular returned `authentication_required` with Tailscale enabled and could not connect with Tailscale disabled. FILES reported current data and CORE received its health heartbeat. Startup uses the Docker restart configuration. A NAS reboot was outside this verification.

## M3 Dispatcher API Contract

M3 adds a separate FILES dispatcher behind `/mobile-api/push` on the existing private HTTPS origin. Browser and service-worker calls use the M2 session cookie with same-origin credentials. Get the CSRF token from `GET /mobile-api/session`. Send it as `X-CSRF-Token` on every push POST with `Content-Type: application/json`. Request bodies are limited to 4 KiB. A missing or expired session returns 401. Invalid CSRF or origin returns 403.

| Method and path under `/mobile-api/push` | Request and response |
|---|---|
| `GET /vapid-public-key` | `{public_key}`, an unpadded base64url P-256 public key for `PushManager.subscribe({userVisibleOnly: true, applicationServerKey})`. Decode it to a byte array. |
| `POST /subscribe` | Send `PushSubscription.toJSON()`. Returns `{subscription_id, status: "active"}`. Refresh registration with the same endpoint after the browser updates its keys. Store the opaque ID locally. There are up to eight active subscriptions. |
| `POST /subscription` | Send `{subscription_id}`. Returns the ID and `status` (`active` or `expired`). An unknown or removed ID returns 404. |
| `POST /unsubscribe` | Send `{subscription_id}`. Returns `{status: "unsubscribed"}` and cancels pending deliveries. Call the browser's `unsubscribe()` as well. An in-flight delivery may already have reached the push service. |
| `POST /test` | Send `{subscription_id}`. HTTP 202 returns `{delivery_id, status: "queued"}`. Limit one per subscription per 15 seconds. |
| `POST /delivery` | Send `{subscription_id, delivery_id}`. Returns `{id, status, attempts, accepted, acknowledged}`. The latter two are Unix timestamps or null. Status is `queued`, `retrying`, `accepted_by_push_service`, `confirmed_by_user`, `failed_expired`, or `dropped`. |
| `POST /ack` | Same request and response as `/delivery`. Call after a user taps or explicitly acknowledges, never on push reception. Idempotent after push acceptance. 409 means the acceptance record is not yet available. For a 401 at click time, open the app and complete acknowledgement after sign-in. |
| `GET /health` | Dispatcher status, CORE reachability, feed freshness, `last_heartbeat_at`, `heartbeat_age_sec`, `queue_depth`, `oldest_queued_age_sec`, `delivery_failures_1h`, `last_delivery_error_at`, `vapid_errors`, and active/expired subscription counts when known. The heartbeat is stale after 90 seconds. |

Encrypted push payloads contain only `title`, `body`, `delivery_id`, and `subscription_id`. Open the app on click. Keep the opaque IDs available for acknowledgement and deduplicate clicks and displayed notifications by delivery ID. A process interruption after provider acceptance and before the local SQLite update can result in redelivery with the same ID. A provider acceptance timestamp does not establish device receipt. No incident details, device names, camera information, or secrets are in notifications.

The dispatcher uses the M2 restricted export directly. It persists its cursor, event deduplication, subscriptions, and delivery history in private SQLite on FILES, along with a separate private VAPID key. A replaced or truncated feed is reconciled against the available incident snapshot. CORE outage/recovery requires two consecutive readiness observations in each direction. New critical events and severity escalations bypass routine cooldowns. Requests use a fixed HTTPS push-provider allowlist with redirects and inherited HTTP proxies disabled. The retry window is 45 minutes, with at most five delivery attempts. History retention is up to seven days, subject to a size cap. Quiet hours and editable notification preferences are outside this implementation.

The FILES container starts with DSM Container Manager, with a persisted launch budget of three starts per 15 minutes and a 15-minute worker cooldown after three consecutive internal failures. The existing PROJECT AUTONOMY FILES collector copies sanitized numeric dispatcher telemetry into `/run/astra-mobile-dispatcher-status.json` on CORE. The dispatcher health API applies freshness checks. The collector publishes timestamps so consumers can reject stale observations. NEXUS presentation is unchanged.

Production verification (December 3, 2026): FILES dispatcher reported a fresh heartbeat, CORE online, a current feed, an empty queue and no delivery failures. The existing collector published the sanitized metrics on CORE, and the private Serve configuration preserved the existing M1 and M2 mounts. Unauthenticated loopback push reads returned 401, an excluded route returned 404, and the dispatcher did not accept the NAS LAN address. Actual iPhone delivery and startup after a NAS reboot were not exercised.

## TERMINAL Parity Implementation Matrix

`ASTRA MOBILE` defaults to `TERMINAL` (`COMMAND` dashboard) and switches to `NEXUS` on demand or when opening a push notification. The table below documents exact backend gaps required for full `TERMINAL` parity without bypassing `FILES` read-only security boundaries:

| Feature Area | Existing Supported Functionality | Required Backend Extensions (Codex) | Required Frontend Work | iPhone Browser Limitations | Security Considerations |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **NEXUS Diagnostics & Push** | Login/logout, `CORE` readiness, incidents, history, dispatcher health, Web Push subscribe/test/ack | Optional `GET /mobile-api/push/history` and editable quiet hours | Already implemented in `NEXUS` mode | Push requires iOS 16.4+ Home Screen standalone launch | Strictly read-only incident data; redacted lock-screen payloads |
| **SENTINEL & Cameras** | `SENTINEL` incident & health status from `/mobile-api/incidents` & `/health` | Scoped camera list + HLS/WebRTC or snapshot proxy on `FILES -> CORE` | Live camera player/snapshot card & armed-state indicator | Background audio/wake-lock limits in iOS PWA; no background RTSP | Never expose raw Tapo RTSP URLs, credentials, or public camera streams |
| **Command & Voice** | Navigation shell (`COMMAND`, `VOICE`) | Scoped `CORE` voice/text intent & TTS proxy (`/mobile-api/voice/*`) | Mic capture (`MediaRecorder`), waveform, transcript cards | Safari `MediaRecorder` / mic permission requires foreground user gesture; no always-on wake word | Rate-limit inference; never allow arbitrary AI-generated shell/admin commands |
| **Home Control (Lighting)** | Navigation shell (`HOME CONTROL`) | Scoped Home Assistant entity read + allowlisted scene/light toggle proxy | Room list, brightness sliders (`TerminalSlider`), toggle rows | None (standard HTTPS fetch) | Allowlist non-security entities only; exclude locks/alarm disarm without extra auth |
| **Cinema, Music, Now Playing** | Navigation shell (`CINEMA`, `MUSIC`, `NOW PLAYING`) | Scoped Plex/Music Assistant metadata, output list, and playback control proxy | Library shelves, artwork, transport & Bluetooth output selector | iOS Safari audio playback pauses when locked unless media session active | Never expose Plex master token or NAS filesystem paths |
| **Downloads & Observatory** | Navigation shell (`DOWNLOADS`, `OBSERVATORY`) | Read-only qBittorrent/*arr queue summary + Observatory feed proxy | Queue list & image/feed viewer | None | Read-only queue view; no torrent/indexer config mutation |
| **Settings** | Session sign-out & link to `NEXUS` Push Alerts | Scoped per-device preference sync (if needed) | Display/preference toggles | iOS PWA cannot control hardware screen brightness or Android kiosk lock | Keep admin/Vault/recovery settings strictly excluded |

## Restricted TERMINAL baseline

The mobile session gates `GET /mobile-api/terminal/home` and the CSRF-protected `POST /mobile-api/terminal/light` and `POST /mobile-api/terminal/command`. Lighting accepts one existing permitted entity and exactly one of explicit power or brightness from 1–100. It uses CORE's existing confirmation results. Text requests use CORE's local inference router without tools, cloud or shared history. FILES and CORE use a separate encrypted, short-lived, replay-checked protocol with an operation allowlist. Browsers never receive the service key.

FILES uses a new loopback static container and a separate loopback API bridge on the existing private HTTPS listener. The prior web container remains available on port 18767 for immediate rollback. Repoint only the Serve root mount to `http://127.0.0.1:18767` and remove the `/mobile-api/terminal` mount to roll back the frontend. CORE uses the existing release and rollback workflow. M1, M2, and M3 routes remain in place.

## Camera and Room Terminal checkpoint

Camera inventory and playback use the existing CORE relay via the authenticated FILES TERMINAL bridge. Access requires the mobile session. Opening a stream also requires CSRF validation. The encrypted CORE camera operations accept only inventory, a configured camera identifier, and allowlisted HLS resources. FILES binds stream tickets to the viewing session and rejects external playlist URLs. Safari receives the normal HLS playlist window. Android continues to receive its existing startup playlist behavior. Camera data is not cached by the service worker.

The mobile viewer starts muted, offers explicit playback and unmute controls, reconnects with bounded backoff while visible, and releases playback in the background. Expanded view stays inside the PWA. Safari may require a tap to play or enable audio. [WebKit media playback policies](https://webkit.org/blog/6784/new-video-policies-for-ios/). Locked or suspended browsers are not active monitors. Audio availability depends on the source track and still requires physical verification.

Room Terminal and Personal mode share the existing mobile sign-in. A random installation ID and device name, room, and wake-lock preference live in that installation's browser storage. A room assignment changes the default lighting view and HOME summary. It grants no new permissions. Room mode can request a screen wake lock while visible. WebKit documents Home Screen web app support starting with iOS 18.4. [WebKit Safari 18.4 features](https://webkit.org/blog/16574/webkit-features-in-safari-18-4/). Browser suspension, user locking, and OS conditions can release the lock. Room-specific access policies need a separately authorized provisioning flow.

Mobile SENTINEL remains pending camera acceptance. The next step is to reuse the CORE arm and acknowledgement cursor contract with separate mobile listener capacity so mobile polling cannot consume Android's listener slots. Sound-triggered push fallback will need an explicit device-to-subscription association and must retain redacted payloads. Existing incident push notifications do not deliver individual sound events.

## Functional TERMINAL Expansion

- **HOME Centerpiece & Persistent Video:** `TERMINAL` HOME (`command`) renders the persisted default camera (`astra_mobile_default_camera_v1`) as the primary visual centerpiece with camera selection, Mute/Unmute, Return to Live, Expand/Restore (`object-fit: contain`), room controls, `ASTRA COMMAND` quick access, and `SENTINEL` controls. Non-camera DOM slots update in place so `loadHome()` and `refreshTelemetry()` refreshes never restart or detach the active `<video>` element.
- **Mobile SENTINEL (`POST /mobile-api/terminal/camera/listen`):** `astra_core/home/cameras.py` exposes `listen_for` on `app.state.mobile_camera_relay`; `astra_core/mobile_terminal.py` (`camera_listen`) and `deployment/mobile/terminal_api.py` (`/camera/listen`) forward per-device `{entity, owner, arm, core_session, ack}` long-polls to `CameraEvents` with deduplicated `event_id` handling. Sound alerts trigger automatic fullscreen takeover with `TAP FOR LIVE AUDIO` fallback when iOS blocks unmuted autoplay, `Dismiss (Keep Armed)` to exit takeover while continuing monitoring, explicit `RECONNECTING`/`DEGRADED`/`UNAVAILABLE` states, and Web Push fallback notice.
- **Always-Awake Display:** `roomDevice.wake` defaults to `true` for both `Personal` and `Room Terminal` modes, acquires/reacquires `navigator.wakeLock` on foreground `visibilitychange`, releases on hide or logout, and reports truthful OS/browser lock state (`active`, `denied`, `unsupported`, `inactive`).
- **Cutover (`--terminal-expansion`):** `deployment/mobile/install-camera-checkpoint.sh --terminal-expansion` deploys the updated static and terminal bridge containers on `127.0.0.1:18778` / `18779`, preserving `18776` / `18777` for rollback.
