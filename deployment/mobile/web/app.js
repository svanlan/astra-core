import {
  hzState,
  applyHzTheme,
  startHorizonClockEngine,
  formatHzTime,
  renderHorizonHome,
  renderHorizonEnvironment,
  renderHorizonClock,
  renderHorizonEntertainment,
  renderHorizonRelay,
  renderHorizonApps,
  renderHorizonSettings,
} from "./horizon.js";

const STORAGE_SUB_ID = "astra_mobile_subscription_id";
const STORAGE_HISTORY = "astra_mobile_notification_history";
const STORAGE_PENDING_ACK = "astra_mobile_pending_ack";
const MAX_HISTORY_ITEMS = 25;

const state = {
  authenticated: false,
  csrfToken: "",
  mode: "terminal", // "terminal" (default) | "nexus"
  terminalScreen: "command",
  nexusTab: "home", // home | incidents | status | alerts
  filter: "all",
  selectedIncidentId: "",
  selectedIncident: null,
  offline: !navigator.onLine,
  health: null,
  pushHealth: null,
  incidents: [],
  historyIncidents: [],
  subscriptionId: localStorage.getItem(STORAGE_SUB_ID) || "",
  subscriptionStatus: "unknown",
  notifications: loadNotificationHistory(),
  pendingAck: loadPendingAck(),
  loginError: "",
  loginBusy: false,
  pushBusy: false,
  pushNotice: "",
  swReg: null,
  pollTimer: null
};

const TERMINAL_LABELS = {
  command: "HOME",
  voice: "ASTRA",
  lighting: "ENVIRONMENT",
  cameras: "CAMERAS & SENTINEL",
  entertainment: "ENTERTAINMENT",
  downloads: "DOWNLOADS",
  apps: "APPLICATIONS",
  clock: "CLOCK STUDIO",
  relay: "RELAY INTERCOM",
  settings: "SETTINGS",
};

function loadNotificationHistory() {
  try {
    const raw = JSON.parse(localStorage.getItem(STORAGE_HISTORY) || "[]");
    return Array.isArray(raw) ? raw.slice(0, MAX_HISTORY_ITEMS) : [];
  } catch (_) {
    return [];
  }
}

function saveNotificationHistory() {
  try {
    localStorage.setItem(STORAGE_HISTORY, JSON.stringify(state.notifications.slice(0, MAX_HISTORY_ITEMS)));
  } catch (_) {}
}

function loadPendingAck() {
  try {
    const raw = JSON.parse(sessionStorage.getItem(STORAGE_PENDING_ACK) || "null");
    if (raw && raw.delivery_id && raw.subscription_id) return raw;
  } catch (_) {}
  return null;
}

function savePendingAck(ack) {
  state.pendingAck = ack;
  try {
    if (ack) sessionStorage.setItem(STORAGE_PENDING_ACK, JSON.stringify(ack));
    else sessionStorage.removeItem(STORAGE_PENDING_ACK);
  } catch (_) {}
}

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "className") node.className = v;
    else if (k === "text") node.textContent = String(v);
    else if (k.startsWith("on") && typeof v === "function") node.addEventListener(k.slice(2).toLowerCase(), v);
    else if (v === true) node.setAttribute(k, "");
    else node.setAttribute(k, String(v));
  }
  for (const child of children.flat()) {
    if (child === null || child === undefined || child === false) continue;
    node.appendChild(typeof child === "string" || typeof child === "number" ? document.createTextNode(String(child)) : child);
  }
  return node;
}

function formatAge(unixSec) {
  if (typeof unixSec !== "number" || !Number.isFinite(unixSec)) return "—";
  const diff = Math.max(0, Math.floor(Date.now() / 1000 - unixSec));
  if (diff < 60) return `${diff}s ago`;
  if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
  return `${Math.floor(diff / 86400)}d ago`;
}

function formatTime(value) {
  if (!value) return "—";
  const date = typeof value === "number" ? new Date(value * 1000) : new Date(value);
  if (Number.isNaN(date.getTime())) return String(value);
  return date.toLocaleString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

function isSentinel(item) {
  const hay = `${item?.component_id || ""} ${item?.affected_component || ""} ${item?.category || ""}`.toLowerCase();
  return hay.includes("sentinel") || hay.includes("camera") || hay.includes("bedroom");
}

function severityMeta(item) {
  const sev = String(item?.severity || "").toLowerCase();
  const st = String(item?.state || "").toLowerCase();
  const sentinel = isSentinel(item);
  if (sentinel && st !== "resolved") {
    return { cls: "tag-critical", cardCls: "panel-critical", shape: "◈!!", label: "CRITICAL // SENTINEL" };
  }
  if (sev === "critical" && st !== "resolved") {
    return { cls: "tag-critical", cardCls: "panel-critical", shape: "◈!!", label: "CRITICAL" };
  }
  if (st === "action_required") {
    return { cls: "tag-action", cardCls: "panel-action", shape: "▲!", label: "ACTION REQUIRED" };
  }
  if (st === "recovering") {
    return { cls: "tag-recovering", cardCls: "panel-recovering", shape: "◐", label: "RECOVERING" };
  }
  if (st === "unknown_or_stale") {
    return { cls: "tag-stale", cardCls: "panel-stale", shape: "◇?", label: "STALE / UNKNOWN" };
  }
  if (st === "resolved") {
    return { cls: "tag-resolved", cardCls: "", shape: "◆✓", label: "RESOLVED" };
  }
  return { cls: "tag-active", cardCls: "panel-highlighted", shape: "◆", label: sev ? `ACTIVE · ${sev.toUpperCase()}` : "ACTIVE" };
}

function statusTag(cls, shape, text) {
  return el("span", { className: `status-tag ${cls}` },
    el("span", { className: "tag-shape", "aria-hidden": "true", text: shape }),
    el("span", { text })
  );
}

function urlBase64ToUint8Array(base64String) {
  const padding = "=".repeat((4 - (base64String.length % 4)) % 4);
  const base64 = (base64String + padding).replace(/-/g, "+").replace(/_/g, "/");
  const rawData = atob(base64);
  const output = new Uint8Array(rawData.length);
  for (let i = 0; i < rawData.length; ++i) output[i] = rawData.charCodeAt(i);
  return output;
}

async function apiGet(path) {
  const res = await fetch(path, { credentials: "same-origin", cache: "no-store" });
  const data = await res.json().catch(() => ({}));
  return { ok: res.ok, status: res.status, data };
}

async function apiPost(path, body, requireCsrf = true) {
  const headers = { "Content-Type": "application/json" };
  if (requireCsrf && state.csrfToken) headers["X-CSRF-Token"] = state.csrfToken;
  const res = await fetch(path, {
    method: "POST",
    credentials: "same-origin",
    cache: "no-store",
    headers,
    body: JSON.stringify(body || {})
  });
  const data = await res.json().catch(() => ({}));
  return { ok: res.ok, status: res.status, data };
}

function upsertNotificationRecord(record) {
  const idx = state.notifications.findIndex((n) => n.id === record.id);
  const merged = idx >= 0 ? { ...state.notifications[idx], ...record } : record;
  if (idx >= 0) state.notifications.splice(idx, 1);
  state.notifications.unshift(merged);
  state.notifications = state.notifications.slice(0, MAX_HISTORY_ITEMS);
  saveNotificationHistory();
}

async function acknowledgeDelivery(subscriptionId, deliveryId) {
  if (!subscriptionId || !deliveryId || !state.authenticated) return false;
  const res = await apiPost("/mobile-api/push/ack", { subscription_id: subscriptionId, delivery_id: deliveryId });
  if (res.ok && res.data?.id) {
    upsertNotificationRecord({ ...res.data, subscription_id: subscriptionId, updated_at: Math.floor(Date.now() / 1000) });
    savePendingAck(null);
    state.pushNotice = "Notification acknowledged and confirmed.";
    return true;
  }
  if (res.status === 409) {
    const check = await apiPost("/mobile-api/push/delivery", { subscription_id: subscriptionId, delivery_id: deliveryId });
    if (check.ok && check.data?.id) {
      upsertNotificationRecord({ ...check.data, subscription_id: subscriptionId, updated_at: Math.floor(Date.now() / 1000) });
    }
  } else if (res.status === 404) {
    savePendingAck(null);
  }
  return false;
}

async function refreshTrackedDeliveries() {
  if (!state.authenticated || !state.subscriptionId) return;
  const recent = state.notifications.slice(0, 6);
  for (const item of recent) {
    if (!item?.id || item.status === "confirmed_by_user" || item.status === "dropped" || item.status === "failed_expired") continue;
    const subId = item.subscription_id || state.subscriptionId;
    const res = await apiPost("/mobile-api/push/delivery", { subscription_id: subId, delivery_id: item.id });
    if (res.ok && res.data?.id) {
      upsertNotificationRecord({ ...res.data, subscription_id: subId, updated_at: Math.floor(Date.now() / 1000) });
    }
  }
}

async function checkSession() {
  try {
    const res = await apiGet("/mobile-api/session");
    state.offline = false;
    if (res.ok && res.data?.csrf_token) {
      state.authenticated = true;
      state.csrfToken = res.data.csrf_token;
      return true;
    }
    state.authenticated = false;
    state.csrfToken = "";
    return false;
  } catch (_) {
    state.offline = true;
    return false;
  }
}

async function refreshTelemetry() {
  if (!state.authenticated) return;
  try {
    const [healthRes, incRes, histRes, pushHealthRes] = await Promise.all([
      apiGet("/mobile-api/health"),
      apiGet("/mobile-api/incidents"),
      apiGet("/mobile-api/incidents/history"),
      apiGet("/mobile-api/push/health")
    ]);
    state.offline = false;

    if (healthRes.status === 401 || incRes.status === 401) {
      clearTerminal();
      state.authenticated = false;
      state.csrfToken = "";
      render();
      return;
    }

    if (healthRes.ok) state.health = healthRes.data;
    if (incRes.ok && Array.isArray(incRes.data?.incidents)) state.incidents = incRes.data.incidents;
    if (histRes.ok && Array.isArray(histRes.data?.incidents)) state.historyIncidents = histRes.data.incidents;
    if (pushHealthRes.ok) state.pushHealth = pushHealthRes.data;

    if (state.selectedIncidentId) {
      const detail = await apiGet(`/mobile-api/incidents/${encodeURIComponent(state.selectedIncidentId)}`);
      if (detail.ok && detail.data?.incident) state.selectedIncident = detail.data.incident;
    }

    if (state.subscriptionId) {
      const subCheck = await apiPost("/mobile-api/push/subscription", { subscription_id: state.subscriptionId });
      if (subCheck.ok && subCheck.data?.status) state.subscriptionStatus = subCheck.data.status;
      else if (subCheck.status === 404) state.subscriptionStatus = "expired";
    } else {
      state.subscriptionStatus = "unsubscribed";
    }

    if (state.pendingAck) {
      await acknowledgeDelivery(state.pendingAck.subscription_id, state.pendingAck.delivery_id);
    }
    await refreshTrackedDeliveries();
  } catch (_) {
    state.offline = true;
  }
  render();
}

async function handleLogin(password) {
  state.loginBusy = true;
  state.loginError = "";
  render();
  try {
    const res = await apiPost("/mobile-api/login", { password }, false);
    state.offline = false;
    if (res.ok && res.data?.csrf_token) {
      state.authenticated = true;
      state.csrfToken = res.data.csrf_token;
      state.loginBusy = false;
      // Default landing is TERMINAL unless a notification click requested NEXUS.
      if (state.pendingAck) {
        state.mode = "nexus";
        state.nexusTab = "alerts";
      } else {
        state.mode = "terminal";
        state.terminalScreen = "command";
      }
      await Promise.all([refreshTelemetry(), loadHome(), loadCameraInventory()]);
      syncRoomWakeLock();
      startPolling();
      return;
    }
    state.loginError = res.status === 429
      ? "Too many attempts. Wait 60 seconds before trying again."
      : "Authentication failed. Check your mobile access password.";
  } catch (_) {
    state.offline = true;
    state.loginError = "Unable to reach FILES over Tailscale HTTPS.";
  }
  state.loginBusy = false;
  render();
}

async function handleLogout() {
  try {
    await apiPost("/mobile-api/logout", {});
  } catch (_) {}
  clearTerminal();
  state.authenticated = false;
  state.csrfToken = "";
  state.mode = "terminal";
  state.terminalScreen = "command";
  state.selectedIncidentId = "";
  state.selectedIncident = null;
  stopPolling();
  syncRoomWakeLock();
  render();
}

async function enablePushNotifications() {
  if (!("serviceWorker" in navigator) || !("PushManager" in window)) {
    state.pushNotice = "Web Push requires iPhone iOS 16.4+ launched from the Home Screen.";
    render();
    return;
  }
  state.pushBusy = true;
  state.pushNotice = "";
  render();
  try {
    const permission = await Notification.requestPermission();
    if (permission !== "granted") {
      state.pushNotice = "Notification permission was not granted.";
      state.pushBusy = false;
      render();
      return;
    }
    const reg = state.swReg || await navigator.serviceWorker.ready;
    const keyRes = await apiGet("/mobile-api/push/vapid-public-key");
    if (!keyRes.ok || !keyRes.data?.public_key) throw new Error("VAPID key unavailable");
    const existing = await reg.pushManager.getSubscription();
    if (existing) await existing.unsubscribe().catch(() => {});
    const sub = await reg.pushManager.subscribe({
      userVisibleOnly: true,
      applicationServerKey: urlBase64ToUint8Array(keyRes.data.public_key)
    });
    const subRes = await apiPost("/mobile-api/push/subscribe", sub.toJSON());
    if (!subRes.ok || !subRes.data?.subscription_id) throw new Error(subRes.data?.error || "Subscription registration failed");
    state.subscriptionId = subRes.data.subscription_id;
    state.subscriptionStatus = subRes.data.status || "active";
    localStorage.setItem(STORAGE_SUB_ID, state.subscriptionId);
    state.pushNotice = "Push alerts enabled for this iPhone.";
    await refreshTelemetry();
  } catch (err) {
    state.pushNotice = `Push registration failed: ${err.message || "unknown error"}`;
  }
  state.pushBusy = false;
  render();
}

async function disablePushNotifications() {
  state.pushBusy = true;
  state.pushNotice = "";
  render();
  try {
    if (state.subscriptionId) await apiPost("/mobile-api/push/unsubscribe", { subscription_id: state.subscriptionId });
    const reg = state.swReg || await navigator.serviceWorker.ready.catch(() => null);
    const sub = reg ? await reg.pushManager.getSubscription() : null;
    if (sub) await sub.unsubscribe().catch(() => {});
    localStorage.removeItem(STORAGE_SUB_ID);
    state.subscriptionId = "";
    state.subscriptionStatus = "unsubscribed";
    state.pushNotice = "Push alerts disabled for this device.";
  } catch (_) {
    state.pushNotice = "Failed to unsubscribe cleanly.";
  }
  state.pushBusy = false;
  render();
}

async function sendTestNotification() {
  if (!state.subscriptionId) {
    state.pushNotice = "Enable push alerts first.";
    render();
    return;
  }
  state.pushBusy = true;
  state.pushNotice = "";
  render();
  try {
    const res = await apiPost("/mobile-api/push/test", { subscription_id: state.subscriptionId });
    if (res.status === 202 && res.data?.delivery_id) {
      upsertNotificationRecord({
        id: res.data.delivery_id,
        subscription_id: state.subscriptionId,
        kind: "test",
        status: res.data.status || "queued",
        attempts: 0,
        accepted: null,
        acknowledged: null,
        created_at: Math.floor(Date.now() / 1000)
      });
      state.pushNotice = "Test notification queued. Checking delivery status…";
      setTimeout(() => refreshTelemetry(), 2500);
    } else if (res.status === 429) {
      state.pushNotice = "Test notifications are rate-limited to once every 15 seconds.";
    } else if (res.status === 409) {
      state.subscriptionStatus = "expired";
      state.pushNotice = "Subscription expired. Tap Re-Subscribe Device.";
    } else {
      state.pushNotice = `Test notification failed (${res.data?.error || res.status}).`;
    }
  } catch (_) {
    state.pushNotice = "Unable to send test notification while offline.";
  }
  state.pushBusy = false;
  render();
}

function buildSanitizedReportMarkdown(inc) {
  return [
    "# ASTRA MOBILE — Incident Report",
    `- **Incident ID:** ${inc.incident_id}`,
    `- **Component / Host:** ${inc.affected_component} (${inc.host})`,
    `- **Severity / State:** ${inc.severity} / ${inc.state}`,
    `- **Category:** ${inc.category_label || inc.category}`,
    `- **First Detected:** ${inc.first_detected_at || "unknown"}`,
    `- **Last Observed:** ${inc.last_observed_at || "unknown"}`,
    `- **Resolved At:** ${inc.resolved_at || "unresolved"}`,
    `- **Observed Failure:** ${inc.observed_failure || "none recorded"}`,
    `- **Cause:** ${inc.cause || "unknown"}`,
    `- **Affected Functionality:** ${inc.affected_functionality || "unknown"}`,
    `- **Recommended Action:** ${inc.recommended_action || "none"}`,
    `- **Recovery Attempts:** ${JSON.stringify(inc.recovery_attempts || [], null, 2)}`
  ].join("\n");
}

function renderHeaderAndBanners() {
  const isNexus = state.authenticated && state.mode === "nexus";
  document.body.className = isNexus ? "mode-nexus" : "mode-terminal";
  applyHzTheme();

  const brandName = document.getElementById("brand-name");
  const brandSection = document.getElementById("brand-section");
  const clockBtn = document.getElementById("header-clock");
  const clockText = document.getElementById("header-clock-text");
  const settingsBtn = document.getElementById("header-settings");
  const bell = document.getElementById("header-bell");
  const bellBadge = document.getElementById("bell-badge");
  const modeSwitch = document.getElementById("mode-switch");
  const modeSwitchText = document.getElementById("mode-switch-text");
  const pillCore = document.getElementById("pill-core");
  const pillCoreText = document.getElementById("pill-core-text");
  const bannerStack = document.getElementById("global-banners");
  bannerStack.replaceChildren();

  if (clockText) clockText.textContent = formatHzTime();
  if (clockBtn) {
    clockBtn.onclick = () => {
      if (!state.authenticated) return;
      state.mode = "terminal";
      enterTerminal("clock");
    };
  }
  if (settingsBtn) {
    settingsBtn.hidden = !state.authenticated || isNexus;
    settingsBtn.onclick = () => {
      state.mode = "terminal";
      enterTerminal("settings");
    };
  }

  if (!state.authenticated) {
    brandName.textContent = "ASTRA";
    brandSection.textContent = "HORIZON · LOCKED";
    bell.hidden = true;
    modeSwitch.hidden = true;
    pillCore.className = `header-pill ${state.offline ? "pill-danger" : "pill-unknown"}`;
    pillCoreText.textContent = state.offline ? "OFFLINE" : "AUTH";
    return;
  }

  const core = state.offline ? "offline" : (state.health?.core || "unknown");
  const dataState = state.offline ? "disconnected" : (state.health?.data_state || "disconnected");
  const openCount = state.incidents.length;

  brandName.textContent = isNexus ? "NEXUS" : "ASTRA";
  brandSection.textContent = isNexus
    ? `3.0 APEX · ${state.nexusTab.toUpperCase()}`
    : `HORIZON · ${TERMINAL_LABELS[state.terminalScreen] || "HOME"}`;

  bell.hidden = isNexus;
  bellBadge.hidden = openCount === 0;
  bellBadge.textContent = openCount > 99 ? "99+" : String(openCount);
  bell.onclick = () => {
    state.mode = "nexus";
    state.nexusTab = openCount > 0 ? "incidents" : "alerts";
    state.selectedIncidentId = "";
    render();
  };

  modeSwitch.hidden = false;
  modeSwitchText.textContent = isNexus ? "< TERMINAL" : "NEXUS";
  modeSwitch.onclick = () => {
    state.mode = isNexus ? "terminal" : "nexus";
    state.selectedIncidentId = "";
    state.selectedIncident = null;
    render();
  };

  pillCore.className = `header-pill ${core === "online" ? "pill-online" : core === "offline" ? "pill-danger" : "pill-offline"}`;
  pillCoreText.textContent = `CORE: ${core === "online" ? "ON" : core === "offline" ? "OFF" : "UNK"}`;
  pillCore.onclick = () => {
    if (isNexus) {
      state.nexusTab = "status";
      state.selectedIncidentId = "";
      render();
    } else {
      state.mode = "nexus";
      state.nexusTab = "status";
      render();
    }
  };

  if (state.offline) {
    bannerStack.appendChild(el("div", { className: "alert-banner banner-critical", role: "alert" },
      el("span", { className: "banner-glyph", text: "◈!!" }),
      el("div", { className: "banner-body" },
        el("span", { className: "banner-title", text: "DISCONNECTED — OFFLINE MODE" }),
        el("span", { className: "banner-text", text: `Cannot reach FILES over Tailscale HTTPS. Last sync: ${formatAge(state.health?.observed_at)}.` })
      )
    ));
  } else if (core === "offline") {
    bannerStack.appendChild(el("div", { className: "alert-banner banner-critical", role: "alert" },
      el("span", { className: "banner-glyph", text: "◈!!" }),
      el("div", { className: "banner-body" },
        el("span", { className: "banner-title", text: "CRITICAL // CORE UNREACHABLE" }),
        el("span", { className: "banner-text", text: "FILES cannot reach CORE /ready. Live CORE and SENTINEL telemetry cannot be verified." })
      )
    ));
  } else if (isNexus && dataState !== "current") {
    bannerStack.appendChild(el("div", { className: "alert-banner", role: "status" },
      el("span", { className: "banner-glyph", text: "◇?" }),
      el("div", { className: "banner-body" },
        el("span", { className: "banner-title", text: `TELEMETRY ${dataState.toUpperCase()}` }),
        el("span", { className: "banner-text", text: `Last fresh snapshot: ${formatTime(state.health?.observed_at)}.` })
      )
    ));
  }

  if (isNexus && state.pushHealth && state.pushHealth.status === "stale") {
    bannerStack.appendChild(el("div", { className: "alert-banner", role: "status" },
      el("span", { className: "banner-glyph", text: "▲!" }),
      el("div", { className: "banner-body" },
        el("span", { className: "banner-title", text: "DISPATCHER HEARTBEAT STALE" }),
        el("span", { className: "banner-text", text: "Background push delivery may be delayed (>90s since last heartbeat)." })
      )
    ));
  }

  if (state.subscriptionStatus === "expired") {
    bannerStack.appendChild(el("div", { className: "alert-banner banner-amber", role: "status" },
      el("span", { className: "banner-glyph", text: "▲!" }),
      el("div", { className: "banner-body" },
        el("span", { className: "banner-title", text: "PUSH SUBSCRIPTION EXPIRED" }),
        el("span", { className: "banner-text", text: "Open NEXUS -> ALERTS to re-subscribe this iPhone." })
      )
    ));
  }
}

function renderLogin() {
  const form = el("form", {
    className: "panel-card panel-highlighted stack-list",
    onSubmit: (e) => {
      e.preventDefault();
      const input = form.querySelector("#login-password");
      if (input && input.value) handleLogin(input.value);
    }
  },
    el("div", { className: "section-header" },
      el("h1", { className: "section-title", text: "ASTRA TERMINAL ACCESS" }),
      statusTag("tag-action", "▲", "TAILNET ONLY")
    ),
    el("p", { className: "muted-copy", text: "Sign in to launch ASTRA TERMINAL on iPhone with NEXUS diagnostics and Web Push alerts." }),
    state.pendingAck ? el("div", { className: "alert-banner banner-amber" },
      el("span", { className: "banner-glyph", text: "▲!" }),
      el("div", { className: "banner-body" },
        el("span", { className: "banner-title", text: "NOTIFICATION CONFIRMATION PENDING" }),
        el("span", { className: "banner-text", text: "Sign in to open NEXUS and confirm receipt." })
      )
    ) : null,
    el("div", { className: "field-group" },
      el("label", { className: "micro-label", for: "login-password", text: "Access Password" }),
      el("input", {
        id: "login-password",
        type: "password",
        className: "terminal-input",
        autocomplete: "current-password",
        placeholder: "Enter password",
        required: true
      })
    ),
    state.loginError ? el("p", { className: "status-tag tag-critical", role: "alert", text: state.loginError }) : null,
    el("button", { type: "submit", className: "btn btn-primary btn-block", disabled: state.loginBusy, text: state.loginBusy ? "VERIFYING…" : "SIGN IN" })
  );
  return el("div", { className: "stack-list" }, form);
}

/* ==================== TERMINAL EXPERIENCE (PRIMARY) ==================== */

const terminal = {home: null, loading: false, error: "", room: null, lightBusy: "", notice: "",
  draft: "", thinking: false, turns: [], generation: 0};
const terminalApi = "/mobile-api/terminal";

const STORAGE_DEFAULT_CAMERA = "astra_mobile_default_camera_v1";
const STORAGE_SENTINEL = "astra_mobile_sentinel_v1";

const camera = {inventory: [], loading: false, error: "", player: null, video: null, status: null,
  device: null, retry: null, watchdog: null, attempt: 0, generation: 0, pending: null,
  path: "", reused: false, started: 0, reported: new Map(), expandBtn: null, takeoverBar: null, audioBtn: null};

const roomKey = "astra-mobile-room-terminal-v1";
const roomDevice = (() => {
  try {
    const saved = JSON.parse(localStorage.getItem(roomKey));
    if (/^[0-9a-f]{32}$/.test(saved?.id)) {
      if (saved.wakeVersion !== 2) {
        saved.wake = true;
        saved.wakeVersion = 2;
        try { localStorage.setItem(roomKey, JSON.stringify(saved)); } catch (_) {}
      }
      return saved;
    }
  } catch (_) {}
  const fresh = {id: crypto.randomUUID().replaceAll("-", ""), mode: "personal", name: "", room: "", wake: true, wakeVersion: 2};
  try { localStorage.setItem(roomKey, JSON.stringify(fresh)); } catch (_) {}
  return fresh;
})();
let screenLock = null;
let wakeState = !navigator.wakeLock ? "unsupported" : "inactive";
let wakeStatus;

const sentinel = {
  ...(() => {
    try {
      const saved = JSON.parse(localStorage.getItem(STORAGE_SENTINEL) || "null");
      if (saved && typeof saved === "object") {
        return {
          armed: Boolean(saved.armed),
          entity: typeof saved.entity === "string" ? saved.entity : "",
          mode: "sound"
        };
      }
    } catch (_) {}
    return { armed: false, entity: "", mode: "sound" };
  })(),
  armToken: "",
  coreSession: "",
  ack: "0",
  seenEvents: new Set(),
  status: "disarmed", // disarmed | arming | armed | triggered | reconnecting | degraded | unavailable
  statusText: "Disarmed",
  takeover: false,
  audioBlocked: false,
  pollGen: 0,
  retryTimer: null,
  failures: 0,
  lastEventAt: 0
};

function saveSentinelConfig() {
  try {
    localStorage.setItem(STORAGE_SENTINEL, JSON.stringify({
      armed: sentinel.armed,
      entity: sentinel.entity,
      mode: sentinel.mode
    }));
  } catch (_) {}
}

function getDefaultCameraId() {
  try {
    return localStorage.getItem(STORAGE_DEFAULT_CAMERA) || "";
  } catch (_) {
    return "";
  }
}

function setDefaultCameraId(entityId) {
  try {
    if (entityId) localStorage.setItem(STORAGE_DEFAULT_CAMERA, entityId);
    else localStorage.removeItem(STORAGE_DEFAULT_CAMERA);
  } catch (_) {}
}

function resolveDefaultCamera() {
  if (!camera.inventory.length) return null;
  const saved = getDefaultCameraId();
  const match = saved && camera.inventory.find(c => c.id === saved && c.stream);
  return match || camera.inventory.find(c => c.stream) || camera.inventory[0];
}

function resolveSentinelCamera() {
  if (!camera.inventory.length) return sentinel.entity || "";
  if (sentinel.entity && camera.inventory.some(c => c.id === sentinel.entity)) return sentinel.entity;
  const soundCam = camera.inventory.find(c => c.sound) || resolveDefaultCamera();
  return soundCam ? soundCam.id : "";
}

function clearTerminal() {
  stopMobileCamera();
  sentinel.pollGen++;
  clearTimeout(sentinel.retryTimer);
  sentinel.retryTimer = null;
  sentinel.takeover = false;
  sentinel.audioBlocked = false;
  sentinel.coreSession = "";
  sentinel.ack = "0";
  Object.assign(terminal, {home: null, loading: false, room: null, notice: "", error: "", draft: "",
    lightBusy: "", thinking: false, turns: [], generation: terminal.generation + 1});
  state.mode = "terminal";
  state.terminalScreen = "command";
  camera.inventory = [];
}

function enterTerminal(screen, room = null) {
  state.terminalScreen = screen;
  terminal.room = room ?? (screen === "lighting" && roomDevice.mode === "room" ? roomDevice.room || null : null);
  terminal.notice = "";
  render();
  document.getElementById("main-view").focus();
  if (["command", "lighting", "settings"].includes(screen)) loadHome();
  if (screen === "command" || screen === "cameras") loadCameraInventory();
  if (screen === "downloads") loadDownloadsAll();
}

async function loadHome() {
  if (terminal.loading || terminal.lightBusy || !state.authenticated) return;
  const generation = terminal.generation;
  terminal.loading = true;
  terminal.error = "";
  try {
    const result = await apiGet(terminalApi + "/home");
    if (generation !== terminal.generation) return;
    if (!result.ok || !Array.isArray(result.data.areas)) throw Error();
    terminal.home = result.data;
  } catch (_) {
    if (generation !== terminal.generation) return;
    terminal.error = "Home Control could not refresh. Check the connection and try again.";
  }
  if (generation !== terminal.generation) return;
  terminal.loading = false;
  if (state.mode === "terminal" && (["command", "lighting"].includes(state.terminalScreen) ||
      (state.terminalScreen === "settings" && !document.activeElement?.closest(".terminal-composer")))) render();
}

function terminalTitle(title, caption, action) {
  return el("div", {className: "terminal-title"},
    el("div", {}, el("span", {className: "terminal-caption", text: caption}),
      el("h1", {text: title})), action);
}

function instrument(title, ...children) {
  return el("section", {className: "terminal-instrument"},
    el("h2", {className: "terminal-instrument-title", text: title}), ...children);
}

function terminalButton(text, action, extra = {}) {
  return el("button", {type: "button", className: "terminal-control", onClick: action, text, ...extra});
}

function sentinelStatusMeta() {
  if (!sentinel.armed) return { cls: "tag-unknown", shape: "◇", label: "DISARMED" };
  if (sentinel.status === "triggered") return { cls: "tag-critical", shape: "◈!!", label: "SOUND DETECTED" };
  if (sentinel.status === "unavailable") return { cls: "tag-critical", shape: "✕", label: "UNAVAILABLE" };
  if (sentinel.status === "degraded") return { cls: "tag-action", shape: "▲!", label: "DEGRADED" };
  if (sentinel.status === "reconnecting") return { cls: "tag-stale", shape: "◐", label: "RECONNECTING" };
  if (sentinel.status === "arming") return { cls: "tag-recovering", shape: "◐", label: "ARMING" };
  return { cls: "tag-online", shape: "◆✓", label: "ARMED · SOUND" };
}

function buildHomeCameraCard() {
  const defaultCam = resolveDefaultCamera();
  const options = camera.inventory.map(c =>
    el("option", { value: c.id, selected: defaultCam?.id === c.id, text: c.name })
  );
  const select = el("select", {
    className: "terminal-select",
    "aria-label": "Default HOME camera",
    disabled: !camera.inventory.length,
    onChange: (e) => {
      const nextId = e.target.value;
      setDefaultCameraId(nextId);
      const picked = camera.inventory.find(c => c.id === nextId);
      if (picked && picked.stream && camera.device?.id !== picked.id) {
        openMobileCamera(picked, { target: "home" });
      }
    }
  }, options.length ? options : [el("option", { value: "", text: camera.loading ? "Loading cameras…" : "No cameras" })]);

  const body = el("div", { className: "home-camera-body", id: "home-camera-body" });
  if (camera.player) {
    body.append(camera.player);
  } else if (camera.error) {
    body.append(
      el("p", { className: "terminal-feedback", role: "status", text: camera.error }),
      terminalButton("Retry", () => loadCameraInventory({ force: true }))
    );
  } else if (defaultCam && defaultCam.stream) {
    body.append(el("p", { className: "muted-copy", text: `Preparing ${defaultCam.name}…` }));
  } else {
    body.append(el("p", { className: "muted-copy", text: camera.loading ? "Loading camera inventory…" : "No streamable camera configured." }));
  }

  return el("section", { className: "terminal-instrument home-camera-card", "aria-label": "Live Home Camera" },
    el("div", { className: "home-camera-head" },
      el("div", { className: "home-camera-title-row" },
        el("h2", { className: "terminal-instrument-title", text: "LIVE CAMERA" }),
        terminalButton("All Cameras ›", () => enterTerminal("cameras"))
      ),
      select
    ),
    body
  );
}

function buildSentinelCard() {
  const meta = sentinelStatusMeta();
  const selectedEntity = resolveSentinelCamera();
  const selectedCam = camera.inventory.find(c => c.id === selectedEntity);
  const soundUnsupported = selectedCam && selectedCam.sound === false;

  const camSelect = el("select", {
    className: "terminal-select",
    "aria-label": "SENTINEL camera",
    disabled: sentinel.armed || !camera.inventory.length,
    onChange: (e) => {
      sentinel.entity = e.target.value;
      saveSentinelConfig();
      updateSentinelUI();
    }
  }, camera.inventory.length
    ? camera.inventory.map(c => el("option", {
        value: c.id,
        selected: selectedEntity === c.id,
        text: c.sound ? `${c.name} (Sound)` : `${c.name} (No sound sensor)`
      }))
    : [el("option", { value: "", text: "No cameras available" })]);

  const modeSelect = el("select", {
    className: "terminal-select",
    "aria-label": "SENTINEL detection mode",
    disabled: sentinel.armed,
    onChange: () => { sentinel.mode = "sound"; saveSentinelConfig(); }
  },
    el("option", { value: "sound", selected: true, text: "Sound Detection (Active)" }),
    el("option", { value: "motion", disabled: true, text: "Motion Detection (Future)" }),
    el("option", { value: "person", disabled: true, text: "Person Detection (Future)" })
  );

  const armBtn = terminalButton(
    sentinel.armed ? "Disarm SENTINEL" : "Arm SENTINEL",
    () => {
      if (sentinel.armed) disarmSentinel();
      else armSentinel(selectedEntity);
    },
    {
      className: sentinel.armed ? "terminal-control is-lit" : "terminal-control",
      disabled: !sentinel.armed && (!selectedEntity || soundUnsupported || state.offline)
    }
  );

  const pushFallback = state.subscriptionStatus === "active"
    ? el("p", { className: "sentinel-fallback", text: "Web Push fallback active when screen is locked or backgrounded." })
    : el("div", { className: "sentinel-fallback-row" },
        el("span", { className: "sentinel-fallback", text: "Web Push fallback not enabled." }),
        terminalButton("Enable Push ›", () => { state.mode = "nexus"; state.nexusTab = "alerts"; render(); })
      );

  return el("section", {
    className: `terminal-instrument sentinel-card ${sentinel.armed ? "is-armed" : ""} ${sentinel.status === "triggered" ? "is-triggered" : ""}`,
    "aria-label": "SENTINEL Baby Monitor"
  },
    el("div", { className: "section-header" },
      el("h2", { className: "terminal-instrument-title", text: "SENTINEL" }),
      statusTag(meta.cls, meta.shape, meta.label)
    ),
    el("p", { className: "sentinel-status-copy", role: "status", text: soundUnsupported && !sentinel.armed ? "Selected camera has no sound trigger configured." : sentinel.statusText }),
    el("div", { className: "sentinel-controls-grid" },
      el("label", { className: "sentinel-field" },
        el("span", { className: "micro-label", text: "MONITOR CAMERA" }),
        camSelect
      ),
      el("label", { className: "sentinel-field" },
        el("span", { className: "micro-label", text: "DETECTION MODE" }),
        modeSelect
      )
    ),
    el("div", { className: "sentinel-actions" }, armBtn),
    pushFallback
  );
}

function buildHomeOverviewCard() {
  const snapshot = terminal.home;
  const assigned = roomDevice.mode === "room" && snapshot?.areas.find(room => (room.id ?? room.name) === roomDevice.room);
  const on = assigned ? assigned.on : snapshot?.on;
  const available = assigned ? assigned.lights.filter(light => light.available).length : snapshot?.available;
  const fresh = snapshot && !snapshot.stale && !terminal.error && !state.offline;
  const now = new Date();
  const busy = terminal.loading && !snapshot;

  return el("section", {className: "terminal-instrument terminal-hero", "aria-label": "Room controls overview"},
    el("div", {className: "terminal-hero-head"},
      el("h2", {className: "terminal-instrument-title", text: assigned ? assigned.name : "ROOM CONTROLS"}),
      el("time", {datetime: now.toISOString(), text: now.toLocaleTimeString([], {hour: "numeric", minute: "2-digit", hour12: true})})),
    el("div", {className: "terminal-gauge"}, el("strong", {text: snapshot ? on : "—"}),
      el("span", {text: fresh ? "LIGHTS ON" : snapshot ? "LAST KNOWN ON" : busy ? "CONNECTING" : "NO LIVE STATE"})),
    fresh && !assigned ? el("div", {className: "terminal-quick-rooms"},
      snapshot.areas.filter(room => room.count).slice(0, 2).map(room => el("button", {
        type: "button", className: "terminal-control", onClick: () => enterTerminal("lighting", room.id ?? room.name)
      }, el("strong", {text: room.name}), el("span", {text: room.on + " on"})))) : null,
    el("div", {className: "terminal-hero-footer"},
      el("span", {text: fresh ? available + " available" : "Home Assistant"}),
      terminalButton("Home Control ›", () => enterTerminal("lighting"), {className: "terminal-control is-lit"})));
}

function buildHomeCommandCard() {
  return instrument("ASTRA COMMAND",
    el("p", {text: "Send a text command or question to ASTRA."}),
    terminalButton("Open Command ›", () => enterTerminal("voice"), {className: "terminal-control is-lit"}));
}

function buildHomeSystemCard() {
  const snapshot = terminal.home;
  const fresh = snapshot && !snapshot.stale && !terminal.error && !state.offline;
  return instrument("SYSTEM",
    el("div", {className: "terminal-system-row"},
      el("span", {text: "CORE"}), el("strong", {text: state.offline ? "Disconnected" : state.health?.core || "Unknown"})),
    el("div", {className: "terminal-system-row"},
      el("span", {text: "Home Assistant"}), el("strong", {text: fresh ? "Connected" : snapshot ? "Stale" : "Unknown"})),
    el("div", {className: "terminal-system-row"},
      el("span", {text: "Always-Awake"}), el("strong", {text: wakeState === "active" ? "Active" : wakeState === "denied" ? "Denied" : wakeState === "unsupported" ? "Unsupported" : "Inactive"})));
}

function renderTerminalCommandHome() {
  return el("div", {className: "terminal-deck home-deck", "data-screen": "home-deck"},
    terminalTitle("HOME", roomDevice.mode === "room" ? roomDevice.name || "ROOM TERMINAL" : "COMMAND DECK"),
    el("div", { id: "home-camera-slot" }, buildHomeCameraCard()),
    el("div", { id: "home-sentinel-slot" }, buildSentinelCard()),
    el("div", { id: "home-overview-slot" }, buildHomeOverviewCard()),
    el("div", { id: "home-command-slot" }, buildHomeCommandCard()),
    el("div", { id: "home-system-slot" }, buildHomeSystemCard()));
}

function updateHomeNonCameraSlots() {
  const sentinelSlot = document.getElementById("home-sentinel-slot");
  const overviewSlot = document.getElementById("home-overview-slot");
  const commandSlot = document.getElementById("home-command-slot");
  const systemSlot = document.getElementById("home-system-slot");
  if (sentinelSlot) sentinelSlot.replaceChildren(buildSentinelCard());
  if (overviewSlot) overviewSlot.replaceChildren(buildHomeOverviewCard());
  if (commandSlot) commandSlot.replaceChildren(buildHomeCommandCard());
  if (systemSlot) systemSlot.replaceChildren(buildHomeSystemCard());
}

function updateSentinelUI() {
  const sentinelSlot = document.getElementById("home-sentinel-slot");
  if (sentinelSlot) sentinelSlot.replaceChildren(buildSentinelCard());
}

async function setMobileLight(light, change) {
  if (terminal.lightBusy || terminal.error || terminal.home?.stale || state.offline) return;
  const generation = terminal.generation;
  terminal.lightBusy = light.entity_id;
  terminal.notice = "";
  render();
  try {
    const response = await apiPost(terminalApi + "/light", {entity_id: light.entity_id, ...change});
    if (generation !== terminal.generation) return;
    const result = response.data.results?.[0];
    terminal.notice = response.ok && result
      ? result.status === "confirmed" ? light.name + " updated."
        : result.accepted ? light.name + " accepted the request. State is unconfirmed."
          : light.name + " could not be updated."
      : "The light command could not be confirmed.";
  } catch (_) {
    if (generation !== terminal.generation) return;
    terminal.notice = "Connection lost. Check the light’s state before trying again.";
  }
  terminal.lightBusy = "";
  await loadHome();
  render();
}

function renderTerminalLighting() {
  const snapshot = terminal.home;
  const offline = !snapshot || snapshot.stale || !!terminal.error || state.offline;
  const body = el("div", {className: "terminal-deck"},
    terminalTitle("HOME CONTROL", "LIGHTING",
      terminalButton("Refresh", () => { loadHome(); render(); }, {disabled: terminal.loading || !!terminal.lightBusy})));
  if (terminal.error || terminal.notice || offline) {
    body.append(el("p", {className: "terminal-feedback", role: "status",
      text: [terminal.notice, terminal.error || (snapshot && offline ? "Showing last known lighting state." :
        !snapshot ? terminal.loading ? "Loading rooms…" : "Waiting for room data." : "")].filter(Boolean).join(" ")}));
  }
  if (!snapshot) return body;
  const rooms = snapshot.areas.filter(room => room.count);
  const room = rooms.find(item => (item.id ?? item.name) === terminal.room);
  if (!room) {
    const grid = el("div", {className: "terminal-room-grid"});
    for (const item of rooms) {
      grid.append(el("button", {type: "button", className: "terminal-instrument terminal-room",
        onClick: () => { terminal.room = item.id ?? item.name; render(); }},
      el("span", {className: "terminal-room-led" + (item.on ? " is-on" : ""), "aria-hidden": "true"}),
      el("strong", {text: item.name}), el("span", {text: item.on + " on · " + item.count + " lights"})));
    }
    body.append(rooms.length ? grid : el("p", {className: "terminal-feedback", text: "No permitted lights are available."}));
    return body;
  }
  body.append(terminalButton("‹ Rooms", () => { terminal.room = null; render(); }),
    el("h2", {className: "terminal-room-name", text: room.name}));
  for (const light of room.lights) {
    const on = light.state === "on";
    const disabled = offline || !light.available || !!terminal.lightBusy;
    const power = terminalButton(on ? "On" : "Off", () => setMobileLight(light, {power: !on}),
      {className: "terminal-control" + (on ? " is-lit" : ""), "aria-label": light.name + " power",
        "aria-pressed": String(on), disabled});
    const card = el("section", {className: "terminal-instrument terminal-light" + (on ? " is-on" : "")},
      el("div", {className: "terminal-light-head"}, el("div", {},
        el("h3", {text: light.name}),
        el("span", {text: light.available ? on ? "On" : "Off" : "Unavailable"})), power));
    if (light.can_dim && on) {
      const value = el("output", {text: (light.brightness_percent ?? 1) + "%"});
      card.append(el("label", {className: "terminal-brightness"},
        el("span", {text: "Brightness"}), value,
        el("input", {type: "range", min: 1, max: 100, value: light.brightness_percent ?? 1,
          "aria-label": light.name + " brightness", disabled,
          onInput: (event) => { value.textContent = event.target.value + "%"; },
          onChange: (event) => setMobileLight(light, {brightness: +event.target.value})})));
    }
    body.append(card);
  }
  return body;
}

function renderTerminalTextCommand() {
  const generation = terminal.generation;
  const input = el("textarea", {id: "terminal-command-text", rows: 3, maxlength: 2000,
    placeholder: "Type a message", "aria-label": "Message to ASTRA",
    onInput: (event) => { terminal.draft = event.target.value; }});
  input.value = terminal.draft;
  const turns = el("div", {className: "terminal-conversation", "aria-live": "polite"},
    terminal.turns.map(turn => el("article", {className: "terminal-message " + turn.role},
      el("strong", {text: turn.role === "user" ? "You" : "ASTRA"}), el("p", {text: turn.text}))),
    terminal.thinking ? el("p", {role: "status", text: "ASTRA is responding…"}) : null);
  const form = el("form", {className: "terminal-instrument terminal-composer",
    onSubmit: async (event) => {
      event.preventDefault();
      const message = terminal.draft.trim();
      if (!message || terminal.thinking || state.offline) return;
      terminal.turns = [...terminal.turns.slice(-18), {role: "user", text: message}];
      terminal.draft = "";
      terminal.thinking = true;
      render();
      let text;
      try {
        const result = await apiPost(terminalApi + "/command", {text: message});
        text = result.ok && result.data.response ? result.data.response : "CORE did not return a reply. Try again.";
      } catch (_) {
        text = "Connection lost before CORE replied.";
      }
      if (generation !== terminal.generation) return;
      terminal.turns.push({role: "assistant", text});
      terminal.thinking = false;
      render();
    }}, input, el("button", {type: "submit", className: "terminal-control is-lit",
      disabled: terminal.thinking || state.offline, text: "Send"}));
  return el("div", {className: "terminal-deck"}, terminalTitle("COMMAND", "AI CORE"), turns, form);
}

function cameraSelected() {
  if (!state.authenticated) return false;
  if (sentinel.takeover) return true;
  return state.mode === "terminal" && (
    state.terminalScreen === "command"
    || state.terminalScreen === "cameras"
    || (state.terminalScreen === "lighting" && hzState.envTab === "cameras")
  );
}

function stopMobileCamera() {
  camera.generation++;
  clearTimeout(camera.retry);
  clearInterval(camera.watchdog);
  camera.attempt = 0;
  if (camera.video) {
    camera.video.pause();
    camera.video.removeAttribute("src");
    camera.video.load();
  }
  Object.assign(camera, {player: null, video: null, device: null, status: null, retry: null, watchdog: null,
    pending: null, path: "", reused: false, expandBtn: null, takeoverBar: null, audioBtn: null});
}

function closeMobileCamera() {
  stopMobileCamera();
  if (sentinel.takeover) {
    sentinel.takeover = false;
    sentinel.audioBlocked = false;
    sentinel.status = sentinel.armed ? "armed" : "disarmed";
    sentinel.statusText = sentinel.armed ? "Armed · Listening for sound" : "Disarmed";
  }
  render();
}

async function loadCameraInventory({ force = false } = {}) {
  if (!state.authenticated || camera.loading) return;
  if (camera.inventory.length && !force) {
    if (state.mode === "terminal" && state.terminalScreen === "command" && !camera.player) {
      const def = resolveDefaultCamera();
      if (def?.stream) openMobileCamera(def, { target: "home" });
    }
    if (sentinel.armed && !sentinel.pollGen && !document.hidden) {
      if (!sentinel.entity) sentinel.entity = resolveSentinelCamera();
      if (sentinel.entity) pollSentinelLoop();
    }
    return;
  }
  camera.loading = true;
  camera.error = "";
  if (state.mode === "terminal" && state.terminalScreen === "cameras" && !camera.player) render();
  try {
    const result = await apiGet(terminalApi + "/cameras");
    if (!result.ok || !Array.isArray(result.data.cameras)) throw Error();
    camera.inventory = result.data.cameras;
    if (!sentinel.entity) {
      sentinel.entity = resolveSentinelCamera();
      saveSentinelConfig();
    }
    if (state.mode === "terminal" && state.terminalScreen === "command" && !camera.player) {
      const def = resolveDefaultCamera();
      if (def?.stream) openMobileCamera(def, { target: "home" });
      else {
        const slot = document.getElementById("home-camera-slot");
        if (slot) slot.replaceChildren(buildHomeCameraCard());
      }
    }
    if (sentinel.armed && sentinel.entity && !sentinel.pollGen && !document.hidden) {
      pollSentinelLoop();
    }
  } catch (_) {
    camera.error = "Camera inventory is unavailable.";
  } finally {
    camera.loading = false;
    if (state.mode === "terminal") {
      if (state.terminalScreen === "cameras" && !camera.player) render();
      else if (state.terminalScreen === "command") {
        if (!camera.player) {
          const slot = document.getElementById("home-camera-slot");
          if (slot) slot.replaceChildren(buildHomeCameraCard());
        }
        updateSentinelUI();
      }
    }
  }
}

async function refreshCameras() {
  await loadCameraInventory({ force: true });
}

function mobileCameraStatus(text) {
  if (camera.status) camera.status.textContent = text;
}

function reportMobileCamera(event, code = 0) {
  const now = performance.now();
  if (!camera.player || now - (camera.reported.get(event) ?? -Infinity) < 10000) return;
  camera.reported.set(event, now);
  apiPost(terminalApi + "/camera/diagnostics", {
    event, code, elapsed_ms: Math.min(120000, Math.max(0, Math.round(now - camera.started)))
  }).catch(() => {});
}

function startCameraVideo(video, path, generation) {
  video.src = path;
  if (sentinel.takeover) {
    video.muted = false;
    video.play().then(() => {
      sentinel.audioBlocked = false;
      if (camera.audioBtn) camera.audioBtn.hidden = true;
    }).catch(() => {
      video.muted = true;
      sentinel.audioBlocked = true;
      if (camera.audioBtn) camera.audioBtn.hidden = false;
      video.play().catch(error => {
        if (generation === camera.generation && error.name === "NotAllowedError") {
          reportMobileCamera("autoplay_blocked");
          mobileCameraStatus("Tap Play to start the stream.");
        }
      });
    });
    return;
  }
  video.play().catch(error => {
    if (generation === camera.generation && error.name === "NotAllowedError") {
      reportMobileCamera("autoplay_blocked");
      mobileCameraStatus("Tap Play to start the stream.");
    }
  });
}

function retryMobileCamera() {
  if (camera.retry || camera.pending || !camera.player || document.hidden) return;
  if (state.offline || !navigator.onLine) {
    mobileCameraStatus("Disconnected. Waiting for network…");
    reportMobileCamera("offline");
    return;
  }
  const generation = camera.generation;
  const delay = Math.min(30, 2 ** Math.min(++camera.attempt, 5));
  mobileCameraStatus("Stream interrupted. Reconnecting…");
  camera.retry = setTimeout(() => {
    camera.retry = null;
    if (camera.generation !== generation || document.hidden) return;
    if (camera.path && !camera.reused) {
      reportMobileCamera("reload_same");
      camera.reused = true;
      startCameraVideo(camera.video, camera.path, generation);
    } else {
      reportMobileCamera("renew_ticket");
      connectMobileCamera();
    }
  }, delay * 1000);
}

async function connectMobileCamera() {
  const generation = camera.generation;
  if (!camera.player || !cameraSelected() || document.hidden || camera.pending) return;
  const request = {};
  camera.pending = request;
  const video = camera.video;
  mobileCameraStatus("Starting live stream…");
  try {
    const response = await apiPost(terminalApi + "/camera/play", {
      entity: camera.device.id, device: roomDevice.id
    });
    if (generation !== camera.generation || document.hidden) return;
    if (!response.ok || !/^\/mobile-api\/terminal\/camera\/hls\/[\w-]{64}\/(?:master_)?playlist\.m3u8$/.test(response.data.path)) {
      reportMobileCamera("open_failed", response.status);
      if (response.status === 401) {
        mobileCameraStatus("Session expired. Sign in again to view cameras.");
        return;
      }
      throw Error();
    }
    camera.path = response.data.path;
    camera.reused = false;
    startCameraVideo(video, camera.path, generation);
  } catch (_) {
    if (generation === camera.generation) {
      camera.pending = null;
      retryMobileCamera();
    }
  } finally {
    if (camera.pending === request) camera.pending = null;
  }
}

function applyTakeoverOverlay(active) {
  if (!camera.player) return;
  camera.player.classList.toggle("sentinel-takeover-active", active);
  if (active) {
    camera.player.classList.add("mobile-camera-expanded");
    if (camera.expandBtn) {
      camera.expandBtn.textContent = "Restore";
      camera.expandBtn.setAttribute("aria-pressed", "true");
    }
    if (camera.takeoverBar) camera.takeoverBar.hidden = false;
    if (camera.video) {
      camera.video.muted = false;
      camera.video.play().then(() => {
        sentinel.audioBlocked = false;
        if (camera.audioBtn) camera.audioBtn.hidden = true;
      }).catch(() => {
        camera.video.muted = true;
        sentinel.audioBlocked = true;
        if (camera.audioBtn) camera.audioBtn.hidden = false;
      });
    }
  } else {
    camera.player.classList.remove("mobile-camera-expanded");
    if (camera.expandBtn) {
      camera.expandBtn.textContent = "Expand";
      camera.expandBtn.setAttribute("aria-pressed", "false");
    }
    if (camera.takeoverBar) camera.takeoverBar.hidden = true;
    if (camera.audioBtn) camera.audioBtn.hidden = true;
  }
}

function dismissSentinelTakeover() {
  sentinel.takeover = false;
  sentinel.audioBlocked = false;
  sentinel.status = sentinel.armed ? "armed" : "disarmed";
  sentinel.statusText = sentinel.armed ? "Armed · Listening for sound" : "Disarmed";
  applyTakeoverOverlay(false);
  updateSentinelUI();
  if (state.mode === "terminal" && !["command", "cameras"].includes(state.terminalScreen)) {
    stopMobileCamera();
    render();
  }
}

function armSentinel(entity) {
  if (!entity) return;
  sentinel.armed = true;
  sentinel.entity = entity;
  sentinel.armToken = crypto.randomUUID().replaceAll("-", "");
  sentinel.coreSession = "";
  sentinel.ack = "0";
  sentinel.seenEvents.clear();
  sentinel.failures = 0;
  sentinel.takeover = false;
  sentinel.status = "arming";
  sentinel.statusText = "Arming SENTINEL…";
  saveSentinelConfig();
  updateSentinelUI();
  pollSentinelLoop();
}

function disarmSentinel() {
  sentinel.armed = false;
  sentinel.pollGen++;
  clearTimeout(sentinel.retryTimer);
  sentinel.retryTimer = null;
  sentinel.takeover = false;
  sentinel.audioBlocked = false;
  sentinel.status = "disarmed";
  sentinel.statusText = "Disarmed";
  saveSentinelConfig();
  applyTakeoverOverlay(false);
  updateSentinelUI();
  if (state.mode === "terminal" && !["command", "cameras"].includes(state.terminalScreen) && camera.player) {
    stopMobileCamera();
    render();
  }
}

function triggerSentinelTakeover() {
  sentinel.takeover = true;
  sentinel.status = "triggered";
  sentinel.statusText = "Sound detected — Live takeover";
  const targetDevice = camera.inventory.find(c => c.id === sentinel.entity)
    || { id: sentinel.entity, name: "SENTINEL Camera", stream: true, sound: true };
  if (state.mode !== "terminal" || !["command", "cameras"].includes(state.terminalScreen)) {
    state.mode = "terminal";
    state.terminalScreen = "command";
  }
  if (!camera.player || camera.device?.id !== targetDevice.id) {
    openMobileCamera(targetDevice, { takeover: true });
  } else {
    applyTakeoverOverlay(true);
  }
  updateSentinelUI();
}

async function pollSentinelLoop() {
  if (!state.authenticated || !sentinel.armed || !sentinel.entity || document.hidden) return;
  const gen = ++sentinel.pollGen;
  clearTimeout(sentinel.retryTimer);
  sentinel.retryTimer = null;
  if (!sentinel.armToken) sentinel.armToken = crypto.randomUUID().replaceAll("-", "");

  while (gen === sentinel.pollGen && state.authenticated && sentinel.armed && !document.hidden) {
    if (state.offline || !navigator.onLine) {
      sentinel.status = "reconnecting";
      sentinel.statusText = "Offline — waiting to reconnect…";
      updateSentinelUI();
      return;
    }
    try {
      const res = await apiPost(terminalApi + "/camera/listen", {
        entity: sentinel.entity,
        device: roomDevice.id,
        arm: sentinel.armToken,
        core_session: sentinel.coreSession,
        ack: sentinel.ack
      });
      if (gen !== sentinel.pollGen || !sentinel.armed) return;

      if (res.status === 401) {
        clearTerminal();
        state.authenticated = false;
        state.csrfToken = "";
        render();
        return;
      }
      if (res.status === 404) {
        sentinel.status = "unavailable";
        sentinel.statusText = "Sound monitoring unavailable for this camera";
        updateSentinelUI();
        return;
      }
      if (!res.ok) throw new Error(`HTTP ${res.status}`);

      const data = res.data || {};
      sentinel.failures = 0;
      if (data.core_session && data.core_session !== sentinel.coreSession) {
        sentinel.coreSession = data.core_session;
        sentinel.ack = data.cursor || "0";
        sentinel.seenEvents.clear();
        sentinel.status = sentinel.takeover ? "triggered" : "armed";
        sentinel.statusText = sentinel.takeover ? "Sound detected — Live takeover" : "Armed · Listening for sound";
        updateSentinelUI();
        continue;
      }

      if (data.activity && data.event_id) {
        const evKey = `${sentinel.coreSession}:${data.event_id}`;
        sentinel.ack = String(data.event_id);
        if (!sentinel.seenEvents.has(evKey)) {
          sentinel.seenEvents.add(evKey);
          sentinel.lastEventAt = Date.now();
          triggerSentinelTakeover();
        }
      } else if (!sentinel.takeover) {
        sentinel.status = "armed";
        sentinel.statusText = "Armed · Listening for sound";
        updateSentinelUI();
      }
    } catch (_) {
      if (gen !== sentinel.pollGen || !sentinel.armed) return;
      sentinel.failures += 1;
      if (sentinel.failures >= 3) {
        sentinel.status = "degraded";
        sentinel.statusText = state.subscriptionStatus === "active"
          ? "Degraded — listener interrupted (Web Push fallback active)"
          : "Degraded — listener interrupted";
      } else {
        sentinel.status = "reconnecting";
        sentinel.statusText = "Reconnecting SENTINEL listener…";
      }
      updateSentinelUI();
      const delay = Math.min(15000, 1000 * (2 ** Math.min(sentinel.failures - 1, 4)));
      sentinel.retryTimer = setTimeout(() => {
        if (gen === sentinel.pollGen && sentinel.armed && !document.hidden) pollSentinelLoop();
      }, delay);
      return;
    }
  }
}

function openMobileCamera(device, options = {}) {
  stopMobileCamera();
  const video = el("video", {playsinline: true, controls: true, preload: "auto", "aria-label": device.name});
  if (!video.canPlayType("application/vnd.apple.mpegurl")) {
    camera.error = "This browser does not support native HLS. Open ASTRA in Safari.";
    render();
    return;
  }
  video.muted = !options.takeover;
  const status = el("p", {className: "terminal-feedback", role: "status"});
  const audioBtn = terminalButton("TAP FOR LIVE AUDIO", () => {
    video.muted = false;
    video.play().then(() => {
      sentinel.audioBlocked = false;
      audioBtn.hidden = true;
    }).catch(() => mobileCameraStatus("Tap Play to enable live audio."));
  }, { className: "terminal-control is-lit sentinel-audio-btn", hidden: true });

  const takeoverBar = el("div", { className: "sentinel-takeover-bar", hidden: !options.takeover },
    el("div", { className: "sentinel-takeover-title" },
      statusTag("tag-critical", "◈!!", "SENTINEL // SOUND DETECTED"),
      el("span", { className: "micro-label", text: device.name })
    ),
    el("div", { className: "btn-row" },
      audioBtn,
      terminalButton("Dismiss (Keep Armed)", dismissSentinelTakeover, { className: "terminal-control is-lit" }),
      terminalButton("Disarm", disarmSentinel, { className: "terminal-control" })
    )
  );

  const mute = terminalButton("Unmute", () => {
    video.muted = !video.muted;
    if (!video.muted) {
      video.play().then(() => {
        sentinel.audioBlocked = false;
        audioBtn.hidden = true;
      }).catch(() => mobileCameraStatus("Tap Play to enable live audio."));
    }
  });
  video.addEventListener("volumechange", () => {
    mute.textContent = video.muted ? "Unmute" : "Mute";
    if (!video.muted) audioBtn.hidden = true;
  });
  const expand = terminalButton(options.takeover ? "Restore" : "Expand", () => {
    const expanded = camera.player.classList.toggle("mobile-camera-expanded");
    expand.textContent = expanded ? "Restore" : "Expand";
    expand.setAttribute("aria-pressed", String(expanded));
  }, {"aria-pressed": options.takeover ? "true" : "false"});
  let lastFrame = -1;
  let lastProgress = performance.now();
  let healthySince = 0;
  let lastSeekAt = 0;
  const current = () => camera.video === video && !document.hidden;
  const seekableRange = () => {
    if (!video.seekable || video.seekable.length === 0) return null;
    const idx = video.seekable.length - 1;
    return { start: video.seekable.start(0), end: video.seekable.end(idx) };
  };
  const jumpToLive = (force = false) => {
    const range = seekableRange();
    if (!range || !Number.isFinite(range.end)) return;
    const lag = range.end - video.currentTime;
    const now = performance.now();
    if (force || (lag > 4.5 && now - lastSeekAt > 10000)) {
      const target = Math.max(range.start, range.end - 1.8);
      if (Math.abs(target - video.currentTime) > 0.5) {
        lastSeekAt = now;
        video.currentTime = target;
      }
    }
  };
  const updateLiveBadge = () => {
    const range = seekableRange();
    if (!range || !Number.isFinite(range.end)) return;
    const lag = Math.max(0, range.end - video.currentTime);
    if (lag <= 3.5) {
      mobileCameraStatus(`LIVE · ~${lag.toFixed(1)}s behind edge`);
    } else {
      mobileCameraStatus(`DELAYED · ${lag.toFixed(1)}s behind live edge`);
    }
  };
  const returnLive = terminalButton("Return to Live", () => {
    jumpToLive(true);
    if (video.paused) video.play().catch(() => {});
    updateLiveBadge();
  });
  video.addEventListener("loadedmetadata", () => {
    if (current()) jumpToLive(true);
  });
  video.addEventListener("timeupdate", () => {
    if (!current() || lastFrame === video.currentTime) return;
    lastFrame = video.currentTime;
    lastProgress = performance.now();
    clearTimeout(camera.retry);
    camera.retry = null;
    if (healthySince && lastProgress - healthySince >= 10000) camera.attempt = 0;
    updateLiveBadge();
  });
  video.addEventListener("loadstart", () => {
    lastProgress = performance.now();
    healthySince = 0;
  });
  video.addEventListener("playing", () => {
    if (!current()) return;
    healthySince = lastProgress = performance.now();
    reportMobileCamera("playing");
    jumpToLive(false);
    updateLiveBadge();
  });
  video.addEventListener("waiting", () => {
    if (!current()) return;
    healthySince = 0;
    reportMobileCamera("waiting");
    mobileCameraStatus("Buffering…");
  });
  video.addEventListener("error", () => {
    if (!current() || video.error?.code === 1) return;
    reportMobileCamera("media_error", video.error?.code || 0);
    retryMobileCamera();
  });
  const closeBtn = options.target === "home" ? null : terminalButton("Close", closeMobileCamera);
  const playerClass = "terminal-instrument mobile-camera-player"
    + (options.takeover ? " mobile-camera-expanded sentinel-takeover-active" : "");
  camera.player = el("section", {className: playerClass},
    takeoverBar,
    options.target === "home" ? null : el("h2", {text: device.name}),
    el("div", {className: "mobile-camera-frame"}, video),
    status,
    el("div", {className: "btn-row"}, mute, returnLive, expand, closeBtn));
  Object.assign(camera, {device, video, status, expandBtn: expand, takeoverBar, audioBtn, started: performance.now(), reported: new Map()});
  reportMobileCamera("startup");
  camera.watchdog = setInterval(() => {
    if (!current() || !video.currentSrc || video.paused) return;
    if (performance.now() - lastProgress > 25000) {
      reportMobileCamera("stalled");
      retryMobileCamera();
      return;
    }
    jumpToLive(false);
    updateLiveBadge();
  }, 3000);

  if (state.mode === "terminal" && state.terminalScreen === "command") {
    const body = document.getElementById("home-camera-body");
    if (body) body.replaceChildren(camera.player);
    else render();
  } else {
    render();
  }
  connectMobileCamera();
}

function renderMobileCameras() {
  if (camera.player) return camera.player;
  return el("div", {className: "terminal-deck"},
    terminalTitle("CAMERAS", "HOME SECURITY", terminalButton("Refresh", refreshCameras, {disabled: camera.loading})),
    camera.error || camera.loading
      ? el("p", {role: "status", className: "terminal-feedback", text: camera.error || "Loading cameras…"}) : null,
    !camera.inventory.length && !camera.loading && !camera.error ? el("p", {text: "No configured cameras."}) : null,
    camera.inventory.map(device => instrument(device.name,
      el("p", {text: device.health?.video?.status === "available" ? "Video recently verified by CORE" : "Live video status unverified"}),
      device.stream ? terminalButton("View live", () => openMobileCamera(device))
        : el("p", {text: "Live stream unavailable"}))));
}

async function syncRoomWakeLock() {
  const requested = state.authenticated && roomDevice.wake && !document.hidden;
  if (!requested && screenLock) {
    const lock = screenLock;
    screenLock = null;
    await lock.release().catch(() => {});
  }
  if (!navigator.wakeLock) {
    wakeState = "unsupported";
  } else if (!requested) {
    wakeState = "inactive";
  } else if (!screenLock) {
    try {
      const lock = await navigator.wakeLock.request("screen");
      if (!state.authenticated || !roomDevice.wake || document.hidden) {
        await lock.release().catch(() => {});
        wakeState = "inactive";
      } else {
        screenLock = lock;
        wakeState = "active";
        lock.addEventListener("release", () => {
          if (screenLock === lock) {
            screenLock = null;
            if (wakeState === "active") wakeState = "inactive";
          }
          if (wakeStatus) wakeStatus.textContent = roomWakeStatus();
        });
      }
    } catch (_) {
      wakeState = "denied";
    }
  } else {
    wakeState = screenLock.released ? "inactive" : "active";
  }
  if (wakeStatus) wakeStatus.textContent = roomWakeStatus();
}

function roomWakeStatus() {
  if (wakeState === "active" && screenLock && !screenLock.released) return "Display wake lock active";
  if (wakeState === "unsupported" || !navigator.wakeLock) return "Display wake lock is unsupported in this browser";
  if (wakeState === "denied") return "Display wake lock denied by OS/browser";
  return "Display wake lock inactive";
}

function renderRoomSettings() {
  const form = el("form", {className: "terminal-instrument terminal-composer", onSubmit: event => {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    Object.assign(roomDevice, {mode: data.get("mode"), name: data.get("name").trim(),
      room: data.get("room"), wake: data.has("wake"), wakeVersion: 2});
    localStorage.setItem(roomKey, JSON.stringify(roomDevice));
    syncRoomWakeLock();
    render();
  }},
    el("h2", {className: "terminal-instrument-title", text: "ROOM TERMINAL"}),
    el("label", {}, "Mode", el("select", {name: "mode"},
      el("option", {value: "personal", selected: roomDevice.mode === "personal", text: "Personal"}),
      el("option", {value: "room", selected: roomDevice.mode === "room", text: "Room Terminal"}))),
    el("label", {}, "Device name", el("input", {name: "name", maxlength: 48, value: roomDevice.name})),
    el("label", {}, "Assigned room", el("select", {name: "room"},
      el("option", {value: "", text: "None"}),
      (terminal.home?.areas || []).map(room => {
        const key = room.id ?? room.name;
        return el("option", {value: key, selected: roomDevice.room === key, text: room.name});
      }))),
    el("label", {}, el("input", {name: "wake", type: "checkbox", checked: roomDevice.wake}), " Keep display awake when open"),
    wakeStatus = el("p", {role: "status", text: roomWakeStatus()}),
    el("button", {type: "submit", className: "terminal-control is-lit", text: "Save device settings"}));
  return form;
}

document.addEventListener("visibilitychange", () => {
  syncRoomWakeLock();
  if (document.hidden) {
    sentinel.pollGen++;
    clearTimeout(sentinel.retryTimer);
    sentinel.retryTimer = null;
    if (camera.player) {
      clearTimeout(camera.retry);
      camera.retry = null;
      camera.generation++;
      camera.pending = null;
      camera.video.pause();
      camera.video.removeAttribute("src");
      camera.video.load();
      mobileCameraStatus("Live view paused in background");
    }
    return;
  }
  if (state.authenticated && sentinel.armed && sentinel.entity && sentinel.status !== "unavailable") {
    pollSentinelLoop();
  }
  if (camera.player && cameraSelected()) {
    if (!sentinel.takeover) camera.video.muted = true;
    reportMobileCamera("foreground");
    connectMobileCamera();
  }
});

/* ==================== DOWNLOADS (qBittorrent / Radarr / Sonarr) ==================== */

const downloads = {
  viewMode: "queue", // "queue" | "add"
  queueFilter: "all", // "all" | "active" | "queued" | "paused" | "completed" | "failed"
  arrService: "radarr", // "radarr" | "sonarr"
  monitorMode: "all",
  statusData: null,
  optionsData: { radarr: null, sonarr: null },
  lookupQuery: "",
  lookupItems: [],
  lookupStatus: "",
  lookupMessage: "",
  loadingQueue: false,
  loadingLookup: false,
  busyAction: "",
  feedback: "",
  pendingConfirm: null,
  pollTimer: null,
};

function formatBytes(bytes) {
  const b = Number(bytes);
  if (!Number.isFinite(b) || b < 0) return "—";
  if (b < 1024) return `${b} B`;
  if (b < 1048576) return `${(b / 1024).toFixed(1)} KB`;
  if (b < 1073741824) return `${(b / 1048576).toFixed(1)} MB`;
  return `${(b / 1073741824).toFixed(2)} GB`;
}

function formatEta(seconds) {
  const s = Number(seconds);
  if (!Number.isFinite(s) || s < 0 || s >= 8640000) return "∞";
  if (s < 60) return `${s}s`;
  if (s < 3600) return `${Math.floor(s / 60)}m ${s % 60}s`;
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  return `${h}h ${m}m`;
}

function classifyTorrentBucket(item) {
  const st = String(item?.state || "unknown");
  if (st === "error" || st === "missingFiles" || st === "unknown") return "failed";
  if (st.startsWith("paused") || st.startsWith("stopped")) return "paused";
  if (st === "queuedDL" || st === "queuedUP" || st === "stalledDL") return "queued";
  if (Number(item?.progress || 0) >= 100 || st === "completed" || st === "uploading" || st === "seeding" || st === "stalledUP" || st === "forcedUP") return "completed";
  return "active";
}

function downloadsActive() {
  return state.authenticated && state.mode === "terminal" && state.terminalScreen === "downloads";
}

async function loadDownloadsStatus({ silent = false } = {}) {
  if (!state.authenticated || downloads.loadingQueue) return;
  downloads.loadingQueue = true;
  if (!silent && downloadsActive()) updateDownloadsSlots();
  try {
    const res = await apiGet(terminalApi + "/downloads");
    if (res.status === 401) {
      clearTerminal();
      state.authenticated = false;
      state.csrfToken = "";
      render();
      return;
    }
    if (res.ok && res.data && typeof res.data === "object") {
      downloads.statusData = res.data;
    } else {
      downloads.statusData = { status: "unavailable", message: "Downloads gateway unavailable.", vpn: { status: "unknown", verified: false }, torrents: [], transfer: {} };
    }
  } catch (_) {
    downloads.statusData = { status: "unavailable", message: "Connection lost while checking downloads.", vpn: { status: "unknown", verified: false }, torrents: [], transfer: {} };
  } finally {
    downloads.loadingQueue = false;
    if (downloadsActive()) updateDownloadsSlots();
  }
}

async function loadDownloadsOptions(service) {
  if (!state.authenticated) return;
  try {
    const res = await apiPost(terminalApi + "/downloads/options", { service });
    if (res.ok && res.data) downloads.optionsData[service] = res.data;
    else downloads.optionsData[service] = { status: "unavailable", message: `${service} options unavailable.`, profiles: [], folders: [] };
  } catch (_) {
    downloads.optionsData[service] = { status: "unavailable", message: `${service} options unavailable.`, profiles: [], folders: [] };
  }
  if (downloadsActive() && downloads.viewMode === "add" && downloads.arrService === service) {
    updateDownloadsAddOptionsSlot();
  }
}

function loadDownloadsAll() {
  loadDownloadsStatus();
  loadDownloadsOptions("radarr");
  loadDownloadsOptions("sonarr");
}

async function runDownloadsLookup() {
  const q = downloads.lookupQuery.trim();
  if (!q || downloads.loadingLookup || state.offline) return;
  downloads.loadingLookup = true;
  downloads.lookupMessage = "";
  downloads.feedback = "";
  updateDownloadsLookupSlot();
  try {
    const res = await apiPost(terminalApi + "/downloads/lookup", { service: downloads.arrService, query: q });
    if (res.ok && res.data) {
      downloads.lookupStatus = res.data.status || "ok";
      downloads.lookupItems = Array.isArray(res.data.items) ? res.data.items : [];
      if (res.data.status === "unavailable" && res.data.message) downloads.lookupMessage = res.data.message;
      else if (!downloads.lookupItems.length) downloads.lookupMessage = "No matching titles found.";
    } else {
      downloads.lookupStatus = "unavailable";
      downloads.lookupMessage = `${downloads.arrService} lookup failed.`;
    }
  } catch (_) {
    downloads.lookupStatus = "unavailable";
    downloads.lookupMessage = "Connection lost during search.";
  } finally {
    downloads.loadingLookup = false;
    if (downloadsActive()) updateDownloadsLookupSlot();
  }
}

async function executeTorrentControl(hash, action) {
  if (!hash || downloads.busyAction || state.offline) return;
  downloads.busyAction = `${hash}:${action}`;
  downloads.feedback = "";
  updateDownloadsSlots();
  try {
    const res = await apiPost(terminalApi + "/downloads/control", { hash, action });
    downloads.feedback = res.data?.message || (res.ok ? `Transfer ${action} requested.` : `Could not ${action} transfer.`);
  } catch (_) {
    downloads.feedback = `Connection lost while sending ${action}.`;
  } finally {
    downloads.busyAction = "";
    await loadDownloadsStatus({ silent: true });
  }
}

async function executeAddMedia(pending) {
  if (!pending || downloads.busyAction || state.offline) return;
  downloads.busyAction = `add:${pending.item.id}`;
  downloads.feedback = "";
  updateDownloadsConfirmSlot();
  try {
    const res = await apiPost(terminalApi + "/downloads/add", {
      service: pending.service,
      id: pending.item.id,
      title: pending.item.title,
      quality_profile_id: pending.profile.id,
      root_folder_path: pending.folder.path,
      monitor: pending.monitor || "all",
    });
    downloads.feedback = res.data?.message || (res.ok ? `Added ${pending.item.title}.` : `Failed to add ${pending.item.title}.`);
    if (res.ok) {
      pending.item.in_library = true;
      pending.item.monitored = true;
      downloads.pendingConfirm = null;
      await loadDownloadsStatus({ silent: true });
    }
  } catch (_) {
    downloads.feedback = `Connection lost while adding ${pending.item.title}.`;
  } finally {
    downloads.busyAction = "";
    if (downloadsActive()) {
      updateDownloadsConfirmSlot();
      updateDownloadsLookupSlot();
      updateDownloadsSlots();
    }
  }
}

function buildDownloadsSummaryContent() {
  const d = downloads.statusData;
  const vpn = d?.vpn || {};
  const tr = d?.transfer || {};
  const vpnTag = state.offline
    ? statusTag("tag-critical", "◈!!", "CORE OFFLINE")
    : vpn.verified
      ? statusTag("tag-online", "◆✓", "VPN PROTECTED")
      : (vpn.status === "degraded" || vpn.status === "offline")
        ? statusTag("tag-critical", "◈!!", `VPN ${String(vpn.status).toUpperCase()}`)
        : statusTag("tag-stale", "◇?", "VPN UNVERIFIED");
  const dl = tr.dl_speed !== undefined ? `${formatBytes(tr.dl_speed)}/s` : "—";
  const ul = tr.up_speed !== undefined ? `${formatBytes(tr.up_speed)}/s` : "—";
  const free = tr.free_space >= 0 ? `${formatBytes(tr.free_space)} free` : "";
  const count = Array.isArray(d?.torrents) ? d.torrents.length : 0;

  return el("section", { className: "terminal-instrument downloads-summary-card" },
    el("div", { className: "section-header" },
      vpnTag,
      el("span", { className: "micro-label", text: `${count} TRANSFERS` })
    ),
    el("p", { className: "downloads-transfer-line tech-text", text: `↓ ${dl}  ·  ↑ ${ul}${free ? `  ·  ${free}` : ""}` }),
    el("div", { className: "downloads-mode-row" },
      terminalButton(`Queue (${count})`, () => { downloads.viewMode = "queue"; render(); }, {
        className: "terminal-control" + (downloads.viewMode === "queue" ? " is-lit" : "")
      }),
      terminalButton("Add Media", () => { downloads.viewMode = "add"; render(); }, {
        className: "terminal-control" + (downloads.viewMode === "add" ? " is-lit" : "")
      })
    )
  );
}

function buildDownloadsConfirmContent() {
  const p = downloads.pendingConfirm;
  if (!p) return null;
  const busy = !!downloads.busyAction;
  if (p.type === "control") {
    return el("section", { className: "terminal-instrument panel-action downloads-confirm-card", role: "alertdialog", "aria-label": "Confirm transfer action" },
      el("div", { className: "section-header" },
        statusTag("tag-action", "▲!", `CONFIRM ${p.action.toUpperCase()}`),
        el("span", { className: "micro-label", text: "EXPLICIT CONFIRMATION" })
      ),
      el("p", { className: "body-copy", text: `${p.action === "recheck" ? "Recheck local files" : "Stop transfer"} for "${p.name}"?` }),
      el("div", { className: "btn-row" },
        terminalButton(busy ? "Working…" : `Confirm ${p.action}`, () => {
          const target = downloads.pendingConfirm;
          downloads.pendingConfirm = null;
          executeTorrentControl(target.hash, target.action);
        }, { className: "terminal-control is-lit", disabled: busy }),
        terminalButton("Cancel", () => { downloads.pendingConfirm = null; updateDownloadsConfirmSlot(); }, { disabled: busy })
      )
    );
  }
  return el("section", { className: "terminal-instrument panel-action downloads-confirm-card", role: "alertdialog", "aria-label": "Confirm media addition" },
    el("div", { className: "section-header" },
      statusTag("tag-action", "▲!", `ADD TO ${p.service.toUpperCase()}`),
      el("span", { className: "micro-label", text: "EXPLICIT CONFIRMATION" })
    ),
    el("p", { className: "body-copy", text: `Add "${p.item.title}${p.item.year ? ` (${p.item.year})` : ""}" to ${p.service === "radarr" ? "Radarr" : "Sonarr"} and start search?` }),
    el("p", { className: "tech-text", text: `Profile: ${p.profile.name} · Folder: ${p.folder.path}` }),
    el("div", { className: "btn-row" },
      terminalButton(busy ? "Adding…" : "Confirm Add & Search", () => executeAddMedia(p), { className: "terminal-control is-lit", disabled: busy }),
      terminalButton("Cancel", () => { downloads.pendingConfirm = null; updateDownloadsConfirmSlot(); }, { disabled: busy })
    )
  );
}

function buildDownloadsQueueContent() {
  const d = downloads.statusData;
  const torrents = Array.isArray(d?.torrents) ? d.torrents : [];
  const unavailable = d && d.status && d.status !== "ok";
  const filters = [
    ["all", `ALL (${torrents.length})`],
    ["active", "ACTIVE"],
    ["queued", "QUEUED"],
    ["paused", "PAUSED"],
    ["completed", "DONE"],
    ["failed", "FAILED"],
  ];
  const filterStrip = el("div", { className: "filter-strip", role: "group", "aria-label": "Download filters" },
    filters.map(([key, label]) => el("button", {
      type: "button",
      className: "filter-chip",
      "aria-pressed": downloads.queueFilter === key ? "true" : "false",
      text: label,
      onClick: () => { downloads.queueFilter = key; updateDownloadsSlots(); }
    }))
  );

  const visible = torrents.filter(t => downloads.queueFilter === "all" || classifyTorrentBucket(t) === downloads.queueFilter);
  const list = [];
  if (!d) {
    list.push(el("div", { className: "terminal-instrument" },
      el("p", { className: "muted-copy", role: "status", text: "Loading qBittorrent transfers…" })));
  } else if (unavailable) {
    list.push(el("div", { className: "terminal-instrument panel-stale" },
      statusTag("tag-stale", "◇?", "SERVICE UNAVAILABLE"),
      el("p", { className: "body-copy", role: "status", text: d.message || "qBittorrent queue is unavailable." })));
  } else if (!visible.length) {
    list.push(el("div", { className: "terminal-instrument" },
      el("p", { className: "muted-copy", role: "status", text: torrents.length ? `No ${downloads.queueFilter} transfers.` : "Queue is empty (0 transfers in qBittorrent)." })));
  } else {
    for (const item of visible) {
      const st = String(item.state || "unknown");
      const isStopped = st.startsWith("paused") || st.startsWith("stopped");
      const isErrored = st === "error" || st === "missingFiles";
      const remaining = Math.max(0, Number(item.size || 0) - Number(item.downloaded || 0));
      const pct = Math.max(0, Math.min(100, Number(item.progress || 0)));
      const tag = isErrored
        ? statusTag("tag-critical", "◈!!", (item.state_label || st).toUpperCase())
        : isStopped
          ? statusTag("tag-unknown", "◇", (item.state_label || st).toUpperCase())
          : pct >= 100
            ? statusTag("tag-online", "◆✓", (item.state_label || st).toUpperCase())
            : statusTag("tag-recovering", "◐", (item.state_label || st).toUpperCase());

      const resumeAction = st.startsWith("stopped") ? "start" : "resume";
      const primaryBtn = isStopped
        ? terminalButton("Resume", () => executeTorrentControl(item.hash, resumeAction), { className: "terminal-control is-lit", disabled: !!downloads.busyAction || state.offline })
        : terminalButton("Pause", () => executeTorrentControl(item.hash, "pause"), { disabled: !!downloads.busyAction || state.offline });
      const stopBtn = terminalButton("Stop", () => {
        downloads.pendingConfirm = { type: "control", hash: item.hash, name: item.name || "transfer", action: "stop" };
        updateDownloadsConfirmSlot();
      }, { disabled: !!downloads.busyAction || state.offline });
      const recheckBtn = terminalButton("Recheck", () => {
        downloads.pendingConfirm = { type: "control", hash: item.hash, name: item.name || "transfer", action: "recheck" };
        updateDownloadsConfirmSlot();
      }, { disabled: !!downloads.busyAction || state.offline });

      list.push(el("section", { className: `terminal-instrument download-card ${isErrored ? "panel-critical" : ""}` },
        el("div", { className: "download-card-head" },
          el("h3", { className: "download-name", text: item.name || "Unnamed transfer" }),
          tag
        ),
        el("div", { className: "download-progress-track", role: "progressbar", "aria-valuenow": String(pct), "aria-valuemin": "0", "aria-valuemax": "100" },
          el("div", { className: `download-progress-fill ${isErrored ? "is-error" : pct >= 100 ? "is-done" : ""}`, style: `width: ${pct}%` })
        ),
        el("p", { className: "tech-text download-metrics", text: `${pct}% · ${formatBytes(item.downloaded)} / ${formatBytes(item.size)} · Rem ${formatBytes(remaining)}` }),
        el("p", { className: "tech-text download-metrics", text: `↓ ${formatBytes(item.dlspeed)}/s · ↑ ${formatBytes(item.upspeed)}/s${pct < 100 && !isStopped ? ` · ETA ${formatEta(item.eta)}` : ""}` }),
        item.error ? el("p", { className: "terminal-feedback", text: item.error }) : null,
        el("div", { className: "downloads-card-actions" }, primaryBtn, stopBtn, recheckBtn)
      ));
    }
  }
  return el("div", { className: "stack-list" }, filterStrip, ...list);
}

function buildDownloadsAddOptionsContent() {
  const svc = downloads.arrService;
  const opts = downloads.optionsData[svc];
  const profiles = opts?.profiles || [];
  const folders = opts?.folders || [];
  if (opts && opts.status === "unavailable") {
    return el("div", { className: "terminal-instrument panel-stale" },
      statusTag("tag-stale", "◇?", `${svc.toUpperCase()} UNAVAILABLE`),
      el("p", { className: "muted-copy", text: opts.message || `${svc} is unavailable.` }));
  }
  return el("div", { className: "terminal-instrument downloads-options-card" },
    el("label", { className: "sentinel-field" },
      el("span", { className: "micro-label", text: "QUALITY PROFILE" }),
      el("select", { id: "downloads-profile-select", className: "terminal-select", "aria-label": "Quality profile" },
        profiles.length
          ? profiles.map(p => el("option", { value: String(p.id), text: p.name }))
          : [el("option", { value: "", text: "Loading profiles…" })])
    ),
    el("label", { className: "sentinel-field" },
      el("span", { className: "micro-label", text: "ROOT FOLDER" }),
      el("select", { id: "downloads-folder-select", className: "terminal-select", "aria-label": "Root folder" },
        folders.length
          ? folders.map(f => el("option", { value: f.path, text: `${f.path} (${formatBytes(f.free_space)} free)` }))
          : [el("option", { value: "", text: "Loading folders…" })])
    ),
    svc === "sonarr" ? el("label", { className: "sentinel-field" },
      el("span", { className: "micro-label", text: "MONITOR MODE" }),
      el("select", {
        id: "downloads-monitor-select",
        className: "terminal-select",
        "aria-label": "Episode monitor mode",
        onChange: (e) => { downloads.monitorMode = e.target.value; }
      },
        el("option", { value: "all", selected: downloads.monitorMode === "all", text: "All seasons" }),
        el("option", { value: "future", selected: downloads.monitorMode === "future", text: "Future episodes only" }),
        el("option", { value: "latest", selected: downloads.monitorMode === "latest", text: "Latest season" })
      )
    ) : null
  );
}

function buildDownloadsLookupContent() {
  const svc = downloads.arrService;
  const opts = downloads.optionsData[svc];
  const profiles = opts?.profiles || [];
  const folders = opts?.folders || [];
  if (downloads.loadingLookup) {
    return el("div", { className: "terminal-instrument" },
      el("p", { className: "muted-copy", role: "status", text: `Searching ${svc === "radarr" ? "Radarr" : "Sonarr"}…` }));
  }
  if (downloads.lookupMessage && !downloads.lookupItems.length) {
    return el("div", { className: `terminal-instrument ${downloads.lookupStatus === "unavailable" ? "panel-stale" : ""}` },
      el("p", { className: "muted-copy", role: "status", text: downloads.lookupMessage }));
  }
  if (!downloads.lookupItems.length) return null;
  return el("div", { className: "stack-list" },
    downloads.lookupItems.map(item => {
      const libTag = item.in_library
        ? statusTag("tag-online", "◆✓", item.monitored ? "IN LIBRARY · MONITORED" : "IN LIBRARY · UNMONITORED")
        : statusTag("tag-unknown", "◇", "NOT IN LIBRARY");
      return el("section", { className: "terminal-instrument download-lookup-card" },
        el("div", { className: "section-header" },
          el("h3", { className: "download-name", text: `${item.title}${item.year ? ` (${item.year})` : ""}` }),
          libTag
        ),
        svc === "sonarr" && item.seasons ? el("p", { className: "micro-label", text: `${item.seasons} SEASONS` }) : null,
        el("p", { className: "muted-copy clamp-2", text: item.overview || "No overview available." }),
        el("div", { className: "downloads-card-actions" },
          terminalButton(item.in_library ? "In Library" : "Add & Search", () => {
            const profEl = document.getElementById("downloads-profile-select");
            const foldEl = document.getElementById("downloads-folder-select");
            const profile = profiles.find(p => String(p.id) === profEl?.value) || profiles[0];
            const folder = folders.find(f => f.path === foldEl?.value) || folders[0];
            if (!profile || !folder) {
              downloads.feedback = `${svc} quality profiles or root folders are unavailable.`;
              updateDownloadsSlots();
              return;
            }
            downloads.pendingConfirm = { type: "add", service: svc, item, profile, folder, monitor: downloads.monitorMode };
            updateDownloadsConfirmSlot();
          }, {
            className: "terminal-control" + (item.in_library ? "" : " is-lit"),
            disabled: item.in_library || !profiles.length || !folders.length || state.offline || !!downloads.busyAction
          })
        )
      );
    })
  );
}

function updateDownloadsConfirmSlot() {
  const slot = document.getElementById("downloads-confirm-slot");
  if (!slot) return;
  const node = buildDownloadsConfirmContent();
  if (node) slot.replaceChildren(node);
  else slot.replaceChildren();
}

function updateDownloadsAddOptionsSlot() {
  const slot = document.getElementById("downloads-add-options-slot");
  if (slot) slot.replaceChildren(buildDownloadsAddOptionsContent());
}

function updateDownloadsLookupSlot() {
  const slot = document.getElementById("downloads-lookup-slot");
  if (slot) slot.replaceChildren(buildDownloadsLookupContent() || "");
}

function updateDownloadsSlots() {
  const sumSlot = document.getElementById("downloads-summary-slot");
  const fbSlot = document.getElementById("downloads-feedback-slot");
  const qSlot = document.getElementById("downloads-queue-slot");
  if (sumSlot) sumSlot.replaceChildren(buildDownloadsSummaryContent());
  if (fbSlot) {
    if (downloads.feedback) fbSlot.replaceChildren(el("p", { className: "terminal-feedback", role: "status", text: downloads.feedback }));
    else fbSlot.replaceChildren();
  }
  updateDownloadsConfirmSlot();
  if (qSlot && downloads.viewMode === "queue") qSlot.replaceChildren(buildDownloadsQueueContent());
}

function renderTerminalDownloads() {
  const searchInput = el("input", {
    id: "downloads-search-input",
    type: "search",
    className: "terminal-input",
    placeholder: downloads.arrService === "radarr" ? "Search movies…" : "Search TV series…",
    "aria-label": "Search movies or TV series",
    value: downloads.lookupQuery,
    onInput: (e) => { downloads.lookupQuery = e.target.value; }
  });
  const searchForm = el("form", {
    className: "terminal-instrument downloads-search-form",
    onSubmit: (e) => { e.preventDefault(); runDownloadsLookup(); }
  },
    el("div", { className: "downloads-mode-row" },
      terminalButton("Movies (Radarr)", () => {
        downloads.arrService = "radarr";
        downloads.lookupItems = [];
        downloads.lookupMessage = "";
        render();
      }, { className: "terminal-control" + (downloads.arrService === "radarr" ? " is-lit" : "") }),
      terminalButton("TV Shows (Sonarr)", () => {
        downloads.arrService = "sonarr";
        downloads.lookupItems = [];
        downloads.lookupMessage = "";
        render();
      }, { className: "terminal-control" + (downloads.arrService === "sonarr" ? " is-lit" : "") })
    ),
    el("div", { className: "downloads-search-row" },
      searchInput,
      el("button", { type: "submit", className: "terminal-control is-lit", disabled: downloads.loadingLookup || state.offline, text: downloads.loadingLookup ? "Searching…" : "Search" })
    )
  );

  return el("div", { className: "terminal-deck downloads-deck", "data-screen": "downloads-deck" },
    terminalTitle("DOWNLOADS", "MEDIA & TRANSFERS", terminalButton("Refresh", () => loadDownloadsAll(), { disabled: downloads.loadingQueue })),
    el("div", { id: "downloads-summary-slot" }, buildDownloadsSummaryContent()),
    el("div", { id: "downloads-feedback-slot" }, downloads.feedback ? el("p", { className: "terminal-feedback", role: "status", text: downloads.feedback }) : null),
    el("div", { id: "downloads-confirm-slot" }, buildDownloadsConfirmContent()),
    downloads.viewMode === "queue"
      ? el("div", { id: "downloads-queue-slot" }, buildDownloadsQueueContent())
      : el("div", { className: "stack-list" },
          searchForm,
          el("div", { id: "downloads-add-options-slot" }, buildDownloadsAddOptionsContent()),
          el("div", { id: "downloads-lookup-slot" }, buildDownloadsLookupContent())
        )
  );
}

function hzCtx() {
  return {
    el,
    state,
    terminal,
    loadHome,
    setMobileLight,
    buildHomeCameraCard,
    buildSentinelCard,
    renderMobileCameras,
    renderTerminalDownloads,
    renderRoomSettings,
    handleLogout,
    enterTerminal,
    render,
  };
}

function renderTerminalView() {
  if (state.terminalScreen === "lighting") return renderHorizonEnvironment(hzCtx());
  if (state.terminalScreen === "voice") return renderTerminalTextCommand();
  if (state.terminalScreen === "cameras") return renderMobileCameras();
  if (state.terminalScreen === "entertainment") return renderHorizonEntertainment(hzCtx());
  if (state.terminalScreen === "downloads") {
    hzState.entTab = "downloads";
    return renderHorizonEntertainment(hzCtx());
  }
  if (state.terminalScreen === "apps") return renderHorizonApps(hzCtx());
  if (state.terminalScreen === "clock") return renderHorizonClock(hzCtx());
  if (state.terminalScreen === "relay") return renderHorizonRelay(hzCtx());
  if (state.terminalScreen === "settings") return renderHorizonSettings(hzCtx());
  return renderHorizonHome(hzCtx());
}

/* ==================== NEXUS EXPERIENCE (SECONDARY, PRESERVED) ==================== */

function renderIncidentCard(item) {
  const meta = severityMeta(item);
  return el("button", {
    type: "button",
    className: `panel-card incident-card ${meta.cardCls}`,
    "aria-label": `${meta.label}: ${item.affected_component || item.component_id} — ${item.observed_failure || "View details"}`,
    onClick: async () => {
      state.selectedIncidentId = item.incident_id;
      state.selectedIncident = item;
      render();
      const detail = await apiGet(`/mobile-api/incidents/${encodeURIComponent(item.incident_id)}`).catch(() => null);
      if (detail?.ok && detail.data?.incident) {
        state.selectedIncident = detail.data.incident;
        render();
      }
    }
  },
    el("div", { className: "incident-top" },
      statusTag(meta.cls, meta.shape, meta.label),
      el("span", { className: "micro-label", text: `${item.affected_component || item.component_id} · ${(item.host || "UNKNOWN").toUpperCase()}` })
    ),
    el("p", { className: "body-copy clamp-2", text: item.observed_failure || item.category_label || "No summary provided." }),
    el("div", { className: "incident-meta" },
      el("span", { className: "tech-text", text: `Detected ${formatTime(item.first_detected_at)}` }),
      el("span", { className: "micro-label", text: `Attempts: ${(item.recovery_attempts || []).length}  >` })
    )
  );
}

function renderNexusHome() {
  const active = state.incidents;
  const sentinelIncidents = active.filter(isSentinel);
  const actionCount = active.filter((i) => i.state === "action_required").length;
  const activeCount = active.filter((i) => i.state === "active").length;
  const recoveringCount = active.filter((i) => i.state === "recovering").length;
  const coreOnline = !state.offline && state.health?.core === "online" && state.health?.data_state === "current";
  const allNominal = coreOnline && active.length === 0 && state.pushHealth?.status === "ok";

  const sentinelCard = el("section", {
    className: `panel-card ${sentinelIncidents.length ? "panel-critical" : !coreOnline ? "panel-stale" : ""}`,
    "aria-label": "SENTINEL Monitoring Status"
  },
    el("div", { className: "section-header" },
      el("h2", { className: "section-title", text: "SENTINEL MONITORING" }),
      sentinelIncidents.length
        ? statusTag("tag-critical", "◈!!", `${sentinelIncidents.length} ALERT`)
        : !coreOnline
          ? statusTag("tag-stale", "◇?", "UNVERIFIED")
          : statusTag("tag-online", "◆✓", "NO ACTIVE ALERTS")
    ),
    el("p", {
      className: "muted-copy",
      text: sentinelIncidents.length
        ? sentinelIncidents[0].observed_failure || "Active SENTINEL incident requires attention."
        : !coreOnline
          ? "CORE telemetry is offline or stale; SENTINEL status cannot be verified."
          : "No active SENTINEL incidents reported in current CORE telemetry."
    })
  );

  const postureCard = el("section", { className: "panel-card", "aria-label": "System Posture" },
    el("div", { className: "section-header" },
      el("h2", { className: "section-title", text: "SYSTEM POSTURE" }),
      allNominal
        ? statusTag("tag-online", "◆✓", "NOMINAL")
        : !coreOnline
          ? statusTag("tag-stale", "◇?", "UNVERIFIED")
          : statusTag("tag-action", "▲!", `${active.length} OPEN`)
    ),
    el("div", { className: "posture-grid" },
      el("button", { type: "button", className: "posture-tile", onClick: () => { state.nexusTab = "incidents"; state.filter = "action_required"; render(); } },
        el("span", { className: "micro-label", text: "ACTION REQ" }),
        el("span", { className: `posture-count ${actionCount ? "tag-action" : ""}`, text: actionCount })
      ),
      el("button", { type: "button", className: "posture-tile", onClick: () => { state.nexusTab = "incidents"; state.filter = "active"; render(); } },
        el("span", { className: "micro-label", text: "ACTIVE" }),
        el("span", { className: `posture-count ${activeCount ? "tag-active" : ""}`, text: activeCount })
      ),
      el("button", { type: "button", className: "posture-tile", onClick: () => { state.nexusTab = "incidents"; state.filter = "recovering"; render(); } },
        el("span", { className: "micro-label", text: "RECOVERING" }),
        el("span", { className: `posture-count ${recoveringCount ? "tag-recovering" : ""}`, text: recoveringCount })
      )
    )
  );

  const sorted = [...active].sort((a, b) => {
    const score = (x) => (isSentinel(x) ? 100 : 0) + (x.severity === "critical" ? 30 : 0) + (x.state === "action_required" ? 20 : 0);
    return score(b) - score(a);
  });

  const prioritySection = el("section", { className: "stack-list", "aria-label": "Priority Incidents" },
    el("div", { className: "section-header" },
      el("h2", { className: "section-title", text: "PRIORITY INCIDENTS" }),
      el("button", { type: "button", className: "filter-chip", onClick: () => { state.nexusTab = "incidents"; render(); }, text: "VIEW ALL" })
    ),
    sorted.length
      ? sorted.slice(0, 2).map(renderIncidentCard)
      : el("div", { className: "panel-card" },
          el("p", { className: "muted-copy", text: coreOnline ? "No active incidents." : "No cached active incidents." })
        )
  );

  const readinessStrip = el("section", { className: "panel-card", "aria-label": "Push and Dispatcher Readiness" },
    el("div", { className: "section-header" },
      el("h2", { className: "section-title", text: "ALERT PIPELINE" }),
      el("button", { type: "button", className: "filter-chip", onClick: () => { state.nexusTab = "alerts"; render(); }, text: "CONFIGURE" })
    ),
    el("div", { className: "kv-grid" },
      el("div", { className: "kv-cell" },
        el("span", { className: "micro-label", text: "IPHONE PUSH" }),
        el("span", { className: "kv-value", text: state.subscriptionStatus.toUpperCase() })
      ),
      el("div", { className: "kv-cell" },
        el("span", { className: "micro-label", text: "DISPATCHER" }),
        el("span", { className: "kv-value", text: (state.pushHealth?.status || "UNKNOWN").toUpperCase() })
      )
    )
  );

  return el("div", { className: "stack-list" }, sentinelCard, postureCard, prioritySection, readinessStrip);
}

function renderIncidents() {
  const filters = [
    ["all", `ALL (${state.incidents.length})`],
    ["sentinel", "SENTINEL"],
    ["action_required", "ACTION REQ"],
    ["recovering", "RECOVERING"]
  ];

  const strip = el("div", { className: "filter-strip", role: "group", "aria-label": "Incident filters" },
    filters.map(([key, label]) => el("button", {
      type: "button",
      className: "filter-chip",
      "aria-pressed": state.filter === key ? "true" : "false",
      text: label,
      onClick: () => { state.filter = key; render(); }
    }))
  );

  const filtered = state.incidents.filter((item) => {
    if (state.filter === "sentinel") return isSentinel(item);
    if (state.filter === "action_required") return item.state === "action_required";
    if (state.filter === "recovering") return item.state === "recovering";
    return true;
  });

  const sorted = [...filtered].sort((a, b) => {
    const score = (x) => (isSentinel(x) ? 100 : 0) + (x.state === "action_required" ? 40 : 0) + (x.severity === "critical" ? 20 : 0);
    return score(b) - score(a);
  });

  const resolvedDetails = el("details", { className: "panel-card terminal-details" },
    el("summary", {}, `RESOLVED HISTORY (${state.historyIncidents.length})`, el("span", { className: "micro-label", text: "TAP TO EXPAND" })),
    el("div", { className: "stack-list", style: "margin-top: 10px;" },
      state.historyIncidents.length
        ? state.historyIncidents.slice(0, 20).map(renderIncidentCard)
        : el("p", { className: "muted-copy", text: "No resolved incidents in the current snapshot." })
    )
  );

  return el("div", { className: "stack-list" },
    strip,
    sorted.length
      ? sorted.map(renderIncidentCard)
      : el("div", { className: "panel-card" }, el("p", { className: "muted-copy", text: "No matching active incidents." })),
    resolvedDetails
  );
}

function renderIncidentDetail() {
  const inc = state.selectedIncident;
  if (!inc) return renderIncidents();
  const meta = severityMeta(inc);

  const topbar = el("div", { className: "detail-topbar" },
    el("button", {
      type: "button",
      className: "btn",
      onClick: () => { state.selectedIncidentId = ""; state.selectedIncident = null; render(); },
      text: "< BACK"
    }),
    statusTag(meta.cls, meta.shape, meta.label)
  );

  const briefing = el("section", { className: `panel-card ${meta.cardCls} briefing-block` },
    el("div", { className: "section-header" },
      el("h1", { className: "section-title", text: `${inc.affected_component || inc.component_id} · ${(inc.host || "").toUpperCase()}` }),
      el("span", { className: "tech-text", text: inc.incident_id })
    ),
    el("div", { className: "briefing-row" },
      el("span", { className: "micro-label", text: "WHAT BROKE & AFFECTED FUNCTIONALITY" }),
      el("p", { className: "body-copy", text: inc.observed_failure || "No failure summary recorded." }),
      inc.affected_functionality ? el("p", { className: "muted-copy", text: `Affected: ${inc.affected_functionality}` }) : null
    ),
    el("div", { className: "briefing-row" },
      el("span", { className: "micro-label", text: "CAUSE ASSESSMENT" }),
      el("p", { className: "body-copy", text: inc.cause || "Cause unknown / under observation." })
    ),
    el("div", { className: "briefing-row action-box" },
      el("span", { className: "micro-label", text: "RECOMMENDED ACTION" }),
      el("p", { className: "body-copy", text: inc.recommended_action || "No manual action required." })
    )
  );

  const attempts = inc.recovery_attempts || [];
  const timeline = el("section", { className: "panel-card briefing-block" },
    el("h2", { className: "section-title", text: "RECOVERY & TIMESTAMPS" }),
    el("div", { className: "kv-grid" },
      el("div", { className: "kv-cell" },
        el("span", { className: "micro-label", text: "FIRST DETECTED" }),
        el("span", { className: "tech-text", text: formatTime(inc.first_detected_at) })
      ),
      el("div", { className: "kv-cell" },
        el("span", { className: "micro-label", text: "LAST OBSERVED" }),
        el("span", { className: "tech-text", text: formatTime(inc.last_observed_at) })
      )
    ),
    attempts.length
      ? attempts.map((a) => el("div", { className: "briefing-row" },
          el("span", { className: "micro-label", text: `${a.action || "recovery"} · ${(a.outcome || "unknown").toUpperCase()}` }),
          el("p", { className: "muted-copy", text: a.reason || a.remaining_failure || `Attempts: ${a.attempts ?? "—"}` })
        ))
      : el("p", { className: "muted-copy", text: "No automated recovery attempts recorded for this incident." }),
    el("details", { className: "terminal-details" },
      el("summary", {}, "TECHNICAL METADATA", el("span", { className: "micro-label", text: "SANITIZED" })),
      el("pre", { className: "evidence-box", text: JSON.stringify(inc, null, 2) })
    )
  );

  const actions = el("div", { className: "btn-row" },
    el("button", {
      type: "button",
      className: "btn btn-primary",
      text: "COPY REPORT",
      onClick: async () => {
        const md = buildSanitizedReportMarkdown(inc);
        await navigator.clipboard?.writeText(md).catch(() => {});
        state.pushNotice = "Sanitized report copied to clipboard.";
        render();
      }
    }),
    el("button", {
      type: "button",
      className: "btn",
      text: "DOWNLOAD .MD",
      onClick: () => {
        const blob = new Blob([buildSanitizedReportMarkdown(inc)], { type: "text/markdown;charset=utf-8" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `${inc.incident_id || "astra-incident"}.md`;
        a.click();
        URL.revokeObjectURL(url);
      }
    })
  );

  return el("div", { className: "stack-list" }, topbar, briefing, timeline, actions);
}

function renderStatus() {
  const h = state.health || {};
  const ph = state.pushHealth || {};
  const coreCard = el("section", { className: "panel-card" },
    el("div", { className: "section-header" },
      el("h2", { className: "section-title", text: "CORE & FILES NODES" }),
      el("button", { type: "button", className: "filter-chip", onClick: () => refreshTelemetry(), text: "REFRESH" })
    ),
    el("div", { className: "kv-grid" },
      el("div", { className: "kv-cell" },
        el("span", { className: "micro-label", text: "CORE REACHABILITY" }),
        el("span", { className: "kv-value", text: (state.offline ? "OFFLINE" : (h.core || "UNKNOWN")).toUpperCase() })
      ),
      el("div", { className: "kv-cell" },
        el("span", { className: "micro-label", text: "FEED STATE" }),
        el("span", { className: "kv-value", text: (state.offline ? "DISCONNECTED" : (h.data_state || "UNKNOWN")).toUpperCase() })
      ),
      el("div", { className: "kv-cell" },
        el("span", { className: "micro-label", text: "LAST SNAPSHOT" }),
        el("span", { className: "tech-text", text: formatTime(h.observed_at) })
      ),
      el("div", { className: "kv-cell" },
        el("span", { className: "micro-label", text: "FILES API" }),
        el("span", { className: "kv-value", text: state.offline ? "UNREACHABLE" : (h.status || "OK").toUpperCase() })
      )
    )
  );

  const dispatcherCard = el("section", { className: `panel-card ${ph.status === "stale" ? "panel-stale" : ""}` },
    el("div", { className: "section-header" },
      el("h2", { className: "section-title", text: "DISPATCHER & QUEUE HEALTH" }),
      statusTag(ph.status === "ok" ? "tag-online" : "tag-stale", ph.status === "ok" ? "◆✓" : "◇?", (ph.status || "UNKNOWN").toUpperCase())
    ),
    el("div", { className: "kv-grid" },
      el("div", { className: "kv-cell" },
        el("span", { className: "micro-label", text: "HEARTBEAT AGE" }),
        el("span", { className: "kv-value", text: ph.heartbeat_age_sec != null ? `${ph.heartbeat_age_sec}s` : "—" })
      ),
      el("div", { className: "kv-cell" },
        el("span", { className: "micro-label", text: "QUEUE DEPTH" }),
        el("span", { className: "kv-value", text: ph.queue_depth ?? "—" })
      ),
      el("div", { className: "kv-cell" },
        el("span", { className: "micro-label", text: "FAILURES (1H)" }),
        el("span", { className: "kv-value", text: ph.delivery_failures_1h ?? "—" })
      ),
      el("div", { className: "kv-cell" },
        el("span", { className: "micro-label", text: "ACTIVE / EXPIRED SUBS" }),
        el("span", { className: "kv-value", text: `${ph.active_subscriptions_count ?? "—"} / ${ph.expired_subscriptions_count ?? "—"}` })
      )
    )
  );

  return el("div", { className: "stack-list" }, coreCard, dispatcherCard);
}

function renderAlerts() {
  const isStandalone = window.matchMedia("(display-mode: standalone)").matches || window.navigator.standalone === true;
  const pushSupported = "serviceWorker" in navigator && "PushManager" in window;

  const regCard = el("section", { className: "panel-card panel-highlighted stack-list" },
    el("div", { className: "section-header" },
      el("h2", { className: "section-title", text: "IPHONE PUSH ALERTS" }),
      statusTag(
        state.subscriptionStatus === "active" ? "tag-online" : state.subscriptionStatus === "expired" ? "tag-action" : "tag-unknown",
        state.subscriptionStatus === "active" ? "◆✓" : "▲!",
        state.subscriptionStatus.toUpperCase()
      )
    ),
    !isStandalone && /iPhone|iPad|iPod/i.test(navigator.userAgent)
      ? el("p", { className: "muted-copy", text: "To enable iPhone notifications: tap Share -> Add to Home Screen in Safari, then open ASTRA from your Home Screen." })
      : null,
    !pushSupported
      ? el("p", { className: "muted-copy", text: "PushManager is not available in this browser context." })
      : null,
    state.pushNotice ? el("p", { className: "body-copy", role: "status", text: state.pushNotice }) : null,
    el("div", { className: "stack-list" },
      state.subscriptionStatus !== "active"
        ? el("button", {
            type: "button",
            className: "btn btn-primary btn-block",
            disabled: state.pushBusy || state.offline,
            onClick: enablePushNotifications,
            text: state.subscriptionStatus === "expired" ? "RE-SUBSCRIBE DEVICE" : "ENABLE PUSH ALERTS"
          })
        : el("div", { className: "btn-row" },
            el("button", {
              type: "button",
              className: "btn btn-primary",
              disabled: state.pushBusy || state.offline,
              onClick: sendTestNotification,
              text: "TEST PUSH"
            }),
            el("button", {
              type: "button",
              className: "btn btn-danger",
              disabled: state.pushBusy || state.offline,
              onClick: disablePushNotifications,
              text: "DISABLE"
            })
          )
    )
  );

  const historyCard = el("section", { className: "panel-card stack-list" },
    el("div", { className: "section-header" },
      el("h2", { className: "section-title", text: "NOTIFICATION HISTORY" }),
      el("span", { className: "micro-label", text: `${state.notifications.length} TRACKED` })
    ),
    state.notifications.length
      ? state.notifications.map((n) => {
          const acceptedText = n.accepted ? `Accepted ${formatTime(n.accepted)}` : `Status: ${n.status || "queued"}`;
          const confirmedText = n.acknowledged ? `Confirmed ${formatTime(n.acknowledged)}` : "Not yet confirmed by user";
          return el("div", { className: "briefing-row" },
            el("div", { className: "incident-top" },
              el("span", { className: "micro-label", text: `${(n.kind || "alert").toUpperCase()} · ${n.id}` }),
              statusTag(
                n.status === "confirmed_by_user" ? "tag-online" : n.status === "accepted_by_push_service" ? "tag-recovering" : "tag-stale",
                n.status === "confirmed_by_user" ? "◆✓" : "◇",
                (n.status || "queued").replaceAll("_", " ")
              )
            ),
            el("p", { className: "tech-text", text: `${acceptedText} | ${confirmedText}` }),
            n.status === "accepted_by_push_service" && !n.acknowledged
              ? el("button", {
                  type: "button",
                  className: "btn",
                  style: "margin-top: 8px;",
                  onClick: async () => { await acknowledgeDelivery(n.subscription_id || state.subscriptionId, n.id); render(); },
                  text: "CONFIRM RECEIPT"
                })
              : null
          );
        })
      : el("p", { className: "muted-copy", text: "No push notifications recorded on this device yet." })
  );

  const sessionCard = el("section", { className: "panel-card" },
    el("button", { type: "button", className: "btn btn-block", onClick: handleLogout, text: "SIGN OUT" })
  );

  return el("div", { className: "stack-list" }, regCard, historyCard, sessionCard);
}

/* ==================== SHARED NAVIGATION & RENDER ==================== */

function renderNav() {
  const nav = document.getElementById("bottom-nav");
  nav.hidden = !state.authenticated;
  if (!state.authenticated) return;

  if (state.mode === "nexus") {
    nav.className = "bottom-nav";
    const openCount = state.incidents.length;
    const items = [
      ["home", "◈", "OVERVIEW", 0],
      ["incidents", "▲", "INCIDENTS", openCount],
      ["status", "◎", "STATUS", 0],
      ["alerts", "◉", "ALERTS", 0]
    ];
    nav.replaceChildren(...items.map(([key, icon, label, badge]) => el("button", {
      type: "button",
      className: "nav-tab",
      "aria-current": state.nexusTab === key ? "page" : null,
      onClick: () => {
        state.nexusTab = key;
        state.selectedIncidentId = "";
        state.selectedIncident = null;
        render();
        document.getElementById("main-view")?.focus();
      }
    },
      el("span", { className: "nav-icon", "aria-hidden": "true", text: icon }),
      el("span", { className: "nav-label", text: label }),
      badge ? el("span", { className: "nav-badge", text: badge > 99 ? "99+" : String(badge) }) : null
    )));
    return;
  }

  nav.className = "bottom-nav nav-5";
  const terminalItems = [
    ["command", "⌂", "HOME", ["command"]],
    ["lighting", "✦", "ENVIRON", ["lighting", "cameras"]],
    ["voice", "◉", "ASTRA", ["voice"]],
    ["entertainment", "▶", "MEDIA", ["entertainment", "downloads"]],
    ["apps", "⊞", "APPS", ["apps", "clock", "relay", "settings"]]
  ];
  nav.replaceChildren(...terminalItems.map(([key, icon, label, matchList]) => {
    const active = matchList.includes(state.terminalScreen);
    return el("button", {
      type: "button",
      className: "nav-tab",
      "aria-current": active ? "page" : null,
      onClick: () => {
        if (key === "entertainment" && hzState.entTab === "downloads") enterTerminal("downloads");
        else enterTerminal(key);
      }
    },
      el("span", { className: "nav-pill-inner" },
        el("span", { className: "nav-icon", "aria-hidden": "true", text: icon }),
        el("span", { className: "nav-label", text: label })
      )
    );
  }));
}

function render() {
  if (!cameraSelected() && camera.player) stopMobileCamera();
  if (!state.authenticated && screenLock) syncRoomWakeLock();
  renderHeaderAndBanners();
  renderNav();
  const main = document.getElementById("main-view");
  if (!state.authenticated) {
    main.replaceChildren(renderLogin());
    return;
  }
  if (state.mode === "nexus") {
    if (state.selectedIncidentId) main.replaceChildren(renderIncidentDetail());
    else if (state.nexusTab === "incidents") main.replaceChildren(renderIncidents());
    else if (state.nexusTab === "status") main.replaceChildren(renderStatus());
    else if (state.nexusTab === "alerts") main.replaceChildren(renderAlerts());
    else main.replaceChildren(renderNexusHome());
    return;
  }
  if (state.terminalScreen === "voice" && document.activeElement?.id === "terminal-command-text") return;
  if (state.terminalScreen === "downloads" && main.firstElementChild?.classList?.contains("downloads-deck")) {
    updateDownloadsSlots();
    return;
  }
  if (state.terminalScreen === "command" && main.firstElementChild?.classList?.contains("home-deck")) {
    const camBody = document.getElementById("home-camera-body");
    if (camera.player && camBody && camBody.contains(camera.player)) {
      updateHomeNonCameraSlots();
      return;
    }
  }
  if (cameraSelected() && state.terminalScreen === "cameras" && camera.player && main.firstChild === camera.player) return;
  main.replaceChildren(renderTerminalView());
}

function startPolling() {
  stopPolling();
  state.pollTimer = setInterval(() => {
    if (state.authenticated && document.visibilityState === "visible") {
      refreshTelemetry();
      if (state.mode === "terminal" && ["command", "lighting"].includes(state.terminalScreen)) loadHome();
    }
  }, 20000);
  downloads.pollTimer = setInterval(() => {
    if (downloadsActive() && document.visibilityState === "visible" && downloads.viewMode === "queue") {
      loadDownloadsStatus({ silent: true });
    }
  }, 5000);
}

function stopPolling() {
  if (state.pollTimer) {
    clearInterval(state.pollTimer);
    state.pollTimer = null;
  }
  if (downloads.pollTimer) {
    clearInterval(downloads.pollTimer);
    downloads.pollTimer = null;
  }
}

async function registerServiceWorker() {
  if (!("serviceWorker" in navigator)) return;
  try {
    const reg = await navigator.serviceWorker.register("/sw.js", { scope: "/", updateViaCache: "none" });
    state.swReg = reg;
    reg.update().catch(() => {});
    navigator.serviceWorker.addEventListener("message", async (event) => {
      const msg = event.data || {};
      if (msg.type === "ASTRA_NOTIFICATION_CLICK" && msg.delivery_id && msg.subscription_id) {
        savePendingAck({ delivery_id: msg.delivery_id, subscription_id: msg.subscription_id });
        state.mode = "nexus";
        state.nexusTab = "alerts";
        if (state.authenticated) {
          await acknowledgeDelivery(msg.subscription_id, msg.delivery_id);
          await refreshTelemetry();
        } else {
          render();
        }
      } else if (msg.type === "ASTRA_SUBSCRIPTION_CHANGED") {
        state.subscriptionStatus = "expired";
        render();
      }
    });
  } catch (_) {}
}

function captureLaunchParams() {
  const params = new URLSearchParams(window.location.search);
  const deliveryId = params.get("delivery_id");
  const subId = params.get("subscription_id");
  if (deliveryId && subId) {
    savePendingAck({ delivery_id: deliveryId, subscription_id: subId });
    state.mode = "nexus";
    state.nexusTab = "alerts";
    window.history.replaceState({}, "", "/");
  }
}

window.addEventListener("online", () => {
  state.offline = false;
  refreshTelemetry();
  if (cameraSelected() && camera.player) retryMobileCamera();
  if (state.authenticated && sentinel.armed && sentinel.entity && sentinel.status !== "unavailable") {
    pollSentinelLoop();
  }
});
window.addEventListener("offline", () => { state.offline = true; render(); });
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible") {
    state.swReg?.update().catch(() => {});
    if (state.authenticated) refreshTelemetry();
  }
});

(async function init() {
  applyHzTheme();
  startHorizonClockEngine();
  captureLaunchParams();
  await registerServiceWorker();
  const ok = await checkSession();
  if (ok) {
    if (!state.pendingAck) {
      state.mode = "terminal";
      state.terminalScreen = "command";
    }
    await Promise.all([refreshTelemetry(), loadHome(), loadCameraInventory()]);
    syncRoomWakeLock();
    startPolling();
  } else {
    render();
  }
})();
