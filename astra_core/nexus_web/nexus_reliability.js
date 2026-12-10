(function () {
  "use strict";

  const N = () => window.NEXUS;
  let _cache = null;
  let _loading = false;
  let _filterStatus = "all";
  let _activeTab = "surfaces";

  function statusKind(st) {
    if (st === "healthy") return "ok";
    if (st === "degraded" || st === "stale") return "warn";
    if (st === "failed") return "crit";
    return "info";
  }

  async function refreshOverview(root) {
    if (_loading) return;
    _loading = true;
    try {
      _cache = await N().api("/nexus-api/reliability/overview");
    } catch (e) {
      _cache = { error: e.message || "Failed to load reliability overview" };
    } finally {
      _loading = false;
    }
    if (root && N().state.view === "reliability") {
      renderReliability(root, true);
    }
  }

  async function runE2ECheck(root, surfaceId) {
    if (!N().state.session.unlocked) {
      N().openUnlock();
      return;
    }
    try {
      const q = surfaceId ? `?surface_id=${encodeURIComponent(surfaceId)}&auto_repair=true` : "?auto_repair=true";
      const res = await N().api("/nexus-admin/reliability/check" + q, { method: "POST" });
      const repairs = (res.repairs || []).length;
      N().toast(`E2E check complete (${(res.results || []).length} surfaces, ${repairs} repairs triggered).`);
      await refreshOverview(root);
    } catch (e) {
      N().toast("Reliability check failed: " + e.message, true);
    }
  }

  async function repairSurface(root, surfaceId) {
    if (!N().state.session.unlocked) {
      N().openUnlock();
      return;
    }
    try {
      const res = await N().api(`/nexus-admin/reliability/repair/${encodeURIComponent(surfaceId)}`, { method: "POST" });
      const rep = res.repair;
      const st = res.surface && res.surface.status;
      if (rep) {
        N().toast(`Repair ${rep.action} (${rep.status}) -> surface is now ${st || "checked"}.`, !rep.verified);
      } else {
        N().toast(`Re-checked ${surfaceId}: status is ${st || "unknown"}.`);
      }
      await refreshOverview(root);
    } catch (e) {
      N().toast("Repair failed: " + e.message, true);
    }
  }

  function renderSurfacesTab(el, statusPill, fmtRelative, data, root) {
    const surfaces = (data.surfaces || []).filter((s) => _filterStatus === "all" || s.status === _filterStatus);
    const filterBar = el("div", { style: "display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px" }, [
      "all", "healthy", "degraded", "stale", "failed", "unknown"
    ].map((f) => el("button", {
      type: "button",
      class: _filterStatus === f ? "btn-primary btn-sm" : "btn-ghost btn-sm",
      text: f === "all" ? `All (${(data.surfaces || []).length})` : `${f} (${(data.counts || {})[f] || 0})`,
      onClick: () => { _filterStatus = f; renderReliability(root, true); },
    })));

    const table = surfaces.length
      ? el("div", { class: "data-table-wrap" }, el("table", { class: "data-table" }, [
          el("thead", {}, el("tr", {}, [
            el("th", { text: "Surface" }),
            el("th", { text: "Status" }),
            el("th", { text: "Freshness / Last Good" }),
            el("th", { text: "Checks & Dependencies" }),
            el("th", { text: "Failure Summary" }),
            el("th", { text: "Action" }),
          ])),
          el("tbody", {}, surfaces.map((s) => {
            const checks = (s.checks || []);
            const okCount = checks.filter((c) => c.ok).length;
            const failList = checks.filter((c) => !c.ok).map((c) => `${c.check}: ${c.detail}`);
            return el("tr", {}, [
              el("td", {}, [
                el("div", { class: "mono", text: s.label || s.id }),
                el("div", { class: "mono-muted", text: `${s.group} · ${s.id}${s.critical ? " · CRITICAL" : ""}` }),
              ]),
              el("td", {}, [
                statusPill((s.status || "unknown").toUpperCase(), statusKind(s.status)),
                s.consecutive_failures > 0 ? el("div", { class: "mono-muted", text: `${s.consecutive_failures}x fail` }) : null,
              ]),
              el("td", {}, [
                el("div", { class: "mono", text: s.freshness_seconds !== null && s.freshness_seconds !== undefined ? `${s.freshness_seconds}s` : "—" }),
                el("div", { class: "mono-muted", text: s.last_good_at ? `Good ${fmtRelative(s.last_good_at)}` : (s.last_healthy_at ? `OK ${fmtRelative(s.last_healthy_at)}` : "Never") }),
              ]),
              el("td", {}, [
                el("div", { class: "mono", text: checks.length ? `${okCount}/${checks.length} checks OK` : "Pending" }),
                el("div", { class: "mono-muted", text: (s.dependencies || []).join(", ") || "—" }),
              ]),
              el("td", { text: s.failure_summary || (failList.length ? failList.join("; ") : "—") }),
              el("td", {}, [
                el("div", { style: "display:flex;gap:6px;flex-wrap:wrap" }, [
                  el("button", { type: "button", class: "btn-ghost btn-sm", text: "Open", onClick: () => N().navigate(s.id) }),
                  s.status !== "healthy" ? el("button", { type: "button", class: "btn-secondary btn-sm", text: "Repair", onClick: () => repairSurface(root, s.id) }) : null,
                ]),
              ]),
            ]);
          })),
        ]))
      : el("div", { class: "empty-state", text: "No surfaces match the selected filter." });

    return el("section", { class: "glass-card" }, [
      el("div", { class: "card-head" }, [
        el("div", {}, [
          el("h3", { class: "card-title", text: "NEXUS Surface Health Registry" }),
          el("span", { class: "card-subtitle", text: "End-to-end verification of endpoints, collectors, databases, and frontend rendering" }),
        ]),
      ]),
      filterBar,
      table,
    ]);
  }

  function renderCollectorsTab(el, statusPill, fmtRelative, data) {
    const cols = data.collectors || {};
    const plex = cols.plex || {};
    return el("div", { class: "view-grid-2" }, [
      el("section", { class: "glass-card" }, [
        el("div", { class: "card-head" }, [
          el("h3", { class: "card-title", text: "Reliability Guardian Worker" }),
          statusPill(cols.guardian_active ? "Running" : "Stopped", cols.guardian_active ? "ok" : "crit"),
        ]),
        el("div", { class: "feed-list" }, [
          el("div", { class: "feed-item" }, [el("span", { text: "Last Sweep" }), el("span", { class: "mono", text: data.checked_at ? fmtRelative(data.checked_at) : "Pending" })]),
          el("div", { class: "feed-item" }, [el("span", { text: "Registered Surfaces" }), el("span", { class: "mono", text: String(data.total_surfaces || 0) })]),
          el("div", { class: "feed-item" }, [el("span", { text: "Bounded Self-Healing" }), el("span", { class: "mono", text: "300s cooldown · max 3 / 30m" })]),
        ]),
      ]),
      el("section", { class: "glass-card" }, [
        el("div", { class: "card-head" }, [
          el("h3", { class: "card-title", text: "Plex Persistent Collector" }),
          statusPill(plex.status || "unknown", statusKind(plex.status)),
        ]),
        el("div", { class: "feed-list" }, [
          el("div", { class: "feed-item" }, [el("span", { text: "Recorded Sessions (SQLite)" }), el("span", { class: "mono", text: String(plex.total_recorded_sessions ?? "—") })]),
          el("div", { class: "feed-item" }, [el("span", { text: "Last Poll / Last Good" }), el("span", { class: "mono", text: `${(plex.last_attempt_at || plex.last_poll_at) ? fmtRelative(plex.last_attempt_at || plex.last_poll_at) : "—"} / ${(plex.last_success_at || plex.last_good_at) ? fmtRelative(plex.last_success_at || plex.last_good_at) : "—"}` })]),
          el("div", { class: "feed-item" }, [el("span", { text: "History Synced / Consecutive Failures" }), el("span", { class: "mono", text: `${(plex.history_sync_ok || plex.history_synced) ? (plex.last_history_sync_at ? fmtRelative(plex.last_history_sync_at) : "Yes") : "Pending"} · ${plex.consecutive_failures ?? 0}` })]),
          plex.last_error ? el("div", { class: "feed-item" }, [el("span", { text: "Last Error" }), el("span", { class: "mono-muted", text: plex.last_error })]) : null,
        ]),
      ]),
    ]);
  }

  function renderRepairsTab(el, statusPill, fmtRelative, data) {
    const repairs = data.repairs || [];
    return el("section", { class: "glass-card" }, [
      el("div", { class: "card-head" }, [
        el("h3", { class: "card-title", text: "Automated & Operator Repair History" }),
        el("span", { class: "card-subtitle", text: "Every recovery action is bounded, logged, and post-verified" }),
      ]),
      repairs.length
        ? el("div", { class: "data-table-wrap" }, el("table", { class: "data-table" }, [
            el("thead", {}, el("tr", {}, [
              el("th", { text: "When" }),
              el("th", { text: "Surface / Target" }),
              el("th", { text: "Action" }),
              el("th", { text: "Outcome" }),
              el("th", { text: "Summary" }),
            ])),
            el("tbody", {}, repairs.map((r) => el("tr", {}, [
              el("td", { class: "mono-muted", text: fmtRelative(r.created_at) }),
              el("td", {}, [el("div", { class: "mono", text: r.surface_id }), el("div", { class: "mono-muted", text: `${r.target} (${r.actor})` })]),
              el("td", { class: "mono", text: r.action }),
              el("td", {}, statusPill(r.verified ? "VERIFIED" : r.status.toUpperCase(), r.verified ? "ok" : "warn")),
              el("td", { text: r.summary }),
            ]))),
          ]))
        : el("div", { class: "empty-state", text: "No repair actions have been triggered." }),
    ]);
  }

  function renderFrontendTab(el, statusPill, fmtRelative, data) {
    const reports = data.frontend_reports || [];
    return el("section", { class: "glass-card" }, [
      el("div", { class: "card-head" }, [
        el("h3", { class: "card-title", text: "Frontend Exceptions & Widget Telemetry" }),
        el("span", { class: "card-subtitle", text: "Live browser errors, API 5xx failures, and degraded widget states" }),
      ]),
      reports.length
        ? el("div", { class: "data-table-wrap" }, el("table", { class: "data-table" }, [
            el("thead", {}, el("tr", {}, [
              el("th", { text: "When" }),
              el("th", { text: "Surface / Widget" }),
              el("th", { text: "Kind" }),
              el("th", { text: "Status" }),
              el("th", { text: "Details" }),
            ])),
            el("tbody", {}, reports.map((r) => el("tr", {}, [
              el("td", { class: "mono-muted", text: fmtRelative(r.reported_at) }),
              el("td", { class: "mono", text: `${r.surface_id} / ${r.widget_id}` }),
              el("td", { class: "mono-muted", text: r.kind }),
              el("td", {}, statusPill(r.ok ? "OK" : (r.status || "ERROR").toUpperCase(), r.ok ? "ok" : "crit")),
              el("td", { text: `${r.endpoint ? r.endpoint + " — " : ""}${r.message || "—"}` }),
            ]))),
          ]))
        : el("div", { class: "empty-state", text: "No frontend exceptions or widget failures reported." }),
    ]);
  }

  function renderReliability(container, fromRefresh) {
    const { el, statusPill, fmtRelative } = N();
    const isDirectRoot = container && container.id === "main-content";
    const root = isDirectRoot ? container : document.getElementById("main-content");

    if (!fromRefresh && !_cache) {
      refreshOverview(root);
    }

    const frag = isDirectRoot ? document.createDocumentFragment() : container;
    const data = _cache;

    frag.appendChild(el("div", { class: "hero-strip" }, [
      el("div", {}, [
        el("h2", { class: "hero-heading" }, ["NEXUS ", el("span", { class: "accent", text: "Reliability Guardian" })]),
        el("p", { class: "hero-sub", text: data && data.checked_at ? `Last E2E sweep: ${fmtRelative(data.checked_at)} · ${data.total_surfaces || 0} registered surfaces` : "Initializing end-to-end reliability verification…" }),
      ]),
      el("div", { class: "hero-actions" }, [
        el("button", { type: "button", class: "btn-ghost btn-sm", text: "Refresh", onClick: () => refreshOverview(root) }),
        el("button", { type: "button", class: "btn-primary btn-sm", text: "Run E2E Check Now", onClick: () => runE2ECheck(root, "") }),
      ]),
    ]));

    if (!data) {
      frag.appendChild(el("div", { class: "glass-card empty-state", text: "Loading NEXUS Reliability Guardian telemetry…" }));
      if (isDirectRoot) container.replaceChildren(frag);
      return;
    }

    if (data.error) {
      frag.appendChild(el("div", { class: "glass-card form-error", role: "alert", text: "Reliability Guardian unreachable: " + data.error }));
      if (isDirectRoot) container.replaceChildren(frag);
      return;
    }

    const c = data.counts || {};
    frag.appendChild(el("div", { class: "kpi-grid" }, [
      el("div", { class: "glass-card kpi-card" }, [
        el("span", { class: "kpi-label", text: "Reliability Score" }),
        el("div", { class: "kpi-value", text: `${data.score_pct ?? 0}%` }),
        el("div", { class: "kpi-delta", text: `${c.healthy || 0}/${data.total_surfaces || 0} surfaces healthy` }),
      ]),
      el("div", { class: "glass-card kpi-card" }, [
        el("span", { class: "kpi-label", text: "Degraded / Stale" }),
        el("div", { class: "kpi-value", text: String((c.degraded || 0) + (c.stale || 0)) }),
        el("div", { class: "kpi-delta warn", text: `${c.degraded || 0} degraded · ${c.stale || 0} stale` }),
      ]),
      el("div", { class: "glass-card kpi-card" }, [
        el("span", { class: "kpi-label", text: "Failed Surfaces" }),
        el("div", { class: "kpi-value", text: String(c.failed || 0) }),
        el("div", { class: "kpi-delta " + ((c.failed || 0) > 0 ? "crit" : "muted"), text: (c.failed || 0) > 0 ? "Incident escalation active" : "All critical paths clear" }),
      ]),
      el("div", { class: "glass-card kpi-card" }, [
        el("span", { class: "kpi-label", text: "Auto-Repairs (Recent)" }),
        el("div", { class: "kpi-value", text: String((data.repairs || []).length) }),
        el("div", { class: "kpi-delta muted", text: (data.collectors && data.collectors.guardian_active) ? "Guardian loop active" : "Guardian stopped" }),
      ]),
    ]));

    frag.appendChild(el("div", { class: "segmented-bar", role: "tablist", style: "margin-bottom:16px" }, [
      { id: "surfaces", label: "Surfaces" },
      { id: "collectors", label: "Collectors & Workers" },
      { id: "repairs", label: "Repair History" },
      { id: "frontend", label: "Frontend Telemetry" },
    ].map((t) => el("button", {
      type: "button",
      class: "seg-btn",
      role: "tab",
      "aria-selected": _activeTab === t.id ? "true" : "false",
      text: t.label,
      onClick: () => { _activeTab = t.id; renderReliability(root, true); },
    }))));

    if (_activeTab === "surfaces") frag.appendChild(renderSurfacesTab(el, statusPill, fmtRelative, data, root));
    else if (_activeTab === "collectors") frag.appendChild(renderCollectorsTab(el, statusPill, fmtRelative, data));
    else if (_activeTab === "repairs") frag.appendChild(renderRepairsTab(el, statusPill, fmtRelative, data));
    else frag.appendChild(renderFrontendTab(el, statusPill, fmtRelative, data));

    if (isDirectRoot) container.replaceChildren(frag);
  }

  N().registerView("reliability", (frag) => renderReliability(frag, false));
})();
