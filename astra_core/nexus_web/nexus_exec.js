/* PROJECT NEXUS — Checkpoint 4 Operational Execution UI
 * Operational Automation Workflows, Secure Config Editor (Diff/Validate/Rollback) & Notifications
 */
(() => {
  "use strict";

  let execTab = "workflows";

  function N() { return window.NEXUS; }
  function A() { return window.NexusActions || window.NEXUSActions; }
  function el(tag, attrs, ...children) { return N().el(tag, attrs, children); }

  function renderOpsAutomation(main) {
    const root = el("section", { class: "view-wrap", "data-view-marker": "ops-automation" });
    main.appendChild(root);

    const tabs = [
      { id: "workflows", label: "Operational Workflows" },
      { id: "brokers", label: "Cross-Host Brokers & Ops" },
      { id: "config-editor", label: "Config Editor (Diff & Rollback)" },
      { id: "notifications", label: "Notifications & Storm Guard" },
    ];

    async function load() {
      root.textContent = "";
      root.appendChild(
        el("div", { class: "view-header" },
          el("div", {},
            el("h2", { class: "view-title" }, "Operational Execution & Automation"),
            el("p", { class: "view-sub" }, "Diagnostic workflows, validated allowlisted configuration editing with diff/rollback, and notification storm governance")
          ),
          A().actionButton({ label: "Refresh", className: "btn-primary btn-sm", onClick: load })
        )
      );

      root.appendChild(
        el("div", { class: "segmented-bar", role: "tablist" }, ...tabs.map((t) =>
          el("button", {
            type: "button", class: "seg-btn", role: "tab",
            "aria-selected": execTab === t.id ? "true" : "false",
            onClick: () => { execTab = t.id; load(); },
          }, t.label)
        ))
      );

      const body = el("div", { class: "view-wrap" });
      root.appendChild(body);
      if (execTab === "workflows") await drawWorkflows(body, load);
      else if (execTab === "brokers") await drawBrokers(body);
      else if (execTab === "config-editor") await drawConfigEditor(body);
      else await drawNotifications(body);
    }

    async function drawWorkflows(body, refresh) {
      const d = await N().api("/nexus-api/workflows");
      body.appendChild(
        el("section", { class: "glass-card" },
          el("div", { class: "card-head" }, el("h3", { class: "card-title" }, "Registered Diagnostic Workflows"), el("span", { class: "pill info" }, "Auto-remediate Off by Default")),
          el("div", { class: "feed-list" }, ...(d.workflows || []).map((w) =>
            el("div", { class: "feed-item" },
              el("div", { class: "feed-item-main" }, el("div", { class: "feed-item-title" }, w.name), el("div", { class: "feed-item-meta" }, `${w.schedule} · ${w.description}`)),
              A().actionButton({
                label: "Run Now", className: "btn-primary btn-xs",
                onClick: async (b) => { await A().execute({ action: "workflow.run", target: w.id, params: { workflow_id: w.id }, buttonEl: b }); refresh(); },
              })
            )
          ))
        )
      );
      const runs = d.recent_runs || [];
      body.appendChild(
        el("section", { class: "glass-card" },
          el("div", { class: "card-head" }, el("h3", { class: "card-title" }, `Recent Workflow Executions (${runs.length})`)),
          runs.length
            ? el("div", { class: "feed-list" }, ...runs.slice(0, 12).map((r) =>
                el("div", { class: "feed-item" },
                  el("div", { class: "feed-item-main" }, el("div", { class: "feed-item-title" }, r.summary), el("div", { class: "feed-item-meta" }, `${r.id} · ${r.duration_ms} ms · ${N().fmtRelative(r.started_at)}`)),
                  N().statusPill(r.status.toUpperCase(), r.status === "passed" ? "ok" : "warn")
                )
              ))
            : el("div", { class: "empty-state" }, "No workflow executions recorded yet.")
        )
      );
    }

    async function drawConfigEditor(body) {
      const list = await N().api("/nexus-api/config/list");
      const sel = el("select", { class: "apex-input" }, ...(list.configs || []).map((c) => el("option", { value: c.id }, `${c.label} (${c.path})`)));
      const ta = el("textarea", { class: "apex-input mono", rows: "12", style: "font-family:ui-monospace,monospace;font-size:0.82rem" });
      const diffPre = el("pre", { class: "log-pre" }, "Select a configuration file, make edits, and click 'Preview Diff & Validate' before saving.");

      async function loadFile() {
        try {
          const r = await N().api(`/nexus-api/config/read/${encodeURIComponent(sel.value)}`);
          ta.value = r.content || "";
          diffPre.textContent = `Loaded ${r.path} (${r.format}).`;
        } catch (e) { ta.value = ""; diffPre.textContent = e?.message || "Unreadable"; }
      }
      sel.addEventListener("change", loadFile);

      body.appendChild(
        el("section", { class: "glass-card apex-form" },
          el("div", { class: "card-head" }, el("h3", { class: "card-title" }, "Allowlisted Configuration Editor (Validated Diff + Atomic Rollback)")),
          sel,
          ta,
          el("div", { class: "cc-att-actions" },
            A().actionButton({
              label: "Preview Diff & Validate", className: "btn-ghost btn-sm",
              onClick: async () => {
                const r = await N().api("/nexus-api/config/diff", { method: "POST", body: { config_id: sel.value, proposed_content: ta.value } });
                diffPre.textContent = `Valid: ${r.valid} (${r.validation_message})\n\n${r.diff || "(No changes)"}`;
              },
            }),
            A().actionButton({
              label: "Save with Backup", className: "btn-primary btn-sm",
              onClick: async (b) => {
                const res = await A().execute({
                  action: "config.save", target: sel.value,
                  params: { config_id: sel.value, proposed_content: ta.value },
                  confirmTitle: "Save Configuration Change?",
                  confirmDesc: `Validate, snapshot a backup revision, and atomically write '${sel.value}'?`,
                  riskTier: "sensitive", buttonEl: b,
                });
                if (res.ok) loadFile();
              },
            }),
            A().actionButton({
              label: "Rollback Previous", className: "btn-danger btn-sm",
              onClick: async (b) => {
                const res = await A().execute({
                  action: "config.rollback", target: sel.value,
                  params: { config_id: sel.value },
                  confirmTitle: "Rollback Configuration?",
                  confirmDesc: `Restore '${sel.value}' to its previous backup revision?`,
                  riskTier: "sensitive", buttonEl: b,
                });
                if (res.ok) loadFile();
              },
            })
          ),
          diffPre
        )
      );
      loadFile();
    }

    async function drawNotifications(body) {
      const d = await N().api("/nexus-api/notifications/overview");
      const sp = d.storm_protections || {};
      const mt = d.mobile_telemetry || {};
      body.appendChild(
        el("section", { class: "glass-card" },
          el("div", { class: "card-head" }, el("h3", { class: "card-title" }, "Notification Administration & Storm Protections"), N().statusPill(d.mobile_status, N().severityKind(d.mobile_status))),
          el("div", { class: "feed-list" },
            el("div", { class: "feed-item" }, el("span", {}, "FILES 3-Sample Debounce & Hysteresis"), N().statusPill(sp.files_host_3_sample_debounce ? "Active" : "Off", "ok")),
            el("div", { class: "feed-item" }, el("span", {}, "SQLite Dedup & Cooldown (push.sqlite3)"), N().statusPill(sp.push_dedup_cooldown_sqlite ? "Active" : "Off", "ok")),
            el("div", { class: "feed-item" }, el("span", {}, "Update Notices Separated from Alerts"), N().statusPill(sp.update_notices_separated_from_alerts ? "Active" : "Off", "ok")),
            el("div", { class: "feed-item" }, el("span", {}, "Active Push Subscriptions / 1h Failures"), el("span", { class: "mono" }, `${mt.active_subscriptions_count ?? "—"} active · ${mt.delivery_failures_1h ?? 0} failures`))
          )
        )
      );
    }

    async function drawBrokers(body) {
      const d = await N().api("/nexus-api/brokers/status");
      const b = d.brokers || {};
      body.appendChild(
        el("section", { class: "glass-card" },
          el("div", { class: "card-head" }, el("h3", { class: "card-title" }, "Cross-Host Scoped Execution Brokers"), el("span", { class: "pill ok" }, `${(d.managed_services || []).length} Managed Services`)),
          el("div", { class: "feed-list" }, ...Object.entries(b).map(([host, info]) =>
            el("div", { class: "feed-item" },
              el("div", { class: "feed-item-main" }, el("div", { class: "feed-item-title" }, host), el("div", { class: "feed-item-meta" }, info.broker || info.error || "Scoped broker")),
              N().statusPill(info.ok ? "ONLINE" : "CHECK", info.ok ? "ok" : "warn")
            )
          ))
        )
      );
      const ops = d.recent_operations || [];
      body.appendChild(
        el("section", { class: "glass-card" },
          el("div", { class: "card-head" }, el("h3", { class: "card-title" }, `Durable Cross-Host Operations (${ops.length})`)),
          ops.length
            ? el("div", { class: "feed-list" }, ...ops.map((o) =>
                el("div", { class: "feed-item" },
                  el("div", { class: "feed-item-main" }, el("div", { class: "feed-item-title" }, o.summary), el("div", { class: "feed-item-meta" }, `${o.id} · ${o.host} · ${o.operation} · ${N().fmtRelative(o.updated_at)}`)),
                  N().statusPill(o.state, o.state === "verified_successful" ? "ok" : o.state === "failed" ? "crit" : "warn")
                )
              ))
            : el("div", { class: "empty-state" }, "No cross-host broker operations recorded yet.")
        )
      );
    }

    load();
  }

  window.NexusExec = { renderOpsAutomation };
  if (window.NEXUS && typeof window.NEXUS.registerView === "function") {
    window.NEXUS.registerView("ops-automation", renderOpsAutomation);
  }
})();
