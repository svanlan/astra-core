/* PROJECT HORIZON — 2051 Mobile UI Module for ASTRA MOBILE (iPhone 16 Pro & Apple Room Terminals)
 * Strict CSP compliant (no inline scripts/styles). Shares live CORE/FILES APIs with app.js.
 */

const STORAGE_HZ_PREFS = "astra_mobile_horizon_prefs_v1";
const STORAGE_HZ_TIMERS = "astra_mobile_horizon_timers_v1";
const STORAGE_HZ_ALARMS = "astra_mobile_horizon_alarms_v1";

export const HORIZON_THEMES = [
  { key: "obsidian", label: "Horizon Obsidian", sub: "Cyan & Champagne", meta: "#040810" },
  { key: "amber", label: "Starship Amber", sub: "Warm Copper & Gold", meta: "#140A04" },
  { key: "midnight", label: "Midnight Minimal", sub: "Deep Violet", meta: "#070412" },
  { key: "daylight", label: "High-Contrast Daylight", sub: "Crisp Light Mode", meta: "#F1F5FA" },
  { key: "emerald", label: "Matrix Phosphor", sub: "Bio-Luminescent Jade", meta: "#020C07" },
  { key: "crimson", label: "Red Alert", sub: "Tactical Crimson", meta: "#120407" },
  { key: "synthwave", label: "Outrun 1984", sub: "Magenta & Cyan", meta: "#0D041C" },
  { key: "nordic", label: "Arctic Frost", sub: "Glacial Mint & Ice", meta: "#131E2B" },
];

export const AMBIENT_ARTWORKS = [
  { key: "atomic", label: "Atomic Age", src: "/ambient/atomic.jpg" },
  { key: "deepspace", label: "Deep Space", src: "/ambient/deepspace.jpg" },
  { key: "chronograph", label: "Chronograph", src: "/ambient/chronograph.jpg" },
  { key: "heliopause", label: "Heliopause", src: "/ambient/heliopause.jpg" },
  { key: "minimal", label: "Minimal", src: "/ambient/minimal.jpg" },
];

export const HOME_LAYOUTS = [
  { key: "guardian", label: "Guardian", desc: "Live camera + ASTRA + rooms" },
  { key: "intelligence", label: "Intelligence", desc: "ASTRA orb + clock + briefings" },
  { key: "entertainment", label: "Environment", desc: "Rooms & lights + media + timers" },
];

const DEFAULT_PREFS = {
  deviceName: "VANGUARD",
  roomLabel: "Mobile Terminal",
  profile: "Family",
  theme: "obsidian",
  homeLayout: "guardian",
  clock24h: false,
  reducedMotion: false,
  ambientEnabled: false,
  ambientTimeoutMin: 5,
  ambientArt: "atomic",
  ambientShowSeconds: false,
  ambientShowDate: true,
  ambientNightDim: false,
};

function loadJson(key, fallback) {
  try {
    const raw = localStorage.getItem(key);
    if (!raw) return fallback;
    const parsed = JSON.parse(raw);
    return parsed && typeof parsed === "object" ? parsed : fallback;
  } catch (_) {
    return fallback;
  }
}

export const hzState = {
  prefs: { ...DEFAULT_PREFS, ...loadJson(STORAGE_HZ_PREFS, {}) },
  envTab: "lights",       // "lights" | "cameras"
  entTab: "cinema",       // "cinema" | "music" | "observatory" | "downloads"
  clockTab: "clock",      // "clock" | "timers" | "alarms" | "stopwatch"
  timers: Array.isArray(loadJson(STORAGE_HZ_TIMERS, [])) ? loadJson(STORAGE_HZ_TIMERS, []) : [],
  alarms: Array.isArray(loadJson(STORAGE_HZ_ALARMS, [])) ? loadJson(STORAGE_HZ_ALARMS, []) : [
    { id: "alm_default_1", label: "Morning Wake", hour: 6, minute: 45, days: [1, 2, 3, 4, 5], enabled: true },
  ],
  newTimer: { h: 0, m: 10, s: 0, label: "" },
  newAlarm: { h: 7, m: 0, label: "Morning", days: [1, 2, 3, 4, 5] },
  stopwatch: { running: false, elapsedMs: 0, startedAt: 0, laps: [] },
  relayTarget: "ATLAS",
  relayTransmitting: false,
  ambientOpen: false,
  lastInteraction: Date.now(),
  clockTickId: null,
};

export function saveHzPrefs() {
  try { localStorage.setItem(STORAGE_HZ_PREFS, JSON.stringify(hzState.prefs)); } catch (_) {}
  applyHzTheme();
}

function saveTimers() {
  try { localStorage.setItem(STORAGE_HZ_TIMERS, JSON.stringify(hzState.timers)); } catch (_) {}
}

function saveAlarms() {
  try { localStorage.setItem(STORAGE_HZ_ALARMS, JSON.stringify(hzState.alarms)); } catch (_) {}
}

export function applyHzTheme() {
  const themeKey = hzState.prefs.theme || "obsidian";
  document.body.dataset.theme = themeKey;
  document.body.classList.toggle("reduced-motion", Boolean(hzState.prefs.reducedMotion));
  const themeObj = HORIZON_THEMES.find(t => t.key === themeKey) || HORIZON_THEMES[0];
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) meta.setAttribute("content", themeObj.meta);
  const pill = document.getElementById("device-name-pill");
  if (pill) pill.textContent = (hzState.prefs.deviceName || "VANGUARD").trim().toUpperCase();
}

export function formatHzTime(date = new Date(), { showSeconds = false } = {}) {
  const h24 = date.getHours();
  const m = String(date.getMinutes()).padStart(2, "0");
  const s = String(date.getSeconds()).padStart(2, "0");
  if (hzState.prefs.clock24h) {
    return showSeconds ? `${String(h24).padStart(2, "0")}:${m}:${s}` : `${String(h24).padStart(2, "0")}:${m}`;
  }
  const ap = h24 >= 12 ? "PM" : "AM";
  const h12 = h24 % 12 === 0 ? 12 : h24 % 12;
  return showSeconds ? `${h12}:${m}:${s} ${ap}` : `${h12}:${m} ${ap}`;
}

export function formatHzDate(date = new Date()) {
  try {
    return date.toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric" });
  } catch (_) {
    return date.toDateString();
  }
}

function formatDuration(sec) {
  const s = Math.max(0, Math.ceil(sec));
  const hh = Math.floor(s / 3600);
  const mm = Math.floor((s % 3600) / 60);
  const ss = s % 60;
  if (hh > 0) return `${String(hh).padStart(2, "0")}:${String(mm).padStart(2, "0")}:${String(ss).padStart(2, "0")}`;
  return `${String(mm).padStart(2, "0")}:${String(ss).padStart(2, "0")}`;
}

function formatStopwatch(ms) {
  const totalSec = Math.floor(ms / 1000);
  const mm = String(Math.floor(totalSec / 60)).padStart(2, "0");
  const ss = String(totalSec % 60).padStart(2, "0");
  const cs = String(Math.floor((ms % 1000) / 10)).padStart(2, "0");
  return `${mm}:${ss}.${cs}`;
}

function timerRemainingSec(t) {
  if (!t.running) return Math.max(0, t.remainingSec);
  return Math.max(0, (t.endsAt - Date.now()) / 1000);
}

/* ---------- Vector SVG Helpers (CSP-safe) ---------- */
function svgEl(tag, attrs = {}, children = []) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v !== null && v !== undefined) node.setAttribute(k, String(v));
  }
  for (const child of children) if (child) node.appendChild(child);
  return node;
}

export function createPhotonicBulbSvg(lit, size = 26) {
  const kids = [
    svgEl("path", {
      d: "M12 3a6 6 0 0 0-3.5 10.87c.57.42.9 1.07.9 1.78V17h5.2v-1.35c0-.71.33-1.36.9-1.78A6 6 0 0 0 12 3z",
      fill: lit ? "currentColor" : "none",
      "fill-opacity": lit ? "0.28" : "0",
      stroke: "currentColor",
      "stroke-width": "1.8",
      "stroke-linecap": "round",
      "stroke-linejoin": "round",
    }),
    svgEl("path", { d: "M9.5 20h5M10 17h4", stroke: "currentColor", "stroke-width": "1.8", "stroke-linecap": "round" }),
  ];
  if (lit) {
    kids.push(
      svgEl("path", { d: "M12 1v1M4.2 4.2l.8.8M19.8 4.2l-.8.8M2 10h1.4M20.6 10H22", stroke: "currentColor", "stroke-width": "1.6", "stroke-linecap": "round" })
    );
  }
  return svgEl("svg", { viewBox: "0 0 24 24", width: size, height: size, fill: "none", "aria-hidden": "true" }, kids);
}

function createReactorSvg(avgPct) {
  const segments = 36;
  const litSegs = Math.round((avgPct / 100) * segments);
  const cx = 88, cy = 88, r1 = 62, r2 = 76;
  const children = [
    svgEl("circle", { cx, cy, r: 82, fill: "none", stroke: "currentColor", "stroke-opacity": "0.18", "stroke-width": "1.2" }),
    svgEl("circle", { cx, cy, r: 82, fill: "none", stroke: "var(--hz-glacier)", "stroke-width": "2", "stroke-dasharray": "18 498", class: "hz-reactor-orbit" }),
  ];
  for (let i = 0; i < segments; i++) {
    const angle = (-90 + i * (360 / segments)) * (Math.PI / 180);
    const x1 = cx + Math.cos(angle) * r1;
    const y1 = cy + Math.sin(angle) * r1;
    const x2 = cx + Math.cos(angle) * r2;
    const y2 = cy + Math.sin(angle) * r2;
    const active = i < litSegs;
    const col = !active ? "rgba(255,255,255,0.12)" : (i % 3 === 0 ? "var(--hz-glacier)" : "var(--hz-champagne)");
    children.push(svgEl("line", {
      x1: x1.toFixed(1), y1: y1.toFixed(1), x2: x2.toFixed(1), y2: y2.toFixed(1),
      stroke: col, "stroke-width": active ? "3.2" : "2", "stroke-linecap": "round",
    }));
  }
  return svgEl("svg", { viewBox: "0 0 176 176", class: "hz-reactor-svg", "aria-hidden": "true" }, children);
}

/* ---------- Ambient Art Clock Overlay ---------- */
export function openAmbientOverlay() {
  hzState.ambientOpen = true;
  const overlay = document.getElementById("ambient-overlay");
  if (!overlay) return;
  const art = AMBIENT_ARTWORKS.find(a => a.key === hzState.prefs.ambientArt) || AMBIENT_ARTWORKS[0];
  overlay.className = "ambient-overlay" + (hzState.prefs.ambientNightDim ? " night-dim" : "");
  overlay.hidden = false;
  const now = new Date();
  const img = document.createElement("img");
  img.className = "ambient-bg-img";
  img.src = art.src;
  img.alt = art.label;

  const scrim = document.createElement("div");
  scrim.className = "ambient-scrim";

  const timeEl = document.createElement("div");
  timeEl.id = "hz-ambient-time";
  timeEl.className = "ambient-time";
  timeEl.textContent = formatHzTime(now, { showSeconds: hzState.prefs.ambientShowSeconds });

  const dateEl = document.createElement("div");
  dateEl.id = "hz-ambient-date";
  dateEl.className = "ambient-date";
  dateEl.textContent = hzState.prefs.ambientShowDate ? formatHzDate(now) : "";

  const content = document.createElement("div");
  content.className = "ambient-content";
  content.append(timeEl, dateEl);

  const hint = document.createElement("div");
  hint.className = "ambient-hint";
  hint.textContent = `${hzState.prefs.deviceName || "VANGUARD"} · TAP ANYWHERE TO WAKE`;

  overlay.replaceChildren(img, scrim, content, hint);
  overlay.onclick = closeAmbientOverlay;
}

export function closeAmbientOverlay() {
  hzState.ambientOpen = false;
  hzState.lastInteraction = Date.now();
  const overlay = document.getElementById("ambient-overlay");
  if (overlay) {
    overlay.hidden = true;
    overlay.replaceChildren();
  }
}

/* ---------- Live 1s Clock & Timer Ticker (Zero Screen Flash) ---------- */
export function startHorizonClockEngine() {
  if (hzState.clockTickId) return;
  const markActive = () => { hzState.lastInteraction = Date.now(); };
  window.addEventListener("pointerdown", markActive, { passive: true });
  window.addEventListener("keydown", markActive, { passive: true });

  hzState.clockTickId = setInterval(() => {
    const now = new Date();
    const shortTime = formatHzTime(now, { showSeconds: false });
    const fullTime = formatHzTime(now, { showSeconds: true });
    const dateStr = formatHzDate(now);

    const hdr = document.getElementById("header-clock-text");
    if (hdr) hdr.textContent = shortTime;

    const homeTime = document.getElementById("hz-home-time");
    if (homeTime) homeTime.textContent = shortTime;

    const homeDate = document.getElementById("hz-home-date");
    if (homeDate) homeDate.textContent = dateStr;

    const bigClock = document.getElementById("hz-clock-big");
    if (bigClock) bigClock.textContent = shortTime;

    const secClock = document.getElementById("hz-clock-sec");
    if (secClock) secClock.textContent = fullTime;

    const ambTime = document.getElementById("hz-ambient-time");
    if (ambTime) ambTime.textContent = formatHzTime(now, { showSeconds: hzState.prefs.ambientShowSeconds });

    const ambDate = document.getElementById("hz-ambient-date");
    if (ambDate && hzState.prefs.ambientShowDate) ambDate.textContent = dateStr;

    // Update running timers in-place
    for (const t of hzState.timers) {
      const rem = timerRemainingSec(t);
      const node = document.getElementById(`hz-timer-rem-${t.id}`);
      if (node) node.textContent = rem <= 0 ? "DONE" : formatDuration(rem);
      if (t.running && rem <= 0) {
        t.running = false;
        t.remainingSec = 0;
        saveTimers();
      }
    }

    const swNode = document.getElementById("hz-stopwatch-val");
    if (swNode) {
      const ms = hzState.stopwatch.running
        ? hzState.stopwatch.elapsedMs + (Date.now() - hzState.stopwatch.startedAt)
        : hzState.stopwatch.elapsedMs;
      swNode.textContent = formatStopwatch(ms);
    }

    // Auto-Ambient inactivity check
    if (hzState.prefs.ambientEnabled && !hzState.ambientOpen) {
      const idleMs = Date.now() - hzState.lastInteraction;
      if (idleMs >= Math.max(1, Number(hzState.prefs.ambientTimeoutMin || 5)) * 60000) {
        openAmbientOverlay();
      }
    }
  }, 500);
}

/* ---------- HORIZON HOME (3 Selectable Layouts) ---------- */
export function renderHorizonHome(ctx) {
  const { el, terminal, buildHomeCameraCard, buildSentinelCard, enterTerminal, setMobileLight } = ctx;
  const now = new Date();
  const layout = hzState.prefs.homeLayout || "guardian";
  const lastReply = [...(terminal.turns || [])].reverse().find(t => t.role === "assistant")?.text
    || "ASTRA Horizon online. Tap to speak or type a command.";

  const heroClock = el("button", {
    type: "button",
    className: "hz-hero-clock",
    "aria-label": "Current time, tap to open Clock Studio",
    onClick: () => enterTerminal("clock"),
  },
    el("div", {},
      el("div", { id: "hz-home-time", className: "hz-hero-time", text: formatHzTime(now) }),
      el("div", { id: "hz-home-date", className: "hz-hero-date", text: formatHzDate(now) })
    ),
    el("div", { className: "hz-crest" },
      el("span", { className: "hz-crest-label", text: "ASTRA HORIZON" }),
      el("span", { className: "hz-crest-sub", text: `${hzState.prefs.deviceName || "VANGUARD"} · ${hzState.prefs.profile}` })
    )
  );

  const astraCard = el("section", { className: "hz-astra-card", "aria-label": "ASTRA Intelligence" },
    el("div", { className: "hz-astra-top" },
      el("div", {
        className: "hz-orb-wrap",
        role: "button",
        tabindex: "0",
        "aria-label": "Open ASTRA Conversation",
        onClick: () => enterTerminal("voice"),
      },
        el("div", { className: "hz-orb-ring-outer" }),
        el("div", { className: "hz-orb-ring-mid" }),
        el("div", { className: "hz-orb-core" })
      ),
      el("div", { className: "hz-astra-meta", onClick: () => enterTerminal("voice") },
        el("div", { className: "hz-astra-title", text: terminal.thinking ? "ASTRA · REASONING" : "ASTRA · INTELLIGENCE READY" }),
        el("p", { className: "hz-astra-copy", text: lastReply })
      ),
      el("div", { className: "hz-eq", "aria-hidden": "true" },
        el("span", { className: "hz-eq-bar" }),
        el("span", { className: "hz-eq-bar" }),
        el("span", { className: "hz-eq-bar" }),
        el("span", { className: "hz-eq-bar" }),
        el("span", { className: "hz-eq-bar" })
      )
    )
  );

  const activeTimers = hzState.timers.filter(t => timerRemainingSec(t) > 0);
  const quickRow = el("div", { className: "hz-quick-grid" },
    el("button", {
      type: "button",
      className: "hz-relay-card",
      "aria-label": "Open RELAY Intercom",
      onClick: () => enterTerminal("relay"),
    },
      el("span", { className: "hz-relay-orb", "aria-hidden": "true", text: "🎙" }),
      el("span", { className: "micro-label", text: "RELAY INTERCOM" })
    ),
    el("button", {
      type: "button",
      className: "hz-mini-tile",
      onClick: () => enterTerminal("clock"),
    },
      el("span", { className: "micro-label", text: activeTimers.length ? "ACTIVE TIMER" : "CLOCK & AMBIENT" }),
      el("strong", {
        className: "hz-chamber-pct",
        text: activeTimers.length ? formatDuration(timerRemainingSec(activeTimers[0])) : "AMBIENT",
      }),
      el("span", {
        className: "muted-copy",
        text: activeTimers.length ? (activeTimers[0].label || "Countdown running") : "Tap for Clock Studio",
      })
    )
  );

  // Room Illumination Quick Strip (real HA rooms)
  const rooms = (terminal.home?.areas || []).filter(r => r.count).slice(0, 4);
  const roomsCard = el("section", { className: "panel-card", "aria-label": "Room Illumination" },
    el("div", { className: "section-header" },
      el("span", { className: "micro-label", text: "ROOM ILLUMINATION" }),
      el("button", { type: "button", className: "hz-chip", text: "All Rooms ›", onClick: () => { hzState.envTab = "lights"; enterTerminal("lighting"); } })
    ),
    rooms.length
      ? el("div", { className: "hz-room-chips" }, ...rooms.map(room => {
          const lit = room.on > 0;
          const pct = lit ? Math.round(room.lights.filter(l => l.state === "on").reduce((s, l) => s + (l.brightness_percent ?? 100), 0) / Math.max(1, room.on)) : 0;
          const chip = el("button", {
            type: "button",
            className: "hz-room-chip" + (lit ? " is-lit" : ""),
            onClick: () => {
              const first = room.lights[0];
              if (first) setMobileLight(first, { power: !lit });
            },
          });
          chip.append(
            createPhotonicBulbSvg(lit, 20),
            el("span", { text: room.name }),
            el("span", { className: "hz-room-chip-pct", text: lit ? `${pct}%` : "OFF" })
          );
          return chip;
        }))
      : el("p", { className: "muted-copy", text: terminal.loading ? "Syncing Home Assistant rooms…" : "Tap Environment to manage rooms & lights." })
  );

  const cameraSlot = el("div", { id: "home-camera-slot" }, buildHomeCameraCard());
  const sentinelSlot = el("div", { id: "home-sentinel-slot" }, buildSentinelCard());

  const children = layout === "intelligence"
    ? [heroClock, astraCard, quickRow, roomsCard, cameraSlot, sentinelSlot]
    : layout === "entertainment"
      ? [heroClock, roomsCard, quickRow, astraCard, cameraSlot, sentinelSlot]
      : [heroClock, cameraSlot, astraCard, quickRow, roomsCard, sentinelSlot];

  return el("div", { className: "terminal-deck home-deck hz-home-stack", "data-screen": "home-deck" }, ...children);
}

/* ---------- 2051 SPATIAL LUMINESCENCE ENVIRONMENT ---------- */
export function renderHorizonEnvironment(ctx) {
  const { el, terminal, state, loadHome, setMobileLight, renderMobileCameras, render } = ctx;
  const subtabs = el("div", { className: "hz-subtabs" },
    el("button", {
      type: "button", className: "hz-subtab", "aria-pressed": String(hzState.envTab === "lights"), text: "ROOMS & LIGHTS",
      onClick: () => { hzState.envTab = "lights"; render(); },
    }),
    el("button", {
      type: "button", className: "hz-subtab", "aria-pressed": String(hzState.envTab === "cameras"), text: "CAMERAS & SENTINEL",
      onClick: () => { hzState.envTab = "cameras"; render(); },
    })
  );

  if (hzState.envTab === "cameras") {
    return el("div", { className: "terminal-deck hz-home-stack" }, subtabs, renderMobileCameras());
  }

  const snapshot = terminal.home;
  const offline = !snapshot || snapshot.stale || !!terminal.error || state.offline;
  const stack = el("div", { className: "terminal-deck hz-home-stack" }, subtabs);

  if (terminal.error || terminal.notice || offline) {
    stack.append(el("p", {
      className: "terminal-feedback",
      role: "status",
      text: [terminal.notice, terminal.error || (snapshot && offline ? "Showing last known lighting state." : !snapshot ? "Syncing Home Assistant…" : "")].filter(Boolean).join(" "),
    }));
  }
  if (!snapshot) return stack;

  const rooms = snapshot.areas.filter(r => r.count);
  const allLights = rooms.flatMap(r => r.lights || []);
  const litLights = allLights.filter(l => l.state === "on");
  const avgPct = litLights.length
    ? Math.round(litLights.reduce((s, l) => s + (l.brightness_percent ?? 100), 0) / litLights.length)
    : 0;

  const activeRoom = rooms.find(r => (r.id ?? r.name) === terminal.room);

  // Fixture Bay (Inside a Room)
  if (activeRoom) {
    const backRow = el("div", { className: "section-header" },
      el("button", { type: "button", className: "hz-chip", text: "‹ Chambers", onClick: () => { terminal.room = null; render(); } }),
      el("strong", { className: "section-title", text: activeRoom.name.toUpperCase() }),
      el("button", { type: "button", className: "hz-chip", text: "↻", "aria-label": "Refresh", onClick: () => { loadHome(); render(); } })
    );
    stack.append(backRow);

    for (const light of activeRoom.lights) {
      const on = light.state === "on";
      const pct = on ? (light.brightness_percent ?? 100) : 0;
      const disabled = offline || !light.available || !!terminal.lightBusy;
      const pctNode = el("span", { className: "hz-chamber-pct", text: on ? `${pct}%` : "OFF" });

      const bulbBtn = el("button", {
        type: "button",
        className: "hz-bulb-btn" + (on ? " is-lit" : ""),
        "aria-label": `Toggle ${light.name}`,
        "aria-pressed": String(on),
        disabled,
        onClick: () => setMobileLight(light, { power: !on }),
      });
      bulbBtn.append(createPhotonicBulbSvg(on, 26));

      const card = el("section", { className: "hz-chamber-card" + (on ? " is-lit" : "") },
        el("div", { className: "hz-chamber-head" },
          bulbBtn,
          el("div", { className: "hz-chamber-info" },
            el("div", { className: "hz-chamber-name", text: light.name }),
            el("div", { className: "hz-chamber-meta", text: !light.available ? "Unavailable" : on ? "Illuminated" : "Standby" })
          ),
          el("div", { className: "hz-chamber-pct-col" }, pctNode)
        )
      );

      if (light.can_dim) {
        card.append(el("input", {
          type: "range", min: 0, max: 100, value: pct,
          className: "hz-plasma-slider",
          "aria-label": `${light.name} brightness`,
          disabled,
          onInput: e => {
            const v = Number(e.target.value);
            pctNode.textContent = v > 0 ? `${v}%` : "OFF";
          },
          onChange: e => {
            const v = Number(e.target.value);
            if (v <= 0) setMobileLight(light, { power: false });
            else setMobileLight(light, { brightness: v });
          },
        }));
      }
      stack.append(card);
    }
    return stack;
  }

  // Overview: Luminescence Core Reactor + Atmosphere Presets
  const reactorRing = el("div", { className: "hz-reactor-ring" });
  reactorRing.append(
    createReactorSvg(avgPct),
    el("div", { className: "hz-reactor-center" },
      el("span", { className: "hz-reactor-pct", text: `${avgPct}%` }),
      el("span", { className: "hz-reactor-sub", text: `${litLights.length} / ${allLights.length} BULBS LIT` })
    )
  );

  const applyPreset = async (targetPct) => {
    if (offline || !allLights.length) return;
    for (const l of allLights.slice(0, 6)) {
      if (targetPct === 0) await setMobileLight(l, { power: false });
      else if (l.can_dim) await setMobileLight(l, { brightness: targetPct });
      else await setMobileLight(l, { power: true });
    }
  };

  const presets = el("div", { className: "hz-presets-grid" },
    el("button", { type: "button", className: "hz-preset-pod", disabled: offline, onClick: () => applyPreset(0) },
      el("span", { className: "hz-preset-dot dot-off" }), el("div", {}, el("strong", { text: "Blackout" }), el("div", { className: "hz-chamber-meta", text: "0%" }))),
    el("button", { type: "button", className: "hz-preset-pod", disabled: offline, onClick: () => applyPreset(18) },
      el("span", { className: "hz-preset-dot dot-night" }), el("div", {}, el("strong", { text: "Night Glow" }), el("div", { className: "hz-chamber-meta", text: "18%" }))),
    el("button", { type: "button", className: "hz-preset-pod", disabled: offline, onClick: () => applyPreset(60) },
      el("span", { className: "hz-preset-dot dot-lounge" }), el("div", {}, el("strong", { text: "Lounge" }), el("div", { className: "hz-chamber-meta", text: "60%" }))),
    el("button", { type: "button", className: "hz-preset-pod", disabled: offline, onClick: () => applyPreset(100) },
      el("span", { className: "hz-preset-dot dot-max" }), el("div", {}, el("strong", { text: "Solar Max" }), el("div", { className: "hz-chamber-meta", text: "100%" })))
  );

  stack.append(
    el("section", { className: "hz-reactor-card", "aria-label": "Luminescence Core" },
      el("div", { className: "section-header" },
        el("span", { className: "micro-label", text: "LUMINESCENCE CORE" }),
        el("button", { type: "button", className: "hz-chip", text: "↻ Sync", onClick: () => { loadHome(); render(); } })
      ),
      reactorRing,
      presets
    )
  );

  // Spatial Chambers (Rooms)
  for (const room of rooms) {
    const isOn = room.on > 0;
    const roomPct = isOn
      ? Math.round(room.lights.filter(l => l.state === "on").reduce((s, l) => s + (l.brightness_percent ?? 100), 0) / Math.max(1, room.on))
      : 0;
    const pctNode = el("span", { className: "hz-chamber-pct", text: isOn ? `${roomPct}%` : "OFF" });
    const bulbBtn = el("button", {
      type: "button",
      className: "hz-bulb-btn" + (isOn ? " is-lit" : ""),
      "aria-label": `Toggle ${room.name}`,
      disabled: offline || !!terminal.lightBusy,
      onClick: () => {
        const first = room.lights[0];
        if (first) setMobileLight(first, { power: !isOn });
      },
    });
    bulbBtn.append(createPhotonicBulbSvg(isOn, 26));

    const openRoom = () => { terminal.room = room.id ?? room.name; render(); };
    const card = el("section", { className: "hz-chamber-card" + (isOn ? " is-lit" : "") },
      el("div", { className: "hz-chamber-head" },
        bulbBtn,
        el("div", { className: "hz-chamber-info", onClick: openRoom },
          el("div", { className: "hz-chamber-name", text: room.name }),
          el("div", { className: "hz-chamber-meta", text: `${room.on}/${room.count} lit` })
        ),
        el("div", { className: "hz-chamber-pct-col", onClick: openRoom },
          pctNode,
          el("span", { className: "hz-chamber-drill", text: "LIGHTS ›" })
        )
      )
    );
    const dimmable = room.lights.find(l => l.can_dim);
    if (dimmable) {
      card.append(el("input", {
        type: "range", min: 0, max: 100, value: roomPct,
        className: "hz-plasma-slider",
        "aria-label": `${room.name} brightness`,
        disabled: offline || !!terminal.lightBusy,
        onInput: e => {
          const v = Number(e.target.value);
          pctNode.textContent = v > 0 ? `${v}%` : "OFF";
        },
        onChange: e => {
          const v = Number(e.target.value);
          if (v <= 0) setMobileLight(dimmable, { power: false });
          else setMobileLight(dimmable, { brightness: v });
        },
      }));
    }
    stack.append(card);
  }
  return stack;
}

/* ---------- HORIZON CLOCK STUDIO ---------- */
export function renderHorizonClock(ctx) {
  const { el, render } = ctx;
  const tabs = el("div", { className: "hz-clock-tabs" },
    ...[["clock", "Clock"], ["timers", "Timers"], ["alarms", "Alarms"], ["stopwatch", "Stopwatch"]].map(([k, lbl]) =>
      el("button", {
        type: "button", className: "hz-clock-tab", "aria-pressed": String(hzState.clockTab === k), text: lbl,
        onClick: () => { hzState.clockTab = k; render(); },
      })
    )
  );

  const stack = el("div", { className: "terminal-deck hz-home-stack" }, tabs);
  const now = new Date();

  if (hzState.clockTab === "clock") {
    stack.append(
      el("section", { className: "hz-clock-face" },
        el("span", { className: "micro-label", text: `${hzState.prefs.deviceName || "VANGUARD"} · CHRONOMETER` }),
        el("div", { id: "hz-clock-big", className: "hz-clock-big", text: formatHzTime(now) }),
        el("div", { id: "hz-clock-sec", className: "hz-clock-sec", text: formatHzTime(now, { showSeconds: true }) }),
        el("div", { className: "hz-hero-date", text: formatHzDate(now) }),
        el("div", { className: "btn-row" },
          el("button", { type: "button", className: "btn btn-primary", text: "Launch Ambient Art Clock", onClick: openAmbientOverlay })
        )
      )
    );
    return stack;
  }

  if (hzState.clockTab === "timers") {
    const nt = hzState.newTimer;
    const wheel = (unit, val, max, field) => el("div", { className: "hz-wheel-col" },
      el("button", { type: "button", className: "hz-wheel-btn", text: "+", "aria-label": `Increase ${unit}`, onClick: () => { nt[field] = (nt[field] + 1) % (max + 1); render(); } }),
      el("span", { className: "hz-wheel-val", text: String(nt[field]).padStart(2, "0") }),
      el("span", { className: "hz-wheel-unit", text: unit }),
      el("button", { type: "button", className: "hz-wheel-btn", text: "−", "aria-label": `Decrease ${unit}`, onClick: () => { nt[field] = (nt[field] + max) % (max + 1); render(); } })
    );

    const startTimer = () => {
      const total = nt.h * 3600 + nt.m * 60 + nt.s;
      if (total <= 0) return;
      hzState.timers.unshift({
        id: "tmr_" + Date.now(),
        label: nt.label.trim() || `${formatDuration(total)} Timer`,
        totalSec: total,
        remainingSec: total,
        running: true,
        endsAt: Date.now() + total * 1000,
      });
      nt.label = "";
      saveTimers();
      render();
    };

    stack.append(
      el("section", { className: "panel-card" },
        el("span", { className: "micro-label", text: "NEW TIMER" }),
        el("div", { className: "hz-time-picker" },
          wheel("HOURS", nt.h, 23, "h"),
          wheel("MIN", nt.m, 59, "m"),
          wheel("SEC", nt.s, 59, "s")
        ),
        el("div", { className: "hz-preset-strip" },
          ...[1, 5, 10, 15, 25, 45].map(min => el("button", {
            type: "button", className: "hz-chip", text: `${min}m`,
            onClick: () => { nt.h = 0; nt.m = min; nt.s = 0; render(); },
          }))
        ),
        el("input", {
          type: "text", className: "terminal-input", placeholder: "Timer label (e.g. Pasta)", value: nt.label,
          onInput: e => { nt.label = e.target.value; },
        }),
        el("button", { type: "button", className: "btn btn-primary btn-block", text: "Start Timer", onClick: startTimer })
      )
    );

    for (const t of hzState.timers) {
      const rem = timerRemainingSec(t);
      stack.append(
        el("section", { className: "hz-chamber-card" + (t.running ? " is-lit" : "") },
          el("div", { className: "hz-chamber-head" },
            el("div", { className: "hz-chamber-info" },
              el("div", { className: "hz-chamber-name", text: t.label }),
              el("div", { className: "hz-chamber-meta", text: t.running ? "Running" : rem <= 0 ? "Completed" : "Paused" })
            ),
            el("span", { id: `hz-timer-rem-${t.id}`, className: "hz-chamber-pct", text: rem <= 0 ? "DONE" : formatDuration(rem) })
          ),
          el("div", { className: "btn-row" },
            el("button", {
              type: "button", className: "btn", text: t.running ? "Pause" : "Resume",
              onClick: () => {
                if (t.running) { t.remainingSec = timerRemainingSec(t); t.running = false; }
                else if (t.remainingSec > 0) { t.running = true; t.endsAt = Date.now() + t.remainingSec * 1000; }
                saveTimers(); render();
              },
            }),
            el("button", {
              type: "button", className: "btn", text: "Cancel",
              onClick: () => { hzState.timers = hzState.timers.filter(x => x.id !== t.id); saveTimers(); render(); },
            })
          )
        )
      );
    }
    return stack;
  }

  if (hzState.clockTab === "alarms") {
    const na = hzState.newAlarm;
    const dayLabels = ["S", "M", "T", "W", "T", "F", "S"];
    stack.append(
      el("section", { className: "panel-card" },
        el("span", { className: "micro-label", text: "CREATE ALARM" }),
        el("div", { className: "hz-time-picker" },
          el("div", { className: "hz-wheel-col" },
            el("button", { type: "button", className: "hz-wheel-btn", text: "+", onClick: () => { na.h = (na.h + 1) % 24; render(); } }),
            el("span", { className: "hz-wheel-val", text: String(hzState.prefs.clock24h ? na.h : (na.h % 12 || 12)).padStart(2, "0") }),
            el("span", { className: "hz-wheel-unit", text: "HOUR" }),
            el("button", { type: "button", className: "hz-wheel-btn", text: "−", onClick: () => { na.h = (na.h + 23) % 24; render(); } })
          ),
          el("div", { className: "hz-wheel-col" },
            el("button", { type: "button", className: "hz-wheel-btn", text: "+", onClick: () => { na.m = (na.m + 5) % 60; render(); } }),
            el("span", { className: "hz-wheel-val", text: String(na.m).padStart(2, "0") }),
            el("span", { className: "hz-wheel-unit", text: "MIN" }),
            el("button", { type: "button", className: "hz-wheel-btn", text: "−", onClick: () => { na.m = (na.m + 55) % 60; render(); } })
          ),
          el("div", { className: "hz-wheel-col" },
            el("button", { type: "button", className: "hz-wheel-btn", text: "⇅", onClick: () => { na.h = (na.h + 12) % 24; render(); } }),
            el("span", { className: "hz-wheel-val", text: na.h >= 12 ? "PM" : "AM" }),
            el("span", { className: "hz-wheel-unit", text: "PERIOD" })
          )
        ),
        el("div", { className: "hz-weekday-row" },
          ...dayLabels.map((d, i) => el("button", {
            type: "button", className: "hz-day-btn", "aria-pressed": String(na.days.includes(i)), text: d,
            onClick: () => {
              na.days = na.days.includes(i) ? na.days.filter(x => x !== i) : [...na.days, i].sort();
              render();
            },
          }))
        ),
        el("button", {
          type: "button", className: "btn btn-primary btn-block", text: "Add Alarm",
          onClick: () => {
            hzState.alarms.push({ id: "alm_" + Date.now(), label: na.label || "Alarm", hour: na.h, minute: na.m, days: [...na.days], enabled: true });
            saveAlarms(); render();
          },
        })
      )
    );

    for (const a of hzState.alarms) {
      const dummy = new Date(); dummy.setHours(a.hour, a.minute, 0, 0);
      stack.append(
        el("section", { className: "hz-chamber-card" + (a.enabled ? " is-lit" : "") },
          el("div", { className: "hz-chamber-head" },
            el("div", { className: "hz-chamber-info" },
              el("div", { className: "hz-chamber-name", text: formatHzTime(dummy) }),
              el("div", { className: "hz-chamber-meta", text: `${a.label} · ${a.days.map(i => dayLabels[i]).join(" ") || "Once"}` })
            ),
            el("button", {
              type: "button", className: "hz-chip" + (a.enabled ? " active" : ""), text: a.enabled ? "ON" : "OFF",
              onClick: () => { a.enabled = !a.enabled; saveAlarms(); render(); },
            }),
            el("button", {
              type: "button", className: "hz-chip", text: "✕", "aria-label": "Delete alarm",
              onClick: () => { hzState.alarms = hzState.alarms.filter(x => x.id !== a.id); saveAlarms(); render(); },
            })
          )
        )
      );
    }
    return stack;
  }

  // Stopwatch
  const sw = hzState.stopwatch;
  const curMs = sw.running ? sw.elapsedMs + (Date.now() - sw.startedAt) : sw.elapsedMs;
  stack.append(
    el("section", { className: "hz-clock-face" },
      el("span", { className: "micro-label", text: "PRECISION STOPWATCH" }),
      el("div", { id: "hz-stopwatch-val", className: "hz-clock-big", text: formatStopwatch(curMs) }),
      el("div", { className: "btn-row" },
        el("button", {
          type: "button", className: "btn btn-primary", text: sw.running ? "Pause" : "Start",
          onClick: () => {
            if (sw.running) { sw.elapsedMs += Date.now() - sw.startedAt; sw.running = false; }
            else { sw.startedAt = Date.now(); sw.running = true; }
            render();
          },
        }),
        el("button", {
          type: "button", className: "btn", text: "Lap", disabled: !sw.running,
          onClick: () => { sw.laps.unshift(formatStopwatch(sw.elapsedMs + (Date.now() - sw.startedAt))); render(); },
        }),
        el("button", {
          type: "button", className: "btn", text: "Reset",
          onClick: () => { sw.running = false; sw.elapsedMs = 0; sw.laps = []; render(); },
        })
      )
    ),
    ...(sw.laps.length ? [el("section", { className: "panel-card" },
      el("span", { className: "micro-label", text: "LAPS" }),
      ...sw.laps.map((lap, idx) => el("div", { className: "terminal-system-row" },
        el("span", { text: `Lap ${sw.laps.length - idx}` }), el("strong", { text: lap })))
    )] : [])
  );
  return stack;
}

/* ---------- HORIZON ENTERTAINMENT (Cinema, Music, Observatory, Downloads) ---------- */
export function renderHorizonEntertainment(ctx) {
  const { el, renderTerminalDownloads, enterTerminal, terminal, render } = ctx;
  const tabs = el("div", { className: "hz-ent-tabs" },
    ...[["cinema", "Cinema"], ["music", "Music"], ["observatory", "Space"], ["downloads", "Downloads"]].map(([k, lbl]) =>
      el("button", {
        type: "button", className: "hz-clock-tab", "aria-pressed": String(hzState.entTab === k), text: lbl,
        onClick: () => {
          hzState.entTab = k;
          if (k === "downloads") enterTerminal("downloads");
          else render();
        },
      })
    )
  );

  if (hzState.entTab === "downloads") {
    return el("div", { className: "terminal-deck hz-home-stack" }, tabs, renderTerminalDownloads());
  }

  const askAstra = (prompt) => {
    terminal.draft = prompt;
    enterTerminal("voice");
  };

  if (hzState.entTab === "cinema") {
    return el("div", { className: "terminal-deck hz-home-stack" },
      tabs,
      el("section", { className: "hz-media-hero" },
        el("span", { className: "micro-label", text: "ASTRA // CINEMA" }),
        el("h2", { className: "section-title", text: "Plex Cinema Command" }),
        el("p", { className: "muted-copy", text: "Browse your household Plex library, search movies & series, or request new titles via Transfer Control." }),
        el("div", { className: "btn-row" },
          el("button", { type: "button", className: "btn btn-primary", text: "Ask ASTRA for Movies", onClick: () => askAstra("What are the recently added movies on Plex?") }),
          el("button", { type: "button", className: "btn", text: "Add to Library", onClick: () => { hzState.entTab = "downloads"; enterTerminal("downloads"); } })
        )
      )
    );
  }

  if (hzState.entTab === "music") {
    return el("div", { className: "terminal-deck hz-home-stack" },
      tabs,
      el("section", { className: "hz-media-hero" },
        el("span", { className: "micro-label", text: "ASTRA // AUDIO DECK" }),
        el("h2", { className: "section-title", text: "Music & Household Radio" }),
        el("div", { className: "hz-spectrum", "aria-hidden": "true" },
          ...Array.from({ length: 12 }, () => el("span", {}))
        ),
        el("div", { className: "hz-preset-strip" },
          el("button", { type: "button", className: "hz-chip", text: "Space Radio", onClick: () => askAstra("Play Space Radio") }),
          el("button", { type: "button", className: "hz-chip", text: "Loveline", onClick: () => askAstra("Play Loveline") }),
          el("button", { type: "button", className: "hz-chip", text: "Music Assistant", onClick: () => askAstra("What is playing on Music Assistant?") }),
          el("button", { type: "button", className: "hz-chip", text: "Stop Audio", onClick: () => askAstra("Stop music playback") })
        )
      )
    );
  }

  return el("div", { className: "terminal-deck hz-home-stack" },
    tabs,
    el("section", { className: "hz-media-hero" },
      el("span", { className: "micro-label", text: "ASTRA // OBSERVATORY" }),
      el("h2", { className: "section-title", text: "Deep-Space Telemetry" }),
      el("p", { className: "muted-copy", text: "Astronomy Picture of the Day, ISS tracking, solar weather, and deep-space briefings." }),
      el("button", { type: "button", className: "btn btn-primary btn-block", text: "Request Observatory Briefing", onClick: () => askAstra("Give me today's astronomy and space weather briefing.") })
    )
  );
}

/* ---------- HORIZON IMMERSIVE RELAY INTERCOM ---------- */
export function renderHorizonRelay(ctx) {
  const { el, render } = ctx;
  const targets = ["ATLAS", "SOVEREIGN", "ALL ROOMS"];
  const ptt = el("button", {
    type: "button",
    className: "hz-ptt-massive" + (hzState.relayTransmitting ? " transmitting" : ""),
    "aria-pressed": String(hzState.relayTransmitting),
    onPointerDown: () => { hzState.relayTransmitting = true; render(); },
    onPointerUp: () => { hzState.relayTransmitting = false; render(); },
    onPointerCancel: () => { hzState.relayTransmitting = false; render(); },
  },
    el("span", { text: "🎙" }),
    el("span", { text: hzState.relayTransmitting ? "TRANSMITTING" : "HOLD TO TALK" })
  );

  return el("div", { className: "terminal-deck hz-home-stack" },
    el("section", { className: "hz-relay-stage" },
      el("span", { className: "micro-label", text: "RELAY // HOUSEHOLD INTERCOM" }),
      el("h2", { className: "section-title", text: `TARGET: ${hzState.relayTarget}` }),
      el("div", { className: "hz-preset-strip" },
        ...targets.map(t => el("button", {
          type: "button", className: "hz-chip" + (hzState.relayTarget === t ? " active" : ""), text: t,
          onClick: () => { hzState.relayTarget = t; render(); },
        }))
      ),
      ptt,
      el("p", { className: "muted-copy", text: hzState.relayTransmitting ? `Live voice channel open to ${hzState.relayTarget}…` : "Microphone stays off until you hold TALK." })
    )
  );
}

/* ---------- HORIZON APPLICATIONS HUB ---------- */
export function renderHorizonApps(ctx) {
  const { el, enterTerminal, state, render } = ctx;
  const apps = [
    { icon: "◷", title: "Clock Studio", sub: "Clock, Timers, Alarms, Stopwatch", go: () => enterTerminal("clock") },
    { icon: "✦", title: "Ambient Art", sub: "Nano Banana Art Screensaver", go: openAmbientOverlay },
    { icon: "🎙", title: "RELAY Intercom", sub: "Instant Room-to-Room PTT", go: () => enterTerminal("relay") },
    { icon: "▣", title: "Cameras & SENTINEL", sub: "Live HLS & Armed Monitoring", go: () => { hzState.envTab = "cameras"; enterTerminal("lighting"); } },
    { icon: "⬇", title: "Transfer Control", sub: "qBittorrent & Media Requests", go: () => { hzState.entTab = "downloads"; enterTerminal("downloads"); } },
    { icon: "📅", title: "Agenda & School", sub: "Calendar & CPS Lunch Menu", go: () => { ctx.terminal.draft = "What is on my calendar and what is Jensen's school lunch today?"; enterTerminal("voice"); } },
    { icon: "⚙", title: "Settings", sub: "Device Name, Themes & Ambient", go: () => enterTerminal("settings") },
    { icon: "◈", title: "NEXUS Command", sub: "Infrastructure & Alerts", go: () => { state.mode = "nexus"; render(); } },
  ];

  return el("div", { className: "terminal-deck hz-home-stack" },
    el("div", { className: "section-header" },
      el("span", { className: "micro-label", text: "ASTRA HORIZON // APPLICATIONS" })
    ),
    el("div", { className: "hz-app-grid" },
      ...apps.map(a => el("button", { type: "button", className: "hz-app-tile", onClick: a.go },
        el("span", { className: "hz-app-icon", "aria-hidden": "true", text: a.icon }),
        el("div", {},
          el("strong", { text: a.title }),
          el("div", { className: "hz-chamber-meta", text: a.sub })
        )
      ))
    )
  );
}

/* ---------- HORIZON SETTINGS HUB ---------- */
export function renderHorizonSettings(ctx) {
  const { el, renderRoomSettings, handleLogout, state, render } = ctx;
  const p = hzState.prefs;

  const identityCard = el("section", { className: "panel-card" },
    el("span", { className: "micro-label", text: "DEVICE IDENTITY & TOP BANNER" }),
    el("label", { className: "field-group" },
      el("span", { className: "muted-copy", text: "Terminal Name (shown in top banner)" }),
      el("input", {
        type: "text", className: "terminal-input", maxlength: 20, value: p.deviceName, placeholder: "e.g. VANGUARD, KITCHEN-IPAD",
        onInput: e => { p.deviceName = e.target.value; saveHzPrefs(); },
      })
    ),
    el("div", { className: "hz-preset-strip" },
      ...["Family", "Adult"].map(prof => el("button", {
        type: "button", className: "hz-chip" + (p.profile === prof ? " active" : ""), text: `${prof} Profile`,
        onClick: () => { p.profile = prof; saveHzPrefs(); render(); },
      }))
    )
  );

  const themeCard = el("section", { className: "panel-card" },
    el("span", { className: "micro-label", text: "APPEARANCE · 8 HORIZON THEMES" }),
    el("div", { className: "hz-theme-grid" },
      ...HORIZON_THEMES.map(t => el("button", {
        type: "button", className: "hz-theme-card", "aria-pressed": String(p.theme === t.key),
        onClick: () => { p.theme = t.key; saveHzPrefs(); render(); },
      },
        el("span", { className: `hz-theme-bar swatch-${t.key}` }),
        el("strong", { text: t.label }),
        el("span", { className: "hz-chamber-meta", text: t.sub })
      ))
    )
  );

  const layoutCard = el("section", { className: "panel-card" },
    el("span", { className: "micro-label", text: "HOME LAYOUT & CLOCK FORMAT" }),
    el("div", { className: "hz-preset-strip" },
      ...HOME_LAYOUTS.map(l => el("button", {
        type: "button", className: "hz-chip" + (p.homeLayout === l.key ? " active" : ""), text: l.label,
        onClick: () => { p.homeLayout = l.key; saveHzPrefs(); render(); },
      }))
    ),
    el("div", { className: "hz-preset-strip" },
      el("button", {
        type: "button", className: "hz-chip" + (!p.clock24h ? " active" : ""), text: "12-Hour (AM/PM)",
        onClick: () => { p.clock24h = false; saveHzPrefs(); render(); },
      }),
      el("button", {
        type: "button", className: "hz-chip" + (p.clock24h ? " active" : ""), text: "24-Hour",
        onClick: () => { p.clock24h = true; saveHzPrefs(); render(); },
      }),
      el("button", {
        type: "button", className: "hz-chip" + (p.reducedMotion ? " active" : ""), text: p.reducedMotion ? "Reduced Motion: ON" : "Reduced Motion: OFF",
        onClick: () => { p.reducedMotion = !p.reducedMotion; saveHzPrefs(); render(); },
      })
    )
  );

  const ambientCard = el("section", { className: "panel-card" },
    el("span", { className: "micro-label", text: "DISPLAY & AMBIENT ART CLOCK" }),
    el("button", { type: "button", className: "btn btn-primary btn-block", text: "Start Ambient Screensaver Now", onClick: openAmbientOverlay }),
    el("div", { className: "hz-preset-strip" },
      el("button", {
        type: "button", className: "hz-chip" + (p.ambientEnabled ? " active" : ""), text: p.ambientEnabled ? `Auto: ${p.ambientTimeoutMin}m` : "Auto: OFF",
        onClick: () => { p.ambientEnabled = !p.ambientEnabled; saveHzPrefs(); render(); },
      }),
      el("button", {
        type: "button", className: "hz-chip" + (p.ambientShowSeconds ? " active" : ""), text: p.ambientShowSeconds ? "Seconds: ON" : "Seconds: OFF",
        onClick: () => { p.ambientShowSeconds = !p.ambientShowSeconds; saveHzPrefs(); render(); },
      }),
      el("button", {
        type: "button", className: "hz-chip" + (p.ambientNightDim ? " active" : ""), text: p.ambientNightDim ? "Night Dim: ON" : "Night Dim: OFF",
        onClick: () => { p.ambientNightDim = !p.ambientNightDim; saveHzPrefs(); render(); },
      })
    ),
    el("div", { className: "hz-art-grid" },
      ...AMBIENT_ARTWORKS.map(art => {
        const btn = el("button", {
          type: "button", className: "hz-art-card", "aria-pressed": String(p.ambientArt === art.key),
          onClick: () => { p.ambientArt = art.key; saveHzPrefs(); render(); },
        });
        const img = document.createElement("img");
        img.src = art.src;
        img.alt = art.label;
        img.loading = "lazy";
        btn.append(img, el("span", { className: "hz-art-label", text: art.label }));
        return btn;
      })
    )
  );

  const sessionCard = el("section", { className: "panel-card" },
    el("span", { className: "micro-label", text: "NOTIFICATIONS & SESSION" }),
    el("div", { className: "btn-row" },
      el("button", { type: "button", className: "btn", text: "Push Alerts", onClick: () => { state.mode = "nexus"; state.nexusTab = "alerts"; render(); } }),
      el("button", { type: "button", className: "btn", text: "Sign Out", onClick: handleLogout })
    )
  );

  return el("div", { className: "terminal-deck hz-home-stack" },
    identityCard,
    themeCard,
    layoutCard,
    ambientCard,
    renderRoomSettings(),
    sessionCard
  );
}
