/* PROJECT NEXUS — Unified Ecosystem Administration Platform Views (Phases A–D)
 * Command Center (Live Operations), Universal Capability Registry & Service Detail,
 * Plex Monitoring/Analytics/Remote Access, Full Home Assistant Entity Explorer,
 * Unified Secret-Redacted Log Explorer, and Consolidated ASTRA Management Hub.
 */
(() => {
  "use strict";

  let activeServiceId = new URLSearchParams(window.location.search).get("service") || "sonarr";
  let astraHubTab = "direct";
  let plexRange = "30d";
  let logSource = "astra-core";

  function N() { return window.NEXUS; }
  function A() { return window.NexusActions || window.NEXUSActions; }
  function el(tag, attrs, ...children) { return N().el(tag, attrs, children); }

  function openService(serviceId) {
    activeServiceId = serviceId;
    N().navigate("service-detail");
  }

  function openLogsFor(sourceId) {
    if (sourceId) logSource = sourceId;
    N().navigate("logs");
  }

  // =========================================================================
  // 1. COMMAND CENTER (LIVE OPERATIONS — OBSERVE -> INVESTIGATE -> ACT)
  // =========================================================================
  function renderCommandCenter(main) {
    const root = el("section", { class: "view-wrap cc-view" });
    main.appendChild(root);

    async function load() {
      try {
        const d = await N().api("/nexus-api/command-center");
        render(d);
      } catch (err) {
        root.textContent = "";
        root.appendChild(el("div", { class: "glass-card form-error", role: "alert" }, err?.message || "Command Center unavailable."));
      }
    }

    function render(d) {
      root.textContent = "";
      const sc = d.service_counts || {};
      const att = d.requires_attention || [];
      const plex = d.plex || {};
      const hh = d.household || {};
      const tv = d.transfers_vpn || {};
      const dns = d.dns || {};
      const astra = d.astra_summary || {};

      // Top Operational Header
      root.appendChild(
        el("div", { class: "view-header" },
          el("div", {},
            el("h2", { class: "view-title" }, "Ecosystem Command Center"),
            el("p", { class: "view-sub" }, `Live household & infrastructure operations · ${sc.operational || 0}/${sc.total || 0} services operational · ${att.length} requiring attention`)
          ),
          el("div", { class: "view-header-actions" },
            A().actionButton({ label: "Service Registry", className: "btn-ghost btn-sm", onClick: () => N().navigate("service-registry") }),
            A().actionButton({ label: "Unified Logs", className: "btn-ghost btn-sm", onClick: () => N().navigate("logs") }),
            A().actionButton({ label: "Refresh", className: "btn-primary btn-sm", onClick: () => load() })
          )
        )
      );

      // Actionable REQUIRES ATTENTION Banner (OBSERVE -> INVESTIGATE -> ACT)
      if (att.length) {
        root.appendChild(
          el("section", { class: "glass-card cc-attention", "aria-label": "Requires Attention" },
            el("div", { class: "card-head" },
              el("h3", { class: "card-title" }, `Requires Attention (${att.length})`),
              el("span", { class: "pill warn" }, "Actionable")
            ),
            el("div", { class: "feed-list" }, ...att.map((item) =>
              el("div", { class: "feed-item cc-att-row" },
                el("div", { class: "feed-item-main" },
                  el("div", { class: "feed-item-title" }, item.name, " ", N().statusPill(item.status, N().severityKind(item.status))),
                  el("div", { class: "feed-item-meta" }, `${item.host} · ${item.error}`)
                ),
                el("div", { class: "cc-att-actions" },
                  A().actionButton({
                    label: "Investigate",
                    className: "btn-ghost btn-xs",
                    onClick: async () => {
                      const diag = await N().api(`/nexus-api/investigate/${encodeURIComponent(item.service_id)}`);
                      const body = el("div", { class: "view-wrap" },
                        el("div", { class: "feed-list" }, ...(diag.steps || []).map((s) =>
                          el("div", { class: "feed-item" },
                            el("div", { class: "feed-item-main" }, el("div", { class: "feed-item-title" }, s.step), el("div", { class: "feed-item-meta" }, s.detail)),
                            N().statusPill(s.ok ? "OK" : "CHECK", s.ok ? "ok" : "warn")
                          )
                        )),
                        (diag.recommendations || []).length ? el("div", { class: "glass-card" }, el("strong", {}, "Recommended Actions"), ...diag.recommendations.map((r) => el("p", { class: "mono-muted" }, "• " + r))) : null,
                        el("div", { class: "cc-att-actions" },
                          A().actionButton({ label: "Open Service Console →", className: "btn-ghost btn-xs", onClick: () => { document.getElementById("modal-dialog")?.close(); openService(item.service_id); } })
                        )
                      );
                      N().openModal(`Live Diagnostics — ${item.name}`, body);
                    },
                  }),
                  item.log_source ? A().actionButton({ label: "Logs", className: "btn-ghost btn-xs", onClick: () => openLogsFor(item.log_source) }) : null,
                  A().actionButton({
                    label: "Resolve",
                    className: "btn-primary btn-xs",
                    onClick: async () => {
                      try {
                        const res = await N().api(`/nexus-api/resolve/${encodeURIComponent(item.service_id)}`, { method: "POST" });
                        N().toast(`${item.name}: ${res.detail || (res.verified ? "Resolved & verified" : "Action completed")}`, !res.ok);
                        load();
                      } catch (ex) {
                        N().toast(ex?.message || "Unlock admin session to run Resolve.", true);
                      }
                    },
                  })
                )
              )
            ))
          )
        );
      }

      // Live Operations Grid (4 real-time ecosystem pillars)
      const plexSessions = plex.sessions || [];
      const plexErr = plex.status === "error" || plex.status === "not_configured";
      const plexStale = Boolean(plex.stale || plex.cached);
      if (typeof N().reportWidgetHealth === "function") {
        N().reportWidgetHealth("command-center", "plex-card", {
          ok: !plexErr && !plexStale,
          status: plexErr ? "error" : (plexStale ? "stale" : "ok"),
          error: plex.error || "",
          last_good_at: plex.last_good_at || null,
        });
      }
      const plexSub = plexErr
        ? `Monitor error: ${plex.error || plex.status}`
        : plexStale
          ? `Cached (${plex.last_good_at ? "last good " + N().fmtRelative(plex.last_good_at) : "stale"}) · ${plexSessions.length} stream(s)`
          : (plexSessions.length ? `${plexSessions.length} active stream(s)` : "No active playback sessions");
      const plexCard = el("section", { class: "glass-card cc-card" },
        el("div", { class: "card-head" },
          el("div", {}, el("h3", { class: "card-title" }, "Live Entertainment (Plex)"), el("span", { class: "card-subtitle" }, plexSub)),
          el("div", { class: "cc-att-actions" },
            plexStale ? N().statusPill("Cached", "warn") : (plexErr ? N().statusPill("Error", "crit") : null),
            A().actionButton({ label: "Plex Analytics →", className: "btn-ghost btn-xs", onClick: () => N().navigate("plex-monitor") })
          )
        ),
        plexErr && !plexSessions.length
          ? el("div", { class: "form-error", role: "alert" }, `Plex session polling failed: ${plex.error || "Check Plex connectivity."}`)
          : [
              plexStale ? el("div", { class: "lock-banner", style: "margin-bottom:8px;padding:8px 10px" }, `Showing last-known-good Plex data${plex.last_good_at ? " from " + N().fmtRelative(plex.last_good_at) : ""}.${plex.error ? " Error: " + plex.error : ""}`) : null,
              plexSessions.length
                ? el("div", { class: "feed-list" }, ...plexSessions.map((s) =>
                    el("div", { class: "feed-item" },
                      el("div", { class: "feed-item-main" },
                        el("div", { class: "feed-item-title" }, `${s.user} · ${s.grandparent_title ? s.grandparent_title + " — " : ""}${s.title}`),
                        el("div", { class: "feed-item-meta" }, `${s.player} (${(s.location || "lan").toUpperCase()}) · ${s.decision}${s.hw_transcode ? " (HW)" : ""}${s.bandwidth_kbps ? " · " + (s.bandwidth_kbps / 1000).toFixed(1) + " Mbps" : ""} · ${s.progress_pct}%`)
                      ),
                      N().statusPill((s.state || "playing").toUpperCase(), s.state === "playing" ? "ok" : "warn")
                    )
                  ))
                : el("div", { class: "empty-state" }, "Plex is idle. Persistent viewing history collector is active."),
            ]
      );

      const hhSum = hh.summary || {};
      const activeLights = hh.active_lights || [];
      const climate = hh.climate || [];
      const houseCard = el("section", { class: "glass-card cc-card" },
        el("div", { class: "card-head" },
          el("div", {}, el("h3", { class: "card-title" }, "Live Household Activity"), el("span", { class: "card-subtitle" }, `${hhSum.lights_on || 0}/${hhSum.lights_total || 0} lights · ${hhSum.switches_on || 0} switches · ${hh.unavailable_count || 0} unavailable`)),
          el("div", { class: "view-header-actions" },
            A().actionButton({ label: "All Entities", className: "btn-ghost btn-xs", onClick: () => N().navigate("ha-entities") }),
            A().actionButton({ label: "Home Command →", className: "btn-primary btn-xs", onClick: () => N().navigate("home-command") })
          )
        ),
        climate.length
          ? el("div", { class: "cc-climate-strip" }, ...climate.map((c) =>
              el("span", { class: "recent-pill" }, `${c.name}: ${c.current_temp ?? "--"}${c.unit} (target ${c.target_temp ?? "--"}${c.unit}, ${c.state})`)
            ))
          : null,
        activeLights.length
          ? el("div", { class: "cc-light-chips" }, ...activeLights.slice(0, 10).map((lt) =>
              A().actionButton({
                label: `${lt.name}${lt.brightness != null ? ` (${lt.brightness}%)` : ""}`,
                className: "btn-ghost btn-xs",
                title: `${lt.room} — click to turn off`,
                onClick: async (b) => {
                  await A().execute({ action: "home.light.control", target: lt.entity_id, params: { entity_id: lt.entity_id, action: "off" }, buttonEl: b });
                  load();
                },
              })
            ))
          : el("div", { class: "empty-state" }, "All household lights are currently off.")
      );

      const netCard = el("section", { class: "glass-card cc-card" },
        el("div", { class: "card-head" },
          el("h3", { class: "card-title" }, "Transfers, VPN & DNS"),
          A().actionButton({ label: "DNS & Protection →", className: "btn-ghost btn-xs", onClick: () => { N().state.infraHost = "dns"; N().navigate("infrastructure"); } })
        ),
        el("div", { class: "feed-list" },
          el("div", { class: "feed-item" },
            el("div", { class: "feed-item-main" }, el("div", { class: "feed-item-title" }, "Gluetun VPN (PIA)"), el("div", { class: "feed-item-meta" }, (tv.gluetun_details || []).join(" · ") || "FILES container")),
            el("div", { class: "cc-att-actions" }, N().statusPill(tv.gluetun_status || "unknown", N().severityKind(tv.gluetun_status)), A().actionButton({ label: "Inspect", className: "btn-ghost btn-xs", onClick: () => openService("gluetun") }))
          ),
          el("div", { class: "feed-item" },
            el("div", { class: "feed-item-main" }, el("div", { class: "feed-item-title" }, "qBittorrent"), el("div", { class: "feed-item-meta" }, (tv.qbittorrent_details || []).join(" · ") || "VPN-isolated")),
            el("div", { class: "cc-att-actions" }, N().statusPill(tv.qbittorrent_status || "unknown", N().severityKind(tv.qbittorrent_status)), A().actionButton({ label: "Inspect", className: "btn-ghost btn-xs", onClick: () => openService("qbittorrent") }))
          ),
          el("div", { class: "feed-item" },
            el("div", { class: "feed-item-main" }, el("div", { class: "feed-item-title" }, "AdGuard Redundant DNS"), el("div", { class: "feed-item-meta" }, `${dns.total_queries ?? "—"} queries · ${dns.blocked_pct ?? "—"}% blocked · Sync ${dns.sync_ok ? "OK" : "Check"}`)),
            N().statusPill(dns.redundancy || "unknown", dns.redundancy === "redundant" ? "ok" : "warn")
          )
        )
      );

      const terms = astra.terminals || [];
      const astraCard = el("section", { class: "glass-card cc-card" },
        el("div", { class: "card-head" },
          el("h3", { class: "card-title" }, "ASTRA Ecosystem Summary"),
          A().actionButton({ label: "ASTRA Workspace →", className: "btn-ghost btn-xs", onClick: () => N().navigate("astra-hub") })
        ),
        el("div", { class: "feed-list" },
          el("div", { class: "feed-item" }, el("span", {}, "Terminals Online"), el("span", { class: "mono" }, `${terms.filter((t) => t.online).length}/${terms.length} (${terms.map((t) => t.name).join(", ") || "None"})`)),
          el("div", { class: "feed-item" }, el("span", {}, "Inference Node & Model"), el("span", { class: "mono" }, `${astra.active_node || "primary"} · ${astra.model || "—"}`)),
          el("div", { class: "feed-item" }, el("span", {}, "Quick Access"),
            el("div", { class: "cc-att-actions" },
              A().actionButton({ label: "ASTRA Direct", className: "btn-primary btn-xs", onClick: () => { astraHubTab = "direct"; N().navigate("astra-hub"); } }),
              A().actionButton({ label: "Backups", className: "btn-ghost btn-xs", onClick: () => N().navigate("backup") })
            )
          )
        )
      );

      root.appendChild(el("div", { class: "view-grid-2" }, plexCard, houseCard, netCard, astraCard));

      // Unified Ecosystem Activity Timeline
      const tl = d.timeline || [];
      root.appendChild(
        el("section", { class: "glass-card" },
          el("div", { class: "card-head" },
            el("h3", { class: "card-title" }, "Unified Activity Timeline"),
            A().actionButton({ label: "Full Audit Log →", className: "btn-ghost btn-xs", onClick: () => N().navigate("activity") })
          ),
          tl.length
            ? el("div", { class: "feed-list" }, ...tl.slice(0, 8).map((row) =>
                el("div", { class: "feed-item" },
                  el("div", { class: "feed-item-main" },
                    el("div", { class: "feed-item-title" }, row.summary || row.action),
                    el("div", { class: "feed-item-meta" }, `${row.actor} · ${row.target} · ${row.timestamp ? N().fmtRelative(row.timestamp) : ""}`)
                  ),
                  A().riskBadge(row.risk_tier)
                )
              ))
            : el("div", { class: "empty-state" }, "No recent operational actions recorded.")
        )
      );
    }

    load();
  }

  // =========================================================================
  // 2. UNIVERSAL CAPABILITY REGISTRY & 12-DIMENSION COVERAGE MATRIX
  // =========================================================================
  function renderServiceRegistry(main) {
    const root = el("section", { class: "view-wrap" });
    main.appendChild(root);

    const DIM_LABELS = {
      live_monitoring: "Live Monitoring",
      control: "Application & Lifecycle Control",
      logs: "Searchable Redacted Logs",
      diagnostics: "Diagnostics & Dependency Checks",
      recovery: "Recovery & Autonomy Integration",
      backup: "Backup Coverage",
    };

    async function load() {
      const [data, auditData] = await Promise.all([
        N().api("/nexus-api/registry"),
        N().api("/nexus-api/capabilities/audit").catch(() => ({ services: [] })),
      ]);
      const svcs = data.services || [];
      const auditMap = new Map((auditData.services || []).map((a) => [a.id, a]));
      root.textContent = "";
      root.appendChild(
        el("div", { class: "view-header" },
          el("div", {}, el("h2", { class: "view-title" }, "Universal Capability Registry"), el("p", { class: "view-sub" }, `${svcs.length} managed services across ASTRA-CORE, ASTRA-2, and FILES · Click any indicator dot (● ◐ ○) to inspect capabilities & limitations`)),
          A().actionButton({ label: "Refresh", className: "btn-primary btn-sm", onClick: load })
        )
      );

      const dims = ["live_monitoring", "control", "logs", "diagnostics", "recovery", "backup"];

      function openIndicatorModal(svc, dimKey) {
        const val = svc.coverage?.[dimKey] || "missing";
        const audit = auditMap.get(svc.id) || {};
        const lims = [...new Set([...(svc.limitations || []), ...(audit.unsupported_gaps || [])])];
        const body = el("div", { class: "view-wrap" },
          el("div", { class: "feed-item" },
            el("div", { class: "feed-item-main" },
              el("div", { class: "feed-item-title" }, `${DIM_LABELS[dimKey] || dimKey}: ${val.toUpperCase()}`),
              el("div", { class: "feed-item-meta" }, `${svc.host} (${svc.host_ip}) · Status: ${svc.status} · Auto-recovery: ${audit.auto_recovery_eligible ? "Eligible" : "Operator-only"}`)
            ),
            N().statusPill(val.toUpperCase(), val === "full" ? "ok" : val === "partial" ? "warn" : "crit")
          ),
          (audit.executable_controls || []).length
            ? el("div", { class: "glass-card" },
                el("strong", {}, "Implemented Controls"),
                el("div", { class: "feed-list" }, ...audit.executable_controls.map((c) => el("div", { class: "feed-item" }, el("span", { class: "mono" }, c))))
              )
            : null,
          (audit.read_only_capabilities || []).length
            ? el("div", { class: "glass-card" },
                el("strong", {}, "Monitoring, Logs & Diagnostics"),
                el("div", { class: "feed-list" }, ...audit.read_only_capabilities.map((c) => el("div", { class: "feed-item" }, el("span", { class: "mono-muted" }, c))))
              )
            : null,
          lims.length
            ? el("div", { class: "glass-card" },
                el("strong", {}, "Genuine API / Platform Limitations"),
                el("div", { class: "feed-list" }, ...lims.map((l) => el("div", { class: "feed-item" }, el("span", { class: "mono-muted" }, "• " + l))))
              )
            : null,
          el("div", { class: "cc-att-actions" },
            A().actionButton({ label: "Open Service Console →", className: "btn-primary btn-xs", onClick: () => { document.getElementById("modal-dialog")?.close(); openService(svc.id); } }),
            svc.log_source ? A().actionButton({ label: "Open Logs", className: "btn-ghost btn-xs", onClick: () => { document.getElementById("modal-dialog")?.close(); openLogsFor(svc.log_source); } }) : null
          )
        );
        N().openModal(`${svc.name} — ${DIM_LABELS[dimKey] || dimKey}`, body);
      }

      const dimPill = (svc, dimKey) => {
        const v = svc.coverage?.[dimKey] || "missing";
        return el("button", {
          type: "button",
          class: `cov-dot cov-${v}`,
          title: `${DIM_LABELS[dimKey] || dimKey}: ${v} (click for details)`,
          "aria-label": `${svc.name} ${DIM_LABELS[dimKey] || dimKey}: ${v}`,
          onClick: () => openIndicatorModal(svc, dimKey),
        }, v === "full" ? "●" : v === "partial" ? "◐" : "○");
      };

      root.appendChild(
        el("section", { class: "glass-card data-table-wrap" },
          el("table", { class: "data-table" },
            el("thead", {}, el("tr", {},
              el("th", {}, "Service"), el("th", {}, "Host"), el("th", {}, "Status"),
              el("th", {}, "Mon"), el("th", {}, "Ctrl"), el("th", {}, "Logs"), el("th", {}, "Diag"), el("th", {}, "Recov"), el("th", {}, "Backup"),
              el("th", {}, "Action")
            )),
            el("tbody", {}, ...svcs.map((s) =>
              el("tr", {},
                el("td", {}, el("strong", {}, s.name), el("div", { class: "mono-muted" }, `${s.category} · ${s.type}`)),
                el("td", { class: "mono-muted" }, s.host),
                el("td", {}, N().statusPill(s.status, N().severityKind(s.status))),
                ...dims.map((k) => el("td", { class: "cov-cell" }, dimPill(s, k))),
                el("td", {}, A().actionButton({ label: "Inspect →", className: "btn-ghost btn-xs", onClick: () => openService(s.id) }))
              )
            ))
          )
        )
      );
    }
    load();
  }

  // =========================================================================
  // 3. UNIVERSAL SERVICE DETAIL (OBSERVE -> INVESTIGATE -> DIAGNOSE -> ACT -> VERIFY)
  // =========================================================================
  function renderServiceDetail(main) {
    const root = el("section", { class: "view-wrap" });
    main.appendChild(root);

    async function load() {
      root.textContent = "";
      try {
        const d = await N().api(`/nexus-api/service/${encodeURIComponent(activeServiceId)}`);
        const s = d.service;
        const deps = d.dependencies || [];
        const dependents = d.dependents || [];

        root.appendChild(
          el("div", { class: "view-header" },
            el("div", {},
              el("h2", { class: "view-title" }, s.name, " ", N().statusPill(s.status, N().severityKind(s.status))),
              el("p", { class: "view-sub" }, `${s.host} (${s.host_ip}) · ${s.type}${s.port ? ` :${s.port}` : ""} · Backup: ${s.backup_covered ? "Covered (age-encrypted)" : "Not yet in CORE backup"}`)
            ),
            el("div", { class: "view-header-actions" },
              A().actionButton({ label: "← Registry", className: "btn-ghost btn-sm", onClick: () => N().navigate("service-registry") }),
              d.log_source ? A().actionButton({ label: "Open Logs", className: "btn-ghost btn-sm", onClick: () => openLogsFor(d.log_source) }) : null,
              A().actionButton({
                label: "Status", className: "btn-ghost btn-sm",
                onClick: async (b) => { await A().execute({ action: "service.lifecycle", target: s.id, params: { service_id: s.id, operation: "status" }, confirmTitle: `Check ${s.name} Status`, confirmDesc: `Run scoped status check on ${s.host}?`, riskTier: "sensitive", buttonEl: b }); load(); },
              }),
              A().actionButton({
                label: "Restart", className: "btn-secondary btn-sm",
                onClick: async (b) => { await A().execute({ action: "service.lifecycle", target: s.id, params: { service_id: s.id, operation: "restart" }, confirmTitle: `Restart ${s.name}?`, confirmDesc: `Execute scoped restart on ${s.host}? Dependencies: ${(s.dependencies || []).join(", ") || "none"}.`, riskTier: "sensitive", buttonEl: b }); load(); },
              }),
              A().actionButton({
                label: "Run Recovery", className: "btn-primary btn-sm",
                onClick: async (b) => { await A().execute({ action: "recovery.execute", target: s.id, params: { service_id: s.id, procedure: "auto" }, confirmTitle: `Run Dependency-Aware Recovery for ${s.name}?`, confirmDesc: `Execute verified corrective recovery on ${s.host}?`, riskTier: "sensitive", buttonEl: b }); load(); },
              })
            )
          )
        );

        // Details & Active Incidents
        const overviewCard = el("section", { class: "glass-card" },
          el("div", { class: "card-head" }, el("h3", { class: "card-title" }, "Live Application Health & Observations")),
          el("div", { class: "feed-list" },
            ...((s.details || []).length ? s.details.map((txt) => el("div", { class: "feed-item" }, el("span", {}, txt))) : [el("div", { class: "feed-item" }, el("span", { class: "mono-muted" }, "No warning messages reported."))]),
            el("div", { class: "feed-item" }, el("span", { class: "mono-muted" }, "Last Checked"), el("span", { class: "mono" }, s.checked ? N().fmtRelative(s.checked) : "Live"))
          )
        );

        // Dependencies & Dependents
        const depCard = el("section", { class: "glass-card" },
          el("div", { class: "card-head" }, el("h3", { class: "card-title" }, "Dependency Graph")),
          el("h4", { class: "detail-subhead" }, "Depends On"),
          deps.length
            ? el("div", { class: "quick-chips" }, ...deps.map((dp) => A().actionButton({ label: `${dp.name} (${dp.status})`, className: "btn-ghost btn-xs", onClick: () => openService(dp.id) })))
            : el("p", { class: "mono-muted" }, "No upstream service dependencies."),
          el("h4", { class: "detail-subhead" }, "Required By"),
          dependents.length
            ? el("div", { class: "quick-chips" }, ...dependents.map((dp) => A().actionButton({ label: `${dp.name} (${dp.status})`, className: "btn-ghost btn-xs", onClick: () => openService(dp.id) })))
            : el("p", { class: "mono-muted" }, "No downstream dependents.")
        );

        root.appendChild(el("div", { class: "view-grid-2" }, overviewCard, depCard));

        // Inline Redacted Logs Preview
        if (d.log_source) {
          const logData = await N().api(`/nexus-api/logs?source=${encodeURIComponent(d.log_source)}&lines=30`).catch(() => null);
          root.appendChild(
            el("section", { class: "glass-card" },
              el("div", { class: "card-head" },
                el("h3", { class: "card-title" }, `Recent Redacted Logs (${d.log_source})`),
                A().actionButton({ label: "Full Log Explorer →", className: "btn-ghost btn-xs", onClick: () => openLogsFor(d.log_source) })
              ),
              logData && (logData.entries || []).length
                ? el("pre", { class: "log-pre" }, logData.entries.slice(-20).map((e) => e.line).join("\n"))
                : el("div", { class: "empty-state" }, logData?.error || "No recent log lines available for this source.")
            )
          );
        }
      } catch (err) {
        root.appendChild(el("div", { class: "glass-card form-error" }, err?.message || "Failed to load service detail."));
      }
    }
    load();
  }

  // =========================================================================
  // 4. PLEX MONITORING, VIEWING ANALYTICS & REMOTE ACCESS DIAGNOSTICS
  // =========================================================================
  function renderPlexMonitor(main) {
    const root = el("section", { class: "view-wrap" });
    const headerSlot = el("div", {});
    const kpiSlot = el("div", {});
    const liveSlot = el("div", {});
    const remSlot = el("div", {});
    const libSlot = el("div", {});
    const userSlot = el("div", {});
    const transSlot = el("div", {});
    const acctSlot = el("div", {});
    const historySlot = el("div", { class: "view-wrap" });
    const errorSlot = el("div", {});
    root.append(
      errorSlot,
      headerSlot,
      kpiSlot,
      el("div", { class: "view-grid-2" }, liveSlot, remSlot),
      el("div", { class: "view-grid-2" }, libSlot, userSlot),
      el("div", { class: "view-grid-2" }, transSlot, acctSlot),
      historySlot
    );
    main.appendChild(root);

    let activeHistoryUser = "";

    const fmtDur = (sec) => {
      const s = Math.max(0, Number(sec) || 0);
      const h = Math.floor(s / 3600);
      const m = Math.floor((s % 3600) / 60);
      return h ? `${h}h ${m}m` : `${m}m`;
    };

    async function openUserHistory(userName, shouldScroll) {
      activeHistoryUser = userName;
      if (shouldScroll) {
        historySlot.replaceChildren(el("div", { class: "glass-card mono-muted" }, `Loading watch history for ${userName}…`));
      }
      try {
        const uh = await N().api(`/nexus-api/plex/user-history?user=${encodeURIComponent(userName)}&range=${encodeURIComponent(plexRange)}&limit=150`);
        if (activeHistoryUser !== userName) return;
        const us = uh.summary || {};
        const items = uh.history || [];
        historySlot.replaceChildren(
          el("section", { class: "glass-card", style: "border-color:rgba(56,189,248,0.45)" },
            el("div", { class: "card-head" },
              el("div", {},
                el("h3", { class: "card-title" }, `Watch History — ${userName} (${items.length} sessions)`),
                el("span", { class: "card-subtitle" },
                  `${us.watch_hours || 0}h watched · ${us.session_hours || 0}h total session time · ${us.movies || 0} movies · ${us.episodes || 0} episodes`
                  + ((us.locations || []).length ? ` · Locations: ${us.locations.join(", ")}` : "")
                  + ((us.unique_ips || []).length ? ` · IPs: ${us.unique_ips.join(", ")}` : ""))
              ),
              A().actionButton({ label: "Close", className: "btn-ghost btn-xs", onClick: () => { activeHistoryUser = ""; historySlot.replaceChildren(); } })
            ),
            items.length
              ? el("div", { class: "data-table-wrap" },
                  el("table", { class: "data-table" },
                    el("thead", {}, el("tr", {},
                      el("th", {}, "Date"), el("th", {}, "Watched"), el("th", {}, "Progress"),
                      el("th", {}, "Session"), el("th", {}, "IP & Location"), el("th", {}, "Device & Stream")
                    )),
                    el("tbody", {}, ...items.map((h) =>
                      el("tr", {},
                        el("td", { class: "mono-muted", style: "white-space:nowrap" }, new Date(h.started_at).toLocaleString()),
                        el("td", {}, el("strong", {}, h.display_title || h.title), el("div", { class: "mono-muted", style: "font-size:0.74rem" }, `${h.media_type} · ${h.source}`)),
                        el("td", {},
                          el("div", { class: "mono" }, `${h.progress_pct}% (${fmtDur(h.watch_seconds)} / ${fmtDur(h.duration_seconds)})`),
                          el("div", { style: "height:5px;background:rgba(148,163,184,0.25);border-radius:3px;overflow:hidden;margin-top:3px;width:96px" },
                            el("div", { style: `height:100%;width:${Math.min(100, h.progress_pct || 0)}%;background:${h.completed ? "#34d399" : "#38bdf8"}` })
                          )
                        ),
                        el("td", { class: "mono-muted" }, fmtDur(h.session_length_seconds || h.watch_seconds)),
                        el("td", {},
                          el("div", { class: "mono", style: "font-size:0.78rem" }, h.ip_address || (h.location ? h.location.toUpperCase() : "—")),
                          el("div", { class: "mono-muted", style: "font-size:0.73rem" }, h.geo_location || "—")
                        ),
                        el("td", { class: "mono-muted", style: "font-size:0.76rem" },
                          `${h.player || "—"}${h.platform ? " (" + h.platform + ")" : ""}`,
                          el("div", {}, `${h.decision || "—"}${h.hw_transcode ? " HW" : ""}${h.video_resolution ? " · " + h.video_resolution : ""}`)
                        )
                      )
                    ))
                  )
                )
              : el("div", { class: "empty-state" }, "No watch sessions recorded for this user in the selected range.")
          )
        );
        if (shouldScroll) historySlot.scrollIntoView({ behavior: "smooth", block: "nearest" });
      } catch (err) {
        if (shouldScroll) {
          historySlot.replaceChildren(el("div", { class: "glass-card form-error" }, err?.message || "Failed to load user history."));
        }
      }
    }

    async function load(isBackground) {
      const prevWinY = window.scrollY;
      const mc = document.getElementById("main-content");
      const prevMcTop = mc ? mc.scrollTop : 0;
      const captureErr = (name) => (err) => ({ status: "error", error: `${name}: ${err?.message || "request failed"}`, _http_failed: true });
      try {
        const [sess, rem, ana, libs, tdiag, usersRes] = await Promise.all([
          N().api("/nexus-api/plex/sessions").catch(captureErr("sessions")),
          N().api("/nexus-api/plex/remote-access").catch(captureErr("remote-access")),
          N().api(`/nexus-api/plex/analytics?range=${encodeURIComponent(plexRange)}`).catch(captureErr("analytics")),
          N().api("/nexus-api/plex/libraries").catch(captureErr("libraries")),
          N().api("/nexus-api/plex/transcode-diagnostics").catch(captureErr("transcode-diagnostics")),
          N().api("/nexus-api/plex/users").catch(captureErr("users")),
        ]);

        const issues = [];
        for (const [label, res] of [["Sessions", sess], ["Remote Access", rem], ["Analytics", ana], ["Libraries", libs], ["Transcode", tdiag], ["Users", usersRes]]) {
          if (!res) continue;
          if (res.status === "error" || res.status === "not_configured") {
            issues.push(`${label}: ${res.error || res.status}`);
          } else if (res.stale || res.cached) {
            issues.push(`${label}: showing cached data${res.last_good_at ? " from " + N().fmtRelative(res.last_good_at) : ""}${res.error ? " (" + res.error + ")" : ""}`);
          }
        }
        if (issues.length) {
          errorSlot.replaceChildren(
            el("div", { class: "glass-card lock-banner", role: "alert" },
              el("div", {},
                el("strong", {}, "Plex Data Freshness / Connectivity Notice"),
                el("div", { class: "mono-muted", style: "margin-top:4px" }, issues.join(" · "))
              )
            )
          );
        } else {
          errorSlot.replaceChildren();
        }
        if (typeof N().reportWidgetHealth === "function") {
          const hasHardErr = [sess, rem, ana, libs].some((r) => !r || r.status === "error" || r.status === "not_configured");
          const hasStale = [sess, rem, ana, libs, tdiag, usersRes].some((r) => r && (r.stale || r.cached));
          N().reportWidgetHealth("plex-monitor", "plex-dashboard", {
            ok: !hasHardErr && !hasStale,
            status: hasHardErr ? "error" : (hasStale ? "stale" : "ok"),
            error: issues.join("; "),
            last_good_at: sess?.last_good_at || ana?.last_good_at || null,
          });
        }
        render(sess, rem, ana, libs, tdiag, usersRes);
        if (isBackground) {
          if (mc) mc.scrollTop = prevMcTop;
          if (window.scrollY !== prevWinY) window.scrollTo(window.scrollX, prevWinY);
        }
      } catch (err) {
        errorSlot.replaceChildren(el("div", { class: "glass-card form-error", role: "alert" }, err?.message || "Plex monitoring unavailable."));
        if (typeof N().reportWidgetHealth === "function") {
          N().reportWidgetHealth("plex-monitor", "plex-dashboard", { ok: false, status: "error", error: err?.message || "Plex monitoring unavailable" });
        }
      }
    }

    function render(sess, rem, ana, libs, tdiag, usersRes) {
      const sum = ana.summary || {};
      const sessions = sess.sessions || [];
      const remOk = rem.remote_access_status === "accessible";
      const anaErr = ana.status === "error";
      const collStatus = ana.collector_status?.status || "unknown";

      headerSlot.replaceChildren(
        el("div", { class: "view-header" },
          el("div", {},
            el("h2", { class: "view-title" }, "Plex Monitoring & Analytics"),
            el("p", { class: "view-sub" }, `ASTRA-CORE (192.168.68.85:32400) · v${rem.server_version || "—"} · Collector: ${collStatus} · Earliest recorded session: ${ana.earliest_recorded_at ? N().fmtRelative(ana.earliest_recorded_at) : (anaErr ? "Database error" : "Collector active — awaiting first playback")}`)
          ),
          el("div", { class: "view-header-actions" },
            ...["24h", "7d", "30d", "all"].map((r) =>
              A().actionButton({
                label: r.toUpperCase(),
                className: `btn-xs ${plexRange === r ? "btn-primary" : "btn-ghost"}`,
                onClick: () => {
                  plexRange = r;
                  load(false);
                  if (activeHistoryUser) openUserHistory(activeHistoryUser, false);
                },
              })
            ),
            A().actionButton({ label: "Refresh", className: "btn-ghost btn-sm", onClick: () => load(false) })
          )
        )
      );

      kpiSlot.replaceChildren(
        el("div", { class: "home-kpi-strip" },
          el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "Active Streams"), el("strong", { class: "kpi-val" }, String(sessions.length))),
          el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, `Plays (${plexRange})`), el("strong", { class: "kpi-val" }, String(sum.plays || 0))),
          el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "Watch Hours"), el("strong", { class: "kpi-val" }, `${sum.watch_hours || 0} h`)),
          el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "Direct / Transcode"), el("strong", { class: "kpi-val" }, `${sum.direct_play || 0} / ${sum.transcodes || 0}`)),
          el("div", { class: `kpi-mini glass-card ${remOk ? "" : "kpi-warn"}` }, el("span", { class: "kpi-label" }, "Remote Access"), el("strong", { class: "kpi-val" }, remOk ? "Accessible" : (rem.remote_access_status || "Check")))
        )
      );

      const sessErr = sess.status === "error" || sess.status === "not_configured";
      const ts = sess.transcode_stats || {};
      const liveSub = sessions.length
        ? `${ts.direct_play || 0} Direct Play · ${ts.direct_stream || 0} Direct Stream · ${ts.hw_transcoding || 0} HW / ${ts.sw_transcoding || 0} SW Transcode${ts.total_bandwidth_kbps ? ` · ${(ts.total_bandwidth_kbps / 1000).toFixed(1)} Mbps` : ""}`
        : (sessErr ? `Error: ${sess.error || sess.status}` : "Auto-refreshing every 30s");

      liveSlot.replaceChildren(
        el("section", { class: "glass-card" },
          el("div", { class: "card-head" },
            el("div", {}, el("h3", { class: "card-title" }, "Live Playback Sessions"), el("span", { class: "card-subtitle" }, liveSub)),
            N().statusPill(sessErr ? "Error" : (sessions.length ? `${sessions.length} Active` : "Idle"), sessErr ? "crit" : (sessions.length ? "ok" : "info"))
          ),
          sessErr
            ? el("div", { class: "form-error", role: "alert" }, `Failed to poll Plex /status/sessions: ${sess.error || "Unknown error"}`)
            : sessions.length
              ? el("div", { class: "feed-list" }, ...sessions.map((s) =>
                  el("div", { class: "feed-item" },
                    el("div", { class: "feed-item-main" },
                      el("div", { class: "feed-item-title" }, `${s.user} — ${s.grandparent_title ? s.grandparent_title + " · " : ""}${s.title}`),
                      el("div", { class: "feed-item-meta" },
                        `${s.player}${s.platform ? " (" + s.platform + ")" : ""} · ${s.location.toUpperCase()}${s.address ? " " + s.address : ""} · ${s.video_resolution} ${s.video_codec}/${s.audio_codec} · ${s.decision}${s.hw_transcode ? " (HW VA-API)" : ""}${s.transcode_speed ? " " + s.transcode_speed + "x" : ""}${s.transcode_throttled ? " throttled" : ""}${s.bandwidth_kbps ? " · " + (s.bandwidth_kbps / 1000).toFixed(1) + " Mbps" : ""} · ${s.progress_pct}%`)
                    ),
                    el("div", { class: "cc-att-actions" },
                      N().statusPill(s.state.toUpperCase(), s.state === "playing" ? "ok" : "warn"),
                      A().actionButton({
                        label: "Terminate",
                        className: "btn-danger btn-xs",
                        onClick: async (b) => {
                          await A().execute({
                            action: "plex.session.terminate",
                            target: `${s.user} — ${s.title}`,
                            params: { session_id: s.session_id || s.session_key, reason: "Terminated by NEXUS operator" },
                            confirmTitle: `Terminate ${s.user}'s Plex stream?`,
                            confirmDesc: `Stop playback of "${s.title}" on ${s.player}.`,
                            riskTier: "sensitive",
                            buttonEl: b,
                          });
                          load(false);
                        },
                      })
                    )
                  )
                ))
              : el("div", { class: "empty-state" }, "No active Plex streams right now.")
        )
      );

      remSlot.replaceChildren(
        el("section", { class: "glass-card" },
          el("div", { class: "card-head" },
            el("h3", { class: "card-title" }, "Plex Remote Access Diagnostics"),
            N().statusPill(remOk ? "Mapped" : (rem.remote_access_status || "Check"), remOk ? "ok" : "warn")
          ),
          el("div", { class: "feed-list" }, ...(rem.checks || []).map((c) =>
            el("div", { class: "feed-item" },
              el("div", { class: "feed-item-main" }, el("div", { class: "feed-item-title" }, c.name), el("div", { class: "feed-item-meta" }, c.detail)),
              N().statusPill(c.ok ? "OK" : "FAIL", c.ok ? "ok" : "crit")
            )
          )),
          el("p", { class: "mono-muted", style: "margin-top:8px;font-size:0.78rem" }, rem.guidance || "")
        )
      );

      libSlot.replaceChildren(
        el("section", { class: "glass-card" },
          el("div", { class: "card-head" }, el("h3", { class: "card-title" }, "Plex Libraries")),
          (libs.libraries || []).length
            ? el("div", { class: "feed-list" }, ...libs.libraries.map((lb) =>
                el("div", { class: "feed-item" },
                  el("div", { class: "feed-item-main" },
                    el("div", { class: "feed-item-title" }, `${lb.title} (${lb.count ?? "—"} items)`),
                    el("div", { class: "feed-item-meta" }, (lb.locations || []).join(", "))
                  ),
                  el("div", { class: "cc-att-actions" },
                    A().actionButton({
                      label: "Scan",
                      className: "btn-ghost btn-xs",
                      onClick: async (b) => {
                        await A().execute({ action: "plex.library.scan", target: lb.title, params: { section_key: String(lb.key), force: false }, buttonEl: b });
                      },
                    }),
                    A().actionButton({
                      label: "Force Metadata",
                      className: "btn-secondary btn-xs",
                      onClick: async (b) => {
                        await A().execute({ action: "plex.library.scan", target: `${lb.title} (Force)`, params: { section_key: String(lb.key), force: true }, buttonEl: b });
                      },
                    })
                  )
                )
              ))
            : el("div", { class: "empty-state" }, libs.error || "No Plex libraries returned.")
        )
      );

      userSlot.replaceChildren(
        el("section", { class: "glass-card" },
          el("div", { class: "card-head" },
            el("h3", { class: "card-title" }, `Viewer Analytics & Per-User History (${plexRange})`),
            A().actionButton({
              label: "Sync Plex History",
              className: "btn-ghost btn-xs",
              onClick: async () => {
                await N().api("/nexus-api/plex/sync-history", { method: "POST" });
                load(false);
              },
            })
          ),
          anaErr
            ? el("div", { class: "form-error", role: "alert" }, `Analytics database/collector error: ${ana.error || "unavailable"}`)
            : (ana.users || []).length
              ? el("div", { class: "feed-list" }, ...ana.users.map((u) =>
                  el("div", { class: "feed-item" },
                    el("div", { class: "feed-item-main" },
                      el("div", { class: "feed-item-title" }, u.user, " ", el("span", { class: "mono-muted", style: "font-size:0.76rem" }, `${u.watch_hours}h · ${u.plays} plays`)),
                      el("div", { class: "feed-item-meta" },
                        `${u.movies} movies · ${u.episodes} episodes`
                        + (u.last_watched ? ` · Last: ${u.last_watched}` : "")
                        + ((u.locations || []).length ? ` · ${u.locations[0]}` : ""))
                    ),
                    A().actionButton({ label: "Watch History →", className: "btn-primary btn-xs", onClick: () => openUserHistory(u.user, true) })
                  )
                ))
              : el("div", { class: "empty-state" }, ana.is_empty_legitimate === false ? "Collector has not completed initial sync or is degraded." : "No watch history recorded in this window yet. Click 'Sync Plex History' or wait for the 30s collector.")
        )
      );

      const td = tdiag || {};
      const tdSessions = td.active_transcode_sessions || [];
      const tdPrefs = td.prefs || {};
      transSlot.replaceChildren(
        el("section", { class: "glass-card" },
          el("div", { class: "card-head" },
            el("h3", { class: "card-title" }, "Transcoding & Hardware Diagnostics"),
            N().statusPill(td.hw_device_present ? "VA-API Ready" : (td.status === "connected" ? "SW Only" : "Check"), td.hw_device_present ? "ok" : "warn")
          ),
          el("div", { class: "feed-list" },
            el("div", { class: "feed-item" }, el("span", {}, "DRI Render Device (/dev/dri)"), el("span", { class: "mono" }, (td.dri_devices || []).join(", ") || (td.hw_device_present ? "Present" : "Not detected"))),
            el("div", { class: "feed-item" }, el("span", {}, "Hardware Transcoding / Encoding"), el("span", { class: "mono" }, `${tdPrefs.hardware_accelerated_video ? "Enabled" : "Disabled"} · Encode: ${tdPrefs.hardware_accelerated_encode ? "On" : "Off"}`)),
            el("div", { class: "feed-item" }, el("span", {}, "Transcoder Quality / Temp Dir"), el("span", { class: "mono-muted" }, `${tdPrefs.transcoder_quality ?? "Auto"} · ${tdPrefs.transcoder_temp_directory || "Default"}`)),
            ...tdSessions.map((tsItem) =>
              el("div", { class: "feed-item" },
                el("div", { class: "feed-item-main" },
                  el("div", { class: "feed-item-title" }, `${tsItem.video_decision || "transcode"} · ${tsItem.source_video_codec || "?"} → ${tsItem.video_codec || "?"}`),
                  el("div", { class: "feed-item-meta" }, `HW Decode: ${tsItem.transcode_hw_decoding ? "Yes" : "No"} · HW Encode: ${tsItem.transcode_hw_encoding ? "Yes" : "No"} · Speed: ${tsItem.speed ?? "—"}x${tsItem.throttled ? " (Throttled)" : ""}`)
                ),
                N().statusPill(`${tsItem.progress ?? 0}%`, tsItem.throttled ? "warn" : "ok")
              )
            )
          )
        )
      );

      const uList = (usersRes && usersRes.users) || [];
      acctSlot.replaceChildren(
        el("section", { class: "glass-card" },
          el("div", { class: "card-head" },
            el("h3", { class: "card-title" }, `Plex Accounts (${uList.length})`),
            N().statusPill(usersRes?.status === "connected" ? "Synced" : "Info", "info")
          ),
          uList.length
            ? el("div", { class: "feed-list" }, ...uList.map((u) =>
                el("div", { class: "feed-item" },
                  el("div", { class: "feed-item-main" },
                    el("div", { class: "feed-item-title" }, u.name || u.title || `Account #${u.id}`),
                    el("div", { class: "feed-item-meta" }, `${u.plays ? u.plays + " recorded plays" : "Server account"}${u.last_seen ? " · Last: " + N().fmtRelative(u.last_seen) : ""}`)
                  ),
                  u.name ? A().actionButton({ label: "History", className: "btn-ghost btn-xs", onClick: () => openUserHistory(u.name, true) }) : null
                )
              ))
            : el("div", { class: "empty-state" }, "No local Plex accounts returned."),
          usersRes?.limitation ? el("p", { class: "mono-muted", style: "margin-top:8px;font-size:0.78rem" }, usersRes.limitation) : null
        )
      );
    }

    load(false);
    const pollId = setInterval(() => {
      if (!root.isConnected) { clearInterval(pollId); return; }
      load(true);
    }, 30000);
  }

  // =========================================================================
  // 5. FULL HOME ASSISTANT ENTITY EXPLORER & INSPECTOR
  // =========================================================================
  function renderHaEntities(main) {
    const root = el("section", { class: "view-wrap" });
    main.appendChild(root);
    const filters = { q: "", domain: "", status: "" };
    const tableWrap = el("div", { class: "glass-card data-table-wrap" });
    const countLabel = el("span", { class: "mono-muted" }, "Loading…");

    const qInput = el("input", { type: "search", class: "apex-input", placeholder: "Search entity_id, friendly name, room, state…", "aria-label": "Search Home Assistant entities" });
    const domSelect = el("select", { class: "apex-input", "aria-label": "Filter by domain" }, el("option", { value: "" }, "All Domains"));
    const stSelect = el("select", { class: "apex-input", "aria-label": "Filter by availability" },
      el("option", { value: "" }, "All States"),
      el("option", { value: "active" }, "Active / On"),
      el("option", { value: "unavailable" }, "Unavailable / Unknown")
    );

    async function load() {
      const qs = new URLSearchParams();
      if (filters.q) qs.set("q", filters.q);
      if (filters.domain) qs.set("domain", filters.domain);
      if (filters.status) qs.set("status", filters.status);
      qs.set("limit", "250");
      const data = await N().api(`/nexus-api/home/entities?${qs.toString()}`);
      if (domSelect.options.length <= 1 && (data.domains || []).length) {
        data.domains.forEach((d) => domSelect.appendChild(el("option", { value: d }, d)));
      }
      countLabel.textContent = `${data.count || 0} of ${data.total || 0} entities`;
      tableWrap.textContent = "";
      const items = data.entities || [];
      if (!items.length) {
        tableWrap.appendChild(el("div", { class: "empty-state" }, "No matching Home Assistant entities."));
        return;
      }
      tableWrap.appendChild(
        el("table", { class: "data-table" },
          el("thead", {}, el("tr", {}, el("th", {}, "Entity"), el("th", {}, "Domain"), el("th", {}, "Area"), el("th", {}, "State"), el("th", {}, "Inspect"))),
          el("tbody", {}, ...items.map((e) =>
            el("tr", {},
              el("td", {}, el("strong", {}, e.name), el("div", { class: "mono-muted", style: "font-size:0.75rem" }, e.entity_id)),
              el("td", { class: "mono" }, e.domain),
              el("td", { class: "mono-muted" }, e.area_name || "—"),
              el("td", {}, N().statusPill(e.state, e.available ? (e.state === "on" ? "ok" : "info") : "warn")),
              el("td", {}, A().actionButton({
                label: "Attributes",
                className: "btn-ghost btn-xs",
                onClick: () => {
                  const body = el("div", {},
                    el("p", { class: "mono-muted" }, `${e.entity_id} · State: ${e.state} · Last Updated: ${e.last_updated || "—"}`),
                    el("pre", { class: "log-pre" }, JSON.stringify(e.attributes || {}, null, 2))
                  );
                  N().openModal(`Entity Inspector — ${e.name}`, body);
                },
              }))
            )
          ))
        )
      );
    }

    let tmr = null;
    qInput.addEventListener("input", () => { filters.q = qInput.value.trim(); clearTimeout(tmr); tmr = setTimeout(load, 200); });
    domSelect.addEventListener("change", () => { filters.domain = domSelect.value; load(); });
    stSelect.addEventListener("change", () => { filters.status = stSelect.value; load(); });

    root.appendChild(
      el("div", { class: "view-header" },
        el("div", {}, el("h2", { class: "view-title" }, "Home Assistant — All Entities"), el("p", { class: "view-sub" }, "Complete entity inventory across every discovered integration, including diagnostic & unavailable entities")),
        el("div", { class: "view-header-actions" }, countLabel, A().actionButton({ label: "Home Command", className: "btn-primary btn-sm", onClick: () => N().navigate("home-command") }))
      )
    );
    root.appendChild(el("div", { class: "audit-filters glass-card", style: "grid-template-columns:2fr 1fr 1fr" }, qInput, domSelect, stSelect));
    root.appendChild(tableWrap);
    load();
  }

  // =========================================================================
  // 6. UNIFIED SECRET-REDACTED LOG EXPLORER
  // =========================================================================
  function renderLogExplorer(main) {
    const root = el("section", { class: "view-wrap" });
    main.appendChild(root);
    let page = 1;
    let pageSize = 50;
    let totalPages = 1;
    let liveTimer = null;

    const srcSelect = el("select", { class: "apex-input", "aria-label": "Log source" });
    const sevSelect = el("select", { class: "apex-input", "aria-label": "Severity filter" },
      el("option", { value: "" }, "All Severities"),
      el("option", { value: "error" }, "Errors Only"),
      el("option", { value: "warning" }, "Warnings Only"),
      el("option", { value: "info" }, "Info")
    );
    const qInput = el("input", { type: "search", class: "apex-input", placeholder: "Filter log lines…", "aria-label": "Filter log lines" });
    const sizeSelect = el("select", { class: "apex-input", "aria-label": "Lines per page" },
      el("option", { value: "50", selected: true }, "50 / page"),
      el("option", { value: "100" }, "100 / page"),
      el("option", { value: "150" }, "150 / page")
    );
    const liveToggle = el("input", { type: "checkbox", "aria-label": "Live 5s auto-refresh" });
    const prevBtn = el("button", { type: "button", class: "btn-ghost btn-xs", disabled: true }, "← Prev");
    const nextBtn = el("button", { type: "button", class: "btn-ghost btn-xs", disabled: true }, "Next →");
    const pageInfo = el("span", { class: "mono-muted" }, "Page 1 / 1");
    const pre = el("pre", { class: "log-pre log-full" }, "Loading logs…");
    const meta = el("span", { class: "mono-muted" }, "");

    async function loadLogs() {
      const qs = new URLSearchParams({ source: logSource, page: String(page), page_size: String(pageSize) });
      if (sevSelect.value) qs.set("severity", sevSelect.value);
      if (qInput.value.trim()) qs.set("q", qInput.value.trim());
      const d = await N().api(`/nexus-api/logs?${qs.toString()}`);
      totalPages = Math.max(1, Number(d.total_pages || 1));
      page = Math.min(totalPages, Math.max(1, Number(d.page || page)));
      prevBtn.disabled = page <= 1;
      nextBtn.disabled = page >= totalPages;
      pageInfo.textContent = `Page ${page} / ${totalPages} (${d.total ?? d.count ?? 0} total)`;
      meta.textContent = `${d.label || logSource} · ${d.count || 0} lines shown (secrets redacted)`;
      pre.textContent = (d.entries || []).length ? d.entries.map((e) => e.line).join("\n") : (d.error || "No matching log lines.");
    }

    async function initSources() {
      const d = await N().api("/nexus-api/logs/sources");
      srcSelect.textContent = "";
      (d.sources || []).forEach((s) => srcSelect.appendChild(el("option", { value: s.id }, `${s.label} (${s.host})`)));
      srcSelect.value = logSource;
      loadLogs();
    }

    srcSelect.addEventListener("change", () => { logSource = srcSelect.value; page = 1; loadLogs(); });
    sevSelect.addEventListener("change", () => { page = 1; loadLogs(); });
    sizeSelect.addEventListener("change", () => { pageSize = Number(sizeSelect.value) || 50; page = 1; loadLogs(); });
    prevBtn.addEventListener("click", () => { if (page > 1) { page -= 1; loadLogs(); } });
    nextBtn.addEventListener("click", () => { if (page < totalPages) { page += 1; loadLogs(); } });
    liveToggle.addEventListener("change", () => {
      if (liveTimer) { clearInterval(liveTimer); liveTimer = null; }
      if (liveToggle.checked) {
        liveTimer = setInterval(() => {
          if (!root.isConnected) { clearInterval(liveTimer); liveTimer = null; return; }
          loadLogs();
        }, 5000);
      }
    });
    let tmr = null;
    qInput.addEventListener("input", () => { clearTimeout(tmr); page = 1; tmr = setTimeout(loadLogs, 220); });

    root.appendChild(
      el("div", { class: "view-header" },
        el("div", {}, el("h2", { class: "view-title" }, "Unified Log Explorer"), el("p", { class: "view-sub" }, "Bounded, secret-redacted logs across systemd services, Docker, NEXUS actions, and incidents")),
        el("div", { class: "view-header-actions" },
          meta,
          el("label", { class: "inline-check" }, liveToggle, " Live (5s)"),
          A().actionButton({ label: "Refresh", className: "btn-primary btn-sm", onClick: loadLogs })
        )
      )
    );
    root.appendChild(el("div", { class: "audit-filters glass-card", style: "grid-template-columns:2fr 1fr 2fr 1fr" }, srcSelect, sevSelect, qInput, sizeSelect));
    root.appendChild(
      el("section", { class: "glass-card" },
        el("div", { class: "sentinel-pager sentinel-pager-top" },
          pageInfo,
          el("div", { class: "sentinel-pager-controls" }, prevBtn, nextBtn)
        ),
        pre
      )
    );
    initSources();
  }

  // =========================================================================
  // 7. CONSOLIDATED ASTRA MANAGEMENT WORKSPACE
  // =========================================================================
  function renderAstraHub(main) {
    const root = el("section", { class: "view-wrap" });
    main.appendChild(root);
    const tabs = [
      { id: "direct", label: "ASTRA Direct" },
      { id: "devices", label: "Terminal Fleet" },
      { id: "deployment", label: "Deployment Center" },
      { id: "relay", label: "RELAY" },
      { id: "cortex", label: "CORTEX" },
      { id: "clock", label: "Clock" },
      { id: "intelligence", label: "Intelligence & Voice" },
      { id: "personality", label: "Personality Lab" },
      { id: "knowledge", label: "Knowledge Center" },
      { id: "life", label: "Calendar, School & Briefing" },
    ];
    const bodySlot = el("div", { class: "astra-hub-body" });

    function draw() {
      root.textContent = "";
      root.appendChild(
        el("div", { class: "view-header" },
          el("div", {}, el("h2", { class: "view-title" }, "ASTRA Management"), el("p", { class: "view-sub" }, "Unified workspace for ATLAS, SOVEREIGN, ASTRA Direct, Intelligence, Voice, Personality & Knowledge")),
          el("div", { class: "segmented-bar", role: "tablist" }, ...tabs.map((t) =>
            el("button", {
              type: "button",
              class: "seg-btn",
              role: "tab",
              "aria-selected": astraHubTab === t.id ? "true" : "false",
              onClick: () => { astraHubTab = t.id; draw(); },
            }, t.label)
          ))
        )
      );
      bodySlot.textContent = "";
      root.appendChild(bodySlot);
      const dirMod = window.NexusDirect || window.NEXUSDirect;
      if (astraHubTab === "direct" && dirMod) {
        dirMod.renderAstraDirect(bodySlot);
      } else if (astraHubTab === "knowledge" && window.NexusKnowledge) {
        window.NexusKnowledge.renderKnowledgeCenter(bodySlot);
      } else if (astraHubTab === "life" && window.NexusLife) {
        window.NexusLife.renderLifeAdmin(bodySlot);
      } else if (astraHubTab === "devices" && N().renderDevices) {
        N().renderDevices(bodySlot);
        renderEchoSettings(bodySlot);
      } else if (astraHubTab === "relay") {
        renderRelayAdmin(bodySlot);
      } else if (astraHubTab === "cortex") {
        renderCortexAdmin(bodySlot);
      } else if (astraHubTab === "clock") {
        renderClockAdmin(bodySlot);
      } else if (astraHubTab === "deployment") {
        renderDeploymentCenter(bodySlot);
      } else if (astraHubTab === "intelligence" && N().renderIntelligence) {
        N().renderIntelligence(bodySlot);
      } else if (N().state.views[astraHubTab]) {
        N().state.views[astraHubTab](bodySlot);
      } else {
        bodySlot.appendChild(el("div", { class: "empty-state" }, "Select an ASTRA Management section above."));
      }
    }
    draw();
  }

  async function renderClockAdmin(container) {
    container.textContent="";
    const card=el("section",{class:"glass-card"},el("h3",{class:"card-title"},"Clock administration"));container.appendChild(card);
    try {
      const [data,fleet,reports]=await Promise.all([N().api("/nexus-api/clock"),N().api("/nexus-api/terminals/manage"),N().api("/nexus-api/terminals/state")]);
      const feedback=el("p",{role:"status"});card.appendChild(feedback);
      card.appendChild(el("button",{class:"btn btn-ghost btn-sm",onClick:()=>renderClockAdmin(container)},"Refresh Clock status"));
      card.appendChild(el("p",{},"Schedules use Core household time. Android exact-alarm and notification permissions control sleep delivery. No alarm operation changes media volume. SENTINEL defers Clock alerts."));
      for(const terminal of data.terminals) {
        const row=el("div",{class:"device-card"},el("h4",{},terminal.name));card.appendChild(row);
        const reported=(reports.reported_states||[]).find(r=>r.terminal_id===terminal.id)?.state?.clock||{};
        row.appendChild(el("p",{},reported.background||"Background capability not reported yet."));
        const pref24=el("input",{type:"checkbox",checked:!!reported.clock24h});
        const alerts=el("input",{type:"checkbox",checked:reported.alertsEnabled!==false});
        const snooze=el("input",{type:"number",min:1,max:30,value:reported.snoozeMinutes||9,"aria-label":terminal.name+" snooze minutes"});
        row.appendChild(el("label",{},pref24,"24-hour time"));row.appendChild(el("label",{},alerts,"Clock alerts"));row.appendChild(el("label",{},"Snooze minutes",snooze));
        row.appendChild(A().actionButton({label:"Save and apply Clock settings",className:"btn-primary btn-sm",onClick:async button=>{
          if(!Number.isInteger(Number(snooze.value))||snooze.value<1||snooze.value>30){feedback.textContent="Enter snooze minutes from 1 to 30.";return;}
          const old=(fleet.settings||[]).find(s=>s.scope===terminal.id);
          const settings={...(old?JSON.parse(old.settings_json||"{}"):{}),clock24h:pref24.checked,clockAlertsEnabled:alerts.checked,clockSnoozeMinutes:Number(snooze.value)};
          const saved=await A().execute({action:"terminal.settings.save",target:terminal.name,params:{scope:terminal.id,settings},buttonEl:button});
          if(!saved || saved.verified!==true)return;
          await A().execute({action:"terminal.command.queue",target:terminal.name,confirmed:true,params:{terminal_id:terminal.id,command:"clock_settings",args:{clock24h:pref24.checked,clockAlertsEnabled:alerts.checked,clockSnoozeMinutes:Number(snooze.value)}},buttonEl:button});
        }}));
        const command=(label,fields)=>{const button=el("button",{class:"btn btn-ghost btn-sm",onClick:async()=>{button.disabled=true;try{await N().api(`/nexus-api/clock/${encodeURIComponent(terminal.id)}`,{method:"POST",body:typeof fields==="function"?fields():fields});await renderClockAdmin(container);}catch(error){feedback.textContent=error.message;button.disabled=false;}}},label);return button;};
        const timerName=el("input",{value:"Timer","aria-label":terminal.name+" timer name"});const seconds=el("input",{type:"number",min:1,max:86400,value:300,"aria-label":terminal.name+" timer seconds"});
        row.appendChild(timerName);row.appendChild(seconds);row.appendChild(command("Create timer",()=>({action:"timer_create",label:timerName.value,seconds:Number(seconds.value)})));
        for(const timer of terminal.clock.timers){row.appendChild(el("p",{},`${timer.label} · ${timer.state} · ${Math.max(0,Math.ceil(timer.state==="paused"?timer.remaining:timer.due-terminal.clock.server_time))}s`));row.appendChild(command(timer.state==="paused"?"Resume timer":"Pause timer",{action:timer.state==="paused"?"timer_resume":"timer_pause",id:timer.id}));row.appendChild(command("Add 1 minute",{action:"timer_add",id:timer.id,seconds:60}));row.appendChild(command("Cancel timer",{action:"timer_cancel",id:timer.id}));}
        let editing="";const alarmName=el("input",{value:"Alarm","aria-label":terminal.name+" alarm name"});const alarmTime=el("input",{type:"time",value:"07:00","aria-label":terminal.name+" alarm time"});const enabled=el("input",{type:"checkbox",checked:true});const days=[];
        row.appendChild(alarmName);row.appendChild(alarmTime);row.appendChild(el("label",{},enabled,"Alarm enabled"));
        ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"].forEach((day,index)=>{days[index]=el("input",{type:"checkbox"});row.appendChild(el("label",{},days[index],day));});
        row.appendChild(command("Save alarm",()=>{const [hour,minute]=alarmTime.value.split(":").map(Number);return {action:"alarm_save",id:editing,label:alarmName.value,hour,minute,days:days.flatMap((d,i)=>d.checked?[i]:[]),enabled:enabled.checked};}));
        for(const alarm of terminal.clock.alarms){row.appendChild(el("p",{},`${alarm.label} · ${String(alarm.hour).padStart(2,"0")}:${String(alarm.minute).padStart(2,"0")} · ${alarm.enabled?"Enabled":"Disabled"}${alarm.due_event?" · Due":""}`));row.appendChild(el("button",{class:"btn btn-ghost btn-sm",onClick:()=>{editing=alarm.id;alarmName.value=alarm.label;alarmTime.value=String(alarm.hour).padStart(2,"0")+":"+String(alarm.minute).padStart(2,"0");enabled.checked=alarm.enabled;days.forEach((d,i)=>d.checked=alarm.days.includes(i));}},"Edit alarm"));row.appendChild(command("Delete alarm",{action:"alarm_delete",id:alarm.id}));if(alarm.due_event){row.appendChild(command("Dismiss alarm",{action:"alarm_dismiss",id:alarm.id,occurrence:alarm.due_event}));row.appendChild(command("Snooze alarm",{action:"alarm_snooze",id:alarm.id,occurrence:alarm.due_event,seconds:Number(snooze.value)*60}));}}
      }
    }catch(error){card.appendChild(el("p",{role:"alert"},error.message));}
  }

  async function renderCortexAdmin(container) {
    container.textContent = "";
    const card = el("section", {class:"glass-card"}, el("h3", {class:"card-title"}, "CORTEX task administration"));
    container.appendChild(card);
    try {
      const data = await N().api("/nexus-api/cortex");
      const terminal = el("select", {"aria-label":"CORTEX originating terminal"}, ...(data.terminals || []).map(t => el("option", {value:t.id}, t.name)));
      const text = el("textarea", {"aria-label":"CORTEX task instructions", placeholder:"Supported actions separated by then, or a local contextual planning request"});
      const name = el("input", {"aria-label":"CORTEX routine name", placeholder:"Routine name"});
      const output = el("div", {role:"status", "aria-live":"polite"});
      let plan = {};
      let refreshing = false;
      async function control(action, id = plan.id || "", value = "") {
        const result = await N().api("/nexus-api/cortex/control", {method:"POST", body:{action,id,text:value,terminal:terminal.value}});
        plan = result.plan || {};
        output.textContent = "";
        output.appendChild(el("h4", {}, `${plan.title || "No selected plan"} · ${plan.status || ""}`));
        if (plan.error) output.appendChild(el("p", {role:"alert"}, plan.error));
        for (const [index, step] of (plan.steps || []).entries()) output.appendChild(el("div", {class:"device-card"},
          el("strong", {}, `${index+1}. ${step.text} · ${step.status}`),
          el("p", {}, `${step.depends_on?.length ? "Depends on: " + step.depends_on.map(i=>i+1).join(", ") + ". " : ""}${step.if_step != null ? "If step " + (step.if_step+1) + " " + step.if_status + ". " : ""}${step.result || ""}`)));
        if (["running","awaiting_admin","awaiting_confirmation"].includes(plan.status) && !refreshing) {
          refreshing = true;
          setTimeout(async () => {refreshing=false;if(container.isConnected && plan.id)try {await control("state");} catch(error){output.textContent=error.message;}},1500);
        }
      }
      const button = (label, action, value) => el("button", {class:"btn btn-ghost btn-sm", onClick:async()=>{try {await control(action,plan.id || "",value ? value() : "");} catch(error){output.textContent=error.message;}}},label);
      card.appendChild(el("p", {}, "Plans require review. Sensitive steps retain their existing confirmation. Cancellation prevents further dispatch; completed changes remain. No automatic replay after restart."));
      card.appendChild(terminal);card.appendChild(text);
      card.appendChild(button("Create plan","plan",()=>text.value));
      card.appendChild(button("Modify selected plan","modify",()=>text.value));
      card.appendChild(button("Start / authorize operational step","start"));
      card.appendChild(button("Confirm displayed sensitive step","confirm"));
      card.appendChild(button("Cancel task","cancel"));
      card.appendChild(button("Refresh task progress","state"));
      card.appendChild(name);card.appendChild(button("Save / replace routine","save",()=>name.value));
      card.appendChild(button("Delete routine","delete",()=>name.value));card.appendChild(output);
      card.appendChild(el("h4", {}, "Saved routines"));
      for(const routine of data.routines || []) card.appendChild(el("button", {class:"btn btn-ghost btn-sm",onClick:async()=>{terminal.value=routine.terminal;try{await control("routine",routine.id);}catch(error){output.textContent=error.message;}}}, `${routine.name} · ${routine.profile}`));
      card.appendChild(el("h4", {}, "Terminal permissions"));
      for(const t of data.terminals || []) {
        const settings = data.permissions[t.id] || {enabled:true,routines:true,operations:true};
        const checks = {};
        const row = el("div", {class:"device-card"}, el("strong", {}, t.name));
        for(const [key,label] of [["enabled","Enable CORTEX"],["routines","Saved routines"],["operations","Registered operational workflows"]]) {
          checks[key]=el("input",{type:"checkbox",checked:settings[key]});row.appendChild(el("label",{},checks[key],label));
        }
        row.appendChild(el("button",{class:"btn btn-primary btn-sm",onClick:async()=>{
          try {await N().api(`/nexus-api/cortex/permissions/${encodeURIComponent(t.id)}`,{method:"PUT",body:Object.fromEntries(Object.entries(checks).map(([k,v])=>[k,v.checked]))});output.textContent="Permissions saved.";} catch(error){output.textContent=error.message;}
        }},"Save CORTEX permissions"));card.appendChild(row);
      }
      card.appendChild(el("h4", {}, "Execution history"));
      for(const item of data.history || []) card.appendChild(el("button", {class:"btn btn-ghost btn-sm",onClick:async()=>{terminal.value=item.terminal;try{await control("state",item.id);}catch(error){output.textContent=error.message;}}}, `${item.terminal.slice(0,8)} · ${item.id.slice(0,8)} · ${item.status}`));
      card.appendChild(el("p", {class:"mono-muted"}, JSON.stringify(data.diagnostics)));
    } catch(error) {card.appendChild(el("p",{role:"alert"},error.message));}
  }

  async function renderRelayAdmin(container) {
    container.textContent = "";
    const card = el("section", {class: "glass-card"}, el("h3", {class: "card-title"}, "RELAY administration"));
    container.appendChild(card);
    try {
      const data = await N().api("/nexus-api/relay");
      card.appendChild(el("p", {}, data.audio_policy));
      if (data.ducking) card.appendChild(el("p", {}, `Music Assistant ducking · ${data.ducking.active_outputs} active outputs · ${data.ducking.failures} failures since restart`));
      card.appendChild(el("p", {}, `${data.wake_arbitration.status} · ${data.wake_arbitration.active_leases} active leases`));
      card.appendChild(el("button", {class: "btn btn-ghost btn-sm", onClick: () => renderRelayAdmin(container)}, "Refresh RELAY status"));
      for (const terminal of data.terminals || []) {
        const s = terminal.settings;
        const controls = {};
        const fields = [["enabled", "Enable RELAY"], ["conversation", "Conversation handoff"], ["content", "Display handoff"],
          ["playback", "Playback handoff"], ["intercom", "Push-to-talk intercom"], ["announcements", "Announcements"], ["duck_music", "Lower media and matching Music Assistant speakers during room announcements"], ["shared_timers", "Share timers"], ["quiet_enabled", "Quiet hours"]];
        const row = el("div", {class: "device-card"}, el("h4", {}, terminal.name),
          el("p", {}, `${terminal.online ? "Online" : "Offline / RELAY APK required"} · build ${terminal.status.build || "unknown"} · ${terminal.status.sentinel ? "SENTINEL active" : terminal.status.activity || "idle"}`));
        const mic = terminal.microphone;
        if (mic?.room) {
          const state = !mic.online ? "Offline" : mic.blocked ? "Reserved by RELAY or SENTINEL" : mic.available ? "Available" : "Unavailable";
          row.appendChild(el("p", {}, `Room microphone · ${mic.room} · ${state} · AEC ${mic.aec ? "active" : "unconfirmed"}`));
        }
        for (const [key, label] of fields) {
          controls[key] = el("input", {type: "checkbox", checked: s[key]});
          row.appendChild(el("label", {}, controls[key], " " + label));
        }
        const room = el("input", {value: s.room, maxlength: 60, "aria-label": terminal.name + " RELAY room"});
        const clock = minutes => String(Math.floor(minutes / 60)).padStart(2, "0") + ":" + String(minutes % 60).padStart(2, "0");
        const start = el("input", {type: "time", value: clock(s.quiet_start), "aria-label": terminal.name + " quiet start"});
        const end = el("input", {type: "time", value: clock(s.quiet_end), "aria-label": terminal.name + " quiet end"});
        row.appendChild(el("label", {}, "Room", room)); row.appendChild(el("label", {}, "Quiet start", start)); row.appendChild(el("label", {}, "Quiet end", end));
        row.appendChild(A().actionButton({label: "Save RELAY permissions", className: "btn-primary btn-sm", onClick: async button => {
          const parse = input => {const [h,m] = input.value.split(":").map(Number); return h * 60 + m;};
          const settings = {room: room.value.trim(), quiet_start: parse(start), quiet_end: parse(end)};
          for (const [key] of fields) settings[key] = controls[key].checked;
          await A().execute({action: "relay.settings.save", target: terminal.name, params: {terminal_id: terminal.id, settings}, buttonEl: button});
        }}));
        card.appendChild(row);
      }
      card.appendChild(el("h4", {}, "Activity history (metadata only)"));
      for (const entry of data.history || []) card.appendChild(el("p", {class: "mono-muted"}, `${entry.updated_at} · ${entry.source} → ${entry.target} · ${entry.kind} · ${entry.status}`));
    } catch (error) {card.appendChild(el("p", {role: "alert"}, error.message));}
  }

  async function renderDeploymentCenter(container) {
    container.textContent = "";
    const card = el("section", {class: "glass-card"},
      el("div", {class: "card-head"},
        el("div", {},
          el("h3", {class: "card-title"}, "Tablet Updates (1-Click Wi-Fi OTA)"),
          el("span", {class: "card-subtitle"}, "Push verified updates directly to ATLAS and SOVEREIGN over Wi-Fi — no ADB pairing, no IP addresses, no codes.")
        ),
        el("button", {class: "btn btn-ghost btn-sm", onClick: () => renderDeploymentCenter(container)}, "Refresh")
      )
    );
    container.appendChild(card);
    try {
      const data = await N().api("/nexus-api/deployment");
      const status = el("p", {role: "status", style: "margin:8px 0;color:var(--accent-cyan,#7ce2f7)"});
      card.appendChild(status);

      const approvedReleases = (data.releases || []).filter(r => r.approved).sort((a, b) => Number(b.build) - Number(a.build));
      const latest = approvedReleases.length ? approvedReleases[0] : null;

      if (latest) {
        const updateAllBtn = A().actionButton({
          label: `Update All Tablets to Build ${latest.build}`,
          className: "btn-primary btn-sm",
          onClick: async button => {
            status.textContent = `Pushing Build ${latest.build} to all tablets over Wi-Fi…`;
            let pushed = [];
            let errors = [];
            for (const t of (data.terminals || [])) {
              if (Number(t.build || 0) < Number(latest.build)) {
                const res = await A().execute({
                  action: "deployment.start",
                  target: t.name,
                  confirmed: true,
                  params: {terminal_id: t.id, build: Number(latest.build), transport: "app_push"},
                  buttonEl: button
                });
                if (res && res.verified) {
                  pushed.push(t.name);
                } else {
                  errors.push(`${t.name}: ${(res && res.error) || "Update failed"}`);
                }
              }
            }
            if (pushed.length && !errors.length) {
              status.textContent = `✓ Pushed Build ${latest.build} to ${pushed.join(" & ")} over Wi-Fi! Tap Update on each tablet screen when prompted.`;
            } else if (pushed.length && errors.length) {
              status.textContent = `Pushed to ${pushed.join(", ")}. Errors: ${errors.join("; ")}`;
            } else if (errors.length) {
              status.textContent = `Update failed: ${errors.join("; ")}`;
            } else {
              status.textContent = `All tablets are already on Build ${latest.build}.`;
            }
          }
        });
        card.appendChild(el("div", {class: "device-card", style: "display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap"},
          el("div", {},
            el("strong", {}, `Latest Approved Release: Build ${latest.build}`),
            el("div", {class: "mono-muted"}, `Verified signature · SHA-256 ${String(latest.sha256 || "").slice(0, 16)}…`)
          ),
          updateAllBtn
        ));
      } else {
        card.appendChild(el("p", {class: "mono-muted"}, "No approved APK releases published on ASTRA-CORE yet."));
      }

      for (const terminal of data.terminals || []) {
        const curBuild = Number(terminal.build || 0);
        const compatible = approvedReleases.filter(r => Number(r.build) >= curBuild);
        const buildSel = el("select", {"aria-label": terminal.name + " APK build", class: "apex-input", style: "max-width:160px"},
          ...compatible.map(r => el("option", {value: r.build}, "Build " + r.build)));
        const upToDate = latest && curBuild >= Number(latest.build);

        const pushBtn = A().actionButton({
          label: upToDate ? `Reinstall Build ${latest.build}` : `Update ${terminal.name} to Build ${latest ? latest.build : ""}`,
          className: upToDate ? "btn-ghost btn-sm" : "btn-primary btn-sm",
          onClick: async button => {
            const targetBuild = Number(buildSel.value || (latest && latest.build) || 0);
            if (!targetBuild) { status.textContent = "No compatible approved release."; return; }
            status.textContent = `Sending Build ${targetBuild} to ${terminal.name} over Wi-Fi…`;
            const result = await A().execute({
              action: "deployment.start",
              target: terminal.name,
              confirmed: true,
              params: {terminal_id: terminal.id, build: targetBuild, transport: "app_push"},
              buttonEl: button
            });
            if (result && result.verified) {
              status.textContent = `✓ Sent Build ${targetBuild} to ${terminal.name}! Tap Update on the tablet screen when prompted.`;
            } else {
              status.textContent = `Failed to push to ${terminal.name}: ${(result && result.error) || "Check NEXUS admin unlock or SENTINEL status."}`;
            }
          }
        });

        card.appendChild(el("div", {class: "device-card", style: "display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap"},
          el("div", {},
            el("div", {style: "display:flex;align-items:center;gap:8px"},
              el("h4", {style: "margin:0"}, terminal.name),
              N().statusPill(upToDate ? `Up to date (Build ${curBuild})` : `Build ${curBuild || "?"} → ${latest ? "Build " + latest.build : "—"}`, upToDate ? "ok" : "warn")
            ),
            el("p", {class: "mono-muted", style: "margin:4px 0 0"}, `Last heartbeat: ${terminal.seen || "unknown"}`)
          ),
          el("div", {style: "display:flex;align-items:center;gap:8px;flex-wrap:wrap"}, buildSel, pushBtn)
        ));
      }

      // Recent updates & collapsed Advanced/Recovery drawer
      const recentJobs = (data.history || []).slice(0, 6);
      if (recentJobs.length) {
        const histDetails = el("details", {style: "margin-top:12px"}, el("summary", {}, `Recent Update Activity (${recentJobs.length})`));
        for (const job of recentJobs) {
          const row = el("div", {class: "device-card"},
            el("p", {style: "margin:0"}, `Build ${job.build} · ${job.status} · ${job.updated_at}`),
            el("p", {class: "mono-muted", style: "margin:4px 0 0"}, job.message || "")
          );
          if (["awaiting_install", "failed", "interrupted", "verification_failed", "expired"].includes(job.status)) {
            row.appendChild(A().actionButton({label: "Cancel", className: "btn-ghost btn-xs", onClick: async button => {
              await A().execute({action: "deployment.cancel", params: {job_id: job.id}, buttonEl: button});
              renderDeploymentCenter(container);
            }}));
          }
          histDetails.appendChild(row);
        }
        card.appendChild(histDetails);
      }

      const adv = el("details", {style: "margin-top:12px"}, el("summary", {}, "Advanced & Recovery Options (Diagnostics / Manual / Wireless ADB)"));
      adv.appendChild(A().actionButton({label: "Refresh terminal diagnostics", className: "btn-ghost btn-sm", onClick: async button => {
        await A().execute({action: "deployment.refresh", buttonEl: button});
        status.textContent = "Diagnostics requested.";
      }}));
      adv.appendChild(el("p", {class: "mono-muted", style: "margin-top:8px"}, data.recovery || ""));
      card.appendChild(adv);
    } catch (error) { card.appendChild(el("p", {role: "alert"}, error.message || "Unlock NEXUS to manage deployments.")); }
  }

  async function renderEchoSettings(container) {
    const card = el("section", {class: "glass-card"}, el("h3", {class: "card-title"}, "ECHO conversation"));
    container.appendChild(card);
    try {
      const [fleet, reports] = await Promise.all([N().api("/nexus-api/terminals/manage"), N().api("/nexus-api/terminals/state")]);
      for (const term of fleet.fleet || []) {
        const row = (reports.reported_states || []).find(r => r.terminal_id === term.id);
        const echo = row?.state?.echo || {};
        const timeout = el("input", {type: "number", min: 0, max: 60, value: echo.conversationTimeout ?? 12, "aria-label": term.name + " follow-up seconds"});
        const interrupt = el("input", {type: "checkbox", checked: echo.bargeInEnabled ?? true});
        const handsFree = el("input", {type: "checkbox", checked: echo.handsFreeEnabled ?? false});
        const mode = el("select", {"aria-label": term.name + " microphone mode"},
          ...["Recognition", "Communication / device echo cancellation", "Rear microphone"].map((label, value) => el("option", {value, selected: value === (echo.microphoneMode ?? 0)}, label)));
        const feedback = el("p", {class: "mono-muted"}, row ? `Reported ${row.reported_at} · build ${row.state.build_code} · ${echo.phase || "ECHO status not reported"} · AEC ${echo.acousticEchoCancellation === true ? "active" : "unavailable/inactive"}` : "No terminal report available");
        card.appendChild(el("div", {class: "device-card"},
          el("h4", {}, term.name), feedback,
          el("label", {}, "Follow-up timeout (seconds; 0 disables)", timeout),
          el("label", {}, handsFree, " Hands-free microphone"), mode,
          el("label", {}, interrupt, " Interrupt speech when device echo cancellation is active"),
          el("p", {class: "mono-muted"}, "Without active echo cancellation, microphone capture pauses during speech; use Stop/Cancel. Bella and pacing follow the existing voice/personality settings. Display context stays local-only."),
          A().actionButton({label: "Save and apply ECHO settings", className: "btn-primary btn-sm", onClick: async (button) => {
            const seconds = Number(timeout.value);
            if (!Number.isInteger(seconds) || seconds < 0 || seconds > 60) { feedback.textContent = "Enter a timeout from 0 to 60 seconds."; return; }
            const old = (fleet.settings || []).find(s => s.scope === term.id);
            const settings = {...(old ? JSON.parse(old.settings_json || "{}") : {}), conversationTimeout: seconds,
              bargeInEnabled: interrupt.checked, handsFreeEnabled: handsFree.checked, voiceMicrophoneMode: Number(mode.value)};
            const saved = await A().execute({action: "terminal.settings.save", target: term.name, params: {scope: term.id, settings}, buttonEl: button});
            if (!saved || saved.ok === false || saved.verified !== true) return;
            await A().execute({action: "terminal.command.queue", target: term.name, confirmed: true,
              params: {terminal_id: term.id, command: "refresh_config", args: {}}});
            feedback.textContent = "Desired settings saved and refresh queued. Refresh diagnostics to verify the terminal report.";
          }}),
          A().actionButton({label: "Refresh diagnostics", className: "btn-ghost btn-sm", onClick: async (button) => {
            await A().execute({action: "terminal.command.queue", target: term.name, params: {terminal_id: term.id, command: "get_diagnostics", args: {}}, buttonEl: button});
            feedback.textContent = "Diagnostics requested. Reopen Terminal Fleet after the terminal acknowledges.";
          }})
        ));
      }
    } catch (error) { card.appendChild(el("p", {role: "alert"}, error.message || "ECHO administration unavailable")); }
  }

  window.NexusPlatform = { openService, openLogsFor };

  if (window.NEXUS && typeof window.NEXUS.registerView === "function") {
    window.NEXUS.registerView("command-center", renderCommandCenter);
    window.NEXUS.registerView("service-registry", renderServiceRegistry);
    window.NEXUS.registerView("service-detail", renderServiceDetail);
    window.NEXUS.registerView("plex-monitor", renderPlexMonitor);
    window.NEXUS.registerView("ha-entities", renderHaEntities);
    window.NEXUS.registerView("logs", renderLogExplorer);
    window.NEXUS.registerView("astra-hub", renderAstraHub);
  }
})();
