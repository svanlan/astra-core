/* PROJECT JUNIOR — NEXUS ASTRA-KIDS Management, Parental Controls & Bedtime Story Library */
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
      r.onerror = () => reject(new Error("Could not read file."));
      r.readAsDataURL(file);
    });
  }

  function fmtDur(sec) {
    const s = Math.max(0, Math.round(Number(sec || 0)));
    const m = Math.floor(s / 60);
    const r = s % 60;
    return `${m}:${String(r).padStart(2, "0")}`;
  }

  function renderJuniorHub(main) {
    const root = el("section", { class: "view-wrap" });
    main.appendChild(root);

    async function load() {
      root.textContent = "";
      root.appendChild(el("div", { class: "glass-card" }, el("p", { class: "mono-muted" }, "Loading ASTRA-KIDS & Bedtime Story Library…")));
      try {
        const d = await N().api("/nexus-api/junior/overview");
        draw(d);
      } catch (err) {
        root.textContent = "";
        root.appendChild(el("div", { class: "glass-card form-error", role: "alert" }, err?.message || "Unlock NEXUS admin session to manage ASTRA-KIDS."));
      }
    }

    function draw(d) {
      root.textContent = "";
      const terminals = d.terminals || [];
      const p = d.profile || {};
      const stories = d.stories || [];
      const allApps = d.all_apps || [];

      root.appendChild(
        el("div", { class: "view-header" },
          el("div", {},
            el("h2", { class: "view-title" }, "ASTRA-KIDS (PROJECT JUNIOR)"),
            el("p", { class: "view-sub" }, "Remote Kids Mode switching, JUNIOR parental controls, and local Bedtime Story Library")
          ),
          el("div", { class: "view-header-actions" },
            el("button", { type: "button", class: "btn-primary btn-sm", onClick: load }, "Refresh")
          )
        )
      );

      // 1. Live Terminal Operating Mode Control
      const fleetCard = el("section", { class: "glass-card" },
        el("div", { class: "card-head" },
          el("div", {},
            el("h3", { class: "card-title" }, "Terminal Operating Modes"),
            el("span", { class: "card-subtitle" }, "Switch any registered tablet between Standard ASTRA and ASTRA-KIDS immediately (no restart required)")
          )
        ),
        terminals.length
          ? el("div", { class: "feed-list" }, ...terminals.map((t) => {
              const isKids = t.mode === "kids";
              return el("div", { class: "feed-item" },
                el("div", { class: "feed-item-main" },
                  el("div", { class: "feed-item-title" },
                    t.name, " ",
                    N().statusPill(isKids ? "ASTRA-KIDS" : "Standard ASTRA", isKids ? "warn" : "ok"), " ",
                    N().statusPill(t.online ? "Online" : "Offline", t.online ? "ok" : "muted")
                  ),
                  el("div", { class: "feed-item-meta" }, `ID: ${t.id} · Last seen: ${t.seen || "—"}`)
                ),
                el("div", { class: "cc-att-actions" },
                  el("button", {
                    type: "button",
                    class: isKids ? "btn-ghost btn-sm" : "btn-primary btn-sm",
                    onClick: async () => {
                      const next = isKids ? "standard" : "kids";
                      try {
                        await N().api("/nexus-api/junior/mode", { method: "POST", body: { terminal_id: t.id, mode: next } });
                        N().toast(`${t.name} switched to ${next === "kids" ? "ASTRA-KIDS" : "Standard ASTRA"}.`);
                        load();
                      } catch (ex) { N().toast(ex?.message || "Mode switch failed.", true); }
                    },
                  }, isKids ? "Switch to Standard ASTRA" : "Activate ASTRA-KIDS")
                )
              );
            }))
          : el("p", { class: "mono-muted" }, "No terminals registered yet.")
      );
      root.appendChild(fleetCard);

      // 2. JUNIOR Profile & Parental Controls
      const childNameIn = el("input", { class: "apex-input", value: p.child_name || "Jensen" });
      const greetingIn = el("input", { class: "apex-input", value: p.greeting_subtitle || "What do you want to do tonight?" });
      const talkLabelIn = el("input", { class: "apex-input", value: p.talk_label || "Talk to Dad" });
      const talkTargetIn = el("input", { class: "apex-input", value: p.talk_target || "ATLAS" });
      const pinIn = el("input", { class: "apex-input", type: "password", placeholder: "Leave blank to keep PIN (4-8 digits)" });
      const bedStartIn = el("input", { class: "apex-input", value: p.bedtime_start || "20:30" });
      const bedEndIn = el("input", { class: "apex-input", value: p.bedtime_end || "07:00" });
      const nightBrightIn = el("input", { class: "apex-input", type: "number", min: 5, max: 100, value: String(p.night_brightness ?? 20) });
      const screenTimeIn = el("input", { class: "apex-input", type: "number", min: 0, max: 720, value: String(p.screen_time_limit_min ?? 0) });
      const plexLibsIn = el("input", { class: "apex-input", value: (p.approved_plex_libraries || []).join(", "), placeholder: "Kids Movies, Family Shows" });
      const musicIn = el("input", { class: "apex-input", value: (p.approved_music || []).join(", "), placeholder: "Approved music / playlists" });
      const devicesIn = el("input", { class: "apex-input", value: (p.permitted_devices || []).join(", "), placeholder: "light.jensen_bedroom, light.night_light" });
      const intercomIn = el("input", { class: "apex-input", value: (p.intercom_targets || []).join(", "), placeholder: "ATLAS, SOVEREIGN" });
      const entLockChk = el("input", { type: "checkbox" }); entLockChk.checked = Boolean(p.entertainment_locked);
      const privMemChk = el("input", { type: "checkbox" }); privMemChk.checked = p.memory_private !== false;

      const enabledSet = new Set(p.enabled_apps || allApps);
      const appChecks = allApps.map((appKey) => {
        const cb = el("input", { type: "checkbox" });
        cb.checked = enabledSet.has(appKey);
        return { key: appKey, cb, node: el("label", { style: "display:inline-flex;align-items:center;gap:6px;margin-right:12px" }, cb, appKey.toUpperCase()) };
      });

      const saveProfileBtn = el("button", {
        type: "button",
        class: "btn-primary btn-sm",
        onClick: async () => {
          const splitCsv = (s) => String(s || "").split(",").map((x) => x.trim()).filter(Boolean);
          const payload = {
            child_name: childNameIn.value.trim() || "Jensen",
            greeting_subtitle: greetingIn.value.trim() || "What do you want to do tonight?",
            talk_label: talkLabelIn.value.trim() || "Talk to Dad",
            talk_target: talkTargetIn.value.trim() || "ATLAS",
            bedtime_start: bedStartIn.value.trim() || "20:30",
            bedtime_end: bedEndIn.value.trim() || "07:00",
            night_brightness: Number(nightBrightIn.value || 20),
            screen_time_limit_min: Number(screenTimeIn.value || 0),
            approved_plex_libraries: splitCsv(plexLibsIn.value),
            approved_music: splitCsv(musicIn.value),
            permitted_devices: splitCsv(devicesIn.value),
            intercom_targets: splitCsv(intercomIn.value),
            entertainment_locked: entLockChk.checked,
            memory_private: privMemChk.checked,
            enabled_apps: appChecks.filter((a) => a.cb.checked).map((a) => a.key),
          };
          if (pinIn.value.trim()) payload.parent_pin = pinIn.value.trim();
          try {
            await N().api("/nexus-api/junior/profile", { method: "POST", body: payload });
            N().toast("JUNIOR profile & parental controls saved and pushed to active Kids terminals.");
            load();
          } catch (ex) { N().toast(ex?.message || "Could not save JUNIOR profile.", true); }
        },
      }, "Save Parental Controls");

      root.appendChild(
        el("section", { class: "glass-card" },
          el("div", { class: "card-head" },
            el("div", {}, el("h3", { class: "card-title" }, "JUNIOR Profile & Parental Controls"), el("span", { class: "card-subtitle" }, "Enforced server-side on ASTRA-CORE")),
            saveProfileBtn
          ),
          el("div", { class: "form-grid", style: "display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px" },
            el("label", {}, "Child's Name", childNameIn),
            el("label", {}, "Greeting Subtitle", greetingIn),
            el("label", {}, "Parent Intercom Button Label", talkLabelIn),
            el("label", {}, "Intercom Destination Terminal", talkTargetIn),
            el("label", {}, "Bedtime Start (HH:MM)", bedStartIn),
            el("label", {}, "Bedtime End (HH:MM)", bedEndIn),
            el("label", {}, "Nighttime Brightness (%)", nightBrightIn),
            el("label", {}, "Daily Screen-Time Limit (min, 0=off)", screenTimeIn),
            el("label", {}, "Approved Plex Libraries / Tags / Genres (comma-separated)", plexLibsIn),
            el("label", {}, "Approved Music / Audio (comma-separated)", musicIn),
            el("label", {}, "Permitted Smart-Home Entity IDs", devicesIn),
            el("label", {}, "Allowed Intercom Destinations", intercomIn),
            el("label", {}, "Parent Settings PIN", pinIn)
          ),
          el("div", { style: "margin-top:10px;display:flex;gap:18px;flex-wrap:wrap" },
            el("label", { style: "display:inline-flex;align-items:center;gap:6px" }, entLockChk, "Remote Entertainment Lock (keeps Talk to Dad & Bedtime active)"),
            el("label", { style: "display:inline-flex;align-items:center;gap:6px" }, privMemChk, "Private Child Memory Isolation")
          ),
          el("div", { style: "margin-top:10px" },
            el("div", { class: "mono-muted", style: "margin-bottom:6px" }, "Enabled ASTRA-KIDS Applications:"),
            ...appChecks.map((a) => a.node)
          )
        )
      );

      // 3. Bedtime Story Library (Upload + Manage + Preview + Reorder + Delete)
      const stTitleIn = el("input", { class: "apex-input", placeholder: "e.g. Jensen's First Lamborghini" });
      const stDescIn = el("input", { class: "apex-input", placeholder: "Short story description" });
      const stAudioIn = el("input", { class: "apex-input", type: "file", accept: ".mp3,.wav,.m4a,audio/*" });
      const stCoverIn = el("input", { class: "apex-input", type: "file", accept: ".jpg,.jpeg,.png,.webp,image/*" });
      const stPubChk = el("input", { type: "checkbox" }); stPubChk.checked = true;
      const uploadStatus = el("span", { class: "mono-muted" }, "");

      const uploadBtn = el("button", {
        type: "button",
        class: "btn-primary btn-sm",
        onClick: async () => {
          const audioFile = stAudioIn.files && stAudioIn.files[0];
          if (!stTitleIn.value.trim() || !audioFile) {
            N().toast("Enter a story title and choose an MP3, WAV, or M4A recording.", true);
            return;
          }
          uploadBtn.disabled = true;
          uploadStatus.textContent = "Uploading recording…";
          try {
            const payload = {
              title: stTitleIn.value.trim(),
              description: stDescIn.value.trim(),
              published: stPubChk.checked,
              assigned_terminals: [],
              audio_filename: audioFile.name,
              audio_base64: await fileToBase64(audioFile),
            };
            const coverFile = stCoverIn.files && stCoverIn.files[0];
            if (coverFile) {
              payload.cover_filename = coverFile.name;
              payload.cover_base64 = await fileToBase64(coverFile);
            }
            await N().api("/nexus-api/junior/stories", { method: "POST", body: payload });
            N().toast(`Uploaded story "${payload.title}".`);
            load();
          } catch (ex) {
            uploadStatus.textContent = ex?.message || "Upload failed.";
            N().toast(ex?.message || "Story upload failed.", true);
          } finally {
            uploadBtn.disabled = false;
          }
        },
      }, "Upload Bedtime Story");

      const moveStory = async (idx, dir) => {
        const ids = stories.map((s) => s.id);
        const target = idx + dir;
        if (target < 0 || target >= ids.length) return;
        const tmp = ids[idx]; ids[idx] = ids[target]; ids[target] = tmp;
        await N().api("/nexus-api/junior/stories/reorder", { method: "POST", body: { ids } });
        load();
      };

      root.appendChild(
        el("section", { class: "glass-card" },
          el("div", { class: "card-head" },
            el("div", {}, el("h3", { class: "card-title" }, `Bedtime Story Library (${stories.length})`), el("span", { class: "card-subtitle" }, "Upload MP3, WAV, or M4A recordings with optional cover art — played directly on ASTRA-KIDS"))
          ),
          el("div", { style: "display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:10px;margin-bottom:10px" },
            el("label", {}, "Story Title", stTitleIn),
            el("label", {}, "Description", stDescIn),
            el("label", {}, "Audio Recording (MP3 / WAV / M4A)", stAudioIn),
            el("label", {}, "Optional Cover Art (JPG / PNG / WEBP)", stCoverIn)
          ),
          el("div", { style: "display:flex;align-items:center;gap:14px;margin-bottom:16px" },
            el("label", { style: "display:inline-flex;align-items:center;gap:6px" }, stPubChk, "Published immediately"),
            uploadBtn,
            uploadStatus
          ),
          stories.length
            ? el("div", { class: "feed-list" }, ...stories.map((s, idx) =>
                el("div", { class: "feed-item", style: "align-items:center;gap:12px" },
                  s.nexus_cover_url
                    ? el("img", { src: s.nexus_cover_url, alt: s.title, style: "width:54px;height:54px;object-fit:cover;border-radius:10px" })
                    : el("div", { style: "width:54px;height:54px;border-radius:10px;background:rgba(128,222,244,0.14);display:grid;place-items:center;font-weight:700" }, "📖"),
                  el("div", { class: "feed-item-main" },
                    el("div", { class: "feed-item-title" }, s.title, " ", N().statusPill(s.published ? "Published" : "Draft", s.published ? "ok" : "muted")),
                    el("div", { class: "feed-item-meta" }, `${fmtDur(s.duration_sec)} · ${s.description || "No description"}`),
                    el("audio", { controls: "true", preload: "none", src: s.nexus_audio_url, style: "height:32px;margin-top:6px;max-width:300px" })
                  ),
                  el("div", { class: "cc-att-actions" },
                    el("button", { type: "button", class: "btn-ghost btn-xs", disabled: idx === 0, onClick: () => moveStory(idx, -1) }, "↑"),
                    el("button", { type: "button", class: "btn-ghost btn-xs", disabled: idx === stories.length - 1, onClick: () => moveStory(idx, 1) }, "↓"),
                    el("button", {
                      type: "button", class: "btn-ghost btn-xs",
                      onClick: async () => {
                        await N().api(`/nexus-api/junior/stories/${encodeURIComponent(s.id)}`, { method: "POST", body: { published: !s.published } });
                        load();
                      },
                    }, s.published ? "Unpublish" : "Publish"),
                    el("button", {
                      type: "button", class: "btn-ghost btn-xs",
                      onClick: async () => {
                        await N().api(`/nexus-api/junior/stories/${encodeURIComponent(s.id)}`, { method: "DELETE" });
                        N().toast(`Deleted "${s.title}".`);
                        load();
                      },
                    }, "Delete")
                  )
                )
              ))
            : el("p", { class: "mono-muted" }, "No bedtime stories uploaded yet. Record an MP3, WAV, or M4A above to build Jensen's library.")
        )
      );

      // 4. Approved Plex Movies & Shows Picker (Watch Screen)
      const approvedPlex = Array.isArray(d.approved_plex) ? d.approved_plex : [];
      const plexQueryIn = el("input", { class: "apex-input", placeholder: "Search Plex movies & TV shows (e.g. Cars, Toy Story, Bluey)..." });
      const plexResultsBox = el("div", { style: "display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:10px;margin-top:12px" });
      const plexStatus = el("span", { class: "mono-muted" }, "");

      async function runPlexSearch(queryStr) {
        plexStatus.textContent = "Searching Plex library…";
        plexResultsBox.innerHTML = "";
        try {
          const res = await N().api(`/nexus-api/junior/plex-search?q=${encodeURIComponent(queryStr || "")}`);
          const items = Array.isArray(res.items) ? res.items : [];
          plexStatus.textContent = items.length ? `Showing ${items.length} Plex titles` : (res.status === "connected" ? "No matching Plex titles found." : `Plex status: ${res.status}`);
          items.forEach((it) => {
            const btn = el("button", {
              type: "button",
              class: it.approved ? "btn-ghost btn-xs" : "btn-primary btn-xs",
              onClick: async () => {
                btn.disabled = true;
                try {
                  await N().api("/nexus-api/junior/approved-plex", {
                    method: "POST",
                    body: { action: it.approved ? "remove" : "add", item: it },
                  });
                  N().toast(it.approved ? `Removed "${it.title}" from ASTRA-KIDS.` : `Approved "${it.title}" for ASTRA-KIDS Watch!`);
                  load();
                } catch (ex) {
                  N().toast(ex?.message || "Could not update approved Plex title.", true);
                  btn.disabled = false;
                }
              },
            }, it.approved ? "✓ Approved (Remove)" : "+ Approve");
            plexResultsBox.appendChild(
              el("div", { class: "feed-item", style: "flex-direction:column;align-items:stretch;gap:8px;padding:10px" },
                el("div", { style: "display:flex;gap:10px;align-items:center" },
                  it.nexus_poster_url
                    ? el("img", { src: it.nexus_poster_url, alt: it.title, style: "width:44px;height:64px;object-fit:cover;border-radius:8px;flex-shrink:0" })
                    : el("div", { style: "width:44px;height:64px;border-radius:8px;background:rgba(59,130,246,0.18);display:grid;place-items:center;font-size:20px;flex-shrink:0" }, "🎬"),
                  el("div", { style: "min-width:0;flex:1" },
                    el("div", { class: "feed-item-title", style: "font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis" }, it.title),
                    el("div", { class: "feed-item-meta" }, `${(it.kind || "movie").toUpperCase()}${it.year ? " · " + it.year : ""}`)
                  )
                ),
                btn
              )
            );
          });
        } catch (ex) {
          plexStatus.textContent = ex?.message || "Could not query Plex.";
        }
      }

      plexQueryIn.addEventListener("keydown", (ev) => {
        if (ev.key === "Enter") { ev.preventDefault(); runPlexSearch(plexQueryIn.value.trim()); }
      });

      root.appendChild(
        el("section", { class: "glass-card" },
          el("div", { class: "card-head" },
            el("div", {},
              el("h3", { class: "card-title" }, `Approved Plex Movies & Shows (${approvedPlex.length})`),
              el("span", { class: "card-subtitle" }, "Pick specific movies and TV shows from Plex for Jensen's ASTRA-KIDS Watch screen")
            )
          ),
          approvedPlex.length
            ? el("div", { style: "display:flex;gap:10px;flex-wrap:wrap;margin-bottom:14px" },
                ...approvedPlex.map((it) =>
                  el("div", { class: "feed-item", style: "align-items:center;gap:10px;padding:8px 12px;width:auto" },
                    it.nexus_poster_url
                      ? el("img", { src: it.nexus_poster_url, alt: it.title, style: "width:34px;height:50px;object-fit:cover;border-radius:6px" })
                      : el("span", {}, "🎬"),
                    el("div", {},
                      el("div", { class: "feed-item-title", style: "font-size:13px" }, it.title),
                      el("div", { class: "feed-item-meta" }, `${(it.kind || "movie").toUpperCase()}${it.year ? " · " + it.year : ""}`)
                    ),
                    el("button", {
                      type: "button", class: "btn-ghost btn-xs",
                      onClick: async () => {
                        await N().api("/nexus-api/junior/approved-plex", { method: "POST", body: { action: "remove", item: it } });
                        N().toast(`Removed "${it.title}".`);
                        load();
                      },
                    }, "✕")
                  )
                )
              )
            : el("p", { class: "mono-muted", style: "margin-bottom:12px" }, "No individual Plex movies or shows approved yet — search below to add favorites for Jensen."),
          el("div", { style: "display:flex;gap:10px;align-items:center;flex-wrap:wrap" },
            el("div", { style: "flex:1;min-width:240px" }, plexQueryIn),
            el("button", { type: "button", class: "btn-primary btn-sm", onClick: () => runPlexSearch(plexQueryIn.value.trim()) }, "Search Plex"),
            el("button", { type: "button", class: "btn-ghost btn-sm", onClick: () => runPlexSearch("") }, "Browse Library"),
            plexStatus
          ),
          plexResultsBox
        )
      );

      // 5. Saved Kids Art Gallery (from ASTRA-KIDS Create Studio)
      const artworks = Array.isArray(d.artworks) ? d.artworks : [];
      root.appendChild(
        el("section", { class: "glass-card" },
          el("div", { class: "card-head" },
            el("div", {},
              el("h3", { class: "card-title" }, `${p.child_name || "Jensen"}'s Art Gallery (${artworks.length})`),
              el("span", { class: "card-subtitle" }, "Drawings saved from ASTRA-KIDS Create Studio — view, download, or print")
            )
          ),
          artworks.length
            ? el("div", { style: "display:grid;grid-template-columns:repeat(auto-fill,minmax(190px,1fr));gap:12px" },
                ...artworks.map((a) =>
                  el("div", { class: "feed-item", style: "flex-direction:column;align-items:stretch;gap:8px;padding:10px" },
                    el("a", { href: a.nexus_image_url, target: "_blank", rel: "noopener" },
                      el("img", { src: a.nexus_image_url, alt: a.title, style: "width:100%;height:126px;object-fit:cover;border-radius:10px;background:#090D18" })
                    ),
                    el("div", { class: "feed-item-title", style: "font-size:13px" }, a.title),
                    el("div", { style: "display:flex;gap:6px;justify-content:space-between" },
                      el("a", { class: "btn-primary btn-xs", href: a.nexus_image_url, download: `${a.title || "drawing"}.png`, style: "text-decoration:none" }, "Download"),
                      el("button", {
                        type: "button", class: "btn-ghost btn-xs",
                        onClick: async () => {
                          await N().api(`/nexus-api/junior/artwork/${encodeURIComponent(a.id)}`, { method: "DELETE" });
                          N().toast(`Deleted "${a.title}".`);
                          load();
                        },
                      }, "Delete")
                    )
                  )
                )
              )
            : el("p", { class: "mono-muted" }, "No saved drawings yet — tap Save in ASTRA-KIDS Create Studio and masterpieces appear here!")
        )
      );
    }

    load();
  }

  function init() {
    if (!window.NEXUS) return;
    window.NEXUS.registerView("junior-hub", renderJuniorHub, { group: "ASTRA MANAGEMENT", title: "ASTRA-KIDS (JUNIOR)" });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
