/* NEXUS Knowledge Center — Personal Knowledge System & Retrieval Inspector */
(() => {
  "use strict";

  let kcTab = "library";
  let kcCategory = "";
  let kcQuery = "";

  function N() { return window.NEXUS; }
  function A() { return window.NexusActions || window.NEXUSActions; }
  function el(tag, attrs, ...children) { return N().el(tag, attrs, children); }

  function renderKnowledgeCenter(main) {
    const root = el("section", { class: "view-wrap", "data-view-marker": "knowledge-center" });
    main.appendChild(root);

    const tabs = [
      { id: "library", label: "Knowledge Library" },
      { id: "memory", label: "Memory Activity" },
      { id: "profile", label: "Personal Profile" },
      { id: "people", label: "People & Family" },
      { id: "bulk", label: "Bulk Import" },
      { id: "inspector", label: "Retrieval Inspector" },
    ];

    async function load() {
      root.textContent = "";
      if (!N().state.session.unlocked) {
        root.appendChild(
          el("div", { class: "view-header" },
            el("div", {},
              el("h2", { class: "view-title" }, "Knowledge Center"),
              el("p", { class: "view-sub" }, "Personal profile, family information, preferences, recipes & memory activity — protected by admin lock")
            )
          )
        );
        root.appendChild(N().requireAdminBanner("Knowledge Center Locked", "Unlock with the ASTRA master password to view or manage personal knowledge."));
        return;
      }
      root.appendChild(
        el("div", { class: "view-header" },
          el("div", {},
            el("h2", { class: "view-title" }, "Knowledge Center"),
            el("p", { class: "view-sub" }, "Teach ASTRA about your life, family, preferences, household, projects & reference docs — retrieved automatically during conversations")
          ),
          el("div", { class: "view-header-actions" },
            A().actionButton({ label: "+ Add Knowledge", className: "btn-primary btn-sm", onClick: () => openEntryModal(null, load) }),
            A().actionButton({ label: "Refresh", className: "btn-ghost btn-sm", onClick: load })
          )
        )
      );

      root.appendChild(
        el("div", { class: "segmented-bar", role: "tablist" }, ...tabs.map((t) =>
          el("button", {
            type: "button", class: "seg-btn", role: "tab",
            "aria-selected": kcTab === t.id ? "true" : "false",
            onClick: () => { kcTab = t.id; load(); },
          }, t.label)
        ))
      );

      const body = el("div", { class: "view-wrap" }, el("p", { class: "mono-muted" }, "Loading Knowledge Center…"));
      root.appendChild(body);

      try {
        const qs = new URLSearchParams();
        if (kcQuery) qs.set("q", kcQuery);
        if (kcCategory) qs.set("category", kcCategory);
        const d = await N().api(`/nexus-api/knowledge/overview?${qs.toString()}`);
        body.textContent = "";
        if (kcTab === "library") drawLibrary(body, d, load);
        else if (kcTab === "memory") await drawMemoryActivity(body, load);
        else if (kcTab === "profile") drawProfile(body, d.profile || {}, load);
        else if (kcTab === "people") drawPeople(body, d.people || [], load);
        else if (kcTab === "bulk") drawBulkImport(body, d.categories || [], load);
        else if (kcTab === "inspector") drawInspector(body);
      } catch (err) {
        body.textContent = "";
        body.appendChild(el("div", { class: "glass-card form-error", role: "alert" }, err?.message || "Knowledge Center unavailable."));
      }
    }

    function openEntryModal(entry, onSaved) {
      const titleIn = el("input", { type: "text", class: "apex-input", value: entry?.title || "", placeholder: "e.g., Movie Genre Preferences", required: true });
      const catIn = el("input", { type: "text", class: "apex-input", value: entry?.category || "Preferences", placeholder: "Category" });
      const typeIn = el("select", { class: "apex-input" },
        ...["fact", "preference", "person", "recipe", "project", "routine", "document"].map((k) => el("option", { value: k }, k))
      );
      typeIn.value = entry?.entry_type || "fact";
      const scopeIn = el("select", { class: "apex-input" },
        el("option", { value: "household" }, "Household (All Family Profiles)"),
        el("option", { value: "personal" }, "Personal"),
        el("option", { value: "adult" }, "Adult Only"),
        el("option", { value: "admin" }, "Admin Only")
      );
      scopeIn.value = entry?.access_scope || "household";
      const tagsIn = el("input", { type: "text", class: "apex-input", value: entry?.tags || "", placeholder: "comma-separated tags" });
      const contentIn = el("textarea", { class: "apex-input", rows: "6", placeholder: "Enter durable facts, preferences, recipes, or reference details for ASTRA…" }, entry?.content || "");
      const localCb = el("input", { type: "checkbox" });
      localCb.checked = entry ? !!entry.local_only : true;

      const form = el("form", { class: "apex-form" },
        el("label", { class: "field-label" }, el("span", {}, "Title"), titleIn),
        el("div", { class: "view-grid-2" },
          el("label", { class: "field-label" }, el("span", {}, "Category"), catIn),
          el("label", { class: "field-label" }, el("span", {}, "Entry Type"), typeIn)
        ),
        el("div", { class: "view-grid-2" },
          el("label", { class: "field-label" }, el("span", {}, "Access Scope"), scopeIn),
          el("label", { class: "field-label" }, el("span", {}, "Tags"), tagsIn)
        ),
        el("label", { class: "field-label" }, el("span", {}, "Knowledge Content"), contentIn),
        el("label", { class: "inline-check" }, localCb, el("span", {}, "Local inference only (never send to cloud providers)")),
        el("div", { class: "dialog-actions" },
          el("button", { type: "submit", class: "btn-primary" }, entry ? "Update Knowledge" : "Save Knowledge")
        )
      );
      form.addEventListener("submit", async (e) => {
        e.preventDefault();
        try {
          await N().api("/nexus-api/knowledge/entries", {
            method: "POST",
            body: {
              id: entry && !entry.legacy ? entry.id : null,
              title: titleIn.value.trim(),
              category: catIn.value.trim() || "Preferences",
              entry_type: typeIn.value,
              tags: tagsIn.value.trim(),
              content: contentIn.value.trim(),
              access_scope: scopeIn.value,
              local_only: localCb.checked,
            },
          });
          document.getElementById("modal-dialog").close();
          N().toast("Knowledge saved — immediately available to ASTRA.");
          onSaved();
        } catch (err) { N().toast(err?.message || "Failed to save.", true); }
      });
      N().openModal(entry ? "Edit Knowledge Entry" : "Add Personal Knowledge", form);
    }

    function drawLibrary(body, d, refresh) {
      const stats = d.stats || {};
      const entries = d.entries || [];
      const qIn = el("input", { type: "search", class: "apex-input", value: kcQuery, placeholder: "Search knowledge entries, tags, content…" });
      const cSel = el("select", { class: "apex-input" },
        el("option", { value: "" }, `All Categories (${stats.total_entries || 0})`),
        ...(d.categories || []).map((c) => el("option", { value: c }, c))
      );
      cSel.value = kcCategory;
      let tmr = null;
      qIn.addEventListener("input", () => { kcQuery = qIn.value.trim(); clearTimeout(tmr); tmr = setTimeout(refresh, 220); });
      cSel.addEventListener("change", () => { kcCategory = cSel.value; refresh(); });

      body.appendChild(
        el("div", { class: "audit-filters glass-card", style: "grid-template-columns:2fr 1fr" }, qIn, cSel)
      );

      if (!entries.length) {
        body.appendChild(el("div", { class: "glass-card empty-state" }, "No knowledge entries match your filter. Click '+ Add Knowledge' or 'Bulk Import' to start teaching ASTRA."));
        return;
      }

      body.appendChild(
        el("div", { class: "device-grid" }, ...entries.map((en) =>
          el("article", { class: "glass-card", style: "display:flex;flex-direction:column;gap:8px" },
            el("div", { class: "card-head" },
              el("div", {},
                el("h3", { class: "card-title" }, en.title),
                el("span", { class: "card-subtitle" }, `${en.category} · ${en.entry_type} · ${en.access_scope}${en.local_only ? " · Local-only" : ""}`)
              ),
              en.legacy ? el("span", { class: "pill info" }, "Legacy Preserved") : el("span", { class: "pill ok" }, `Rev ${en.revision}`)
            ),
            el("p", { style: "margin:0;color:#cbd5e1;font-size:0.86rem;line-height:1.45" }, en.content.length > 260 ? en.content.slice(0, 260) + "…" : en.content),
            el("div", { class: "cc-att-actions", style: "margin-top:auto" },
              !en.legacy ? A().actionButton({ label: "Edit", className: "btn-ghost btn-xs", onClick: () => openEntryModal(en, refresh) }) : null,
              !en.legacy && en.revision > 1 ? A().actionButton({
                label: "Rollback", className: "btn-ghost btn-xs",
                onClick: async () => { await N().api(`/nexus-api/knowledge/entries/${encodeURIComponent(en.id)}/rollback`, { method: "POST" }); N().toast("Rolled back entry."); refresh(); },
              }) : null,
              !en.legacy ? A().actionButton({
                label: "Delete", className: "btn-danger btn-xs",
                onClick: async () => {
                  const ok = await A().confirmDialog({ title: "Delete Knowledge Entry?", description: `Permanently delete "${en.title}"?`, riskTier: "sensitive", danger: true });
                  if (!ok) return;
                  await N().api(`/nexus-api/knowledge/entries/${encodeURIComponent(en.id)}`, { method: "DELETE" });
                  N().toast("Deleted."); refresh();
                },
              }) : null
            )
          )
        ))
      );
    }

    function drawProfile(body, prof, refresh) {
      const fields = [
        ["name", "Full Name"], ["preferred_name", "Preferred Name"], ["birthday", "Birthday"],
        ["location", "General Location"], ["occupation", "Occupation"], ["interests", "Interests"],
        ["hobbies", "Hobbies"], ["favorite_foods", "Favorite Foods"], ["disliked_foods", "Disliked Foods"],
        ["entertainment_prefs", "Entertainment Preferences"], ["communication_prefs", "Communication Style"],
        ["household_info", "Household Information"], ["goals", "Personal Goals"],
      ];
      const inputs = {};
      const form = el("form", { class: "glass-card apex-form" },
        el("h3", { class: "card-title" }, "Personal Profile (Local-Only Privacy Protected)"),
        el("div", { class: "view-grid-2" }, ...fields.map(([k, lbl]) => {
          const inp = el("input", { type: "text", class: "apex-input", value: prof[k] || "" });
          inputs[k] = inp;
          return el("label", { class: "field-label" }, el("span", {}, lbl), inp);
        })),
        el("div", { class: "dialog-actions" }, el("button", { type: "submit", class: "btn-primary" }, "Save Personal Profile"))
      );
      form.addEventListener("submit", async (e) => {
        e.preventDefault();
        const payload = {};
        Object.entries(inputs).forEach(([k, inp]) => { payload[k] = inp.value.trim(); });
        await N().api("/nexus-api/knowledge/profile", { method: "PUT", body: payload });
        N().toast("Personal Profile saved and active for ASTRA.");
        refresh();
      });
      body.appendChild(form);
    }

    function drawPeople(body, people, refresh) {
      const nameIn = el("input", { type: "text", class: "apex-input", placeholder: "Name", required: true });
      const relIn = el("input", { type: "text", class: "apex-input", placeholder: "Relationship (e.g., Son, Spouse)" });
      const intIn = el("input", { type: "text", class: "apex-input", placeholder: "Interests & Hobbies" });
      const prefIn = el("input", { type: "text", class: "apex-input", placeholder: "Preferences (movies, foods, activities)" });
      const form = el("form", { class: "glass-card apex-form" },
        el("h3", { class: "card-title" }, "Add Family Member or Person"),
        el("div", { class: "view-grid-2" }, nameIn, relIn, intIn, prefIn),
        el("div", { class: "dialog-actions" }, el("button", { type: "submit", class: "btn-primary btn-sm" }, "Save Person"))
      );
      form.addEventListener("submit", async (e) => {
        e.preventDefault();
        await N().api("/nexus-api/knowledge/people", {
          method: "POST",
          body: { name: nameIn.value.trim(), relationship: relIn.value.trim(), interests: intIn.value.trim(), preferences: prefIn.value.trim() },
        });
        N().toast("Person profile saved."); refresh();
      });
      body.appendChild(form);
      if (people.length) {
        body.appendChild(el("div", { class: "device-grid" }, ...people.map((p) =>
          el("div", { class: "glass-card" },
            el("strong", {}, `${p.name} ${p.relationship ? "(" + p.relationship + ")" : ""}`),
            el("p", { class: "mono-muted", style: "margin:4px 0" }, `Interests: ${p.interests || "—"}`),
            el("p", { class: "mono-muted", style: "margin:4px 0" }, `Preferences: ${p.preferences || "—"}`)
          )
        )));
      }
    }

    function drawBulkImport(body, cats, refresh) {
      const ta = el("textarea", { class: "apex-input", rows: "8", placeholder: "Paste multiple paragraphs about yourself, your family, preferences, recipes, or infrastructure (separated by blank lines)…" });
      const out = el("div", { class: "view-wrap" });
      body.appendChild(
        el("section", { class: "glass-card apex-form" },
          el("h3", { class: "card-title" }, "Bulk Import & Assisted Organization"),
          ta,
          el("div", { class: "cc-att-actions" },
            A().actionButton({
              label: "Preview Categorized Entries", className: "btn-ghost btn-sm",
              onClick: async () => {
                const r = await N().api("/nexus-api/knowledge/bulk-import", { method: "POST", body: { text: ta.value, commit: false } });
                out.textContent = "";
                out.appendChild(el("pre", { class: "log-pre" }, JSON.stringify(r.proposed || [], null, 2)));
              },
            }),
            A().actionButton({
              label: "Import & Save All", className: "btn-primary btn-sm",
              onClick: async () => {
                const r = await N().api("/nexus-api/knowledge/bulk-import", { method: "POST", body: { text: ta.value, commit: true } });
                N().toast(`Imported ${r.saved_count} knowledge entries.`);
                kcTab = "library"; refresh();
              },
            })
          ),
          out
        )
      );
    }

    function drawInspector(body) {
      const qIn = el("input", { type: "text", class: "apex-input", placeholder: "Enter a sample question for ASTRA (e.g., What horror movies would I like?)" });
      const profSel = el("select", { class: "apex-input" }, el("option", { value: "family" }, "Family Profile"), el("option", { value: "adult" }, "Adult Profile"));
      const pre = el("pre", { class: "log-pre log-full" }, "Run a retrieval test to inspect matched entries, relevance scores, policy exclusions, and latency.");
      body.appendChild(
        el("section", { class: "glass-card apex-form" },
          el("h3", { class: "card-title" }, "Knowledge Retrieval Inspector"),
          el("div", { class: "audit-filters", style: "grid-template-columns:3fr 1fr auto;padding:0" },
            qIn, profSel,
            A().actionButton({
              label: "Test Retrieval", className: "btn-primary btn-sm",
              onClick: async () => {
                const r = await N().api("/nexus-api/knowledge/test-retrieval", { method: "POST", body: { query: qIn.value.trim(), profile: profSel.value } });
                pre.textContent = JSON.stringify(r, null, 2);
              },
            })
          ),
          pre
        )
      );
    }

    async function drawMemoryActivity(body, refresh) {
      const d = await N().api("/nexus-api/memory/activity");
      const st = d.stats || {};
      const cfg = d.config || {};
      body.appendChild(
        el("section", { class: "glass-card" },
          el("div", { class: "card-head" },
            el("h3", { class: "card-title" }, "Asynchronous Conversational Memory Activity"),
            N().statusPill(`Explicit: ${cfg.explicit_enabled ? "ON" : "OFF"} · Intelligent: ${cfg.intelligent_enabled ? "ON" : "OFF"}`, "ok")
          ),
          el("p", { class: "mono-muted" }, `Saved/Updated: ${st.saved || 0} · Pending: ${st.pending || 0} · Failed: ${st.failed || 0} · Avg Background Processing: ${st.avg_processing_ms || 0} ms`),
          (d.jobs || []).length
            ? el("div", { class: "feed-list" }, ...d.jobs.slice(0, 20).map((j) =>
                el("div", { class: "feed-item" },
                  el("div", { class: "feed-item-main" },
                    el("div", { class: "feed-item-title" }, j.proposed?.title || j.raw_text.slice(0, 80)),
                    el("div", { class: "feed-item-meta" }, `${j.kind} · ${j.profile} · ${j.duration_ms} ms · ${N().fmtRelative(j.created_at)}${j.error ? " · " + j.error : ""}`)
                  ),
                  el("div", { class: "cc-att-actions" },
                    N().statusPill(j.status.toUpperCase(), j.status === "saved" || j.status === "updated" ? "ok" : j.status === "failed" ? "crit" : "warn"),
                    j.status === "failed" ? A().actionButton({ label: "Retry", className: "btn-ghost btn-xs", onClick: async () => { await N().api(`/nexus-api/memory/jobs/${encodeURIComponent(j.id)}/action`, { method: "POST", body: { action: "retry" } }); refresh(); } }) : null
                  )
                )
              ))
            : el("div", { class: "empty-state" }, "No conversational memory jobs recorded yet. Say 'ASTRA, remember that ...' on any terminal.")
        )
      );
    }

    load();
  }

  window.NexusKnowledge = { renderKnowledgeCenter };
  if (window.NEXUS && typeof window.NEXUS.registerView === "function") {
    window.NEXUS.registerView("knowledge-center", renderKnowledgeCenter);
  }
})();
