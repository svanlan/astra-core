/* PROJECT NEXUS — Checkpoint 2 Operational Consoles (Media & Transfers + Security & SENTINEL) */
(() => {
  "use strict";

  let mediaTab = "radarr";

  function N() { return window.NEXUS; }
  function A() { return window.NexusActions || window.NEXUSActions; }
  function el(tag, attrs, ...children) { return N().el(tag, attrs, children); }

  function renderHealthBanner(warnings) {
    if (!warnings || !warnings.length) {
      return el("div", { class: "glass-card", style: "border-color:rgba(52,211,153,0.35)" },
        el("strong", { style: "color:#6ee7b7" }, "✓ No Active Application Health Warnings")
      );
    }
    return el("section", { class: "glass-card cc-attention" },
      el("div", { class: "card-head" }, el("h3", { class: "card-title" }, `Active Health Warnings (${warnings.length})`), el("span", { class: "pill warn" }, "Investigate")),
      el("div", { class: "feed-list" }, ...warnings.map((w) =>
        el("div", { class: "feed-item" },
          el("div", { class: "feed-item-main" },
            el("div", { class: "feed-item-title" }, w.source || "Health Check"),
            el("div", { class: "feed-item-meta" }, w.message || "Warning reported")
          ),
          N().statusPill(w.type || "warning", w.type === "error" ? "crit" : "warn")
        )
      ))
    );
  }

  // =========================================================================
  // 1. MEDIA & TRANSFERS CONSOLE (Dedicated route: media-hub)
  // =========================================================================
  function channelEditor(panel, data, selected = "", message = "") {
    const rows = data.channels;
    const row = rows.find(r => r.key === selected);
    const rule = row?.rule || { number: Math.max(99, ...rows.map(r => r.number || 0)) + 1,
      enabled: true, kind: "all", hour: 18, hours: 3, month: 0 };
    const status = el("p", { role: "status", class: "mono-muted" },
      message || (data.status === "loading" ? "Indexing Plex. Refresh for listings." :
        data.status === "ok" ? rows.length + " channels · " + data.zone : "Plex unavailable. Check the connection."));
    const button = (label, fn) => el("button", { type: "button", class: "btn-ghost btn-sm", onClick: fn }, label);
    const picker = el("select", { "aria-label": "Channel", class: "form-control",
      onChange: e => channelEditor(panel, data, e.target.value) },
      el("option", { value: "" }, "+ New channel"),
      ...rows.map(r => el("option", { value: r.key }, (r.deleted ? "Hidden" : r.number) + " · " + r.name)));
    picker.value = selected;
    const form = el("form", { class: "glass-card", style: "display:grid;gap:14px;grid-template-columns:repeat(auto-fit,minmax(210px,1fr))" });
    const fields = {};
    let logo = rule.logo || "";
    let saving = false;
    async function submit(op) {
      if (saving) return;
      if (op === "delete" && !confirm("Remove " + row.name + " from the guide?")) return;
      if (op === "regenerate" && !confirm("Refresh Plex and rotate all schedules now? Live programming may change.")) return;
      const body = { op, key: selected };
      if (op === "save") {
        body.rule = { logo };
        for (const [key, field] of Object.entries(fields))
          body.rule[key] = field.type === "checkbox" ? field.checked : field.type === "number" ? field.valueAsNumber : field.value;
      }
      saving = true;
      status.textContent = "Updating guide…";
      try {
        const result = await N().api("/nexus-api/channels", { method: "POST", body, timeoutMs: 135000 });
        const key = op === "delete" ? "" : selected || result.channels.find(r => r.number === body.rule?.number)?.key;
        channelEditor(panel, result, key, "Guide updated · " + result.zone);
      } catch (err) {
        status.textContent = err.message || "Update failed. Check connection and retry.";
      } finally { saving = false; }
    }
    panel.replaceChildren(el("div", { class: "card-head" }, picker, button("Regenerate guide", () => submit("regenerate"))), status);
    if (row?.deleted) {
      panel.append(button("Restore automatic channel", () => submit("reset")));
      return;
    }
    function field(key, label, type = "text", extra = {}) {
      const control = type === "select" ? el("select", {},
        ...["all","movie","episode"].map(k => el("option", { value:k }, k))) :
        el("input", { type, ...extra });
      if (type === "checkbox") control.checked = !!rule[key];
      else control.value = rule[key] ?? "";
      control.className = "form-control";
      fields[key] = control;
      form.append(el("label", { style: "display:grid;gap:5px" }, label, control));
    }
    field("name", "Channel name", "text", { required:true, maxlength:80 });
    field("number", "Number", "number", { min:1, max:99999, required:true });
    field("kind", "Content type", "select");
    field("match", "Include any title, genre or collection", "text", { placeholder:"Comma-separated, blank for all" });
    field("exclude", "Exclude terms", "text", { placeholder:"Comma-separated" });
    field("ratings", "Allowed ratings only", "text", { placeholder:"G, TV-G or blank for all" });
    field("month", "Seasonal month · 0 for all", "number", { min:0, max:12 });
    field("block", "Block themes within channel", "text", { placeholder:"Title or genre, comma-separated" });
    field("date", "Block date · blank for daily", "date");
    field("hour", "Local start hour · 0–23", "number", { min:0, max:23 });
    field("hours", "Block length in hours", "number", { min:1, max:24 });
    field("marathon", "Movie marathon in release order", "checkbox");
    field("enabled", "Available on terminals", "checkbox");
    field("children", "Future Kids approval · G, TV-G, TV-Y, TV-Y7 only", "checkbox");
    const image = el("img", { width:60, alt:"" });
    if (logo) image.src = logo;
    const upload = el("input", { type:"file", accept:"image/png,image/jpeg,image/webp" });
    upload.onchange = async () => {
      const file = upload.files[0];
      if (!file) return;
      try {
        if (file.size > 5000000) throw Error();
        const bitmap = await createImageBitmap(file);
        const canvas = el("canvas", { width:72, height:72 });
        const scale = 72 / Math.max(bitmap.width, bitmap.height);
        const w = bitmap.width*scale, h = bitmap.height*scale;
        canvas.getContext("2d").drawImage(bitmap, (72-w)/2, (72-h)/2, w, h);
        bitmap.close();
        image.src = logo = canvas.toDataURL("image/png");
      } catch { status.textContent = "Choose an image under 5 MB."; }
    };
    form.append(el("label", {}, "Channel logo", upload, image, button("Clear", () => { logo = ""; image.removeAttribute("src"); upload.value = ""; })));
    form.append(el("div", {}, el("button", { class:"btn-primary btn-sm", type:"submit" }, "Save channel"),
      ...(row ? [button("Delete", () => submit("delete"))] : []),
      ...(selected.startsWith("a") ? [button("Reset rules", () => submit("reset"))] : [])));
    form.onsubmit = e => { e.preventDefault(); submit("save"); };
    panel.append(form);
    if (!row) return;
    const format = new Intl.DateTimeFormat(undefined, { timeZone:data.zone, hour:"numeric", minute:"2-digit" });
    panel.append(el("section", { class:"glass-card" },
      el("h3", { class:"card-title" }, "Guide preview · " + (row.group || "Custom") + " · " + row.count + " titles"),
      ...(row.slots.length ? row.slots.map(s => el("p", {}, format.format(s.start) + " – " + format.format(s.end) + "   " + data.titles[s.id].name)) :
        [el("p", {}, "Off air or no matching titles. Check availability, month and filters.")])));
  }

  function renderMediaHub(main) {
    const root = el("section", { class: "view-wrap", "data-view-marker": "media-hub" });
    main.appendChild(root);

    const selectedHashes = new Set();

    const tabs = [
      { id: "channels", label: "Channels" },
      { id: "radarr", label: "Radarr" },
      { id: "sonarr", label: "Sonarr" },
      { id: "prowlarr", label: "Prowlarr" },
      { id: "lidarr", label: "Lidarr" },
      { id: "qbittorrent", label: "qBittorrent & Gluetun" },
      { id: "maintainerr", label: "Maintainerr" },
      { id: "flaresolverr", label: "FlareSolverr" },
      { id: "music-assistant", label: "Music Assistant" },
    ];

    async function load() {
      root.textContent = "";
      root.appendChild(
        el("div", { class: "view-header" },
          el("div", {},
            el("h2", { class: "view-title" }, "Media & Transfers Administration"),
            el("p", { class: "view-sub" }, "Dedicated operational consoles for Sonarr, Radarr, Lidarr, Prowlarr, qBittorrent, Gluetun VPN, Maintainerr, FlareSolverr & Music Assistant")
          ),
          el("div", { class: "view-header-actions" },
            A().actionButton({ label: "Plex & Analytics →", className: "btn-ghost btn-sm", onClick: () => N().navigate("plex-monitor") }),
            A().actionButton({ label: "Refresh", className: "btn-primary btn-sm", onClick: load })
          )
        )
      );

      root.appendChild(
        el("div", { class: "segmented-bar", role: "tablist", "aria-label": "Media Services" }, ...tabs.map((t) =>
          el("button", {
            type: "button",
            class: "seg-btn",
            role: "tab",
            "aria-selected": mediaTab === t.id ? "true" : "false",
            onClick: () => { mediaTab = t.id; load(); },
          }, t.label)
        ))
      );

      const panel = el("div", { class: "view-wrap" }, el("p", { class: "mono-muted" }, `Loading ${mediaTab}…`));
      root.appendChild(panel);

      try {
        if (mediaTab === "channels")
          return channelEditor(panel, await N().api("/nexus-api/channels", { timeoutMs: 20000 }));
        const [d, cov] = await Promise.all([
          N().api(`/nexus-api/media-ops/${encodeURIComponent(mediaTab)}`),
          N().api("/nexus-api/backups/coverage").catch(() => null),
        ]);
        panel.textContent = "";
        renderServiceBody(panel, mediaTab, d, load, cov);
      } catch (err) {
        panel.textContent = "";
        panel.appendChild(el("div", { class: "glass-card form-error", role: "alert" }, err?.message || `Failed to load ${mediaTab}.`));
      }
    }

    function renderServiceBody(panel, svc, d, refresh, cov) {
      // Header bar with version, status, Logs, and Run Diagnostics
      const actions = [];
      if (["sonarr", "radarr", "prowlarr", "lidarr"].includes(svc)) {
        actions.push(A().actionButton({
          label: "Test Indexers",
          className: "btn-ghost btn-xs",
          onClick: async (b) => { await A().execute({ action: "media.arr.command", target: svc, params: { service: svc, command: "test_indexers" }, buttonEl: b }); refresh(); },
        }));
        if (svc === "prowlarr") {
          actions.push(A().actionButton({
            label: "Sync Apps",
            className: "btn-primary btn-xs",
            onClick: async (b) => { await A().execute({ action: "media.arr.command", target: svc, params: { service: svc, command: "sync_apps" }, buttonEl: b }); refresh(); },
          }));
        } else {
          actions.push(A().actionButton({
            label: "Test Download Clients",
            className: "btn-ghost btn-xs",
            onClick: async (b) => { await A().execute({ action: "media.arr.command", target: svc, params: { service: svc, command: "test_download_clients" }, buttonEl: b }); refresh(); },
          }));
          actions.push(A().actionButton({
            label: "Rescan Library",
            className: "btn-ghost btn-xs",
            onClick: async (b) => { await A().execute({ action: "media.arr.command", target: svc, params: { service: svc, command: "rescan_library" }, buttonEl: b }); refresh(); },
          }));
        }
        actions.push(A().actionButton({
          label: "Trigger Backup",
          className: "btn-secondary btn-xs",
          onClick: async (b) => { await A().execute({ action: "media.arr.command", target: svc, params: { service: svc, command: "backup" }, buttonEl: b }); refresh(); },
        }));
        actions.push(A().actionButton({ label: "App Logs", className: "btn-ghost btn-xs", onClick: () => window.NexusPlatform?.openLogsFor(svc) }));
      } else if (svc === "maintainerr") {
        actions.push(A().actionButton({
          label: "Run Rules Now",
          className: "btn-primary btn-xs",
          onClick: async (b) => {
            await A().execute({
              action: "media.maintainerr.execute",
              target: "Maintainerr Rules",
              params: {},
              confirmTitle: "Run Maintainerr Rules Now?",
              confirmDesc: "Trigger immediate rule evaluation on Maintainerr.",
              riskTier: "sensitive",
              buttonEl: b,
            });
            refresh();
          },
        }));
        actions.push(A().actionButton({ label: "App Logs", className: "btn-ghost btn-xs", onClick: () => window.NexusPlatform?.openLogsFor("maintainerr") }));
      } else if (svc === "flaresolverr") {
        actions.push(A().actionButton({
          label: "Test Solver API",
          className: "btn-primary btn-xs",
          onClick: async (b) => { await A().execute({ action: "media.flaresolverr.test", target: "FlareSolverr", params: {}, buttonEl: b }); refresh(); },
        }));
        actions.push(A().actionButton({ label: "App Logs", className: "btn-ghost btn-xs", onClick: () => window.NexusPlatform?.openLogsFor("flaresolverr") }));
      } else if (svc === "qbittorrent") {
        actions.push(A().actionButton({ label: "qBit Logs", className: "btn-ghost btn-xs", onClick: () => window.NexusPlatform?.openLogsFor("qbittorrent") }));
        actions.push(A().actionButton({ label: "Gluetun Logs", className: "btn-ghost btn-xs", onClick: () => window.NexusPlatform?.openLogsFor("gluetun") }));
      } else if (svc === "music-assistant") {
        actions.push(A().actionButton({ label: "App Logs", className: "btn-ghost btn-xs", onClick: () => window.NexusPlatform?.openLogsFor("music-assistant") }));
      }
      actions.push(A().actionButton({
        label: "Run Dependency Diagnostics",
        className: "btn-secondary btn-xs",
        onClick: async () => {
          const diag = await N().api(`/nexus-api/investigate/${encodeURIComponent(svc)}`);
          const body = el("div", { class: "view-wrap" },
            el("div", { class: "feed-list" }, ...(diag.steps || []).map((s) =>
              el("div", { class: "feed-item" },
                el("div", { class: "feed-item-main" }, el("div", { class: "feed-item-title" }, s.step), el("div", { class: "feed-item-meta" }, s.detail)),
                N().statusPill(s.ok ? "OK" : "CHECK", s.ok ? "ok" : "warn")
              )
            )),
            (diag.recommendations || []).length ? el("div", { class: "glass-card" }, el("strong", {}, "Recommendations"), ...diag.recommendations.map((r) => el("p", { class: "mono-muted", style: "margin:4px 0" }, "• " + r))) : null
          );
          N().openModal(`Dependency Diagnostics — ${svc.toUpperCase()}`, body);
        },
      }));

      panel.appendChild(
        el("section", { class: "glass-card" },
          el("div", { class: "card-head" },
            el("div", {},
              el("h3", { class: "card-title" }, `${svc.toUpperCase()} `, N().statusPill(d.status || "unknown", N().severityKind(d.status))),
              el("span", { class: "card-subtitle" }, `${d.version ? "v" + d.version : ""}${d.latency_ms ? " · " + d.latency_ms + " ms" : ""}${d.error ? " · " + d.error : ""}${d.message ? " · " + d.message : ""}`)
            ),
            el("div", { class: "cc-att-actions" }, ...actions)
          )
        )
      );

      if (svc === "sonarr" || svc === "radarr" || svc === "lidarr") {
        panel.appendChild(renderHealthBanner(d.health_warnings));
        const lib = d.library_summary || {};
        const itemLabel = svc === "sonarr" ? "Series" : (svc === "lidarr" ? "Artists" : "Movies");
        panel.appendChild(
          el("div", { class: "home-kpi-strip" },
            el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, itemLabel), el("strong", { class: "kpi-val" }, String(lib.total ?? "—"))),
            el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "Monitored"), el("strong", { class: "kpi-val" }, String(lib.monitored ?? "—"))),
            el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "Queue Items"), el("strong", { class: "kpi-val" }, String((d.queue || []).length))),
            el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "Indexers"), el("strong", { class: "kpi-val" }, String((d.indexers || []).length))),
            el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "App Backups"), el("strong", { class: "kpi-val" }, String((d.backups || []).length)))
          )
        );
        panel.appendChild(
          el("div", { class: "view-grid-2" },
            el("section", { class: "glass-card" },
              el("div", { class: "card-head" }, el("h3", { class: "card-title" }, "Root Folders, Clients & Backups")),
              el("div", { class: "feed-list" },
                ...(d.root_folders || []).map((f) => el("div", { class: "feed-item" }, el("span", { class: "mono" }, f.path), el("span", { class: "mono-muted" }, f.free_space ? N().fmtBytes(f.free_space) + " free" : "Accessible"))),
                ...(d.download_clients || []).map((c) => el("div", { class: "feed-item" }, el("span", {}, `Client: ${c.name} (${c.protocol})`), N().statusPill(c.enabled ? "Enabled" : "Disabled", c.enabled ? "ok" : "warn"))),
                ...(d.backups || []).slice(0, 3).map((bk) => el("div", { class: "feed-item" }, el("span", { class: "mono" }, bk.name || "Backup"), el("span", { class: "mono-muted" }, bk.time ? N().fmtRelative(bk.time) : "Available")))
              )
            ),
            el("section", { class: "glass-card" },
              el("div", { class: "card-head" }, el("h3", { class: "card-title" }, "Active Queue")),
              (d.queue || []).length
                ? el("div", { class: "feed-list" }, ...d.queue.map((q) =>
                    el("div", { class: "feed-item" },
                      el("div", { class: "feed-item-main" },
                        el("div", { class: "feed-item-title" }, q.title),
                        el("div", { class: "feed-item-meta" }, `${q.status} · ${q.state || ""}${q.error ? " · " + q.error : ""}`)
                      ),
                      q.id != null
                        ? A().actionButton({
                            label: "Remove & Blocklist",
                            className: "btn-danger btn-xs",
                            onClick: async (b) => {
                              await A().execute({
                                action: "media.arr.queue_remove",
                                target: q.title,
                                params: { service: svc, queue_id: q.id, remove_from_client: true, blocklist: true },
                                confirmTitle: `Remove & Blocklist from ${svc.toUpperCase()}?`,
                                confirmDesc: `Remove "${q.title}" from queue & client and blocklist release.`,
                                riskTier: "sensitive",
                                buttonEl: b,
                              });
                              refresh();
                            },
                          })
                        : null
                    )
                  ))
                : el("div", { class: "empty-state" }, "Download queue is empty.")
            )
          )
        );
      } else if (svc === "prowlarr") {
        panel.appendChild(renderHealthBanner(d.health_warnings));
        panel.appendChild(
          el("div", { class: "view-grid-2" },
            el("section", { class: "glass-card" },
              el("div", { class: "card-head" }, el("h3", { class: "card-title" }, `Indexers (${(d.indexers || []).length})`)),
              el("div", { class: "feed-list" }, ...(d.indexers || []).map((ix) =>
                el("div", { class: "feed-item" },
                  el("div", { class: "feed-item-main" }, el("div", { class: "feed-item-title" }, ix.name), el("div", { class: "feed-item-meta" }, `${ix.protocol} · ${ix.privacy}${ix.disabled_till ? " · Backoff until " + ix.disabled_till : ""}`)),
                  N().statusPill(ix.enabled ? (ix.disabled_till ? "Backoff" : "Active") : "Disabled", ix.enabled ? (ix.disabled_till ? "warn" : "ok") : "info")
                )
              ))
            ),
            el("section", { class: "glass-card" },
              el("div", { class: "card-head" }, el("h3", { class: "card-title" }, "Connected Applications & Proxies")),
              el("div", { class: "feed-list" },
                ...(d.applications || []).map((a) => el("div", { class: "feed-item" }, el("span", {}, a.name), el("span", { class: "mono-muted" }, a.sync_level))),
                ...(d.proxies || []).map((p) => el("div", { class: "feed-item" }, el("span", {}, `Proxy: ${p.name}`), el("span", { class: "mono-muted" }, p.implementation)))
              )
            )
          )
        );
      } else if (svc === "qbittorrent") {
        const g = d.gluetun || {};
        const gl = d.global || {};
        const transfers = d.transfers || [];
        const activeSet = new Set(transfers.map((t) => t.hash));
        for (const h of Array.from(selectedHashes)) {
          if (!activeSet.has(h)) selectedHashes.delete(h);
        }

        panel.appendChild(
          el("section", { class: "glass-card" },
            el("div", { class: "card-head" }, el("h3", { class: "card-title" }, "Gluetun VPN Isolation (PIA)"), N().statusPill(g.status || "unknown", N().severityKind(g.status))),
            el("p", { class: "mono-muted" }, `${(g.details || []).join(" · ") || "VPN container active"} · qBittorrent traffic is strictly isolated behind Gluetun.`),
            el("div", { class: "home-kpi-strip", style: "margin-top:10px" },
              el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "Download Speed"), el("strong", { class: "kpi-val" }, `${N().fmtBytes(gl.dl_speed || 0)}/s`)),
              el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "Upload Speed"), el("strong", { class: "kpi-val" }, `${N().fmtBytes(gl.up_speed || 0)}/s`)),
              el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "Transfers"), el("strong", { class: "kpi-val" }, String(transfers.length))),
              el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "Connection"), el("strong", { class: "kpi-val" }, gl.connection_status || "—")),
              el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "VPN Isolation"), el("strong", { class: "kpi-val" }, "Enforced"))
            )
          )
        );

        const selLabel = el("span", { class: "mono-muted" }, `${selectedHashes.size} selected`);
        const catInput = el("input", { type: "text", class: "apex-input qbit-cat-input", placeholder: "Category…", "aria-label": "qBittorrent category" });
        const runBulk = async (action, btnEl, extraParams = {}) => {
          const hashes = Array.from(selectedHashes);
          if (!hashes.length) { N().toast("Select one or more torrents first.", true); return; }
          await A().execute({
            action: "media.qbit.bulk",
            target: `${hashes.length} torrent(s)`,
            params: { hashes, action, ...extraParams },
            buttonEl: btnEl,
          });
          refresh();
        };

        panel.appendChild(
          el("section", { class: "glass-card qbit-bulk-bar" },
            el("div", { class: "cc-att-actions" },
              selLabel,
              A().actionButton({ label: "Select All", className: "btn-ghost btn-xs", onClick: () => { transfers.forEach((t) => selectedHashes.add(t.hash)); refresh(); } }),
              A().actionButton({ label: "Select None", className: "btn-ghost btn-xs", onClick: () => { selectedHashes.clear(); refresh(); } }),
              A().actionButton({ label: "Pause", className: "btn-ghost btn-xs", onClick: (b) => runBulk("pause", b) }),
              A().actionButton({ label: "Resume", className: "btn-ghost btn-xs", onClick: (b) => runBulk("resume", b) }),
              A().actionButton({ label: "Recheck", className: "btn-ghost btn-xs", onClick: (b) => runBulk("recheck", b) }),
              A().actionButton({ label: "Top Prio", className: "btn-ghost btn-xs", onClick: (b) => runBulk("top_prio", b) }),
              A().actionButton({ label: "Up", className: "btn-ghost btn-xs", onClick: (b) => runBulk("increase_prio", b) }),
              A().actionButton({ label: "Down", className: "btn-ghost btn-xs", onClick: (b) => runBulk("decrease_prio", b) }),
              A().actionButton({ label: "Bottom", className: "btn-ghost btn-xs", onClick: (b) => runBulk("bottom_prio", b) }),
              catInput,
              A().actionButton({ label: "Set Category", className: "btn-secondary btn-xs", onClick: (b) => runBulk("set_category", b, { category: catInput.value.trim() }) }),
              A().actionButton({
                label: "Remove (Keep Files)",
                className: "btn-secondary btn-xs",
                onClick: async (b) => {
                  const hashes = Array.from(selectedHashes);
                  if (!hashes.length) { N().toast("Select one or more torrents first.", true); return; }
                  await A().execute({
                    action: "media.qbit.delete",
                    target: `${hashes.length} torrent(s)`,
                    params: { hashes, delete_files: false, confirm_delete_files: false },
                    confirmTitle: `Remove ${hashes.length} torrent(s) from qBittorrent?`,
                    confirmDesc: "Downloaded files on disk will be PRESERVED.",
                    riskTier: "sensitive",
                    buttonEl: b,
                  });
                  selectedHashes.clear();
                  refresh();
                },
              }),
              A().actionButton({
                label: "Remove + Delete Files",
                className: "btn-danger btn-xs",
                onClick: async (b) => {
                  const hashes = Array.from(selectedHashes);
                  if (!hashes.length) { N().toast("Select one or more torrents first.", true); return; }
                  await A().execute({
                    action: "media.qbit.delete",
                    target: `${hashes.length} torrent(s) + FILES`,
                    params: { hashes, delete_files: true, confirm_delete_files: true },
                    confirmTitle: `PERMANENTLY DELETE ${hashes.length} torrent(s) AND downloaded files?`,
                    confirmDesc: "Files inside protected Sonarr/Radarr media roots will be blocked automatically. Unimported torrent data will be deleted from disk.",
                    riskTier: "destructive",
                    buttonEl: b,
                  });
                  selectedHashes.clear();
                  refresh();
                },
              })
            )
          )
        );

        panel.appendChild(
          el("section", { class: "glass-card data-table-wrap" },
            transfers.length
              ? el("table", { class: "data-table" },
                  el("thead", {}, el("tr", {}, el("th", {}, "Sel"), el("th", {}, "Transfer"), el("th", {}, "State"), el("th", {}, "Progress"), el("th", {}, "Speed"), el("th", {}, "Controls"))),
                  el("tbody", {}, ...transfers.map((t) => {
                    const cb = el("input", { type: "checkbox", checked: selectedHashes.has(t.hash), "aria-label": `Select ${t.name}` });
                    cb.addEventListener("change", () => {
                      if (cb.checked) selectedHashes.add(t.hash);
                      else selectedHashes.delete(t.hash);
                      selLabel.textContent = `${selectedHashes.size} selected`;
                    });
                    return el("tr", {},
                      el("td", {}, cb),
                      el("td", {}, el("strong", {}, t.name), el("div", { class: "mono-muted", style: "font-size:0.75rem" }, `${N().fmtBytes(t.size || 0)} · Ratio ${t.ratio}${t.category ? " · " + t.category : ""}${t.priority ? " · Prio " + t.priority : ""}`)),
                      el("td", {}, N().statusPill(t.state, t.state?.includes("DL") || t.state?.includes("UP") ? "ok" : "info")),
                      el("td", { class: "mono" }, `${t.progress}%`),
                      el("td", { class: "mono-muted" }, `↓${N().fmtBytes(t.dlspeed || 0)}/s ↑${N().fmtBytes(t.upspeed || 0)}/s`),
                      el("td", {}, el("div", { class: "cc-att-actions" },
                        A().actionButton({ label: "Pause", className: "btn-ghost btn-xs", onClick: async (b) => { await A().execute({ action: "media.qbit.pause_resume", target: t.name, params: { torrent_hash: t.hash, action: "pause" }, buttonEl: b }); refresh(); } }),
                        A().actionButton({ label: "Resume", className: "btn-ghost btn-xs", onClick: async (b) => { await A().execute({ action: "media.qbit.pause_resume", target: t.name, params: { torrent_hash: t.hash, action: "resume" }, buttonEl: b }); refresh(); } }),
                        A().actionButton({
                          label: "Remove",
                          className: "btn-ghost btn-xs",
                          onClick: async (b) => {
                            await A().execute({
                              action: "media.qbit.delete",
                              target: t.name,
                              params: { hashes: [t.hash], delete_files: false, confirm_delete_files: false },
                              confirmTitle: `Remove "${t.name}"?`,
                              confirmDesc: "Downloaded files on disk will be PRESERVED.",
                              riskTier: "sensitive",
                              buttonEl: b,
                            });
                            refresh();
                          },
                        })
                      ))
                    );
                  }))
                )
              : el("div", { class: "empty-state" }, d.error || "No active transfers in qBittorrent.")
          )
        );
      } else if (svc === "maintainerr") {
        panel.appendChild(
          el("div", { class: "view-grid-2" },
            el("section", { class: "glass-card" },
              el("div", { class: "card-head" }, el("h3", { class: "card-title" }, `Retention Rules (${(d.rules || []).length})`)),
              (d.rules || []).length
                ? el("div", { class: "feed-list" }, ...d.rules.map((r) => el("div", { class: "feed-item" }, el("span", {}, r.name), N().statusPill(r.active ? "Active" : "Paused", r.active ? "ok" : "info"))))
                : el("div", { class: "empty-state" }, d.error || "No Maintainerr rules configured.")
            ),
            el("section", { class: "glass-card" },
              el("div", { class: "card-head" }, el("h3", { class: "card-title" }, `Managed Collections (${(d.collections || []).length})`)),
              (d.collections || []).length
                ? el("div", { class: "feed-list" }, ...d.collections.map((c) => el("div", { class: "feed-item" }, el("span", {}, `${c.title} (${c.media_count} items)`), el("span", { class: "mono-muted" }, c.delete_after_days ? `Delete after ${c.delete_after_days}d` : "Keep"))))
                : el("div", { class: "empty-state" }, "No Maintainerr collections active.")
            )
          )
        );
      } else if (svc === "flaresolverr") {
        panel.appendChild(
          el("section", { class: "glass-card" },
            el("div", { class: "card-head" }, el("h3", { class: "card-title" }, "FlareSolverr Solver Status")),
            el("div", { class: "feed-list" },
              el("div", { class: "feed-item" }, el("span", {}, "Version"), el("span", { class: "mono" }, d.version || "—")),
              el("div", { class: "feed-item" }, el("span", {}, "Active Solver Sessions"), el("span", { class: "mono" }, String((d.sessions || []).length))),
              el("div", { class: "feed-item" }, el("span", {}, "User-Agent / Status"), el("span", { class: "mono-muted" }, d.message || d.status || "—"))
            )
          )
        );
      } else if (svc === "music-assistant") {
        const sd = d.stream_diagnostics || {};
        panel.appendChild(
          el("section", { class: "glass-card" },
            el("div", { class: "card-head" }, el("h3", { class: "card-title" }, "ASTRA Music Streaming Diagnostics")),
            el("div", { class: "feed-list" },
              el("div", { class: "feed-item" }, el("span", {}, "Active Audio Streams / Capacity"), el("span", { class: "mono" }, `${sd.active_streams ?? 0} / ${sd.stream_capacity ?? "—"}`)),
              el("div", { class: "feed-item" }, el("span", {}, "Allocated Tickets / Capacity"), el("span", { class: "mono" }, `${sd.allocated_tickets ?? 0} / ${sd.ticket_capacity ?? "—"}`)),
              el("div", { class: "feed-item" }, el("span", {}, "Failed / Expired / Revoked"), el("span", { class: "mono" }, `${sd.failed_streams ?? 0} / ${sd.expired_tickets ?? 0} / ${sd.revoked_tickets ?? 0}`))
            )
          )
        );
      }

      if (cov && (cov.arr_native_backups || cov.astra_core_encrypted_backup)) {
        const arrBks = cov.arr_native_backups || {};
        const arrEntries = Object.entries(arrBks).map(([k, v]) => `${k}: ${v?.ok ? (v.count + " backup(s)") : (v?.note || v?.error || "unavailable")}`);
        const coreStatus = cov.astra_core_encrypted_backup?.status || "unknown";
        panel.appendChild(
          el("section", { class: "glass-card" },
            el("div", { class: "card-head" },
              el("h3", { class: "card-title" }, "Ecosystem Backup Coverage"),
              N().statusPill(`CORE: ${coreStatus}`, coreStatus === "ok" || coreStatus === "operational" ? "ok" : "info")
            ),
            el("p", { class: "mono-muted" }, `${arrEntries.join(" · ")}${cov.files_appdata_note ? " · " + cov.files_appdata_note : ""}`)
          )
        );
      }
    }

    load();
  }

  // =========================================================================
  // 2. SECURITY & SENTINEL CONSOLE (Dedicated route: security-sentinel)
  // =========================================================================
  function renderSecuritySentinel(main) {
    const root = el("section", { class: "view-wrap", "data-view-marker": "security-sentinel" });
    main.appendChild(root);

    const sFilter = { camera: "", trigger_type: "", activated: "", q: "", since: "", until: "", page: 1, page_size: 25 };

    function renderActivityBars(buckets, labelKey) {
      if (!buckets || !buckets.length) return el("div", { class: "empty-state" }, "No activity recorded in this window.");
      const maxVal = Math.max(1, ...buckets.map((b) => b.total || 0));
      const w = 520, h = 110, padB = 20, padT = 8;
      const bw = Math.max(6, Math.floor((w - 16) / buckets.length) - 4);
      const step = (w - 16) / buckets.length;
      const nodes = [];
      buckets.forEach((b, i) => {
        const tot = b.total || 0;
        const act = b.activated || 0;
        const x = 8 + i * step;
        const hTot = tot ? Math.max(6, Math.round((tot / maxVal) * (h - padB - padT))) : 2;
        const hAct = tot ? Math.round((act / tot) * hTot) : 0;
        const yTot = h - padB - hTot;
        nodes.push(N().svgEl("rect", { x: x.toFixed(1), y: yTot.toFixed(1), width: bw, height: hTot, rx: 2, fill: "rgba(148,163,184,0.38)" },
          N().svgEl("title", {}, `${b[labelKey]}: ${tot} total (${act} activated, ${b.suppressed || 0} suppressed)`)));
        if (hAct > 0) {
          nodes.push(N().svgEl("rect", { x: x.toFixed(1), y: (h - padB - hAct).toFixed(1), width: bw, height: hAct, rx: 2, fill: "#38bdf8" }));
        }
        if (i === 0 || i === buckets.length - 1 || i % Math.max(1, Math.floor(buckets.length / 6)) === 0) {
          nodes.push(N().svgEl("text", { x: (x + bw / 2).toFixed(1), y: h - 4, "text-anchor": "middle", fill: "#94a3b8", "font-size": 9, "font-family": "ui-monospace, monospace" }, String(b[labelKey] || "").slice(-5)));
        }
      });
      return N().svgEl("svg", { viewBox: `0 0 ${w} ${h}`, class: "chart-svg", role: "img", "aria-label": "SENTINEL detection activity chart" }, nodes);
    }

    async function load() {
      const prevWinY = window.scrollY;
      const prevMainTop = main.scrollTop;
      try {
        const buildQs = () => {
          const qs = new URLSearchParams({ page: String(sFilter.page), page_size: String(sFilter.page_size) });
          if (sFilter.camera) qs.set("camera", sFilter.camera);
          if (sFilter.trigger_type) qs.set("trigger_type", sFilter.trigger_type);
          if (sFilter.activated) qs.set("activated", sFilter.activated);
          if (sFilter.q) qs.set("q", sFilter.q);
          if (sFilter.since) qs.set("since", sFilter.since);
          if (sFilter.until) qs.set("until", sFilter.until);
          return qs;
        };
        const [d, sOv, sEvs, camCfg] = await Promise.all([
          N().api("/nexus-api/security/overview"),
          N().api("/nexus-api/sentinel/overview"),
          N().api(`/nexus-api/sentinel/events?${buildQs().toString()}`),
          N().api("/nexus-api/sentinel/cameras-config"),
        ]);
        const frag = document.createDocumentFragment();
        const cams = d.cameras || [];
        const activeInc = sOv.active_incidents || [];
        const charts = sOv.charts || {};
        const sum = charts.summary || {};
        const armedMap = sOv.armed_cameras || {};
        const armedCount = Object.values(armedMap).reduce((a, arr) => a + (arr || []).length, 0);
        const retDays = (sOv.config || {}).retention_days || 90;
        const monSet = new Set(camCfg.monitored_cameras || []);
        const termAsg = JSON.parse(JSON.stringify(camCfg.terminal_assignments || {}));
        const terms = camCfg.terminals || [];

        frag.appendChild(
          el("div", { class: "view-header" },
            el("div", {},
              el("h2", { class: "view-title" }, "SENTINEL Security Center"),
              el("p", { class: "view-sub" }, `${cams.length} camera(s) · ${monSet.size} monitored · ${armedCount} armed terminal(s) · ${sum.total_events || 0} persisted events (${retDays}d retention · metadata only, no audio/video recording)`)
            ),
            el("div", { class: "view-header-actions" },
              A().actionButton({ label: "Refresh", className: "btn-primary btn-sm", onClick: load })
            )
          )
        );

        // KPI Strip
        frag.appendChild(
          el("div", { class: "home-kpi-strip" },
            el("div", { class: `kpi-mini glass-card ${activeInc.length ? "kpi-warn" : ""}` }, el("span", { class: "kpi-label" }, "Active Incidents"), el("strong", { class: "kpi-val" }, String(activeInc.length))),
            el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "Total Recorded"), el("strong", { class: "kpi-val" }, String(sum.total_events || 0))),
            el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "Activated Monitoring"), el("strong", { class: "kpi-val" }, String(sum.activated_monitoring || 0))),
            el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "Suppressed / Unarmed"), el("strong", { class: "kpi-val" }, String(sum.suppressed_events || 0))),
            el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "Delivered to Terminals"), el("strong", { class: "kpi-val" }, String(sum.terminal_delivered || 0)))
          )
        );

        // Multi-Camera Monitoring + Per-Terminal Alert & Featured Camera Assignments
        const monChecks = new Map();
        const termSelects = new Map();
        const termAlertChecks = new Map();
        const camSaveMsg = el("span", { class: "mono-muted" }, "");

        frag.appendChild(
          el("section", { class: "glass-card" },
            el("div", { class: "card-head" },
              el("div", {},
                el("h3", { class: "card-title" }, "Multi-Camera Monitoring & Terminal Assignments"),
                el("span", { class: "card-subtitle" }, "Separate simultaneous monitored cameras, per-terminal alert cameras, and each terminal's featured camera (fullscreen alerts & terminal volume preserved).")
              ),
              el("div", { class: "cc-att-actions" },
                camSaveMsg,
                A().actionButton({
                  label: "Save & Push to Terminals",
                  className: "btn-primary btn-xs",
                  onClick: async () => {
                    const monitored = [];
                    monChecks.forEach((cb, cid) => { if (cb.checked) monitored.push(cid); });
                    const assignments = {};
                    terms.forEach((t) => {
                      const featSel = termSelects.get(t.id);
                      const aMap = termAlertChecks.get(t.id) || new Map();
                      const alerts = [];
                      aMap.forEach((cb, cid) => { if (cb.checked) alerts.push(cid); });
                      assignments[t.id] = {
                        alert_cameras: alerts,
                        featured_camera: featSel ? featSel.value : "",
                      };
                    });
                    const res = await N().api("/nexus-api/sentinel/cameras-config", {
                      method: "PUT",
                      body: JSON.stringify({ monitored_cameras: monitored, terminal_assignments: assignments }),
                    });
                    camSaveMsg.textContent = `Saved (${monitored.length} monitored · pushed to ${(res.pushed_terminals || []).length} terminal(s))`;
                  },
                })
              )
            ),
            el("div", { class: "view-grid-2" },
              el("div", {},
                el("h4", { class: "card-title" }, "Simultaneously Monitored Cameras"),
                cams.length
                  ? el("div", { class: "feed-list" }, ...cams.map((c) => {
                      const cb = el("input", { type: "checkbox", checked: monSet.has(c.entity_id), "aria-label": `Monitor ${c.name}` });
                      monChecks.set(c.entity_id, cb);
                      return el("label", { class: "feed-item" },
                        el("div", { class: "feed-item-main" },
                          el("div", { class: "feed-item-title" }, c.name),
                          el("div", { class: "feed-item-meta mono" }, c.entity_id)
                        ),
                        cb
                      );
                    }))
                  : el("div", { class: "empty-state" }, "No Home Assistant cameras discovered.")
              ),
              el("div", {},
                el("h4", { class: "card-title" }, "Per-Terminal Featured & Alert Cameras"),
                terms.length
                  ? el("div", { class: "feed-list" }, ...terms.map((t) => {
                      const cur = termAsg[t.id] || { alert_cameras: Array.from(monSet), featured_camera: "" };
                      const aSet = new Set(cur.alert_cameras || []);
                      const featSel = el("select", { class: "apex-input", "aria-label": `Featured camera for ${t.name}` },
                        el("option", { value: "" }, "Default Featured Camera"),
                        ...cams.map((c) => el("option", { value: c.entity_id, selected: cur.featured_camera === c.entity_id }, c.name))
                      );
                      termSelects.set(t.id, featSel);
                      const aMap = new Map();
                      termAlertChecks.set(t.id, aMap);
                      return el("div", { class: "feed-item" },
                        el("div", { class: "feed-item-main" },
                          el("div", { class: "feed-item-title" }, `${t.name} (${t.profile || "terminal"})`),
                          el("div", { class: "feed-item-meta" }, "Featured Camera:"),
                          featSel,
                          el("div", { class: "feed-item-meta" }, "Alert Cameras:"),
                          el("div", { class: "cc-att-actions" }, ...cams.map((c) => {
                            const acb = el("input", { type: "checkbox", checked: aSet.has(c.entity_id), "aria-label": `Alert ${t.name} for ${c.name}` });
                            aMap.set(c.entity_id, acb);
                            return el("label", { class: "pill info" }, acb, ` ${c.name}`);
                          }))
                        )
                      );
                    }))
                  : el("div", { class: "empty-state" }, "No active ASTRA terminals registered right now.")
              )
            )
          )
        );

        // Active Incidents (Separated from Historical Events) + Armed Status & Retention Config
        const retInput = el("input", { type: "number", min: "7", max: "365", value: String(retDays), class: "apex-input", "aria-label": "Retention days" });
        frag.appendChild(
          el("div", { class: "view-grid-2" },
            el("section", { class: `glass-card ${activeInc.length ? "cc-attention" : ""}` },
              el("div", { class: "card-head" },
                el("h3", { class: "card-title" }, `Active SENTINEL Incidents (${activeInc.length})`),
                N().statusPill(activeInc.length ? "ACTIVE" : "CLEAR", activeInc.length ? "warn" : "ok")
              ),
              el("p", { class: "mono-muted" }, (d.sentinel || {}).bedroom_monitoring_note || ""),
              activeInc.length
                ? el("div", { class: "feed-list" }, ...activeInc.map((ev) =>
                    el("div", { class: "feed-item" },
                      el("div", { class: "feed-item-main" },
                        el("div", { class: "feed-item-title" }, `${ev.camera_name} · ${ev.trigger_type.toUpperCase()}`),
                        el("div", { class: "feed-item-meta" }, `${N().fmtRelative(ev.occurred_at)} · Armed: ${(ev.armed_terminals || []).join(", ") || "No"} · Playback: ${ev.playback_result}`)
                      ),
                      A().actionButton({
                        label: "Resolve",
                        className: "btn-ghost btn-xs",
                        onClick: async () => {
                          await N().api(`/nexus-api/sentinel/events/${encodeURIComponent(ev.id)}/resolve`, { method: "POST" });
                          load();
                        },
                      })
                    )
                  ))
                : el("div", { class: "empty-state" }, "No active SENTINEL incidents right now. Historical detections remain preserved below.")
            ),
            el("section", { class: "glass-card" },
              el("div", { class: "card-head" }, el("h3", { class: "card-title" }, "Armed Terminals & Retention Policy")),
              el("div", { class: "feed-list" },
                ...Object.entries(armedMap).map(([cam, termsArr]) =>
                  el("div", { class: "feed-item" },
                    el("span", { class: "mono" }, cam),
                    N().statusPill((termsArr || []).length ? `Armed (${termsArr.join(", ")})` : "Idle / Unarmed", (termsArr || []).length ? "ok" : "info")
                  )
                ),
                el("div", { class: "feed-item" },
                  el("span", {}, "History Retention (days, default 90)"),
                  el("div", { class: "cc-att-actions" },
                    retInput,
                    A().actionButton({
                      label: "Save",
                      className: "btn-primary btn-xs",
                      onClick: async () => {
                        await N().api("/nexus-api/sentinel/config", { method: "PUT", body: JSON.stringify({ retention_days: Number(retInput.value) || 90 }) });
                        load();
                      },
                    })
                  )
                )
              )
            )
          )
        );

        // Activity Charts (24h Hourly + 14d Daily)
        frag.appendChild(
          el("div", { class: "view-grid-2" },
            el("section", { class: "glass-card" },
              el("div", { class: "card-head" }, el("h3", { class: "card-title" }, "24-Hour Detection Activity"), el("span", { class: "mono-muted" }, "Blue = Activated · Gray = Suppressed")),
              renderActivityBars(charts.hourly_24h || [], "label")
            ),
            el("section", { class: "glass-card" },
              el("div", { class: "card-head" }, el("h3", { class: "card-title" }, "14-Day Detection Trend"), el("span", { class: "mono-muted" }, `${retDays}d Retention`)),
              renderActivityBars(charts.daily_14d || [], "day")
            )
          )
        );

        // Persistent Historical Event Log with Server-Side Pagination (Top & Bottom) & Full Filters
        const sensorSources = Array.isArray(sEvs.sources) ? sEvs.sources : [];
        const camSel = el("select", { class: "apex-input", "aria-label": "Filter by camera or sensor" },
          el("option", { value: "" }, "All Cameras & Sensors"),
          cams.length
            ? el("optgroup", { label: "Cameras" },
                ...cams.map((c) => el("option", { value: c.entity_id, selected: sFilter.camera === c.entity_id }, c.name))
              )
            : null,
          sensorSources.length
            ? el("optgroup", { label: "Sound & Detection Sensors" },
                ...sensorSources.map((src) => el("option", { value: src.value, selected: sFilter.camera === src.value }, src.label))
              )
            : null
        );
        const trigSel = el("select", { class: "apex-input", "aria-label": "Filter by trigger type" },
          el("option", { value: "" }, "All Triggers"),
          ...["sound", "motion", "person", "occupancy", "door", "other"].map((t) => el("option", { value: t, selected: sFilter.trigger_type === t }, t.toUpperCase()))
        );
        const actSel = el("select", { class: "apex-input", "aria-label": "Filter by outcome" },
          el("option", { value: "" }, "All Outcomes"),
          el("option", { value: "true", selected: sFilter.activated === "true" }, "Activated Monitoring"),
          el("option", { value: "false", selected: sFilter.activated === "false" }, "Suppressed / Non-Activating")
        );
        const sinceIn = el("input", { type: "date", class: "apex-input", value: sFilter.since ? sFilter.since.slice(0, 10) : "", "aria-label": "From date" });
        const untilIn = el("input", { type: "date", class: "apex-input", value: sFilter.until ? sFilter.until.slice(0, 10) : "", "aria-label": "To date" });
        const qIn = el("input", { type: "search", class: "apex-input", value: sFilter.q, placeholder: "Search camera, sensor, suppression reason…", "aria-label": "Search SENTINEL events" });

        const historyTitle = el("h3", { class: "card-title" }, "Persistent Camera Event History");
        const historyBodySlot = el("div", {});
        const historyCard = el("section", { class: "glass-card" },
          el("div", { class: "card-head" }, historyTitle),
          el("div", { class: "audit-filters" }, qIn, camSel, trigSel, actSel, sinceIn, untilIn),
          historyBodySlot
        );

        function pageWindow(cur, total) {
          if (total <= 7) return Array.from({ length: total }, (_, i) => i + 1);
          const pages = [1];
          const start = Math.max(2, cur - 1);
          const end = Math.min(total - 1, cur + 1);
          if (start > 2) pages.push("…");
          for (let p = start; p <= end; p++) pages.push(p);
          if (end < total - 1) pages.push("…");
          pages.push(total);
          return pages;
        }

        function buildPager(evData, position) {
          const totalEvs = Number(evData.total || 0);
          const curPage = Number(evData.page || sFilter.page || 1);
          const totalPages = Number(evData.total_pages || 1);
          const ps = Number(evData.page_size || sFilter.page_size || 25);
          const startIdx = totalEvs === 0 ? 0 : (curPage - 1) * ps + 1;
          const endIdx = Math.min(totalEvs, curPage * ps);

          const goPage = (targetPage) => {
            const clamped = Math.max(1, Math.min(totalPages, targetPage));
            if (clamped === sFilter.page) return;
            sFilter.page = clamped;
            loadEventsOnly(position === "bottom");
          };

          const sizeSel = el("select", { class: "apex-input sentinel-pager-size", "aria-label": `Records per page (${position})` },
            ...[25, 50, 100].map((n) => el("option", { value: String(n), selected: sFilter.page_size === n }, `${n} / page`))
          );
          sizeSel.addEventListener("change", () => {
            sFilter.page_size = Number(sizeSel.value) || 25;
            sFilter.page = 1;
            loadEventsOnly(position === "bottom");
          });

          const pageButtons = pageWindow(curPage, totalPages).map((item) => {
            if (item === "…") return el("span", { class: "mono-muted" }, "…");
            const active = item === curPage;
            return el("button", {
              type: "button",
              class: active ? "btn-primary btn-xs" : "btn-ghost btn-xs",
              "aria-current": active ? "page" : null,
              onClick: () => goPage(item),
            }, String(item));
          });

          return el("nav", { class: `sentinel-pager sentinel-pager-${position}`, "aria-label": `Event history pagination (${position})` },
            el("span", { class: "mono-muted" }, totalEvs > 0 ? `Showing ${startIdx}–${endIdx} of ${totalEvs} · Page ${curPage} of ${totalPages}` : "Showing 0 events"),
            el("div", { class: "sentinel-pager-controls" },
              el("button", { type: "button", class: "btn-ghost btn-xs", disabled: curPage <= 1, onClick: () => goPage(1) }, "« First"),
              el("button", { type: "button", class: "btn-ghost btn-xs", disabled: curPage <= 1, onClick: () => goPage(curPage - 1) }, "← Prev"),
              el("div", { class: "sentinel-pager-pages" }, ...pageButtons),
              el("button", { type: "button", class: "btn-ghost btn-xs", disabled: curPage >= totalPages, onClick: () => goPage(curPage + 1) }, "Next →"),
              el("button", { type: "button", class: "btn-ghost btn-xs", disabled: curPage >= totalPages, onClick: () => goPage(totalPages) }, "Last »"),
              sizeSel
            )
          );
        }

        function renderEventsBody(evData) {
          const histEvs = evData.items || [];
          const totalEvs = Number(evData.total || histEvs.length || 0);
          historyTitle.textContent = `Persistent Camera Event History (${totalEvs} total)`;
          const bodyFrag = document.createDocumentFragment();
          bodyFrag.appendChild(buildPager(evData, "top"));
          if (histEvs.length) {
            bodyFrag.appendChild(
              el("div", { class: "data-table-wrap" },
                el("table", { class: "data-table" },
                  el("thead", {}, el("tr", {},
                    el("th", {}, "Timestamp"), el("th", {}, "Camera / Sensor"), el("th", {}, "Trigger"),
                    el("th", {}, "Armed"), el("th", {}, "Outcome / Suppression"), el("th", {}, "Delivery & Playback")
                  )),
                  el("tbody", {}, ...histEvs.map((ev) =>
                    el("tr", {},
                      el("td", { class: "mono-muted" }, new Date(ev.occurred_at).toLocaleString()),
                      el("td", {}, el("strong", {}, ev.camera_name), el("div", { class: "mono-muted" }, ev.sensor_entity)),
                      el("td", {}, N().statusPill(ev.trigger_type.toUpperCase(), ev.trigger_type === "sound" ? "warn" : "info")),
                      el("td", { class: "mono-muted" }, ev.armed ? `Armed (${(ev.armed_terminals || []).join(", ")})` : "Unarmed"),
                      el("td", {}, ev.activated_monitoring
                        ? N().statusPill(ev.active ? "ACTIVE INCIDENT" : "Activated (Resolved)", ev.active ? "warn" : "ok")
                        : N().statusPill(`Suppressed: ${ev.suppression_reason || "unarmed"}`, "info")),
                      el("td", { class: "mono-muted" },
                        `${ev.terminal_delivered ? "Delivered: " + (ev.delivered_terminals || []).join(", ") : "Not delivered"} · Playback: ${ev.playback_result}`)
                    )
                  ))
                )
              )
            );
          } else {
            bodyFrag.appendChild(el("div", { class: "empty-state" }, "No camera sound or motion detections match the current filters."));
          }
          bodyFrag.appendChild(buildPager(evData, "bottom"));
          historyBodySlot.replaceChildren(bodyFrag);
        }

        async function loadEventsOnly(scrollToCardTop = false) {
          const curWinY = window.scrollY;
          const curMainTop = main.scrollTop;
          try {
            const evData = await N().api(`/nexus-api/sentinel/events?${buildQs().toString()}`);
            renderEventsBody(evData);
            if (scrollToCardTop) {
              const rect = historyCard.getBoundingClientRect();
              if (rect.top < 64) {
                historyCard.scrollIntoView({ behavior: "smooth", block: "start" });
              }
            } else {
              requestAnimationFrame(() => {
                main.scrollTop = curMainTop;
                if (window.scrollY !== curWinY) window.scrollTo(window.scrollX, curWinY);
              });
            }
          } catch (err) {
            historyBodySlot.replaceChildren(el("div", { class: "form-error", role: "alert" }, err?.message || "Failed to load SENTINEL events."));
          }
        }

        camSel.addEventListener("change", () => { sFilter.camera = camSel.value; sFilter.page = 1; loadEventsOnly(false); });
        trigSel.addEventListener("change", () => { sFilter.trigger_type = trigSel.value; sFilter.page = 1; loadEventsOnly(false); });
        actSel.addEventListener("change", () => { sFilter.activated = actSel.value; sFilter.page = 1; loadEventsOnly(false); });
        sinceIn.addEventListener("change", () => { sFilter.since = sinceIn.value ? `${sinceIn.value}T00:00:00` : ""; sFilter.page = 1; loadEventsOnly(false); });
        untilIn.addEventListener("change", () => { sFilter.until = untilIn.value ? `${untilIn.value}T23:59:59` : ""; sFilter.page = 1; loadEventsOnly(false); });
        let tmr = null;
        qIn.addEventListener("input", () => { sFilter.q = qIn.value.trim(); sFilter.page = 1; clearTimeout(tmr); tmr = setTimeout(() => loadEventsOnly(false), 250); });

        renderEventsBody(sEvs);
        frag.appendChild(historyCard);

        // Camera Wall (On-Demand Snapshots)
        frag.appendChild(
          el("section", { class: "glass-card" },
            el("div", { class: "card-head" }, el("h3", { class: "card-title" }, `Camera Wall (${cams.length})`), el("span", { class: "pill info" }, "On-Demand Snapshots")),
            cams.length
              ? el("div", { class: "device-grid" }, ...cams.map((c) => {
                  const img = el("img", { src: `${c.snapshot_url}?t=${Date.now()}`, alt: `Snapshot of ${c.name}`, class: "cam-snap-img" });
                  return el("div", { class: "device-card" },
                    el("div", { class: "device-card-row" },
                      el("div", { class: "device-info" }, el("div", { class: "device-name" }, c.name), el("div", { class: "device-state mono-muted" }, c.entity_id)),
                      N().statusPill(c.online ? c.state : "Offline", c.online ? "ok" : "warn")
                    ),
                    img,
                    el("div", { class: "cc-att-actions" },
                      A().actionButton({ label: "Refresh Frame", className: "btn-ghost btn-xs", onClick: () => { img.src = `${c.snapshot_url}?t=${Date.now()}`; } }),
                      A().actionButton({ label: "Enlarge", className: "btn-primary btn-xs", onClick: () => N().openModal(c.name, el("img", { src: `${c.snapshot_url}?t=${Date.now()}`, alt: c.name, class: "cam-snap-modal" })) })
                    )
                  );
                }))
              : el("div", { class: "empty-state" }, "No camera.* entities discovered in Home Assistant.")
          )
        );
        root.replaceChildren(frag);
        requestAnimationFrame(() => {
          main.scrollTop = prevMainTop;
          if (window.scrollY !== prevWinY) window.scrollTo(window.scrollX, prevWinY);
        });
      } catch (err) {
        root.replaceChildren(el("div", { class: "glass-card form-error", role: "alert" }, err?.message || "Security & SENTINEL unavailable."));
      }
    }

    load();
  }

  window.NexusOps = { renderMediaHub, renderSecuritySentinel };
  if (window.NEXUS && typeof window.NEXUS.registerView === "function") {
    window.NEXUS.registerView("media-hub", renderMediaHub);
    window.NEXUS.registerView("security-sentinel", renderSecuritySentinel);
  }
})();
