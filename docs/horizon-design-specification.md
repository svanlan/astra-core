# PROJECT HORIZON — Next-Generation UI & Information Architecture Specification

**Status:** Design Proposal for Review (`DESIGN ONLY` — zero production code changes)  
**Target Branch / Worktree:** `antigravity/dev` (`~/Astra-worktrees/antigravity`)  
**Target Hardware:**
- **ATLAS:** Samsung Galaxy Tab A11+ (`SM-X230`, Android 16, 16:10 landscape, `1920×1200`, TFT LCD, Android 12+ exact alarm & thermal APIs)
- **SOVEREIGN:** Amazon Fire HD 10 (`KFTRWI`, Android 9, 16:10 landscape, `1920×1200`, IPS LCD, MT8183 GPU — strict shader/blur budget)

> [!IMPORTANT]
> **Non-Negotiable Design Invariants:**
> 1. **SENTINEL P0 Priority & User Volume:** SENTINEL fullscreen live video + audio preempts every HORIZON surface (including Ambient, Clock, RELAY, CORTEX, and Entertainment) and **never** overrides user-selected media volume or system mute.
> 2. **RELAY Instant-Receive Privacy:** Authorized incoming intercom audio plays **immediately without an Accept/Decline gate**, paired with a **massive labeled `HOLD TO TALK` button** for intentional push-to-talk replies. **Never remotely activate the receiving terminal's microphone.**
> 3. **Zero Lost Capabilities:** Every working feature across all 13 existing routes and 25 QML screens has an explicit, discoverable 1–2 touch destination.
> 4. **Direct Functional Copy Only:** Zero marketing slogans, inspirational filler, or placeholder switches.
> 5. **WCAG 2.2 AA & Child-Friendly Operation:** ≥ 4.5:1 body text contrast, ≥ 3:1 large text/UI contrast, ≥ 56 dp touch targets (≥ 72 dp for primary/intercom/emergency controls), keyboard/focus accessibility, reduced-motion support, and strict Family/Adult profile isolation.

---

## 1. Exhaustive Existing Capability Inventory & Route Migration Map

Every existing route in [NavigationState.qml](file:///Users/sheavanlaningham/Astra-worktrees/antigravity/components/NavigationState.qml), all 25 screens in `screens/`, and all 9 widgets in `widgets/` are accounted for below:

| Existing Route Key / Screen | Current Capability | HORIZON Destination | Touch Depth | Notes / Preservation |
| :--- | :--- | :--- | :--- | :--- |
| `command` (`CommandScreen.qml`, 9 widgets) | Configurable home dashboard, featured camera, shortcuts | **Home** (Destination 1) | **1 touch** | Replaced by **Adaptive Home** (continuous layered surface; preserves per-terminal layout & featured camera). |
| `lighting` (`LightingScreen.qml`, `LightControl.qml`) | Room zones, House Summary, Quick Actions (`All Off`, `Evening`, `Night`, `Away`), brightness, color/Kelvin | **Environment → Rooms & Lights** | **1–2 touches** | Current room's primary lights also appear directly on **Home**. |
| `cameras` (`CamerasScreen.qml`, `LiveCameraView.qml`) | Live Tapo/HA feeds, featured camera selector, SENTINEL arm/disarm, tap-to-dismiss takeover | **Environment → Security & SENTINEL** | **1–2 touches** | Featured camera lives on **Home**; SENTINEL armed badge lives in Persistent Activity Strip from anywhere. |
| `voice` (`VoiceScreen.qml`, `CortexPanel.qml`, `RelayPanel.qml`) | Conversational AI (ECHO), CORTEX task plan review/routines, RELAY intercom/handoffs, memory | **ASTRA** (Centered Destination 3) | **1 touch** | Centered primary emblem; sub-modes: `Conversation`, `CORTEX Plans`, `RELAY`, `Memory`. |
| `cinema` (`CinemaScreen.qml`, `CinemaLanding/Detail/Playback.qml`) | Plex library, search, Continue Watching, TV episode shuffle, native YouTube (Trending/Subs/Watch Later/Liked/search), PiP/resume/subtitles/next-episode | **Entertainment → Cinema & Video** | **1–2 touches** | Full-bleed artwork, zero pagination on native library, preserves `UnifiedPlayer.qml`. |
| `audio` (`AudioScreen.qml`, `MediaSurface.qml`, `SignalSpectrum.qml`) | Music Assistant, YT Music, Loveline Icecast rewind/air dates, queue, fullscreen artwork + 64-bin spectrum, speaker target | **Entertainment → Music & Radio** | **1–2 touches** | Active playback pill stays in Persistent Activity Strip from any screen. |
| `clock` (`ClockScreen.qml`, `ClockWidget.qml`) | Digital clock, 12/24h, named shared timers, terminal recurring alarms/snooze, persistent stopwatch/laps | **Applications → Clock Studio** (+ Home/Activity Strip) | **1 touch** (from Home/Strip) / **2 touches** (Apps) | **Complete precision-instrument redesign** (Section 4.1). |
| `agenda` (`AgendaScreen.qml`) | Calendar & Central Primary School briefing, closure alerts | **Applications → Agenda** (+ Home morning card) | **1–2 touches** | Morning briefing surfaces adaptively on Home; full view in Applications. |
| `downloads` (`DownloadsScreen.qml`) | qBittorrent queue/VPN/progress, Radarr/Sonarr lookup & add | **Applications → Downloads** | **2 touches** | Preserves explicit confirmation for destructive actions. |
| `media` (`LiveObservatoryScreen.qml`, `MediaScreen.qml`, `ObservationViewer.qml`) | NASA EPIC/GOES/GIBS/Webb imagery & Space Radio | **Applications → Observatory** | **2 touches** | Image-first viewer preserved intact. |
| `RecipeViewer.qml`, `VisualResponseOverlay.qml` | Saved-first recipes, ingredient checklist, 0.5×/1×/2× scaling, timer links | **Applications → Recipes** (+ contextual overlay) | **1–2 touches** | Voice/contextual recipe overlay opens cleanly; SENTINEL always takes precedence. |
| `devices` (`DevicesScreen.qml`) | Fleet online status, room assignments, handoff targets | **ASTRA → RELAY** & **Applications → Terminals** | **2 touches** | Consolidated with RELAY presence & room cards. |
| `settings` (`SettingsScreen.qml`, `Ai/Core/Display/VoicePreferences.qml`) | 8 categorized settings (Appearance, Voice/ECHO, Audio, Clock, RELAY, CORTEX, SENTINEL, System) | **Applications → Settings** | **2 touches** | Clean 2-pane categorized layout; zero placeholder switches. |
| `adult` (`AdultBrowserScreen.qml`) | Profile-gated adult browser (hidden unless device-authorized in NEXUS) | **Applications → Adult** (profile-gated only) | **2 touches** | Completely absent from navigation, launcher, and search on Family/Child profiles. |
| `ConsoleHeader.qml` (Audio/BT switcher, Global Search) | Quick audio/Bluetooth output switcher, global search | **Top Status Strip** (always accessible) | **1 touch** | Persistent 1-touch audio output & search triggers without cluttering main canvas. |

---

## 2. Information Architecture & Fixed Non-Scrolling Navigation

### 2.1 Five Fixed Bottom Destinations (Non-Scrolling)

The current 10–11 item vertical left rail has become cramped and forces hunting across peers. HORIZON replaces it with a **fixed, non-scrolling 5-destination bottom dock** (`76 dp` height, `56 dp` minimum touch targets, always labeled, never reordered), with **ASTRA centered** as the system's gravitational core:

| Position | Destination | Icon + Label | Second-Level Capabilities |
| :---: | :--- | :--- | :--- |
| **1** | **Home** | `Home` | Adaptive room controls, featured SENTINEL camera, compact Clock/briefing, quick actions, favorites |
| **2** | **Environment** | `Environment` | Rooms & Lights, Climate (garage/future), Devices/Plugs/Locks, Cameras & SENTINEL Wall, future SPECTRA scenes |
| **3 (Center)** | **ASTRA** | **Animated Presence Orb + `ASTRA`** | Conversation (ECHO), CORTEX Plans & Routines, RELAY Intercom & Handoffs, Knowledge/Memory |
| **4** | **Entertainment** | `Entertainment` | Continue Watching / Now Playing, Plex Cinema & TV (with Shuffle), Native YouTube, Music Assistant & Loveline |
| **5** | **Applications** | `Applications` | Complete native app library: **Clock Studio**, **Agenda**, **Recipes**, **Observatory**, **Downloads**, **Terminals**, **Settings**, **Updates**, *(profile-gated Adult)* |

> [!TIP]
> **Why Bottom Dock over Left Rail on 10" 16:10 Wall Displays:** On a wall-mounted `1920×1200` screen, a fixed bottom dock gives full-width horizontal breathing room to asymmetric 2-column cinematic canvases (camera + controls, player + queue, ASTRA + CORTEX plan) while keeping thumb/finger reach natural at standing or seated height. Every primary destination is **1 touch**, and every frequent household control is **≤ 2 touches**.

### 2.2 Persistent Active Activity Layer (Top-Right Strip)

A lightweight, translucent top bar (`48 dp` height) remains consistent across all non-Ambient screens so active household state is never lost when navigating:
- **Left:** Terminal & Room Identity (`ATLAS · UPSTAIRS`), crisp local time & date (1 touch opens **Clock Studio**), and Profile Pill (`Family` / `Adult`).
- **Right (Persistent Activity Pills — 1 touch to jump/control):**
  - **Active Timers:** Live countdown pill (e.g., `Pasta 04:18` in Champagne `#DFB981`) — 1 touch opens Clock Studio Timers.
  - **Now Playing:** Compact track/show pill with play/pause — 1 touch opens Entertainment / UnifiedPlayer.
  - **Active CORTEX Plan:** Step progress pill (e.g., `Movie Night · Review`) — 1 touch opens CORTEX drawer.
  - **SENTINEL Status:** Always-visible status dot (`SENTINEL Armed` in Glacier `#80DEF4`, or Critical Red + text/icon if degraded/disconnected).
  - **Quick Utilities:** Audio Output / Bluetooth selector pill + Global Search (`⌘` / magnifier) + **1-touch RELAY Intercom** shortcut.

### 2.3 Adaptive Home (Predictable Anchors + Contextual Shift)

Home adapts to **time of day, room assignment, and active household events** *without ever moving stable anchor controls*:
- **Stable Anchors (never move):** Featured SENTINEL camera preview (left 60% upper), current room's primary light dimmer ribbon (left 60% lower), ASTRA presence & quick-action strip (right 40% upper).
- **Contextual Slot (right 40% lower — adapts automatically):**
  - *Morning (06:00–10:30):* Agenda & Central Primary School status + weather briefing.
  - *Active Cooking / Timer:* Active timer countdown + active saved recipe checklist link.
  - *Evening / Media Active:* Now Playing / Continue Watching resume card + quick Evening/Night lighting scenes.
  - *Idle (after configured inactivity timeout):* Smooth transition to **Ambient Art Clock** (full-screen, zero chrome).

### 2.4 Child-Friendly & Multi-Profile Operation

- **Family / Child Profile (Default):**
  - Large icon-led touch targets (`≥ 56–72 dp`), plain functional labels, zero destructive controls exposed on Home.
  - **Adult** route, adult conversation history, adult humor/profanity, and destructive Downloads/Settings controls are completely hidden (not just greyed out).
  - Child-safe RELAY intercom: kids can see who is calling and press the massive labeled **`HOLD TO TALK`** button without navigating menus.
- **Adult Profile (Explicitly NEXUS-Authorized per Terminal):** Unlocks adult personality, profile-scoped history/routines, and gated Applications without leaking content to family terminals via RELAY.

---

## 3. Visual Design System, Configurable Themes & ASTRA Identity

### 3.1 Core HORIZON Palette (WCAG 2.2 AA Contrast-Verified)

| Token | Hex | Role | Contrast vs. Obsidian `#080D14` | Contrast vs. Midnight `#121F30` |
| :--- | :--- | :--- | :---: | :---: |
| `bg.obsidian` | `#080D14` | Deep atmospheric canvas | — | — |
| `surface.midnight` | `#121F30` | Layered translucent primary surface (`rgba(18,31,48,0.82)`) | — | — |
| `surface.elevated` | `#1A2B42` | Interactive cards, pills, active drawers | — | — |
| `text.primary` | `#F1F6FA` | Primary headings, numerals, labels | **17.4 : 1 (AAA)** | **14.2 : 1 (AAA)** |
| `text.titanium` | `#B5C5D2` | Secondary labels, metadata, timestamps | **10.8 : 1 (AAA)** | **8.8 : 1 (AAA)** |
| `accent.glacier` | `#80DEF4` | Primary interactive focus, active nav, live audio | **12.5 : 1 (AAA)** | **10.2 : 1 (AAA)** |
| `accent.champagne` | `#DFB981` | Warm active state, timers, lights, TALK halo | **10.6 : 1 (AAA)** | **8.7 : 1 (AAA)** |
| `accent.violet` | `#A899ED` | ASTRA reasoning, CORTEX intelligence, presence | **7.7 : 1 (AAA)** | **6.3 : 1 (AA+)** |
| `status.critical` | `#F87171` | Critical alerts / SENTINEL fault *(always paired with icon + text)* | **6.6 : 1 (AA+)** | **5.4 : 1 (AA)** |
| `border.hairline` | `rgba(181,197,210,0.14)` | Sparse 1 px structural edge illumination | — | — |

*Text on Glacier/Champagne filled primary buttons uses `#080D14` (Obsidian dark ink) for > 10:1 AAA button readability.*

### 3.2 Typography & Surface Philosophy
- **Typeface Pairing:** Geometric technical sans (`Rajdhani` / `Inter` / bundled Qt font with **tabular numerals `font.features: {"tnum": 1}`** for all clocks, timers, stopwatches, and telemetry so digits never jitter).
- **Distance Legibility (6–8 feet):** Clock/Timer primary numerals `72–140 px`; Screen titles `28–32 px`; Control labels `18–20 px`; Secondary metadata `15–16 px` (never below `14 px`).
- **Non-Rectangular Layered Surfaces:** Eliminate nested boxy dashboard grids. Use continuous full-bleed dark canvases, radial ambient illumination tied to active state, generous negative space, `16–24 dp` rounded corners on floating focal surfaces, and `1 px` top-edge specular hairlines.
- **Fire HD 10 (Android 9 / MT8183) Performance Rules:**
  - Use **static pre-baked radial gradients and translucent alpha fills** instead of real-time `FastBlur` / `MultiEffect` backdrop shaders on Android 9.
  - Cap animated layer count to 1–2 GPU-composited `Opacity`/`Scale`/`Rotation` transforms (`60 fps` on SM-X230, locked `30–60 fps` on Fire HD 10, zero animation when `reducedMotion` is enabled).

### 3.3 Configurable Themes (User-Selectable in Settings → Appearance)
1. **Horizon Obsidian (Default):** `#080D14` + Glacier `#80DEF4` + Champagne `#DFB981` + Neural Violet `#A899ED`.
2. **Starship Amber (Legacy Lineage):** Deep Graphite `#0B0E12` + Lit Amber `#F5A623` + Cyan Telemetry `#5CE1E6` (honors the original Nov 19 reference lineage).
3. **Midnight Minimal (Bedside / Low-Glare):** True OLED-style `#04070B` with muted `#94A3B8` text and warm dimmed Champagne accents for bedrooms.
4. **High-Contrast Daylight (WCAG AAA):** Pure `#000000` canvas, `#FFFFFF` primary text, crisp `2 px` high-visibility focus rings for bright sunlit rooms or visual accessibility.

### 3.4 ASTRA's Animated Visual Identity (6 Operational States)

ASTRA is represented by a **concentric harmonic light-ring / geometric orb** (rendered via lightweight Qt Quick `Canvas`/vector arcs — zero heavy video loops) centered in the bottom dock and expanded on the **ASTRA** destination:

| State | Visual Motion & Illumination | Accessible Status Label |
| :--- | :--- | :--- |
| **`idle`** | Slow, calm 6-second breathing halo (`Glacier` + subtle `Violet` core) | `ASTRA · Ready` |
| **`listening`** | Crisp inward-contracting `Glacier #80DEF4` rings tracking live mic amplitude | `Listening…` |
| **`reasoning`** | Smooth counter-rotating orbital arcs in `Neural Violet #A899ED` | `Thinking…` |
| **`speaking`** | Fluid harmonic wave rings pulsing to Bella's audio envelope (`Glacier` → `Violet`) | `Speaking` |
| **`executing`** | Focused `Champagne #DFB981` precision sweep arc indicating verified action in flight | `Running Action…` |
| **`alert`** | High-contrast `Critical Red #F87171` pulse with explicit icon + banner (SENTINEL / fault) | `Alert · [Reason]` |

---

## 4. Priority Complete Visual Redesigns

### 4.1 Clock Studio (Precision Instrument — Replaces Boxy `ClockScreen.qml`)

Separates interactive time utilities (**Clock Studio**) from the automatic idle display (**Ambient Art Clock**):
- **Segmented Top Mode Bar (1 touch):** `Clock` · `Timers` · `Alarms` · `Stopwatch`
- **Clock Mode:** Edge-to-edge precision digital/chronograph instrument with large tabular time (`120 px`), full date, 12/24-hour toggle, household timezone (`America/Chicago`), and clear OS background-delivery readiness pill (`Exact Alarms Ready` / `Notifications Blocked — Fix`).
- **Timers Mode (Shared RELAY State):**
  - Left 55%: Large circular luminous countdown instruments (`Champagne` / `Glacier` arcs) with massive tabular numerals, shared-terminal badge (`ATLAS & SOVEREIGN`), and `56 dp` tactile controls (`Pause/Resume`, `+1 min`, `Cancel/Dismiss`).
  - Right 45%: Quick Timer Creator with 1-touch circular presets (`1m`, `5m`, `10m`, `15m`, `25m`, `45m`), clean drum/keypad duration entry, optional name, and primary `Start Timer` button.
- **Alarms Mode (Terminal-Owned):**
  - Clean horizontal alarm strips with huge time readout, recurrence day pills (`M T W T F S S`), next-alarm countdown, large toggle switch, snooze interval (`9 min` default), and Android 9/16 exact-alarm limitation notice. Never overwrites media volume.
- **Stopwatch Mode:**
  - Centered high-precision chronometer (`00:00.00` tabular) with giant `Start / Pause`, `Lap`, and `Reset` circular instrument buttons + scrolling lap delta list (persisted across navigation/restarts).

### 4.2 RELAY Instant-Receive Intercom & Handoffs (Complete Redesign)

> [!CAUTION]
> **Authoritative Intercom Privacy & Behavior Contract:**
> - **Immediate Incoming Audio (No Acceptance Gate):** When an authorized household terminal (permitted in NEXUS RELAY settings, outside quiet hours, and not preempted by SENTINEL) initiates an intercom transmission, the receiving terminal **immediately plays the incoming audio** at its current user-selected media volume and surfaces the full-focus **RELAY Intercom Overlay**.
> - **Never Remotely Activate Receiving Microphone:** The receiving terminal's microphone stays **hard-OFF** (`MIC OFF — HOLD TALK TO REPLY`) until a person physically presses and holds the **massive labeled `HOLD TO TALK` button**. Releasing the button immediately releases the microphone and returns to listen-only mode.
> - **Half-Duplex Floor & Safety:** Only one participant transmits at a time (bounded 3-second inactive floor lease, RAM-only audio never recorded or sent to AI). **SENTINEL immediately preempts and ends any intercom session.**

- **Intercom Active Surface:**
  - **Top Privacy Bar:** Clear sender badge (`INCOMING FROM SOVEREIGN · DOWNSTAIRS`), explicit high-contrast privacy pill (`YOUR MIC IS OFF — HOLD TALK TO REPLY` with slashed mic icon), and 1-touch `End Call` button.
  - **Left 55%:** Real-time `Glacier #80DEF4` acoustic waveform of incoming speech + preserved volume readout (`Volume preserved · 72%`) + room target chips (`Sovereign`, `All Rooms`, future `RESONANCE` zones).
  - **Right 45%:** **Massive `HOLD TO TALK` Button** (`≥ 220×220 dp` circular/pill focal control) with `Champagne #DFB981` halo while ready, switching to solid high-contrast `TRANSMITTING · RELEASE TO LISTEN` while physically held.
- **Handoffs (Conversation, Display, Playback, Announcements):**
  - Separated cleanly into a secondary `Handoffs & Announcements` tab inside **ASTRA → RELAY** so intercom stays 1-touch and uncluttered. Conversation/display/playback handoffs retain explicit recipient acceptance and adult-to-family isolation.

### 4.3 Ambient Art Clock (Living Gallery Idle Display)

After user-selected inactivity (unless blocked by voice, active media, SENTINEL, or intercom), HORIZON fades smoothly into **Ambient Art Clock**:
- **Zero Generic App Chrome:** Edge-to-edge artwork with no navigation bar or buttons. Single tap anywhere exits cleanly to the previous screen (or **Home**).
- **Terminal-Rendered Real Digits:** The terminal **always** renders real crisp tabular numerals (`10:42`, date, optional compact weather/SENTINEL dot) over a predefined blank **safe-zone template** (e.g., upper-left, lower-left, or centered calm negative space). Generated images never draw clock digits.
- **Configurable Themes (Independent Per Terminal):**
  1. `Atomic Age` (mid-century pulp sci-fi space/architecture)
  2. `Deep Space` (Webb/nebula/orbital horizon)
  3. `Chronograph` (minimalist horological dial aesthetic)
  4. `Cyberpunk` (muted atmospheric rain/neon reflections)
  5. `Portal` (clean architectural vista window)
  6. `Minimal` (pure Obsidian typography, zero generated art)
  7. `Custom` (NEXUS-managed custom prompt + safe-zone)
- **NEXUS-Managed Generation Pipeline (Proposed Architecture):**
  - NEXUS stores per-terminal theme, safe-zone template, refresh interval (e.g., every 4–6 hours), nighttime dimming schedule, favorite retention, and permitted image provider.
  - **Hardware Contention Guard:** On `ASTRA-2` (GTX 1060 6 GB), local image generation **must never** run concurrently with voice inference or evict resident `Qwen3 4B` without explicit benchmarking; default to scheduled off-peak generation or an explicitly approved external provider with vaulted credentials, zero private household context in prompts, and strict cost/storage caps.
  - **Offline / Failure Fallback:** Terminal caches the last verified good artwork locally and falls back to `Minimal` local clock if generation or Core is unavailable.

### 4.4 Organized Settings (8 Clean Categories, Zero Placeholders)

Two-pane layout (fixed left category list + clean right detail canvas), synced with NEXUS where supported:
1. **Appearance:** Theme selector (`Horizon Obsidian`, `Starship Amber`, `Midnight Minimal`, `High-Contrast`), Ambient Art Clock mode/theme/inactivity timeout, brightness/night schedule, large text, reduced motion.
2. **Voice / ECHO:** Hands-free wake toggle, conversation follow-up timeout, barge-in (AEC-gated), history persistence (`memory_enabled` — equal for Family & Adult), local/cloud routing display.
3. **Audio:** Output device / Bluetooth selector, media playback preferences (quality, auto-next, subtitles, pause on alert). *(No SENTINEL volume override controls.)*
4. **Clock:** 12/24-hour format, alerts enabled, snooze duration (`1–30 min`), Android exact-alarm & notification permission status/button.
5. **RELAY:** Room identity, quiet hours display (`22:00–07:00` default), instant-receive intercom status, NEXUS-managed permission summary.
6. **CORTEX:** Plan review preferences, saved routines list, NEXUS permission summary.
7. **SENTINEL:** Featured camera selector, armed cameras list, `autoOpenOnSound`, `wakeClockOnSound`, fixed preserve-volume contract notice.
8. **System:** Core connection & latency, terminal UUID/build/hardware info, OTA update check (no silent uninstall), battery & thermal telemetry.

### 4.5 Future SPECTRA & RESONANCE Integration Hooks

Designed into the IA from day one so future hardware requires **zero navigation restructuring**:
- **RESONANCE (Distributed Room Audio & Microphones):**
  - **Top Audio Output Pill & Environment → Audio Zones:** Seamless switching between local tablet audio, Music Assistant room zones, and synchronized whole-house groups (with opt-in music ducking separate from SENTINEL's preserve-volume rule).
  - **Room Microphone Indicators:** Clear per-room mic pickup & physical-mute status badges on **Environment** and **ASTRA** when dedicated far-field AEC room endpoints come online.
  - **RELAY Intercom Expansion:** Room selector naturally extends from `ATLAS / SOVEREIGN` to any RESONANCE audio zone.
- **SPECTRA (Dynamic Ambient Lighting & Visual Mood Sync):**
  - **Environment → Scenes & SPECTRA:** Unified ambient mood presets that coordinate Home Assistant / Govee room lighting palettes with HORIZON's Ambient Art Clock theme and Entertainment cinema dimming (preserving user control and SENTINEL priority).

---

## 5. Complete Interaction Flows

### 5.1 RELAY Instant-Receive Intercom Flow (Privacy-Preserving)

```mermaid
sequenceDiagram
    participant Sender as Sending Terminal (SOVEREIGN)
    participant Core as ASTRA-CORE (RELAY Policy)
    participant Recv as Receiving Terminal (ATLAS)

    Sender->>Core: Hold TALK -> Request intercom floor (target: ATLAS)
    Core->>Core: Verify permission, quiet hours & SENTINEL not active
    alt Blocked (Quiet hours / SENTINEL / Unauthorized)
        Core-->>Sender: Reject with explicit reason (no audio sent)
    else Authorized
        Core->>Recv: Push instant-receive audio stream (RAM-only)
        Note over Recv: Incoming audio plays IMMEDIATELY<br/>at current user media volume.<br/>Receiving MIC stays HARD-OFF.
        Recv->>Recv: Open RELAY Intercom Overlay<br/>Show "MIC OFF — HOLD TALK TO REPLY" + Massive HOLD TO TALK
        Sender->>Core: Release TALK -> Release floor
        opt User on ATLAS chooses to reply
            Recv->>Core: User physically holds massive HOLD TO TALK button
            Core->>Sender: Stream reply audio (RAM-only)
            Recv->>Core: User releases HOLD TO TALK -> Mic immediately OFF
        end
        Note over Core,Recv: Any SENTINEL alert immediately preempts & ends intercom
    end
```

### 5.2 Screen Priority & Adaptive State Machine

```mermaid
stateDiagram-v2
    [*] --> AdaptiveHome
    AdaptiveHome --> AmbientArtClock : Inactivity timeout (unblocked)
    AmbientArtClock --> AdaptiveHome : Tap anywhere / Voice wake

    AdaptiveHome --> ActiveDestination : 1-touch bottom dock (Environment / ASTRA / Entertainment / Applications)
    ActiveDestination --> AdaptiveHome : 1-touch Home

    AdaptiveHome --> RelayIntercomOverlay : Authorized incoming intercom audio (Immediate playback, Mic OFF)
    AmbientArtClock --> RelayIntercomOverlay : Authorized incoming intercom audio
    ActiveDestination --> RelayIntercomOverlay : Authorized incoming intercom audio
    RelayIntercomOverlay --> AdaptiveHome : End Call / Timeout

    AdaptiveHome --> SentinelFullscreen : P0 SENTINEL Sound/Motion Alert
    AmbientArtClock --> SentinelFullscreen : P0 SENTINEL Sound/Motion Alert
    ActiveDestination --> SentinelFullscreen : P0 SENTINEL Sound/Motion Alert
    RelayIntercomOverlay --> SentinelFullscreen : P0 SENTINEL Preempts Intercom
    SentinelFullscreen --> AdaptiveHome : Tap to dismiss (Keep Armed, Volume Preserved)
```

---

## 6. High-Fidelity Screen Mockups (Landscape Wall Terminal)

*Note: Mockups are rendered in 16:9 widescreen (closest supported preview ratio to 16:10 `1920×1200`) to illustrate visual hierarchy, surface layering, typography, color contrast, and touch-target proportions. Actual Qt/QML implementation will use native responsive `1920×1200` layouts.*

````carousel
![HORIZON Adaptive Home — Featured SENTINEL camera, room lighting dimmer ribbon, ASTRA presence orb with functional prompt chips, morning briefing, persistent activity strip, and 5-destination fixed bottom dock](/Users/sheavanlaningham/.gemini/antigravity/brain/466d3955-59df-4174-a903-9261d4b15c83/horizon_mockup_home_v2_1796920941919.jpg)
<!-- slide -->
![HORIZON Clock Studio — Precision horological countdown instruments (shared Pasta & Laundry timers), quick-create preset panel, and 4-mode top switcher (Clock, Timers, Alarms, Stopwatch)](/Users/sheavanlaningham/.gemini/antigravity/brain/466d3955-59df-4174-a903-9261d4b15c83/horizon_mockup_clock_studio_1796920918731.jpg)
<!-- slide -->
![HORIZON RELAY Instant-Receive Intercom — Immediate incoming audio waveform with preserved volume, explicit "YOUR MIC IS OFF — HOLD TALK TO REPLY" privacy pill, and massive Champagne-haloed HOLD TO TALK button](/Users/sheavanlaningham/.gemini/antigravity/brain/466d3955-59df-4174-a903-9261d4b15c83/horizon_mockup_relay_intercom_1796921018460.jpg)
<!-- slide -->
![HORIZON ASTRA Intelligence & CORTEX — Animated concentric ASTRA presence orb in Speaking state, borderless conversation stream, and translucent CORTEX Movie Night plan review surface](/Users/sheavanlaningham/.gemini/antigravity/brain/466d3955-59df-4174-a903-9261d4b15c83/horizon_mockup_astra_cortex_1796920920404.jpg)
<!-- slide -->
![HORIZON Ambient Art Clock (Atomic Age Theme) — Full-screen edge-to-edge living art with zero app chrome and crisp terminal-rendered real digits in the dedicated upper-left safe-zone](/Users/sheavanlaningham/.gemini/antigravity/brain/466d3955-59df-4174-a903-9261d4b15c83/horizon_mockup_ambient_clock_1796920911030.jpg)
````

---

## 7. Phased Implementation Plan (Awaiting Design Approval)

1. **Phase 2 (Current — Design Sign-Off):** Review this specification, IA, visual tokens, RELAY instant-receive contract, and mockups. Confirm any adjustments before writing QML.
2. **Phase 3A — HORIZON Design System & Shell:** Implement `theme/HorizonTheme.qml`, 5-destination fixed bottom dock, Persistent Activity Strip, 6-state ASTRA Presence Orb, and Android 9 performance profiling on Fire HD 10.
3. **Phase 3B — Priority Redesigns:** Implement **Clock Studio**, **RELAY Instant-Receive Intercom** (including Core policy update for immediate authorized playback while keeping receiving mic hard-off), and **Organized Settings**.
4. **Phase 3C — Core Experiences & Ambient:** Migrate **Adaptive Home**, **Environment**, **ASTRA/CORTEX**, **Entertainment**, **Applications**, and **Ambient Art Clock** (with NEXUS generation scheduler after GPU contention benchmarking).
5. **Staged OTA Rollout:** Full WCAG 2.2 AA contrast audit, SENTINEL preemption & preserve-volume regression checks, and staged OTA to ATLAS then SOVEREIGN.
