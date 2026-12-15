/* PROJECT JUNIOR — NEXUS ASTRA-KIDS Challenges, Approvals, Rewards & Star Administration */
(() => {
  "use strict";

  function N() { return window.NEXUS; }
  function el(tag, attrs, ...children) { return N().el(tag, attrs, children); }

  function fileToBase64(file) {
    return new Promise((resolve, reject) => {
      const r = new FileReader();
      r.onload = () => {
        const res = String(r.result || "");
        const idx = res.indexOf(",");
        resolve(idx >= 0 ? res.slice(idx + 1) : res);
      };
      r.onerror = () => reject(new Error("Could not read image."));
      r.readAsDataURL(file);
    });
  }

  function renderJuniorChallenges(main) {
    const root = el("section", { class: "view-wrap" });
    main.appendChild(root);

    let data = null;
    let activeTab = "approvals"; // approvals | catalog | schedule | rewards
    let filterType = "all";
    let filterCat = "All";
    let searchQ = "";
    let editingChallenge = null; // null or challenge object (or {} for new)

    async function load() {
      root.textContent = "";
      root.appendChild(el("div", { class: "glass-card" }, el("p", { class: "mono-muted" }, "Loading ASTRA-KIDS Challenges Administration…")));
      try {
        data = await N().api("/nexus-api/junior/challenges/overview");
        draw();
      } catch (err) {
        root.textContent = "";
        root.appendChild(el("div", { class: "glass-card form-error", role: "alert" }, err?.message || "Unlock NEXUS admin session to manage ASTRA-KIDS Challenges."));
      }
    }

    async function postRefresh(url, body, okMsg) {
      try {
        const res = await N().api(url, { method: "POST", body });
        if (res && res.overview) data = res.overview;
        else data = await N().api("/nexus-api/junior/challenges/overview");
        if (okMsg) N().toast(okMsg);
        draw();
      } catch (err) {
        N().toast(err?.message || "Action failed.", true);
      }
    }

    function drawChallengeEditor(ch) {
      const isNew = !ch || !ch.id;
      const form = el("section", { class: "glass-card", style: "border:1.5px solid #F59E0B" });
      const titleIn = el("input", { class: "field-input", value: ch?.title || "", placeholder: "e.g. Build a Super Ramp with Dad" });
      const actIn = el("input", { class: "field-input", value: ch?.activity || "", placeholder: "Short fun summary shown on card" });
      const instIn = el("textarea", { class: "field-input", rows: "2", placeholder: "Full spoken instructions" }, ch?.instructions || "");
      const catSel = el("select", { class: "field-input" }, ...(data.all_categories || []).map((c) => el("option", { value: c, selected: (ch?.category || "Adventure") === c }, c)));
      const typeSel = el("select", { class: "field-input" }, ...[
        { v: "dad", l: "Dad Challenge (Custom Assigned)" },
        { v: "daily", l: "Daily Challenge" },
        { v: "quick", l: "Quick Challenge (1–5 min)" },
        { v: "epic", l: "Epic Challenge" },
      ].map((t) => el("option", { value: t.v, selected: (ch?.challenge_type || "dad") === t.v }, t.l)));
      const iconSel = el("select", { class: "field-input" }, ...[
        "star", "crown", "racer", "monster_truck", "lego", "space", "dino", "detective", "treasure", "kindness", "athlete", "book", "lambo", "art",
      ].map((ic) => el("option", { value: ic, selected: (ch?.icon || "crown") === ic }, ic)));
      const diffSel = el("select", { class: "field-input" }, ...["easy", "medium", "epic"].map((df) => el("option", { value: df, selected: (ch?.difficulty || "easy") === df }, df)));
      const starsIn = el("input", { class: "field-input", type: "number", min: "1", max: "500", value: String(ch?.stars ?? 20) });
      const durIn = el("input", { class: "field-input", type: "number", min: "1", max: "240", value: String(ch?.duration_min ?? 10) });
      const timerIn = el("input", { class: "field-input", type: "number", min: "0", max: "3600", value: String(ch?.timer_seconds ?? 0) });
      const ageMinIn = el("input", { class: "field-input", type: "number", min: "3", max: "14", value: String(ch?.age_min ?? 4) });
      const ageMaxIn = el("input", { class: "field-input", type: "number", min: "4", max: "16", value: String(ch?.age_max ?? 8) });
      const childIn = el("input", { class: "field-input", value: ch?.assigned_child ?? (isNew ? data.child_name : ""), placeholder: "Child profile (blank = all)" });
      const matsIn = el("input", { class: "field-input", value: (ch?.materials || []).join(", "), placeholder: "Comma-separated safe materials" });
      const stepsIn = el("textarea", { class: "field-input", rows: "2", placeholder: "One step per line" }, (ch?.steps || []).join("\n"));
      const hintsIn = el("textarea", { class: "field-input", rows: "2", placeholder: "One clue/hint per line" }, (ch?.hints || []).join("\n"));

      const supChk = el("input", { type: "checkbox", checked: Boolean(ch?.supervision_required) });
      const dadChk = el("input", { type: "checkbox", checked: ch ? Boolean(ch.with_dad) : true });
      const appChk = el("input", { type: "checkbox", checked: Boolean(ch?.approval_required) });
      const repChk = el("input", { type: "checkbox", checked: ch ? Boolean(ch.repeatable) : true });
      const spkChk = el("input", { type: "checkbox", checked: ch ? Boolean(ch.announce_spoken) : true });
      const pubChk = el("input", { type: "checkbox", checked: ch ? Boolean(ch.published) : true });
      const enChk = el("input", { type: "checkbox", checked: ch ? Boolean(ch.enabled) : true });

      form.appendChild(el("div", { class: "card-head" },
        el("h3", { class: "card-title" }, isNew ? "Create / Assign New Challenge" : `Edit Challenge: ${ch.title}`),
        el("button", { type: "button", class: "btn-ghost btn-sm", onClick: () => { editingChallenge = null; draw(); } }, "Cancel")
      ));

      form.appendChild(el("div", { style: "display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px" },
        el("label", { class: "field-label" }, "Title", titleIn),
        el("label", { class: "field-label" }, "Challenge Type", typeSel),
        el("label", { class: "field-label" }, "Category", catSel),
        el("label", { class: "field-label" }, "Illustrated Badge Icon", iconSel),
        el("label", { class: "field-label" }, "Star Reward", starsIn),
        el("label", { class: "field-label" }, "Duration (min)", durIn),
        el("label", { class: "field-label" }, "Optional Timer (sec)", timerIn),
        el("label", { class: "field-label" }, "Difficulty", diffSel),
        el("label", { class: "field-label" }, "Age Min", ageMinIn),
        el("label", { class: "field-label" }, "Age Max", ageMaxIn),
        el("label", { class: "field-label" }, "Assigned Child Profile", childIn),
        el("label", { class: "field-label" }, "Materials (comma-separated)", matsIn)
      ));

      form.appendChild(el("div", { style: "display:grid;grid-template-columns:1fr;gap:8px;margin-top:10px" },
        el("label", { class: "field-label" }, "Activity Summary", actIn),
        el("label", { class: "field-label" }, "Spoken / Detailed Instructions", instIn),
        el("label", { class: "field-label" }, "Step-by-Step Guide (one per line)", stepsIn),
        el("label", { class: "field-label" }, "ASTRA Hints / Clues (one per line)", hintsIn)
      ));

      form.appendChild(el("div", { style: "display:flex;flex-wrap:wrap;gap:14px;margin:12px 0" },
        el("label", {}, supChk, " Parental Supervision Required"),
        el("label", {}, dadChk, " Together With Dad (Dad's Sidekick)"),
        el("label", {}, appChk, " Require Parent Approval Before Awarding Stars"),
        el("label", {}, repChk, " Repeatable"),
        el("label", {}, spkChk, " Spoken Dad Announcement"),
        el("label", {}, pubChk, " Published"),
        el("label", {}, enChk, " Enabled")
      ));

      form.appendChild(el("div", { style: "display:flex;gap:10px" },
        el("button", {
          type: "button", class: "btn-primary btn-sm",
          onClick: async () => {
            const payload = {
              title: titleIn.value.trim(),
              activity: actIn.value.trim(),
              instructions: instIn.value.trim() || actIn.value.trim(),
              category: catSel.value,
              challenge_type: typeSel.value,
              icon: iconSel.value,
              difficulty: diffSel.value,
              stars: Number(starsIn.value || 15),
              duration_min: Number(durIn.value || 5),
              timer_seconds: Number(timerIn.value || 0),
              age_min: Number(ageMinIn.value || 4),
              age_max: Number(ageMaxIn.value || 8),
              assigned_child: childIn.value.trim(),
              materials: matsIn.value.split(",").map((s) => s.trim()).filter(Boolean),
              steps: stepsIn.value.split("\n").map((s) => s.trim()).filter(Boolean),
              hints: hintsIn.value.split("\n").map((s) => s.trim()).filter(Boolean),
              supervision_required: supChk.checked,
              with_dad: dadChk.checked,
              approval_required: appChk.checked,
              repeatable: repChk.checked,
              announce_spoken: spkChk.checked,
              published: pubChk.checked,
              enabled: enChk.checked,
            };
            editingChallenge = null;
            if (isNew) await postRefresh("/nexus-api/junior/challenges/create", payload, "Challenge created!");
            else await postRefresh(`/nexus-api/junior/challenges/${encodeURIComponent(ch.id)}/update`, payload, "Challenge updated!");
          },
        }, isNew ? "Save & Assign Challenge" : "Save Changes")
      ));
      return form;
    }

    async function drawUniverse(panel) {
      const base = "/nexus-api/junior/universe";
      const {worlds, settings, stats, creations} = await N().api(base + "/overview");
      panel.textContent = "";
      panel.appendChild(el("h3", {}, "Explore worlds"));
      const checks = new Map();
      function toggle(key, text, enabled) {
        const box = el("input", {type:"checkbox"});
        box.checked = enabled;
        checks.set(key, box);
        panel.appendChild(el("label", {style:"display:flex;align-items:center;gap:10px"}, box, text));
      }
      for (const w of worlds) toggle(w.id, w.title + " · " + w.discovered_count + "/" + w.discoveries.length + " discovered", settings.enabled_worlds.includes(w.id));
      toggle("narration_enabled", "Explore narration", settings.narration_enabled);
      toggle("sfx_enabled", "Explore sound effects", settings.sfx_enabled);
      toggle("reduced_motion", "Reduce terrain motion", settings.reduced_motion);
      const save = el("button", {type:"button", class:"btn-primary btn-sm", onClick:async () => {
        save.disabled = true;
        try {
          const body = {enabled_worlds: worlds.filter(w => checks.get(w.id).checked).map(w => w.id)};
          for (const k of ["narration_enabled","sfx_enabled","reduced_motion"]) body[k] = checks.get(k).checked;
          await N().api(base + "/settings", {method:"POST", body});
          N().toast("Explore settings saved.");
        } catch (err) { N().toast(err.message, true); }
        finally { save.disabled = false; }
      }}, "Save Explore settings");
      panel.appendChild(save);
      panel.appendChild(el("h3", {}, stats.total_creations + " designs · " + stats.completed_missions + " missions completed"));
      for (const item of creations) {
        const row = el("div", {style:"display:flex;align-items:center;gap:12px"});
        if (item.nexus_thumb_url) row.appendChild(el("img", {src:item.nexus_thumb_url, alt:"", width:"110", loading:"lazy"}));
        row.appendChild(el("span", {}, item.name));
        row.appendChild(el("button", {type:"button", class:"btn-ghost btn-sm", onClick:async () => {
          if (!window.confirm("Delete this saved design permanently? " + item.name)) return;
          try {
            await N().api(base + "/creations/" + encodeURIComponent(item.id), {method:"DELETE"});
            await drawUniverse(panel);
          } catch (err) { N().toast(err.message, true); }
        }}, "Delete design"));
        panel.appendChild(row);
      }
    }

    function draw() {
      root.textContent = "";
      if (!data) return;
      const sum = data.summary || {};
      const cfg = data.config || {};

      root.appendChild(el("div", { class: "view-header" },
        el("div", {},
          el("h2", { class: "view-title" }, `ASTRA-KIDS Challenges — ${data.child_name}`),
          el("p", { class: "view-sub" }, "Manage daily quests, Dad challenges, parental approvals, achievements, cosmetics, real-world rewards & star accounting")
        ),
        el("div", { class: "view-header-actions" },
          el("button", { type: "button", class: "btn-primary btn-sm", onClick: () => { activeTab = "catalog"; editingChallenge = { challenge_type: "dad", with_dad: true, announce_spoken: true, stars: 25 }; draw(); } }, "+ Assign Dad Challenge"),
          el("button", { type: "button", class: "btn-ghost btn-sm", onClick: () => N().navigate("junior-hub") }, "← ASTRA-KIDS Hub"),
          el("button", { type: "button", class: "btn-ghost btn-sm", onClick: load }, "Refresh")
        )
      ));

      // KPI Strip
      root.appendChild(el("div", { class: "kpi-grid", style: "display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:10px;margin-bottom:12px" },
        ...[
          { l: "Star Balance", v: `⭐ ${data.star_balance}`, sub: data.child_name },
          { l: "Catalog", v: `${sum.enabled_challenges}/${sum.total_challenges}`, sub: "Enabled challenges" },
          { l: "Dad Challenges", v: String(sum.dad_challenges || 0), sub: "Active custom quests" },
          { l: "Pending Approvals", v: String(sum.pending_approvals_count || 0), sub: "Awaiting Dad review" },
          { l: "Reward Requests", v: String(sum.pending_fulfillments_count || 0), sub: "Real-world to fulfill" },
          { l: "Completed", v: String(sum.completed_count || 0), sub: "Total finished" },
        ].map((k) => el("div", { class: "glass-card", style: "padding:12px 14px" },
          el("div", { class: "mono-muted", style: "font-size:11px;text-transform:uppercase" }, k.l),
          el("div", { style: "font-size:24px;font-weight:800;margin:2px 0" }, k.v),
          el("div", { class: "mono-muted", style: "font-size:11px" }, k.sub)
        ))
      ));

      // Sub-navigation Tabs
      root.appendChild(el("div", { style: "display:flex;flex-wrap:wrap;gap:8px;margin-bottom:12px" }, ...[
        { k: "approvals", l: `Approvals & Activity (${(sum.pending_approvals_count || 0) + (sum.pending_fulfillments_count || 0)})` },
        { k: "catalog",   l: `Challenges & Dad Quests (${sum.total_challenges || 0})` },
        { k: "schedule",  l: "Daily Schedule & Categories" },
        { k: "universe", l: "Kids Universe" },
        { k: "rewards",   l: "Achievements, Rewards & Stars" },
      ].map((t) => el("button", {
        type: "button",
        class: activeTab === t.k ? "btn-primary btn-sm" : "btn-ghost btn-sm",
        onClick: () => { activeTab = t.k; draw(); },
      }, t.l))));

      if (editingChallenge) root.appendChild(drawChallengeEditor(editingChallenge));

      if (activeTab === "universe") {
        const panel = el("div", {class:"card", style:"padding:18px;display:grid;gap:14px"}, "Loading worlds…");
        root.appendChild(panel);
        drawUniverse(panel).catch(err => { panel.textContent = err.message || "Universe unavailable."; });
      } else if (activeTab === "approvals") {
        // Pending Parent Approvals
        const pend = data.pending_approvals || [];
        root.appendChild(el("section", { class: "glass-card" },
          el("div", { class: "card-head" }, el("h3", { class: "card-title" }, `Pending Challenge Approvals (${pend.length})`)),
          pend.length ? el("div", { class: "feed-list" }, ...pend.map((s) => el("div", { class: "feed-item" },
            el("div", { class: "feed-item-main" },
              el("div", { class: "feed-item-title" }, s.challenge?.title || s.challenge_id, " ", N().statusPill(`⭐ +${s.challenge?.stars || 0}`, "warn")),
              el("div", { class: "feed-item-meta" }, `Submitted ${s.completed_at || s.updated_at} · ${s.challenge?.activity || ""}`)
            ),
            el("div", { class: "cc-att-actions" },
              el("button", { type: "button", class: "btn-primary btn-sm", onClick: () => postRefresh(`/nexus-api/junior/challenges/submissions/${encodeURIComponent(s.id)}/review`, { approve: true }, "Approved & stars awarded!") }, "Approve"),
              el("button", { type: "button", class: "btn-ghost btn-sm", onClick: () => postRefresh(`/nexus-api/junior/challenges/submissions/${encodeURIComponent(s.id)}/review`, { approve: false }, "Submission returned.") }, "Reject")
            )
          ))) : el("p", { class: "mono-muted" }, "No challenges waiting for approval.")
        ));

        // Pending Real-World Reward Fulfillments
        const fulf = data.pending_fulfillments || [];
        root.appendChild(el("section", { class: "glass-card" },
          el("div", { class: "card-head" }, el("h3", { class: "card-title" }, `Real-World Rewards To Fulfill (${fulf.length})`)),
          fulf.length ? el("div", { class: "feed-list" }, ...fulf.map((r) => el("div", { class: "feed-item" },
            el("div", { class: "feed-item-main" },
              el("div", { class: "feed-item-title" }, `🎁 ${r.reward_title}`, " ", N().statusPill(`${r.cost_stars} ★`, "ok")),
              el("div", { class: "feed-item-meta" }, `Requested ${r.redeemed_at}`)
            ),
            el("div", { class: "cc-att-actions" },
              el("button", { type: "button", class: "btn-primary btn-sm", onClick: () => postRefresh(`/nexus-api/junior/challenges/redemptions/${encodeURIComponent(r.id)}/fulfill`, {}, "Marked fulfilled!") }, "Mark Fulfilled")
            )
          ))) : el("p", { class: "mono-muted" }, "No unfulfilled real-world reward requests.")
        ));

        // Active & Completed Summary
        const activeList = data.active_sessions || [];
        const compList = data.completed_sessions || [];
        root.appendChild(el("section", { class: "glass-card" },
          el("div", { class: "card-head" }, el("h3", { class: "card-title" }, `Active (${activeList.length}) & Recent Completed (${compList.length})`)),
          el("div", { class: "feed-list" },
            ...activeList.map((s) => el("div", { class: "feed-item" },
              el("div", { class: "feed-item-main" },
                el("div", { class: "feed-item-title" }, s.challenge?.title || s.challenge_id, " ", N().statusPill(s.status.toUpperCase(), "warn")),
                el("div", { class: "feed-item-meta" }, `Started ${s.started_at}`)
              )
            )),
            ...compList.slice(0, 15).map((s) => el("div", { class: "feed-item" },
              el("div", { class: "feed-item-main" },
                el("div", { class: "feed-item-title" }, s.challenge?.title || s.challenge_id, " ", N().statusPill(`+${s.stars_awarded} ★`, "ok")),
                el("div", { class: "feed-item-meta" }, `Completed ${s.completed_at} · ${s.challenge?.category || ""}`)
              )
            ))
          )
        ));
      } else if (activeTab === "catalog") {
        const searchIn = el("input", { class: "field-input", style: "max-width:260px", placeholder: "Search challenges…", value: searchQ, onInput: (e) => { searchQ = e.target.value; draw(); } });
        const typeFilterSel = el("select", { class: "field-input", style: "max-width:170px", onChange: (e) => { filterType = e.target.value; draw(); } },
          ...["all", "dad", "daily", "quick", "epic"].map((t) => el("option", { value: t, selected: filterType === t }, `Type: ${t}`))
        );
        const catFilterSel = el("select", { class: "field-input", style: "max-width:190px", onChange: (e) => { filterCat = e.target.value; draw(); } },
          ...["All", ...(data.all_categories || [])].map((c) => el("option", { value: c, selected: filterCat === c }, `Category: ${c}`))
        );

        const filtered = (data.challenges || []).filter((c) => {
          if (filterType !== "all" && c.challenge_type !== filterType) return false;
          if (filterCat !== "All" && c.category !== filterCat) return false;
          if (searchQ.trim()) {
            const q = searchQ.trim().toLowerCase();
            if (!c.title.toLowerCase().includes(q) && !c.activity.toLowerCase().includes(q)) return false;
          }
          return true;
        });

        root.appendChild(el("section", { class: "glass-card" },
          el("div", { class: "card-head" },
            el("h3", { class: "card-title" }, `Challenge Catalog (${filtered.length} shown)`),
            el("div", { style: "display:flex;gap:8px;flex-wrap:wrap" }, searchIn, typeFilterSel, catFilterSel)
          ),
          el("div", { class: "feed-list" }, ...filtered.slice(0, 60).map((c) => {
            const artInput = el("input", { type: "file", accept: "image/png,image/jpeg,image/webp", style: "display:none", onChange: async (e) => {
              const f = e.target.files?.[0];
              if (!f) return;
              const b64 = await fileToBase64(f);
              const ext = f.name.toLowerCase().endsWith(".jpg") || f.name.toLowerCase().endsWith(".jpeg") ? ".jpg" : ".png";
              await postRefresh(`/nexus-api/junior/challenges/${encodeURIComponent(c.id)}/artwork`, { image_base64: b64, ext }, "Custom artwork uploaded!");
            } });
            return el("div", { class: "feed-item" },
              el("div", { class: "feed-item-main" },
                el("div", { class: "feed-item-title" },
                  c.title, " ",
                  N().statusPill(c.challenge_type.toUpperCase(), c.challenge_type === "dad" ? "warn" : "muted"), " ",
                  N().statusPill(`⭐ ${c.stars}`, "ok"), " ",
                  !c.enabled ? N().statusPill("DISABLED", "err") : "",
                  !c.published ? N().statusPill("DRAFT", "muted") : "",
                  c.approval_required ? N().statusPill("APPROVAL", "warn") : "",
                  c.supervision_required ? N().statusPill("SUPERVISED", "warn") : ""
                ),
                el("div", { class: "feed-item-meta" }, `${c.category} · ${c.duration_min}m · Ages ${c.age_min}-${c.age_max} · ${c.activity}`)
              ),
              el("div", { class: "cc-att-actions" },
                artInput,
                el("button", { type: "button", class: "btn-ghost btn-sm", onClick: () => { editingChallenge = c; draw(); } }, "Edit"),
                el("button", { type: "button", class: "btn-ghost btn-sm", onClick: () => artInput.click() }, "Artwork"),
                el("button", { type: "button", class: "btn-ghost btn-sm", onClick: () => postRefresh(`/nexus-api/junior/challenges/${encodeURIComponent(c.id)}/duplicate`, {}, "Challenge duplicated!") }, "Duplicate"),
                el("button", { type: "button", class: "btn-ghost btn-sm", onClick: () => postRefresh(`/nexus-api/junior/challenges/${encodeURIComponent(c.id)}/update`, { enabled: !c.enabled }, c.enabled ? "Disabled." : "Enabled.") }, c.enabled ? "Disable" : "Enable"),
                el("button", { type: "button", class: "btn-ghost btn-sm", onClick: () => postRefresh(`/nexus-api/junior/challenges/${encodeURIComponent(c.id)}/delete`, {}, "Deleted.") }, "Delete")
              )
            );
          }))
        ));
      } else if (activeTab === "schedule") {
        const modeSel = el("select", { class: "field-input" },
          el("option", { value: "auto", selected: cfg.daily_schedule_mode !== "pinned" }, "Auto-Rotate Daily Challenge"),
          el("option", { value: "pinned", selected: cfg.daily_schedule_mode === "pinned" }, "Pin Specific Featured Daily Challenge")
        );
        const pinSel = el("select", { class: "field-input" },
          el("option", { value: "" }, "— Select challenge —"),
          ...(data.challenges || []).filter((c) => c.enabled).map((c) => el("option", { value: c.id, selected: cfg.pinned_daily_id === c.id }, `${c.title} (${c.category})`))
        );
        const astraChk = el("input", { type: "checkbox", checked: Boolean(cfg.allow_astra_generated) });
        const defAppChk = el("input", { type: "checkbox", checked: Boolean(cfg.default_approval_required) });
        const dadSpkChk = el("input", { type: "checkbox", checked: Boolean(cfg.speak_dad_announcements) });
        const redMotChk = el("input", { type: "checkbox", checked: Boolean(cfg.reduced_motion) });
        const disabledSet = new Set(cfg.disabled_categories || []);
        const catChecks = (data.all_categories || []).map((cat) => {
          const cb = el("input", { type: "checkbox", checked: !disabledSet.has(cat) });
          return { cat, cb };
        });

        root.appendChild(el("section", { class: "glass-card" },
          el("div", { class: "card-head" }, el("h3", { class: "card-title" }, "Daily Challenge Schedule & Parental Controls")),
          el("div", { style: "display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px" },
            el("label", { class: "field-label" }, "Daily Schedule Mode", modeSel),
            el("label", { class: "field-label" }, "Pinned Daily Challenge", pinSel)
          ),
          el("div", { style: "display:flex;flex-direction:column;gap:8px;margin:14px 0" },
            el("label", {}, astraChk, " Allow ASTRA-generated challenge suggestions (controlled safe templates only)"),
            el("label", {}, defAppChk, " Require parental approval for ALL challenge completions"),
            el("label", {}, dadSpkChk, " Speak Dad Challenge announcements when Jensen opens Challenges"),
            el("label", {}, redMotChk, " Reduced-motion celebratory animations (accessibility)")
          ),
          el("h4", { style: "margin:12px 0 8px" }, "Enabled Challenge Categories"),
          el("div", { style: "display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:8px;margin-bottom:14px" },
            ...catChecks.map(({ cat, cb }) => el("label", {}, cb, ` ${cat}`))
          ),
          el("button", {
            type: "button", class: "btn-primary btn-sm",
            onClick: () => postRefresh("/nexus-api/junior/challenges/config", {
              daily_schedule_mode: modeSel.value,
              pinned_daily_id: pinSel.value,
              allow_astra_generated: astraChk.checked,
              default_approval_required: defAppChk.checked,
              speak_dad_announcements: dadSpkChk.checked,
              reduced_motion: redMotChk.checked,
              disabled_categories: catChecks.filter((x) => !x.cb.checked).map((x) => x.cat),
            }, "Schedule & parental settings saved!"),
          }, "Save Schedule & Controls")
        ));
      } else {
        // Star Adjustment + History
        const deltaIn = el("input", { class: "field-input", type: "number", value: "10", style: "max-width:110px" });
        const reasonIn = el("input", { class: "field-input", placeholder: "Reason (e.g. Helped wash the car!)", style: "flex:1" });
        root.appendChild(el("section", { class: "glass-card" },
          el("div", { class: "card-head" }, el("h3", { class: "card-title" }, `Star Balance & Ledger (Current: ⭐ ${data.star_balance})`)),
          el("div", { style: "display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px" },
            deltaIn, reasonIn,
            el("button", { type: "button", class: "btn-primary btn-sm", onClick: () => postRefresh("/nexus-api/junior/challenges/stars/adjust", { delta: Number(deltaIn.value || 0), reason: reasonIn.value.trim() || "Parent adjustment" }, "Star balance updated!") }, "Apply Star Adjustment")
          ),
          el("div", { class: "feed-list" }, ...(data.star_history || []).slice(0, 12).map((h) => el("div", { class: "feed-item" },
            el("div", { class: "feed-item-main" },
              el("div", { class: "feed-item-title" }, h.reason, " ", N().statusPill(h.delta >= 0 ? `+${h.delta} ★` : `${h.delta} ★`, h.delta >= 0 ? "ok" : "warn")),
              el("div", { class: "feed-item-meta" }, `Balance: ${h.balance_after} ★ · By ${h.actor} · ${h.created_at}`)
            )
          )))
        ));

        // Add Real-World / Cosmetic Reward
        const rTitle = el("input", { class: "field-input", placeholder: "Reward title (e.g. LEGO Store Trip)" });
        const rDesc = el("input", { class: "field-input", placeholder: "Short description" });
        const rType = el("select", { class: "field-input" },
          el("option", { value: "real_world" }, "Real-World Reward (Dad Fulfilled)"),
          el("option", { value: "cosmetic" }, "Cosmetic Reward")
        );
        const rSlot = el("select", { class: "field-input" }, ...["real_world", "orb", "backdrop", "rocket", "vehicle", "accessory"].map((s) => el("option", { value: s }, s)));
        const rCost = el("input", { class: "field-input", type: "number", min: "1", value: "40" });
        root.appendChild(el("section", { class: "glass-card" },
          el("div", { class: "card-head" }, el("h3", { class: "card-title" }, `Rewards Catalog (${(data.rewards || []).length})`)),
          el("div", { style: "display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:8px;margin-bottom:10px" }, rTitle, rDesc, rType, rSlot, rCost),
          el("button", { type: "button", class: "btn-primary btn-sm", style: "margin-bottom:12px", onClick: () => postRefresh("/nexus-api/junior/challenges/rewards/save", { title: rTitle.value.trim(), description: rDesc.value.trim(), reward_type: rType.value, slot: rSlot.value, cost_stars: Number(rCost.value || 30), enabled: true }, "Reward saved!") }, "+ Add Reward"),
          el("div", { class: "feed-list" }, ...(data.rewards || []).map((r) => el("div", { class: "feed-item" },
            el("div", { class: "feed-item-main" },
              el("div", { class: "feed-item-title" }, r.title, " ", N().statusPill(`⭐ ${r.cost_stars}`, "warn"), " ", N().statusPill(r.reward_type, "muted")),
              el("div", { class: "feed-item-meta" }, `${r.slot} · ${r.description}`)
            ),
            el("div", { class: "cc-att-actions" },
              el("button", { type: "button", class: "btn-ghost btn-sm", onClick: () => postRefresh("/nexus-api/junior/challenges/rewards/save", { ...r, enabled: !r.enabled }, r.enabled ? "Reward disabled." : "Reward enabled.") }, r.enabled ? "Disable" : "Enable"),
              el("button", { type: "button", class: "btn-ghost btn-sm", onClick: () => postRefresh(`/nexus-api/junior/challenges/rewards/${encodeURIComponent(r.id)}/delete`, {}, "Reward deleted.") }, "Delete")
            )
          )))
        ));

        // Achievements Management
        root.appendChild(el("section", { class: "glass-card" },
          el("div", { class: "card-head" }, el("h3", { class: "card-title" }, `Achievements (${(data.achievements || []).length})`)),
          el("div", { class: "feed-list" }, ...(data.achievements || []).map((a) => el("div", { class: "feed-item" },
            el("div", { class: "feed-item-main" },
              el("div", { class: "feed-item-title" }, `🏅 ${a.title}`, " ", N().statusPill(`${a.progress}/${a.target}`, a.unlocked ? "ok" : "muted")),
              el("div", { class: "feed-item-meta" }, `${a.description} · Bonus +${a.bonus_stars} ★`)
            ),
            el("div", { class: "cc-att-actions" },
              el("button", { type: "button", class: "btn-ghost btn-sm", onClick: () => postRefresh("/nexus-api/junior/challenges/achievements/save", { ...a, enabled: !a.enabled }, "Achievement updated.") }, a.enabled ? "Disable" : "Enable")
            )
          )))
        ));
      }
    }

    load();
  }

  if (window.NEXUS && window.NEXUS.registerView) {
    window.NEXUS.registerView("junior-challenges", renderJuniorChallenges, { group: "ASTRA MANAGEMENT", title: "KIDS Challenges" });
  }
})();
