/* NEXUS Shared Frontend Interaction Framework (Milestone 1)
 * Reusable accessible controls, confirmation dialogs, duplicate prevention,
 * verified-state feedback, and searchable Audit Log view.
 */
(() => {
  "use strict";

  const inflight = new Set();

  function N() {
    return window.NEXUS;
  }

  function el(tag, attrs, ...children) {
    return N().el(tag, attrs, children);
  }

  function genIdemKey(action, target) {
    return `${action}:${target}:${Date.now()}:${Math.random().toString(36).slice(2, 7)}`;
  }

  function riskBadge(tier) {
    const map = {
      read_only: { label: "Read-Only", cls: "badge-tier-read" },
      routine: { label: "Routine", cls: "badge-tier-routine" },
      sensitive: { label: "Sensitive", cls: "badge-tier-sensitive" },
      destructive: { label: "High-Impact", cls: "badge-tier-destructive" },
    };
    const info = map[tier] || map.routine;
    return el("span", { class: `tier-badge ${info.cls}` }, info.label);
  }

  function verifiedBadge(verified, status) {
    const ok = verified || status === "verified" || status === "confirmed" || status === "completed";
    return el(
      "span",
      { class: `verify-badge ${ok ? "verify-ok" : "verify-warn"}`, title: ok ? "State verified" : `Status: ${status || "unverified"}` },
      ok ? "✓ Verified" : (status || "Pending")
    );
  }

  function confirmDialog({ title, description, riskTier = "sensitive", confirmLabel = "Confirm Action", danger = false }) {
    return new Promise((resolve) => {
      const prevFocus = document.activeElement;
      const body = el(
        "div",
        { class: "confirm-body" },
        el("div", { class: "confirm-meta" }, riskBadge(riskTier)),
        el("p", { class: "dialog-desc" }, description || "Confirm this operation?"),
        el(
          "div",
          { class: "dialog-actions" },
          el("button", { type: "button", class: "btn-ghost", id: "act-confirm-cancel" }, "Cancel"),
          el("button", { type: "button", class: danger ? "btn-danger" : "btn-primary", id: "act-confirm-ok" }, confirmLabel)
        )
      );
      N().openModal(title || "Confirm Action", body);
      const dlg = document.getElementById("modal-dialog");
      const okBtn = document.getElementById("act-confirm-ok");
      const cancelBtn = document.getElementById("act-confirm-cancel");
      let settled = false;
      const finish = (val) => {
        if (settled) return;
        settled = true;
        dlg.removeEventListener("close", onClose);
        if (dlg.open) dlg.close();
        if (prevFocus && typeof prevFocus.focus === "function") prevFocus.focus();
        resolve(val);
      };
      const onClose = () => finish(false);
      dlg.addEventListener("close", onClose);
      cancelBtn.addEventListener("click", () => finish(false));
      okBtn.addEventListener("click", () => finish(true));
      requestAnimationFrame(() => okBtn.focus());
    });
  }

  async function execute({
    action,
    target = "",
    params = {},
    confirmed = false,
    confirmTitle = "",
    confirmDesc = "",
    riskTier = "routine",
    buttonEl = null,
    onOptimistic = null,
    onRollback = null,
    actor = "nexus-web",
  }) {
    const lockKey = `${action}:${target}`;
    if (inflight.has(lockKey)) {
      N().toast("Action already in progress for this target.");
      return { ok: false, duplicate: true };
    }

    if (!confirmed && (confirmTitle || confirmDesc)) {
      const ok = await confirmDialog({
        title: confirmTitle || `Confirm ${action}`,
        description: confirmDesc,
        riskTier,
        danger: riskTier === "destructive" || riskTier === "sensitive",
      });
      if (!ok) return { ok: false, cancelled: true };
      confirmed = true;
    }

    inflight.add(lockKey);
    const origText = buttonEl ? buttonEl.textContent : "";
    if (buttonEl) {
      buttonEl.disabled = true;
      buttonEl.setAttribute("aria-busy", "true");
      buttonEl.classList.add("is-loading");
    }
    if (typeof onOptimistic === "function") onOptimistic();

    try {
      const res = await N().api("/nexus-api/actions/execute", {
        method: "POST",
        body: {
          action,
          target,
          params,
          confirmed,
          idempotency_key: genIdemKey(action, target),
          actor,
        },
      });
      N().toast(`${res.verified ? "✓ " : ""}${res.summary || "Action completed"}`);
      return res;
    } catch (err) {
      const code = err?.code || "";
      if (err?.status === 401 || code === "locked") {
        if (typeof onRollback === "function") onRollback();
        N().toast("Admin session required. Unlock NEXUS and retry.");
        N().openUnlock();
        return { ok: false, locked: true, error: err.message };
      }
      if (err?.status === 409 && code === "confirmation_required" && !confirmed) {
        if (typeof onRollback === "function") onRollback();
        inflight.delete(lockKey);
        if (buttonEl) {
          buttonEl.disabled = false;
          buttonEl.removeAttribute("aria-busy");
          buttonEl.classList.remove("is-loading");
        }
        return execute({
          action,
          target,
          params,
          confirmed: false,
          confirmTitle: confirmTitle || "Confirmation Required",
          confirmDesc: err.message || `Confirm '${action}' on '${target}'?`,
          riskTier: "sensitive",
          buttonEl,
          onOptimistic,
          onRollback,
          actor,
        });
      }
      if (typeof onRollback === "function") onRollback();
      N().toast(`Action failed: ${err?.message || "Unknown error"}`);
      return { ok: false, error: err?.message || "Action failed" };
    } finally {
      inflight.delete(lockKey);
      if (buttonEl) {
        buttonEl.disabled = false;
        buttonEl.removeAttribute("aria-busy");
        buttonEl.classList.remove("is-loading");
        if (origText && buttonEl.textContent !== origText && !buttonEl.dataset.keepLabel) {
          buttonEl.textContent = origText;
        }
      }
    }
  }

  function actionButton({ label, ariaLabel, className = "btn-ghost btn-sm", disabled = false, title = "", onClick }) {
    const btn = el(
      "button",
      {
        type: "button",
        class: className,
        "aria-label": ariaLabel || label,
        title: title || ariaLabel || label,
      },
      label
    );
    btn.disabled = !!disabled;
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      if (!btn.disabled && typeof onClick === "function") onClick(btn, e);
    });
    return btn;
  }

  function toggleSwitch({ checked, label, ariaLabel, disabled = false, onToggle }) {
    const btn = el(
      "button",
      {
        type: "button",
        role: "switch",
        class: `apex-switch ${checked ? "is-on" : ""}`,
        "aria-checked": String(!!checked),
        "aria-label": ariaLabel || label || "Toggle",
      },
      el("span", { class: "apex-switch-thumb", "aria-hidden": "true" }),
      el("span", { class: "sr-only" }, checked ? "On" : "Off")
    );
    btn.disabled = !!disabled;
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      if (!btn.disabled && typeof onToggle === "function") onToggle(!checked, btn);
    });
    return btn;
  }

  function rangeSlider({ min = 0, max = 100, step = 1, value = 50, unit = "%", label = "", disabled = false, onCommit }) {
    const out = el("span", { class: "slider-val mono-muted" }, `${value}${unit}`);
    const input = el("input", {
      type: "range",
      class: "apex-range",
      min: String(min),
      max: String(max),
      step: String(step),
      value: String(value),
      "aria-label": label,
      "aria-valuemin": String(min),
      "aria-valuemax": String(max),
      "aria-valuenow": String(value),
    });
    input.disabled = !!disabled;
    let timer = null;
    input.addEventListener("input", () => {
      out.textContent = `${input.value}${unit}`;
      input.setAttribute("aria-valuenow", input.value);
    });
    input.addEventListener("change", () => {
      if (timer) clearTimeout(timer);
      const num = Number(input.value);
      timer = setTimeout(() => {
        if (typeof onCommit === "function") onCommit(num, input);
      }, 60);
    });
    return el(
      "div",
      { class: "slider-control" },
      label ? el("span", { class: "slider-label" }, label) : null,
      input,
      out
    );
  }

  const COLOR_PRESETS = [
    { name: "Warm White", rgb: [255, 224, 178], hex: "#ffe0b2" },
    { name: "Daylight", rgb: [240, 248, 255], hex: "#f0f8ff" },
    { name: "Amber", rgb: [255, 160, 40], hex: "#ffa028" },
    { name: "Coral", rgb: [255, 92, 92], hex: "#ff5c5c" },
    { name: "Cyan", rgb: [56, 189, 248], hex: "#38bdf8" },
    { name: "Indigo", rgb: [129, 140, 248], hex: "#818cf8" },
    { name: "Emerald", rgb: [52, 211, 153], hex: "#34d399" },
    { name: "Magenta", rgb: [244, 114, 182], hex: "#f472b6" },
  ];

  function colorControl({ currentRgb, disabled = false, onColor }) {
    const hexFromRgb = (rgb) =>
      rgb && rgb.length === 3
        ? "#" + rgb.map((c) => Math.max(0, Math.min(255, Number(c))).toString(16).padStart(2, "0")).join("")
        : "#ffffff";
    const picker = el("input", {
      type: "color",
      class: "apex-color-input",
      value: hexFromRgb(currentRgb),
      "aria-label": "Custom RGB light color",
    });
    picker.disabled = !!disabled;
    picker.addEventListener("change", () => {
      const h = picker.value.replace("#", "");
      const rgb = [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)];
      if (typeof onColor === "function") onColor(rgb, picker.value);
    });
    const swatches = COLOR_PRESETS.map((p) => {
      const b = el(
        "button",
        {
          type: "button",
          class: "color-swatch-btn",
          "aria-label": `Set color to ${p.name}`,
          title: p.name,
        },
        el("span", { class: "color-dot", style: `background:${p.hex}`, "aria-hidden": "true" }),
        el("span", { class: "swatch-text" }, p.name)
      );
      b.disabled = !!disabled;
      b.addEventListener("click", (e) => {
        e.stopPropagation();
        picker.value = p.hex;
        if (typeof onColor === "function") onColor(p.rgb, p.name);
      });
      return b;
    });
    return el("div", { class: "color-control-wrap" }, el("div", { class: "color-swatches" }, ...swatches), picker);
  }

  // --- Searchable Audit Log View (upgrades existing "activity" view) ---
  async function renderAuditView(main) {
    const filters = { q: "", category: "", risk_tier: "", status: "", date_from: "", date_to: "" };
    const listWrap = el("div", { class: "audit-list", role: "region", "aria-label": "Audit log entries" });
    const countBadge = el("span", { class: "mono-muted" }, "Loading…");

    const qInput = el("input", { type: "search", class: "apex-input", placeholder: "Search action, target, correlation ID, summary…", "aria-label": "Search audit entries" });
    const catSelect = el("select", { class: "apex-input", "aria-label": "Filter by category" },
      el("option", { value: "" }, "All Categories"),
      el("option", { value: "home" }, "Home Command"),
      el("option", { value: "direct" }, "ASTRA Direct"),
      el("option", { value: "admin" }, "Administration")
    );
    const tierSelect = el("select", { class: "apex-input", "aria-label": "Filter by risk tier" },
      el("option", { value: "" }, "All Risk Tiers"),
      el("option", { value: "routine" }, "Routine"),
      el("option", { value: "sensitive" }, "Sensitive"),
      el("option", { value: "destructive" }, "High-Impact")
    );
    const statusSelect = el("select", { class: "apex-input", "aria-label": "Filter by outcome" },
      el("option", { value: "" }, "All Outcomes"),
      el("option", { value: "ok" }, "Succeeded / Verified"),
      el("option", { value: "failed" }, "Failed / Timeout")
    );
    const dateFrom = el("input", { type: "date", class: "apex-input", "aria-label": "From date" });
    const dateTo = el("input", { type: "date", class: "apex-input", "aria-label": "To date" });
    const refreshBtn = actionButton({ label: "Refresh", className: "btn-primary btn-sm", onClick: () => load() });

    async function load() {
      const qs = new URLSearchParams();
      Object.entries(filters).forEach(([k, v]) => { if (v) qs.set(k, v); });
      qs.set("limit", "120");
      listWrap.textContent = "";
      listWrap.appendChild(el("p", { class: "mono-muted" }, "Loading audit history…"));
      try {
        const data = await N().api(`/nexus-api/audit?${qs.toString()}`);
        const items = data.items || [];
        countBadge.textContent = `${items.length} entries`;
        listWrap.textContent = "";
        if (!items.length) {
          listWrap.appendChild(el("div", { class: "empty-state" }, "No audit entries match the current filters."));
          return;
        }
        items.forEach((row) => {
          const isOk = ["ok", "verified", "completed"].includes(row.status);
          listWrap.appendChild(
            el(
              "article",
              { class: `audit-row glass-card ${isOk ? "" : "audit-row-fail"}` },
              el(
                "div",
                { class: "audit-row-head" },
                el("span", { class: "audit-action mono" }, row.action),
                riskBadge(row.risk_tier),
                verifiedBadge(!!row.verified, row.status),
                el("span", { class: "mono-muted audit-corr", title: "Correlation ID" }, row.correlation_id || ""),
                el("span", { class: "mono-muted audit-ts" }, row.timestamp ? N().fmtRelative(row.timestamp) : "")
              ),
              el(
                "div",
                { class: "audit-row-body" },
                el("span", { class: "audit-summary" }, row.summary || `${row.action} -> ${row.target}`),
                row.error ? el("span", { class: "audit-error", role: "alert" }, row.error) : null
              ),
              el(
                "div",
                { class: "audit-row-meta mono-muted" },
                el("span", {}, `Actor: ${row.actor || "nexus"}`),
                el("span", {}, `Target: ${row.target || "—"}`),
                el("span", {}, `Category: ${row.category || "admin"}`),
                row.duration_ms ? el("span", {}, `${row.duration_ms} ms`) : null
              )
            )
          );
        });
      } catch (err) {
        listWrap.textContent = "";
        listWrap.appendChild(el("p", { class: "form-error", role: "alert" }, err?.message || "Failed to load audit log."));
      }
    }

    let debounce = null;
    qInput.addEventListener("input", () => {
      filters.q = qInput.value.trim();
      clearTimeout(debounce);
      debounce = setTimeout(load, 220);
    });
    catSelect.addEventListener("change", () => { filters.category = catSelect.value; load(); });
    tierSelect.addEventListener("change", () => { filters.risk_tier = tierSelect.value; load(); });
    statusSelect.addEventListener("change", () => { filters.status = statusSelect.value; load(); });
    dateFrom.addEventListener("change", () => { filters.date_from = dateFrom.value; load(); });
    dateTo.addEventListener("change", () => { filters.date_to = dateTo.value; load(); });

    main.appendChild(
      el(
        "section",
        { class: "view-wrap" },
        el(
          "div",
          { class: "view-header" },
          el("div", {}, el("h2", { class: "view-title" }, "Activity & Audit Log"), el("p", { class: "view-sub" }, "Searchable operational history across Home Command, ASTRA Direct, and NEXUS administration. Sensitive payloads are excluded.")),
          el("div", { class: "view-header-actions" }, countBadge, refreshBtn)
        ),
        el(
          "div",
          { class: "audit-filters glass-card" },
          qInput, catSelect, tierSelect, statusSelect, dateFrom, dateTo
        ),
        listWrap
      )
    );
    load();
  }

  window.NEXUSActions = {
    execute,
    confirmDialog,
    actionButton,
    toggleSwitch,
    rangeSlider,
    colorControl,
    riskBadge,
    verifiedBadge,
    renderAuditView,
  };

  window.NexusActions = window.NEXUSActions;
  if (window.NEXUS && typeof window.NEXUS.registerView === "function") {
    window.NEXUS.registerView("activity", renderAuditView);
  }
})();
