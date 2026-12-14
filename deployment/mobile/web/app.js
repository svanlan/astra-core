/* ASTRA MOBILE — YEAR 2100 HOLOGRAPHIC OS (Full 1:1 Terminal Parity)
 * Real HLS Cameras, All-Devices Environment Control, Configurable Home Widgets,
 * Plex Library & Video Playback, Loveline & NASA Space Radio Streaming,
 * Real RELAY Push-to-Talk Intercom, Transfer Control, Clock Studio, Ambient Art,
 * and 1:1 Settings matching astra-terminal's 11 categories.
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
  unlockRelayAudioOut,
  decodeBase64Pcm,
  playIncomingPcm16k,
  startLiveRelayMic,
  stopLiveRelayMic,
  startVoiceNoteMic,
  stopVoiceNoteWav,
} from "./media_bridge.js";

const STORAGE_PREFS = "astra_mobile_2100_prefs_v2";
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
  { key: "daylight", label: "High-Contrast Daylight", sub: "Luminous Light", meta: "#EDF3F9" },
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

const SETTINGS_CATS = [
  { key: "appearance", label: "Appearance" },
  { key: "home", label: "Home Screen" },
  { key: "ambient", label: "Display & Ambient" },
  { key: "accessibility", label: "Accessibility" },
  { key: "voice", label: "Voice / ECHO" },
  { key: "media", label: "Audio & Media" },
  { key: "clock", label: "Clock" },
  { key: "relay", label: "RELAY" },
  { key: "cortex", label: "CORTEX" },
  { key: "sentinel", label: "SENTINEL" },
  { key: "system", label: "System" },
];

function loadJson(key, fallback) {
  try {
    const raw = localStorage.getItem(key);
    return raw ? JSON.parse(raw) : fallback;
  } catch (_) { return fallback; }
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
  settingsCat: "appearance",
  offline: !navigator.onLine,
  health: null,
  incidents: [],
  loginError: "",
  loginBusy: false,
  subscriptionId: localStorage.getItem(STORAGE_SUB) || "",
  prefs: {
    // System & General
    deviceName: "VANGUARD",
    roomName: "Mobile Terminal",
    startupSection: "command",
    kioskLock: false,
    // Appearance
    theme: "obsidian",
    nightRedShift: false,
    compactDensity: false,
    highContrastBorders: false,
    // Home Screen
    homeLayout: "guardian",
    cameraMode: "live",
    showRooms: true,
    showBriefing: true,
    showFavorites: true,
    pinnedSlots: ["", "", "", ""], // "" = Auto, "area:<id>", or "light:<entity_id>"
    // Display & Ambient
    wake: true,
    ambientEnabled: false,
    ambientTimeoutMin: 5,
    ambientRotationMin: 0,
    ambientArt: "atomic",
    ambientShowSeconds: false,
    ambientShowDate: true,
    ambientNightDim: false,
    // Accessibility
    textScale: 100,
    reducedMotion: false,
    // Voice / ECHO
    profile: "Family",
    echoFollowup: true,
    verbosity: "Concise",
    // Audio & Media
    volume: 85,
    mediaQuality: "original",
    autoNext: true,
    subtitles: "off",
    pauseOnAlert: true,
    // Clock
    clock24h: false,
    snoozeMin: 9,
    // RELAY & CORTEX
    relayInstant: true,
    cortexConfirm: true,
    // SENTINEL
    cameraDefaultMuted: true,
    snapshotRefreshSec: 15,
    wakeClockOnSound: true,
    autoOpenOnSound: true,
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
  envTab: "lights",   // lights | all | cameras
  entTab: "music",    // cinema | music | space | downloads
  clockTab: "timers",
  plex: { loaded: false, loading: false, sections: [], items: [], continueList: [], query: "", activeSection: "", playingUrl: "", playingTitle: "", error: "" },
  audio: { source: "", title: "SOLARIS ECHO", sub: "Loveline · NASA Space Radio", playing: false, error: "" },
  relay: { peers: [], permissions: {}, targetId: "", targetName: "ATLAS", live: false, starting: false, status: "Hold TALK to connect & speak live", sid: "", lastSeq: 0, rxTimer: null },
  kidsMsg: { unseen: 0, latest: null, messages: [], recording: false, sending: false, feedback: "", open: false, draft: "" },
  downloads: null,
  dlLoading: false,
  dlStatusMsg: "",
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
  return h > 0 ? `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}`
    : `${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}`;
}
function fmtSw(ms) {
  const t = Math.floor(ms / 1000);
  return `${String(Math.floor(t / 60)).padStart(2, "0")}:${String(t % 60).padStart(2, "0")}.${String(Math.floor((ms % 1000) / 10)).padStart(2, "0")}`;
}
function fmtSpeed(bps) {
  const n = Number(bps || 0);
  if (n >= 1048576) return `${(n / 1048576).toFixed(1)} MB/s`;
  if (n >= 1024) return `${Math.round(n / 1024)} KB/s`;
  return `${Math.round(n)} B/s`;
}
function timerRem(t) {
  return t.running ? Math.max(0, (t.endsAt - Date.now()) / 1000) : Math.max(0, t.remainingSec);
}

function applyTheme() {
  document.body.className = state.authenticated && state.mode === "nexus" ? "mode-nexus" : "mode-terminal";
  document.body.dataset.theme = state.prefs.theme || "obsidian";
  document.body.classList.toggle("reduced-motion", Boolean(state.prefs.reducedMotion));
  document.body.classList.toggle("night-redshift", Boolean(state.prefs.nightRedShift));
  document.body.classList.toggle("high-contrast-borders", Boolean(state.prefs.highContrastBorders));
  document.documentElement.style.fontSize = `${Math.max(85, Math.min(130, Number(state.prefs.textScale || 100)))}%`;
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
  } catch (_) { state.offline = true; }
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
      state.cameras = cams.data.cameras.filter(c => c.stream !== false && !/_(?:hd|sd)_stream$/i.test(c.id || ""));
      if (!state.cameras.length) state.cameras = cams.data.cameras;
      const desired = state.cameras.find(c => c.id === state.defaultCamera) || state.cameras[0];
      if (desired && (!state.cameraUrl || state.activeCameraId !== desired.id)) openCameraStream(desired.id);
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

async function toggleArea(area, targetPower) {
  for (const l of (area.lights || []).filter(x => x.available !== false)) {
    await setLight(l.entity_id, { power: targetPower });
  }
}

async function loadDownloads() {
  if (isPreview()) return;
  state.dlLoading = true; state.dlStatusMsg = "Refreshing transfer queue…"; render();
  try {
    const res = await apiGet(terminalApi + "/downloads");
    if (res.ok) {
      state.downloads = res.data;
      const count = (res.data?.torrents || []).length;
      state.dlStatusMsg = `Updated · ${count} transfer(s)`;
    } else {
      state.dlStatusMsg = `Transfer error (HTTP ${res.status})`;
    }
  } catch (_) {
    state.dlStatusMsg = "Could not reach transfer queue.";
  } finally {
    state.dlLoading = false;
    render();
  }
}

async function controlTorrent(hash, action) {
  if (isPreview()) return;
  state.dlStatusMsg = `Sending ${action}…`; render();
  const res = await apiPost(terminalApi + "/downloads/control", { hash, action });
  state.dlStatusMsg = res.ok ? `Action '${action}' applied.` : `Action failed (${res.status}).`;
  await loadDownloads();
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
      state.plex.error = `Plex unavailable (HTTP ${ov.status}). Ensure ASTRA-CORE & FILES are deployed.`;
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
    state.plex.error = res.data?.message || `Plex play failed (HTTP ${res.status}).`;
    render();
  }
}

async function startLoveline() {
  state.audio.error = "";
  if (isPreview()) { state.audio.playing = true; state.audio.title = "LOVELINE ARCHIVE"; render(); return; }
  const res = await bridgePost("v1/music/loveline/play", { offset_seconds: 0 }, state.csrfToken, state.prefs.deviceName);
  if (res.ok && res.data?.path) {
    state.audio.source = "loveline";
    state.audio.title = res.data.title || res.data.show || "Loveline Live Stream";
    state.audio.sub = "Loveline · Streaming from ASTRA-CORE";
    state.audio.playing = true;
    await playAudioStream(bridgeUrl(res.data.path), state.prefs.volume / 100);
  } else {
    state.audio.error = res.data?.message || `Loveline stream unavailable (HTTP ${res.status}).`;
  }
  render();
}

async function startSpaceRadio(recId = "jove-jupiter-samples") {
  state.audio.error = "";
  state.audio.source = recId;
  state.audio.title = recId === "jove-solar-2000" ? "SOLAR TYPE III BURST" : "JUPITER RADIO JOVE";
  state.audio.sub = "NASA Radio JOVE Deep-Space Receiver";
  state.audio.playing = true;
  if (!isPreview()) await playAudioStream(bridgeUrl(`v1/media/audio/${recId}`), state.prefs.volume / 100);
  render();
}

async function refreshRelayPeers() {
  if (isPreview()) return;
  const res = await bridgePost("v1/relay/state", { sentinel: false, busy: false, activity: state.terminalScreen, build: 118 }, state.csrfToken, state.prefs.deviceName);
  if (res.ok) {
    state.relay.peers = res.data?.peers || [];
    state.relay.permissions = res.data?.settings || {};
    // Always bind targetId strictly to the selected targetName (never silently switch to another tablet)
    const matched = state.relay.peers.find(p => p.id === state.relay.targetId)
      || state.relay.peers.find(p => String(p.name || "").toUpperCase() === String(state.relay.targetName || "").toUpperCase())
      || state.relay.peers.find(p => p.online)
      || state.relay.peers[0];
    if (matched) {
      state.relay.targetId = matched.id;
      state.relay.targetName = matched.name;
    }
    // Sync active session if ATLAS or SOVEREIGN called VANGUARD or session is still open
    const active = (res.data?.sessions || []).find(s => s.kind === "intercom" && s.status === "active");
    if (active && active.id !== state.relay.sid) {
      state.relay.sid = active.id;
      state.relay.lastSeq = 0;
      startRelayRxLoop();
    } else if (!active && state.relay.sid && !state.relay.live && !state.relay.starting) {
      stopRelayRxLoop();
      state.relay.sid = "";
    }
    if (!state.relay.live && !state.relay.starting) render();
  }
}

let rxBusy = false;
function startRelayRxLoop() {
  if (state.relay.rxTimer) return;
  state.relay.rxTimer = setInterval(async () => {
    if (!state.relay.sid || state.relay.live || rxBusy || isPreview()) return;
    rxBusy = true;
    try {
      const url = bridgeUrl(`v1/relay/session/${encodeURIComponent(state.relay.sid)}/audio`) + `?after=${state.relay.lastSeq}`;
      const res = await fetch(url, { credentials: "same-origin", cache: "no-store", headers: { "X-Astra-Device-Name": state.prefs.deviceName } });
      if (res.ok) {
        const data = await res.json().catch(() => null);
        if (data && typeof data === "object") {
          const seq = Number(data.sequence || 0);
          if (seq > state.relay.lastSeq) state.relay.lastSeq = seq;
          const pcmBytes = decodeBase64Pcm(data.pcm || "");
          if (pcmBytes && pcmBytes.byteLength >= 2) {
            playIncomingPcm16k(pcmBytes);
            state.relay.status = `🔊 Receiving live audio from ${state.relay.targetName}…`;
            updateRelayDom();
          }
        }
      }
    } catch (_) {
    } finally {
      rxBusy = false;
    }
  }, 180);
}

function stopRelayRxLoop() {
  if (state.relay.rxTimer) { clearInterval(state.relay.rxTimer); state.relay.rxTimer = null; }
}

function updateRelayDom() {
  const btn = document.getElementById("ptt-ring-btn");
  const lbl = document.getElementById("ptt-ring-lbl");
  const st = document.getElementById("relay-status-text");
  if (btn) btn.classList.toggle("live", state.relay.live);
  if (lbl) lbl.textContent = state.relay.live ? "TRANSMITTING" : "HOLD TALK";
  if (st) st.textContent = state.relay.status;
}

let sendQueue = Promise.resolve();
function enqueueRelayChunk(chunk) {
  if (!state.relay.sid || !chunk || chunk.byteLength < 2) return;
  const sid = encodeURIComponent(state.relay.sid);
  const evenLen = chunk.byteLength - (chunk.byteLength % 2);
  const body = chunk.slice(0, evenLen);
  sendQueue = sendQueue.then(async () => {
    if (!state.relay.sid) return;
    const res = await bridgePost(`v1/relay/session/${sid}/audio`, null, state.csrfToken, state.prefs.deviceName, body, "application/octet-stream");
    if (!res.ok) {
      state.relay.status = `Audio error: ${res.data?.error?.message || res.status}`;
      updateRelayDom();
    }
  }).catch(() => {});
}

let micStartPromise = null;
async function beginRelayPtt(ev) {
  if (ev) ev.preventDefault();
  if (state.relay.live || state.relay.starting) return;
  unlockRelayAudioOut();
  state.relay.starting = true;
  state.relay.live = true;
  state.relay.status = `Live to ${state.relay.targetName}…`;
  updateRelayDom();
  if (isPreview()) { state.relay.starting = false; return; }
  micStartPromise = (async () => {
    try {
      await bridgePost("v1/relay/state", { sentinel: false, busy: false, activity: "relay", build: 118 }, state.csrfToken, state.prefs.deviceName);
      if (!state.relay.targetId) await refreshRelayPeers();
      if (!state.relay.sid && state.relay.targetId) {
        const req = await bridgePost("v1/relay/request", {
          id: "mob_" + Date.now(),
          target: state.relay.targetId,
          kind: "intercom",
          instant: Boolean(state.prefs.relayInstant),
        }, state.csrfToken, state.prefs.deviceName);
        if (req.ok && req.data?.id) {
          state.relay.sid = req.data.id;
          state.relay.lastSeq = 0;
          startRelayRxLoop();
        } else {
          state.relay.status = req.data?.error?.message || req.data?.message || `RELAY session error (${req.status})`;
          state.relay.live = false;
          updateRelayDom();
          return;
        }
      }
      if (state.relay.sid) {
        const ts = await bridgePost(`v1/relay/session/${encodeURIComponent(state.relay.sid)}/control`, { action: "talk_start" }, state.csrfToken, state.prefs.deviceName);
        if (!ts.ok) {
          state.relay.status = ts.data?.error?.message || `talk_start failed (${ts.status})`;
          state.relay.live = false;
          updateRelayDom();
          return;
        }
        await startLiveRelayMic(enqueueRelayChunk);
      }
    } catch (_) {
      state.relay.live = false;
      state.relay.status = "Allow microphone access in Safari Settings.";
    } finally {
      state.relay.starting = false;
      updateRelayDom();
    }
  })();
}

async function endRelayPtt(ev) {
  if (ev) ev.preventDefault();
  if (!state.relay.live && !state.relay.starting) return;
  if (micStartPromise) { await micStartPromise; micStartPromise = null; }
  state.relay.live = false;
  updateRelayDom();
  if (isPreview()) return;
  await stopLiveRelayMic(enqueueRelayChunk);
  await sendQueue;
  if (state.relay.sid) {
    await bridgePost(`v1/relay/session/${encodeURIComponent(state.relay.sid)}/control`, { action: "talk_stop" }, state.csrfToken, state.prefs.deviceName);
    state.relay.status = `Connected to ${state.relay.targetName} — listening for reply`;
  }
  updateRelayDom();
}

async function endRelaySession() {
  stopRelayRxLoop();
  if (state.relay.sid && !isPreview()) {
    await bridgePost(`v1/relay/session/${encodeURIComponent(state.relay.sid)}/control`, { action: "disconnect" }, state.csrfToken, state.prefs.deviceName).catch(() => {});
  }
  state.relay.sid = "";
  state.relay.lastSeq = 0;
  state.relay.status = "Intercom disconnected";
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

/* ---------- Resolve Configurable Home Lighting Slots ---------- */
function resolveHomeSlots() {
  const areas = (state.home?.areas || []).filter(r => r.count);
  const allLights = areas.flatMap(a => (a.lights || []).map(l => ({ ...l, areaName: a.name })));
  const pins = Array.isArray(state.prefs.pinnedSlots) ? state.prefs.pinnedSlots : ["", "", "", ""];
  const resolved = [];
  for (let i = 0; i < 4; i++) {
    const spec = pins[i] || "";
    if (spec.startsWith("area:")) {
      const id = spec.slice(5);
      const a = areas.find(x => String(x.id ?? x.name) === id);
      if (a) {
        const lit = a.on > 0;
        const pct = lit ? Math.round(a.lights.filter(l => l.state === "on").reduce((s, l) => s + (l.brightness_percent ?? 100), 0) / Math.max(1, a.on)) : 0;
        resolved.push({ label: a.name, lit, pct, toggle: () => toggleArea(a, !lit) });
        continue;
      }
    } else if (spec.startsWith("light:")) {
      const eid = spec.slice(6);
      const l = allLights.find(x => x.entity_id === eid);
      if (l) {
        const lit = l.state === "on";
        resolved.push({ label: l.name, lit, pct: lit ? (l.brightness_percent ?? 100) : 0, toggle: () => setLight(l.entity_id, { power: !lit }) });
        continue;
      }
    }
    if (i < 2 && areas[i]) {
      const a = areas[i];
      const lit = a.on > 0;
      const pct = lit ? Math.round(a.lights.filter(l => l.state === "on").reduce((s, l) => s + (l.brightness_percent ?? 100), 0) / Math.max(1, a.on)) : 0;
      resolved.push({ label: a.name, lit, pct, toggle: () => toggleArea(a, !lit) });
    }
  }
  return resolved;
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
          state.authenticated = true; state.csrfToken = res.data.csrf_token;
          await refreshAll(); syncWakeLock();
        } else { state.loginError = "Invalid access passphrase."; render(); }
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
    el("span", { className: "cam-bracket tl" }), el("span", { className: "cam-bracket tr" }),
    el("span", { className: "cam-bracket bl" }), el("span", { className: "cam-bracket br" }),
    el("div", { className: "cam-hud-top" },
      el("span", { className: "cam-live-tag" }, el("span", { className: "cam-live-dot" }), camName),
      el("button", { type: "button", className: "cam-sentinel-tag", text: state.sentinel.armed ? "SENTINEL · ARMED" : "SENTINEL", onClick: toggleSentinel })
    ),
    el("div", { className: "cam-hud-bottom" },
      el("button", { type: "button", className: "cam-hud-btn", text: state.cameraMuted ? "🔇 MUTED" : "🔊 AUDIO", onClick: () => { state.cameraMuted = !state.cameraMuted; render(); } }),
      el("div", { className: "row-wrap" },
        state.cameras.length > 1 ? el("button", {
          type: "button", className: "cam-hud-btn", text: "NEXT ↻",
          onClick: () => {
            const idx = state.cameras.findIndex(c => c.id === state.activeCameraId);
            const next = state.cameras[(idx + 1) % state.cameras.length];
            if (next) { resetCameraVideo(); openCameraStream(next.id); }
          },
        }) : null,
        el("button", { type: "button", className: "cam-hud-btn", text: "ALL ⊞", onClick: () => { state.envTab = "cameras"; go("lighting"); } })
      )
    )
  );
  if (state.cameraUrl) mountCameraVideo(box, state.cameraUrl, state.cameraMuted);
  return box;
}

function renderHome() {
  const slots = resolveHomeSlots();
  const primarySlots = slots.slice(0, 2);
  const extraSlots = slots.slice(2);
  const activeTimers = state.timers.filter(t => timerRem(t) > 0);

  const bulbCol = el("div", { className: "bulb-orbit-col" },
    ...primarySlots.map((s, idx) => el("button", {
      type: "button",
      className: "float-bulb-btn" + (s.lit ? " is-lit" : "") + (idx === 1 ? " stagger" : ""),
      onClick: s.toggle,
    },
      el("span", { className: "bulb-halo" }, bulbSvg(s.lit, 42)),
      el("div", {}, el("div", { className: "bulb-room-name", text: s.label }), el("div", { className: "bulb-room-pct", text: s.lit ? `${s.pct}%` : "OFF" }))
    ))
  );

  const relayBtn = el("button", {
    type: "button", className: "relay-sonar-btn", "aria-label": "Open RELAY Intercom",
    onClick: () => { go("relay"); refreshRelayPeers(); },
  },
    el("canvas", { id: "relay-sonar", className: "relay-sonar-canvas", width: 236, height: 236 }),
    el("span", { className: "relay-sonar-lbl", text: "RELAY" })
  );

  // Additional scrollable Home Widgets (Now Playing, Timers, Agenda/School, Transfers, Extra Pinned Lights)
  const widgets = el("div", { className: "home-widget-grid" },
    el("button", { type: "button", className: "home-widget-tile", onClick: () => go("entertainment") },
      el("span", { className: "micro", text: state.audio.playing ? "NOW PLAYING" : "AUDIO & PLEX" }),
      el("strong", { text: state.audio.title }),
      el("span", { className: "ent-sub", text: state.audio.playing ? "Tap to control" : "Loveline · Plex · Radio" })
    ),
    el("button", { type: "button", className: "home-widget-tile", onClick: () => go("clock") },
      el("span", { className: "micro", text: activeTimers.length ? "ACTIVE TIMER" : "CLOCK STUDIO" }),
      el("strong", { text: activeTimers.length ? fmtDur(timerRem(activeTimers[0])) : fmtDate() }),
      el("span", { className: "ent-sub", text: activeTimers.length ? activeTimers[0].label : "Timers · Alarms · Ambient" })
    ),
    el("button", { type: "button", className: "home-widget-tile", onClick: () => { state.draft = "What is on my calendar and Jensen's school lunch today?"; go("voice"); } },
      el("span", { className: "micro", text: "AGENDA & SCHOOL" }),
      el("strong", { text: "Daily Briefing" }),
      el("span", { className: "ent-sub", text: "Calendar · CPS Lunch" })
    ),
    el("button", { type: "button", className: "home-widget-tile", onClick: () => { state.entTab = "downloads"; loadDownloads(); go("entertainment"); } },
      el("span", { className: "micro", text: "TRANSFERS" }),
      el("strong", { text: state.downloads?.vpn?.protected ? "VPN Protected" : "Transfer Deck" }),
      el("span", { className: "ent-sub", text: state.downloads ? `${(state.downloads.torrents || []).length} active` : "Tap to inspect queue" })
    ),
    ...extraSlots.map(s => el("button", { type: "button", className: "home-widget-tile", onClick: s.toggle },
      el("span", { className: "micro", text: "PINNED LIGHT" }),
      el("strong", { text: s.label }),
      el("span", { className: "ent-sub", text: s.lit ? `${s.pct}% · Illuminated` : "Off" })
    ))
  );

  return el("section", { className: "screen" },
    el("div", { className: "core-hero", role: "button", tabindex: "0", onClick: () => go("voice") },
      el("canvas", { id: "core-canvas", className: "core-canvas", width: 740, height: 348 }),
      el("div", { className: "core-label", text: state.thinking ? "ASTRA · REASONING" : "ASTRA · INTELLIGENCE ACTIVE" })
    ),
    buildCameraHoloBox(),
    el("div", { className: "home-lower-field" }, bulbCol, relayBtn),
    widgets
  );
}

function renderEnvironment() {
  const rooms = (state.home?.areas || []).filter(r => r.count);
  const allLights = rooms.flatMap(r => (r.lights || []).map(l => ({ ...l, areaName: r.name })));

  const tabs = el("div", { className: "beam-tabs" },
    el("button", { type: "button", className: "beam-tab", "aria-pressed": String(state.envTab === "lights"), text: "Rooms", onClick: () => { state.envTab = "lights"; state.room = null; render(); } }),
    el("button", { type: "button", className: "beam-tab", "aria-pressed": String(state.envTab === "all"), text: `All Devices (${allLights.length})`, onClick: () => { state.envTab = "all"; render(); } }),
    el("button", { type: "button", className: "beam-tab", "aria-pressed": String(state.envTab === "cameras"), text: `Cameras (${state.cameras.length})`, onClick: () => { state.envTab = "cameras"; render(); } })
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

  const renderDeviceRow = (light, showArea = false) => {
    const on = light.state === "on";
    const pct = on ? (light.brightness_percent ?? 100) : 0;
    const pctNode = el("div", { className: "bulb-room-pct", text: on ? `${pct}%` : "OFF" });
    return el("div", { className: "env-device-row" },
      el("button", {
        type: "button", className: "float-bulb-btn" + (on ? " is-lit" : ""),
        disabled: light.available === false || state.lightBusy,
        onClick: () => setLight(light.entity_id, { power: !on }),
      },
        el("span", { className: "bulb-halo" }, bulbSvg(on, 36)),
        el("div", {},
          el("div", { className: "bulb-room-name", text: showArea ? `${light.name} · ${light.areaName}` : light.name }),
          pctNode
        )
      ),
      light.can_dim ? el("input", {
        type: "range", min: 0, max: 100, value: pct, className: "plasma-slider",
        disabled: light.available === false || state.lightBusy,
        onInput: e => { const v = Number(e.target.value); pctNode.textContent = v > 0 ? `${v}%` : "OFF"; },
        onChange: e => { const v = Number(e.target.value); setLight(light.entity_id, v <= 0 ? { power: false } : { brightness: v }); },
      }) : null
    );
  };

  if (state.envTab === "all") {
    return el("section", { className: "screen" },
      tabs,
      ...allLights.map(l => renderDeviceRow(l, true))
    );
  }

  // Inside a specific room's Fixture Bay
  const activeRoom = rooms.find(r => String(r.id ?? r.name) === String(state.room));
  if (activeRoom) {
    return el("section", { className: "screen" },
      tabs,
      el("div", { className: "row-between" },
        el("button", { type: "button", className: "chip", text: "‹ All Rooms", onClick: () => { state.room = null; render(); } }),
        el("strong", { className: "ent-title", text: activeRoom.name }),
        el("div", { className: "row-wrap" },
          el("button", { type: "button", className: "chip active", text: "All On", onClick: () => toggleArea(activeRoom, true) }),
          el("button", { type: "button", className: "chip", text: "All Off", onClick: () => toggleArea(activeRoom, false) })
        )
      ),
      ...(activeRoom.lights || []).map(l => renderDeviceRow(l, false))
    );
  }

  // Overview: Photonic Reactor + Isometric Blueprint + EVERY Room below
  const lit = allLights.filter(l => l.state === "on");
  const avg = lit.length ? Math.round(lit.reduce((s, l) => s + (l.brightness_percent ?? 100), 0) / lit.length) : 0;
  const applyAll = async (pct) => {
    for (const l of allLights) await setLight(l.entity_id, pct <= 0 ? { power: false } : { brightness: pct });
  };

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
    // EVERY Room in Home Assistant (no rooms skipped!)
    ...rooms.map(r => {
      const on = r.on > 0;
      const rPct = on ? Math.round(r.lights.filter(l => l.state === "on").reduce((s, l) => s + (l.brightness_percent ?? 100), 0) / Math.max(1, r.on)) : 0;
      return el("div", { className: "env-device-row" },
        el("div", { className: "row-between" },
          el("button", { type: "button", className: "float-bulb-btn" + (on ? " is-lit" : ""), onClick: () => toggleArea(r, !on) },
            el("span", { className: "bulb-halo" }, bulbSvg(on, 36)),
            el("div", {}, el("div", { className: "bulb-room-name", text: `${r.name} (${r.on}/${r.count})` }), el("div", { className: "bulb-room-pct", text: on ? `${rPct}%` : "OFF" }))
          ),
          el("button", { type: "button", className: "chip", text: "Devices ›", onClick: () => { state.room = r.id ?? r.name; render(); } })
        )
      );
    })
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
      el("div", { className: "node-strip" }, ...[5, 10, 15, 25].map(m => el("button", { type: "button", className: "dur-node", text: `${m}m`, onClick: () => { nt.h = 0; nt.m = m; nt.s = 0; render(); } }))),
      el("button", {
        type: "button", className: "start-pulse-ring", text: "START",
        onClick: () => {
          const total = nt.h * 3600 + nt.m * 60 + nt.s;
          if (total <= 0) return;
          state.timers.unshift({ id: "t" + Date.now(), label: `${fmtDur(total)} Timer`, totalSec: total, remainingSec: total, running: true, endsAt: Date.now() + total * 1000 });
          saveJson(STORAGE_TIMERS, state.timers); render();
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
      el("div", { className: "row-between" }, ...days.map((d, i) => el("button", { type: "button", className: "chip", "aria-pressed": String(na.days.includes(i)), text: d, onClick: () => { na.days = na.days.includes(i) ? na.days.filter(x => x !== i) : [...na.days, i].sort(); render(); } }))),
      el("button", { type: "button", className: "holo-btn primary", text: "Add Alarm", onClick: () => { state.alarms.push({ id: "a" + Date.now(), label: "Alarm", hour: na.h, minute: na.m, days: [...na.days], enabled: true }); saveJson(STORAGE_ALARMS, state.alarms); render(); } }),
      ...state.alarms.map(a => {
        const d = new Date(); d.setHours(a.hour, a.minute, 0, 0);
        return el("div", { className: "holo-pane" }, el("div", { className: "row-between" },
          el("strong", { text: fmtClock(d) }),
          el("div", { className: "row-wrap" },
            el("button", { type: "button", className: "chip" + (a.enabled ? " active" : ""), text: a.enabled ? "ON" : "OFF", onClick: () => { a.enabled = !a.enabled; saveJson(STORAGE_ALARMS, state.alarms); render(); } }),
            el("button", { type: "button", className: "chip", text: "✕", onClick: () => { state.alarms = state.alarms.filter(x => x.id !== a.id); saveJson(STORAGE_ALARMS, state.alarms); render(); } })
          )
        ));
      })
    );
  }
  const sw = state.stopwatch;
  const ms = sw.running ? sw.elapsedMs + (Date.now() - sw.startedAt) : sw.elapsedMs;
  return el("section", { className: "screen" },
    tabs,
    el("div", { className: "astro-stage" },
      el("canvas", { id: "astro-canvas", className: "astro-canvas", width: 680, height: 484, "data-prog": (((ms / 1000) % 60) / 60).toFixed(2) }),
      el("div", { className: "astro-readout" }, el("span", { id: "sw-val", className: "astro-time", text: fmtSw(ms) }), el("span", { className: "astro-sub", text: "STOPWATCH" }))
    ),
    el("div", { className: "node-strip" },
      el("button", { type: "button", className: "dur-node", text: "Lap", disabled: !sw.running, onClick: () => { sw.laps.unshift(fmtSw(sw.elapsedMs + (Date.now() - sw.startedAt))); render(); } }),
      el("button", { type: "button", className: "start-pulse-ring", text: sw.running ? "PAUSE" : "START", onClick: () => { if (sw.running) { sw.elapsedMs += Date.now() - sw.startedAt; sw.running = false; } else { sw.startedAt = Date.now(); sw.running = true; } render(); } }),
      el("button", { type: "button", className: "dur-node", text: "Reset", onClick: () => { sw.running = false; sw.elapsedMs = 0; sw.laps = []; render(); } })
    )
  );
}

function renderTerminalDownloads() {
  const d = state.downloads;
  const torrents = d?.torrents || [];
  const dl = fmtSpeed(d?.transfer?.dl_info_speed || d?.dl_speed || 0);
  const ul = fmtSpeed(d?.transfer?.up_info_speed || d?.up_speed || 0);
  return el("div", { className: "screen" },
    el("div", { className: "holo-pane" },
      el("div", { className: "row-between" },
        el("span", { className: "micro", text: "TRANSFER CONTROL" }),
        el("span", { className: "chip active", text: d?.vpn?.protected ? "VPN PROTECTED" : "VPN STATUS" })
      ),
      el("div", { className: "row-between" }, el("span", { text: `↓ ${dl}` }), el("span", { text: `↑ ${ul}` })),
      state.dlStatusMsg ? el("span", { className: "ent-sub", text: state.dlStatusMsg }) : null,
      el("button", { type: "button", className: "holo-btn primary", disabled: state.dlLoading, text: state.dlLoading ? "Refreshing…" : "Refresh Queue", onClick: loadDownloads })
    ),
    ...torrents.map(t => {
      const pct = Math.round((t.progress || 0) * 100);
      const fill = el("div", { className: "dl-fill" });
      fill.style.width = `${pct}%`;
      return el("div", { className: "holo-pane" },
        el("div", { className: "row-between" }, el("strong", { text: t.name }), el("span", { className: "micro", text: `${pct}%` })),
        el("div", { className: "dl-bar" }, fill),
        el("div", { className: "row-wrap" },
          el("button", { type: "button", className: "chip", text: "Pause", onClick: () => controlTorrent(t.hash, "pause") }),
          el("button", { type: "button", className: "chip", text: "Resume", onClick: () => controlTorrent(t.hash, "resume") }),
          el("button", { type: "button", className: "chip", text: "Recheck", onClick: () => controlTorrent(t.hash, "recheck") })
        )
      );
    })
  );
}

function renderEntertainment() {
  const tabs = el("div", { className: "beam-tabs" },
    ...[["cinema", "Cinema"], ["music", "Music"], ["space", "Space"], ["downloads", "Transfers"]].map(([k, lbl]) =>
      el("button", {
        type: "button", className: "beam-tab", "aria-pressed": String(state.entTab === k), text: lbl,
        onClick: () => { state.entTab = k; if (k === "downloads") loadDownloads(); if (k === "cinema") loadPlex(); render(); },
      })
    )
  );
  if (state.entTab === "downloads") return el("section", { className: "screen" }, tabs, renderTerminalDownloads());
  if (state.entTab === "cinema") {
    const px = state.plex;
    return el("section", { className: "screen" },
      tabs,
      px.playingUrl ? el("div", { className: "holo-pane" },
        el("div", { className: "row-between" }, el("strong", { text: px.playingTitle }), el("button", { type: "button", className: "chip", text: "Close", onClick: () => { px.playingUrl = ""; render(); } })),
        el("video", { src: px.playingUrl, controls: "true", autoplay: "true", playsinline: "true" })
      ) : null,
      el("form", { className: "row-between", onSubmit: e => { e.preventDefault(); searchPlex(px.query); } },
        el("input", { type: "text", className: "holo-input", value: px.query, placeholder: "Search Plex library…", onInput: e => { px.query = e.target.value; } }),
        el("button", { type: "submit", className: "holo-btn primary", text: "Go" })
      ),
      px.sections.length ? el("div", { className: "row-wrap" }, ...px.sections.map(s => el("button", { type: "button", className: "chip" + (px.activeSection === (s.title || s.key) ? " active" : ""), text: s.title || s.name, onClick: () => browsePlexSection(s) }))) : null,
      px.error ? el("p", { className: "ent-sub", text: px.error }) : null,
      px.loading ? el("p", { className: "ent-sub", text: "Loading Plex…" }) : null,
      el("div", { className: "swatch-grid" },
        ...(px.items.length ? px.items : px.continueList).slice(0, 16).map(item => el("button", { type: "button", className: "art-card", onClick: () => playPlexItem(item) },
          el("img", { src: item.art || item.thumb ? bridgeUrl(`v1/media/plex/artwork/${String(item.thumb || item.art).replace(/^\/+/, "")}`) : "/ambient/atomic.jpg", alt: item.title || "Plex" }),
          el("span", { text: item.title || "Play" })
        ))
      )
    );
  }

  return el("section", { className: "screen" },
    tabs,
    el("div", { className: "prism-stage" },
      el("div", { className: "prism-holo-box" }, el("img", { src: state.entTab === "space" ? "/ambient/heliopause.jpg" : "/ambient/deepspace.jpg", alt: "Holographic projection" })),
      el("div", { className: "emitter-base", "aria-hidden": "true" }),
      el("canvas", { id: "wave-canvas", className: "wave-canvas", width: 740, height: 136 }),
      el("h2", { className: "ent-title", text: state.audio.title }),
      el("p", { className: "ent-sub", text: state.audio.error || state.audio.sub }),
      el("div", { className: "orb-transport" },
        el("button", { type: "button", className: "orb-btn", "aria-label": "Jupiter Radio", text: "⏮", onClick: () => startSpaceRadio("jove-jupiter-samples") }),
        el("button", { type: "button", className: "orb-btn main", "aria-label": "Play or Pause", text: state.audio.playing ? "⏸" : "▶", onClick: () => { if (state.audio.playing) { stopAudioStream(); state.audio.playing = false; render(); } else startLoveline(); } }),
        el("button", { type: "button", className: "orb-btn", "aria-label": "Solar Burst", text: "⏭", onClick: () => startSpaceRadio("jove-solar-2000") })
      )
    ),
    el("div", { className: "hex-grid" },
      el("button", { type: "button", className: "hex-pod", onClick: () => startSpaceRadio("jove-jupiter-samples") }, el("span", { text: "📡" }), el("div", {}, el("strong", { text: "NASA Space Radio" }), el("small", { text: "Jupiter JOVE" }))),
      el("button", { type: "button", className: "hex-pod", onClick: () => { state.entTab = "cinema"; loadPlex(); render(); } }, el("span", { text: "🎬" }), el("div", {}, el("strong", { text: "Plex Cinema" }), el("small", { text: "Watch Library" }))),
      el("button", { type: "button", className: "hex-pod", onClick: startLoveline }, el("span", { text: "♡" }), el("div", {}, el("strong", { text: "Loveline" }), el("small", { text: "Live Stream" }))),
      el("button", { type: "button", className: "hex-pod", onClick: () => { state.entTab = "downloads"; loadDownloads(); render(); } }, el("span", { text: "⇅" }), el("div", {}, el("strong", { text: "Transfers" }), el("small", { text: "Queue & VPN" })))
    )
  );
}

function renderAstra() {
  return el("section", { className: "screen" },
    el("div", { className: "core-hero" },
      el("canvas", { id: "core-canvas", className: "core-canvas", width: 740, height: 348 }),
      el("div", { className: "core-label", text: state.thinking ? "ASTRA · REASONING" : "ASTRA · LISTENING" })
    ),
    ...state.turns.slice(-6).map(t => el("div", { className: `chat-bubble ${t.role}` }, el("span", { className: "micro", text: t.role === "user" ? state.prefs.deviceName : "ASTRA" }), el("div", { text: t.text }))),
    el("form", {
      className: "holo-pane",
      onSubmit: async e => {
        e.preventDefault();
        const msg = state.draft.trim();
        if (!msg || state.thinking) return;
        state.turns.push({ role: "user", text: msg }); state.draft = ""; state.thinking = true; render();
        let reply = "ASTRA Core processed your request.";
        if (!isPreview()) {
          try {
            const res = await apiPost(terminalApi + "/command", { text: msg });
            reply = res.ok && res.data?.response ? res.data.response : "Core did not return a reply.";
          } catch (_) { reply = "Connection lost."; }
        }
        state.turns.push({ role: "assistant", text: reply }); state.thinking = false; render();
      },
    },
      el("input", { id: "terminal-command-text", type: "text", className: "holo-input", value: state.draft, placeholder: "Ask ASTRA anything…", onInput: e => { state.draft = e.target.value; } }),
      el("button", { type: "submit", className: "holo-btn primary", disabled: state.thinking, text: state.thinking ? "Reasoning…" : "Transmit" })
    )
  );
}

function renderRelay() {
  const peers = state.relay.peers.length ? state.relay.peers : [{ id: "", name: "ATLAS", online: true }, { id: "", name: "SOVEREIGN", online: true }];
  const ptt = el("button", {
    id: "ptt-ring-btn",
    type: "button",
    className: "ptt-ring" + (state.relay.live ? " live" : ""),
    onPointerDown: beginRelayPtt,
    onPointerUp: endRelayPtt,
    onPointerCancel: endRelayPtt,
    onContextMenu: e => e.preventDefault(),
  }, el("span", { text: "🎙" }), el("span", { id: "ptt-ring-lbl", text: state.relay.live ? "TRANSMITTING" : "HOLD TALK" }));

  return el("section", { className: "screen" },
    el("div", { className: "core-hero" },
      el("span", { className: "micro", text: "RELAY // INSTANT INTERCOM" }),
      el("h2", { className: "ent-title", text: state.relay.targetName }),
      el("div", { className: "row-wrap" },
        ...peers.map(p => el("button", {
          type: "button", className: "chip" + (state.relay.targetName === p.name ? " active" : ""),
          text: `${p.name}${p.online ? " ●" : ""}`,
          onClick: async () => {
            if (state.relay.sid && state.relay.targetId !== p.id) await endRelaySession();
            state.relay.targetId = p.id;
            state.relay.targetName = p.name;
            state.relay.status = `Ready — hold TALK for ${p.name}`;
            render();
          },
        }))
      ),
      ptt,
      el("p", { id: "relay-status-text", className: "ent-sub", text: state.relay.status }),
      el("div", { className: "row-wrap" },
        state.relay.sid ? el("button", { type: "button", className: "holo-btn", text: "End Intercom", onClick: endRelaySession }) : null,
        el("button", { type: "button", className: "chip active", text: "🎙 Message Jensen (iPad / Kids)", onClick: () => { state.kidsMsg.open = true; render(); } }),
        el("button", { type: "button", className: "chip", text: "Refresh Tablets", onClick: refreshRelayPeers })
      )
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
    el("div", { className: "hex-grid" }, ...items.map(([ic, title, fn]) => el("button", { type: "button", className: "hex-pod", onClick: fn }, el("span", { text: ic }), el("strong", { text: title }))))
  );
}

/* ---------- 1:1 SETTINGS MATCHING astra-terminal (ALL 11 CATEGORIES) ---------- */
function renderSettings() {
  const p = state.prefs;
  const catBar = el("div", { className: "settings-cat-strip" },
    ...SETTINGS_CATS.map(c => el("button", {
      type: "button", className: "chip" + (state.settingsCat === c.key ? " active" : ""),
      text: c.label,
      onClick: () => { state.settingsCat = c.key; if (c.key === "relay") refreshRelayPeers(); render(); },
    }))
  );

  let panel;
  if (state.settingsCat === "appearance") {
    panel = el("div", { className: "holo-pane" },
      el("span", { className: "micro", text: "APPEARANCE · 8 HORIZON THEMES" }),
      el("div", { className: "swatch-grid" }, ...THEMES.map(t => el("button", { type: "button", className: "swatch-btn", "aria-pressed": String(p.theme === t.key), onClick: () => { p.theme = t.key; savePrefs(); render(); } }, el("span", { className: `swatch-bar sw-${t.key}` }), el("strong", { text: t.label })))),
      el("div", { className: "row-wrap" },
        el("button", { type: "button", className: "chip" + (p.nightRedShift ? " active" : ""), text: "Night Red Shift", onClick: () => { p.nightRedShift = !p.nightRedShift; savePrefs(); render(); } }),
        el("button", { type: "button", className: "chip" + (p.compactDensity ? " active" : ""), text: "Compact Density", onClick: () => { p.compactDensity = !p.compactDensity; savePrefs(); render(); } }),
        el("button", { type: "button", className: "chip" + (p.highContrastBorders ? " active" : ""), text: "High-Contrast Borders", onClick: () => { p.highContrastBorders = !p.highContrastBorders; savePrefs(); render(); } })
      )
    );
  } else if (state.settingsCat === "home") {
    const areas = (state.home?.areas || []).filter(r => r.count);
    const slotSelect = (idx) => {
      const sel = el("select", { className: "holo-select", "aria-label": `Home light slot ${idx + 1}`, onChange: e => { p.pinnedSlots[idx] = e.target.value; savePrefs(); render(); } },
        el("option", { value: "", text: `Slot ${idx + 1} · Auto` }),
        ...areas.map(a => el("option", { value: `area:${a.id ?? a.name}`, text: `Room · ${a.name}` })),
        ...areas.flatMap(a => (a.lights || []).map(l => el("option", { value: `light:${l.entity_id}`, text: `Light · ${l.name} (${a.name})` })))
      );
      sel.value = (p.pinnedSlots && p.pinnedSlots[idx]) || "";
      return sel;
    };
    panel = el("div", { className: "holo-pane" },
      el("span", { className: "micro", text: "HOME SCREEN LAYOUT & FEATURED CAMERA" }),
      el("div", { className: "row-wrap" }, ...["intelligence", "guardian", "entertainment", "surveillance"].map(l => el("button", { type: "button", className: "chip" + (p.homeLayout === l ? " active" : ""), text: l.toUpperCase(), onClick: () => { p.homeLayout = l; savePrefs(); render(); } }))),
      el("span", { className: "micro", text: "FEATURED HOME CAMERA" }),
      el("div", { className: "row-wrap" }, ...state.cameras.map(c => el("button", { type: "button", className: "chip" + (state.defaultCamera === c.id ? " active" : ""), text: c.name, onClick: () => { resetCameraVideo(); openCameraStream(c.id); } }))),
      el("span", { className: "micro", text: "HOME PINNED LIGHTING SLOTS (1–4)" }),
      slotSelect(0), slotSelect(1), slotSelect(2), slotSelect(3)
    );
  } else if (state.settingsCat === "ambient") {
    panel = el("div", { className: "holo-pane" },
      el("span", { className: "micro", text: "DISPLAY & AMBIENT ART CLOCK" }),
      el("button", { type: "button", className: "holo-btn primary", text: "Start Ambient Screensaver Now", onClick: openAmbient }),
      el("div", { className: "row-wrap" },
        el("button", { type: "button", className: "chip" + (p.wake ? " active" : ""), text: p.wake ? "Keep Awake: ON" : "Keep Awake: OFF", onClick: () => { p.wake = !p.wake; savePrefs(); render(); } }),
        el("button", { type: "button", className: "chip" + (p.ambientEnabled ? " active" : ""), text: p.ambientEnabled ? `Auto: ${p.ambientTimeoutMin}m` : "Auto: OFF", onClick: () => { p.ambientEnabled = !p.ambientEnabled; savePrefs(); render(); } }),
        el("button", { type: "button", className: "chip" + (p.ambientShowSeconds ? " active" : ""), text: "Show Seconds", onClick: () => { p.ambientShowSeconds = !p.ambientShowSeconds; savePrefs(); render(); } }),
        el("button", { type: "button", className: "chip" + (p.ambientShowDate ? " active" : ""), text: "Show Date", onClick: () => { p.ambientShowDate = !p.ambientShowDate; savePrefs(); render(); } }),
        el("button", { type: "button", className: "chip" + (p.ambientNightDim ? " active" : ""), text: "Night Dimming", onClick: () => { p.ambientNightDim = !p.ambientNightDim; savePrefs(); render(); } })
      ),
      el("div", { className: "swatch-grid" }, ...ARTWORKS.map(a => el("button", { type: "button", className: "art-card", "aria-pressed": String(p.ambientArt === a.key), onClick: () => { p.ambientArt = a.key; savePrefs(); render(); } }, el("img", { src: a.src, alt: a.label }), el("span", { text: a.label }))))
    );
  } else if (state.settingsCat === "accessibility") {
    panel = el("div", { className: "holo-pane" },
      el("span", { className: "micro", text: "ACCESSIBILITY" }),
      el("div", { className: "row-wrap" }, ...[90, 100, 115, 130].map(sz => el("button", { type: "button", className: "chip" + (Number(p.textScale) === sz ? " active" : ""), text: `${sz}% Text`, onClick: () => { p.textScale = sz; savePrefs(); render(); } }))),
      el("div", { className: "row-wrap" },
        el("button", { type: "button", className: "chip" + (p.reducedMotion ? " active" : ""), text: "Reduced Motion", onClick: () => { p.reducedMotion = !p.reducedMotion; savePrefs(); render(); } }),
        el("button", { type: "button", className: "chip" + (p.highContrastBorders ? " active" : ""), text: "High-Contrast Borders", onClick: () => { p.highContrastBorders = !p.highContrastBorders; savePrefs(); render(); } })
      )
    );
  } else if (state.settingsCat === "voice") {
    panel = el("div", { className: "holo-pane" },
      el("span", { className: "micro", text: "VOICE / ECHO & AI CORE" }),
      el("div", { className: "row-wrap" }, ...["Family", "Adult"].map(prof => el("button", { type: "button", className: "chip" + (p.profile === prof ? " active" : ""), text: `${prof} Profile`, onClick: () => { p.profile = prof; savePrefs(); render(); } }))),
      el("div", { className: "row-wrap" }, ...["Concise", "Balanced", "Detailed"].map(v => el("button", { type: "button", className: "chip" + (p.verbosity === v ? " active" : ""), text: v, onClick: () => { p.verbosity = v; savePrefs(); render(); } }))),
      el("button", { type: "button", className: "chip" + (p.echoFollowup ? " active" : ""), text: p.echoFollowup ? "ECHO Follow-ups: ON" : "ECHO Follow-ups: OFF", onClick: () => { p.echoFollowup = !p.echoFollowup; savePrefs(); render(); } })
    );
  } else if (state.settingsCat === "media") {
    panel = el("div", { className: "holo-pane" },
      el("span", { className: "micro", text: "AUDIO & MEDIA" }),
      el("div", { className: "row-between" }, el("span", { text: "Master Volume" }), el("strong", { text: `${p.volume}%` })),
      el("input", { type: "range", min: 0, max: 100, value: p.volume, className: "plasma-slider", onInput: e => { p.volume = Number(e.target.value); getAudioPlayer().volume = p.volume / 100; savePrefs(); } }),
      el("div", { className: "row-wrap" }, ...["original", "1080p", "720p"].map(q => el("button", { type: "button", className: "chip" + (p.mediaQuality === q ? " active" : ""), text: `Quality: ${q}`, onClick: () => { p.mediaQuality = q; savePrefs(); render(); } }))),
      el("div", { className: "row-wrap" },
        el("button", { type: "button", className: "chip" + (p.autoNext ? " active" : ""), text: "Auto-Next Episode", onClick: () => { p.autoNext = !p.autoNext; savePrefs(); render(); } }),
        el("button", { type: "button", className: "chip" + (p.pauseOnAlert ? " active" : ""), text: "Pause on Alert", onClick: () => { p.pauseOnAlert = !p.pauseOnAlert; savePrefs(); render(); } })
      )
    );
  } else if (state.settingsCat === "clock") {
    panel = el("div", { className: "holo-pane" },
      el("span", { className: "micro", text: "CLOCK & ALARMS" }),
      el("div", { className: "row-wrap" },
        el("button", { type: "button", className: "chip" + (!p.clock24h ? " active" : ""), text: "12-Hour (AM/PM)", onClick: () => { p.clock24h = false; savePrefs(); render(); } }),
        el("button", { type: "button", className: "chip" + (p.clock24h ? " active" : ""), text: "24-Hour", onClick: () => { p.clock24h = true; savePrefs(); render(); } })
      ),
      el("button", { type: "button", className: "holo-btn primary", text: "Open Clock Studio", onClick: () => go("clock") })
    );
  } else if (state.settingsCat === "relay") {
    const perms = state.relay.permissions || {};
    panel = el("div", { className: "holo-pane" },
      el("span", { className: "micro", text: "RELAY INTERCOM & PERMISSIONS" }),
      el("button", { type: "button", className: "chip" + (p.relayInstant ? " active" : ""), text: p.relayInstant ? "Instant-Receive Intercom: ON" : "Instant-Receive: OFF", onClick: () => { p.relayInstant = !p.relayInstant; savePrefs(); render(); } }),
      ...[["intercom", "Push-to-talk intercom"], ["announcements", "Announcements"], ["shared_timers", "Shared timers"], ["playback", "Playback handoff"]].map(([k, lbl]) =>
        el("div", { className: "row-between" }, el("span", { text: lbl }), el("strong", { text: perms[k] === false ? "Blocked" : "Allowed" }))
      ),
      el("button", { type: "button", className: "holo-btn primary", text: "Open RELAY Intercom", onClick: () => { go("relay"); refreshRelayPeers(); } })
    );
  } else if (state.settingsCat === "cortex") {
    panel = el("div", { className: "holo-pane" },
      el("span", { className: "micro", text: "CORTEX MULTI-ACTION PLANNING" }),
      el("button", { type: "button", className: "chip" + (p.cortexConfirm ? " active" : ""), text: p.cortexConfirm ? "Confirm Before Actions: ON" : "Confirm: OFF", onClick: () => { p.cortexConfirm = !p.cortexConfirm; savePrefs(); render(); } })
    );
  } else if (state.settingsCat === "sentinel") {
    panel = el("div", { className: "holo-pane" },
      el("span", { className: "micro", text: "SENTINEL SECURITY MONITORING" }),
      el("div", { className: "row-wrap" },
        el("button", { type: "button", className: "chip" + (state.sentinel.armed ? " active" : ""), text: state.sentinel.armed ? "SENTINEL: ARMED" : "SENTINEL: Disarmed", onClick: toggleSentinel }),
        el("button", { type: "button", className: "chip" + (p.cameraDefaultMuted ? " active" : ""), text: "Start Muted", onClick: () => { p.cameraDefaultMuted = !p.cameraDefaultMuted; state.cameraMuted = p.cameraDefaultMuted; savePrefs(); render(); } }),
        el("button", { type: "button", className: "chip" + (p.autoOpenOnSound ? " active" : ""), text: "Auto-Open on Sound", onClick: () => { p.autoOpenOnSound = !p.autoOpenOnSound; savePrefs(); render(); } }),
        el("button", { type: "button", className: "chip" + (p.wakeClockOnSound ? " active" : ""), text: "Wake Clock on Sound", onClick: () => { p.wakeClockOnSound = !p.wakeClockOnSound; savePrefs(); render(); } })
      ),
      el("span", { className: "micro", text: "ARMED CAMERA" }),
      el("div", { className: "row-wrap" }, ...state.cameras.map(c => el("button", { type: "button", className: "chip" + (state.sentinel.entity === c.id ? " active" : ""), text: c.name, onClick: () => { state.sentinel.entity = c.id; saveJson(STORAGE_SENTINEL, state.sentinel); render(); } })))
    );
  } else {
    panel = el("div", { className: "holo-pane" },
      el("span", { className: "micro", text: "SYSTEM, IDENTITY & CONNECTIONS" }),
      el("input", { type: "text", className: "holo-input", maxlength: 20, value: p.deviceName, placeholder: "Terminal Name (VANGUARD)", onInput: e => { p.deviceName = e.target.value; savePrefs(); } }),
      el("input", { type: "text", className: "holo-input", maxlength: 28, value: p.roomName, placeholder: "Room Assignment", onInput: e => { p.roomName = e.target.value; savePrefs(); } }),
      el("div", { className: "row-between" }, el("span", { text: "ASTRA-CORE" }), el("strong", { text: (state.health?.core || "ONLINE").toUpperCase() })),
      el("div", { className: "row-between" }, el("span", { text: "ASTRA MOBILE" }), el("strong", { text: "2100 · Parity v7" })),
      el("div", { className: "row-wrap" },
        el("button", { type: "button", className: "holo-btn", text: "Open NEXUS", onClick: () => { state.mode = "nexus"; render(); } }),
        el("button", { type: "button", className: "holo-btn", text: "Sign Out", onClick: async () => { await apiPost("/mobile-api/logout", {}); state.authenticated = false; render(); } })
      )
    );
  }

  return el("section", { className: "screen" }, catBar, panel);
}

function renderNexusHome() {
  return el("section", { className: "screen" },
    el("div", { className: "holo-pane" },
      el("span", { className: "micro", text: "NEXUS // HOUSEHOLD STATUS" }),
      el("div", { className: "row-between" }, el("span", { text: "ASTRA Core" }), el("strong", { text: (state.health?.core || "ONLINE").toUpperCase() })),
      el("div", { className: "row-between" }, el("span", { text: "Open Incidents" }), el("strong", { text: String(state.incidents.length) })),
      el("button", { type: "button", className: "holo-btn primary", text: "Return to ASTRA 2100", onClick: () => { state.mode = "terminal"; render(); } })
    ),
    ...state.incidents.slice(0, 6).map(inc => el("div", { className: "holo-pane" }, el("strong", { text: inc.title || inc.service || "Incident" }), el("span", { className: "ent-sub", text: inc.summary || inc.status || "" })))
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
    el("button", { type: "button", className: "dock-btn", "aria-current": match.includes(state.terminalScreen) ? "page" : null, onClick: () => go(k) },
      dockIcon(ic), el("span", { className: "dock-lbl", text: lbl }))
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
  if (sw) { sw.hidden = !state.authenticated; sw.textContent = state.mode === "nexus" ? "2100" : "NEXUS"; sw.onclick = () => { state.mode = state.mode === "nexus" ? "terminal" : "nexus"; render(); }; }
  if (dot) { const c = state.offline ? "err" : state.health?.core === "online" ? "" : "warn"; dot.className = "core-dot" + (c ? " " + c : ""); }
}

function render() {
  renderRibbon();
  renderDock();
  const main = document.getElementById("main-view");
  if (!state.authenticated) { main.replaceChildren(renderLogin()); return; }
  const banner = renderKidsMessageBanner();
  let viewNode;
  if (state.mode === "nexus") {
    viewNode = renderNexusHome();
  } else {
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
    viewNode = (map[state.terminalScreen] || renderHome)();
  }
  if (banner) main.replaceChildren(banner, viewNode);
  else main.replaceChildren(viewNode);
}

/* ---------- ASTRA-KIDS Jensen <-> Dad Voice Messaging on VANGUARD ---------- */
async function refreshKidsMessages() {
  if (!state.authenticated || isPreview()) return;
  try {
    const res = await bridgeGet("v1/relay/kids-messages", state.prefs.deviceName);
    if (!res.ok) return;
    const prevId = state.kidsMsg.latest?.id || "";
    state.kidsMsg.unseen = Number(res.data?.unseen_from_kid || 0);
    state.kidsMsg.latest = res.data?.latest_unseen || null;
    state.kidsMsg.messages = res.data?.messages || [];
    const nextId = state.kidsMsg.latest?.id || "";
    if (nextId !== prevId && !state.kidsMsg.recording) render();
  } catch (_) {}
}

async function sendKidsReplyFromVanguard(text, audioObj = null) {
  state.kidsMsg.sending = true;
  state.kidsMsg.feedback = "Sending reply to Jensen…";
  render();
  try {
    const payload = {
      message: String(text || "").trim(),
      sender_name: `Dad (${state.prefs.deviceName || "VANGUARD"})`,
    };
    if (audioObj && audioObj.b64) {
      payload.audio_b64 = audioObj.b64;
      payload.audio_mime = "audio/wav";
      payload.duration_ms = audioObj.durationMs || 0;
    }
    const res = await bridgePost("v1/relay/kids-reply", payload, state.csrfToken, state.prefs.deviceName);
    if (res.ok) {
      state.kidsMsg.latest = null;
      state.kidsMsg.unseen = 0;
      state.kidsMsg.draft = "";
      state.kidsMsg.feedback = "✓ Sent to Jensen's iPad!";
      setTimeout(() => { state.kidsMsg.feedback = ""; state.kidsMsg.open = false; render(); }, 2500);
    } else {
      state.kidsMsg.feedback = `Send failed (HTTP ${res.status})`;
    }
  } catch (_) {
    state.kidsMsg.feedback = "Could not send reply right now.";
  } finally {
    state.kidsMsg.sending = false;
    render();
  }
}

function renderKidsMessageBanner() {
  const km = state.kidsMsg;
  if (!km.latest && !km.open && !km.feedback) return null;
  const msg = km.latest;
  const playKidAudio = () => {
    if (!msg?.relay_audio_url) return;
    const clean = msg.relay_audio_url.replace(/^\/+/, "");
    playAudioStream(bridgeUrl(clean), 1.0);
  };
  const toggleVoiceRec = async () => {
    if (!km.recording) {
      try {
        await startVoiceNoteMic();
        km.recording = true;
        km.feedback = "🔴 Recording your voice… Tap button again to send!";
        render();
      } catch (_) {
        km.feedback = "Microphone access denied — use quick replies below.";
        render();
      }
    } else {
      km.recording = false;
      const wav = await stopVoiceNoteWav(false);
      await sendKidsReplyFromVanguard(km.draft || "Voice message from Dad!", wav);
    }
  };
  const dismiss = async () => {
    if (km.recording) { km.recording = false; await stopVoiceNoteWav(true); }
    km.latest = null; km.unseen = 0; km.open = false; km.feedback = "";
    bridgePost("v1/relay/kids-messages/ack", {}, state.csrfToken, state.prefs.deviceName).catch(() => {});
    render();
  };

  return el("div", {
    style: "margin:0 0 12px;padding:14px;border-radius:18px;background:linear-gradient(135deg,rgba(236,72,153,0.28),rgba(14,165,233,0.24));border:2px solid #F472B6;box-shadow:0 0 24px rgba(236,72,153,0.35);display:flex;flex-direction:column;gap:10px",
  },
    el("div", { style: "display:flex;align-items:center;justify-content:space-between;gap:8px" },
      el("div", { style: "font-weight:900;font-size:15px;letter-spacing:0.6px;color:#FDE047" }, msg ? `🎙 ${msg.sender_name || "JENSEN"} SENT A MESSAGE!` : "🎙 VOICE MESSAGE TO JENSEN"),
      el("button", { type: "button", style: "background:rgba(255,255,255,0.14);border:1px solid rgba(255,255,255,0.35);color:#FFF;border-radius:10px;padding:6px 12px;font-weight:800", onClick: dismiss }, "✕")
    ),
    msg ? el("div", { style: "font-size:16px;font-weight:800;color:#FFFFFF;background:rgba(9,14,32,0.55);padding:10px 12px;border-radius:12px" }, `"${msg.text}"`) : null,
    msg?.has_audio ? el("button", { type: "button", style: "padding:10px 14px;border-radius:12px;background:#0284C7;border:1.5px solid #7DD3FC;color:#FFF;font-weight:900;font-size:14px", onClick: playKidAudio }, "▶ PLAY JENSEN'S VOICE") : null,
    el("button", {
      type: "button",
      style: `padding:14px 16px;border-radius:14px;font-weight:900;font-size:16px;border:2px solid #FEF08A;color:#FFF;background:${km.recording ? "#DC2626" : "linear-gradient(135deg,#2563EB,#7C3AED)"}`,
      disabled: km.sending,
      onClick: toggleVoiceRec,
    }, km.recording ? "📤 STOP & SEND VOICE REPLY TO JENSEN" : "🎙 RECORD VOICE REPLY FOR JENSEN"),
    el("div", { style: "display:flex;gap:6px;flex-wrap:wrap" },
      ...["I love you buddy! ❤️", "Coming right now!", "5 mins buddy!", "Awesome job!", "Goodnight buddy! 🌙"].map((q) =>
        el("button", { type: "button", style: "flex:1 0 auto;padding:8px 12px;border-radius:10px;background:rgba(255,255,255,0.12);border:1px solid rgba(255,255,255,0.28);color:#FFF;font-weight:800;font-size:13px", onClick: () => sendKidsReplyFromVanguard(q) }, q)
      )
    ),
    el("form", {
      style: "display:flex;gap:8px",
      onSubmit: (e) => { e.preventDefault(); if (km.draft.trim()) sendKidsReplyFromVanguard(km.draft.trim()); },
    },
      el("input", {
        type: "text", className: "holo-input", value: km.draft,
        placeholder: "Or type a message for Jensen…",
        style: "flex:1",
        onInput: (e) => { km.draft = e.target.value; },
      }),
      el("button", { type: "submit", className: "holo-btn primary", disabled: km.sending, text: "Send" })
    ),
    km.feedback ? el("div", { style: "font-size:13px;font-weight:800;color:#86EFAC" }, km.feedback) : null
  );
}

/* ---------- 60FPS Canvas + 500ms Clock Engine ---------- */
function startLoops() {
  let t = 0;
  const tick = () => {
    requestAnimationFrame(tick);
    if (document.hidden) return;
    t += state.prefs.reducedMotion ? 0.002 : 0.02;
    const c1 = document.getElementById("core-canvas"); if (c1) drawNeuralCore(c1, t);
    const c2 = document.getElementById("relay-sonar"); if (c2) drawRelaySonar(c2, t);
    const c3 = document.getElementById("reactor-canvas"); if (c3) drawPhotonicReactor(c3, t, Number(c3.dataset.pct || 0));
    const c4 = document.getElementById("astro-canvas"); if (c4) drawAstrolabe(c4, t, Number(c4.dataset.prog || 0.65), c4.dataset.sat || "");
    const c5 = document.getElementById("wave-canvas"); if (c5) drawPlasmaWave(c5, t);
  };
  requestAnimationFrame(tick);

  setInterval(() => {
    const now = new Date();
    const clk = document.getElementById("header-clock"); if (clk) clk.textContent = fmtClock(now);
    const big = document.getElementById("clk-big"); if (big) big.textContent = fmtClock(now);
    const amb = document.getElementById("amb-time"); if (amb) amb.textContent = fmtClock(now, state.prefs.ambientShowSeconds);
    for (const tm of state.timers) { const node = document.getElementById(`tmr-${tm.id}`); if (node) node.textContent = fmtDur(timerRem(tm)); }
    const sw = document.getElementById("sw-val");
    if (sw) { const ms = state.stopwatch.running ? state.stopwatch.elapsedMs + (Date.now() - state.stopwatch.startedAt) : state.stopwatch.elapsedMs; sw.textContent = fmtSw(ms); }
  }, 500);
}

(async function init() {
  applyTheme();
  if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});
  startLoops();
  const ok = await checkSession();
  if (ok) {
    await refreshAll();
    refreshKidsMessages();
    syncWakeLock();
    setInterval(refreshAll, 15000);
    setInterval(refreshKidsMessages, 5000);
    setInterval(() => {
      if (state.authenticated && (state.terminalScreen === "relay" || state.relay.sid) && !isPreview()) {
        if (state.relay.live) {
          bridgePost("v1/relay/state", { sentinel: false, busy: false, activity: "relay", build: 118 }, state.csrfToken, state.prefs.deviceName).catch(() => {});
        } else {
          refreshRelayPeers();
        }
      }
    }, 5000);
  }
  render();
})();
