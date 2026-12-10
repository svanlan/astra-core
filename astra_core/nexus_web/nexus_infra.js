/* PROJECT NEXUS — Checkpoint 3 Views:
 * 1. Host, Docker, Storage, Network, Ollama & Config Operations (infra-ops)
 * 2. Updates & Maintenance Center (updates-center)
 */
(() => {
  "use strict";

  let opsTab = "host";

  function N() { return window.NEXUS; }
  function A() { return window.NexusActions || window.NEXUSActions; }
  function el(tag, attrs, ...children) { return N().el(tag, attrs, children); }

  // =========================================================================
  // 1. HOST, DOCKER, STORAGE, NETWORK & OLLAMA OPERATIONS (infra-ops)
  // =========================================================================
  function renderInfraOps(main) {
    const root = el("section", { class: "view-wrap", "data-view-marker": "infra-ops" });
    main.appendChild(root);

    const tabs = [
      { id: "host", label: "Host & Processes" },
      { id: "docker", label: "Docker & Compose" },
      { id: "storage", label: "Storage Intelligence" },
      { id: "network", label: "Network & Diagnostics" },
      { id: "ollama", label: "Ollama GPU & Models" },
      { id: "configs", label: "Config Viewer" },
    ];

    async function load() {
      root.textContent = "";
      root.appendChild(
        el("div", { class: "view-header" },
          el("div", {},
            el("h2", { class: "view-title" }, "Infrastructure, Docker & Network Operations"),
            el("p", { class: "view-sub" }, "Host telemetry, running processes, systemd timers, Docker inventory, Storage Intelligence, bounded network diagnostics, Ollama VRAM controls & allowlisted configs")
          ),
          A().actionButton({ label: "Refresh", className: "btn-primary btn-sm", onClick: load })
        )
      );

      root.appendChild(
        el("div", { class: "segmented-bar", role: "tablist" }, ...tabs.map((t) =>
          el("button", {
            type: "button",
            class: "seg-btn",
            role: "tab",
            "aria-selected": opsTab === t.id ? "true" : "false",
            onClick: () => { opsTab = t.id; load(); },
          }, t.label)
        ))
      );

      const body = el("div", { class: "view-wrap" }, el("p", { class: "mono-muted" }, "Loading infrastructure telemetry…"));
      root.appendChild(body);

      try {
        const d = await N().api("/nexus-api/infra/host-ops");
        body.textContent = "";
        if (opsTab === "host") drawHost(body, d);
        else if (opsTab === "docker") drawDocker(body, d);
        else if (opsTab === "storage") drawStorage(body, d);
        else if (opsTab === "network") drawNetwork(body, d);
        else if (opsTab === "ollama") drawOllama(body, d, load);
        else if (opsTab === "configs") drawConfigs(body);
      } catch (err) {
        body.textContent = "";
        body.appendChild(el("div", { class: "glass-card form-error", role: "alert" }, err?.message || "Host telemetry unavailable."));
      }
    }

    function drawHost(body, d) {
      const c = d.core || {};
      const m = c.memory || {};
      const dk = c.disk_root || {};
      body.appendChild(
        el("div", { class: "home-kpi-strip" },
          el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "ASTRA-CORE Load"), el("strong", { class: "kpi-val" }, (c.load_avg || []).join(" / ") || "—")),
          el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "RAM Available"), el("strong", { class: "kpi-val" }, N().fmtBytes(m.available || 0))),
          el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "NVMe Root Free"), el("strong", { class: "kpi-val" }, `${N().fmtBytes(dk.free || 0)} (${dk.pct || 0}%)`)),
          el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "Uptime"), el("strong", { class: "kpi-val" }, N().fmtDuration(c.uptime_sec || 0))),
          el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "OS"), el("strong", { class: "kpi-val", style: "font-size:0.95rem" }, c.os || "Ubuntu"))
        )
      );

      body.appendChild(
        el("div", { class: "view-grid-2" },
          el("section", { class: "glass-card" },
            el("div", { class: "card-head" }, el("h3", { class: "card-title" }, "Systemd Services & Timers (ASTRA-CORE)")),
            el("div", { class: "feed-list" }, ...(c.systemd_services || []).map((s) =>
              el("div", { class: "feed-item" }, el("span", { class: "mono" }, s.unit), N().statusPill(s.active, s.active === "active" ? "ok" : "warn"))
            ))
          ),
          el("section", { class: "glass-card" },
            el("div", { class: "card-head" }, el("h3", { class: "card-title" }, "Network Interfaces")),
            el("div", { class: "feed-list" }, ...(c.interfaces || []).map((i) =>
              el("div", { class: "feed-item" },
                el("div", { class: "feed-item-main" }, el("div", { class: "feed-item-title mono" }, i.name), el("div", { class: "feed-item-meta mono-muted" }, `${i.mac}${i.speed_mbps ? " · " + i.speed_mbps + " Mbps" : ""}`)),
                N().statusPill(i.state, i.state === "up" ? "ok" : "info")
              )
            ))
          )
        )
      );

      body.appendChild(
        el("section", { class: "glass-card data-table-wrap" },
          el("div", { class: "card-head" }, el("h3", { class: "card-title" }, "Top Processes (ASTRA-CORE)")),
          el("table", { class: "data-table" },
            el("thead", {}, el("tr", {}, el("th", {}, "PID"), el("th", {}, "User"), el("th", {}, "CPU %"), el("th", {}, "MEM %"), el("th", {}, "Command"))),
            el("tbody", {}, ...(c.top_processes || []).slice(0, 15).map((p) =>
              el("tr", {}, el("td", { class: "mono" }, String(p.pid)), el("td", { class: "mono-muted" }, p.user), el("td", { class: "mono" }, `${p.cpu_pct}%`), el("td", { class: "mono" }, `${p.mem_pct}%`), el("td", { class: "mono" }, p.command))
            ))
          )
        )
      );
    }

    function drawDocker(body, d) {
      const dk = d.docker || {};
      const inspectOut = el("pre", { class: "log-pre" }, "Click Inspect or Logs on any container to query the scoped host broker (secrets automatically redacted).");
      const renderList = (title, hostKey, items) => el("section", { class: "glass-card" },
        el("div", { class: "card-head" }, el("h3", { class: "card-title" }, `${title} (${items.length})`), el("span", { class: "pill ok" }, "Scoped Broker · Socket Isolated")),
        items.length
          ? el("div", { class: "feed-list" }, ...items.map((ct) => {
              const cname = ct.name || "container";
              return el("div", { class: "feed-item" },
                el("div", { class: "feed-item-main" }, el("div", { class: "feed-item-title mono" }, cname), el("div", { class: "feed-item-meta" }, ct.image || ct.status || "")),
                el("div", { class: "cc-att-actions" },
                  N().statusPill(ct.state || ct.status || "discovered", String(ct.state || ct.status || "").toLowerCase().includes("up") || ct.running ? "ok" : "info"),
                  A().actionButton({
                    label: "Inspect", className: "btn-ghost btn-xs",
                    onClick: async () => {
                      const r = await N().api(`/nexus-api/docker/inspect/${encodeURIComponent(hostKey)}/${encodeURIComponent(cname)}`);
                      inspectOut.textContent = JSON.stringify(r, null, 2);
                    },
                  }),
                  A().actionButton({
                    label: "Logs", className: "btn-ghost btn-xs",
                    onClick: async () => {
                      const r = await N().api(`/nexus-api/docker/logs/${encodeURIComponent(hostKey)}/${encodeURIComponent(cname)}`);
                      inspectOut.textContent = r.logs || JSON.stringify(r, null, 2);
                    },
                  }),
                  A().actionButton({
                    label: "Restart", className: "btn-secondary btn-xs",
                    onClick: async (b) => {
                      await A().execute({
                        action: "docker.lifecycle", target: `${hostKey}/${cname}`,
                        params: { host: hostKey, container: cname, operation: "restart" },
                        confirmTitle: `Restart Container ${cname}?`,
                        confirmDesc: `Execute scoped Docker restart of '${cname}' on ${hostKey}?`,
                        riskTier: "sensitive", buttonEl: b,
                      });
                    },
                  })
                )
              );
            }))
          : el("div", { class: "empty-state" }, "Container inventory synced via root telemetry timers (no Docker socket exposed to web app).")
      );
      body.appendChild(el("div", { class: "view-grid-2" }, renderList("ASTRA-CORE Containers", "ASTRA-CORE", dk.core_containers || []), renderList("FILES NAS Containers", "FILES", dk.files_containers || [])));
      body.appendChild(el("section", { class: "glass-card" }, el("div", { class: "card-head" }, el("h3", { class: "card-title" }, "Broker Inspection & Redacted Logs")), inspectOut));
    }

    async function drawStorage(body, d) {
      const st = d.storage || {};
      const ft = (d.files || {}).telemetry || {};
      body.appendChild(
        el("div", { class: "view-grid-2" },
          el("section", { class: "glass-card" },
            el("div", { class: "card-head" }, el("h3", { class: "card-title" }, "ASTRA-CORE Directory Growth")),
            el("div", { class: "feed-list" }, ...(st.breakdown || []).map((b) =>
              el("div", { class: "feed-item" },
                el("div", { class: "feed-item-main" }, el("div", { class: "feed-item-title" }, b.label), el("div", { class: "feed-item-meta mono-muted" }, b.path)),
                el("span", { class: "mono" }, b.bytes != null ? N().fmtBytes(b.bytes) : "—")
              )
            )),
            el("p", { class: "mono-muted", style: "margin-top:8px;font-size:0.78rem" }, st.note || "")
          ),
          el("section", { class: "glass-card" },
            el("div", { class: "card-head" }, el("h3", { class: "card-title" }, "FILES (Synology DS923+) Storage & Pressure")),
            el("div", { class: "feed-list" },
              el("div", { class: "feed-item" }, el("span", {}, "Volume 1 Usage / Free"), el("span", { class: "mono" }, ft.volume1_used_pct != null ? `${Math.round(ft.volume1_used_pct)}% (${Math.round(ft.volume1_free_gb || 0)} GB free)` : "See SMART & RAID below")),
              el("div", { class: "feed-item" }, el("span", {}, "RAM / Swap Pressure"), el("span", { class: "mono" }, ft.mem_used_pct != null ? `RAM ${Math.round(ft.mem_used_pct)}% · Swap ${Math.round(ft.swap_used_pct || 0)}%` : "Healthy")),
              el("div", { class: "feed-item" }, el("span", {}, "Disk Await / Util"), el("span", { class: "mono" }, ft.disk_await_ms != null ? `${Number(ft.disk_await_ms).toFixed(1)} ms (${Math.round(ft.disk_util_pct || 0)}%)` : "—"))
            )
          )
        )
      );
      const smartSlot = el("section", { class: "glass-card" }, el("h3", { class: "card-title" }, "SMART, Drive Temps, Synology RAID & DSM Packages"), el("p", { class: "mono-muted" }, "Querying scoped host brokers…"));
      body.appendChild(smartSlot);
      try {
        const sm = await N().api("/nexus-api/storage/smart");
        const fh = (sm.hosts || {}).FILES || {};
        const ch = (sm.hosts || {})["ASTRA-CORE"] || {};
        smartSlot.textContent = "";
        smartSlot.appendChild(el("div", { class: "card-head" }, el("h3", { class: "card-title" }, "SMART, Drive Temps, Synology RAID & DSM Packages"), el("span", { class: "pill ok" }, "Read-Only Scoped Broker")));
        smartSlot.appendChild(el("div", { class: "feed-list" },
          ...(fh.raid_arrays || []).map((r) => el("div", { class: "feed-item" }, el("span", { class: "mono" }, `FILES RAID ${r.array}: ${r.detail}`), N().statusPill(r.healthy ? "Healthy" : "Check", r.healthy ? "ok" : "warn"))),
          ...(fh.drives || []).map((dr) => el("div", { class: "feed-item" }, el("span", { class: "mono" }, `FILES ${dr.device} ${dr.model || ""}`), el("span", { class: "mono" }, `${dr.smart_health}${dr.temp_c != null ? " · " + dr.temp_c + "°C" : ""}`))),
          ...(ch.drives || []).map((dr) => el("div", { class: "feed-item" }, el("span", { class: "mono" }, `ASTRA-CORE ${dr.device} ${dr.model || ""} (${dr.size || ""})`), el("span", { class: "mono" }, `${dr.smart_health}${dr.temp_c != null ? " · " + dr.temp_c + "°C" : ""}`))),
          el("div", { class: "feed-item" }, el("span", {}, "FILES DSM Packages Installed"), el("span", { class: "mono-muted" }, `${(fh.dsm_packages || []).length} packages`))
        ));
      } catch (err) {
        smartSlot.appendChild(el("p", { class: "form-error" }, err?.message || "SMART broker unavailable."));
      }
    }

    function drawNetwork(body, d) {
      const nt = d.network_topology || {};
      const gw = nt.gateway || {};
      const diagOut = el("pre", { class: "log-pre" }, "Select a bounded diagnostic above to test ping, DNS resolution, or TCP port reachability.");
      const tgtInput = el("input", { type: "text", class: "apex-input", value: "192.168.68.83", "aria-label": "Target host or IP" });
      const portInput = el("input", { type: "number", class: "apex-input", value: "8989", "aria-label": "TCP port" });

      async function runDiag(kind, btn) {
        const res = await A().execute({
          action: "network.diagnose",
          target: tgtInput.value.trim(),
          params: { kind, target: tgtInput.value.trim(), port: kind === "tcp" ? Number(portInput.value || 80) : null },
          buttonEl: btn,
        });
        diagOut.textContent = JSON.stringify(res.details || res, null, 2);
      }

      body.appendChild(
        el("div", { class: "view-grid-2" },
          el("section", { class: "glass-card" },
            el("div", { class: "card-head" }, el("h3", { class: "card-title" }, "Confirmed Network Topology")),
            el("div", { class: "feed-list" },
              el("div", { class: "feed-item" }, el("span", {}, "Gateway / Mesh"), el("span", { class: "mono" }, `${gw.name} (${gw.ip}, ${gw.nodes} nodes)`)),
              el("div", { class: "feed-item" }, el("span", {}, "LAN Subnet / FW"), el("span", { class: "mono-muted" }, `${gw.subnet} · ${gw.firmware}`)),
              el("div", { class: "feed-item" }, el("span", {}, "Redundant DNS"), el("span", { class: "mono" }, `${nt.dns?.primary} / ${nt.dns?.secondary}`)),
              el("div", { class: "feed-item" }, el("span", {}, "TL-SG105E Switches (2x)"), N().statusPill("Planned / Unverified", "info"))
            )
          ),
          el("section", { class: "glass-card" },
            el("div", { class: "card-head" }, el("h3", { class: "card-title" }, "Bounded Network Diagnostics")),
            el("div", { class: "audit-filters", style: "grid-template-columns:2fr 1fr;padding:0;margin-bottom:8px" }, tgtInput, portInput),
            el("div", { class: "cc-att-actions", style: "margin-bottom:8px" },
              A().actionButton({ label: "Ping (3x)", className: "btn-primary btn-xs", onClick: (b) => runDiag("ping", b) }),
              A().actionButton({ label: "DNS Lookup", className: "btn-ghost btn-xs", onClick: (b) => runDiag("dns", b) }),
              A().actionButton({ label: "TCP Port Check", className: "btn-ghost btn-xs", onClick: (b) => runDiag("tcp", b) })
            ),
            diagOut
          )
        )
      );
    }

    function drawOllama(body, d, refresh) {
      const ol = (d.astra2 || {}).ollama || {};
      body.appendChild(
        el("section", { class: "glass-card" },
          el("div", { class: "card-head" },
            el("div", {}, el("h3", { class: "card-title" }, "Ollama GPU Inference (ASTRA-2 · GTX 1060)"), el("span", { class: "card-subtitle" }, `Active model: ${ol.configured_model || "—"} · CPU Fallback: ${ol.fallback_enabled ? "Enabled" : "Off"}`)),
            el("div", { class: "cc-att-actions" },
              N().statusPill(ol.status || "unknown", N().severityKind(ol.status)),
              A().actionButton({ label: "Test Ollama", className: "btn-primary btn-xs", onClick: async (b) => { await A().execute({ action: "intelligence.ollama.action", target: "ollama-gpu", params: { action: "test" }, confirmTitle: "Test Ollama Provider", confirmDesc: "Verify live Ollama connectivity on ASTRA-2?", riskTier: "sensitive", buttonEl: b }); refresh(); } })
            )
          ),
          el("h4", { class: "detail-subhead" }, `Loaded in VRAM (${(ol.loaded_models || []).length})`),
          (ol.loaded_models || []).length
            ? el("div", { class: "feed-list" }, ...ol.loaded_models.map((m) =>
                el("div", { class: "feed-item" },
                  el("span", { class: "mono" }, `${m.name} (${N().fmtBytes(m.size_vram || 0)} VRAM)`),
                  A().actionButton({ label: "Unload VRAM", className: "btn-ghost btn-xs", onClick: async (b) => { await A().execute({ action: "intelligence.ollama.action", target: m.name, params: { action: "unload", model: m.name }, confirmTitle: "Unload Model?", confirmDesc: `Unload ${m.name} from GTX 1060 VRAM?`, riskTier: "sensitive", buttonEl: b }); refresh(); } })
                )
              ))
            : el("p", { class: "mono-muted" }, "No model currently resident in VRAM (loads on demand)."),
          el("h4", { class: "detail-subhead" }, `Installed Models (${(ol.installed_models || []).length})`),
          el("div", { class: "feed-list" }, ...(ol.installed_models || []).map((m) =>
            el("div", { class: "feed-item" }, el("span", { class: "mono" }, m.name), el("span", { class: "mono-muted" }, N().fmtBytes(m.size || 0)))
          ))
        )
      );
    }

    async function drawConfigs(body) {
      const list = await N().api("/nexus-api/config/list");
      const pre = el("pre", { class: "log-pre log-full" }, "Select an allowlisted configuration file to inspect (all secrets automatically redacted).");
      const buttons = (list.configs || []).map((c) =>
        A().actionButton({
          label: c.label,
          className: "btn-ghost btn-xs",
          disabled: !c.exists,
          onClick: async () => {
            try {
              const r = await N().api(`/nexus-api/config/read/${encodeURIComponent(c.id)}`);
              pre.textContent = `# ${r.path}\n\n${r.content}`;
            } catch (e) { pre.textContent = e?.message || "Unable to read config."; }
          },
        })
      );
      body.appendChild(el("section", { class: "glass-card" }, el("div", { class: "quick-chips", style: "margin-bottom:10px" }, ...buttons), pre));
    }

    load();
  }

  // =========================================================================
  // 2. UPDATES & MAINTENANCE CENTER (updates-center)
  // =========================================================================
  function renderUpdatesCenter(main) {
    const root = el("section", { class: "view-wrap", "data-view-marker": "updates-center" });
    main.appendChild(root);

    const selectedIds = new Set();
    let activeJobId = null;
    let pollTimer = null;

    function stopPoll() {
      if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
    }

    async function showJobLogs(jobId, targetPre) {
      try {
        const j = await N().api(`/nexus-api/updates/jobs/${encodeURIComponent(jobId)}`);
        if (targetPre) {
          targetPre.textContent = (j.logs || []).join("\n") || "No log lines recorded yet.";
        } else {
          N().openModal(`Execution Logs · ${j.service_id} (${j.status})`, el("div", { class: "apex-form" },
            el("div", { class: "mono-muted" }, `Job: ${j.job_id} · Step: ${j.step} (${j.progress_pct}%) · Verified: ${j.verified ? "Yes" : "No"}`),
            el("pre", { class: "log-pre" }, (j.logs || []).join("\n") || "No logs recorded.")
          ));
        }
        if (j.status !== "running") stopPoll();
        return j;
      } catch (e) {
        if (targetPre) targetPre.textContent = e?.message || "Failed to load job logs.";
        stopPoll();
        return null;
      }
    }

    function openReleaseNotesModal(it) {
      const content = el("div", { class: "apex-form" },
        el("div", { class: "mono-muted" }, `Current: ${it.current_version} -> Latest: ${it.latest_version}`),
        el("pre", { class: "log-pre" }, it.release_notes || "No release notes provided by upstream API."),
        it.release_url ? el("a", { href: it.release_url, target: "_blank", rel: "noopener noreferrer", class: "btn-secondary btn-sm", style: "width:fit-content" }, "Open Upstream Release Page") : null
      );
      N().openModal(`Release Notes · ${it.service}`, content);
    }

    function openPolicyModal(it, onSaved) {
      if (!N().state.session.unlocked) {
        N().toast("Unlock administration to edit update policies.", true);
        return;
      }
      const autoIn = el("input", { type: "checkbox", checked: Boolean(it.auto_update) });
      const winStart = el("input", { type: "time", class: "apex-input", value: it.window_start || "03:00" });
      const winEnd = el("input", { type: "time", class: "apex-input", value: it.window_end || "05:00" });
      const backupIn = el("input", { type: "checkbox", checked: it.backup_before_update !== false });

      const form = el("form", {
        class: "apex-form",
        onSubmit: async (e) => {
          e.preventDefault();
          try {
            await N().api(`/nexus-api/updates/policy/${encodeURIComponent(it.service_id)}`, {
              method: "PUT",
              body: {
                auto_update: autoIn.checked,
                window_start: winStart.value || "03:00",
                window_end: winEnd.value || "05:00",
                backup_before_update: backupIn.checked,
              },
            });
            document.getElementById("modal-dialog")?.close();
            N().toast(`Saved update policy for ${it.service}.`);
            onSaved();
          } catch (err) {
            N().toast(err?.message || "Failed to save policy.", true);
          }
        },
      },
        el("p", { class: "mono-muted" }, "Automatic updates are disabled by default. Protected ASTRA releases never auto-update."),
        el("label", { class: "check-row" }, [autoIn, "Enable Automatic Updates during Maintenance Window"]),
        el("div", { class: "form-grid-2" },
          el("label", { class: "field-label" }, [el("span", {}, "Window Start (Local)"), winStart]),
          el("label", { class: "field-label" }, [el("span", {}, "Window End (Local)"), winEnd])
        ),
        el("label", { class: "check-row" }, [backupIn, "Run Pre-Update Backup / Safeguard Check"]),
        el("div", { class: "dialog-actions" }, el("button", { type: "submit", class: "btn-primary btn-sm" }, "Save Policy"))
      );
      N().openModal(`Update Policy · ${it.service}`, form);
    }

    async function load() {
      stopPoll();
      try {
        const d = await N().api("/nexus-api/updates");
        const items = d.items || [];
        const history = d.history || [];
        const autoCount = items.filter((i) => i.auto_update).length;
        const activeJobs = d.active_jobs || [];
        if (activeJobs.length && !activeJobId) activeJobId = activeJobs[0].job_id;

        root.textContent = "";
        root.appendChild(
          el("div", { class: "view-header" },
            el("div", {},
              el("h2", { class: "view-title" }, "Updates & Maintenance Center"),
              el("p", { class: "view-sub" }, `${d.updates_available || 0} available update(s) across ${d.total_services || items.length} registered services · Auto-update off by default`)
            ),
            el("div", { class: "view-header-actions" },
              A().actionButton({
                label: "Check All Updates",
                className: "btn-secondary btn-sm",
                onClick: async () => {
                  await N().api("/nexus-api/updates/check", { method: "POST" });
                  N().toast("Completed live update check across all hosts.");
                  await load();
                },
              }),
              A().actionButton({
                label: "Refresh",
                className: "btn-ghost btn-sm",
                onClick: load,
              })
            )
          )
        );

        root.appendChild(
          el("div", { class: "home-kpi-strip" },
            el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "Registered Services"), el("strong", { class: "kpi-val" }, String(d.total_services || items.length))),
            el("div", { class: "kpi-mini glass-card" + ((d.updates_available || 0) > 0 ? " kpi-warn" : "") }, el("span", { class: "kpi-label" }, "Updates Available"), el("strong", { class: "kpi-val" }, String(d.updates_available || 0))),
            el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "Auto-Update Enabled"), el("strong", { class: "kpi-val" }, String(autoCount))),
            el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "Running Jobs"), el("strong", { class: "kpi-val" }, String(activeJobs.length))),
            el("div", { class: "kpi-mini glass-card" + (d.sentinel_active ? " kpi-warn" : "") }, el("span", { class: "kpi-label" }, "SENTINEL Guard"), el("strong", { class: "kpi-val" }, d.sentinel_active ? "Active (Blocked)" : "Clear"))
          )
        );

        if (d.sentinel_active) {
          root.appendChild(
            el("div", { class: "glass-card cc-attention", role: "status" },
              el("strong", {}, "SENTINEL Guard Active: "),
              el("span", {}, d.sentinel_message || "Updates are paused while SENTINEL alerts are active.")
            )
          );
        }

        const bulkBtn = A().actionButton({
          label: `Update Selected (${selectedIds.size})`,
          className: "btn-primary btn-sm",
          disabled: selectedIds.size === 0 || Boolean(d.sentinel_active),
          onClick: async (b) => {
            const ids = Array.from(selectedIds);
            const res = await A().execute({
              action: "updates.bulk",
              target: `${ids.length} service(s)`,
              params: { service_ids: ids, force_during_sentinel: false },
              confirmTitle: `Update ${ids.length} Selected Service(s)?`,
              confirmDesc: `Run sequential dependency-checked updates with pre-update backups for: ${ids.join(", ")}?`,
              riskTier: "sensitive",
              buttonEl: b,
            });
            selectedIds.clear();
            if (res?.details?.results?.length) {
              const lastJob = res.details.results.find((r) => r.job_id);
              if (lastJob) activeJobId = lastJob.job_id;
            }
            await load();
          },
        });

        root.appendChild(
          el("div", { class: "glass-card update-bulk-bar" },
            el("div", { class: "mono-muted" }, "Select updatable services for sequential bulk updates (VPN & DNS redundancy safeguards enforced)."),
            bulkBtn
          )
        );

        root.appendChild(
          el("section", { class: "glass-card data-table-wrap" },
            el("table", { class: "data-table" },
              el("thead", {}, el("tr", {},
                el("th", {}, "Sel"),
                el("th", {}, "Service / Host"),
                el("th", {}, "Current"),
                el("th", {}, "Latest / Status"),
                el("th", {}, "Policy"),
                el("th", {}, "Actions")
              )),
              el("tbody", {}, ...items.map((it) => {
                const cb = el("input", {
                  type: "checkbox",
                  checked: selectedIds.has(it.service_id),
                  disabled: !it.can_update || !it.update_available,
                  "aria-label": `Select ${it.service} for bulk update`,
                  onChange: () => {
                    if (cb.checked) selectedIds.add(it.service_id);
                    else selectedIds.delete(it.service_id);
                    bulkBtn.textContent = `Update Selected (${selectedIds.size})`;
                    bulkBtn.disabled = selectedIds.size === 0 || Boolean(d.sentinel_active);
                  },
                });
                const depsTxt = (it.dependencies || []).length ? ` · Deps: ${it.dependencies.join(", ")}` : "";
                return el("tr", {},
                  el("td", {}, cb),
                  el("td", {},
                    el("div", {}, el("strong", {}, it.service), " ", el("span", { class: "mono-muted" }, `(${it.host})`)),
                    el("div", { class: "mono-muted" }, `${it.mechanism}${depsTxt}`),
                    it.limitation ? el("div", { class: "mono-muted", style: "color:var(--amber)" }, it.limitation) : null
                  ),
                  el("td", { class: "mono" }, it.current_version || "—"),
                  el("td", {},
                    el("div", { style: "display:flex;align-items:center;gap:6px;flex-wrap:wrap" },
                      N().statusPill(it.update_available ? "Update Available" : "Current", it.update_available ? "info" : "ok"),
                      el("span", { class: "mono" }, it.latest_version || "—")
                    ),
                    el("div", { class: "mono-muted" }, it.notice || "")
                  ),
                  el("td", {},
                    el("div", {}, N().statusPill(it.auto_update ? `Auto ${it.window_start}-${it.window_end}` : "Manual", it.auto_update ? "info" : "ok")),
                    el("div", { class: "mono-muted" }, it.backup_before_update ? "Pre-backup: On" : "Pre-backup: Off")
                  ),
                  el("td", {},
                    el("div", { class: "cc-att-actions" },
                      A().actionButton({
                        label: "Check",
                        className: "btn-ghost btn-xs",
                        onClick: async () => {
                          await N().api(`/nexus-api/updates/check?service_id=${encodeURIComponent(it.service_id)}`, { method: "POST" });
                          N().toast(`Checked ${it.service}.`);
                          await load();
                        },
                      }),
                      it.can_update ? A().actionButton({
                        label: it.update_available ? "Update Now" : "Re-pull",
                        className: it.update_available ? "btn-primary btn-xs" : "btn-secondary btn-xs",
                        disabled: Boolean(d.sentinel_active),
                        onClick: async (b) => {
                          const res = await A().execute({
                            action: "updates.run",
                            target: it.service_id,
                            params: { service_id: it.service_id, force_during_sentinel: false },
                            confirmTitle: `Update ${it.service}?`,
                            confirmDesc: `Execute ${it.mechanism} update for ${it.service} on ${it.host} (${it.current_version} -> ${it.latest_version}) with pre-update safeguard?`,
                            riskTier: "sensitive",
                            buttonEl: b,
                          });
                          if (res?.details?.job_id) activeJobId = res.details.job_id;
                          await load();
                        },
                      }) : (
                        it.service_id === "ollama-gpu" ? A().actionButton({
                          label: "Ollama Ops",
                          className: "btn-secondary btn-xs",
                          onClick: () => { opsTab = "ollama"; N().navigate("infra-ops"); },
                        }) : it.service_id === "astra-core" ? A().actionButton({
                          label: "Backups",
                          className: "btn-secondary btn-xs",
                          onClick: () => N().navigate("backup"),
                        }) : it.service_id === "astra-terminal-apk" ? A().actionButton({
                          label: "ASTRA Hub",
                          className: "btn-secondary btn-xs",
                          onClick: () => N().navigate("astra-hub"),
                        }) : null
                      ),
                      (it.release_notes || it.release_url) ? A().actionButton({
                        label: "Notes",
                        className: "btn-ghost btn-xs",
                        onClick: () => openReleaseNotesModal(it),
                      }) : null,
                      A().actionButton({
                        label: "Policy",
                        className: "btn-ghost btn-xs",
                        onClick: () => openPolicyModal(it, load),
                      }),
                      it.rollback_available ? A().actionButton({
                        label: "Rollback",
                        className: "btn-danger btn-xs",
                        onClick: async (b) => {
                          const res = await A().execute({
                            action: "updates.rollback",
                            target: it.service_id,
                            params: { service_id: it.service_id },
                            confirmTitle: `Rollback ${it.service}?`,
                            confirmDesc: `Restore ${it.service} on ${it.host} to its previously tagged Docker image?`,
                            riskTier: "sensitive",
                            buttonEl: b,
                          });
                          if (res?.details?.job_id) activeJobId = res.details.job_id;
                          await load();
                        },
                      }) : null
                    )
                  )
                );
              }))
            )
          )
        );

        const latestJob = (activeJobId ? history.find((j) => j.job_id === activeJobId) : null) || history[0] || null;
        if (latestJob) {
          const logPre = el("pre", { class: "log-pre" }, (latestJob.logs || []).join("\n") || "Waiting for execution logs…");
          root.appendChild(
            el("section", { class: "glass-card" },
              el("div", { class: "card-head" },
                el("div", {},
                  el("h3", { class: "card-title" }, `Live Execution Progress · ${latestJob.service_id}`),
                  el("span", { class: "card-subtitle" }, `Job ${latestJob.job_id} · ${latestJob.step} (${latestJob.progress_pct}%)`)
                ),
                N().statusPill(latestJob.status, latestJob.status === "completed" || latestJob.status === "rolled_back" ? "ok" : latestJob.status === "running" ? "info" : "crit")
              ),
              el("div", { class: "update-progress-track", role: "progressbar", "aria-valuenow": String(latestJob.progress_pct || 0), "aria-valuemin": "0", "aria-valuemax": "100" },
                el("div", { class: "update-progress-fill", style: `width:${latestJob.progress_pct || 0}%` })
              ),
              logPre
            )
          );
          if (latestJob.status === "running") {
            pollTimer = setInterval(() => showJobLogs(latestJob.job_id, logPre), 2000);
          }
        }

        root.appendChild(
          el("section", { class: "glass-card data-table-wrap" },
            el("div", { class: "card-head" }, el("h3", { class: "card-title" }, `Update & Rollback History (${history.length})`)),
            history.length
              ? el("table", { class: "data-table" },
                  el("thead", {}, el("tr", {}, el("th", {}, "Service"), el("th", {}, "Action"), el("th", {}, "Version"), el("th", {}, "Status"), el("th", {}, "Backup"), el("th", {}, "Started"), el("th", {}, "Logs"))),
                  el("tbody", {}, ...history.slice(0, 20).map((h) =>
                    el("tr", {},
                      el("td", {}, el("strong", {}, h.service_id), " ", el("span", { class: "mono-muted" }, h.host)),
                      el("td", { class: "mono" }, h.action),
                      el("td", { class: "mono-muted" }, `${h.from_version || "—"} -> ${h.to_version || "—"}`),
                      el("td", {}, N().statusPill(h.status + (h.verified ? " · Verified" : ""), h.status === "completed" || h.status === "rolled_back" ? "ok" : h.status === "running" ? "info" : "crit")),
                      el("td", { class: "mono-muted" }, h.backup_id || "—"),
                      el("td", { class: "mono-muted" }, N().fmtRelative(h.started_at)),
                      el("td", {}, A().actionButton({ label: "Logs", className: "btn-ghost btn-xs", onClick: () => showJobLogs(h.job_id, null) }))
                    )
                  ))
                )
              : el("div", { class: "empty-state" }, "No update or rollback jobs executed yet.")
          )
        );
        if (d.refreshing && N().state.view === "updates-center") {
          setTimeout(() => { if (N().state.view === "updates-center") load(); }, 3500);
        }
      } catch (err) {
        root.textContent = "";
        root.appendChild(el("div", { class: "glass-card form-error" }, err?.message || "Updates Center unavailable."));
      }
    }
    load();
  }

  window.NexusInfra = { renderInfraOps, renderUpdatesCenter };
  if (window.NEXUS && typeof window.NEXUS.registerView === "function") {
    window.NEXUS.registerView("infra-ops", renderInfraOps);
    window.NEXUS.registerView("updates-center", renderUpdatesCenter);
  }
})();
