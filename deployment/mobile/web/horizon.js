/* PROJECT HORIZON — YEAR 2100 HOLOGRAPHIC MOBILE OS
 * Pure volumetric light-field instruments (Canvas 3D Core, Plasma Spectrum,
 * Gyroscopic Photonic Reactor, Isometric House Blueprint, Holographic Astrolabe).
 * Strict CSP compliant (zero inline scripts/styles).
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
  { key: "guardian", label: "Guardian" },
  { key: "intelligence", label: "Intelligence" },
  { key: "entertainment", label: "Environment" },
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
  envTab: "lights",
  entTab: "music",
  clockTab: "timers",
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
  animRafId: null,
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

/* ---------- Vector SVG Helpers ---------- */
function svgEl(tag, attrs = {}, children = []) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v !== null && v !== undefined) node.setAttribute(k, String(v));
  }
  for (const child of children) if (child) node.appendChild(child);
  return node;
}

export function createPhotonicBulbSvg(lit, size = 30) {
  const kids = [
    svgEl("path", {
      d: "M12 3a6 6 0 0 0-3.5 10.87c.57.42.9 1.07.9 1.78V17h5.2v-1.35c0-.71.33-1.36.9-1.78A6 6 0 0 0 12 3z",
      fill: lit ? "currentColor" : "none",
      "fill-opacity": lit ? "0.24" : "0",
      stroke: "currentColor",
      "stroke-width": "1.6",
      "stroke-linecap": "round",
      "stroke-linejoin": "round",
    }),
    svgEl("path", { d: "M10.2 12.2c.6-1.4 3-1.4 3.6 0M9.6 19.8h4.8M10 17.2h4", stroke: "currentColor", "stroke-width": "1.5", "stroke-linecap": "round" }),
  ];
  if (lit) {
    kids.push(
      svgEl("circle", { cx: 12, cy: 9.5, r: 9.2, fill: "none", stroke: "currentColor", "stroke-opacity": "0.35", "stroke-width": "0.9", "stroke-dasharray": "4 6" })
    );
  }
  return svgEl("svg", { viewBox: "0 0 24 24", width: size, height: size, fill: "none", "aria-hidden": "true" }, kids);
}

/* ---------- 60FPS HOLOGRAPHIC CANVAS ANIMATOR (Core + Plasma Spectrum) ---------- */
function startHoloCanvasLoop() {
  if (hzState.animRafId) return;
  let t = 0;
  const frame = () => {
    hzState.animRafId = requestAnimationFrame(frame);
    if (document.hidden) return;
    t += hzState.prefs.reducedMotion ? 0.002 : 0.022;

    // 1. 3D Holographic ASTRA Neural Core on Home
    const coreCanvas = document.getElementById("holo-astra-core");
    if (coreCanvas) {
      const ctx = coreCanvas.getContext("2d");
      const w = coreCanvas.width, h = coreCanvas.height;
      const cx = w / 2, cy = h / 2;
      ctx.clearRect(0, 0, w, h);

      const cs = getComputedStyle(document.body);
      const cyan = cs.getPropertyValue("--hz-glacier").trim() || "#80DEF4";
      const violet = cs.getPropertyValue("--hz-violet").trim() || "#A899ED";

      // Harmonic acoustic waveform rays on both sides
      ctx.save();
      ctx.strokeStyle = cyan;
      for (let i = -28; i <= 28; i++) {
        const dist = Math.abs(i);
        if (dist < 10) continue;
        const x = cx + i * 5.6;
        const env = Math.max(0, 1 - (dist - 10) / 19);
        const amp = (6 + 22 * env) * (0.45 + 0.55 * Math.abs(Math.sin(t * 2.1 + i * 0.45)));
        ctx.globalAlpha = 0.22 + 0.5 * env;
        ctx.lineWidth = 1.6;
        ctx.beginPath();
        ctx.moveTo(x, cy - amp);
        ctx.lineTo(x, cy + amp);
        ctx.stroke();
      }
      ctx.restore();

      // Volumetric core glow
      const glow = ctx.createRadialGradient(cx, cy, 4, cx, cy, 74);
      glow.addColorStop(0, "rgba(255,255,255,0.92)");
      glow.addColorStop(0.24, cyan);
      glow.addColorStop(0.55, "rgba(168,153,237,0.34)");
      glow.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = glow;
      ctx.beginPath();
      ctx.arc(cx, cy, 74, 0, Math.PI * 2);
      ctx.fill();

      // Interwoven 3D tilted holographic orbital filaments
      for (let r = 0; r < 6; r++) {
        ctx.save();
        ctx.translate(cx, cy);
        ctx.rotate((r * Math.PI) / 6 + t * (r % 2 === 0 ? 0.35 : -0.28));
        ctx.strokeStyle = r % 2 === 0 ? cyan : violet;
        ctx.globalAlpha = 0.62;
        ctx.lineWidth = r < 2 ? 1.8 : 1.1;
        ctx.beginPath();
        ctx.ellipse(0, 0, 62 + (r % 3) * 8, 22 + (r % 2) * 16, 0, 0, Math.PI * 2);
        ctx.stroke();
        ctx.restore();
      }
    }

    // 2. 3D Holographic Plasma Audio Spectrum on Entertainment
    const specCanvas = document.getElementById("holo-spectrum-wave");
    if (specCanvas) {
      const ctx = specCanvas.getContext("2d");
      const w = specCanvas.width, h = specCanvas.height;
      ctx.clearRect(0, 0, w, h);
      const cs = getComputedStyle(document.body);
      const cyan = cs.getPropertyValue("--hz-glacier").trim() || "#80DEF4";
      const gold = cs.getPropertyValue("--hz-champagne").trim() || "#DFB981";
      const grad = ctx.createLinearGradient(0, 0, w, 0);
      grad.addColorStop(0, cyan);
      grad.addColorStop(0.5, "#ffffff");
      grad.addColorStop(1, gold);

      for (let layer = 0; layer < 4; layer++) {
        ctx.beginPath();
        ctx.strokeStyle = grad;
        ctx.globalAlpha = 0.26 + layer * 0.18;
        ctx.lineWidth = layer === 3 ? 2.2 : 1.1;
        for (let x = 0; x <= w; x += 4) {
          const norm = x / w;
          const env = Math.sin(norm * Math.PI);
          const y = h / 2
            + Math.sin(norm * 14 + t * 2.4 + layer * 0.7) * 16 * env
            + Math.cos(norm * 23 - t * 1.6 + layer) * 7 * env;
          if (x === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.stroke();
      }
    }
  };
  hzState.animRafId = requestAnimationFrame(frame);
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

/* ---------- Live 500ms Clock & Timer Ticker (Zero Screen Flash) ---------- */
export function startHorizonClockEngine() {
  startHoloCanvasLoop();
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

    const bigClock = document.getElementById("hz-clock-big");
    if (bigClock) bigClock.textContent = shortTime;

    const secClock = document.getElementById("hz-clock-sec");
    if (secClock) secClock.textContent = fullTime;

    const ambTime = document.getElementById("hz-ambient-time");
    if (ambTime) ambTime.textContent = formatHzTime(now, { showSeconds: hzState.prefs.ambientShowSeconds });

    const ambDate = document.getElementById("hz-ambient-date");
    if (ambDate && hzState.prefs.ambientShowDate) ambDate.textContent = dateStr;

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

    if (hzState.prefs.ambientEnabled && !hzState.ambientOpen) {
      const idleMs = Date.now() - hzState.lastInteraction;
      if (idleMs >= Math.max(1, Number(hzState.prefs.ambientTimeoutMin || 5)) * 60000) {
        openAmbientOverlay();
      }
    }
  }, 500);
}

/* =========================================================================
 * 1. HOME — 2100 HOLOGRAPHIC COMMAND FIELD
 * ========================================================================= */
export function renderHorizonHome(ctx) {
  const { el, terminal, buildHomeCameraCard, buildSentinelCard, enterTerminal, setMobileLight } = ctx;
  const lastReply = [...(terminal.turns || [])].reverse().find(t => t.role === "assistant")?.text || "";

  // Suspended 3D Holographic ASTRA Neural Core
  const coreCanvas = document.createElement("canvas");
  coreCanvas.id = "holo-astra-core";
  coreCanvas.className = "holo-core-canvas";
  coreCanvas.width = 420;
  coreCanvas.height = 200;

  const coreStage = el("section", {
    className: "holo-core-stage",
    role: "button",
    tabindex: "0",
    "aria-label": "Open ASTRA Intelligence",
    onClick: () => enterTerminal("voice"),
  },
    coreCanvas,
    el("div", { className: "holo-core-caption", text: terminal.thinking ? "ASTRA · REASONING" : "ASTRA · INTELLIGENCE ACTIVE" }),
    lastReply ? el("p", { className: "holo-core-reply", text: lastReply }) : null
  );

  // Chamfered 2100 Holographic Live Camera Frame
  const camWrap = el("div", { className: "holo-cam-frame" },
    el("div", { className: "holo-cam-inner" },
      el("div", { id: "home-camera-slot" }, buildHomeCameraCard())
    )
  );

  // Floating Golden Wireframe Light Bulbs + Crimson RELAY Radar Orb (ZERO BOXES)
  const rooms = (terminal.home?.areas || []).filter(r => r.count).slice(0, 2);
  const bulbCluster = el("div", { className: "holo-bulb-cluster" },
    ...(rooms.length ? rooms : [
      { name: "Living Room", on: 0, count: 1, lights: [] },
      { name: "Kitchen", on: 0, count: 1, lights: [] },
    ]).map(room => {
      const lit = room.on > 0;
      const pct = lit
        ? Math.round(room.lights.filter(l => l.state === "on").reduce((s, l) => s + (l.brightness_percent ?? 100), 0) / Math.max(1, room.on))
        : 0;
      const glowRing = el("span", { className: "holo-bulb-glow-ring" });
      glowRing.append(createPhotonicBulbSvg(lit, 34));
      return el("button", {
        type: "button",
        className: "holo-floating-bulb" + (lit ? " is-lit" : ""),
        onClick: () => {
          const first = room.lights?.[0];
          if (first) setMobileLight(first, { power: !lit });
          else enterTerminal("lighting");
        },
      },
        glowRing,
        el("div", { className: "holo-bulb-meta" },
          el("span", { className: "holo-bulb-room", text: room.name }),
          el("span", { className: "holo-bulb-pct", text: lit ? `${pct}%` : "OFF" })
        )
      );
    })
  );

  const relayOrb = el("button", {
    type: "button",
    className: "holo-relay-orb-btn",
    "aria-label": "Open RELAY Intercom",
    onClick: () => enterTerminal("relay"),
  },
    el("div", { className: "holo-relay-radar", "aria-hidden": "true" },
      el("span", { className: "holo-radar-ring" }),
      el("span", { className: "holo-radar-ring r2" }),
      el("span", { className: "holo-radar-ring r3" }),
      el("span", { className: "holo-radar-core" })
    ),
    el("span", { className: "holo-relay-label", text: "RELAY" })
  );

  const orbitRow = el("div", { className: "holo-home-orbit-row" }, bulbCluster, relayOrb);
  const sentinelSlot = el("div", { id: "home-sentinel-slot" }, buildSentinelCard());

  return el("div", { className: "terminal-deck home-deck holo-stack", "data-screen": "home-deck" },
    coreStage,
    camWrap,
    orbitRow,
    sentinelSlot
  );
}

/* =========================================================================
 * 2. ENVIRONMENT — 2100 PHOTONIC CORE + ISOMETRIC HOLOGRAPHIC FLOORPLAN
 * ========================================================================= */
function createGyroReactorSvg(avgPct) {
  const segs = 36;
  const lit = Math.round((avgPct / 100) * segs);
  const cx = 105, cy = 105;
  const kids = [
    svgEl("ellipse", { cx, cy, rx: 94, ry: 46, fill: "none", stroke: "var(--hz-glacier)", "stroke-opacity": "0.38", "stroke-width": "1.6", class: "holo-gyro-a" }),
    svgEl("ellipse", { cx, cy, rx: 86, ry: 56, fill: "none", stroke: "var(--hz-champagne)", "stroke-opacity": "0.35", "stroke-width": "1.4", class: "holo-gyro-b" }),
    svgEl("circle", { cx, cy, r: 58, fill: "rgba(4,10,20,0.45)", stroke: "var(--hz-glacier)", "stroke-opacity": "0.32", "stroke-width": "1.2" }),
  ];
  for (let i = 0; i < segs; i++) {
    const a = (-90 + i * (360 / segs)) * (Math.PI / 180);
    const x1 = cx + Math.cos(a) * 63, y1 = cy + Math.sin(a) * 63;
    const x2 = cx + Math.cos(a) * 76, y2 = cy + Math.sin(a) * 76;
    const on = i < lit;
    kids.push(svgEl("line", {
      x1: x1.toFixed(1), y1: y1.toFixed(1), x2: x2.toFixed(1), y2: y2.toFixed(1),
      stroke: on ? (i % 3 === 0 ? "var(--hz-glacier)" : "var(--hz-champagne)") : "rgba(255,255,255,0.12)",
      "stroke-width": on ? "3.2" : "1.8", "stroke-linecap": "round",
    }));
  }
  return svgEl("svg", { viewBox: "0 0 210 210", class: "holo-reactor-svg", "aria-hidden": "true" }, kids);
}

function createIsometricBlueprintSvg(rooms) {
  const r0 = rooms[0] || { name: "Living Room", on: 0, count: 1, lights: [] };
  const r1 = rooms[1] || { name: "Kitchen", on: 0, count: 1, lights: [] };
  const r2 = rooms[2] || { name: "Bedroom", on: 0, count: 1, lights: [] };
  const pctOf = (r) => r.on > 0 ? Math.round(r.lights.filter(l => l.state === "on").reduce((s, l) => s + (l.brightness_percent ?? 100), 0) / Math.max(1, r.on)) : 0;
  const p0 = pctOf(r0), p1 = pctOf(r1), p2 = pctOf(r2);

  return svgEl("svg", { viewBox: "0 0 360 215", class: "holo-blueprint-svg", "aria-hidden": "true" }, [
    // Isometric glowing floor base
    svgEl("polygon", { points: "180,38 330,112 180,192 30,112", fill: "rgba(128,222,244,0.06)", stroke: "var(--hz-glacier)", "stroke-width": "1.6" }),
    // Inner room walls
    svgEl("polyline", { points: "180,38 180,192", fill: "none", stroke: "var(--hz-glacier)", "stroke-opacity": "0.55", "stroke-width": "1.2" }),
    svgEl("polyline", { points: "105,75 255,152", fill: "none", stroke: "var(--hz-glacier)", "stroke-opacity": "0.55", "stroke-width": "1.2" }),
    svgEl("polyline", { points: "30,112 30,136 180,210 330,136 330,112", fill: "none", stroke: "var(--hz-glacier)", "stroke-opacity": "0.45", "stroke-width": "1.2" }),
    // Holographic vertical laser leader lines + room nodes
    svgEl("line", { x1: 112, y1: 120, x2: 112, y2: 64, stroke: p0 > 0 ? "#ffd07a" : "var(--hz-glacier)", "stroke-width": "1.2", "stroke-dasharray": "3 3" }),
    svgEl("circle", { cx: 112, cy: 56, r: 10, fill: p0 > 0 ? "rgba(255,208,122,0.35)" : "rgba(128,222,244,0.12)", stroke: p0 > 0 ? "#ffd07a" : "var(--hz-glacier)", "stroke-width": "1.6" }),
    svgEl("text", { x: 24, y: 54, fill: "var(--text-primary)", "font-size": "12", "font-weight": "600" }, [document.createTextNode(r0.name.slice(0, 12))]),
    svgEl("text", { x: 24, y: 70, fill: p0 > 0 ? "#ffd07a" : "var(--text-muted)", "font-size": "14", "font-weight": "700" }, [document.createTextNode(p0 > 0 ? `${p0}%` : "OFF")]),

    svgEl("line", { x1: 196, y1: 86, x2: 196, y2: 34, stroke: p1 > 0 ? "#ffd07a" : "var(--hz-glacier)", "stroke-width": "1.2", "stroke-dasharray": "3 3" }),
    svgEl("circle", { cx: 196, cy: 26, r: 10, fill: p1 > 0 ? "rgba(255,208,122,0.35)" : "rgba(128,222,244,0.12)", stroke: p1 > 0 ? "#ffd07a" : "var(--hz-glacier)", "stroke-width": "1.6" }),
    svgEl("text", { x: 214, y: 24, fill: "var(--text-primary)", "font-size": "12", "font-weight": "600" }, [document.createTextNode(r1.name.slice(0, 12))]),
    svgEl("text", { x: 214, y: 40, fill: p1 > 0 ? "#ffd07a" : "var(--text-muted)", "font-size": "14", "font-weight": "700" }, [document.createTextNode(p1 > 0 ? `${p1}%` : "OFF")]),

    svgEl("line", { x1: 256, y1: 122, x2: 256, y2: 76, stroke: p2 > 0 ? "#ffd07a" : "var(--hz-glacier)", "stroke-width": "1.2", "stroke-dasharray": "3 3" }),
    svgEl("circle", { cx: 256, cy: 68, r: 10, fill: p2 > 0 ? "rgba(255,208,122,0.35)" : "rgba(128,222,244,0.12)", stroke: p2 > 0 ? "#ffd07a" : "var(--hz-glacier)", "stroke-width": "1.6" }),
    svgEl("text", { x: 274, y: 66, fill: "var(--text-primary)", "font-size": "12", "font-weight": "600" }, [document.createTextNode(r2.name.slice(0, 12))]),
    svgEl("text", { x: 274, y: 82, fill: p2 > 0 ? "#ffd07a" : "var(--text-muted)", "font-size": "14", "font-weight": "700" }, [document.createTextNode(p2 > 0 ? `${p2}%` : "OFF")]),
  ]);
}

export function renderHorizonEnvironment(ctx) {
  const { el, terminal, state, loadHome, setMobileLight, renderMobileCameras, render } = ctx;
  const tabs = el("div", { className: "holo-tabs" },
    el("button", { type: "button", className: "holo-tab", "aria-pressed": String(hzState.envTab === "lights"), text: "Photonic Deck", onClick: () => { hzState.envTab = "lights"; render(); } }),
    el("button", { type: "button", className: "holo-tab", "aria-pressed": String(hzState.envTab === "cameras"), text: "Cameras & SENTINEL", onClick: () => { hzState.envTab = "cameras"; render(); } })
  );

  if (hzState.envTab === "cameras") {
    return el("div", { className: "terminal-deck holo-stack" }, tabs, renderMobileCameras());
  }

  const snapshot = terminal.home;
  const offline = !snapshot || snapshot.stale || !!terminal.error || state.offline;
  const stack = el("div", { className: "terminal-deck holo-stack" }, tabs);

  if (!snapshot) {
    stack.append(el("p", { className: "muted-copy", text: "Syncing spatial lighting telemetry…" }));
    return stack;
  }

  const rooms = snapshot.areas.filter(r => r.count);
  const allLights = rooms.flatMap(r => r.lights || []);
  const litLights = allLights.filter(l => l.state === "on");
  const avgPct = litLights.length
    ? Math.round(litLights.reduce((s, l) => s + (l.brightness_percent ?? 100), 0) / litLights.length)
    : 0;

  const activeRoom = rooms.find(r => (r.id ?? r.name) === terminal.room);

  // Fixture Bay (Inside a Room)
  if (activeRoom) {
    stack.append(
      el("div", { className: "section-header" },
        el("button", { type: "button", className: "holo-chip", text: "‹ Floorplan", onClick: () => { terminal.room = null; render(); } }),
        el("strong", { className: "section-title", text: activeRoom.name.toUpperCase() }),
        el("button", { type: "button", className: "holo-chip", text: "↻", onClick: () => { loadHome(); render(); } })
      )
    );
    const list = el("div", { className: "holo-room-list" });
    for (const light of activeRoom.lights) {
      const on = light.state === "on";
      const pct = on ? (light.brightness_percent ?? 100) : 0;
      const disabled = offline || !light.available || !!terminal.lightBusy;
      const pctNode = el("span", { className: "holo-bulb-pct", text: on ? `${pct}%` : "OFF" });
      const bulbBtn = el("button", {
        type: "button", className: "holo-floating-bulb" + (on ? " is-lit" : ""),
        disabled, onClick: () => setMobileLight(light, { power: !on }),
      });
      const ring = el("span", { className: "holo-bulb-glow-ring" });
      ring.append(createPhotonicBulbSvg(on, 30));
      bulbBtn.append(ring, el("div", { className: "holo-bulb-meta" },
        el("span", { className: "holo-bulb-room", text: light.name }),
        pctNode
      ));

      const row = el("div", { className: "holo-room-row" }, bulbBtn);
      if (light.can_dim) {
        row.append(el("input", {
          type: "range", min: 0, max: 100, value: pct, className: "holo-plasma-slider",
          disabled,
          onInput: e => { const v = Number(e.target.value); pctNode.textContent = v > 0 ? `${v}%` : "OFF"; },
          onChange: e => { const v = Number(e.target.value); setMobileLight(light, v <= 0 ? { power: false } : { brightness: v }); },
        }));
      }
      list.append(row);
    }
    stack.append(list);
    return stack;
  }

  // Tilted 3D Gyroscopic Photonic Core Reactor + 4 Orbiting Planetary Presets
  const applyPreset = async (pct) => {
    if (offline) return;
    for (const l of allLights.slice(0, 6)) {
      if (pct === 0) await setMobileLight(l, { power: false });
      else if (l.can_dim) await setMobileLight(l, { brightness: pct });
      else await setMobileLight(l, { power: true });
    }
  };

  const reactorStage = el("section", { className: "holo-reactor-stage", "aria-label": "Photonic Core Reactor" });
  reactorStage.append(
    createGyroReactorSvg(avgPct),
    el("div", { className: "holo-reactor-readout" },
      el("span", { className: "holo-reactor-pct", text: `${avgPct}%` }),
      el("span", { className: "holo-reactor-sub", text: `${litLights.length} / ${allLights.length} BULBS LIT` })
    ),
    el("button", { type: "button", className: "holo-planet-btn p-tl", onClick: () => applyPreset(0) },
      el("span", { className: "holo-planet-orb orb-blackout" }), el("span", { text: "Blackout" })),
    el("button", { type: "button", className: "holo-planet-btn p-tr", onClick: () => applyPreset(18) },
      el("span", { className: "holo-planet-orb orb-night" }), el("span", { text: "Night Glow" })),
    el("button", { type: "button", className: "holo-planet-btn p-bl", onClick: () => applyPreset(60) },
      el("span", { className: "holo-planet-orb orb-lounge" }), el("span", { text: "Lounge" })),
    el("button", { type: "button", className: "holo-planet-btn p-br", onClick: () => applyPreset(100) },
      el("span", { className: "holo-planet-orb orb-solar" }), el("span", { text: "Solar Max" }))
  );

  // Isometric Holographic Floorplan
  const blueprint = el("div", { className: "holo-blueprint-wrap" });
  blueprint.append(createIsometricBlueprintSvg(rooms));

  // Floating Room Controls (ZERO BOXES — Bulb + Label + % + Plasma Dimmer)
  const roomList = el("div", { className: "holo-room-list" });
  for (const room of rooms) {
    const isOn = room.on > 0;
    const roomPct = isOn
      ? Math.round(room.lights.filter(l => l.state === "on").reduce((s, l) => s + (l.brightness_percent ?? 100), 0) / Math.max(1, room.on))
      : 0;
    const pctNode = el("span", { className: "holo-bulb-pct", text: isOn ? `${roomPct}%` : "OFF" });
    const bulbBtn = el("button", {
      type: "button", className: "holo-floating-bulb" + (isOn ? " is-lit" : ""),
      onClick: () => { const f = room.lights[0]; if (f) setMobileLight(f, { power: !isOn }); },
    });
    const ring = el("span", { className: "holo-bulb-glow-ring" });
    ring.append(createPhotonicBulbSvg(isOn, 30));
    bulbBtn.append(ring, el("div", { className: "holo-bulb-meta" },
      el("span", { className: "holo-bulb-room", text: `${room.name} (${room.on}/${room.count})` }),
      pctNode
    ));

    const row = el("div", { className: "holo-room-row" },
      el("div", { className: "section-header" },
        bulbBtn,
        el("button", { type: "button", className: "holo-chip", text: "Fixtures ›", onClick: () => { terminal.room = room.id ?? room.name; render(); } })
      )
    );
    const dimmable = room.lights.find(l => l.can_dim);
    if (dimmable) {
      row.append(el("input", {
        type: "range", min: 0, max: 100, value: roomPct, className: "holo-plasma-slider",
        disabled: offline || !!terminal.lightBusy,
        onInput: e => { const v = Number(e.target.value); pctNode.textContent = v > 0 ? `${v}%` : "OFF"; },
        onChange: e => { const v = Number(e.target.value); setMobileLight(dimmable, v <= 0 ? { power: false } : { brightness: v }); },
      }));
    }
    roomList.append(row);
  }

  stack.append(reactorStage, blueprint, roomList);
  return stack;
}

/* =========================================================================
 * 3. CLOCK STUDIO — 2100 HOLOGRAPHIC ASTROLABE & CURVED TIME DIAL
 * ========================================================================= */
function createAstrolabeSvg(progress = 0.68, satelliteText = "") {
  const kids = [
    svgEl("ellipse", { cx: 145, cy: 118, rx: 128, ry: 88, fill: "none", stroke: "var(--hz-glacier)", "stroke-opacity": "0.35", "stroke-width": "1.2", transform: "rotate(-14 145 118)" }),
    svgEl("ellipse", { cx: 145, cy: 118, rx: 112, ry: 76, fill: "none", stroke: "var(--hz-champagne)", "stroke-opacity": "0.55", "stroke-width": "2.2", "stroke-dasharray": `${Math.round(progress * 540)} 600`, transform: "rotate(-14 145 118)" }),
    svgEl("ellipse", { cx: 145, cy: 118, rx: 94, ry: 64, fill: "none", stroke: "var(--hz-violet)", "stroke-opacity": "0.45", "stroke-width": "1.4", "stroke-dasharray": "6 6", transform: "rotate(-14 145 118)" }),
    svgEl("circle", { cx: 145, cy: 118, r: 66, fill: "rgba(4,10,20,0.52)", stroke: "var(--hz-glacier)", "stroke-opacity": "0.32", "stroke-width": "1.2" }),
  ];
  if (satelliteText) {
    kids.push(
      svgEl("ellipse", { cx: 222, cy: 184, rx: 46, ry: 22, fill: "rgba(4,10,20,0.72)", stroke: "var(--hz-glacier)", "stroke-width": "1.3", transform: "rotate(-14 222 184)" }),
      svgEl("text", { x: 222, y: 188, "text-anchor": "middle", fill: "var(--hz-champagne)", "font-size": "11", "font-weight": "700" }, [document.createTextNode(satelliteText)])
    );
  }
  return svgEl("svg", { viewBox: "0 0 290 236", className: "holo-astrolabe-svg", "aria-hidden": "true" }, kids);
}

export function renderHorizonClock(ctx) {
  const { el, render } = ctx;
  const tabs = el("div", { className: "holo-tabs" },
    ...[["clock", "Clock"], ["timers", "Timers"], ["alarms", "Alarms"], ["stopwatch", "Stopwatch"]].map(([k, lbl]) =>
      el("button", { type: "button", className: "holo-tab", "aria-pressed": String(hzState.clockTab === k), text: lbl, onClick: () => { hzState.clockTab = k; render(); } })
    )
  );
  const stack = el("div", { className: "terminal-deck holo-stack" }, tabs);
  const now = new Date();

  if (hzState.clockTab === "clock") {
    const astro = el("section", { className: "holo-astrolabe-stage" });
    astro.append(
      createAstrolabeSvg((now.getSeconds() + 1) / 60),
      el("div", { className: "holo-astrolabe-center" },
        el("div", { id: "hz-clock-big", className: "holo-astro-time", text: formatHzTime(now) }),
        el("div", { id: "hz-clock-sec", className: "holo-astro-sub", text: formatHzDate(now) })
      )
    );
    stack.append(
      astro,
      el("button", { type: "button", className: "btn btn-primary btn-block", text: "Launch Ambient Art Clock", onClick: openAmbientOverlay })
    );
    return stack;
  }

  if (hzState.clockTab === "timers") {
    const nt = hzState.newTimer;
    const primary = hzState.timers[0];
    const secondary = hzState.timers[1];
    const pRem = primary ? timerRemainingSec(primary) : (nt.h * 3600 + nt.m * 60 + nt.s);
    const pProg = primary ? Math.max(0.05, pRem / Math.max(1, primary.totalSec)) : 0.72;
    const satText = secondary ? `${formatDuration(timerRemainingSec(secondary))} · ${secondary.label.slice(0, 7).toUpperCase()}` : "";

    const astro = el("section", { className: "holo-astrolabe-stage" });
    astro.append(
      createAstrolabeSvg(pProg, satText),
      el("div", { className: "holo-astrolabe-center" },
        el("div", { id: primary ? `hz-timer-rem-${primary.id}` : "hz-timer-preview", className: "holo-astro-time", text: formatDuration(pRem) }),
        el("div", { className: "holo-astro-sub", text: primary ? primary.label.toUpperCase() : "READY TO LAUNCH" })
      )
    );

    const dialCol = (unit, val, max, field) => el("div", { className: "holo-dial-col" },
      el("button", { type: "button", className: "holo-dial-btn", text: "▲", onClick: () => { nt[field] = (nt[field] + 1) % (max + 1); render(); } }),
      el("span", { className: "holo-dial-val", text: `${String(nt[field]).padStart(2, "0")}${unit}` }),
      el("button", { type: "button", className: "holo-dial-btn", text: "▼", onClick: () => { nt[field] = (nt[field] + max) % (max + 1); render(); } })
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
      astro,
      el("div", { className: "holo-arc-picker" },
        dialCol("h", nt.h, 23, "h"),
        dialCol("m", nt.m, 59, "m"),
        dialCol("s", nt.s, 59, "s")
      ),
      el("div", { className: "holo-node-row" },
        ...[5, 10, 15, 25].map(min => el("button", {
          type: "button", className: "holo-dur-node", text: `${min}m`,
          onClick: () => { nt.h = 0; nt.m = min; nt.s = 0; render(); },
        }))
      ),
      el("button", { type: "button", className: "holo-start-ring", text: "START", onClick: startTimer })
    );

    if (hzState.timers.length) {
      for (const t of hzState.timers) {
        stack.append(
          el("div", { className: "holo-room-row" },
            el("div", { className: "section-header" },
              el("div", {}, el("strong", { text: t.label }), el("div", { className: "muted-copy", text: t.running ? "Active" : "Paused" })),
              el("div", { className: "btn-row" },
                el("button", {
                  type: "button", className: "holo-chip", text: t.running ? "Pause" : "Resume",
                  onClick: () => {
                    if (t.running) { t.remainingSec = timerRemainingSec(t); t.running = false; }
                    else if (t.remainingSec > 0) { t.running = true; t.endsAt = Date.now() + t.remainingSec * 1000; }
                    saveTimers(); render();
                  },
                }),
                el("button", { type: "button", className: "holo-chip", text: "✕", onClick: () => { hzState.timers = hzState.timers.filter(x => x.id !== t.id); saveTimers(); render(); } })
              )
            )
          )
        );
      }
    }
    return stack;
  }

  if (hzState.clockTab === "alarms") {
    const na = hzState.newAlarm;
    const days = ["S", "M", "T", "W", "T", "F", "S"];
    stack.append(
      el("div", { className: "holo-arc-picker" },
        el("div", { className: "holo-dial-col" },
          el("button", { type: "button", className: "holo-dial-btn", text: "▲", onClick: () => { na.h = (na.h + 1) % 24; render(); } }),
          el("span", { className: "holo-dial-val", text: String(hzState.prefs.clock24h ? na.h : (na.h % 12 || 12)).padStart(2, "0") }),
          el("button", { type: "button", className: "holo-dial-btn", text: "▼", onClick: () => { na.h = (na.h + 23) % 24; render(); } })
        ),
        el("div", { className: "holo-dial-col" },
          el("button", { type: "button", className: "holo-dial-btn", text: "▲", onClick: () => { na.m = (na.m + 5) % 60; render(); } }),
          el("span", { className: "holo-dial-val", text: String(na.m).padStart(2, "0") }),
          el("button", { type: "button", className: "holo-dial-btn", text: "▼", onClick: () => { na.m = (na.m + 55) % 60; render(); } })
        ),
        el("div", { className: "holo-dial-col" },
          el("button", { type: "button", className: "holo-dial-btn", text: "⇅", onClick: () => { na.h = (na.h + 12) % 24; render(); } }),
          el("span", { className: "holo-dial-val", text: na.h >= 12 ? "PM" : "AM" })
        )
      ),
      el("div", { className: "holo-weekday-row" },
        ...days.map((d, i) => el("button", {
          type: "button", className: "holo-day-ring", "aria-pressed": String(na.days.includes(i)), text: d,
          onClick: () => { na.days = na.days.includes(i) ? na.days.filter(x => x !== i) : [...na.days, i].sort(); render(); },
        }))
      ),
      el("button", {
        type: "button", className: "btn btn-primary btn-block", text: "Add Alarm",
        onClick: () => { hzState.alarms.push({ id: "alm_" + Date.now(), label: na.label, hour: na.h, minute: na.m, days: [...na.days], enabled: true }); saveAlarms(); render(); },
      })
    );
    for (const a of hzState.alarms) {
      const dummy = new Date(); dummy.setHours(a.hour, a.minute, 0, 0);
      stack.append(
        el("div", { className: "holo-room-row" },
          el("div", { className: "section-header" },
            el("div", {}, el("strong", { className: "section-title", text: formatHzTime(dummy) }), el("div", { className: "muted-copy", text: `${a.label} · ${a.days.map(i => days[i]).join(" ") || "Once"}` })),
            el("div", { className: "btn-row" },
              el("button", { type: "button", className: "holo-chip" + (a.enabled ? " active" : ""), text: a.enabled ? "ON" : "OFF", onClick: () => { a.enabled = !a.enabled; saveAlarms(); render(); } }),
              el("button", { type: "button", className: "holo-chip", text: "✕", onClick: () => { hzState.alarms = hzState.alarms.filter(x => x.id !== a.id); saveAlarms(); render(); } })
            )
          )
        )
      );
    }
    return stack;
  }

  // Stopwatch
  const sw = hzState.stopwatch;
  const curMs = sw.running ? sw.elapsedMs + (Date.now() - sw.startedAt) : sw.elapsedMs;
  const astro = el("section", { className: "holo-astrolabe-stage" });
  astro.append(
    createAstrolabeSvg(((curMs / 1000) % 60) / 60),
    el("div", { className: "holo-astrolabe-center" },
      el("div", { id: "hz-stopwatch-val", className: "holo-astro-time", text: formatStopwatch(curMs) }),
      el("div", { className: "holo-astro-sub", text: "CHRONOGRAPH" })
    )
  );
  stack.append(
    astro,
    el("div", { className: "holo-node-row" },
      el("button", { type: "button", className: "holo-dur-node", text: "Lap", disabled: !sw.running, onClick: () => { sw.laps.unshift(formatStopwatch(sw.elapsedMs + (Date.now() - sw.startedAt))); render(); } }),
      el("button", {
        type: "button", className: "holo-start-ring", text: sw.running ? "PAUSE" : "START",
        onClick: () => {
          if (sw.running) { sw.elapsedMs += Date.now() - sw.startedAt; sw.running = false; }
          else { sw.startedAt = Date.now(); sw.running = true; }
          render();
        },
      }),
      el("button", { type: "button", className: "holo-dur-node", text: "Reset", onClick: () => { sw.running = false; sw.elapsedMs = 0; sw.laps = []; render(); } })
    ),
    ...sw.laps.map((lap, idx) => el("div", { className: "terminal-system-row" }, el("span", { text: `Lap ${sw.laps.length - idx}` }), el("strong", { text: lap })))
  );
  return stack;
}

/* =========================================================================
 * 4. ENTERTAINMENT — 2100 HOLOGRAPHIC PRISM AUDIO & CINEMA DECK
 * ========================================================================= */
export function renderHorizonEntertainment(ctx) {
  const { el, renderTerminalDownloads, enterTerminal, terminal, render } = ctx;
  const tabs = el("div", { className: "holo-tabs" },
    ...[["cinema", "Cinema"], ["music", "Music"], ["observatory", "Space"], ["downloads", "Transfers"]].map(([k, lbl]) =>
      el("button", {
        type: "button", className: "holo-tab", "aria-pressed": String(hzState.entTab === k), text: lbl,
        onClick: () => {
          hzState.entTab = k;
          if (k === "downloads") enterTerminal("downloads");
          else render();
        },
      })
    )
  );

  if (hzState.entTab === "downloads") {
    return el("div", { className: "terminal-deck holo-stack" }, tabs, renderTerminalDownloads());
  }

  const askAstra = (prompt) => {
    terminal.draft = prompt;
    enterTerminal("voice");
  };

  const prismArt = document.createElement("img");
  prismArt.src = hzState.entTab === "cinema" ? "/ambient/atomic.jpg" : hzState.entTab === "observatory" ? "/ambient/heliopause.jpg" : "/ambient/deepspace.jpg";
  prismArt.alt = "Holographic projection";

  const specCanvas = document.createElement("canvas");
  specCanvas.id = "holo-spectrum-wave";
  specCanvas.className = "holo-spectrum-canvas";
  specCanvas.width = 400;
  specCanvas.height = 80;

  const title = hzState.entTab === "cinema" ? "PLEX CINEMA" : hzState.entTab === "observatory" ? "DEEP-SPACE DECK" : "ASTRA AUDIO DECK";
  const sub = hzState.entTab === "cinema" ? "Household Film & Series Vault" : hzState.entTab === "observatory" ? "Telemetry · APOD · ISS" : "Space Radio · Loveline · Music Assistant";

  return el("div", { className: "terminal-deck holo-stack" },
    tabs,
    el("section", { className: "holo-prism-stage" },
      el("div", { className: "holo-prism-art" }, prismArt),
      el("div", { className: "holo-emitter-ring", "aria-hidden": "true" }),
      specCanvas,
      el("h2", { className: "section-title", text: title }),
      el("p", { className: "muted-copy", text: sub }),
      el("div", { className: "holo-transport-row" },
        el("button", { type: "button", className: "holo-orb-ctrl", "aria-label": "Previous", text: "⏮", onClick: () => askAstra("Previous track") }),
        el("button", { type: "button", className: "holo-orb-ctrl play", "aria-label": "Play or Pause", text: "⏯", onClick: () => askAstra("Play Space Radio") }),
        el("button", { type: "button", className: "holo-orb-ctrl", "aria-label": "Next", text: "⏭", onClick: () => askAstra("Next track") })
      )
    ),
    el("div", { className: "holo-hex-grid" },
      el("button", { type: "button", className: "holo-hex-pod", onClick: () => askAstra("Play Space Radio") },
        el("span", { text: "📡" }), el("strong", { text: "Space Radio" })),
      el("button", { type: "button", className: "holo-hex-pod", onClick: () => askAstra("What are the recently added movies on Plex?") },
        el("span", { text: "🎬" }), el("strong", { text: "Plex Cinema" })),
      el("button", { type: "button", className: "holo-hex-pod", onClick: () => askAstra("Play Loveline") },
        el("span", { text: "♡" }), el("strong", { text: "Loveline" })),
      el("button", { type: "button", className: "holo-hex-pod", onClick: () => { hzState.entTab = "downloads"; enterTerminal("downloads"); } },
        el("span", { text: "⇅" }), el("strong", { text: "Transfers" }))
    )
  );
}

/* =========================================================================
 * 5. RELAY INTERCOM, APPLICATIONS HUB & SETTINGS
 * ========================================================================= */
export function renderHorizonRelay(ctx) {
  const { el, render } = ctx;
  const targets = ["ATLAS", "SOVEREIGN", "ALL ROOMS"];
  return el("div", { className: "terminal-deck holo-stack" },
    el("div", { className: "holo-core-stage" },
      el("span", { className: "micro-label", text: "RELAY // INSTANT INTERCOM" }),
      el("h2", { className: "section-title", text: `CHANNEL: ${hzState.relayTarget}` }),
      el("div", { className: "btn-row" },
        ...targets.map(t => el("button", {
          type: "button", className: "holo-chip" + (hzState.relayTarget === t ? " active" : ""), text: t,
          onClick: () => { hzState.relayTarget = t; render(); },
        }))
      ),
      el("button", {
        type: "button",
        className: "hz-ptt-massive" + (hzState.relayTransmitting ? " transmitting" : ""),
        "aria-pressed": String(hzState.relayTransmitting),
        onPointerDown: () => { hzState.relayTransmitting = true; render(); },
        onPointerUp: () => { hzState.relayTransmitting = false; render(); },
        onPointerCancel: () => { hzState.relayTransmitting = false; render(); },
      },
        el("span", { text: "🎙" }),
        el("span", { text: hzState.relayTransmitting ? "TRANSMITTING" : "HOLD TO TALK" })
      ),
      el("p", { className: "muted-copy", text: hzState.relayTransmitting ? `Transmitting to ${hzState.relayTarget}…` : "Recipient mic stays private until TALK is held." })
    )
  );
}

export function renderHorizonApps(ctx) {
  const { el, enterTerminal, state, render } = ctx;
  const apps = [
    { icon: "◷", title: "Clock Studio", go: () => enterTerminal("clock") },
    { icon: "✦", title: "Ambient Art", go: openAmbientOverlay },
    { icon: "🎙", title: "RELAY", go: () => enterTerminal("relay") },
    { icon: "▣", title: "Cameras", go: () => { hzState.envTab = "cameras"; enterTerminal("lighting"); } },
    { icon: "⇅", title: "Transfers", go: () => { hzState.entTab = "downloads"; enterTerminal("downloads"); } },
    { icon: "📅", title: "Agenda & School", go: () => { ctx.terminal.draft = "What is on my calendar and what is Jensen's school lunch today?"; enterTerminal("voice"); } },
    { icon: "⚙", title: "Settings", go: () => enterTerminal("settings") },
    { icon: "◈", title: "NEXUS", go: () => { state.mode = "nexus"; render(); } },
  ];
  return el("div", { className: "terminal-deck holo-stack" },
    el("span", { className: "micro-label", text: "ASTRA 2100 // APPLICATIONS" }),
    el("div", { className: "holo-hex-grid" },
      ...apps.map(a => el("button", { type: "button", className: "holo-hex-pod", onClick: a.go },
        el("span", { text: a.icon }), el("strong", { text: a.title })))
    )
  );
}

export function renderHorizonSettings(ctx) {
  const { el, renderRoomSettings, handleLogout, state, render } = ctx;
  const p = hzState.prefs;

  return el("div", { className: "terminal-deck holo-stack" },
    el("section", { className: "panel-card" },
      el("span", { className: "micro-label", text: "DEVICE IDENTITY · TOP RIBBON" }),
      el("label", { className: "field-group" },
        el("span", { className: "muted-copy", text: "Terminal Name" }),
        el("input", {
          type: "text", className: "terminal-input", maxlength: 20, value: p.deviceName, placeholder: "VANGUARD",
          onInput: e => { p.deviceName = e.target.value; saveHzPrefs(); },
        })
      ),
      el("div", { className: "btn-row" },
        ...["Family", "Adult"].map(prof => el("button", {
          type: "button", className: "holo-chip" + (p.profile === prof ? " active" : ""), text: prof,
          onClick: () => { p.profile = prof; saveHzPrefs(); render(); },
        }))
      )
    ),
    el("section", { className: "panel-card" },
      el("span", { className: "micro-label", text: "8 HORIZON THEMES" }),
      el("div", { className: "hz-theme-grid" },
        ...HORIZON_THEMES.map(t => el("button", {
          type: "button", className: "hz-theme-card", "aria-pressed": String(p.theme === t.key),
          onClick: () => { p.theme = t.key; saveHzPrefs(); render(); },
        },
          el("span", { className: `hz-theme-bar swatch-${t.key}` }),
          el("strong", { text: t.label }),
          el("span", { className: "muted-copy", text: t.sub })
        ))
      )
    ),
    el("section", { className: "panel-card" },
      el("span", { className: "micro-label", text: "CLOCK & MOTION" }),
      el("div", { className: "btn-row" },
        el("button", { type: "button", className: "holo-chip" + (!p.clock24h ? " active" : ""), text: "12h (AM/PM)", onClick: () => { p.clock24h = false; saveHzPrefs(); render(); } }),
        el("button", { type: "button", className: "holo-chip" + (p.clock24h ? " active" : ""), text: "24h", onClick: () => { p.clock24h = true; saveHzPrefs(); render(); } }),
        el("button", { type: "button", className: "holo-chip" + (p.reducedMotion ? " active" : ""), text: p.reducedMotion ? "Motion: Reduced" : "Motion: Full", onClick: () => { p.reducedMotion = !p.reducedMotion; saveHzPrefs(); render(); } })
      )
    ),
    el("section", { className: "panel-card" },
      el("span", { className: "micro-label", text: "AMBIENT ART CLOCK" }),
      el("button", { type: "button", className: "btn btn-primary btn-block", text: "Start Ambient Clock Now", onClick: openAmbientOverlay }),
      el("div", { className: "btn-row" },
        el("button", { type: "button", className: "holo-chip" + (p.ambientEnabled ? " active" : ""), text: p.ambientEnabled ? `Auto: ${p.ambientTimeoutMin}m` : "Auto: OFF", onClick: () => { p.ambientEnabled = !p.ambientEnabled; saveHzPrefs(); render(); } }),
        el("button", { type: "button", className: "holo-chip" + (p.ambientShowSeconds ? " active" : ""), text: p.ambientShowSeconds ? "Seconds: ON" : "Seconds: OFF", onClick: () => { p.ambientShowSeconds = !p.ambientShowSeconds; saveHzPrefs(); render(); } }),
        el("button", { type: "button", className: "holo-chip" + (p.ambientNightDim ? " active" : ""), text: p.ambientNightDim ? "Night Dim: ON" : "Night Dim: OFF", onClick: () => { p.ambientNightDim = !p.ambientNightDim; saveHzPrefs(); render(); } })
      ),
      el("div", { className: "hz-art-grid" },
        ...AMBIENT_ARTWORKS.map(art => {
          const btn = el("button", { type: "button", className: "hz-art-card", "aria-pressed": String(p.ambientArt === art.key), onClick: () => { p.ambientArt = art.key; saveHzPrefs(); render(); } });
          const img = document.createElement("img");
          img.src = art.src; img.alt = art.label; img.loading = "lazy";
          btn.append(img, el("span", { className: "hz-art-label", text: art.label }));
          return btn;
        })
      )
    ),
    renderRoomSettings(),
    el("section", { className: "panel-card" },
      el("div", { className: "btn-row" },
        el("button", { type: "button", className: "btn", text: "Push Alerts", onClick: () => { state.mode = "nexus"; state.nexusTab = "alerts"; render(); } }),
        el("button", { type: "button", className: "btn", text: "Sign Out", onClick: handleLogout })
      )
    )
  );
}
