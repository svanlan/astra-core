(function () {
  "use strict";

  const SVG_NS = "http://www.w3.org/2000/svg";

  const NAV_GROUPS = [
    {
      group: "COMMAND CENTER",
      items: [
        { id: "command-center", label: "Live Operations", icon: "overview" },
        { id: "ioc-hub", label: "Intelligent Ops", icon: "activity" },
        { id: "overview", label: "System Topology", icon: "activity" },
      ],
    },
    {
      group: "HOME ASSISTANT",
      items: [
        { id: "home-command", label: "Home Command", icon: "home" },
        { id: "ha-entities", label: "All Entities", icon: "sliders" },
      ],
    },
    {
      group: "MEDIA & TRANSFERS",
      items: [
        { id: "plex-monitor", label: "Plex & Analytics", icon: "cpu" },
        { id: "media-hub", label: "Media & Transfers", icon: "plug" },
      ],
    },
    {
      group: "SECURITY & SENTINEL",
      items: [
        { id: "security-sentinel", label: "Security & SENTINEL", icon: "shield" },
      ],
    },
    {
      group: "ASTRA MANAGEMENT",
      items: [
        { id: "astra-hub", label: "ASTRA Workspace", icon: "chat" },
        { id: "junior-hub", label: "ASTRA-KIDS (JUNIOR)", icon: "tablet", admin: true },
        { id: "forge", label: "FORGE · Kids Library", icon: "star", admin: true },
        { id: "junior-challenges", label: "KIDS Challenges", icon: "star", admin: true },
        { id: "knowledge-center", label: "Knowledge Center", icon: "book", admin: true },
      ],
    },
    {
      group: "INFRASTRUCTURE & NET",
      items: [
        { id: "infrastructure", label: "Hosts & DNS", icon: "server" },
        { id: "infra-ops", label: "Host, Docker & Net", icon: "cpu" },
        { id: "service-registry", label: "Capability Registry", icon: "book" },
      ],
    },
    {
      group: "OPERATIONS & LOGS",
      items: [
        { id: "ops-automation", label: "Ops Automation & Config", icon: "sliders" },
        { id: "logs", label: "Unified Logs", icon: "terminal" },
        { id: "incidents", label: "Incident Center", icon: "alert", admin: true },
        { id: "recovery", label: "Recovery Library", icon: "shield", admin: true },
        { id: "backup", label: "Backup & Recovery", icon: "archive", admin: true },
        { id: "reliability", label: "NEXUS Reliability", icon: "shield" },
        { id: "terminal", label: "Remote Terminal", icon: "terminal" },
      ],
    },
    {
      group: "ADMINISTRATION",
      items: [
        { id: "integrations", label: "System Integrations", icon: "plug" },
        { id: "vault", label: "Credential Vault", icon: "key", admin: true },
        { id: "activity", label: "Audit Log", icon: "activity" },
        { id: "updates-center", label: "Updates & Maintenance", icon: "archive" },
        { id: "settings", label: "Settings", icon: "cog" },
      ],
    },
  ];

  const LEGACY_ROUTES = {
    "astra-direct": "astra-hub",
    "devices": "astra-hub",
    "intelligence": "astra-hub",
    "personality": "astra-hub",
    "knowledge": "knowledge-center",
  };

  const ICONS = {
    overview: "M3 12l2-2m0 0l7-7 7 7M5 10v10a1 1 0 001 1h3m10-11l2 2m-2-2v10a1 1 0 01-1 1h-3m-6 0a1 1 0 001-1v-4a1 1 0 011-1h2a1 1 0 011 1v4a1 1 0 001 1m-6 0h6",
    home: "M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072 0l-.548.547A3.374 3.374 0 0014 18.469V19a2 2 0 11-4 0v-.531c0-.895-.356-1.754-.988-2.386l-.548-.547z",
    chat: "M8 10h.01M12 10h.01M16 10h.01M9 16H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-5l-5 5v-5z",
    server: "M4 5h16a1 1 0 011 1v4a1 1 0 01-1 1H4a1 1 0 01-1-1V6a1 1 0 011-1zm0 8h16a1 1 0 011 1v4a1 1 0 01-1 1H4a1 1 0 01-1-1v-4a1 1 0 011-1zm3-5h.01M7 16h.01",
    cpu: "M9 3v2m6-2v2M9 19v2m6-2v2M5 9H3m2 6H3m18-6h-2m2 6h-2M7 19h10a2 2 0 002-2V7a2 2 0 00-2-2H7a2 2 0 00-2 2v10a2 2 0 002 2zM9 9h6v6H9V9z",
    tablet: "M7 2h10a2 2 0 012 2v16a2 2 0 01-2 2H7a2 2 0 01-2-2V4a2 2 0 012-2zm5 16h.01",
    sliders: "M12 6V4m0 2a2 2 0 100 4m0-4a2 2 0 110 4m-6 8a2 2 0 100-4m0 4a2 2 0 110-4m0 4v2m0-6V4m6 6v10m6-2a2 2 0 100-4m0 4a2 2 0 110-4m0 4v2m0-6V4",
    book: "M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253",
    key: "M15 7a2 2 0 012 2m4 0a6 6 0 01-7.743 5.743L11 17H9v2H7v2H4a1 1 0 01-1-1v-2.586a1 1 0 01.293-.707l5.964-5.964A6 6 0 1121 9z",
    plug: "M13 10V3L4 14h7v7l9-11h-7z",
    alert: "M12 9v4m0 4h.01M10.29 3.86L1.82 18a2 2 0 001.71 3h16.94a2 2 0 001.71-3L13.71 3.86a2 2 0 00-3.42 0z",
    shield: "M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z",
    archive: "M5 8h14M5 8a2 2 0 110-4h14a2 2 0 110 4M5 8v10a2 2 0 002 2h10a2 2 0 002-2V8m-9 4h4",
    terminal: "M8 9l3 3-3 3m5 0h3M5 20h14a2 2 0 002-2V6a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z",
    activity: "M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z",
    cog: "M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z M15 12a3 3 0 11-6 0 3 3 0 016 0z",
  };

  const urlView = new URLSearchParams(window.location.search).get("view");
  const state = {
    view: urlView || localStorage.getItem("nexus_view") || "command-center",
    overviewTab: "topology",
    trendRange: "1h",
    infraHost: "core",
    integrationTab: "home",
    status: null,
    aegis: null,
    recovery: null,
    session: { unlocked: false, remaining: 0, expiresAtMs: 0, warned5m: false, warned1m: false },
    prefs: {
      reducedMotion: localStorage.getItem("nexus_motion") === "off",
      compactSidebar: localStorage.getItem("nexus_compact") === "1",
      pollMs: Number(localStorage.getItem("nexus_poll_ms") || 5000),
    },
    views: {},
    dirtyRender: true,
    lastRenderKey: "",
    terminalMounted: false,
    drawerOpen: false,
    pendingRender: false,
    sync: {
      inFlight: false,
      failures: 0,
      degraded: false,
      lastError: "",
      lastOkAt: 0,
      retryAtMs: 0,
      timerId: null,
    },
  };

  function appendChildren(node, children) {
    if (children === undefined || children === null || children === false) return;
    const list = Array.isArray(children) ? children : [children];
    for (const child of list) {
      if (child === null || child === undefined || child === false) continue;
      if (Array.isArray(child)) {
        appendChildren(node, child);
      } else if (typeof child === "string" || typeof child === "number") {
        node.appendChild(document.createTextNode(String(child)));
      } else {
        node.appendChild(child);
      }
    }
  }

  function el(tag, attrs, children) {
    const node = document.createElement(tag);
    if (attrs) {
      for (const [k, v] of Object.entries(attrs)) {
        if (v === null || v === undefined || v === false) continue;
        if (k === "class") node.className = v;
        else if (k === "text") node.textContent = String(v);
        else if (k === "onClick") node.addEventListener("click", v);
        else if (k.startsWith("on") && typeof v === "function") node.addEventListener(k.slice(2).toLowerCase(), v);
        else if (k === "value") node.value = v;
        else if (k === "checked") node.checked = Boolean(v);
        else if (k === "style") {
          for (const decl of String(v).split(";")) {
            const idx = decl.indexOf(":");
            if (idx <= 0) continue;
            const prop = decl.slice(0, idx).trim();
            const rawVal = decl.slice(idx + 1).trim();
            if (!prop || !rawVal) continue;
            const important = rawVal.endsWith("!important");
            const val = important ? rawVal.slice(0, -10).trim() : rawVal;
            node.style.setProperty(prop, val, important ? "important" : "");
          }
        }
        else node.setAttribute(k, v === true ? "" : String(v));
      }
    }
    appendChildren(node, children);
    return node;
  }

  function svgEl(tag, attrs, children) {
    const node = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      for (const [k, v] of Object.entries(attrs)) {
        if (v !== null && v !== undefined) node.setAttribute(k, String(v));
      }
    }
    appendChildren(node, children);
    return node;
  }

  function iconSvg(name, size) {
    const path = ICONS[name] || ICONS.overview;
    return svgEl(
      "svg",
      { viewBox: "0 0 24 24", width: size || 18, height: size || 18, fill: "none", stroke: "currentColor", "stroke-width": "1.9", "stroke-linecap": "round", "stroke-linejoin": "round", class: "nav-icon", "aria-hidden": "true" },
      svgEl("path", { d: path })
    );
  }

  function toast(msg, isError) {
    const box = document.getElementById("toast");
    if (!box) return;
    box.textContent = msg;
    box.className = isError ? "status-msg error" : "status-msg";
  }

  const _feReportSent = new Map();
  function _sendFrontendReport(payload) {
    try {
      if (!payload || !payload.surface_id) return;
      const key = `${payload.surface_id}:${payload.widget_id || "view"}:${payload.kind || "widget_health"}:${payload.status || "ok"}`;
      const now = Date.now();
      const prev = _feReportSent.get(key) || 0;
      if (now - prev < 15000) return;
      _feReportSent.set(key, now);
      fetch("/nexus-api/reliability/frontend-report", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
        credentials: "same-origin",
      }).catch(() => {});
    } catch (_) {}
  }

  function reportWidgetHealth(surfaceId, widgetId, info) {
    const d = info || {};
    _sendFrontendReport({
      surface_id: surfaceId || state.view || "unknown",
      widget_id: widgetId || "widget",
      kind: d.kind || "widget_health",
      ok: d.ok !== false,
      status: d.status || (d.ok === false ? "error" : "ok"),
      message: String(d.message || "").slice(0, 500),
      endpoint: String(d.endpoint || "").slice(0, 200),
      last_good_at: d.last_good_at || null,
    });
  }

  async function api(path, opts) {
    const o = opts || {};
    const headers = new Headers(o.headers || {});
    if (o.body !== undefined && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }
    const isRelReport = typeof path === "string" && path.startsWith("/nexus-api/reliability/frontend-report");
    const timeoutMs = Number(o.timeoutMs || 10000);
    const controller = typeof AbortController !== "undefined" ? new AbortController() : null;
    const timeoutId = (controller && timeoutMs > 0) ? setTimeout(() => controller.abort(), timeoutMs) : null;
    let res;
    try {
      res = await fetch(path, {
        method: o.method || "GET",
        headers,
        body: o.body !== undefined ? JSON.stringify(o.body) : undefined,
        credentials: "same-origin",
        signal: controller ? controller.signal : undefined,
      });
    } catch (netErr) {
      if (timeoutId) clearTimeout(timeoutId);
      const isAbort = netErr && netErr.name === "AbortError";
      const errObj = isAbort ? new Error("Request timed out") : netErr;
      if (!isRelReport) {
        _sendFrontendReport({
          surface_id: state.view || "unknown",
          widget_id: "api",
          kind: "api_error",
          ok: false,
          status: isAbort ? "timeout" : "network_error",
          message: errObj && errObj.message ? errObj.message : "Network error",
          endpoint: String(path || "").slice(0, 200),
        });
      }
      throw errObj;
    }
    if (timeoutId) clearTimeout(timeoutId);
    if (o.raw) {
      if (!res.ok) {
        let errText = "Request failed (" + res.status + ")";
        try { const j = await res.json(); errText = (j.error && j.error.message) || errText; } catch (_) {}
        const err = new Error(errText);
        err.status = res.status;
        if (!isRelReport && res.status >= 500) {
          _sendFrontendReport({ surface_id: state.view || "unknown", widget_id: "api", kind: "api_error", ok: false, status: "http_" + res.status, message: errText, endpoint: String(path || "").slice(0, 200) });
        }
        throw err;
      }
      return res;
    }
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const err = new Error((data.error && data.error.message) || "HTTP " + res.status);
      err.status = res.status;
      err.code = data.error && data.error.code;
      if (res.status === 401) {
        setSessionState({ unlocked: false, remaining: 0 });
      } else if (!isRelReport && res.status >= 500) {
        _sendFrontendReport({ surface_id: state.view || "unknown", widget_id: "api", kind: "api_error", ok: false, status: "http_" + res.status, message: err.message, endpoint: String(path || "").slice(0, 200) });
      }
      throw err;
    }
    return data;
  }

  function fmtBytes(bytes) {
    if (typeof bytes !== "number" || !isFinite(bytes)) return "—";
    const units = ["B", "KB", "MB", "GB", "TB"];
    let v = bytes;
    let i = 0;
    while (v >= 1024 && i < units.length - 1) { v /= 1024; i++; }
    return (v >= 100 || i === 0 ? v.toFixed(0) : v.toFixed(1)) + " " + units[i];
  }

  function fmtDuration(sec) {
    if (typeof sec !== "number" || !isFinite(sec)) return "—";
    const d = Math.floor(sec / 86400);
    const h = Math.floor((sec % 86400) / 3600);
    const m = Math.floor((sec % 3600) / 60);
    if (d > 0) return d + "d " + h + "h";
    if (h > 0) return h + "h " + m + "m";
    return m + "m " + Math.floor(sec % 60) + "s";
  }

  function fmtRelative(iso) {
    if (!iso) return "—";
    const ts = typeof iso === "number" ? iso * 1000 : Date.parse(iso);
    if (!isFinite(ts)) return String(iso);
    const diff = Math.max(0, Math.floor((Date.now() - ts) / 1000));
    if (diff < 60) return diff + "s ago";
    if (diff < 3600) return Math.floor(diff / 60) + "m ago";
    if (diff < 86400) return Math.floor(diff / 3600) + "h ago";
    return Math.floor(diff / 86400) + "d ago";
  }

  function statusPill(text, kind) {
    return el("span", { class: "pill " + (kind || "info"), text });
  }

  function severityKind(sev) {
    if (!sev) return "info";
    const s = String(sev).toLowerCase();
    if (s === "operational" || s === "ok" || s === "online" || s === "info" || s === "healthy") return "ok";
    if (s === "degraded" || s === "warning" || s === "warn" || s === "stale") return "warn";
    if (s === "offline" || s === "critical" || s === "emergency" || s === "error") return "crit";
    return "info";
  }

  function computeAlerts() {
    const alerts = [];
    const st = state.status;
    if (!st) return alerts;
    if (st.health !== "operational") {
      alerts.push({ id: "core-health", severity: "crit", title: "Core status is " + st.health, source: "ASTRA-CORE", view: "recovery" });
    }
    if (st.intelligence && st.intelligence.primary_available === false) {
      alerts.push({ id: "astra2-offline", severity: "warn", title: "ASTRA-2 primary inference unreachable; fallback active", source: "Intelligence", view: "intelligence" });
    }
    for (const t of st.terminals || []) {
      if (!t.online) {
        alerts.push({ id: "term-" + t.name, severity: "warn", title: t.name + " heartbeat stale (" + fmtRelative(t.seen) + ")", source: "Device Fleet", view: "devices" });
      }
    }
    for (const svc of st.infrastructure || []) {
      if (svc.status === "offline" || svc.status === "degraded") {
        alerts.push({ id: "svc-" + svc.id, severity: svc.status === "offline" ? "crit" : "warn", title: svc.name + " is " + svc.status, source: "Infrastructure", view: "infrastructure" });
      }
    }
    if (state.recovery && Array.isArray(state.recovery.hosts)) {
      for (const h of state.recovery.hosts) {
        for (const inc of h.incidents || []) {
          if (!inc.closed) {
            alerts.push({ id: "inc-" + inc.id, severity: "crit", title: h.host + ": " + inc.service + " incident open", source: "Recovery", view: "recovery" });
          }
        }
      }
    }
    return alerts;
  }

  function renderSidebar() {
    const nav = document.getElementById("sidebar-nav");
    if (!nav) return;
    nav.textContent = "";
    const alerts = computeAlerts();
    const infraIssues = (state.status && state.status.infrastructure || []).filter((s) => s.status === "offline" || s.status === "degraded").length;
    const offlineTerms = (state.status && state.status.terminals || []).filter((t) => !t.online).length;
    const incSummary = state.status && state.status.incident_summary;
    const openIncidents = incSummary ? Number(incSummary.open || 0) : 0;
    const critIncidents = incSummary && incSummary.open_by_severity ? Number(incSummary.open_by_severity.critical || 0) : 0;

    for (const grp of NAV_GROUPS) {
      const groupEl = el("div", { class: "nav-group" }, [
        el("div", { class: "nav-group-label", text: grp.group }),
      ]);
      for (const item of grp.items) {
        let badge = null;
        if (item.id === "overview" && alerts.length) {
          badge = el("span", { class: "nav-badge" + (alerts.some((a) => a.severity === "crit") ? " critical" : ""), text: alerts.length });
        } else if (item.id === "incidents") {
          if (!state.status) {
            badge = el("span", { class: "nav-badge critical", text: "!", title: "Core API disconnected" });
          } else if (openIncidents > 0) {
            badge = el("span", { class: "nav-badge" + (critIncidents > 0 ? " critical" : ""), text: openIncidents, title: `${openIncidents} open incidents` });
          }
        } else if (item.id === "infrastructure" && infraIssues) {
          badge = el("span", { class: "nav-badge critical", text: infraIssues });
        } else if (item.id === "devices" && offlineTerms) {
          badge = el("span", { class: "nav-badge", text: offlineTerms });
        } else if (item.admin && !state.session.unlocked) {
          badge = el("span", { class: "mono-muted", text: "🔒", title: "Requires admin unlock" });
        }
        const btn = el(
          "button",
          {
            type: "button",
            class: "nav-item",
            "aria-current": state.view === item.id ? "page" : null,
            title: item.label,
            onClick: () => {
              navigate(item.id);
              document.getElementById("sidebar").classList.remove("mobile-open");
            },
          },
          [iconSvg(item.icon), el("span", { class: "nav-label", text: item.label }), badge]
        );
        groupEl.appendChild(btn);
      }
      nav.appendChild(groupEl);
    }

    const alertsBadge = document.getElementById("alerts-badge");
    if (alertsBadge) {
      alertsBadge.hidden = alerts.length === 0;
      alertsBadge.textContent = String(alerts.length);
      alertsBadge.className = "nav-badge" + (alerts.some((a) => a.severity === "crit") ? " critical" : "");
    }
  }

  function updateTopbar() {
    let groupName = "COMMAND";
    let label = "Overview";
    for (const g of NAV_GROUPS) {
      const found = g.items.find((i) => i.id === state.view);
      if (found) { groupName = g.group; label = found.label; break; }
    }
    document.getElementById("topbar-group").textContent = groupName;
    document.getElementById("topbar-title").textContent = label;

    const pill = document.getElementById("core-status-pill");
    const txt = document.getElementById("core-status-text");
    if (state.sync.degraded) {
      const waitSec = state.sync.retryAtMs > Date.now() ? Math.max(1, Math.ceil((state.sync.retryAtMs - Date.now()) / 1000)) : 0;
      pill.className = "status-pill degraded";
      txt.textContent = state.sync.inFlight ? "Resyncing…" : (waitSec > 0 ? `Reconnecting (${waitSec}s)…` : "Reconnecting…");
      const lr = document.getElementById("last-refresh");
      if (lr) lr.textContent = state.sync.inFlight ? "Resyncing…" : (waitSec > 0 ? `Retry in ${waitSec}s (click to sync)` : "Retrying…");
    } else if (state.status) {
      const h = state.status.health || "operational";
      pill.className = "status-pill " + h;
      txt.textContent = h === "operational" ? "Operational" : "Degraded";
      const ver = document.getElementById("sidebar-version");
      if (ver) ver.querySelector(".version-label").textContent = "Core v" + (state.status.version || "0.8.5");
    } else {
      pill.className = "status-pill offline";
      txt.textContent = "Connecting…";
    }
    updateSessionUI();
  }

  function setSessionState(s) {
    const unlocked = Boolean(s && s.unlocked);
    const rem = unlocked ? Math.max(0, Number(s.remaining || 0)) : 0;
    const prevWarn5 = Boolean(state.session && state.session.warned5m);
    const prevWarn1 = Boolean(state.session && state.session.warned1m);
    state.session = {
      unlocked,
      remaining: rem,
      expiresAtMs: unlocked ? (Date.now() + rem * 1000) : 0,
      warned5m: unlocked && rem <= 300 ? prevWarn5 : false,
      warned1m: unlocked && rem <= 60 ? prevWarn1 : false,
    };
    updateSessionUI();
  }

  function fmtCountdown(totalSec) {
    const s = Math.max(0, Math.floor(totalSec || 0));
    const m = Math.floor(s / 60);
    const r = s % 60;
    return String(m).padStart(2, "0") + ":" + String(r).padStart(2, "0");
  }

  function updateSessionUI() {
    const btn = document.getElementById("session-btn");
    const lbl = document.getElementById("session-btn-label");
    const extBtn = document.getElementById("session-extend-btn");
    if (!btn || !lbl) return;
    if (state.session.unlocked) {
      const rem = state.session.expiresAtMs
        ? Math.max(0, Math.ceil((state.session.expiresAtMs - Date.now()) / 1000))
        : Math.max(0, Math.round(state.session.remaining || 0));
      state.session.remaining = rem;
      if (rem <= 0) {
        state.session = { unlocked: false, remaining: 0, expiresAtMs: 0, warned5m: false, warned1m: false };
        btn.className = "topbar-btn";
        lbl.textContent = "Locked";
        if (extBtn) extBtn.hidden = true;
        toast("Admin session expired and locked. Unlock to save changes (unsaved edits remain on screen).", true);
        renderSidebar();
        return;
      }
      let cls = "topbar-btn unlocked";
      if (rem <= 60) {
        cls += " critical";
        if (!state.session.warned1m) {
          state.session.warned1m = true;
          toast("Admin session locks in 1 minute! Click +60m in the top bar to extend without losing edits.", true);
        }
      } else if (rem <= 300) {
        cls += " warn";
        if (!state.session.warned5m) {
          state.session.warned5m = true;
          toast("Admin session locks in 5 minutes — click +60m in the top bar to extend.", true);
        }
      }
      btn.className = cls;
      btn.title = "Click to lock admin session now (" + fmtCountdown(rem) + " remaining)";
      lbl.textContent = "Unlocked · " + fmtCountdown(rem);
      if (extBtn) extBtn.hidden = false;
    } else {
      btn.className = "topbar-btn";
      btn.title = "Click to unlock administration for 60 minutes";
      lbl.textContent = "Locked";
      if (extBtn) extBtn.hidden = true;
    }
  }

  function sparklineSvg(values, color) {
    const pts = (values || []).filter((v) => typeof v === "number" && isFinite(v));
    if (pts.length < 2) {
      return svgEl("svg", { viewBox: "0 0 88 32", class: "kpi-spark", "aria-hidden": "true" }, [
        svgEl("line", { x1: 2, y1: 20, x2: 86, y2: 20, stroke: color, "stroke-width": 1.6, "stroke-dasharray": "3 3", opacity: 0.45 }),
      ]);
    }
    const min = Math.min(...pts);
    const max = Math.max(...pts);
    const span = max - min || 1;
    const coords = pts.map((v, i) => {
      const x = 2 + (i / (pts.length - 1)) * 84;
      const y = 28 - ((v - min) / span) * 22;
      return [x.toFixed(1), y.toFixed(1)];
    });
    const d = coords.map((p, i) => (i === 0 ? "M" : "L") + p[0] + " " + p[1]).join(" ");
    const area = d + " L86 31 L2 31 Z";
    return svgEl("svg", { viewBox: "0 0 88 32", class: "kpi-spark", "aria-hidden": "true" }, [
      svgEl("path", { d: area, fill: color, opacity: 0.14 }),
      svgEl("path", { d, fill: "none", stroke: color, "stroke-width": 2, "stroke-linecap": "round", "stroke-linejoin": "round" }),
    ]);
  }

  function areaChartSvg(series, unit, label) {
    const w = 520;
    const h = 165;
    const padL = 42;
    const padR = 14;
    const padT = 14;
    const padB = 26;
    const pts = (series || []).filter((p) => typeof p.y === "number" && isFinite(p.y));
    if (pts.length < 2) {
      return el("div", { class: "empty-state", text: "Collecting live samples — trend chart will populate as telemetry accumulates." });
    }
    const max = Math.max(10, ...pts.map((p) => p.y));
    const min = 0;
    const coords = pts.map((p, i) => {
      const x = padL + (i / (pts.length - 1)) * (w - padL - padR);
      const y = padT + (1 - (p.y - min) / (max - min || 1)) * (h - padT - padB);
      return { x, y, p };
    });
    const d = coords.map((c, i) => (i === 0 ? "M" : "L") + c.x.toFixed(1) + " " + c.y.toFixed(1)).join(" ");
    const area = d + " L" + coords[coords.length - 1].x.toFixed(1) + " " + (h - padB) + " L" + coords[0].x.toFixed(1) + " " + (h - padB) + " Z";
    const gid = "trendGrad" + Math.floor(Math.random() * 10000);
    const grid = [0, 0.5, 1].map((f) => {
      const gy = padT + f * (h - padT - padB);
      const val = Math.round(max * (1 - f));
      return [
        svgEl("line", { x1: padL, y1: gy, x2: w - padR, y2: gy, stroke: "rgba(148,163,184,0.14)", "stroke-dasharray": "3 3" }),
        svgEl("text", { x: padL - 6, y: gy + 4, "text-anchor": "end", fill: "#94a3b8", "font-size": 10, "font-family": "ui-monospace, monospace" }, String(val) + unit),
      ];
    }).flat();
    const last = coords[coords.length - 1];
    const svg = svgEl("svg", { viewBox: `0 0 ${w} ${h}`, class: "chart-svg", role: "img", "aria-label": label }, [
      svgEl("defs", {}, svgEl("linearGradient", { id: gid, x1: 0, y1: 0, x2: 0, y2: 1 }, [
        svgEl("stop", { offset: "0%", "stop-color": "#38bdf8", "stop-opacity": "0.35" }),
        svgEl("stop", { offset: "100%", "stop-color": "#38bdf8", "stop-opacity": "0.0" }),
      ])),
      ...grid,
      svgEl("path", { d: area, fill: `url(#${gid})` }),
      svgEl("path", { d, fill: "none", stroke: "#38bdf8", "stroke-width": 2.4, "stroke-linecap": "round", "stroke-linejoin": "round" }),
      svgEl("circle", { cx: last.x.toFixed(1), cy: last.y.toFixed(1), r: 4, fill: "#38bdf8", stroke: "#050814", "stroke-width": 2 }),
      svgEl("text", { x: padL, y: h - 6, fill: "#94a3b8", "font-size": 10, "font-family": "ui-monospace, monospace" }, pts[0].label || "Start"),
      svgEl("text", { x: w - padR, y: h - 6, "text-anchor": "end", fill: "#94a3b8", "font-size": 10, "font-family": "ui-monospace, monospace" }, pts[pts.length - 1].label || "Now"),
    ]);
    return svg;
  }

  function donutChart(segments, centerTop, centerSub) {
    const total = segments.reduce((a, b) => a + b.value, 0);
    const r = 52;
    const c = 2 * Math.PI * r;
    let offset = 0;
    const circles = total > 0
      ? segments.filter((s) => s.value > 0).map((s) => {
          const len = (s.value / total) * c;
          const node = svgEl("circle", {
            cx: 70, cy: 70, r, fill: "none", stroke: s.color, "stroke-width": 16,
            "stroke-dasharray": `${len.toFixed(2)} ${(c - len).toFixed(2)}`,
            "stroke-dashoffset": (-offset).toFixed(2),
            transform: "rotate(-90 70 70)",
          });
          offset += len;
          return node;
        })
      : [svgEl("circle", { cx: 70, cy: 70, r, fill: "none", stroke: "rgba(148,163,184,0.2)", "stroke-width": 16 })];

    const svg = svgEl("svg", { viewBox: "0 0 140 140", width: 136, height: 136, role: "img", "aria-label": centerTop + " " + centerSub }, [
      ...circles,
      svgEl("text", { x: 70, y: 68, "text-anchor": "middle", fill: "#f1f5f9", "font-size": 20, "font-weight": 700, "font-family": "Rajdhani, sans-serif" }, String(centerTop)),
      svgEl("text", { x: 70, y: 84, "text-anchor": "middle", fill: "#94a3b8", "font-size": 11 }, centerSub),
    ]);

    const legend = el("div", { class: "donut-legend" }, segments.map((s) =>
      el("div", { class: "legend-row" }, [
        el("span", {}, [el("span", { class: "legend-swatch", style: "background:" + s.color }), s.label]),
        el("span", { class: "mono", text: total > 0 ? Math.round((s.value / total) * 100) + "% (" + s.value + ")" : "0" }),
      ])
    ));
    return el("div", { class: "donut-layout" }, [svg, legend]);
  }

  function renderTopologyCenterpiece(st) {
    const intel = (st && st.intelligence) || {};
    const terms = (st && st.terminals) || [];
    const infra = (st && st.infrastructure) || [];
    const atlas = terms.find((t) => t.name.toUpperCase().includes("ATLAS"));
    const sov = terms.find((t) => t.name.toUpperCase().includes("SOVEREIGN"));
    const haOk = state.aegis && state.aegis.home && state.aegis.home.status === "connected";
    const filesOnline = infra.some((s) => s.status === "operational");

    const nodes = [
      { id: "astra2", x: 64, y: 60, label: "ASTRA-2", sub: intel.primary_available === false ? "Fallback" : "GPU Node", ok: intel.primary_available !== false, view: "infrastructure" },
      { id: "files", x: 356, y: 60, label: "FILES", sub: filesOnline ? "Media NAS" : "Services", ok: filesOnline || infra.length === 0, view: "infrastructure" },
      { id: "atlas", x: 64, y: 204, label: "ATLAS", sub: atlas ? (atlas.online ? "Online" : "Stale") : "Pending", ok: Boolean(atlas && atlas.online), view: "devices" },
      { id: "sov", x: 356, y: 204, label: "SOVEREIGN", sub: sov ? (sov.online ? "Online" : "Stale") : "Pending", ok: Boolean(sov && sov.online), view: "devices" },
      { id: "ha", x: 210, y: 26, label: "Home Asst", sub: haOk ? "Connected" : "Inventory", ok: Boolean(haOk), view: "integrations" },
    ];

    const wavePaths = [];
    for (let i = 0; i < 9; i++) {
      const yBase = 176 + i * 7.5;
      const amp = 22 - i * 1.4;
      const phase = i * 6;
      const d = `M 16 ${yBase} Q ${110 + phase} ${yBase - amp} 210 ${yBase - 4} T 404 ${yBase - 2}`;
      wavePaths.push(svgEl("path", {
        d,
        fill: "none",
        stroke: i % 2 === 0 ? "url(#holoWaveGrad)" : "rgba(129, 140, 248, 0.28)",
        "stroke-width": i === 0 ? 1.5 : 1.0,
        "stroke-dasharray": i % 3 === 1 ? "2 4" : "none",
        opacity: (0.65 - i * 0.055).toFixed(2),
      }));
    }
    const meshDots = [];
    for (let gx = 40; gx <= 380; gx += 28) {
      const dy = Math.sin((gx / 420) * Math.PI * 2) * 14;
      meshDots.push(svgEl("circle", { cx: gx, cy: (184 + dy).toFixed(1), r: 1.4, fill: "#38bdf8", opacity: 0.55 }));
      meshDots.push(svgEl("circle", { cx: gx + 14, cy: (206 - dy * 0.6).toFixed(1), r: 1.1, fill: "#a78bfa", opacity: 0.45 }));
    }

    const lines = nodes.map((n) =>
      svgEl("line", {
        x1: 210, y1: 128, x2: n.x, y2: n.y,
        stroke: n.ok ? "rgba(56, 189, 248, 0.42)" : "rgba(251, 191, 36, 0.42)",
        "stroke-width": 1.4,
        "stroke-dasharray": n.ok ? "none" : "4 4",
      })
    );

    const nodeGroups = nodes.map((n) => {
      const g = svgEl("g", { class: "topo-node", tabindex: "0", role: "button", "aria-label": `${n.label} (${n.sub}) — open view` }, [
        svgEl("circle", { cx: n.x, cy: n.y, r: 20, fill: "rgba(11, 19, 41, 0.92)", stroke: n.ok ? "#38bdf8" : "#fbbf24", "stroke-width": 1.5, class: "node-ring" }),
        svgEl("circle", { cx: n.x + 14, cy: n.y - 14, r: 3.8, fill: n.ok ? "#34d399" : "#fbbf24" }),
        svgEl("text", { x: n.x, y: n.y + 32, "text-anchor": "middle", fill: "#f1f5f9", "font-size": 10.5, "font-weight": 700 }, n.label),
        svgEl("text", { x: n.x, y: n.y + 44, "text-anchor": "middle", fill: "#94a3b8", "font-size": 9, "font-family": "ui-monospace, monospace" }, n.sub),
      ]);
      g.addEventListener("click", () => navigate(n.view));
      g.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); navigate(n.view); } });
      return g;
    });

    const coreColor = st && st.health === "operational" ? "#38bdf8" : "#fbbf24";
    const coreLabel = st ? (st.health === "operational" ? "99%" : "DEGRADED") : "...";
    return svgEl("svg", { viewBox: "0 0 420 275", class: "topology-svg", role: "img", "aria-label": "Interactive ASTRA Holographic Topology" }, [
      svgEl("defs", {}, [
        svgEl("radialGradient", { id: "coreOrb", cx: "40%", cy: "35%", r: "60%" }, [
          svgEl("stop", { offset: "0%", "stop-color": "#e0f2fe", "stop-opacity": "0.55" }),
          svgEl("stop", { offset: "45%", "stop-color": "#38bdf8", "stop-opacity": "0.35" }),
          svgEl("stop", { offset: "78%", "stop-color": "#6366f1", "stop-opacity": "0.28" }),
          svgEl("stop", { offset: "100%", "stop-color": "#050814", "stop-opacity": "0.05" }),
        ]),
        svgEl("radialGradient", { id: "coreAura", cx: "50%", cy: "50%", r: "50%" }, [
          svgEl("stop", { offset: "0%", "stop-color": "#38bdf8", "stop-opacity": "0.32" }),
          svgEl("stop", { offset: "65%", "stop-color": "#818cf8", "stop-opacity": "0.12" }),
          svgEl("stop", { offset: "100%", "stop-color": "#050814", "stop-opacity": "0" }),
        ]),
        svgEl("linearGradient", { id: "holoWaveGrad", x1: "0%", y1: "0%", x2: "100%", y2: "0%" }, [
          svgEl("stop", { offset: "0%", "stop-color": "#38bdf8", "stop-opacity": "0.1" }),
          svgEl("stop", { offset: "50%", "stop-color": "#38bdf8", "stop-opacity": "0.85" }),
          svgEl("stop", { offset: "100%", "stop-color": "#a78bfa", "stop-opacity": "0.15" }),
        ]),
      ]),
      ...wavePaths,
      ...meshDots,
      ...lines,
      svgEl("circle", { cx: 210, cy: 128, r: 82, fill: "url(#coreAura)" }),
      svgEl("circle", { cx: 210, cy: 128, r: 58, fill: "none", stroke: "rgba(56,189,248,0.28)", "stroke-dasharray": "6 6", class: "orbit-spin" }),
      svgEl("circle", { cx: 210, cy: 128, r: 49, fill: "none", stroke: "rgba(167,139,250,0.34)", "stroke-dasharray": "14 8", class: "orbit-spin-rev" }),
      svgEl("circle", { cx: 210, cy: 128, r: 42, fill: "url(#coreOrb)", stroke: coreColor, "stroke-width": 1.8 }),
      svgEl("text", { x: 210, y: 124, "text-anchor": "middle", fill: "#f8fafc", "font-size": 16, "font-weight": 700, "font-family": "Rajdhani, sans-serif" }, coreLabel),
      svgEl("text", { x: 210, y: 138, "text-anchor": "middle", fill: "#bae6fd", "font-size": 9.5, "font-weight": 600 }, "ASTRA-CORE"),
      svgEl("text", { x: 210, y: 150, "text-anchor": "middle", fill: coreColor, "font-size": 8.5, "font-family": "ui-monospace, monospace" }, (st && st.activity ? st.activity.toUpperCase() : "OFFLINE")),
      ...nodeGroups,
    ]);
  }

  function renderOverview(container) {
    const st = state.status;
    const tel = (st && st.telemetry) || {};
    const intel = (st && st.intelligence) || {};
    const terms = (st && st.terminals) || [];
    const infra = (st && st.infrastructure) || [];
    const perf = (st && st.performance) || [];
    const music = (st && st.music) || {};
    const hist = (st && st.telemetry_history) || [];
    const alerts = computeAlerts();

    const onlineTerms = terms.filter((t) => t.online).length;
    const healthyInfra = infra.filter((s) => s.status === "operational").length;
    const infraPct = infra.length ? Math.round((healthyInfra / infra.length) * 100) + "%" : (st && st.ready ? "Ready" : "—");
    const turns = perf.filter(p => p.stage === "Inference" && Number.isFinite(p.ms));
    const avgMs = turns.length ? Math.round(turns.reduce((a, b) => a + b.ms, 0) / turns.length) + " ms" : "No turns";
    const disk = tel.disk;
    const diskPct = disk && disk[1] ? Math.round((disk[0] / disk[1]) * 100) + "%" : "—";
    const diskSub = disk && disk[1] ? fmtBytes(disk[1] - disk[0]) + " free" : "Awaiting sample";

    // Hero Strip
    container.appendChild(el("div", { class: "hero-strip" }, [
      el("div", {}, [
        el("h2", { class: "hero-heading" }, ["ASTRA ", el("span", { class: "accent", text: "Command Center" })]),
        el("p", { class: "hero-sub", text: st ? `Core v${st.version} · Route: ${intel.node || "uninitialized"} · Model: ${intel.model || "—"}` : "Connecting to ASTRA Core telemetry…" }),
      ]),
      el("div", { class: "hero-actions" }, [
        el("button", { type: "button", class: "btn-ghost btn-sm", text: "Refresh Now", onClick: () => pollStatus(true) }),
        el("button", { type: "button", class: "btn-secondary btn-sm", text: "Quick Terminal", onClick: toggleDrawer }),
      ]),
    ]));

    // 4 KPI Cards
    const cpuSpark = hist.slice(-14).map((h) => h.cpu);
    const ramSpark = hist.slice(-14).map((h) => h.ram_pct);
    const latSpark = turns.slice(0, 14).reverse().map((p) => p.ms);
    const diskSpark = hist.slice(-14).map((h) => h.disk_pct);

    container.appendChild(el("div", { class: "kpi-grid" }, [
      el("div", { class: "glass-card kpi-card", tabindex: 0, role: "button", onClick: () => navigate("infrastructure") }, [
        el("div", { class: "kpi-top" }, [
          el("div", { class: "kpi-icon emerald" }, iconSvg("server", 17)),
          el("span", { class: "kpi-label", text: "Infrastructure Health" }),
        ]),
        el("div", { class: "kpi-bottom" }, [
          el("div", {}, [
            el("div", { class: "kpi-value", text: infraPct }),
            el("div", { class: "kpi-delta" + (st && st.health !== "operational" ? " warn" : ""), text: infra.length ? `${healthyInfra}/${infra.length} services operational` : (st && st.health === "operational" ? "Core operational" : "Check recovery") }),
          ]),
          sparklineSvg(cpuSpark, "#34d399"),
        ]),
      ]),
      el("div", { class: "glass-card kpi-card", tabindex: 0, role: "button", onClick: () => navigate("intelligence") }, [
        el("div", { class: "kpi-top" }, [
          el("div", { class: "kpi-icon indigo" }, iconSvg("cpu", 17)),
          el("span", { class: "kpi-label", text: "Inference turns · avg" }),
        ]),
        el("div", { class: "kpi-bottom" }, [
          el("div", {}, [
            el("div", { class: "kpi-value", text: avgMs }),
            el("div", { class: "kpi-delta" + (intel.primary_available === false ? " warn" : ""), text: intel.primary_available === false ? "Fallback active" : (intel.node ? "Node: " + intel.node : "Standby") }),
          ]),
          sparklineSvg(latSpark, "#818cf8"),
        ]),
      ]),
      el("div", { class: "glass-card kpi-card", tabindex: 0, role: "button", onClick: () => navigate("devices") }, [
        el("div", { class: "kpi-top" }, [
          el("div", { class: "kpi-icon" }, iconSvg("tablet", 17)),
          el("span", { class: "kpi-label", text: "Connected Terminals" }),
        ]),
        el("div", { class: "kpi-bottom" }, [
          el("div", {}, [
            el("div", { class: "kpi-value", text: `${onlineTerms} / ${terms.length}` }),
            el("div", { class: "kpi-delta" + (onlineTerms < terms.length ? " warn" : " muted"), text: terms.length ? terms.map((t) => t.name).join(" · ") : "No terminals registered" }),
          ]),
          sparklineSvg(ramSpark, "#38bdf8"),
        ]),
      ]),
      el("div", { class: "glass-card kpi-card", tabindex: 0, role: "button", onClick: () => navigate("backup") }, [
        el("div", { class: "kpi-top" }, [
          el("div", { class: "kpi-icon amber" }, iconSvg("archive", 17)),
          el("span", { class: "kpi-label", text: "Storage Health" }),
        ]),
        el("div", { class: "kpi-bottom" }, [
          el("div", {}, [
            el("div", { class: "kpi-value", text: diskPct }),
            el("div", { class: "kpi-delta muted", text: diskSub }),
          ]),
          sparklineSvg(diskSpark, "#fbbf24"),
        ]),
      ]),
    ]));

    // Bento Main: Topology Centerpiece + Priority Alerts & Recent Activity
    const tabs = [
      { id: "topology", label: "Topology" },
      { id: "utilization", label: "Utilization" },
      { id: "pipeline", label: "Pipeline" },
      { id: "music", label: "Music & Media" },
    ];

    let centerBody;
    if (state.overviewTab === "topology") {
      centerBody = renderTopologyCenterpiece(st);
    } else if (state.overviewTab === "utilization") {
      const cpuVal = typeof tel.cpu === "number" ? tel.cpu : 0;
      const ramPct = tel.ram && tel.ram[1] ? Math.round((tel.ram[0] / tel.ram[1]) * 100) : 0;
      const dPct = disk && disk[1] ? Math.round((disk[0] / disk[1]) * 100) : 0;
      centerBody = el("div", { style: "width:100%" }, [
        meterRow("ASTRA-CORE CPU", typeof tel.cpu === "number" ? tel.cpu + "%" : "—", cpuVal),
        meterRow("ASTRA-CORE Memory", tel.ram ? `${fmtBytes(tel.ram[0])} / ${fmtBytes(tel.ram[1])}` : "—", ramPct),
        meterRow("Core Storage (/var/lib/astra)", disk ? `${fmtBytes(disk[0])} / ${fmtBytes(disk[1])}` : "—", dPct, dPct > 85 ? "crit" : dPct > 75 ? "warn" : ""),
      ]);
    } else if (state.overviewTab === "pipeline") {
      const stages = ["Wake Word", "Whisper STT", intel.model || "Ollama", "Response", intel.engine || "Kokoro", "Playback"];
      centerBody = el("div", { class: "feed-list", style: "width:100%" }, stages.map((name, idx) =>
        el("div", { class: "feed-item" }, [
          el("span", { class: "mono-muted", text: "0" + (idx + 1) }),
          el("span", { class: "feed-item-title", text: name }),
          statusPill(idx === 2 && intel.primary_available === false ? "Fallback" : "Ready", idx === 2 && intel.primary_available === false ? "warn" : "ok"),
        ])
      ));
    } else {
      centerBody = el("div", { class: "feed-list", style: "width:100%" }, [
        el("div", { class: "feed-item" }, [
          el("div", { class: "feed-item-main" }, [el("div", { class: "feed-item-title", text: "Allocated Stream Tickets" }), el("div", { class: "feed-item-meta", text: `Capacity: ${music.ticket_capacity ?? "—"}` })]),
          el("span", { class: "mono", text: String(music.allocated_tickets ?? "—") }),
        ]),
        el("div", { class: "feed-item" }, [
          el("div", { class: "feed-item-main" }, [el("div", { class: "feed-item-title", text: "Active Audio Streams" }), el("div", { class: "feed-item-meta", text: `Capacity: ${music.stream_capacity ?? "—"}` })]),
          el("span", { class: "mono", text: String(music.active_streams ?? "—") }),
        ]),
        el("div", { class: "feed-item" }, [
          el("div", { class: "feed-item-main" }, [el("div", { class: "feed-item-title", text: "Failed / Expired / Revoked" })]),
          el("span", { class: "mono", text: `${music.failed_streams ?? 0} / ${music.expired_tickets ?? 0} / ${music.revoked_tickets ?? 0}` }),
        ]),
      ]);
    }

    const topoCard = el("section", { class: "glass-card topology-card" }, [
      el("div", { class: "card-head" }, [
        el("div", {}, [
          el("h3", { class: "card-title", text: "System Overview" }),
          el("span", { class: "card-subtitle", text: "Click any node to inspect host or device details" }),
        ]),
        statusPill(st && st.activity ? st.activity.toUpperCase() : "CONNECTING", st && st.health === "operational" ? "ok" : "warn"),
      ]),
      el("div", { class: "topology-layout" }, [
        el("div", { class: "mode-tabs", role: "tablist", "aria-label": "Overview Centerpiece Mode" }, tabs.map((t) =>
          el("button", {
            type: "button",
            class: "mode-tab",
            role: "tab",
            "aria-selected": state.overviewTab === t.id ? "true" : "false",
            text: t.label,
            onClick: () => { state.overviewTab = t.id; renderCurrentView(true); },
          })
        )),
        el("div", { class: "topology-stage" }, centerBody),
        el("div", { class: "topology-stats" }, [
          el("div", { class: "stat-marker" }, [
            el("div", { class: "stat-marker-val", text: intel.node === "primary" ? "ASTRA-2" : (intel.node || "—") }),
            el("div", { class: "stat-marker-lbl", text: "Active AI Route" }),
          ]),
          el("div", { class: "stat-marker indigo" }, [
            el("div", { class: "stat-marker-val", text: st ? fmtDuration(st.uptime) : "—" }),
            el("div", { class: "stat-marker-lbl", text: "Core Uptime" }),
          ]),
          el("div", { class: "stat-marker emerald" }, [
            el("div", { class: "stat-marker-val", text: String(music.active_streams ?? 0) }),
            el("div", { class: "stat-marker-lbl", text: "Music Streams" }),
          ]),
        ]),
      ]),
    ]);

    const alertsCard = el("section", { class: "glass-card" }, [
      el("div", { class: "card-head" }, [
        el("h3", { class: "card-title", text: "Priority Alerts" }),
        el("button", { type: "button", class: "text-btn", text: "Recovery →", onClick: () => navigate("recovery") }),
      ]),
      alerts.length
        ? el("div", { class: "feed-list" }, alerts.slice(0, 4).map((a) =>
            el("div", { class: "feed-item" }, [
              el("div", { class: "feed-item-main" }, [
                el("div", { class: "feed-item-title", text: a.title }),
                el("div", { class: "feed-item-meta", text: a.source }),
              ]),
              statusPill(a.severity.toUpperCase(), a.severity),
            ])
          ))
        : el("div", { class: "empty-state", text: "No active priority alerts." }),
    ]);

    const events = (st && st.events) || [];
    const activityCard = el("section", { class: "glass-card" }, [
      el("div", { class: "card-head" }, [
        el("h3", { class: "card-title", text: "Recent Activity" }),
        el("span", { class: "pill ok", text: "Live" }),
      ]),
      events.length
        ? el("div", { class: "feed-list" }, events.slice(0, 4).map((ev) =>
            el("div", { class: "feed-item" }, [
              el("div", { class: "feed-item-main" }, [
                el("div", { class: "feed-item-title", text: ev.message }),
                el("div", { class: "feed-item-meta", text: `${ev.source} · ${fmtRelative(ev.time)}` }),
              ]),
              statusPill(ev.severity, severityKind(ev.severity)),
            ])
          ))
        : el("div", { class: "empty-state", text: "No recent state transitions." }),
    ]);

    container.appendChild(el("div", { class: "bento-main" }, [
      topoCard,
      el("div", { class: "bento-side" }, [alertsCard, activityCard]),
    ]));

    // Bottom Bento: Performance Trends (1h / 24h / 7d) + Workload Distribution
    const cutoffSec = state.trendRange === "7d" ? 604800 : state.trendRange === "24h" ? 86400 : 3600;
    const nowSec = Date.now() / 1000;
    const filteredPerf = turns.filter((p) => p.at >= nowSec - cutoffSec).slice().reverse();
    const chartSeries = filteredPerf.length >= 2
      ? filteredPerf.map((p) => ({ y: p.ms, label: fmtRelative(p.at) }))
      : hist.filter((h) => h.at >= nowSec - cutoffSec && typeof h.cpu === "number").map((h) => ({ y: h.cpu, label: fmtRelative(h.at) }));
    const chartUnit = filteredPerf.length >= 2 ? "ms" : "%";
    const chartSub = filteredPerf.length >= 2 ? "Inference turn latency (ms)" : "Core CPU utilization (%)";

    const trendCard = el("section", { class: "glass-card" }, [
      el("div", { class: "card-head" }, [
        el("div", {}, [
          el("h3", { class: "card-title", text: "Performance Trends" }),
          el("span", { class: "card-subtitle", text: chartSub }),
        ]),
        el("div", { class: "segmented-bar", role: "tablist", "aria-label": "Trend Window" }, ["1h", "24h", "7d"].map((r) =>
          el("button", {
            type: "button",
            class: "seg-btn",
            role: "tab",
            "aria-selected": state.trendRange === r ? "true" : "false",
            text: r,
            onClick: () => { state.trendRange = r; renderCurrentView(true); },
          })
        )),
      ]),
      areaChartSvg(chartSeries, chartUnit, "ASTRA Performance Trend " + state.trendRange),
    ]);

    const stageCounts = { Inference: 0, Recognition: 0, Synthesis: 0, Other: 0 };
    for (const p of perf) {
      if (p.stage === "Inference") stageCounts.Inference++;
      else if (p.stage === "Recognition") stageCounts.Recognition++;
      else if (p.stage === "Synthesis") stageCounts.Synthesis++;
      else stageCounts.Other++;
    }
    const workloadCard = el("section", { class: "glass-card" }, [
      el("div", { class: "card-head" }, [
        el("div", {}, [
          el("h3", { class: "card-title", text: "Workload by Stage" }),
          el("span", { class: "card-subtitle", text: "Recorded Core pipeline operations" }),
        ]),
      ]),
      donutChart(
        [
          { label: "Inference", value: stageCounts.Inference, color: "#38bdf8" },
          { label: "Recognition (STT)", value: stageCounts.Recognition, color: "#818cf8" },
          { label: "Synthesis (TTS)", value: stageCounts.Synthesis, color: "#34d399" },
          { label: "Core / Other", value: stageCounts.Other, color: "#a78bfa" },
        ],
        perf.length,
        "Operations"
      ),
    ]);

    container.appendChild(el("div", { class: "bento-bottom" }, [trendCard, workloadCard]));
  }

  function meterRow(label, valueText, pct, tone) {
    const safePct = Math.max(0, Math.min(100, Number(pct) || 0));
    return el("div", { class: "meter-row" }, [
      el("div", { class: "meter-head" }, [
        el("span", { text: label }),
        el("span", { class: "mono", text: valueText }),
      ]),
      el("div", { class: "meter-track" }, el("div", { class: "meter-fill " + (tone || ""), style: `width:${safePct}%` })),
    ]);
  }

  function renderInfrastructure(container) {
    const st = state.status;
    const rec = state.recovery;
    const hosts = (rec && rec.hosts) || [];
    const coreRec = hosts.find((h) => h.host === "core");
    const astra2Rec = hosts.find((h) => h.host === "astra-2");
    const tel = (st && st.telemetry) || {};

    container.appendChild(el("div", { class: "hero-strip" }, [
      el("div", {}, [
        el("h2", { class: "hero-heading" }, ["Infrastructure ", el("span", { class: "accent", text: "Nodes" })]),
        el("p", { class: "hero-sub", text: "Per-host compute, GPU acceleration, and household Docker/NAS services" }),
      ]),
      el("div", { class: "segmented-bar", role: "tablist" }, [
        { id: "core", label: "ASTRA-CORE" },
        { id: "astra2", label: "ASTRA-2 (GPU)" },
        { id: "files", label: "FILES (NAS)" },
        { id: "dns", label: "DNS & Protection" },
      ].map((t) =>
        el("button", {
          type: "button",
          class: "seg-btn",
          role: "tab",
          "aria-selected": state.infraHost === t.id ? "true" : "false",
          text: t.label,
          onClick: () => { state.infraHost = t.id; renderCurrentView(true); },
        })
      )),
    ]));

    if (state.infraHost === "core") {
      const hw = coreRec && coreRec.hardware;
      const cpuPct = typeof tel.cpu === "number" ? tel.cpu : (hw && typeof hw.cpu === "number" ? hw.cpu : null);
      const ram = tel.ram;
      const disk = tel.disk;
      const infra = (st && st.infrastructure) || [];
      const haRow = infra.find((s) => s.id === "home-assistant");
      const haTel = haRow && haRow.telemetry;
      const coreCards = [
        el("section", { class: "glass-card" }, [
          el("div", { class: "card-head" }, [
            el("h3", { class: "card-title", text: "ASTRA-CORE Compute & Memory" }),
            statusPill(st && st.ready ? "Operational" : "Check", st && st.ready ? "ok" : "warn"),
          ]),
          meterRow("CPU Utilization", cpuPct !== null ? cpuPct + "%" : "Unavailable", cpuPct || 0),
          meterRow("RAM Usage", ram ? `${fmtBytes(ram[0])} / ${fmtBytes(ram[1])}` : "Unavailable", ram && ram[1] ? (100 * ram[0] / ram[1]) : 0),
          meterRow("Disk (/var/lib/astra)", disk ? `${fmtBytes(disk[0])} / ${fmtBytes(disk[1])}` : "Unavailable", disk && disk[1] ? (100 * disk[0] / disk[1]) : 0),
          el("p", { class: "mono-muted", text: `Core Uptime: ${st ? fmtDuration(st.uptime) : "—"} · Host Uptime: ${tel.uptime ? fmtDuration(tel.uptime) : "—"}` }),
        ]),
        el("section", { class: "glass-card" }, [
          el("div", { class: "card-head" }, [
            el("h3", { class: "card-title", text: "Core Watchdog Services" }),
            !state.session.unlocked ? el("button", { type: "button", class: "btn-secondary btn-sm", text: "Unlock for Full Recovery", onClick: openUnlock }) : null,
          ]),
          coreRec && coreRec.services && coreRec.services.length
            ? el("div", { class: "feed-list" }, coreRec.services.map((s) => {
                const svcState = s.state || s.status || "unknown";
                return el("div", { class: "feed-item" }, [
                  el("div", { class: "feed-item-main" }, [
                    el("div", { class: "feed-item-title", text: s.service }),
                    s.maintenance ? el("div", { class: "feed-item-meta", text: "Maintenance mode" }) : null,
                  ]),
                  statusPill(svcState, severityKind(svcState)),
                ]);
              }))
            : el("div", { class: "empty-state", text: state.session.unlocked ? "No synchronized Core watchdog rows yet." : "Unlock admin session to inspect watchdog state." }),
        ]),
      ];
      if (haRow) {
        coreCards.push(el("section", { class: "glass-card" }, [
          el("div", { class: "card-head" }, [
            el("h3", { class: "card-title", text: `Home Assistant (${(haTel && haTel.host) || "ASTRA-CORE"})` }),
            statusPill(haRow.status, severityKind(haRow.status)),
          ]),
          el("div", { class: "feed-list" }, [
            el("div", { class: "feed-item" }, [el("span", { text: "API Latency" }), el("span", { class: "mono", text: haTel && haTel.latency_ms !== null && haTel.latency_ms !== undefined ? `${Math.round(haTel.latency_ms)} ms` : "—" })]),
            el("div", { class: "feed-item" }, [el("span", { text: "MQTT / Matter Server" }), el("span", { class: "mono", text: haTel ? `MQTT ${haTel.mqtt_connected ? "Connected" : "Offline"} · Matter ${haTel.matter_connected ? "Connected" : "Offline"}` : "—" })]),
            el("div", { class: "feed-item" }, [el("span", { text: "Container Memory / Uptime" }), el("span", { class: "mono", text: haTel ? `${haTel.mem_mb ? Math.round(haTel.mem_mb) + " MB" : "—"} · ${haTel.uptime_sec ? fmtDuration(haTel.uptime_sec) : "—"}` : "—" })]),
            el("div", { class: "feed-item" }, [el("span", { text: "Integration Errors" }), el("span", { class: "mono", text: haTel ? String(haTel.integration_errors ?? 0) : "—" })]),
          ]),
        ]));
      }
      container.appendChild(el("div", { class: "view-grid-2" }, coreCards));
    } else if (state.infraHost === "astra2") {
      const hw = astra2Rec && astra2Rec.hardware;
      const gpus = (hw && hw.gpus) || [];
      const models = (hw && hw.models) || [];
      container.appendChild(el("div", { class: "view-grid-2" }, [
        el("section", { class: "glass-card" }, [
          el("div", { class: "card-head" }, [
            el("h3", { class: "card-title", text: "ASTRA-2 GPU & Inference Node" }),
            statusPill(st && st.intelligence && st.intelligence.primary_available === false ? "Offline" : "Preferred", st && st.intelligence && st.intelligence.primary_available === false ? "warn" : "ok"),
          ]),
          gpus.length
            ? el("div", { class: "feed-list" }, gpus.map((g) => {
                const [name, util, vramUsed, vramTotal, temp, power] = g;
                return el("div", { class: "feed-item" }, [
                  el("div", { class: "feed-item-main" }, [
                    el("div", { class: "feed-item-title", text: name || "NVIDIA GTX 1060" }),
                    el("div", { class: "feed-item-meta", text: `Util ${util}% · VRAM ${vramUsed}/${vramTotal} MiB · ${temp}°C · ${power}W` }),
                  ]),
                  statusPill(util + "%", util > 90 ? "warn" : "ok"),
                ]);
              }))
            : el("div", { class: "empty-state", text: state.session.unlocked ? "No GPU telemetry synced from ASTRA-2 yet." : "Unlock admin session to view synchronized ASTRA-2 GPU/VRAM telemetry." }),
        ]),
        el("section", { class: "glass-card" }, [
          el("div", { class: "card-head" }, [el("h3", { class: "card-title", text: "Loaded Ollama Models" })]),
          models.length
            ? el("div", { class: "feed-list" }, models.map((m) =>
                el("div", { class: "feed-item" }, [
                  el("span", { class: "feed-item-title", text: m.name }),
                  el("span", { class: "mono", text: fmtBytes(m.vram) }),
                ])
              ))
            : el("div", { class: "empty-state", text: `Configured primary model: ${(st && st.intelligence && st.intelligence.model) || "—"}` }),
        ]),
      ]));
    } else if (state.infraHost === "dns") {
      const infra = (st && st.infrastructure) || [];
      const dnsRow = infra.find((s) => s.id === "adguard-dns");
      const ag = dnsRow && dnsRow.telemetry;
      const comb = (ag && ag.combined) || {};
      const pSrv = (ag && ag.primary) || {};
      const sSrv = (ag && ag.secondary) || {};
      const sync = (ag && ag.sync) || {};
      const hist = (ag && ag.history) || [];
      const freshness = (dnsRow && dnsRow.freshness) || "unknown";

      const runDnsAction = async (path, body, okMsg) => {
        if (!state.session.unlocked) { openUnlock(); return; }
        try {
          const res = await api(path, { method: "POST", body: body || {} });
          toast(okMsg(res));
          await pollStatus(true);
        } catch (ex) {
          toast(ex.message, true);
        }
      };

      container.appendChild(el("div", { class: "glass-card", style: "margin-bottom:16px" }, [
        el("div", { class: "card-head" }, [
          el("div", {}, [
            el("h3", { class: "card-title", text: "DNS & Network Protection" }),
            el("span", { class: "card-subtitle", text: `Redundancy: ${(ag && ag.redundancy) || "unknown"} · Telemetry: ${freshness} · Checked ${ag && ag.checked ? fmtRelative(ag.checked) : "—"}` }),
          ]),
          el("div", { style: "display:flex;gap:8px;flex-wrap:wrap" }, [
            statusPill(ag && ag.redundancy === "redundant" ? "Redundant" : ((ag && ag.redundancy) || "Unknown"), ag && ag.redundancy === "redundant" ? "ok" : "warn"),
            el("button", { type: "button", class: "btn-secondary btn-sm", text: "Test Primary", onClick: () => runDnsAction("/nexus-admin/dns/test", { target: "primary" }, (r) => `Primary (${r.ip}): ${r.resolution} · ${r.latency_ms} ms · Blocking ${r.ad_blocking ? "OK" : "FAIL"}`) }),
            el("button", { type: "button", class: "btn-secondary btn-sm", text: "Test Secondary", onClick: () => runDnsAction("/nexus-admin/dns/test", { target: "secondary" }, (r) => `Secondary (${r.ip}): ${r.resolution} · ${r.latency_ms} ms · Blocking ${r.ad_blocking ? "OK" : "FAIL"}`) }),
            el("button", { type: "button", class: "btn-primary btn-sm", text: "Trigger Sync", onClick: () => runDnsAction("/nexus-admin/dns/sync", {}, (r) => r.triggered ? "AdGuard configuration sync triggered." : "Sync request returned HTTP " + r.status_code) }),
            el("button", { type: "button", class: "btn-ghost btn-sm", text: "Refresh", onClick: () => pollStatus(true) }),
          ]),
        ]),
        el("div", { class: "kpi-grid", style: "margin-top:12px" }, [
          el("div", { class: "glass-card kpi-card" }, [
            el("span", { class: "kpi-label", text: "Combined DNS Queries" }),
            el("div", { class: "kpi-value", text: comb.total_queries !== undefined ? String(comb.total_queries) : "—" }),
            el("div", { class: "kpi-delta muted", text: `${comb.unique_clients ?? 0} active clients` }),
          ]),
          el("div", { class: "glass-card kpi-card" }, [
            el("span", { class: "kpi-label", text: "Blocked Queries" }),
            el("div", { class: "kpi-value", text: comb.blocked_queries !== undefined ? `${comb.blocked_queries} (${comb.blocked_pct ?? 0}%)` : "—" }),
            el("div", { class: "kpi-delta", text: `${comb.active_rules ?? 0} active filter rules` }),
          ]),
          el("div", { class: "glass-card kpi-card" }, [
            el("span", { class: "kpi-label", text: "Avg DNS Latency" }),
            el("div", { class: "kpi-value", text: comb.avg_latency_ms !== null && comb.avg_latency_ms !== undefined ? `${comb.avg_latency_ms} ms` : "—" }),
            el("div", { class: "kpi-delta muted", text: `Upstream errors: ${comb.upstream_errors ?? 0}` }),
          ]),
          el("div", { class: "glass-card kpi-card" }, [
            el("span", { class: "kpi-label", text: "Config Sync Health" }),
            el("div", { class: "kpi-value", text: sync.ok ? (sync.drift ? "Drift" : "Synced") : "Check" }),
            el("div", { class: "kpi-delta muted", text: `Filter update: ${comb.last_filter_update ? fmtRelative(comb.last_filter_update) : "—"}` }),
          ]),
        ]),
      ]));

      const serverCard = (title, srv, isSecondary) => el("section", { class: "glass-card" }, [
        el("div", { class: "card-head" }, [
          el("div", {}, [
            el("h3", { class: "card-title", text: title }),
            el("span", { class: "card-subtitle", text: `${srv.ip || "—"} · v${srv.version || "—"}` }),
          ]),
          el("div", { style: "display:flex;gap:8px;align-items:center" }, [
            statusPill(srv.status || "unknown", severityKind(srv.status)),
            srv.admin_url ? el("a", { href: srv.admin_url, target: "_blank", rel: "noopener noreferrer", class: "btn-ghost btn-sm", text: "Open UI ↗" }) : null,
          ]),
        ]),
        el("div", { class: "feed-list" }, [
          el("div", { class: "feed-item" }, [el("span", { text: "DNS Latency / Filtering" }), el("span", { class: "mono", text: `${srv.dns_latency_ms !== null && srv.dns_latency_ms !== undefined ? srv.dns_latency_ms + " ms" : "—"} · ${srv.blocking_effective ? "Blocking OK" : "Check"}` })]),
          el("div", { class: "feed-item" }, [el("span", { text: "Queries / Blocked" }), el("span", { class: "mono", text: `${srv.total_queries ?? 0} / ${srv.blocked_queries ?? 0} (${srv.blocked_pct ?? 0}%)` })]),
          el("div", { class: "feed-item" }, [el("span", { text: "Uptime / Memory" }), el("span", { class: "mono", text: `${srv.uptime_sec ? fmtDuration(srv.uptime_sec) : "—"} · ${srv.mem_mb ? Math.round(srv.mem_mb) + " MB" : "—"}` })]),
          isSecondary ? el("div", { class: "feed-item" }, [el("span", { text: "Sync / Drift" }), el("span", { class: "mono", text: `${sync.ok ? "Synced" : "Error"} · ${sync.drift ? "Drift detected" : "In sync"}${sync.last_sync ? " · " + fmtRelative(sync.last_sync) : ""}` })]) : null,
        ]),
      ]);

      container.appendChild(el("div", { class: "view-grid-2", style: "margin-bottom:16px" }, [
        serverCard("FILES — Primary DNS", pSrv, false),
        serverCard("ASTRA-CORE — Secondary DNS", sSrv, true),
      ]));

      const allowedQ = Math.max(0, (comb.total_queries || 0) - (comb.blocked_queries || 0));
      const qSeries = hist.map((h) => ({ y: Number(h.total_queries || 0), label: fmtRelative(h.at) }));
      const latSeries = hist.filter((h) => typeof h.primary_ms === "number").map((h) => ({ y: h.primary_ms, label: fmtRelative(h.at) }));
      container.appendChild(el("div", { class: "view-grid-2", style: "margin-bottom:16px" }, [
        el("section", { class: "glass-card" }, [
          el("div", { class: "card-head" }, [el("h3", { class: "card-title", text: "Blocked vs. Allowed Queries" })]),
          donutChart([
            { label: "Allowed", value: allowedQ, color: "#38bdf8" },
            { label: "Blocked", value: comb.blocked_queries || 0, color: "#f43f5e" },
          ], (comb.blocked_pct ?? 0) + "%", "Blocked"),
        ]),
        el("section", { class: "glass-card" }, [
          el("div", { class: "card-head" }, [el("h3", { class: "card-title", text: "Query Distribution by Server" })]),
          donutChart([
            { label: "FILES Primary", value: pSrv.total_queries || 0, color: "#34d399" },
            { label: "ASTRA-CORE Secondary", value: sSrv.total_queries || 0, color: "#818cf8" },
          ], comb.total_queries || 0, "Queries"),
        ]),
      ]));

      container.appendChild(el("div", { class: "view-grid-2", style: "margin-bottom:16px" }, [
        el("section", { class: "glass-card" }, [
          el("div", { class: "card-head" }, [el("h3", { class: "card-title", text: "DNS Activity & Latency History" })]),
          latSeries.length >= 2 ? areaChartSvg(latSeries, "ms", "DNS Response Latency") : areaChartSvg(qSeries, "", "DNS Query Volume"),
        ]),
        el("section", { class: "glass-card" }, [
          el("div", { class: "card-head" }, [el("h3", { class: "card-title", text: "Top Active Clients & Blocked Domains" })]),
          el("div", { class: "feed-list" }, [
            ...((ag && ag.top_clients) || []).slice(0, 5).map((c) => el("div", { class: "feed-item" }, [el("span", { class: "mono", text: c.client }), el("span", { class: "mono-muted", text: `${c.count} queries` })])),
            ...((ag && ag.top_blocked) || []).slice(0, 5).map((d) => el("div", { class: "feed-item" }, [el("span", { text: d.domain }), statusPill(String(d.count), "warn")])),
          ]),
        ]),
      ]));
    } else {
      const infra = (st && st.infrastructure) || [];
      const filesHost = infra.find((s) => s.id === "files-host");
      const hostTel = filesHost && filesHost.telemetry;
      const plexRow = infra.find((s) => s.id === "plex");
      const plexTel = plexRow && plexRow.telemetry;
      const mobileRow = infra.find((s) => s.id === "mobile-api");
      const mobileTel = mobileRow && mobileRow.telemetry;
      const incSummary = (st && st.incident_summary) || {};

      if (hostTel || plexTel || mobileRow) {
        const cards = [];
        if (hostTel) {
          const ramPct = Number(hostTel.mem_used_pct || 0);
          const swapPct = Number(hostTel.swap_used_pct || 0);
          const cpuPct = Number(hostTel.cpu_pct || 0);
          const iowPct = Number(hostTel.iowait_pct || 0);
          cards.push(el("section", { class: "glass-card" }, [
            el("div", { class: "card-head" }, [
              el("h3", { class: "card-title", text: "FILES NAS Resource Pressure" }),
              statusPill(filesHost.status, severityKind(filesHost.status)),
            ]),
            meterRow("RAM Used", `${ramPct.toFixed(0)}% (${Math.round(hostTel.mem_available_mb || 0)} MB avail)`, ramPct, ramPct >= 90 ? "crit" : ramPct >= 80 ? "warn" : ""),
            meterRow("Swap Used", `${swapPct.toFixed(0)}% (${Math.round(hostTel.swap_used_mb || 0)} / ${Math.round(hostTel.swap_total_mb || 0)} MB · in ${Number(hostTel.swap_in_per_sec || 0).toFixed(0)}/s · out ${Number(hostTel.swap_out_per_sec || 0).toFixed(0)}/s)`, swapPct, swapPct >= 60 ? "crit" : swapPct >= 30 ? "warn" : ""),
            meterRow("CPU / I/O Wait", `CPU ${cpuPct.toFixed(0)}% · IOwait ${iowPct.toFixed(0)}% · Pressure ${Number(hostTel.memory_pressure_score || 0).toFixed(0)}%`, Math.min(100, cpuPct + iowPct), iowPct >= 25 ? "crit" : iowPct >= 10 ? "warn" : ""),
            el("p", { class: "mono-muted", text: `Disk Await: ${Number(hostTel.disk_await_ms || 0).toFixed(1)} ms (util ${Number(hostTel.disk_util_pct || 0).toFixed(0)}%) · Load: ${Number(hostTel.load_1m || 0).toFixed(2)} / ${Number(hostTel.load_5m || 0).toFixed(2)} · Vol1 ${Number(hostTel.volume1_used_pct || 0).toFixed(0)}% (${Number(hostTel.volume1_free_gb || 0).toFixed(0)} GB free)` }),
          ]));
        }
        if (plexTel) {
          cards.push(el("section", { class: "glass-card" }, [
            el("div", { class: "card-head" }, [
              el("h3", { class: "card-title", text: `Plex Media Server (${plexTel.host || "Host"})` }),
              statusPill(plexRow.status, severityKind(plexRow.status)),
            ]),
            el("div", { class: "feed-list" }, [
              el("div", { class: "feed-item" }, [el("span", { text: "API Latency" }), el("span", { class: "mono", text: `${Math.round(plexTel.latency_ms || 0)} ms` })]),
              el("div", { class: "feed-item" }, [el("span", { text: "Active Streams" }), el("span", { class: "mono", text: `${plexTel.active_streams ?? 0} (${plexTel.local_streams ?? 0} LAN · ${plexTel.remote_streams ?? 0} WAN)` })]),
              el("div", { class: "feed-item" }, [el("span", { text: "Direct Play / Stream / Transcode (HW/SW)" }), el("span", { class: "mono", text: `${plexTel.direct_play ?? 0} / ${plexTel.direct_stream ?? 0} / ${plexTel.hw_transcoding ?? 0} HW · ${plexTel.sw_transcoding ?? 0} SW` })]),
              el("div", { class: "feed-item" }, [el("span", { text: "HW Accel / Errors / Resources" }), el("span", { class: "mono", text: `${plexTel.hw_acceleration_enabled === true ? "Enabled" : plexTel.hw_acceleration_enabled === false ? "Disabled" : "Unknown"} · ${plexTel.playback_errors ?? 0} err${plexTel.mem_mb ? " · " + Math.round(plexTel.mem_mb) + " MB" : ""}${plexTel.gpu_video_util_pct !== null && plexTel.gpu_video_util_pct !== undefined ? " · GPU " + Math.round(plexTel.gpu_video_util_pct) + "%" : ""}` })]),
            ]),
          ]));
        }
        if (mobileRow) {
          cards.push(el("section", { class: "glass-card" }, [
            el("div", { class: "card-head" }, [
              el("h3", { class: "card-title", text: "ASTRA Mobile & Push Health" }),
              statusPill(mobileRow.status, severityKind(mobileRow.status)),
            ]),
            el("div", { class: "feed-list" }, [
              el("div", { class: "feed-item" }, [el("span", { text: "Dispatcher / Feed" }), el("span", { class: "mono", text: mobileTel ? `${mobileTel.dispatcher_status} · ${mobileTel.feed_current ? "current" : "stale"}` : (mobileRow.observations && mobileRow.observations.heartbeat) || "unknown" })]),
              el("div", { class: "feed-item" }, [el("span", { text: "Connected Push Devices" }), el("span", { class: "mono", text: mobileTel ? `${mobileTel.active_subscriptions_count} active (${mobileTel.expired_subscriptions_count} expired)` : "—" })]),
              el("div", { class: "feed-item" }, [el("span", { text: "Last Successful Delivery" }), el("span", { class: "mono", text: mobileTel && mobileTel.last_successful_delivery_at ? fmtRelative(mobileTel.last_successful_delivery_at) : "None yet" })]),
              el("div", { class: "feed-item" }, [el("span", { text: "Errors (1h) / Queue / Deduped" }), el("span", { class: "mono", text: mobileTel ? `${mobileTel.delivery_failures_1h} err · ${mobileTel.queue_depth} queued · ${mobileTel.deduplicated_count} deduped` : "—" })]),
              el("div", { class: "feed-item" }, [el("span", { text: "Active Incidents" }), el("span", { class: "mono", text: `${incSummary.open ?? 0} open (${(incSummary.open_by_severity && incSummary.open_by_severity.critical) || 0} critical)` })]),
            ]),
          ]));
        }
        container.appendChild(el("div", { class: "view-grid-2", style: "margin-bottom:16px" }, cards));
      }

      container.appendChild(el("section", { class: "glass-card" }, [
        el("div", { class: "card-head" }, [
          el("div", {}, [
            el("h3", { class: "card-title", text: "FILES NAS & Media Stack" }),
            el("span", { class: "card-subtitle", text: "Sonarr, Radarr, Prowlarr, qBittorrent/Gluetun, Music Assistant, and Plex" }),
          ]),
        ]),
        infra.length
          ? el("div", { class: "data-table-wrap" }, el("table", { class: "data-table" }, [
              el("thead", {}, el("tr", {}, [
                el("th", { text: "Service" }),
                el("th", { text: "Status" }),
                el("th", { text: "Auth" }),
                el("th", { text: "Details" }),
                el("th", { text: "Checked" }),
              ])),
              el("tbody", {}, infra.map((s) =>
                el("tr", {}, [
                  el("td", { class: "mono", text: s.name }),
                  el("td", {}, statusPill(s.status, severityKind(s.status))),
                  el("td", { class: "mono-muted", text: s.auth || "—" }),
                  el("td", { text: (s.details || []).join(" · ") || "—" }),
                  el("td", { class: "mono-muted", text: fmtRelative(s.checked) }),
                ])
              )),
            ]))
          : el("div", { class: "empty-state", text: "Infrastructure monitor has not reported service rows yet." }),
      ]));
    }
  }

  function renderIntelligence(container) {
    const st = state.status;
    const intel = (st && st.intelligence) || {};
    const perf = (st && st.performance) || [];

    const avgStage = (stageName) => {
      const rows = perf.filter((p) => p.stage === stageName && typeof p.ms === "number");
      return rows.length ? Math.round(rows.reduce((a, b) => a + b.ms, 0) / rows.length) + " ms" : "—";
    };
    const latestInf = perf.find((p) => p.stage === "Inference") || {};
    const timings = latestInf.timings || {};

    container.appendChild(el("div", { class: "hero-strip" }, [
      el("div", {}, [
        el("h2", { class: "hero-heading" }, ["Intelligence ", el("span", { class: "accent", text: "Pipeline" })]),
        el("p", { class: "hero-sub", text: `Model: ${intel.model || "—"} · TTS: ${intel.engine || "—"} (${intel.voice || "—"})` }),
      ]),
      statusPill(intel.primary_available === false ? "Fallback Route" : "ASTRA-2 Primary", intel.primary_available === false ? "warn" : "ok"),
    ]));

    const stages = [
      { num: "01", name: "Wake Word", detail: "Terminal keyword detection", active: false },
      { num: "02", name: "STT (Whisper)", detail: "Avg " + avgStage("Recognition"), active: false },
      { num: "03", name: "Reasoning", detail: `TTFT ${timings.first_token_ms ? Math.round(timings.first_token_ms) + "ms" : "—"} · ${intel.model || "Ollama"}`, active: st && st.activity === "inference" },
      { num: "04", name: "Response", detail: "Avg " + avgStage("Inference"), active: false },
      { num: "05", name: "TTS (Kokoro)", detail: "Avg " + avgStage("Synthesis"), active: st && st.activity === "speech" },
      { num: "06", name: "Playback", detail: "Onset unmeasured", active: false },
    ];

    container.appendChild(el("section", { class: "glass-card" }, [
      el("div", { class: "card-head" }, [el("h3", { class: "card-title", text: "Voice & Reasoning Pipeline" })]),
      el("div", { class: "pipeline-track" }, stages.map((s) =>
        el("div", { class: "pipeline-stage" + (s.active ? " active" : "") }, [
          el("span", { class: "pipeline-num", text: "STAGE " + s.num }),
          el("span", { class: "pipeline-name", text: s.name }),
          el("span", { class: "pipeline-detail", text: s.detail }),
        ])
      )),
    ]));

    container.appendChild(el("section", { class: "glass-card" }, [
      el("div", { class: "card-head" }, [el("h3", { class: "card-title", text: "Recent Inference & Speech Telemetry" })]),
      perf.length
        ? el("div", { class: "data-table-wrap" }, el("table", { class: "data-table" }, [
            el("thead", {}, el("tr", {}, [
              el("th", { text: "Stage" }),
              el("th", { text: "Host" }),
              el("th", { text: "Duration" }),
              el("th", { text: "Terminal / profile" }),
              el("th", { text: "Core timings (ms)" }),
              el("th", { text: "Knowledge selected / policy exclusions" }),
              el("th", { text: "Tokens (In / Out)" }),
              el("th", { text: "When" }),
            ])),
            el("tbody", {}, perf.slice(0, 20).map((p) =>
              el("tr", {}, [
                el("td", { text: [p.stage,p.tool,p.outcome].filter(Boolean).join(" · ") }),
                el("td", { class: "mono", text: p.host || "—" }),
                el("td", { class: "mono", text: Number.isFinite(p.ms) ? p.ms + " ms" : "—" }),
                el("td", { text: [p.terminal,p.profile].filter(Boolean).join(" / ") || "—" }),
                el("td", { text: Object.entries(p.timings || {}).filter(([key]) => key.endsWith("_ms")).map(([key,value]) => key.slice(0,-3).replaceAll("_"," ") + " " + value).join(" · ") || "—" }),
                el("td", { text: [p.timings?.knowledge_selected ?? "—",p.timings?.knowledge_excluded_policy ?? "—"].join(" / ") }),
                el("td", { class: "mono-muted", text: [p.input_tokens ?? "—",p.output_tokens ?? "—"].join(" / ") }),
                el("td", { class: "mono-muted", text: fmtRelative(p.at) }),
              ])
            )),
          ]))
        : el("div", { class: "empty-state", text: "No voice or inference turns recorded in the current window." }),
    ]));
  }

  function renderDevices(container) {
    const terms = (state.status && state.status.terminals) || [];
    const music = (state.status && state.status.music) || {};
    const streamsByTerm = music.active_streams_by_terminal || {};

    container.appendChild(el("div", { class: "hero-strip" }, [
      el("div", {}, [
        el("h2", { class: "hero-heading" }, ["Device ", el("span", { class: "accent", text: "Fleet" })]),
        el("p", { class: "hero-sub", text: "Registered ASTRA Android terminals and satellite endpoints" }),
      ]),
      el("button", { type: "button", class: "btn-secondary btn-sm", text: "Manage Profiles in Personality Lab", onClick: () => navigate("personality") }),
    ]));

    if (!terms.length) {
      container.appendChild(el("div", { class: "glass-card empty-state", text: "No terminals have registered with ASTRA Core yet." }));
      return;
    }

    container.appendChild(el("div", { class: "view-grid-2" }, terms.map((t) =>
      el("section", { class: "glass-card" }, [
        el("div", { class: "card-head" }, [
          el("div", {}, [
            el("h3", { class: "card-title", text: t.name }),
            el("span", { class: "card-subtitle", text: "Profile: " + t.profile }),
          ]),
          statusPill(t.online ? "Online" : "Stale", t.online ? "ok" : "warn"),
        ]),
        el("div", { class: "feed-list" }, [
          el("div", { class: "feed-item" }, [
            el("span", { class: "muted", text: "Last Heartbeat" }),
            el("span", { class: "mono", text: fmtRelative(t.seen) }),
          ]),
          el("div", { class: "feed-item" }, [
            el("span", { class: "muted", text: "Active Music Streams" }),
            el("span", { class: "mono", text: String(streamsByTerm[t.id] || streamsByTerm[t.name] || 0) }),
          ]),
        ]),
      ])
    )));
  }

  function requireAdminBanner(title, desc) {
    return el("div", { class: "lock-banner" }, [
      el("div", {}, [
        el("strong", { text: title || "Administration Session Locked" }),
        el("p", { class: "card-subtitle", text: desc || "Unlock with the ASTRA master password to view or modify protected settings." }),
      ]),
      el("button", { type: "button", class: "btn-primary btn-sm", text: "Unlock Session", onClick: openUnlock }),
    ]);
  }

  function navigate(viewId, opts) {
    const resolved = LEGACY_ROUTES[viewId] || viewId;
    state.view = resolved;
    localStorage.setItem("nexus_view", resolved);
    if (!opts || opts.push !== false) {
      try {
        const u = new URL(window.location.href);
        u.searchParams.set("view", resolved);
        window.history.pushState({ view: resolved }, "", u.pathname + u.search);
      } catch (_) {}
    }
    renderSidebar();
    updateTopbar();
    renderCurrentView(true);
  }

  function renderCurrentView(force) {
    const isLiveView = ["overview", "infrastructure", "intelligence", "devices"].includes(state.view);
    const initialMount = state.dirtyRender;
    if (!force && !initialMount && !isLiveView) return;
    const main = document.getElementById("main-content");
    if (!main) return;
    if (!force && !initialMount && !isLiveView) return;

    // Never disrupt an active form/input interaction during background telemetry polls
    const ae = document.activeElement;
    if (!force && !initialMount && ae && main.contains(ae) && /^(INPUT|TEXTAREA|SELECT)$/.test(ae.tagName)) {
      return;
    }

    const prevWinY = window.scrollY;
    const prevMainTop = main.scrollTop;
    const scrollParent = main.parentElement;
    const prevParentTop = scrollParent ? scrollParent.scrollTop : 0;

    const frag = document.createDocumentFragment();
    const custom = state.views[state.view];
    try {
      if (typeof custom === "function") {
        custom(frag);
      } else if (state.view === "infrastructure") {
        renderInfrastructure(frag);
      } else if (state.view === "intelligence") {
        renderIntelligence(frag);
      } else if (state.view === "devices") {
        renderDevices(frag);
      } else if (state.view === "overview") {
        renderOverview(frag);
      } else {
        frag.appendChild(el("section", { class: "glass-card form-error", role: "alert" }, [
          el("h2", { text: "Route Not Implemented: " + state.view }),
          el("p", { text: "This destination does not have a registered view implementation." }),
          el("button", { type: "button", class: "btn-primary btn-sm", text: "Return to Command Center", onClick: () => navigate("command-center") }),
        ]));
      }
    } catch (renderErr) {
      _sendFrontendReport({
        surface_id: state.view || "unknown",
        widget_id: "view-render",
        kind: "js_error",
        ok: false,
        status: "error",
        message: renderErr && renderErr.message ? renderErr.message : String(renderErr),
      });
      const errFrag = document.createDocumentFragment();
      errFrag.appendChild(el("section", { class: "glass-card form-error", role: "alert" }, [
        el("h2", { text: "Screen Render Error: " + state.view }),
        el("p", { text: renderErr && renderErr.message ? renderErr.message : "An unexpected UI rendering error occurred." }),
        el("div", { style: "display:flex;gap:8px;margin-top:8px" }, [
          el("button", { type: "button", class: "btn-primary btn-sm", text: "Retry Render", onClick: () => renderCurrentView(true) }),
          el("button", { type: "button", class: "btn-ghost btn-sm", text: "Open Reliability", onClick: () => navigate("reliability") }),
        ]),
      ]));
      main.replaceChildren(errFrag);
      state.dirtyRender = false;
      return;
    }
    main.replaceChildren(frag);
    state.dirtyRender = false;

    if (!force && !initialMount) {
      if (scrollParent) scrollParent.scrollTop = prevParentTop;
      main.scrollTop = prevMainTop;
      if (window.scrollY !== prevWinY) window.scrollTo(window.scrollX, prevWinY);
    }
  }

  function mountTerminalIframe(slot) {
    if (!slot) return;
    if (slot.querySelector("iframe")) return;
    const iframe = el("iframe", {
      src: "http://127.0.0.1:8767/?embedded=1",
      class: "terminal-frame",
      title: "ASTRA Remote Terminal",
    });
    slot.appendChild(iframe);
  }

  function toggleDrawer() {
    const drawer = document.getElementById("terminal-drawer");
    const btn = document.getElementById("quick-terminal-btn");
    state.drawerOpen = !state.drawerOpen;
    drawer.hidden = !state.drawerOpen;
    btn.setAttribute("aria-expanded", String(state.drawerOpen));
    if (state.drawerOpen) {
      mountTerminalIframe(document.getElementById("drawer-terminal-slot"));
    }
  }

  function openUnlock() {
    const dlg = document.getElementById("unlock-dialog");
    const err = document.getElementById("unlock-error");
    const pwd = document.getElementById("unlock-password");
    err.hidden = true;
    pwd.value = "";
    dlg.showModal();
    pwd.focus();
    if (typeof requestAnimationFrame === "function") {
      requestAnimationFrame(() => pwd.focus());
    }
  }

  function openModal(title, bodyNode) {
    const dlg = document.getElementById("modal-dialog");
    document.getElementById("modal-title").textContent = title;
    const body = document.getElementById("modal-body");
    body.textContent = "";
    if (bodyNode) body.appendChild(bodyNode);
    dlg.showModal();
  }

  function openPalette() {
    const dlg = document.getElementById("palette-dialog");
    const input = document.getElementById("palette-input");
    input.value = "";
    renderPaletteResults("");
    dlg.showModal();
    input.focus();
  }

  function renderPaletteResults(query) {
    const list = document.getElementById("palette-results");
    list.textContent = "";
    const q = query.trim().toLowerCase();
    const commands = [];
    for (const g of NAV_GROUPS) {
      for (const item of g.items) {
        commands.push({ label: item.label, hint: g.group, action: () => navigate(item.id) });
      }
    }
    commands.push(
      { label: "Toggle Quick Remote Terminal", hint: "Action", action: toggleDrawer },
      { label: state.session.unlocked ? "Lock Admin Session" : "Unlock Admin Session", hint: "Security", action: () => state.session.unlocked ? lockSession() : openUnlock() },
      { label: "Refresh Telemetry Now", hint: "Action", action: () => pollStatus(true) }
    );
    const matches = commands.filter((c) => !q || c.label.toLowerCase().includes(q) || c.hint.toLowerCase().includes(q));
    for (const m of matches) {
      list.appendChild(el("button", {
        type: "button",
        class: "palette-item",
        onClick: () => { document.getElementById("palette-dialog").close(); m.action(); },
      }, [el("span", { text: m.label }), el("span", { class: "mono-muted", text: m.hint })]));
    }
    if (q.length >= 2) {
      api("/nexus-api/search?q=" + encodeURIComponent(q)).then((res) => {
        if (document.getElementById("palette-input").value.trim().toLowerCase() !== q) return;
        for (const item of (res.results || []).slice(0, 12)) {
          list.appendChild(el("button", {
            type: "button",
            class: "palette-item",
            onClick: () => {
              document.getElementById("palette-dialog").close();
              if (item.view === "service-detail" && window.NexusPlatform) window.NexusPlatform.openService(item.param);
              else navigate(item.view);
            },
          }, [el("span", { text: item.label }), el("span", { class: "mono-muted", text: `${item.kind} · ${item.hint}` })]));
        }
      }).catch(() => {});
    }
  }

  async function lockSession() {
    try {
      await api("/nexus-admin/session", { method: "DELETE" });
      setSessionState({ unlocked: false, remaining: 0 });
      toast("Administration session locked.");
      renderSidebar();
      updateTopbar();
      renderCurrentView(true);
    } catch (e) {
      toast(e.message, true);
    }
  }

  async function extendSession() {
    const extBtn = document.getElementById("session-extend-btn");
    if (extBtn) extBtn.disabled = true;
    try {
      const s = await api("/nexus-admin/session/extend", { method: "POST" });
      setSessionState(s);
      toast("Admin session extended — 60:00 remaining.");
    } catch (e) {
      toast(e.message || "Could not extend session — unlock again.", true);
      if (e && e.status === 401) openUnlock();
    } finally {
      if (extBtn) extBtn.disabled = false;
    }
  }

  async function checkSession() {
    try {
      const s = await api("/nexus-admin/session");
      setSessionState(s);
      if (s.unlocked && !state.recovery) {
        state.recovery = await api("/nexus-admin/recovery").catch(() => null);
      }
    } catch (_) {
      setSessionState({ unlocked: false, remaining: 0 });
    }
    renderSidebar();
  }

  function scheduleNextPoll(delayMs) {
    if (state.sync.timerId) {
      clearTimeout(state.sync.timerId);
      state.sync.timerId = null;
    }
    const ms = Math.max(1500, Number(delayMs || state.prefs.pollMs || 5000));
    state.sync.retryAtMs = state.sync.degraded ? (Date.now() + ms) : 0;
    state.sync.timerId = setTimeout(() => {
      state.sync.timerId = null;
      pollStatus(false);
    }, ms);
  }

  async function pollStatus(manual) {
    if (state.sync.inFlight) {
      if (manual) toast("Telemetry resync already in progress…");
      return;
    }
    if (state.sync.timerId) {
      clearTimeout(state.sync.timerId);
      state.sync.timerId = null;
    }
    state.sync.inFlight = true;
    const wasDegraded = state.sync.degraded || state.sync.failures > 0;
    if (wasDegraded || manual) updateTopbar();
    try {
      const [status, aegis] = await Promise.all([
        api("/nexus-api/status", { timeoutMs: 8000 }),
        api("/nexus-api/aegis", { timeoutMs: 8000 }).catch(() => state.aegis),
      ]);
      state.status = status;
      state.aegis = aegis;
      state.sync.failures = 0;
      state.sync.degraded = false;
      state.sync.lastError = "";
      state.sync.lastOkAt = Date.now();
      state.sync.retryAtMs = 0;
      state.sync.inFlight = false;
      const lr = document.getElementById("last-refresh");
      if (lr) lr.textContent = "Synced " + new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
      renderSidebar();
      updateTopbar();
      const mainEl = document.getElementById("main-content");
      const hasErrorCard = Boolean(mainEl && mainEl.querySelector(".form-error"));
      if (wasDegraded) {
        await checkSession();
        renderCurrentView(true);
        toast("Telemetry reconnected.");
      } else {
        renderCurrentView(hasErrorCard);
        const toastBox = document.getElementById("toast");
        if (manual) toast("Telemetry refreshed.");
        else if (toastBox && toastBox.classList.contains("error") && /^Telemetry sync failed/i.test(toastBox.textContent || "")) {
          toast("Ready");
        }
      }
      scheduleNextPoll(Math.max(3000, state.prefs.pollMs));
    } catch (e) {
      state.sync.inFlight = false;
      state.sync.failures += 1;
      state.sync.degraded = true;
      state.sync.lastError = (e && e.message) ? e.message : "Connection unavailable";
      const backoffSteps = [2000, 3000, 5000, 8000, 10000];
      const retryMs = backoffSteps[Math.min(state.sync.failures - 1, backoffSteps.length - 1)];
      scheduleNextPoll(retryMs);
      updateTopbar();
      toast(`Telemetry sync failed (${state.sync.lastError}) — retrying in ${Math.round(retryMs / 1000)}s…`, true);
    }
  }

  function updateClock() {
    const now = new Date();
    const t = document.getElementById("clock-time");
    const d = document.getElementById("clock-date");
    if (t) t.textContent = now.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    if (d) d.textContent = now.toLocaleDateString([], { weekday: "short", month: "short", day: "numeric" });
  }

  function applyPrefs() {
    document.body.dataset.motion = state.prefs.reducedMotion ? "off" : "on";
    document.getElementById("app-shell").classList.toggle("sidebar-compact", state.prefs.compactSidebar);
    const collapseBtn = document.getElementById("sidebar-collapse");
    if (collapseBtn) collapseBtn.setAttribute("aria-expanded", String(!state.prefs.compactSidebar));
  }

  function init() {
    applyPrefs();
    renderSidebar();
    updateTopbar();
    updateClock();
    setInterval(updateClock, 15000);

    document.getElementById("sidebar-collapse").addEventListener("click", () => {
      state.prefs.compactSidebar = !state.prefs.compactSidebar;
      localStorage.setItem("nexus_compact", state.prefs.compactSidebar ? "1" : "0");
      applyPrefs();
    });
    document.getElementById("mobile-menu-btn").addEventListener("click", () => {
      document.getElementById("sidebar").classList.add("mobile-open");
    });
    document.getElementById("sidebar-close-mobile").addEventListener("click", () => {
      document.getElementById("sidebar").classList.remove("mobile-open");
    });
    document.getElementById("open-palette").addEventListener("click", openPalette);
    document.getElementById("palette-close").addEventListener("click", () => document.getElementById("palette-dialog").close());
    document.getElementById("palette-input").addEventListener("input", (e) => renderPaletteResults(e.target.value));

    document.getElementById("session-btn").addEventListener("click", () => {
      if (state.session.unlocked) lockSession(); else openUnlock();
    });
    const sessionExtendBtn = document.getElementById("session-extend-btn");
    if (sessionExtendBtn) {
      sessionExtendBtn.addEventListener("click", () => {
        if (state.session.unlocked) extendSession(); else openUnlock();
      });
    }
    document.getElementById("unlock-close").addEventListener("click", () => document.getElementById("unlock-dialog").close());
    document.getElementById("unlock-cancel").addEventListener("click", () => document.getElementById("unlock-dialog").close());
    document.getElementById("unlock-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const err = document.getElementById("unlock-error");
      const pwd = document.getElementById("unlock-password").value;
      err.hidden = true;
      try {
        const res = await api("/nexus-admin/session", { method: "POST", body: { password: pwd } });
        setSessionState(res);
        document.getElementById("unlock-dialog").close();
        toast("Administration unlocked for 60 minutes.");
        await checkSession();
        renderCurrentView(true);
      } catch (ex) {
        err.textContent = ex.message;
        err.hidden = false;
      }
    });

    document.getElementById("modal-close").addEventListener("click", () => document.getElementById("modal-dialog").close());
    document.getElementById("quick-terminal-btn").addEventListener("click", toggleDrawer);
    document.getElementById("drawer-close").addEventListener("click", toggleDrawer);
    document.getElementById("drawer-open-full").addEventListener("click", () => {
      if (state.drawerOpen) toggleDrawer();
      navigate("terminal");
    });

    const alertsBtn = document.getElementById("alerts-btn");
    const alertsPop = document.getElementById("alerts-popover");
    alertsBtn.addEventListener("click", () => {
      const open = alertsPop.hidden;
      alertsPop.hidden = !open;
      alertsBtn.setAttribute("aria-expanded", String(open));
      if (open) {
        const body = document.getElementById("alerts-popover-body");
        body.textContent = "";
        const alerts = computeAlerts();
        body.appendChild(alerts.length
          ? el("div", { class: "feed-list" }, alerts.map((a) =>
              el("div", { class: "feed-item" }, [
                el("div", { class: "feed-item-main" }, [el("div", { class: "feed-item-title", text: a.title }), el("div", { class: "feed-item-meta", text: a.source })]),
                el("button", { type: "button", class: "btn-ghost btn-sm", text: "Open", onClick: () => { alertsPop.hidden = true; navigate(a.view); } }),
              ])
            ))
          : el("div", { class: "empty-state", text: "All monitored systems clear." }));
      }
    });
    document.getElementById("alerts-view-all").addEventListener("click", () => {
      alertsPop.hidden = true;
      navigate("recovery");
    });

    window.addEventListener("popstate", (e) => {
      const target = (e.state && e.state.view) || new URLSearchParams(window.location.search).get("view") || "command-center";
      navigate(target, { push: false });
    });

    window.addEventListener("keydown", (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        openPalette();
      } else if (e.ctrlKey && e.key === "`") {
        e.preventDefault();
        toggleDrawer();
      }
    });

    window.addEventListener("message", (e) => {
      if (e.origin !== "http://127.0.0.1:8767") return;
      if (e.data === "nexus-terminal-expand") {
        if (state.drawerOpen) toggleDrawer();
        navigate("terminal");
      } else if (e.data === "nexus-terminal-minimize" && state.drawerOpen) {
        toggleDrawer();
      }
    });

    window.addEventListener("error", (ev) => {
      _sendFrontendReport({
        surface_id: state.view || "unknown",
        widget_id: "window",
        kind: "js_error",
        ok: false,
        status: "error",
        message: ev && ev.message ? ev.message : "Uncaught window error",
      });
    });
    window.addEventListener("unhandledrejection", (ev) => {
      const reason = ev && ev.reason;
      _sendFrontendReport({
        surface_id: state.view || "unknown",
        widget_id: "promise",
        kind: "js_error",
        ok: false,
        status: "error",
        message: reason && reason.message ? reason.message : String(reason || "Unhandled rejection"),
      });
    });

    const corePill = document.getElementById("core-status-pill");
    if (corePill) {
      corePill.style.cursor = "pointer";
      corePill.title = "ASTRA Core status (click to resync telemetry now)";
      corePill.addEventListener("click", () => pollStatus(true));
    }
    const lastRefresh = document.getElementById("last-refresh");
    if (lastRefresh) {
      lastRefresh.style.cursor = "pointer";
      lastRefresh.title = "Click to resync telemetry now";
      lastRefresh.addEventListener("click", () => pollStatus(true));
    }

    window.addEventListener("online", () => pollStatus(false));
    document.addEventListener("visibilitychange", () => {
      if (!document.hidden && (state.sync.degraded || (Date.now() - state.sync.lastOkAt) > Math.max(8000, state.prefs.pollMs))) {
        pollStatus(false);
      }
    });
    window.addEventListener("focus", () => {
      if (state.sync.degraded) pollStatus(false);
    });

    checkSession().then(() => pollStatus(true));
    setInterval(() => {
      if (state.session.unlocked) updateSessionUI();
      if (state.sync.degraded) updateTopbar();
    }, 1000);
    setInterval(() => { if (state.session.unlocked && !state.sync.degraded) checkSession(); }, 60000);
  }

  const _knownSurfaceIds = new Set(NAV_GROUPS.flatMap((g) => g.items.map((i) => i.id)));

  window.NEXUS = {
    state,
    el,
    svgEl,
    api,
    toast,
    navigate,
    openUnlock,
    openModal,
    statusPill,
    severityKind,
    meterRow,
    fmtBytes,
    fmtDuration,
    fmtRelative,
    requireAdminBanner,
    mountTerminalIframe,
    applyPrefs,
    checkSession,
    pollStatus,
    renderDevices,
    renderIntelligence,
    reportWidgetHealth,
    registerView(id, fn, meta) {
      state.views[id] = fn;
      if (id && !_knownSurfaceIds.has(id)) {
        _knownSurfaceIds.add(id);
        const m = meta || {};
        fetch("/nexus-api/reliability/register-surface", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            id,
            label: m.label || id,
            group: m.group || "EXTENSIONS",
            endpoints: Array.isArray(m.endpoints) ? m.endpoints : [],
            dependencies: Array.isArray(m.dependencies) ? m.dependencies : ["core-db"],
            freshness_sec: Number(m.freshness_sec || 300),
          }),
          credentials: "same-origin",
        }).catch(() => {});
      }
    },
  };

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
