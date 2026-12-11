/* ASTRA MOBILE — YEAR 2100 HOLOGRAPHIC OS (Full Feature Parity)
 * Pure 2100 light-field UI for iPhone 16 Pro & Apple Room Terminals.
 * Real HLS Cameras, All-Cameras view, Plex Library & Video Playback,
 * Loveline & Space Radio Audio Streaming, Real RELAY Push-to-Talk Intercom,
 * Home Assistant 2051 Photonic Deck, Clock Studio, Ambient Art & Full Settings.
 */

import {
  bulbSvg,
  dockIcon,
  createIsometricHouseSvg,
  drawNeuralCore,
  drawRelaySonar,
  drawPhotonicReactor,
  drawAstrolabe,
  drawPlasmaWave,
} from "./visuals.js";
import {
  getDeviceHex,
  bridgeUrl,
  bridgeGet,
  bridgePost,
  getAudioPlayer,
  playAudioStream,
  stopAudioStream,
  mountCameraVideo,
  resetCameraVideo,
  startRelayMic,
  stopRelayMic,
} from "./media_bridge.js";

const STORAGE_PREFS = "astra_mobile_2100_prefs_v1";
const STORAGE_TIMERS = "astra_mobile_2100_timers_v1";
const STORAGE_ALARMS = "astra_mobile_2100_alarms_v1";
const STORAGE_CAM = "astra_mobile_default_camera_v1";
const STORAGE_SENTINEL = "astra_mobile_sentinel_v1";
const STORAGE_SUB = "astra_mobile_subscription_id";
const terminalApi = "/mobile-api/terminal";

const THEMES = [
  { key: "obsidian", label: "Horizon Obsidian", sub: "Cyan & Gold", meta: "#02060D" },
  { key: "amber", label: "Starship Amber", sub: "Copper & Solar", meta: "#100703" },
  { key: "midnight", label: "Midnight Minimal", sub: "Deep Violet", meta: "#060311" },
  { key: "daylight", label: "Daylight Contrast", sub: "Luminous Light", meta: "#EDF3F9" },
  { key: "emerald", label: "Matrix Phosphor", sub: "Bio-Jade", meta: "#020A06" },
  { key: "crimson", label: "Red Alert", sub: "Tactical Crimson", meta: "#100306" },
  { key: "synthwave", label: "Outrun 1984", sub: "Magenta & Cyan", meta: "#0B0318" },
  { key: "nordic", label: "Arctic Frost", sub: "Glacial Mint", meta: "#101A26" },
];

const ARTWORKS = [
  { key: "atomic", label: "Atomic Age", src: "/ambient/atomic.jpg" },
  { key: "deepspace", label: "Deep Space", src: "/ambient/deepspace.jpg" },
  { key: "chronograph", label: "Chronograph", src: "/ambient/chronograph.jpg" },
  { key: "heliopause", label: "Heliopause", src: "/ambient/heliopause.jpg" },
  { key: "minimal", label: "Minimal", src: "/ambient/minimal.jpg" },
];

function loadJson(key, fallback) {
  try {
    const raw = localStorage.getItem(key);
    return raw ? JSON.parse(raw) : fallback;
  } catch (_) {
    return fallback;
  }
}

function saveJson(key, val) {
  try { localStorage.setItem(key, JSON.stringify(val)); } catch (_) {}
}

const state = {
  authenticated: false,
  csrfToken: "",
  mode: "terminal",
  terminalScreen: "command",
  nexusTab: "home",
  offline: !navigator.onLine,
  health: null,
  incidents: [],
  loginError: "",
  loginBusy: false,
  subscriptionId: localStorage.getItem(STORAGE_SUB) || "",
  prefs: {
    deviceName: "VANGUARD",
    roomName: "Mobile Terminal",
    profile: "Family",
    theme: "obsidian",
    homeLayout: "guardian",
    clock24h: false,
    reducedMotion: false,
    wake: true,
    volume: 85,
    cameraDefaultMuted: true,
    relayInstant: true,
    ambientEnabled: false,
    ambientTimeoutMin: 5,
    ambientArt: "atomic",
    ambientShowSeconds: false,
    ambientShowDate: true,
    ambientNightDim: false,
    ...loadJson(STORAGE_PREFS, {}),
  },
  home: null,
  room: null,
  lightBusy: false,
  cameras: [],
  defaultCamera: localStorage.getItem(STORAGE_CAM) || "",
  activeCameraId: "",
  cameraUrl: "",
  cameraMuted: true,
  cameraLoading: false,
  cameraError: "",
  sentinel: {
    armed: false,
    entity: "",
    status: "disarmed",
    takeover: false,
    ...loadJson(STORAGE_SENTINEL, {}),
  },
  envTab: "lights",
  entTab: "music",
  clockTab: "timers",
  // Real Plex state
  plex: { loaded: false, loading: false, sections: [], items: [], continueList: [], query: "", activeSection: "", playingUrl: "", playingTitle: "", error: "" },
  // Real Loveline / Audio state
  audio: { source: "", title: "SOLARIS ECHO", sub: "Space Radio · Loveline · Audio", playing: false, lovelineStatus: null, error: "" },
  // Real RELAY state
  relay: { peers: [], targetId: "", targetName: "ATLAS", live: false, status: "Ready — hold TALK to transmit", sid: "" },
  // Real Downloads state
  downloads: null,
  turns: [],
  draft: "",
  thinking: false,
  timers: Array.isArray(loadJson(STORAGE_TIMERS, [])) ? loadJson(STORAGE_TIMERS, []) : [],
  alarms: Array.isArray(loadJson(STORAGE_ALARMS, [])) ? loadJson(STORAGE_ALARMS, []) : [
    { id: "alm_1", label: "Morning Wake", hour: 6, minute: 45, days: [1, 2, 3, 4, 5], enabled: true },
  ],
  newTimer: { h: 0, m: 10, s: 0, label: "" },
  newAlarm: { h: 7, m: 0, label: "Morning", days: [1, 2, 3, 4, 5] },
  stopwatch: { running: false, elapsedMs: 0, startedAt: 0, laps: [] },
  ambientOpen: false,
  wakeLock: null,
};

const isPreview = () => (location.hostname === "127.0.0.1" || location.hostname === "localhost")
  && new URLSearchParams(location.search).get("preview") === "1";

/* ---------- DOM & Format Helpers ---------- */
function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "className") node.className = v;
    else if (k === "text") node.textContent = String(v);
    else if (k.startsWith("on") && typeof v === "function") node.addEventListener(k.slice(2).toLowerCase(), v);
    else if (k === "value") node.value = String(v);
    else if (k === "disabled" && v === true) node.disabled = true;
    else node.setAttribute(k, String(v));
  }
  for (const child of children.flat()) {
    if (child === null || child === undefined || child === false) continue;
    node.append(typeof child === "string" ? document.createTextNode(child) : child);
  }
  return node;
}

function fmtClock(date = new Date(), secs = false) {
  const h24 = date.getHours();
  const m = String(date.getMinutes()).padStart(2, "0");
  const s = String(date.getSeconds()).padStart(2, "0");
  if (state.prefs.clock24h) return secs ? `${String(h24).padStart(2, "0")}:${m}:${s}` : `${String(h24).padStart(2, "0")}:${m}`;
  const ap = h24 >= 12 ? "PM" : "AM";
  const h12 = h24 % 12 || 12;
  return secs ? `${h12}:${m}:${s} ${ap}` : `${h12}:${m} ${ap}`;
}

function fmtDate(d = new Date()) {
  try { return d.toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric" }); }
  catch (_) { return d.toDateString(); }
}

function fmtDur(sec) {
  const s = Math.max(0, Math.ceil(sec));
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), r = s % 60;
  return h > 0
    ? `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}`
    : `${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}`;
}

function fmtSw(ms) {
  const t = Math.floor(ms / 1000);
  return `${String(Math.floor(t / 60)).padStart(2, "0")}:${String(t % 60).padStart(2, "0")}.${String(Math.floor((ms % 1000) / 10)).padStart(2, "0")}`;
}

function timerRem(t) {
  return t.running ? Math.max(0, (t.endsAt - Date.now()) / 1000) : Math.max(0, t.remainingSec);
}

function applyTheme() {
  document.body.className = state.authenticated && state.mode === "nexus" ? "mode-nexus" : "mode-terminal";
  document.body.dataset.theme = state.prefs.theme || "obsidian";
  document.body.classList.toggle("reduced-motion", Boolean(state.prefs.reducedMotion));
  const meta = document.querySelector('meta[name="theme-color"]');
  const th = THEMES.find(x => x.key === state.prefs.theme) || THEMES[0];
  if (meta) meta.setAttribute("content", th.meta);
  const pill = document.getElementById("device-name-pill");
  if (pill) pill.textContent = (state.prefs.deviceName || "VANGUARD").trim().toUpperCase();
}

function savePrefs() {
  saveJson(STORAGE_PREFS, state.prefs);
  applyTheme();
  syncWakeLock();
}

async function syncWakeLock() {
  if (!("wakeLock" in navigator)) return;
  try {
    if (state.authenticated && state.prefs.wake && document.visibilityState === "visible") {
      if (!state.wakeLock) state.wakeLock = await navigator.wakeLock.request("screen");
    } else if (state.wakeLock) {
      await state.wakeLock.release();
      state.wakeLock = null;
    }
  } catch (_) {}
}

/* ---------- API Layer ---------- */
async function apiGet(path) {
  const res = await fetch(path, { credentials: "same-origin", cache: "no-store" });
  const data = await res.json().catch(() => ({}));
  return { ok: res.ok, status: res.status, data };
}

async function apiPost(path, body, csrf = true) {
  const headers = { "Content-Type": "application/json" };
  if (csrf && state.csrfToken) headers["X-CSRF-Token"] = state.csrfToken;
  const res = await fetch(path, { method: "POST", credentials: "same-origin", headers, body: JSON.stringify(body || {}) });
  const data = await res.json().catch(() => ({}));
  return { ok: res.ok, status: res.status, data };
}

async function checkSession() {
  if (isPreview()) {
    state.authenticated = true;
    state.health = { core: "online", data_state: "current" };
    state.home = {
      areas: [
        { id: "living", name: "Living Room", on: 2, count: 3, lights: [
          { entity_id: "light.living_arc", name: "Arc Floor Lamp", state: "on", brightness_percent: 82, can_dim: true, available: true },
          { entity_id: "light.living_sofa", name: "Sofa Accent", state: "on", brightness_percent: 64, can_dim: true, available: true },
          { entity_id: "light.living_main", name: "Overhead", state: "off", brightness_percent: 0, can_dim: true, available: true },
        ] },
        { id: "kitchen", name: "Kitchen", on: 2, count: 2, lights: [
          { entity_id: "light.kitchen_island", name: "Island Pendants", state: "on", brightness_percent: 73, can_dim: true, available: true },
          { entity_id: "light.kitchen_sink", name: "Counter Glow", state: "on", brightness_percent: 60, can_dim: true, available: true },
        ] },
        { id: "bedroom", name: "Bedroom", on: 1, count: 2, lights: [
          { entity_id: "light.bed_lamp", name: "Bedside Halo", state: "on", brightness_percent: 38, can_dim: true, available: true },
          { entity_id: "light.bed_main", name: "Ceiling", state: "off", brightness_percent: 0, can_dim: true, available: true },
        ] },
      ],
    };
    state.timers = [
      { id: "tmr_pasta", label: "Pasta Timer", totalSec: 600, remainingSec: 258, running: true, endsAt: Date.now() + 258000 },
      { id: "tmr_laundry", label: "Laundry", totalSec: 1800, remainingSec: 1720, running: true, endsAt: Date.now() + 1720000 },
    ];
    return true;
  }
  try {
    const res = await apiGet("/mobile-api/session");
    if (res.ok && res.data.authenticated) {
      state.authenticated = true;
      state.csrfToken = res.data.csrf_token || "";
      state.cameraMuted = state.prefs.cameraDefaultMuted !== false;
      return true;
    }
  } catch (_) {
    state.offline = true;
  }
  state.authenticated = false;
  return false;
}

async function refreshAll() {
  if (!state.authenticated || isPreview()) return;
  try {
    const [h, inc, home, cams] = await Promise.all([
      apiGet("/mobile-api/health"),
      apiGet("/mobile-api/incidents"),
      apiGet(terminalApi + "/home"),
      apiGet(terminalApi + "/cameras"),
    ]);
    if (h.ok) state.health = h.data;
    if (inc.ok) state.incidents = inc.data.incidents || [];
    if (home.ok && home.data?.areas) state.home = home.data;
    if (cams.ok && Array.isArray(cams.data?.cameras)) {
      // Deduplicate dead _hd_stream/_sd_stream aliases
      state.cameras = cams.data.cameras.filter(c => c.stream !== false && !/_(?:hd|sd)_stream$/i.test(c.id || ""));
      if (!state.cameras.length) state.cameras = cams.data.cameras;
      const desired = state.cameras.find(c => c.id === state.defaultCamera) || state.cameras[0];
      if (desired && (!state.cameraUrl || state.activeCameraId !== desired.id)) {
        openCameraStream(desired.id);
      }
    }
    state.offline = false;
    render();
  } catch (_) {
    state.offline = true;
    render();
  }
}

async function openCameraStream(entityId) {
  if (!entityId || isPreview() || state.cameraLoading) return;
  state.activeCameraId = entityId;
  state.defaultCamera = entityId;
  state.cameraLoading = true;
  state.cameraError = "";
  try { localStorage.setItem(STORAGE_CAM, entityId); } catch (_) {}
  try {
    const res = await apiPost(terminalApi + "/camera/play", { entity: entityId, device: getDeviceHex() });
    if (res.ok && res.data?.path) {
      state.cameraUrl = res.data.path;
      state.cameraError = "";
    } else {
      state.cameraError = res.data?.error || "Camera stream unavailable";
    }
  } catch (_) {
    state.cameraError = "Camera stream failed";
  } finally {
    state.cameraLoading = false;
    render();
  }
}

async function setLight(entityId, change) {
  if (state.lightBusy) return;
  if (isPreview()) {
    for (const a of state.home?.areas || []) {
      for (const l of a.lights || []) {
        if (l.entity_id === entityId) {
          if (change.power !== undefined) l.state = change.power ? "on" : "off";
          if (change.brightness !== undefined) { l.state = "on"; l.brightness_percent = change.brightness; }
        }
      }
      a.on = a.lights.filter(l => l.state === "on").length;
    }
    render();
    return;
  }
  state.lightBusy = true;
  try {
    await apiPost(terminalApi + "/light", { entity_id: entityId, ...change });
    const home = await apiGet(terminalApi + "/home");
    if (home.ok && home.data?.areas) state.home = home.data;
  } finally {
    state.lightBusy = false;
    render();
  }
}

async function loadDownloads() {
  if (isPreview()) return;
  const res = await apiGet(terminalApi + "/downloads");
  if (res.ok) { state.downloads = res.data; render(); }
}

async function loadPlex(force = false) {
  if (isPreview() || (state.plex.loaded && !force) || state.plex.loading) return;
  state.plex.loading = true; state.plex.error = ""; render();
  try {
    const [ov, cont] = await Promise.all([
      bridgeGet("v1/media/plex", state.prefs.deviceName),
      bridgeGet("v1/media/plex/continue", state.prefs.deviceName),
    ]);
    if (ov.ok) {
      state.plex.sections = ov.data.sections || ov.data.libraries || [];
      state.plex.items = ov.data.recent || ov.data.items || [];
      state.plex.loaded = true;
    } else {
      state.plex.error = "Plex bridge unavailable — deploy updated Core & FILES bridge.";
    }
    if (cont.ok) state.plex.continueList = cont.data.items || cont.data.continue || [];
  } catch (_) {
    state.plex.error = "Unable to reach Plex library.";
  } finally {
    state.plex.loading = false;
    render();
  }
}

async function browsePlexSection(sec) {
  if (isPreview()) return;
  state.plex.loading = true; state.plex.activeSection = sec.title || sec.key; render();
  const res = await bridgeGet(`v1/media/plex/browse/${encodeURIComponent(sec.type || "movie")}/${encodeURIComponent(sec.key)}/0`, state.prefs.deviceName);
  if (res.ok) state.plex.items = res.data.items || [];
  state.plex.loading = false;
  render();
}

async function searchPlex(query) {
  if (isPreview() || !query.trim()) return;
  state.plex.loading = true; render();
  const res = await bridgePost("v1/media/plex/search", { query: query.trim() }, state.csrfToken, state.prefs.deviceName);
  if (res.ok) state.plex.items = res.data.items || res.data.results || [];
  state.plex.loading = false;
  render();
}

async function playPlexItem(item) {
  if (isPreview()) return;
  const id = item.id || item.rating_key || item.key;
  if (!id) return;
  stopAudioStream();
  state.audio.playing = false;
  const res = await bridgePost(`v1/media/plex/play/${encodeURIComponent(id)}`, {}, state.csrfToken, state.prefs.deviceName);
  if (res.ok && res.data?.path) {
    state.plex.playingUrl = bridgeUrl(res.data.path);
    state.plex.playingTitle = item.title || "Plex Playback";
    render();
  } else {
    state.plex.error = res.data?.message || "Could not start Plex playback.";
    render();
  }
}

async function startLoveline() {
  state.audio.error = "";
  if (isPreview()) { state.audio.playing = true; state.audio.title = "LOVELINE ARCHIVE"; render(); return; }
  const res = await bridgePost("v1/music/loveline/play", {}, state.csrfToken, state.prefs.deviceName);
  if (res.ok) {
    const st = await bridgeGet("v1/music/loveline/status", state.prefs.deviceName);
    const ep = st.ok ? (st.data?.episode?.title || st.data?.title || "Loveline Stream") : "Loveline Stream";
    const streamPath = res.data?.stream_path || res.data?.path || "v1/media/audio/loveline";
    state.audio.source = "loveline";
    state.audio.title = ep;
    state.audio.sub = "Loveline · Streaming Live";
    state.audio.playing = true;
    await playAudioStream(bridgeUrl(streamPath), state.prefs.volume / 100);
  } else {
    state.audio.error = "Loveline stream unavailable.";
  }
  render();
}

async function startSpaceRadio() {
  state.audio.error = "";
  state.audio.source = "space_radio";
  state.audio.title = "SPACE RADIO";
  state.audio.sub = "Deep-Space Ambient Stream";
  state.audio.playing = true;
  if (!isPreview()) await playAudioStream(bridgeUrl("v1/media/audio/space_radio"), state.prefs.volume / 100);
  render();
}

async function refreshRelayPeers() {
  if (isPreview()) return;
  const res = await bridgePost("v1/relay/state", { sentinel: state.sentinel.armed, busy: false, activity: state.terminalScreen, build: 118 }, state.csrfToken, state.prefs.deviceName);
  if (res.ok && Array.isArray(res.data?.peers)) {
    state.relay.peers = res.data.peers;
    if (!state.relay.targetId && state.relay.peers.length) {
      state.relay.targetId = state.relay.peers[0].id;
      state.relay.targetName = state.relay.peers[0].name;
    }
    render();
  }
}

async function beginRelayPtt() {
  if (state.relay.live) return;
  state.relay.live = true;
  state.relay.status = `Recording for ${state.relay.targetName}…`;
  render();
  if (isPreview()) return;
  try {
    await startRelayMic();
    if (state.relay.targetId) {
      const req = await bridgePost("v1/relay/request", {
        target: state.relay.targetId,
        kind: "intercom",
        instant: Boolean(state.prefs.relayInstant),
      }, state.csrfToken, state.prefs.deviceName);
      if (req.ok && req.data?.id) state.relay.sid = req.data.id;
    }
  } catch (_) {
    state.relay.live = false;
    state.relay.status = "Microphone permission required in Safari.";
    render();
  }
}

async function endRelayPtt() {
  if (!state.relay.live) return;
  state.relay.live = false;
  state.relay.status = `Transmitting audio to ${state.relay.targetName}…`;
  render();
  if (isPreview()) { state.relay.status = "Ready — hold TALK to transmit"; render(); return; }
  const wav = await stopRelayMic();
  if (wav && state.relay.sid) {
    const res = await bridgePost(`v1/relay/session/${encodeURIComponent(state.relay.sid)}/audio`, null, state.csrfToken, state.prefs.deviceName, wav, "audio/wav");
    state.relay.status = res.ok ? `Delivered to ${state.relay.targetName}` : "RELAY delivery failed";
  } else {
    state.relay.status = state.relay.targetId ? "No audio captured" : "Select an online tablet first";
  }
  render();
}

async function toggleSentinel() {
  state.sentinel.armed = !state.sentinel.armed;
  state.sentinel.entity = state.sentinel.entity || state.activeCameraId || state.cameras[0]?.id || "";
  saveJson(STORAGE_SENTINEL, state.sentinel);
  if (state.sentinel.armed && state.sentinel.entity && !isPreview()) {
    apiPost(terminalApi + "/camera/listen", {
      entity: state.sentinel.entity,
      device: getDeviceHex(),
      arm: getDeviceHex(),
      core_session: "",
      ack: "0",
    }).catch(() => {});
  }
  render();
}

/* ---------- Ambient Art Clock ---------- */
function openAmbient() {
  state.ambientOpen = true;
  const ov = document.getElementById("ambient-overlay");
  if (!ov) return;
  const art = ARTWORKS.find(a => a.key === state.prefs.ambientArt) || ARTWORKS[0];
  ov.className = "ambient-overlay" + (state.prefs.ambientNightDim ? " night-dim" : "");
  ov.hidden = false;
  const now = new Date();
  ov.replaceChildren(
    el("img", { src: art.src, alt: art.label }),
    el("div", { className: "ambient-scrim" }),
    el("div", { className: "ambient-center" },
      el("div", { id: "amb-time", className: "ambient-time", text: fmtClock(now, state.prefs.ambientShowSeconds) }),
      el("div", { id: "amb-date", className: "ambient-date", text: state.prefs.ambientShowDate ? fmtDate(now) : "" })
    ),
    el("div", { className: "ambient-hint", text: `${state.prefs.deviceName} · TAP TO WAKE` })
  );
  ov.onclick = () => { state.ambientOpen = false; ov.hidden = true; ov.replaceChildren(); };
}

/* ---------- Screens ---------- */
function renderLogin() {
  let pw = "";
  return el("section", { className: "screen" },
    el("div", { className: "core-hero" },
      el("canvas", { id: "core-canvas", className: "core-canvas", width: 740, height: 348 }),
      el("div", { className: "core-label", text: "ASTRA 2100 · AUTHENTICATION" })
    ),
    el("form", {
      className: "holo-pane",
      onSubmit: async e => {
        e.preventDefault();
        if (!pw || state.loginBusy) return;
        state.loginBusy = true; state.loginError = ""; render();
        const res = await apiPost("/mobile-api/login", { password: pw }, false);
        state.loginBusy = false;
        if (res.ok && res.data?.csrf_token) {
          state.authenticated = true;
          state.csrfToken = res.data.csrf_token;
          await refreshAll();
          syncWakeLock();
        } else {
          state.loginError = "Invalid access passphrase.";
          render();
        }
      },
    },
      el("span", { className: "micro", text: "PRIVATE HOUSEHOLD ACCESS" }),
      el("input", { type: "password", className: "holo-input", placeholder: "Passphrase", autocomplete: "current-password", onInput: e => { pw = e.target.value; } }),
      state.loginError ? el("span", { className: "micro", text: state.loginError }) : null,
      el("button", { type: "submit", className: "holo-btn primary", disabled: state.loginBusy, text: state.loginBusy ? "Verifying…" : "Unlock Terminal" })
    )
  );
}

function buildCameraHoloBox() {
  const camName = state.cameras.find(c => c.id === state.activeCameraId)?.name || "LIVE VIEW";
  const box = el("div", { id: "cam-holo-mount", className: "cam-holo-wrap" },
    !state.cameraUrl ? el("div", { className: "cam-placeholder" },
      el("span", { text: state.cameraLoading ? `CONNECTING ${camName}…` : (state.cameraError || camName) })) : null,
    el("span", { className: "cam-bracket tl" }),
    el("span", { className: "cam-bracket tr" }),
    el("span", { className: "cam-bracket bl" }),
    el("span", { className: "cam-bracket br" }),
    el("div", { className: "cam-hud-top" },
      el("span", { className: "cam-live-tag" }, el("span", { className: "cam-live-dot" }), camName),
      el("button", {
        type: "button", className: "cam-sentinel-tag",
        text: state.sentinel.armed ? "SENTINEL · ARMED" : "SENTINEL",
        onClick: toggleSentinel,
      })
    ),
    el("div", { className: "cam-hud-bottom" },
      el("button", {
        type: "button", className: "cam-hud-btn",
        text: state.cameraMuted ? "🔇 MUTED" : "🔊 AUDIO",
        onClick: () => { state.cameraMuted = !state.cameraMuted; render(); },
      }),
      el("div", { className: "row-wrap" },
        state.cameras.length > 1 ? el("button", {
          type: "button", className: "cam-hud-btn", text: "NEXT ↻",
          onClick: () => {
            const idx = state.cameras.findIndex(c => c.id === state.activeCameraId);
            const next = state.cameras[(idx + 1) % state.cameras.length];
            if (next) { resetCameraVideo(); openCameraStream(next.id); }
          },
        }) : null,
        el("button", {
          type: "button", className: "cam-hud-btn", text: "ALL ⊞",
          onClick: () => { state.envTab = "cameras"; go("lighting"); },
        })
      )
    )
  );
  if (state.cameraUrl) mountCameraVideo(box, state.cameraUrl, state.cameraMuted);
  return box;
}

function renderHome() {
  const rooms = (state.home?.areas || []).filter(r => r.count).slice(0, 2);
  const bulbCol = el("div", { className: "bulb-orbit-col" },
    ...rooms.map((r, idx) => {
      const lit = r.on > 0;
      const pct = lit ? Math.round(r.lights.filter(l => l.state === "on").reduce((s, l) => s + (l.brightness_percent ?? 100), 0) / Math.max(1, r.on)) : 0;
      return el("button", {
        type: "button",
        className: "float-bulb-btn" + (lit ? " is-lit" : "") + (idx === 1 ? " stagger" : ""),
        onClick: () => { if (r.lights[0]) setLight(r.lights[0].entity_id, { power: !lit }); },
      },
        el("span", { className: "bulb-halo" }, bulbSvg(lit, 42)),
        el("div", {},
          el("div", { className: "bulb-room-name", text: r.name }),
          el("div", { className: "bulb-room-pct", text: lit ? `${pct}%` : "OFF" })
        )
      );
    })
  );

  const relayBtn = el("button", {
    type: "button", className: "relay-sonar-btn", "aria-label": "Open RELAY Intercom",
    onClick: () => { go("relay"); refreshRelayPeers(); },
  },
    el("canvas", { id: "relay-sonar", className: "relay-sonar-canvas", width: 236, height: 236 }),
    el("span", { className: "relay-sonar-lbl", text: "RELAY" })
  );

  return el("section", { className: "screen" },
    el("div", { className: "core-hero", role: "button", tabindex: "0", onClick: () => go("voice") },
      el("canvas", { id: "core-canvas", className: "core-canvas", width: 740, height: 348 }),
      el("div", { className: "core-label", text: state.thinking ? "ASTRA · REASONING" : "ASTRA · INTELLIGENCE ACTIVE" })
    ),
    buildCameraHoloBox(),
    el("div", { className: "home-lower-field" }, bulbCol, relayBtn)
  );
}

function renderEnvironment() {
  const tabs = el("div", { className: "beam-tabs" },
    el("button", { type: "button", className: "beam-tab", "aria-pressed": String(state.envTab === "lights"), text: "Photonic Deck", onClick: () => { state.envTab = "lights"; render(); } }),
    el("button", { type: "button", className: "beam-tab", "aria-pressed": String(state.envTab === "cameras"), text: `All Cameras (${state.cameras.length})`, onClick: () => { state.envTab = "cameras"; render(); } })
  );

  if (state.envTab === "cameras") {
    return el("section", { className: "screen" },
      tabs,
      buildCameraHoloBox(),
      el("div", { className: "hex-grid" },
        ...state.cameras.map(c => el("button", {
          type: "button", className: "hex-pod",
          onClick: () => { resetCameraVideo(); openCameraStream(c.id); },
        },
          el("span", { text: c.id === state.activeCameraId ? "●" : "○" }),
          el("div", {}, el("strong", { text: c.name }), el("small", { text: c.id === state.defaultCamera ? "Home Camera" : "Tap to View" }))
        ))
      )
    );
  }

  const rooms = (state.home?.areas || []).filter(r => r.count);
  const allLights = rooms.flatMap(r => r.lights || []);
  const lit = allLights.filter(l => l.state === "on");
  const avg = lit.length ? Math.round(lit.reduce((s, l) => s + (l.brightness_percent ?? 100), 0) / lit.length) : 0;
  const applyAll = async (pct) => {
    for (const l of allLights.slice(0, 6)) await setLight(l.entity_id, pct <= 0 ? { power: false } : { brightness: pct });
  };
  const firstDim = allLights.find(l => l.can_dim);

  return el("section", { className: "screen" },
    tabs,
    el("div", { className: "env-reactor-stage" },
      el("canvas", { id: "reactor-canvas", className: "reactor-canvas", width: 440, height: 412, "data-pct": avg }),
      el("div", { className: "reactor-center-txt" },
        el("span", { className: "reactor-big", text: `${avg}%` }),
        el("span", { className: "reactor-sub", text: `${lit.length} / ${allLights.length} BULBS LIT` })
      ),
      el("button", { type: "button", className: "planet-btn tl", onClick: () => applyAll(0) }, el("span", { className: "planet-sphere ps-off" }), "Blackout"),
      el("button", { type: "button", className: "planet-btn tr", onClick: () => applyAll(18) }, el("span", { className: "planet-sphere ps-night" }), "Night Glow"),
      el("button", { type: "button", className: "planet-btn bl", onClick: () => applyAll(60) }, el("span", { className: "planet-sphere ps-lounge" }), "Lounge"),
      el("button", { type: "button", className: "planet-btn br", onClick: () => applyAll(100) }, el("span", { className: "planet-sphere ps-solar" }), "Solar Max")
    ),
    createIsometricHouseSvg(rooms),
    el("div", { className: "env-bottom-row" },
      el("input", {
        type: "range", min: 0, max: 100, value: avg, className: "plasma-slider", "aria-label": "Master brightness",
        onChange: e => { if (firstDim) setLight(firstDim.entity_id, Number(e.target.value) <= 0 ? { power: false } : { brightness: Number(e.target.value) }); },
      }),
      el("div", { className: "spectrum-row" },
        ...["so-1", "so-2", "so-3", "so-4", "so-5"].map(c => el("button", { type: "button", className: `spec-orb ${c}`, "aria-label": "Chromatic preset", onClick: () => applyAll(75) }))
      )
    )
  );
}

function renderClock() {
  const tabs = el("div", { className: "beam-tabs" },
    ...[["clock", "Clock"], ["timers", "Timers"], ["alarms", "Alarms"], ["stopwatch", "Stopwatch"]].map(([k, lbl]) =>
      el("button", { type: "button", className: "beam-tab", "aria-pressed": String(state.clockTab === k), text: lbl, onClick: () => { state.clockTab = k; render(); } })
    )
  );

  if (state.clockTab === "clock") {
    const now = new Date();
    return el("section", { className: "screen" },
      tabs,
      el("div", { className: "astro-stage" },
        el("canvas", { id: "astro-canvas", className: "astro-canvas", width: 680, height: 484, "data-prog": ((now.getSeconds() + 1) / 60).toFixed(2) }),
        el("div", { className: "astro-readout" },
          el("span", { id: "clk-big", className: "astro-time", text: fmtClock(now) }),
          el("span", { className: "astro-sub", text: fmtDate(now).toUpperCase() })
        )
      ),
      el("button", { type: "button", className: "holo-btn primary", text: "Launch Ambient Art Clock", onClick: openAmbient })
    );
  }

  if (state.clockTab === "timers") {
    const nt = state.newTimer;
    const t0 = state.timers[0], t1 = state.timers[1];
    const rem0 = t0 ? timerRem(t0) : (nt.h * 3600 + nt.m * 60 + nt.s);
    const prog0 = t0 ? rem0 / Math.max(1, t0.totalSec) : 0.7;
    const sat = t1 ? `${fmtDur(timerRem(t1))} · ${t1.label.slice(0, 7).toUpperCase()}` : "";

    const stepCol = (u, field, max) => el("div", { className: "dial-unit" },
      el("button", { type: "button", className: "dial-step", text: "▲", onClick: () => { nt[field] = (nt[field] + 1) % (max + 1); render(); } }),
      el("span", { className: "dial-num", text: `${String(nt[field]).padStart(2, "0")}${u}` }),
      el("button", { type: "button", className: "dial-step", text: "▼", onClick: () => { nt[field] = (nt[field] + max) % (max + 1); render(); } })
    );

    return el("section", { className: "screen" },
      tabs,
      el("div", { className: "astro-stage" },
        el("canvas", { id: "astro-canvas", className: "astro-canvas", width: 680, height: 484, "data-prog": prog0.toFixed(2), "data-sat": sat }),
        el("div", { className: "astro-readout" },
          el("span", { id: t0 ? `tmr-${t0.id}` : "tmr-preview", className: "astro-time", text: fmtDur(rem0) }),
          el("span", { className: "astro-sub", text: (t0 ? t0.label : "NEW TIMER").toUpperCase() })
        )
      ),
      el("div", { className: "curved-dial" }, stepCol("h", "h", 23), stepCol("m", "m", 59), stepCol("s", "s", 59)),
      el("div", { className: "node-strip" },
        ...[5, 10, 15, 25].map(m => el("button", { type: "button", className: "dur-node", text: `${m}m`, onClick: () => { nt.h = 0; nt.m = m; nt.s = 0; render(); } }))
      ),
      el("button", {
        type: "button", className: "start-pulse-ring", text: "START",
        onClick: () => {
          const total = nt.h * 3600 + nt.m * 60 + nt.s;
          if (total <= 0) return;
          state.timers.unshift({ id: "t" + Date.now(), label: `${fmtDur(total)} Timer`, totalSec: total, remainingSec: total, running: true, endsAt: Date.now() + total * 1000 });
          saveJson(STORAGE_TIMERS, state.timers);
          render();
        },
      })
    );
  }

  if (state.clockTab === "alarms") {
    const na = state.newAlarm;
    const days = ["S", "M", "T", "W", "T", "F", "S"];
    return el("section", { className: "screen" },
      tabs,
      el("div", { className: "curved-dial" },
        el("div", { className: "dial-unit" },
          el("button", { type: "button", className: "dial-step", text: "▲", onClick: () => { na.h = (na.h + 1) % 24; render(); } }),
          el("span", { className: "dial-num", text: String(state.prefs.clock24h ? na.h : (na.h % 12 || 12)).padStart(2, "0") }),
          el("button", { type: "button", className: "dial-step", text: "▼", onClick: () => { na.h = (na.h + 23) % 24; render(); } })
        ),
        el("div", { className: "dial-unit" },
          el("button", { type: "button", className: "dial-step", text: "▲", onClick: () => { na.m = (na.m + 5) % 60; render(); } }),
          el("span", { className: "dial-num", text: String(na.m).padStart(2, "0") }),
          el("button", { type: "button", className: "dial-step", text: "▼", onClick: () => { na.m = (na.m + 55) % 60; render(); } })
        ),
        el("div", { className: "dial-unit" },
          el("button", { type: "button", className: "dial-step", text: "⇅", onClick: () => { na.h = (na.h + 12) % 24; render(); } }),
          el("span", { className: "dial-num", text: na.h >= 12 ? "PM" : "AM" })
        )
      ),
      el("div", { className: "row-between" },
        ...days.map((d, i) => el("button", {
          type: "button", className: "chip", "aria-pressed": String(na.days.includes(i)), text: d,
          onClick: () => { na.days = na.days.includes(i) ? na.days.filter(x => x !== i) : [...na.days, i].sort(); render(); },
        }))
      ),
      el("button", {
        type: "button", className: "holo-btn primary", text: "Add Alarm",
        onClick: () => { state.alarms.push({ id: "a" + Date.now(), label: "Alarm", hour: na.h, minute: na.m, days: [...na.days], enabled: true }); saveJson(STORAGE_ALARMS, state.alarms); render(); },
      }),
      ...state.alarms.map(a => {
        const d = new Date(); d.setHours(a.hour, a.minute, 0, 0);
        return el("div", { className: "holo-pane" },
          el("div", { className: "row-between" },
            el("strong", { text: fmtClock(d) }),
            el("div", { className: "row-wrap" },
              el("button", { type: "button", className: "chip" + (a.enabled ? " active" : ""), text: a.enabled ? "ON" : "OFF", onClick: () => { a.enabled = !a.enabled; saveJson(STORAGE_ALARMS, state.alarms); render(); } }),
              el("button", { type: "button", className: "chip", text: "✕", onClick: () => { state.alarms = state.alarms.filter(x => x.id !== a.id); saveJson(STORAGE_ALARMS, state.alarms); render(); } })
            )
          )
        );
      })
    );
  }

  const sw = state.stopwatch;
  const ms = sw.running ? sw.elapsedMs + (Date.now() - sw.startedAt) : sw.elapsedMs;
  return el("section", { className: "screen" },
    tabs,
    el("div", { className: "astro-stage" },
      el("canvas", { id: "astro-canvas", className: "astro-canvas", width: 680, height: 484, "data-prog": (((ms / 1000) % 60) / 60).toFixed(2) }),
      el("div", { className: "astro-readout" },
        el("span", { id: "sw-val", className: "astro-time", text: fmtSw(ms) }),
        el("span", { className: "astro-sub", text: "STOPWATCH" })
      )
    ),
    el("div", { className: "node-strip" },
      el("button", { type: "button", className: "dur-node", text: "Lap", disabled: !sw.running, onClick: () => { sw.laps.unshift(fmtSw(sw.elapsedMs + (Date.now() - sw.startedAt))); render(); } }),
      el("button", {
        type: "button", className: "start-pulse-ring", text: sw.running ? "PAUSE" : "START",
        onClick: () => {
          if (sw.running) { sw.elapsedMs += Date.now() - sw.startedAt; sw.running = false; }
          else { sw.startedAt = Date.now(); sw.running = true; }
          render();
        },
      }),
      el("button", { type: "button", className: "dur-node", text: "Reset", onClick: () => { sw.running = false; sw.elapsedMs = 0; sw.laps = []; render(); } })
    )
  );
}

function renderTerminalDownloads() {
  const d = state.downloads;
  const torrents = d?.torrents || [];
  return el("div", { className: "screen" },
    el("div", { className: "holo-pane" },
      el("div", { className: "row-between" },
        el("span", { className: "micro", text: "TRANSFER CONTROL" }),
        el("span", { className: "chip active", text: d?.vpn?.protected ? "VPN PROTECTED" : "STATUS" })
      ),
      el("button", { type: "button", className: "holo-btn", text: "Refresh Queue", onClick: loadDownloads })
    ),
    ...torrents.map(t => el("div", { className: "holo-pane" },
      el("div", { className: "row-between" },
        el("strong", { text: t.name }),
        el("span", { className: "micro", text: `${Math.round((t.progress || 0) * 100)}%` })
      ),
      el("div", { className: "dl-bar" }, el("div", { className: "dl-fill" }))
    ))
  );
}

function renderEntertainment() {
  const tabs = el("div", { className: "beam-tabs" },
    ...[["cinema", "Cinema"], ["music", "Music"], ["space", "Space"], ["downloads", "Transfers"]].map(([k, lbl]) =>
      el("button", {
        type: "button", className: "beam-tab", "aria-pressed": String(state.entTab === k), text: lbl,
        onClick: () => {
          state.entTab = k;
          if (k === "downloads") loadDownloads();
          if (k === "cinema") loadPlex();
          render();
        },
      })
    )
  );

  if (state.entTab === "downloads") return el("section", { className: "screen" }, tabs, renderTerminalDownloads());

  if (state.entTab === "cinema") {
    const px = state.plex;
    const searchForm = el("form", {
      className: "row-between",
      onSubmit: e => { e.preventDefault(); searchPlex(px.query); },
    },
      el("input", { type: "text", className: "holo-input", value: px.query, placeholder: "Search Plex movies & shows…", onInput: e => { px.query = e.target.value; } }),
      el("button", { type: "submit", className: "holo-btn primary", text: "Go" })
    );

    return el("section", { className: "screen" },
      tabs,
      px.playingUrl ? el("div", { className: "holo-pane" },
        el("div", { className: "row-between" },
          el("strong", { text: px.playingTitle }),
          el("button", { type: "button", className: "chip", text: "Close", onClick: () => { px.playingUrl = ""; render(); } })
        ),
        el("video", { src: px.playingUrl, controls: "true", autoplay: "true", playsinline: "true" })
      ) : null,
      searchForm,
      px.sections.length ? el("div", { className: "row-wrap" },
        ...px.sections.map(s => el("button", {
          type: "button", className: "chip" + (px.activeSection === (s.title || s.key) ? " active" : ""),
          text: s.title || s.name,
          onClick: () => browsePlexSection(s),
        }))
      ) : null,
      px.error ? el("p", { className: "ent-sub", text: px.error }) : null,
      px.loading ? el("p", { className: "ent-sub", text: "Loading Plex library…" }) : null,
      el("div", { className: "swatch-grid" },
        ...(px.items.length ? px.items : px.continueList).slice(0, 16).map(item => el("button", {
          type: "button", className: "art-card",
          onClick: () => playPlexItem(item),
        },
          el("img", { src: item.art || item.thumb ? bridgeUrl(`v1/media/plex/artwork/${String(item.thumb || item.art).replace(/^\/+/, "")}`) : "/ambient/atomic.jpg", alt: item.title || "Plex title" }),
          el("span", { text: item.title || "Play" })
        ))
      )
    );
  }

  const dlSpeed = state.downloads?.transfer?.dl_info_speed ? `${(state.downloads.transfer.dl_info_speed / 1048576).toFixed(1)} MB/s · VPN` : "VPN Active";

  return el("section", { className: "screen" },
    tabs,
    el("div", { className: "prism-stage" },
      el("div", { className: "prism-holo-box" }, el("img", { src: state.entTab === "space" ? "/ambient/heliopause.jpg" : "/ambient/deepspace.jpg", alt: "Holographic projection" })),
      el("div", { className: "emitter-base", "aria-hidden": "true" }),
      el("canvas", { id: "wave-canvas", className: "wave-canvas", width: 740, height: 136 }),
      el("h2", { className: "ent-title", text: state.audio.title }),
      el("p", { className: "ent-sub", text: state.audio.error || state.audio.sub }),
      el("div", { className: "orb-transport" },
        el("button", { type: "button", className: "orb-btn", "aria-label": "Space Radio", text: "⏮", onClick: startSpaceRadio }),
        el("button", {
          type: "button", className: "orb-btn main", "aria-label": "Play or Pause",
          text: state.audio.playing ? "⏸" : "▶",
          onClick: () => {
            if (state.audio.playing) { stopAudioStream(); state.audio.playing = false; render(); }
            else startLoveline();
          },
        }),
        el("button", { type: "button", className: "orb-btn", "aria-label": "Next Loveline", text: "⏭", onClick: startLoveline })
      )
    ),
    el("div", { className: "hex-grid" },
      el("button", { type: "button", className: "hex-pod", onClick: startSpaceRadio }, el("span", { text: "📡" }), el("div", {}, el("strong", { text: "Space Radio" }))),
      el("button", { type: "button", className: "hex-pod", onClick: () => { state.entTab = "cinema"; loadPlex(); render(); } }, el("span", { text: "🎬" }), el("div", {}, el("strong", { text: "Plex Cinema" }))),
      el("button", { type: "button", className: "hex-pod", onClick: startLoveline }, el("span", { text: "♡" }), el("div", {}, el("strong", { text: "Loveline" }), el("small", { text: "Live Stream" }))),
      el("button", { type: "button", className: "hex-pod", onClick: () => { state.entTab = "downloads"; loadDownloads(); render(); } },
        el("span", { text: "⇅" }), el("div", {}, el("strong", { text: "Transfers" }), el("small", { text: dlSpeed })))
    )
  );
}

function renderAstra() {
  const form = el("form", {
    className: "holo-pane",
    onSubmit: async e => {
      e.preventDefault();
      const msg = state.draft.trim();
      if (!msg || state.thinking) return;
      state.turns.push({ role: "user", text: msg });
      state.draft = ""; state.thinking = true; render();
      let reply = "ASTRA Core processed your request.";
      if (!isPreview()) {
        try {
          const res = await apiPost(terminalApi + "/command", { text: msg });
          reply = res.ok && res.data?.response ? res.data.response : "Core did not return a reply.";
        } catch (_) { reply = "Connection lost."; }
      }
      state.turns.push({ role: "assistant", text: reply });
      state.thinking = false; render();
    },
  },
    el("input", { id: "terminal-command-text", type: "text", className: "holo-input", value: state.draft, placeholder: "Ask ASTRA anything…", onInput: e => { state.draft = e.target.value; } }),
    el("button", { type: "submit", className: "holo-btn primary", disabled: state.thinking, text: state.thinking ? "Reasoning…" : "Transmit" })
  );

  return el("section", { className: "screen" },
    el("div", { className: "core-hero" },
      el("canvas", { id: "core-canvas", className: "core-canvas", width: 740, height: 348 }),
      el("div", { className: "core-label", text: state.thinking ? "ASTRA · REASONING" : "ASTRA · LISTENING" })
    ),
    ...state.turns.slice(-6).map(t => el("div", { className: `chat-bubble ${t.role}` }, el("span", { className: "micro", text: t.role === "user" ? state.prefs.deviceName : "ASTRA" }), el("div", { text: t.text }))),
    form
  );
}

function renderRelay() {
  const peers = state.relay.peers.length ? state.relay.peers : [
    { id: "atlas", name: "ATLAS", online: true },
    { id: "sovereign", name: "SOVEREIGN", online: true },
  ];
  return el("section", { className: "screen" },
    el("div", { className: "core-hero" },
      el("span", { className: "micro", text: "RELAY // INSTANT INTERCOM" }),
      el("h2", { className: "ent-title", text: state.relay.targetName }),
      el("div", { className: "row-wrap" },
        ...peers.map(p => el("button", {
          type: "button", className: "chip" + (state.relay.targetName === p.name ? " active" : ""),
          text: `${p.name}${p.online ? " ●" : ""}`,
          onClick: () => { state.relay.targetId = p.id; state.relay.targetName = p.name; render(); },
        }))
      ),
      el("button", {
        type: "button", className: "ptt-ring" + (state.relay.live ? " live" : ""),
        onPointerDown: beginRelayPtt,
        onPointerUp: endRelayPtt,
        onPointerCancel: endRelayPtt,
      }, el("span", { text: "🎙" }), el("span", { text: state.relay.live ? "LIVE" : "HOLD TALK" })),
      el("p", { className: "ent-sub", text: state.relay.status }),
      el("button", { type: "button", className: "chip", text: "Refresh Tablets", onClick: refreshRelayPeers })
    )
  );
}

function renderApps() {
  const items = [
    ["◷", "Clock Studio", () => go("clock")],
    ["✦", "Ambient Art", openAmbient],
    ["🎙", "RELAY Intercom", () => { go("relay"); refreshRelayPeers(); }],
    ["▣", "All Cameras", () => { state.envTab = "cameras"; go("lighting"); }],
    ["🎬", "Plex Cinema", () => { state.entTab = "cinema"; loadPlex(); go("entertainment"); }],
    ["♡", "Loveline", () => { state.entTab = "music"; go("entertainment"); startLoveline(); }],
    ["⇅", "Transfers", () => { state.entTab = "downloads"; loadDownloads(); go("entertainment"); }],
    ["⚙", "All Settings", () => go("settings")],
  ];
  return el("section", { className: "screen" },
    el("span", { className: "micro", text: "ASTRA 2100 // APPLICATIONS" }),
    el("div", { className: "hex-grid" },
      ...items.map(([ic, title, fn]) => el("button", { type: "button", className: "hex-pod", onClick: fn }, el("span", { text: ic }), el("strong", { text: title })))
    )
  );
}

function renderSettings() {
  const p = state.prefs;
  return el("section", { className: "screen" },
    // 1. Terminal Identity & Profile
    el("div", { className: "holo-pane" },
      el("span", { className: "micro", text: "1 · TERMINAL IDENTITY & PROFILE" }),
      el("input", { type: "text", className: "holo-input", maxlength: 20, value: p.deviceName, placeholder: "Terminal Name (e.g. VANGUARD)", onInput: e => { p.deviceName = e.target.value; savePrefs(); } }),
      el("input", { type: "text", className: "holo-input", maxlength: 28, value: p.roomName, placeholder: "Room Assignment", onInput: e => { p.roomName = e.target.value; savePrefs(); } }),
      el("div", { className: "row-wrap" },
        ...["Family", "Adult"].map(prof => el("button", { type: "button", className: "chip" + (p.profile === prof ? " active" : ""), text: `${prof} Profile`, onClick: () => { p.profile = prof; savePrefs(); render(); } }))
      )
    ),
    // 2. Cameras & SENTINEL
    el("div", { className: "holo-pane" },
      el("span", { className: "micro", text: "2 · CAMERAS & SENTINEL" }),
      state.cameras.length ? el("div", { className: "row-wrap" },
        ...state.cameras.map(c => el("button", {
          type: "button", className: "chip" + (state.defaultCamera === c.id ? " active" : ""),
          text: c.name,
          onClick: () => { resetCameraVideo(); openCameraStream(c.id); },
        }))
      ) : el("span", { className: "ent-sub", text: "Loading camera inventory…" }),
      el("div", { className: "row-wrap" },
        el("button", { type: "button", className: "chip" + (p.cameraDefaultMuted ? " active" : ""), text: p.cameraDefaultMuted ? "Default Audio: Muted" : "Default Audio: On", onClick: () => { p.cameraDefaultMuted = !p.cameraDefaultMuted; state.cameraMuted = p.cameraDefaultMuted; savePrefs(); render(); } }),
        el("button", { type: "button", className: "chip" + (state.sentinel.armed ? " active" : ""), text: state.sentinel.armed ? "SENTINEL: ARMED" : "SENTINEL: Disarmed", onClick: toggleSentinel })
      )
    ),
    // 3. Appearance & 8 HORIZON Themes
    el("div", { className: "holo-pane" },
      el("span", { className: "micro", text: "3 · APPEARANCE & 8 HORIZON THEMES" }),
      el("div", { className: "swatch-grid" },
        ...THEMES.map(t => el("button", { type: "button", className: "swatch-btn", "aria-pressed": String(p.theme === t.key), onClick: () => { p.theme = t.key; savePrefs(); render(); } },
          el("span", { className: `swatch-bar sw-${t.key}` }), el("strong", { text: t.label })))
      )
    ),
    // 4. Display, Clock & Motion
    el("div", { className: "holo-pane" },
      el("span", { className: "micro", text: "4 · DISPLAY, CLOCK & ACCESSIBILITY" }),
      el("div", { className: "row-wrap" },
        el("button", { type: "button", className: "chip" + (!p.clock24h ? " active" : ""), text: "12h AM/PM", onClick: () => { p.clock24h = false; savePrefs(); render(); } }),
        el("button", { type: "button", className: "chip" + (p.clock24h ? " active" : ""), text: "24h", onClick: () => { p.clock24h = true; savePrefs(); render(); } }),
        el("button", { type: "button", className: "chip" + (p.wake ? " active" : ""), text: p.wake ? "Keep Awake: ON" : "Keep Awake: OFF", onClick: () => { p.wake = !p.wake; savePrefs(); render(); } }),
        el("button", { type: "button", className: "chip" + (p.reducedMotion ? " active" : ""), text: p.reducedMotion ? "Reduced Motion" : "Full Motion", onClick: () => { p.reducedMotion = !p.reducedMotion; savePrefs(); render(); } })
      )
    ),
    // 5. Ambient Art Clock
    el("div", { className: "holo-pane" },
      el("span", { className: "micro", text: "5 · AMBIENT ART CLOCK" }),
      el("button", { type: "button", className: "holo-btn primary", text: "Start Ambient Clock Now", onClick: openAmbient }),
      el("div", { className: "row-wrap" },
        el("button", { type: "button", className: "chip" + (p.ambientEnabled ? " active" : ""), text: p.ambientEnabled ? `Auto: ${p.ambientTimeoutMin}m` : "Auto: OFF", onClick: () => { p.ambientEnabled = !p.ambientEnabled; savePrefs(); render(); } }),
        el("button", { type: "button", className: "chip" + (p.ambientShowSeconds ? " active" : ""), text: p.ambientShowSeconds ? "Seconds: ON" : "Seconds: OFF", onClick: () => { p.ambientShowSeconds = !p.ambientShowSeconds; savePrefs(); render(); } }),
        el("button", { type: "button", className: "chip" + (p.ambientNightDim ? " active" : ""), text: p.ambientNightDim ? "Night Dim: ON" : "Night Dim: OFF", onClick: () => { p.ambientNightDim = !p.ambientNightDim; savePrefs(); render(); } })
      ),
      el("div", { className: "swatch-grid" },
        ...ARTWORKS.map(a => el("button", { type: "button", className: "art-card", "aria-pressed": String(p.ambientArt === a.key), onClick: () => { p.ambientArt = a.key; savePrefs(); render(); } },
          el("img", { src: a.src, alt: a.label }), el("span", { text: a.label })))
      )
    ),
    // 6. Audio & RELAY
    el("div", { className: "holo-pane" },
      el("span", { className: "micro", text: "6 · AUDIO & RELAY INTERCOM" }),
      el("div", { className: "row-between" }, el("span", { text: "Master Volume" }), el("strong", { text: `${p.volume}%` })),
      el("input", {
        type: "range", min: 0, max: 100, value: p.volume, className: "plasma-slider",
        onInput: e => { p.volume = Number(e.target.value); getAudioPlayer().volume = p.volume / 100; savePrefs(); },
      }),
      el("div", { className: "row-wrap" },
        el("button", { type: "button", className: "chip" + (p.relayInstant ? " active" : ""), text: p.relayInstant ? "Instant Intercom: ON" : "Instant Intercom: OFF", onClick: () => { p.relayInstant = !p.relayInstant; savePrefs(); render(); } }),
        el("button", { type: "button", className: "chip", text: "Stop Audio", onClick: () => { stopAudioStream(); state.audio.playing = false; render(); } })
      )
    ),
    // 7. System & Session
    el("div", { className: "holo-pane" },
      el("span", { className: "micro", text: "7 · SYSTEM, NEXUS & SESSION" }),
      el("div", { className: "row-wrap" },
        el("button", { type: "button", className: "holo-btn", text: "Open NEXUS", onClick: () => { state.mode = "nexus"; render(); } }),
        el("button", { type: "button", className: "holo-btn", text: "Sign Out", onClick: async () => { await apiPost("/mobile-api/logout", {}); state.authenticated = false; render(); } })
      )
    )
  );
}

function renderNexusHome() {
  return el("section", { className: "screen" },
    el("div", { className: "holo-pane" },
      el("span", { className: "micro", text: "NEXUS // HOUSEHOLD STATUS" }),
      el("div", { className: "row-between" }, el("span", { text: "ASTRA Core" }), el("strong", { text: (state.health?.core || "ONLINE").toUpperCase() })),
      el("div", { className: "row-between" }, el("span", { text: "Open Incidents" }), el("strong", { text: String(state.incidents.length) })),
      el("button", { type: "button", className: "holo-btn primary", text: "Return to ASTRA 2100", onClick: () => { state.mode = "terminal"; render(); } })
    ),
    ...state.incidents.slice(0, 6).map(inc => el("div", { className: "holo-pane" },
      el("strong", { text: inc.title || inc.service || "Incident" }),
      el("span", { className: "ent-sub", text: inc.summary || inc.status || "" })
    ))
  );
}

/* ---------- Navigation & Render ---------- */
function go(screen) {
  state.mode = "terminal";
  state.terminalScreen = screen;
  render();
}

function renderDock() {
  const nav = document.getElementById("bottom-nav");
  nav.hidden = !state.authenticated;
  if (!state.authenticated) return;
  if (state.mode === "nexus") {
    nav.replaceChildren(...[["home", "Overview"], ["incidents", "Incidents"], ["status", "Status"], ["alerts", "Alerts"]].map(([k, lbl]) =>
      el("button", { type: "button", className: "dock-btn", "aria-current": state.nexusTab === k ? "page" : null, onClick: () => { state.nexusTab = k; render(); } },
        dockIcon("astra"), el("span", { className: "dock-lbl", text: lbl }))
    ));
    return;
  }
  const tabs = [
    ["command", "home", "Home", ["command"]],
    ["lighting", "env", "Environment", ["lighting", "cameras"]],
    ["voice", "astra", "ASTRA Orb", ["voice"]],
    ["entertainment", "media", "Media", ["entertainment", "downloads"]],
    ["apps", "apps", "Apps", ["apps", "clock", "relay", "settings"]],
  ];
  nav.replaceChildren(...tabs.map(([k, ic, lbl, match]) =>
    el("button", {
      type: "button", className: "dock-btn",
      "aria-current": match.includes(state.terminalScreen) ? "page" : null,
      onClick: () => go(k),
    }, dockIcon(ic), el("span", { className: "dock-lbl", text: lbl }))
  ));
}

function renderRibbon() {
  applyTheme();
  const clk = document.getElementById("header-clock");
  if (clk) { clk.textContent = fmtClock(); clk.onclick = () => state.authenticated && go("clock"); }
  const sigil = document.getElementById("brand-sigil");
  if (sigil) sigil.onclick = () => state.authenticated && go("command");
  const dev = document.getElementById("device-name-pill");
  if (dev) dev.onclick = () => state.authenticated && go("settings");
  const bell = document.getElementById("header-bell");
  const badge = document.getElementById("bell-badge");
  const sw = document.getElementById("mode-switch");
  const dot = document.getElementById("core-dot");
  if (bell) { bell.hidden = !state.authenticated; bell.onclick = () => { state.mode = "nexus"; state.nexusTab = "incidents"; render(); }; }
  if (badge) { badge.hidden = state.incidents.length === 0; badge.textContent = String(state.incidents.length); }
  if (sw) {
    sw.hidden = !state.authenticated;
    sw.textContent = state.mode === "nexus" ? "2100" : "NEXUS";
    sw.onclick = () => { state.mode = state.mode === "nexus" ? "terminal" : "nexus"; render(); };
  }
  if (dot) {
    const c = state.offline ? "err" : state.health?.core === "online" ? "" : "warn";
    dot.className = "core-dot" + (c ? " " + c : "");
  }
}

function render() {
  renderRibbon();
  renderDock();
  const main = document.getElementById("main-view");
  if (!state.authenticated) { main.replaceChildren(renderLogin()); return; }
  if (state.mode === "nexus") { main.replaceChildren(renderNexusHome()); return; }
  const map = {
    command: renderHome,
    lighting: renderEnvironment,
    voice: renderAstra,
    entertainment: renderEntertainment,
    downloads: () => { state.entTab = "downloads"; return renderEntertainment(); },
    clock: renderClock,
    relay: renderRelay,
    apps: renderApps,
    settings: renderSettings,
  };
  main.replaceChildren((map[state.terminalScreen] || renderHome)());
}

/* ---------- 60FPS Canvas + 500ms Clock Engine ---------- */
function startLoops() {
  let t = 0;
  const tick = () => {
    requestAnimationFrame(tick);
    if (document.hidden) return;
    t += state.prefs.reducedMotion ? 0.002 : 0.02;
    const c1 = document.getElementById("core-canvas");
    if (c1) drawNeuralCore(c1, t);
    const c2 = document.getElementById("relay-sonar");
    if (c2) drawRelaySonar(c2, t);
    const c3 = document.getElementById("reactor-canvas");
    if (c3) drawPhotonicReactor(c3, t, Number(c3.dataset.pct || 0));
    const c4 = document.getElementById("astro-canvas");
    if (c4) drawAstrolabe(c4, t, Number(c4.dataset.prog || 0.65), c4.dataset.sat || "");
    const c5 = document.getElementById("wave-canvas");
    if (c5) drawPlasmaWave(c5, t);
  };
  requestAnimationFrame(tick);

  setInterval(() => {
    const now = new Date();
    const clk = document.getElementById("header-clock");
    if (clk) clk.textContent = fmtClock(now);
    const big = document.getElementById("clk-big");
    if (big) big.textContent = fmtClock(now);
    const amb = document.getElementById("amb-time");
    if (amb) amb.textContent = fmtClock(now, state.prefs.ambientShowSeconds);
    for (const tm of state.timers) {
      const node = document.getElementById(`tmr-${tm.id}`);
      if (node) node.textContent = fmtDur(timerRem(tm));
    }
    const sw = document.getElementById("sw-val");
    if (sw) {
      const ms = state.stopwatch.running ? state.stopwatch.elapsedMs + (Date.now() - state.stopwatch.startedAt) : state.stopwatch.elapsedMs;
      sw.textContent = fmtSw(ms);
    }
  }, 500);
}

(async function init() {
  applyTheme();
  if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});
  startLoops();
  const ok = await checkSession();
  if (ok) {
    await refreshAll();
    syncWakeLock();
    setInterval(refreshAll, 15000);
  }
  render();
})();
