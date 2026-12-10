# ASTRA MOBILE — Visual Design Specification

**Status:** Dual-Interface (`TERMINAL` primary + `NEXUS` secondary) implemented in `deployment/mobile/web/`, verified (`tests/test_mobile_web.py`), and staged on `FILES` (`/tmp/astra-mobile-web-stage`).  
**Target Form Factor:** iPhone Portrait Standalone PWA (`390x844` baseline, `375x667` to `430x932` responsive)  
**Verified Source:** `TERMINAL` Build `89` (`v0.8.5`, `CMakeLists.txt`: `QT_ANDROID_VERSION_CODE 89`) for primary `TERMINAL` mode (`NavigationState.qml`, `DashboardRegistry.qml`, `Theme.qml`, `ConsoleHeader.qml`, `InstrumentFrame.qml`, `TerminalButton.qml`), and `NEXUS 3.0 APEX` (`nexus.css`) for secondary `NEXUS` mode (`body.mode-nexus`).  
**Scope:** Phase 1 (Incident Monitoring, Infrastructure Status, Notification History & Preferences) with explicit Phase 2 expansion points for full `TERMINAL` functionality.

---

## 1. Build 89 Visual System & Centralized CSS Design Tokens

`ASTRA MOBILE` translates `TERMINAL` Build 89's exact production colors, gradients, borders, and typography into a **single centralized token file (`tokens.css`)** so future theme adjustments can be made in one place.

### 1.1 Production Token Audit (Verified in Build 89 QML)

| Category | Build 89 QML Source | Exact Production Values |
| :--- | :--- | :--- |
| **Backgrounds & Panel Surfaces** | `Theme.qml`, `Main.qml`, `InstrumentFrame.qml`, `LightingScreen.qml`, `VoiceScreen.qml`, `NavigationRail.qml` | Root `--bg-void`: `#030708`; Rail `--bg-rail`: `#070D10` (`NavigationRail` frame `#071014`); Panel `--bg-panel`: `#09141A`; Surface `--bg-surface`: `#132229`; Card deep stop: `#020609`; Screen-level card surfaces (`LightingScreen`): `#08131A` / `#0A141B` -> `#070E13`; Input well (`TerminalField`): `#101D26` (idle) / `#14232C` (focus); Active pill (`LightingScreen`): `#0E1C24` (idle) / `#1C323E` (pressed); Voice card: `#172630`; Overlay: `#E6090E14` |
| **Primary & Secondary Accents** | `Theme.qml`, `TerminalButton.qml`, `TerminalSlider.qml`, `ConsoleHeader.qml` | Primary amber `--accent-amber`: `#FFAC45`; Edge: `#C98543`; Fill: `#38200D`; Secondary slate-blue: `#55768D`; Cyan focus/live `--cyan`: `#57DDDA`; Active Bluetooth/header surface: `#0C2736` (pressed `#18303D`, popup row `#0E2D3D`) |
| **Typography & Text Colors** | `Theme.qml`, `TerminalText.qml`, `TerminalButton.qml` | Fonts: `Rajdhani-Regular.ttf` (`400`), `Rajdhani-Medium.ttf` (`500`), `Rajdhani-SemiBold.ttf` (`600`), mono: `Menlo` / `monospace`; Primary ink: `#E7EEF1`; Muted ink: `#ACBEC7`; Illuminated button ink: `#FFF4DE` |
| **Borders, Dividers & Selection** | `Theme.qml`, `InstrumentFrame.qml`, `ConsoleHeader.qml`, `LightingScreen.qml`, `TerminalField.qml` | Panel rim: `#354A52`; Control border: `#70869A`; Highlighted rim: `#B57731` / `#C98543`; Header rim: `#47606F`; Card rim (`LightingScreen`): `#223E4B` / `#213946`; Dividers: `#1A303B`, `#1C3542`, `#263A45`; Focus/selection rim: `#57DDDA` (`Theme.cyan`) |
| **Buttons & Navigation** | `TerminalButton.qml`, `ToggleRow.qml`, `IconControl.qml`, `NavigationRail.qml` | Idle button gradient: `#16262F -> #0A141A -> #040C11` (hover `#16232B`, rim `#47606D`, inner `#142A35`); Illuminated/selected button gradient: `#793D17 -> #53240A -> #44200D -> #9D4C12` (rim `#E29C45`, inner `#7F491C`, 3-ring halo `#39200D / #744319 / #BE7E31`, bottom shine `#4F2D11 -> #FFE0A4 -> #4F2D11`); Toggle track: `#070D10` (off) / `#38200D` (on), thumb `#ACBEC7` / `#FFAC45` |
| **Status Indicators** | `Theme.qml`, `ConsoleHeader.qml`, `StatusTag.qml` | `ONLINE` pill (`ConsoleHeader`): fill `#06301D`, border `#20C86D`, text `#39F59A`; `OFFLINE` pill: fill `#3A240B`, border `#DB9E4B`, text `#FFCB7D`; General success: `#89D6B4`; Warning: `#FFCB7D`; Critical danger: `#FF9E9E` (and `#FF505F` critical battery/alert ink, `#FF9E42` low-warning ink) |
| **Gradients, Illumination & Decor** | `ConsoleHeader.qml`, `InstrumentFrame.qml`, `Scanlines.qml`, `TerminalSlider.qml` | Header bar gradient: `#20313B -> #0D171D -> #03080C -> #081218` with `#ABC0C7` / `#1D3746` diagonal accent; Frame rim gradient: `#78919B -> edge -> #172C36 -> #45606D` + `#8CABB2` top specular highlight + `#081219` / `#101D24` inner rings; Slider glow: `#30FFAA43` (`#FFD584 -> #DF8C23`); Scanlines: `#0B000000` (`4px` pitch) |

### 1.2 Centralized CSS Design Tokens (`tokens.css`)
All `ASTRA MOBILE` stylesheets must import `tokens.css` and reference these custom properties exclusively:

```css
:root {
  /* Backgrounds & Surfaces */
  --bg-void: #030708;
  --bg-rail: #070D10;
  --bg-rail-frame: #071014;
  --bg-panel: #09141A;
  --bg-panel-deep: #020609;
  --bg-surface: #132229;
  --bg-card-alt: #08131A;
  --bg-field: #101D26;
  --bg-field-focus: #14232C;
  --bg-pill-idle: #0E1C24;
  --bg-pill-pressed: #1C323E;
  --bg-voice-card: #172630;
  --bg-overlay: rgba(9, 14, 20, 0.90);

  /* Typography & Ink */
  --font-sans: "Rajdhani", -apple-system, BlinkMacSystemFont, sans-serif;
  --font-display: "Rajdhani", -apple-system, BlinkMacSystemFont, sans-serif;
  --font-mono: "Menlo", ui-monospace, SFMono-Regular, monospace;
  --text-primary: #E7EEF1;
  --text-muted: #ACBEC7;
  --text-illuminated: #FFF4DE;

  /* Primary & Secondary Accents */
  --accent-amber: #FFAC45;
  --accent-edge: #C98543;
  --accent-edge-lit: #B57731;
  --accent-fill: #38200D;
  --secondary-slate: #55768D;
  --cyan: #57DDDA;
  --cyan-surface: #0C2736;
  --cyan-surface-active: #0E2D3D;
  --cyan-surface-pressed: #18303D;

  /* Borders & Dividers */
  --border-default: #354A52;
  --border-control: #70869A;
  --border-header: #47606F;
  --border-card: #223E4B;
  --border-field: #476170;
  --border-divider: #1A303B;
  --border-divider-alt: #1C3542;
  --border-inner: #101D24;
  --border-rim-light: #78919B;
  --border-specular: rgba(140, 171, 178, 0.28);

  /* Status Indicators */
  --status-online-bg: #06301D;
  --status-online-border: #20C86D;
  --status-online-ink: #39F59A;
  --status-offline-bg: #3A240B;
  --status-offline-border: #DB9E4B;
  --status-success: #89D6B4;
  --status-warning: #FFCB7D;
  --status-warning-strong: #FF9E42;
  --status-danger: #FF9E9E;
  --status-critical-ink: #FF505F;

  /* Gradients & Illumination */
  --grad-header: linear-gradient(180deg, #20313B 0%, #0D171D 8%, #03080C 50%, #081218 100%);
  --grad-panel: linear-gradient(165deg, #152833 0%, #09141A 16%, #050C10 70%, #020609 100%);
  --grad-btn-idle: linear-gradient(180deg, #16262F 0%, #0A141A 18%, #040C11 100%);
  --grad-btn-lit: linear-gradient(180deg, #793D17 0%, #53240A 17%, #44200D 75%, #9D4C12 100%);
  --btn-lit-border: #E29C45;
  --btn-lit-inner: #7F491C;
  --btn-lit-shine: linear-gradient(90deg, #4F2D11 0%, #FFE0A4 50%, #4F2D11 100%);
  --glow-amber-halo: 0 0 0 1px #BE7E31, 0 0 8px rgba(190, 126, 49, 0.35);
  --scanline-pattern: repeating-linear-gradient(
    to bottom,
    rgba(0, 0, 0, 0.043) 0px,
    rgba(0, 0, 0, 0.043) 1px,
    transparent 1px,
    transparent 4px
  );

  /* Radii, Touch & Motion */
  --radius-panel: 13px;
  --radius-header: 11px;
  --radius-control: 6px;
  --radius-pill: 9px;
  --touch-min: 48px;
  --motion-fast: 120ms;
  --motion-transition: 190ms;
}

@media (prefers-reduced-motion: reduce) {
  :root {
    --motion-fast: 0ms;
    --motion-transition: 0ms;
    --scanline-pattern: none;
  }
}
```

### 1.3 Typography & Surface Grammar
- **Screen Title:** `24px` (`1.5rem`), `var(--font-display)` SemiBold (`600`), uppercase, `0.06em` letter-spacing.
- **Card / Section Heading:** `19px` (`1.1875rem`), `var(--font-display)` SemiBold (`600`), `var(--text-primary)`.
- **Body Copy (Plain-Language Summaries):** `16px` (`1rem`), `var(--font-sans)` Regular (`400`), line-height `1.42` (prevents iOS Safari auto-zoom).
- **Micro Labels & Status Tags (`TerminalText.micro`):** `13px` (`0.8125rem`), `var(--font-sans)` Medium (`500`), uppercase, `0.08em` letter-spacing, `var(--text-muted)`.
- **Technical / Log Text (`TerminalText.technical`):** `13px`, `var(--font-mono)`, `tabular-nums`.
- **Sculpted Instrument Panels (`InstrumentFrame.qml`):** `var(--radius-panel)`, `var(--grad-panel)` fill, `var(--border-default)` outer rim (`var(--accent-edge-lit)` when highlighted), `var(--border-inner)` inset hairline, and top `var(--border-specular)` highlight.
- **Illuminated Amber Buttons (`TerminalButton.qml`):** Primary CTAs use `var(--grad-btn-lit)`, `var(--btn-lit-border)`, `var(--text-illuminated)`, `var(--glow-amber-halo)`, and the bottom `var(--btn-lit-shine)` bar. Idle buttons use `var(--grad-btn-idle)` with `#47606D` outer rim and `#142A35` inner rim.
- **Diamond Status Tags (`StatusTag.qml`):** `6x6px` `45deg` rotated diamond paired with uppercase micro-text; `ONLINE`/`OFFLINE` header pills use `var(--status-online-*)` (`#06301D` / `#20C86D` / `#39F59A`) and `var(--status-offline-bg)` / `var(--status-offline-border)` / `var(--status-warning)`.

---

## 2. Non-Color Severity & Accessibility System

Critical incidents must be immediately recognizable without relying on color alone:

| State / Severity | Shape / Icon | Text Prefix | Border & Surface Treatment |
| :--- | :--- | :--- | :--- |
| **Critical / `SENTINEL`** | Double-ring exclamation octagon + `!!` | `CRITICAL // SENTINEL` or `CRITICAL` | `2px` solid `--danger` border, left `4px` solid bar, subtle pulsing corner indicator (static if reduced motion) |
| **Action Required** | Triangle warning glyph + `!` | `ACTION REQUIRED` | `2px` `--accent-edge` border, `--accent-fill` header strip |
| **Active (Non-Critical)** | Filled diamond (`45deg`) | `ACTIVE` | `1.5px` `--warning` border |
| **Recovering** | Rotating/split arc glyph | `RECOVERING` | `1.5px` `--cyan` border, dashed inner hairline |
| **Stale / Unknown** | Hollow question diamond | `STALE` / `UNKNOWN` | Dashed `--warning` border, hatched/dimmed header |
| **Resolved / Healthy** | Checkmark diamond | `RESOLVED` / `ONLINE` | `1px` `--border-default`, `--success` diamond + text |

- **Touch Targets:** Minimum `48x48px` (`Theme.touch`) for all buttons, tabs, accordion toggles, and list rows; `>= 8px` spacing between adjacent tap targets.
- **Safe-Area Insets:** `viewport-fit=cover` in `<meta name="viewport">`; top bar pads `env(safe-area-inset-top)`, bottom navigation pads `env(safe-area-inset-bottom)`.

---

## 3. Navigation Architecture & Phase 2 Expansion

### 3.1 Bottom Navigation Bar (Phase 1)
Fixed to the bottom edge (`--bg-rail`, top `1px` rim `--border-default`, `56px` content height + `env(safe-area-inset-bottom)`):
1. **HOME** — Mobile Home Dashboard (priority summary + quick status).
2. **INCIDENTS** — Active incident list + resolved history (with numeric badge showing active/action-required count; badge uses shape + count, e.g. `! 2`).
3. **STATUS** — Infrastructure health (`CORE`, `FILES`, watchdogs, dispatcher heartbeat, push queue).
4. **ALERTS** — Notification history + preferences + Test Push.

Each active tab uses `TerminalButton`'s illuminated amber treatment (`--accent-fill` + bottom amber glow bar).

### 3.2 Phase 2 Expansion Points for Full `TERMINAL`
To avoid redesigning navigation when full `TERMINAL` capabilities arrive:
- **Reserved 5th Slot (`MORE / TERMINAL`):** A 5th bottom tab (`TERMINAL` or `SYSTEMS`) will open a portrait **System Drawer** (styled like `NavigationRail.qml` in vertical list mode) housing future `TERMINAL` modules:
  - `Voice / Assistant` (`VoiceScreen.qml`)
  - `Media & Cinema` (`MediaScreen.qml` / `CinemaScreen.qml`)
  - `Lighting & Devices` (`LightingScreen.qml` / `DevicesScreen.qml`)
  - `Command Deck` (`CommandScreen.qml`)
- **Shared Header Slot:** The top telemetry bar reserves a right-side action slot (currently `SYNC` / `HEALTH` pill) that can later host a compact `Voice` mic trigger without altering screen layouts.

---

## 4. Screen-by-Screen Design

### 4.1 Persistent Top Telemetry Bar
Height: `52px` + `env(safe-area-inset-top)`.
- **Left:** `ASTRA MOBILE` wordmark (`Rajdhani` SemiBold, `18px`, `--text-primary`) + small `FILES` origin tag.
- **Right:** Two compact status pills (`>= 32px` visual height, `48px` tap area opening the **Status** tab):
  - `CORE: ON` / `CORE: OFF` (`StatusTag` diamond + text).
  - `SYNC: 12s` (turns `STALE` if `> 2m`, `OFFLINE` if disconnected).

---

### 4.2 Mobile Home Dashboard (`HOME`)
Designed to answer *"Is anything broken right now, and do I need to act?"* in under 2 seconds:

1. **Priority Alert Banner (Conditional — Top of Stack):**
   - **`CORE` Unreachable Banner:** Shown immediately if `FILES` cannot reach `CORE /ready`. Displays `CRITICAL // CORE UNREACHABLE`, duration offline, and explicit notice that `CORE`-hosted telemetry (including `SENTINEL`) cannot be verified.
   - **`SENTINEL` Priority Card:** Always pinned above all other incidents when any `SENTINEL` incident is active.
2. **System Posture Card:**
   - Displays **ACTION REQUIRED (`n`)**, **ACTIVE (`n`)**, and **RECOVERING (`n`)** as three large, tappable metric tiles (`48px+` height) in a 3-column grid.
   - If `0` active incidents **and** `CORE` + `FILES` + dispatcher heartbeat are fresh: displays `ALL MONITORED SYSTEMS NOMINAL` (`ONLINE` diamond).
   - If telemetry is stale or disconnected: **never** shows nominal; shows `TELEMETRY UNVERIFIED` instead.
3. **Top Priority Incident Preview (Max 2 Cards):**
   - Shows the highest-severity unresolved incident(s) with component name, plain-language 1-line summary (*"What broke"*), and *"Tap for action"* cue.
4. **Dispatcher & Push Readiness Strip:**
   - Compact 1-row card at the bottom of Home: `PUSH: ACTIVE` (or `EXPIRED — RE-ENABLE`) | `HEARTBEAT: 14s AGO` | `QUEUE: 0`.

---

### 4.3 Active Incident List (`INCIDENTS`)
Vertical scrolling list with `12px` card gaps and `14px` horizontal page padding:

1. **Filter Strip (`SectionTabs.qml` style):** Horizontal scrollable chips: `ALL (n)`, `SENTINEL`, `ACTION REQ`, `RECOVERING`, `RESOLVED`.
2. **Grouped Priority Order:**
   1. `SENTINEL PRIORITY` (pinned top group, distinct `2px` `--danger` frame).
   2. `ACTION REQUIRED` (needs human intervention).
   3. `ACTIVE` & `RECOVERING` (grouped with related dependency tags so shared root causes like `Gluetun VPN` -> `qBittorrent/Prowlarr` are clear without hiding individual components).
   4. `RESOLVED HISTORY` (collapsed by default in an accordion to keep clutter minimal).
3. **Incident Card Anatomy (100% width, `>= 88px` height):**
   - **Row 1:** Non-color severity badge (`CRITICAL` / `ACTION REQUIRED` / `ACTIVE` / `RECOVERING`) + Component & Host (`PLEX · FILES`).
   - **Row 2:** Plain-language failure summary (2-line clamp, `16px`).
   - **Row 3:** `Detected 14m ago` · `Recovery: 2/3 attempts` · Right chevron `>`.

---

### 4.4 Incident Detail Screen
Opened from any incident card or by tapping an iPhone push notification (`/?incident=<id>&ack=<notification_id>`):

1. **Sticky Sub-Header (`48px+` back button):** `< INCIDENTS` | `INCIDENT #<short_id>` | Severity Badge.
2. **Plain-Language 7-Question Briefing Card:**
   - **What broke & What's affected:** Clear 1–2 sentence summary.
   - **Confirmed vs. Suspected Cause:** Visually separated fields (`CONFIRMED CAUSE` vs. `SUSPECTED / UNKNOWN CAUSE`—never conflated).
   - **What ASTRA attempted:** Recovery attempt summary (`Success` / `Failed` / `Not Eligible`).
   - **What you need to do:** Highlighted `--accent-fill` action box with numbered steps (or *"No action required — monitoring"*).
3. **Related Dependencies & Timeline:**
   - Chips for upstream/downstream affected components (tappable to jump to related incidents).
   - Chronological recovery & state-transition timeline (`HH:MM:SS` monospace timestamps) + **Last Successful Health Check** timestamp.
4. **Expandable Technical Evidence (Collapsed by Default):**
   - Monospace `--bg-surface` drawer containing sanitized error messages and evidence.
5. **Diagnostic Report Actions (Bottom Action Bar):**
   - Two `48px`-tall `TerminalButton` actions side-by-side: **COPY REPORT** (illuminated amber) and **DOWNLOAD .MD** (secondary control). Both use the Task 12 sanitized/redacted Markdown report.

---

### 4.5 Infrastructure Status (`STATUS`)
Read-only health overview combining `CORE` telemetry and local `FILES` watchdog data:

1. **Core Nodes Section:**
   - **CORE (`192.168.68.85`):** Reachability (`ONLINE` / `UNREACHABLE`), last `/ready` OK timestamp, current release tag.
   - **FILES (`192.168.68.83`):** Local API & watchdog status, always available when Tailscale reaches `FILES` even if `CORE` is down.
2. **FILES Mobile Dispatcher & Push Pipeline Card:**
   - **Dispatcher Heartbeat:** `FRESH (18s ago)` or `STALE (>90s)`.
   - **Notification Queue:** `Queue Depth: 0`, `Oldest Queued: —`, `Delivery Failures (1h): 0`.
   - **Device Push Subscription:** `ACTIVE` / `EXPIRED (Tap to re-subscribe)` / `NOT ENABLED`.
3. **Monitored Services Grid (2-column compact tiles):**
   - `SENTINEL`, `Plex`, `Gluetun VPN`, `qBittorrent`, `Prowlarr`, `Sonarr`, `Radarr`, `Music Assistant`, `Ollama`, `Kokoro`.
   - Each tile shows `StatusTag` diamond + 1-word status (`ONLINE`, `DEGRADED`, `OFFLINE`, `UNKNOWN`), never `ONLINE` when `CORE` is unreachable and local `FILES` probe is absent.

---

### 4.6 Notification History (`ALERTS` -> `HISTORY` Segment)
Top segmented toggle inside the `ALERTS` tab: `HISTORY` | `PREFERENCES`:

- **Chronological Alert Log:** Shows recent push notifications sent to this device (and `core-unreachable` local alerts).
- **Explicit Delivery vs. Confirmation Status:** Each row displays two distinct micro-tags:
  - **Push Service:** `ACCEPTED (APNs)` | `RETRYING` | `FAILED / EXPIRED`
  - **User Status:** `CONFIRMED` (tapped/opened with timestamp) | `UNCONFIRMED`
- **Privacy Note:** History inside the authenticated PWA shows full sanitized component summaries; tapping any row opens the corresponding Incident Detail Screen.

---

### 4.7 Notification Preferences (`ALERTS` -> `PREFERENCES` Segment)
1. **iPhone Push Registration Card:**
   - **Not Added to Home Screen:** Shows concise 2-step guide (*Tap Share -> Add to Home Screen, then reopen ASTRA MOBILE*).
   - **Subscription Expired (`410 Gone`) or Disabled:** Prominent `TerminalButton` (**ENABLE PUSH ALERTS** / **RE-SUBSCRIBE DEVICE**) bound to a direct user tap.
   - **Active:** Shows device status + **SEND TEST NOTIFICATION** button (`POST /mobile-api/push/test`) with live readout showing `Accepted by Push Service` -> `Confirmed by User` upon tap.
2. **Alert Rules (Large `48px` toggle rows):**
   - **Minimum Severity:** Segmented selector (`CRITICAL ONLY`, `HIGH+`, `MEDIUM+`, `ALL`).
   - **Notify on Resolution:** Toggle switch (`ON` / `OFF`).
   - **Quiet Hours:** Enable toggle + `Start` / `End` time pickers, with an explicit locked/highlighted note: *"Critical SENTINEL alerts, severity escalations, and CORE outages bypass quiet hours and cooldowns."*

---

## 5. Connection & Offline States

`ASTRA MOBILE` strictly enforces honest telemetry states—**never** displaying a green or "all clear" dashboard when data cannot be verified:

| Condition | Banner / Visual Treatment | Behavior |
| :--- | :--- | :--- |
| **iPhone Offline / Tailscale Off** | Full-width top `--danger` banner: `DISCONNECTED — OFFLINE MODE · LAST SYNC <time>` | Loads last cached snapshot from `IndexedDB` with a dimmed overlay badge; disables *Test Push* and *Refresh* with clear offline label. |
| **`FILES` Up, `CORE` Unreachable** | Top `CRITICAL // CORE UNREACHABLE` banner | Displays locally collected `FILES` watchdog status (`gluetun`, `qbittorrent`, `*arr`, `plex`) and marks `CORE`-only services as `UNKNOWN`. |
| **Stale Telemetry (`> 2 min` old)** | `--warning` banner: `STALE TELEMETRY — LAST UPDATED <age>` | Replaces nominal status with `STALE`; retains last known incidents with `STALE` watermark. |
| **Dispatcher Heartbeat Stale (`> 90s`)** | `--warning` strip on Home & Status: `DISPATCHER STALLED — PUSH ALERTS DELAYED` | Warns user that background push alerts may be delayed while `FILES` incident viewing remains active. |
| **Push Subscription Expired** | `--accent-edge` prompt card: `PUSH SUBSCRIPTION EXPIRED — TAP TO RE-ENABLE` | One-tap re-subscribe button using `PushManager.subscribe()`. |

---

## 6. Design Verification Checklist (For Future Implementation)
- [ ] All interactive controls `>= 48x48px` with `>= 8px` gap and `env(safe-area-inset-*)` padding.
- [ ] Body copy `>= 16px` `Rajdhani` Regular; zero horizontal scroll at `375px` and `390px` widths.
- [ ] Every severity and connection state uses icon/shape + text + border treatment, never color alone.
- [ ] `CORE` unreachable, offline, and stale states never render an "All Clear" green state.
- [ ] Lock-screen push previews remain strictly redacted; full sanitized details appear only inside the authenticated PWA.

## Functional TERMINAL baseline

The installed ATLAS APK was verified as Build 89 and matched the local signed artifact by SHA-256. The active tablet Command deck, packaged QML and theme are the reference. On iPhone the deck stacks a live Home Overview with quick room shortcuts, AI Core, and System. It reuses the tablet's instrument frames, Rajdhani, amber selected controls, teal room surfaces, and blue-gray conversation cards. Home Control shows real rooms and devices. Available lights support explicit on/off and brightness where supported. COMMAND sends a local text request and displays the response. The bell and NEXUS switch retain their existing functions.

## Functional TERMINAL Expansion

- **HOME Camera Centerpiece:** Places the live camera player (`home-camera-card`) at the top of HOME with a Build 89 styled camera selector (`terminal-select`), `All Cameras ›` shortcut, and persistent `<video>` mount across background refreshes.
- **SENTINEL Card & Takeover Overlay:** Renders the `SENTINEL` instrument card directly on HOME with status tag (`DISARMED`, `ARMING`, `ARMED · SOUND`, `SOUND DETECTED`, `RECONNECTING`, `DEGRADED`, `UNAVAILABLE`), camera selector, detection mode selector (`Sound` active; `Motion` and `Person` disabled future options), `Arm SENTINEL` / `Disarm SENTINEL` button, and Web Push fallback status. On sound detection, the fullscreen takeover bar (`sentinel-takeover-bar`) provides `TAP FOR LIVE AUDIO` (when iOS blocks unmuted autoplay), `Dismiss (Keep Armed)`, and `Disarm`.
- **Always-Awake:** Defaults `wake: true` across both `Personal` and `Room Terminal` modes and displays truthful `Always-Awake` status in the HOME `SYSTEM` instrument and `SETTINGS`.
