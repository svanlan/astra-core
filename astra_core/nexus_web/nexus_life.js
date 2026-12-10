/* NEXUS Calendar, School Intelligence & Daily Briefing Administration (ASTRA Workspace Tab) */
(() => {
  "use strict";

  let lifeSubTab = "calendar";

  function N() { return window.NEXUS; }
  function A() { return window.NexusActions || window.NEXUSActions; }
  function el(tag, attrs, ...children) { return N().el(tag, attrs, children); }

  function renderLifeAdmin(main) {
    const root = el("section", { class: "view-wrap", "data-view-marker": "astra-life-admin" });
    main.appendChild(root);

    const tabs = [
      { id: "calendar", label: "Google Calendar & AGENDA" },
      { id: "school", label: "School Intelligence" },
      { id: "briefing", label: "Daily Briefing" },
    ];

    async function load() {
      root.textContent = "";
      root.appendChild(
        el("div", { class: "segmented-bar", role: "tablist" }, ...tabs.map((t) =>
          el("button", {
            type: "button", class: "seg-btn", role: "tab",
            "aria-selected": lifeSubTab === t.id ? "true" : "false",
            onClick: () => { lifeSubTab = t.id; load(); },
          }, t.label)
        ))
      );
      const body = el("div", { class: "view-wrap" });
      root.appendChild(body);
      if (lifeSubTab === "calendar") await drawCalendar(body, load);
      else if (lifeSubTab === "school") await drawSchool(body, load);
      else await drawBriefing(body, load);
    }

    async function drawCalendar(body, refresh) {
      const d = await N().api("/nexus-api/calendar/overview");
      const cfg = d.config || {};
      const ag = d.agenda || {};
      const connected = !!(cfg.ical_configured || cfg.oauth_configured);
      const emailIn = el("input", { type: "email", class: "apex-input", placeholder: "endoflineprod@gmail.com", value: cfg.account_email || "endoflineprod@gmail.com" });
      const icalIn = el("input", { type: "password", class: "apex-input", placeholder: "Paste Secret address in iCal format (https://calendar.google.com/calendar/ical/.../basic.ics)" });
      const icalForm = el("form", { class: "apex-form", style: "margin-bottom:14px;padding:12px;border:1px solid rgba(255,255,255,0.08);border-radius:12px" },
        el("div", { class: "card-subtitle", style: "margin-bottom:8px" }, "Private iCal (.ics) Sync — Zero Google Cloud, never expires. Paste once and ASTRA stays synced automatically."),
        el("div", { class: "view-grid-2" }, emailIn, icalIn),
        el("div", { class: "dialog-actions", style: "margin-top:8px" },
          el("button", { type: "submit", class: "btn-primary btn-xs" }, cfg.ical_configured ? "Update iCal URL & Sync" : "Save iCal URL & Sync")
        )
      );
      icalForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const url = icalIn.value.trim();
        if (!url) { N().toast("Paste your Google Calendar Secret iCal URL first.", true); return; }
        try {
          const r = await N().api("/nexus-api/calendar/ical", {
            method: "PUT",
            body: { account_email: emailIn.value.trim(), ical_url: url, calendar_name: emailIn.value.trim() || "Google Calendar", timezone: cfg.timezone || "America/Chicago" },
          });
          const s = r.sync || {};
          N().toast(s.ok ? `Connected! Synced ${s.synced} calendar events.` : (s.error || "Saved URL, sync failed."), !s.ok);
          icalIn.value = "";
          refresh();
        } catch (err) {
          N().toast(err.message || "Failed to save iCal URL", true);
        }
      });

      body.appendChild(
        el("section", { class: "glass-card" },
          el("div", { class: "card-head" },
            el("div", {},
              el("h3", { class: "card-title" }, "Google Calendar & ASTRA AGENDA"),
              el("span", { class: "card-subtitle" }, `Account: ${cfg.account_email || "Not linked"} · Timezone: ${cfg.timezone || "America/Chicago"} · Last sync: ${cfg.last_sync_at || "Never"}`)
            ),
            el("div", { class: "cc-att-actions" },
              N().statusPill(cfg.ical_configured ? "iCal Connected" : cfg.oauth_configured ? "OAuth Configured" : "Not Connected", connected ? "ok" : "warn"),
              A().actionButton({
                label: "Sync Now", className: "btn-primary btn-xs",
                onClick: async () => {
                  const r = await N().api("/nexus-api/calendar/sync", { method: "POST" });
                  N().toast(r.ok ? `Synced ${r.synced} Google Calendar events.` : (r.error || "Sync failed"), !r.ok);
                  refresh();
                },
              })
            )
          ),
          icalForm,
          el("div", { class: "feed-list" },
            ...((ag.upcoming_events || []).length
              ? ag.upcoming_events.slice(0, 12).map((ev) =>
                  el("div", { class: "feed-item" },
                    el("div", { class: "feed-item-main" },
                      el("div", { class: "feed-item-title" }, ev.title),
                      el("div", { class: "feed-item-meta" }, `${ev.start_iso} · ${ev.calendar_name}${ev.location ? " · " + ev.location : ""}`)
                    ),
                    N().statusPill(ev.source.toUpperCase(), ev.source === "school" ? "warn" : "info")
                  )
                )
              : [el("div", { class: "empty-state" }, "No upcoming events cached yet. Paste your Private iCal URL above to sync Google Calendar.")])
          )
        )
      );
    }

    async function drawSchool(body, refresh) {
      const d = await N().api("/nexus-api/school/overview");
      const tod = d.today_status || {};
      const nameIn = el("input", { type: "text", class: "apex-input", placeholder: "Official School Name", required: true });
      const distIn = el("input", { type: "text", class: "apex-input", placeholder: "District Name" });
      const kindSel = el("select", { class: "apex-input" },
        el("option", { value: "ics" }, "Official ICS / iCalendar Feed"),
        el("option", { value: "rss" }, "Official RSS / Atom Feed"),
        el("option", { value: "html_announcements" }, "Official HTML Announcements Page"),
        el("option", { value: "html_calendar" }, "Official HTML Calendar Page")
      );
      const urlIn = el("input", { type: "url", class: "apex-input", placeholder: "Official public school source URL", required: true });

      const form = el("form", { class: "glass-card apex-form" },
        el("div", { class: "card-head" },
          el("h3", { class: "card-title" }, "Configure Official School Information Source"),
          N().statusPill(tod.classification || "unconfigured", tod.classification === "unconfigured" ? "warn" : "ok")
        ),
        el("div", { class: "view-grid-2" }, nameIn, distIn, kindSel, urlIn),
        el("div", { class: "dialog-actions" }, el("button", { type: "submit", class: "btn-primary btn-sm" }, "Add School Source"))
      );
      form.addEventListener("submit", async (e) => {
        e.preventDefault();
        try {
          await N().api("/nexus-api/school/sources", {
            method: "POST",
            body: { school_name: nameIn.value.trim(), district_name: distIn.value.trim(), source_kind: kindSel.value, url: urlIn.value.trim() },
          });
          N().toast("Official school source saved.");
          refresh();
        } catch (err) { N().toast(err?.message || "Invalid source", true); }
      });
      body.appendChild(form);

      body.appendChild(
        el("section", { class: "glass-card" },
          el("div", { class: "card-head" }, el("h3", { class: "card-title" }, `Configured Sources (${(d.sources || []).length})`)),
          (d.sources || []).length
            ? el("div", { class: "feed-list" }, ...d.sources.map((s) =>
                el("div", { class: "feed-item" },
                  el("div", { class: "feed-item-main" },
                    el("div", { class: "feed-item-title" }, `${s.school_name} (${s.source_kind.toUpperCase()})`),
                    el("div", { class: "feed-item-meta" }, `${s.url} · Extracted: ${s.extracted_count} · ${s.last_error || (s.last_success_at ? "Last OK " + N().fmtRelative(s.last_success_at) : "Not synced yet")}`)
                  ),
                  A().actionButton({
                    label: "Refresh Now", className: "btn-ghost btn-xs",
                    onClick: async () => {
                      const r = await N().api(`/nexus-api/school/sources/${encodeURIComponent(s.id)}/refresh`, { method: "POST" });
                      N().toast(r.ok ? `Extracted ${r.extracted} school event(s).` : (r.error || "Refresh failed"), !r.ok);
                      refresh();
                    },
                  })
                )
              ))
            : el("div", { class: "empty-state" }, "No official school sources configured yet. Add your school's ICS, RSS, or announcements URL above.")
        )
      );
    }

    async function drawBriefing(body) {
      const d = await N().api("/nexus-api/briefing/overview");
      const cfg = d.config || {};
      body.appendChild(
        el("section", { class: "glass-card" },
          el("div", { class: "card-head" },
            el("h3", { class: "card-title" }, "Unified Daily Briefing Preview"),
            N().statusPill(cfg.proactive_enabled ? "Proactive ON" : "Manual Only (Proactive OFF)", cfg.proactive_enabled ? "ok" : "info")
          ),
          el("p", { style: "font-size:0.95rem;line-height:1.5;color:#e2e8f0" }, d.preview_spoken || ""),
          el("p", { class: "mono-muted" }, `Preferred Time: ${cfg.preferred_time} · Terminal: ${cfg.preferred_terminal} · Quiet Hours: ${cfg.quiet_hours_start}–${cfg.quiet_hours_end}`)
        )
      );
    }

    load();
  }

  window.NexusLife = { renderLifeAdmin };
})();
