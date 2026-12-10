/* PROJECT NEXUS — Checkpoint 5 Intelligent Operations Center (Priorities 2–9)
 * Tabs: Activity Timeline | Historical Telemetry | Topology Map | Network Observatory
 *       | Operational Intelligence | Automation Studio | AUTONOMY & Workspace
 */
(() => {
  "use strict";

  let activeTab = "timeline";
  let telRange = "24h";

  function N() { return window.NEXUS; }
  function A() { return window.NexusActions || window.NEXUSActions; }
  function el(tag, attrs, ...children) { return N().el(tag, attrs, children); }

  function renderIocHub(main) {
    const root = el("section", { class: "view-wrap", "data-view-marker": "ioc-hub" });
    main.appendChild(root);

    const tabs = [
      { id: "timeline", label: "Activity Timeline" },
      { id: "telemetry", label: "Historical Telemetry" },
      { id: "topology", label: "Topology Map" },
      { id: "network", label: "Network Observatory" },
      { id: "intelligence", label: "Operational Intelligence" },
      { id: "automation", label: "Automation Studio" },
      { id: "autonomy", label: "AUTONOMY & Workspace" },
    ];

    const slot = el("div", { class: "view-wrap" });

    function draw() {
      root.textContent = "";
      root.appendChild(
        el("div", { class: "view-header" },
          el("div", {},
            el("h2", { class: "view-title" }, "Intelligent Operations Center"),
            el("p", { class: "view-sub" }, "Unified Activity Timeline, Historical Telemetry, Interactive Topology, Network Observatory, Operational Intelligence, Automation Studio & PROJECT AUTONOMY")
          ),
          A().actionButton({ label: "Refresh", className: "btn-primary btn-sm", onClick: () => loadTab() })
        )
      );
      root.appendChild(
        el("div", { class: "segmented-bar", role: "tablist", "aria-label": "Operations Center Sections" }, ...tabs.map((t) =>
          el("button", {
            type: "button",
            class: "seg-btn",
            role: "tab",
            "aria-selected": activeTab === t.id ? "true" : "false",
            onClick: () => { activeTab = t.id; draw(); },
          }, t.label)
        ))
      );
      root.appendChild(slot);
      loadTab();
    }

    async function loadTab() {
      slot.textContent = "";
      slot.appendChild(el("p", { class: "mono-muted" }, `Loading ${activeTab}…`));
      try {
        if (activeTab === "timeline") await renderTimeline();
        else if (activeTab === "telemetry") await renderTelemetry();
        else if (activeTab === "topology") await renderTopology();
        else if (activeTab === "network") await renderNetwork();
        else if (activeTab === "intelligence") await renderIntelligence();
        else if (activeTab === "automation") await renderAutomation();
        else if (activeTab === "autonomy") await renderAutonomyAndWorkspace();
      } catch (err) {
        slot.textContent = "";
        slot.appendChild(el("div", { class: "glass-card form-error", role: "alert" }, err?.message || `Failed to load ${activeTab}.`));
      }
    }

    // --- #2 Unified Activity Timeline ---
    async function renderTimeline() {
      const f = { source: "", severity: "", q: "" };
      const listSlot = el("div", { class: "glass-card" });
      const qIn = el("input", { type: "search", class: "apex-input", placeholder: "Search across SENTINEL, Plex, Incidents, Home Assistant, Automation, Audit…", "aria-label": "Search activity timeline" });
      const srcSel = el("select", { class: "apex-input", "aria-label": "Filter source" },
        el("option", { value: "" }, "All Sources"),
        ...["sentinel", "plex", "infrastructure", "home_assistant", "admin", "automation", "autonomy"].map((s) => el("option", { value: s }, s.toUpperCase()))
      );
      const sevSel = el("select", { class: "apex-input", "aria-label": "Filter severity" },
        el("option", { value: "" }, "All Severities"),
        el("option", { value: "critical" }, "Critical"),
        el("option", { value: "warning" }, "Warning"),
        el("option", { value: "info" }, "Info")
      );

      async function fetchTl() {
        const qs = new URLSearchParams({ limit: "120" });
        if (f.source) qs.set("source", f.source);
        if (f.severity) qs.set("severity", f.severity);
        if (f.q) qs.set("q", f.q);
        const d = await N().api(`/nexus-api/timeline?${qs.toString()}`);
        listSlot.textContent = "";
        const evs = d.events || [];
        listSlot.appendChild(el("div", { class: "card-head" }, el("h3", { class: "card-title" }, `Unified Activity Timeline (${evs.length})`)));
        if (!evs.length) {
          listSlot.appendChild(el("div", { class: "empty-state" }, "No events matched your filters."));
          return;
        }
        listSlot.appendChild(el("div", { class: "feed-list" }, ...evs.map((e) =>
          el("div", { class: "feed-item" },
            el("div", { class: "feed-item-main" },
              el("div", { class: "feed-item-title" }, e.title, " ", N().statusPill(e.source, e.severity === "critical" ? "crit" : e.severity === "warning" ? "warn" : "info")),
              el("div", { class: "feed-item-meta" }, `${new Date(e.ts).toLocaleString()} · ${e.detail}`)
            ),
            e.view ? A().actionButton({
              label: "Open →",
              className: "btn-ghost btn-xs",
              onClick: () => {
                if (e.view === "service-detail" && e.param && window.NexusPlatform) window.NexusPlatform.openService(e.param);
                else N().navigate(e.view);
              },
            }) : null
          )
        )));
      }

      let tmr = null;
      qIn.addEventListener("input", () => { f.q = qIn.value.trim(); clearTimeout(tmr); tmr = setTimeout(fetchTl, 220); });
      srcSel.addEventListener("change", () => { f.source = srcSel.value; fetchTl(); });
      sevSel.addEventListener("change", () => { f.severity = sevSel.value; fetchTl(); });
      slot.textContent = "";
      slot.appendChild(el("div", { class: "audit-filters glass-card", style: "grid-template-columns:2fr 1fr 1fr" }, qIn, srcSel, sevSel));
      slot.appendChild(listSlot);
      await fetchTl();
    }

    // --- #3 Historical Telemetry ---
    async function renderTelemetry() {
      const d = await N().api(`/nexus-api/telemetry/history?range=${encodeURIComponent(telRange)}`);
      const live = d.live || {};
      const samples = d.samples || [];
      slot.textContent = "";

      slot.appendChild(
        el("div", { class: "view-header-actions", style: "margin-bottom:8px" },
          ...["1h", "6h", "24h", "7d", "30d"].map((r) =>
            A().actionButton({ label: r.toUpperCase(), className: `btn-xs ${telRange === r ? "btn-primary" : "btn-ghost"}`, onClick: () => { telRange = r; loadTab(); } })
          )
        )
      );
      slot.appendChild(
        el("div", { class: "home-kpi-strip" },
          el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "ASTRA-CORE CPU"), el("strong", { class: "kpi-val" }, `${live.cpu_pct ?? "—"}%`)),
          el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "RAM Usage"), el("strong", { class: "kpi-val" }, `${live.ram_pct ?? "—"}%`)),
          el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "Root Storage"), el("strong", { class: "kpi-val" }, `${live.disk_pct ?? "—"}%`)),
          el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "Samples Stored"), el("strong", { class: "kpi-val" }, String(samples.length)))
        )
      );

      // CSP-compliant SVG bar chart for CPU & RAM over time
      const recent = samples.slice(-36);
      const barChart = (key, color, title) => {
        const w = 520, h = 100, padB = 18, padT = 8;
        const step = recent.length ? (w - 16) / recent.length : 12;
        const bw = Math.max(4, Math.floor(step) - 3);
        const nodes = recent.map((s, i) => {
          const v = Math.min(100, Math.max(0, Number(s[key]) || 0));
          const bh = Math.max(4, Math.round((v / 100) * (h - padB - padT)));
          return N().svgEl("rect", {
            x: (8 + i * step).toFixed(1), y: (h - padB - bh).toFixed(1), width: bw, height: bh, rx: 2, fill: color, opacity: "0.88",
          }, N().svgEl("title", {}, `${new Date(s.recorded_at).toLocaleString()} · ${v}%`));
        });
        return el("section", { class: "glass-card" },
          el("div", { class: "card-head" }, el("h3", { class: "card-title" }, title), el("span", { class: "mono-muted" }, `Range: ${telRange}`)),
          recent.length
            ? N().svgEl("svg", { viewBox: `0 0 ${w} ${h}`, class: "chart-svg", role: "img", "aria-label": title }, nodes)
            : el("div", { class: "empty-state" }, "Collecting 5-minute rollups…")
        );
      };

      slot.appendChild(el("div", { class: "view-grid-2" }, barChart("cpu_pct", "#38bdf8", "CPU Load History (%)"), barChart("ram_pct", "#a78bfa", "RAM Utilization History (%)")));
      slot.appendChild(
        el("section", { class: "glass-card data-table-wrap" },
          el("div", { class: "card-head" }, el("h3", { class: "card-title" }, "Recent Telemetry Samples (30-day bounded retention)")),
          el("table", { class: "data-table" },
            el("thead", {}, el("tr", {}, el("th", {}, "Recorded"), el("th", {}, "CPU"), el("th", {}, "RAM"), el("th", {}, "Disk"), el("th", {}, "GPU / VRAM"), el("th", {}, "Services Healthy"))),
            el("tbody", {}, ...samples.slice(-15).reverse().map((s) =>
              el("tr", {},
                el("td", { class: "mono-muted" }, new Date(s.recorded_at).toLocaleString()),
                el("td", { class: "mono" }, `${s.cpu_pct}%`),
                el("td", { class: "mono" }, `${s.ram_pct}%`),
                el("td", { class: "mono" }, `${s.disk_pct}%`),
                el("td", { class: "mono-muted" }, s.gpu_temp_c != null ? `${s.gpu_temp_c}°C / ${s.gpu_util_pct ?? "—"}%` : "—"),
                el("td", { class: "mono" }, `${s.services_healthy}/${s.services_total}`)
              )
            ))
          )
        )
      );
    }

    // --- #4 Interactive Infrastructure Topology ---
    async function renderTopology() {
      const g = await N().api("/nexus-api/topology/graph");
      const nodes = g.nodes || [];
      const edges = g.edges || [];
      slot.textContent = "";

      const groups = [
        { kind: "network", title: "Network Gateway" },
        { kind: "host", title: "Physical Hosts" },
        { kind: "service", title: "Services & Containers (Click any node to manage)" },
        { kind: "terminal", title: "ASTRA Terminals" },
      ];

      slot.appendChild(
        el("div", { class: "glass-card" },
          el("div", { class: "card-head" },
            el("h3", { class: "card-title" }, `Live Infrastructure Dependency Topology (${nodes.length} nodes · ${edges.length} edges)`),
            N().statusPill(g.degraded_count ? `${g.degraded_count} Degraded` : "All Dependencies Healthy", g.degraded_count ? "warn" : "ok")
          ),
          ...groups.map((grp) => {
            const items = nodes.filter((n) => n.kind === grp.kind);
            if (!items.length) return null;
            return el("div", { style: "margin-top:12px" },
              el("h4", { class: "detail-subhead" }, grp.title),
              el("div", { style: "display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:10px" }, ...items.map((n) => {
                const deps = edges.filter((e) => e.from === n.id && e.kind === "depends_on");
                const border = n.status === "offline" ? "#f87171" : (n.status === "degraded" || n.impacted ? "#fbbf24" : "rgba(52,211,153,0.4)");
                return el("button", {
                  type: "button",
                  class: "glass-card",
                  style: `text-align:left;cursor:pointer;padding:10px 12px;border-color:${border};display:flex;flex-direction:column;gap:4px`,
                  onClick: () => {
                    if (n.view === "service-detail" && window.NexusPlatform) window.NexusPlatform.openService(n.param);
                    else N().navigate(n.view || "hosts-dns");
                  },
                },
                  el("div", { style: "display:flex;justify-content:space-between;align-items:center;gap:6px;width:100%" },
                    el("strong", { style: "font-size:0.86rem" }, n.label),
                    N().statusPill(n.impacted ? "IMPACTED" : n.status, n.impacted ? "warn" : N().severityKind(n.status))
                  ),
                  el("span", { class: "mono-muted", style: "font-size:0.73rem" }, `${n.host}${n.ip ? " · " + n.ip : ""}`),
                  deps.length ? el("span", { class: "mono-muted", style: "font-size:0.71rem" }, `Depends on: ${deps.map((d) => d.to).join(", ")}`) : null
                );
              }))
            );
          })
        )
      );
    }

    // --- #5 Network Observatory ---
    async function renderNetwork() {
      const d = await N().api("/nexus-api/network/observatory");
      const dns = d.dns || {};
      const devs = d.devices || [];
      const newDevs = d.new_devices_24h || [];
      const unusual = d.unusual_activity || [];
      const avail = d.measurement_availability || {};
      slot.textContent = "";

      slot.appendChild(
        el("div", { class: "home-kpi-strip" },
          el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "DNS Queries"), el("strong", { class: "kpi-val" }, String(dns.total_queries ?? "—"))),
          el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "Blocked %"), el("strong", { class: "kpi-val" }, dns.blocked_pct != null ? `${dns.blocked_pct}%` : "—")),
          el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "Known Devices"), el("strong", { class: "kpi-val" }, String(devs.length))),
          el("div", { class: `kpi-mini glass-card ${newDevs.length ? "kpi-warn" : ""}` }, el("span", { class: "kpi-label" }, "New (24h)"), el("strong", { class: "kpi-val" }, String(newDevs.length))),
          el("div", { class: `kpi-mini glass-card ${unusual.length ? "kpi-warn" : ""}` }, el("span", { class: "kpi-label" }, "Unusual DNS"), el("strong", { class: "kpi-val" }, String(unusual.length)))
        )
      );

      slot.appendChild(
        el("div", { class: "view-grid-2" },
          el("section", { class: "glass-card" },
            el("div", { class: "card-head" }, el("h3", { class: "card-title" }, "Measurement Honesty (Measured vs Unavailable)")),
            el("div", { class: "feed-list" }, ...Object.entries(avail).map(([k, v]) =>
              el("div", { class: "feed-item" }, el("span", { class: "mono" }, k), N().statusPill(v.startsWith("measured") ? "Measured" : "Unavailable", v.startsWith("measured") ? "ok" : "info"))
            )),
            el("p", { class: "mono-muted", style: "font-size:0.75rem;margin-top:6px" }, avail.deco_wan_bandwidth_and_mesh_backhaul || "")
          ),
          el("section", { class: "glass-card" },
            el("div", { class: "card-head" }, el("h3", { class: "card-title" }, "Unusual DNS & Newly Connected Devices")),
            unusual.length || newDevs.length
              ? el("div", { class: "feed-list" },
                  ...unusual.map((u) => el("div", { class: "feed-item" }, el("span", {}, `${u.device}: ${u.reason}`), N().statusPill("Unusual", "warn"))),
                  ...newDevs.slice(0, 8).map((nd) => el("div", { class: "feed-item" }, el("span", {}, `New device: ${nd.name || nd.ip} (${nd.mac || nd.source})`), N().statusPill("New 24h", "info")))
                )
              : el("div", { class: "empty-state" }, "No unusual DNS spikes or newly connected devices in the last 24 hours.")
          )
        )
      );

      slot.appendChild(
        el("section", { class: "glass-card data-table-wrap" },
          el("div", { class: "card-head" }, el("h3", { class: "card-title" }, `Network Device Inventory (${devs.length})`)),
          devs.length
            ? el("table", { class: "data-table" },
                el("thead", {}, el("tr", {}, el("th", {}, "Device / Host"), el("th", {}, "IP"), el("th", {}, "MAC"), el("th", {}, "Source"), el("th", {}, "DNS Queries / Blocked"), el("th", {}, "Last Seen"))),
                el("tbody", {}, ...devs.slice(0, 60).map((dv) =>
                  el("tr", {},
                    el("td", {}, el("strong", {}, dv.name || dv.ip), dv.is_new ? el("span", { class: "pill info", style: "margin-left:6px" }, "NEW") : null),
                    el("td", { class: "mono" }, dv.ip || "—"),
                    el("td", { class: "mono-muted" }, dv.mac || "—"),
                    el("td", { class: "mono-muted" }, dv.source),
                    el("td", { class: "mono-muted" }, dv.query_count ? `${dv.query_count} (${dv.blocked_count} blocked)` : "—"),
                    el("td", { class: "mono-muted" }, N().fmtRelative(dv.last_seen))
                  )
                ))
              )
            : el("div", { class: "empty-state" }, "No ARP or AdGuard clients discovered yet.")
        )
      );
    }

    // --- #6 Operational Intelligence ---
    async function renderIntelligence() {
      const d = await N().api("/nexus-api/intelligence/correlations");
      const list = d.correlations || [];
      slot.textContent = "";
      slot.appendChild(
        el("section", { class: "glass-card" },
          el("div", { class: "card-head" },
            el("h3", { class: "card-title" }, "Correlated Incident & Root-Cause Analysis"),
            N().statusPill(list.length ? `${list.length} Finding(s)` : "All Systems Correlated Healthy", list.length ? "warn" : "ok")
          ),
          list.length
            ? el("div", { class: "feed-list" }, ...list.map((c) =>
                el("div", { class: "glass-card", style: "margin-bottom:8px;padding:12px" },
                  el("div", { class: "card-head" },
                    el("strong", {}, `${c.service_name} (${c.host})`),
                    el("div", { class: "cc-att-actions" },
                      N().statusPill(c.severity.toUpperCase(), c.severity === "critical" ? "crit" : "warn"),
                      A().actionButton({ label: "Inspect Service →", className: "btn-primary btn-xs", onClick: () => window.NexusPlatform?.openService(c.service_id) })
                    )
                  ),
                  el("p", { style: "margin:6px 0" }, c.root_cause),
                  el("p", { class: "mono-muted", style: "font-size:0.78rem;margin:4px 0" }, `Evidence: ${(c.evidence || []).join(" · ")}`),
                  el("p", { style: "font-size:0.82rem;color:#6ee7b7;margin:4px 0" }, `Recommended Action: ${c.recommended_action}`)
                )
              ))
            : el("div", { class: "empty-state" }, "No correlated service outages, dependency cascades, or storage pressure detected.")
        )
      );
    }

    // --- #7 Automation Studio ---
    async function renderAutomation() {
      const d = await N().api("/nexus-api/automation/workflows");
      const wfs = d.workflows || [];
      const runs = d.runs || [];
      const acts = d.available_actions || [];
      slot.textContent = "";

      const nameIn = el("input", { class: "apex-input", placeholder: "Workflow name", "aria-label": "Workflow name" });
      const trigSel = el("select", { class: "apex-input", "aria-label": "Trigger type" },
        ...["manual", "schedule", "incident", "sentinel"].map((t) => el("option", { value: t }, `Trigger: ${t}`))
      );
      const condIn = el("input", { class: "apex-input", placeholder: "Condition (optional, e.g. plex == operational)", "aria-label": "Condition" });
      const actSel = el("select", { class: "apex-input", "aria-label": "Registered action" },
        ...acts.map((a) => el("option", { value: a.name }, `${a.name} (${a.risk_tier})`))
      );
      const paramIn = el("input", { class: "apex-input", value: "{}", placeholder: 'Action JSON params (e.g. {"section_key":"1"})', "aria-label": "Action JSON params" });
      const appChk = el("input", { type: "checkbox", checked: true });

      slot.appendChild(
        el("section", { class: "glass-card" },
          el("div", { class: "card-head" }, el("h3", { class: "card-title" }, "Visual Workflow Builder (Admin Unlock Required to Save/Run)")),
          el("div", { class: "audit-filters", style: "grid-template-columns:1.5fr 1fr 1.5fr" }, nameIn, trigSel, condIn),
          el("div", { class: "audit-filters", style: "grid-template-columns:1.5fr 1.5fr auto;margin-top:8px;align-items:center" },
            actSel, paramIn,
            el("label", { style: "display:flex;align-items:center;gap:6px;font-size:0.82rem" }, appChk, "Require Approval")
          ),
          el("div", { style: "margin-top:8px" },
            A().actionButton({
              label: "Save Workflow",
              className: "btn-primary btn-sm",
              onClick: async () => {
                let parsed = {};
                try { parsed = JSON.parse(paramIn.value || "{}"); } catch { parsed = {}; }
                await N().api("/nexus-api/automation/workflows", {
                  method: "POST",
                  body: JSON.stringify({
                    name: nameIn.value.trim() || "Untitled Workflow",
                    trigger_type: trigSel.value,
                    condition: condIn.value.trim(),
                    action_name: actSel.value,
                    action_params: parsed,
                    requires_approval: appChk.checked,
                    enabled: true,
                  }),
                });
                loadTab();
              },
            })
          )
        )
      );

      slot.appendChild(
        el("div", { class: "view-grid-2" },
          el("section", { class: "glass-card" },
            el("div", { class: "card-head" }, el("h3", { class: "card-title" }, `Configured Workflows (${wfs.length})`)),
            el("div", { class: "feed-list" }, ...wfs.map((w) =>
              el("div", { class: "feed-item" },
                el("div", { class: "feed-item-main" },
                  el("div", { class: "feed-item-title" }, w.name, " ", N().statusPill(w.trigger_type, "info")),
                  el("div", { class: "feed-item-meta" }, `Action: ${w.action_name} · ${w.requires_approval ? "Approval Required" : "Direct"} · Last: ${w.last_status || "never"}`)
                ),
                el("div", { class: "cc-att-actions" },
                  A().actionButton({ label: "Dry Run", className: "btn-ghost btn-xs", onClick: async () => { await N().api(`/nexus-api/automation/workflows/${encodeURIComponent(w.id)}/dry-run`, { method: "POST" }); loadTab(); } }),
                  A().actionButton({ label: "Run", className: "btn-primary btn-xs", onClick: async () => { await N().api(`/nexus-api/automation/workflows/${encodeURIComponent(w.id)}/run`, { method: "POST" }); loadTab(); } })
                )
              )
            ))
          ),
          el("section", { class: "glass-card" },
            el("div", { class: "card-head" }, el("h3", { class: "card-title" }, `Execution History (${runs.length})`)),
            runs.length
              ? el("div", { class: "feed-list" }, ...runs.slice(0, 12).map((r) =>
                  el("div", { class: "feed-item" },
                    el("div", { class: "feed-item-main" }, el("div", { class: "feed-item-title" }, `${r.workflow_name} (${r.mode})`), el("div", { class: "feed-item-meta" }, `${new Date(r.ran_at).toLocaleString()} · ${r.detail}`)),
                    N().statusPill(r.status, r.status === "succeeded" || r.status === "simulated" ? "ok" : "warn")
                  )
                ))
              : el("div", { class: "empty-state" }, "No workflow runs recorded yet.")
          )
        )
      );
    }

    // --- #8 PROJECT AUTONOMY Control Center & #7 Operational Tools ---
    async function renderAutonomyAndWorkspace() {
      const [ctrl, prefD, stor, wrk, cap] = await Promise.all([
        N().api("/nexus-api/autonomy/control"),
        N().api("/nexus-api/workspace/preferences"),
        N().api("/nexus-api/storage/analysis").catch(() => ({})),
        N().api("/nexus-api/workers/overview").catch(() => ({ internal_workers: [], systemd_timers: [] })),
        N().api("/nexus-api/capabilities/audit").catch(() => ({ services: [] })),
      ]);
      const w = ctrl.worker || {};
      const policies = ctrl.policies || [];
      const events = ctrl.events || [];
      const widgets = prefD.widgets || [];
      slot.textContent = "";

      const setWorker = async (patch) => {
        await N().api("/nexus-api/autonomy/worker", { method: "PUT", body: patch });
        loadTab();
      };
      slot.appendChild(
        el("section", { class: "glass-card" },
          el("div", { class: "card-head" },
            el("div", {},
              el("h3", { class: "card-title" }, "PROJECT AUTONOMY — Autonomous Recovery Worker"),
              el("span", { class: "card-subtitle" }, `Heartbeat: ${w.heartbeat_at ? N().fmtRelative(w.heartbeat_at) : "initializing"} · Last Run: ${w.last_run_at ? N().fmtRelative(w.last_run_at) : "pending"} · Next: ${w.next_run_at ? N().fmtRelative(w.next_run_at) : "scheduled"}`)
            ),
            el("div", { class: "cc-att-actions" },
              N().statusPill(w.maintenance_mode ? "MAINTENANCE" : (w.paused ? "PAUSED" : (w.enabled ? "ACTIVE" : "DISABLED")), w.maintenance_mode || w.paused ? "warn" : (w.enabled ? "ok" : "info")),
              A().actionButton({ label: w.paused ? "Resume" : "Pause", className: "btn-ghost btn-xs", onClick: () => setWorker({ paused: !w.paused }) }),
              A().actionButton({ label: w.maintenance_mode ? "Exit Maint" : "Maintenance", className: "btn-ghost btn-xs", onClick: () => setWorker({ maintenance_mode: !w.maintenance_mode }) }),
              A().actionButton({ label: "Run Now", className: "btn-primary btn-xs", onClick: async () => { await N().api("/nexus-api/autonomy/run-now", { method: "POST" }); loadTab(); } })
            )
          ),
          el("div", { class: "home-kpi-strip" },
            el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "Total Runs"), el("strong", { class: "kpi-val" }, String(w.runs_total || 0))),
            el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "Auto Recoveries"), el("strong", { class: "kpi-val" }, String(w.auto_recoveries_total || 0))),
            el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "Success Rate"), el("strong", { class: "kpi-val" }, `${w.success_rate_pct ?? 100}%`)),
            el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "Unresolved"), el("strong", { class: "kpi-val" }, String((ctrl.unresolved_incidents || []).length)))
          )
        )
      );

      slot.appendChild(
        el("div", { class: "view-grid-2" },
          el("section", { class: "glass-card" },
            el("div", { class: "card-head" }, el("h3", { class: "card-title" }, "Per-Service Recovery Policies"), el("span", { class: "pill info" }, "Loop-Protected")),
            el("div", { class: "feed-list" }, ...policies.map((p) => {
              const sel = el("select", { class: "apex-input", "aria-label": `Autonomy mode for ${p.service_id}` },
                el("option", { value: "observe_only", selected: p.mode === "observe_only" }, "Observe Only"),
                el("option", { value: "approval_required", selected: p.mode === "approval_required" }, "Approval Required"),
                el("option", { value: "auto_low_risk", selected: p.mode === "auto_low_risk", disabled: !p.eligible_for_auto }, p.eligible_for_auto ? "Auto Low-Risk" : "Auto (Safety Locked)")
              );
              sel.addEventListener("change", async () => {
                await N().api("/nexus-api/autonomy/policy", {
                  method: "PUT",
                  body: { service_id: p.service_id, mode: sel.value, max_restarts_30m: p.max_restarts_30m, cooldown_sec: p.cooldown_sec },
                });
                loadTab();
              });
              return el("div", { class: "feed-item" },
                el("div", { class: "feed-item-main" },
                  el("div", { class: "feed-item-title" }, p.service_id),
                  el("div", { class: "feed-item-meta" }, `Max ${p.max_restarts_30m} restarts / 30m · Cooldown ${p.cooldown_sec}s`)
                ),
                el("div", { class: "cc-att-actions" },
                  sel,
                  A().actionButton({ label: "Resolve", className: "btn-ghost btn-xs", onClick: async () => { const r = await N().api(`/nexus-api/resolve/${encodeURIComponent(p.service_id)}`, { method: "POST" }); N().toast(r.detail || "Done"); loadTab(); } })
                )
              );
            }))
          ),
          el("section", { class: "glass-card" },
            el("div", { class: "card-head" },
              el("h3", { class: "card-title" }, `Storage Analysis & Safe Cleanup (${stor.root_used_pct ?? "—"}% used)`),
              A().actionButton({
                label: "Preview Safe Cleanup",
                className: "btn-ghost btn-xs",
                onClick: async () => {
                  const pr = await N().api("/nexus-api/storage/cleanup", { method: "POST", body: { dry_run: true, targets: ["tmp_staging"] } });
                  N().toast(`Dry run: ${(pr.would_remove || []).length} staging file(s), ${N().fmtBytes(pr.reclaimable_bytes || 0)} reclaimable.`);
                },
              })
            ),
            el("div", { class: "feed-list" },
              ...(stor.directories || []).map((d) => el("div", { class: "feed-item" }, el("span", {}, `${d.label} (${d.path})`), el("span", { class: "mono" }, `${d.size_mb} MB`))),
              ...(wrk.systemd_timers || []).slice(0, 5).map((t) => el("div", { class: "feed-item" }, el("span", { class: "mono" }, t.unit), el("span", { class: "mono-muted" }, t.purpose)))
            )
          )
        )
      );

      slot.appendChild(
        el("div", { class: "view-grid-2" },
          el("section", { class: "glass-card" },
            el("div", { class: "card-head" }, el("h3", { class: "card-title" }, `Capability Explorer (${(cap.services || []).length} services)`)),
            el("div", { class: "feed-list" }, ...(cap.services || []).slice(0, 12).map((s) =>
              el("div", { class: "feed-item" },
                el("div", { class: "feed-item-main" },
                  el("div", { class: "feed-item-title" }, `${s.name} (${s.host})`),
                  el("div", { class: "feed-item-meta" }, `Controls: ${(s.executable_controls || []).join(", ")}` + ((s.unsupported_gaps || []).length ? ` · Gaps: ${s.unsupported_gaps[0]}` : ""))
                ),
                N().statusPill(s.auto_recovery_eligible ? "Auto-Eligible" : "Manual Only", s.auto_recovery_eligible ? "ok" : "info")
              )
            ))
          ),
          el("section", { class: "glass-card" },
            el("div", { class: "card-head" }, el("h3", { class: "card-title" }, "Workspace Customization & Recovery History")),
            el("div", { class: "feed-list" },
              ...widgets.map((wg) => {
                const cb = el("input", { type: "checkbox", checked: !!wg.enabled });
                cb.addEventListener("change", async () => {
                  wg.enabled = cb.checked;
                  await N().api("/nexus-api/workspace/preferences", {
                    method: "PUT",
                    body: { pinned_services: prefD.pinned_services || [], favorite_views: prefD.favorite_views || [], widgets },
                  });
                });
                return el("div", { class: "feed-item" }, el("label", {}, cb, " ", wg.label), N().statusPill(wg.enabled ? "Visible" : "Hidden", wg.enabled ? "ok" : "info"));
              }),
              ...events.slice(0, 6).map((e) => el("div", { class: "feed-item" }, el("span", {}, `${e.service_id}: ${e.decision}`), N().statusPill(e.verified ? "Verified" : e.mode, e.verified ? "ok" : "warn")))
            )
          )
        )
      );
    }

    draw();
  }

  window.NexusIOC = { renderIocHub };
  if (window.NEXUS && typeof window.NEXUS.registerView === "function") {
    window.NEXUS.registerView("ioc-hub", renderIocHub);
  }
})();
