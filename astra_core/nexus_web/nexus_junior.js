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
            el("p", { class: "view-sub" }, "Remote Kids Mode switching, JUNIOR parental controls, and local Media Upload & Library (Bedtime, Listen & Watch)")
          ),
          el("div", { class: "view-header-actions" },
            el("button", { type: "button", class: "btn-ghost btn-sm", onClick: () => N().navigate("junior-challenges") }, "🏆 Challenges & Rewards"),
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

      // 1B. ASTRA-KIDS Web (9.7" iPad PWA) Card
      root.appendChild(
        el("section", { class: "glass-card" },
          el("div", { class: "card-head" },
            el("div", {},
              el("h3", { class: "card-title" }, "ASTRA-KIDS Web (iPad PWA)"),
              el("span", { class: "card-subtitle" }, "Install directly on Jensen's 9.7\" iPad via Safari → Share → Add to Home Screen")
            ),
            el("a", {
              href: "http://192.168.68.85:8765/kids",
              target: "_blank",
              rel: "noopener",
              class: "btn-primary btn-sm",
              style: "text-decoration:none",
            }, "Open ASTRA-KIDS Web ↗")
          ),
          el("div", { class: "feed-item-meta" },
            "iPad Safari URL on Home Wi-Fi: ",
            el("code", { style: "padding:2px 6px;border-radius:6px;background:rgba(56,189,248,0.16);color:#7dd3fc" }, "http://192.168.68.85:8765/kids"),
            " · Shares live parental controls, Plex movies & TV shows, uploaded music/stories, bedroom lights, routines, and Create art gallery."
          )
        )
      );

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
      const defaultQuickMsgs = ["I LOVE YOU! ❤️", "Come see what I'm doing!", "Can you come help me please?", "Goodnight Dad! 🌙", "Can I have a snack please?"];
      const quickMsgsIn = el("textarea", {
        class: "apex-input",
        rows: 5,
        style: "width:100%;min-height:110px;resize:vertical;font-family:inherit;line-height:1.45",
        placeholder: "One quick message button per line...",
      }, (Array.isArray(p.quick_messages) && p.quick_messages.length ? p.quick_messages : defaultQuickMsgs).join("\n"));
      const entLockChk = el("input", { type: "checkbox" }); entLockChk.checked = Boolean(p.entertainment_locked);
      const privMemChk = el("input", { type: "checkbox" }); privMemChk.checked = p.memory_private !== false;

      const enabledSet = new Set(p.enabled_apps || allApps);
      const appChecks = allApps.map((appKey) => {
        const cb = el("input", { type: "checkbox" });
        cb.checked = enabledSet.has(appKey);
        return { key: appKey, cb, node: el("label", { style: "display:inline-flex;align-items:center;gap:6px;margin-right:12px" }, cb, appKey.toUpperCase()) };
      });

      const routines = (p.routines || []).map(r => ({id:r.id, title:r.title}));
      const routineList = el("div", {style:"display:grid;gap:8px"});
      function editRoutines() {
        routineList.replaceChildren();
        routines.forEach((row, index) => {
          const move = offset => {
            routines.splice(index, 1);
            routines.splice(index + offset, 0, row);
            editRoutines();
          };
          const action = (label, click) => el("button", {type:"button", class:"btn-ghost btn-sm", onClick:click}, label);
          const input = el("input", {class:"apex-input", style:"flex:1;min-width:100px", maxlength:"80",
            "aria-label":"Routine "+(index+1), value:row.title, placeholder:"Routine name",
            onInput:e => { row.title = e.target.value; }});
          const line = el("div", {style:"display:flex;gap:8px;align-items:center"}, input);
          if (index) line.appendChild(action("Move up", ()=>move(-1)));
          if (index+1<routines.length) line.appendChild(action("Move down", ()=>move(1)));
          line.appendChild(action("Remove", ()=>{routines.splice(index,1);editRoutines();}));
          routineList.appendChild(line);
        });
      }
      editRoutines();
      const saveProfileBtn = el("button", {
        type: "button",
        class: "btn-primary btn-sm",
        onClick: async () => {
          if (routines.some(row=>!row.title.trim())) return N().toast("Name or remove blank routines.", true);
          const splitCsv = (s) => String(s || "").split(",").map((x) => x.trim()).filter(Boolean);
          const payload = {
            routines,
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
            quick_messages: String(quickMsgsIn.value || "").split("\n").map((x) => x.trim()).filter(Boolean).slice(0, 12),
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
            el("div", { class: "mono-muted", style: "margin-bottom:6px" }, "Talk to Dad Quick Messages (one button per line — emojis supported!):"),
            quickMsgsIn
          ),
          el("div", { style: "margin-top:10px" },
            el("div", { class: "mono-muted", style: "margin-bottom:6px" }, "Enabled ASTRA-KIDS Applications:"),
            ...appChecks.map((a) => a.node)
          ),
          el("div", {style:"margin-top:16px;display:grid;gap:10px"},
            el("h3", {class:"card-title"}, "Daily routines"),
            el("div", {class:"mono-muted"}, "Checkmarks reset at midnight at home. Use Save Parental Controls to apply changes."),
            routineList,
            el("button", {type:"button", class:"btn-ghost btn-sm", onClick:()=>{
              routines.push({title:""});editRoutines();routineList.lastChild.firstChild.focus();
            }}, "+ Add routine")
          )
        )
      );

      // 3. Unified Media Upload & Library (Bedtime Stories, Listen Music/Songs & Watch Movies/Videos)
      const MEDIA_TYPES = [
        { value: "bedtime", label: "🌙 Bedtime Story (Bedtime)", short: "Bedtime", icon: "📖", pill: "warn" },
        { value: "music",   label: "🎵 Music / Song (Listen)",   short: "Listen (Music)", icon: "🎵", pill: "ok" },
        { value: "video",   label: "🎬 Movie / Video (Watch)",   short: "Watch (Movie)", icon: "🎬", pill: "ok" },
      ];
      const metaForType = (t) => MEDIA_TYPES.find((m) => m.value === t) || MEDIA_TYPES[0];

      const stTitleIn = el("input", { class: "apex-input", placeholder: "e.g. Jensen's First Lamborghini or Favorite Song" });
      const stTypeIn = el("select", { class: "apex-input" },
        ...MEDIA_TYPES.map((m) => el("option", { value: m.value }, m.label))
      );
      const stDescIn = el("input", { class: "apex-input", placeholder: "Artist, short description, or notes" });
      const stAudioIn = el("input", { class: "apex-input", type: "file", accept: ".mp3,.wav,.m4a,.mp4,.m4v,.mov,.webm,audio/*,video/*" });
      const stCoverIn = el("input", { class: "apex-input", type: "file", accept: ".jpg,.jpeg,.png,.webp,image/*" });
      const stPubChk = el("input", { type: "checkbox" }); stPubChk.checked = true;
      const uploadStatus = el("span", { class: "mono-muted" }, "");

      stAudioIn.addEventListener("change", () => {
        const f = stAudioIn.files && stAudioIn.files[0];
        if (!f) return;
        const lower = f.name.toLowerCase();
        if (lower.endsWith(".mp4") || lower.endsWith(".m4v") || lower.endsWith(".mov") || lower.endsWith(".webm")) {
          stTypeIn.value = "video";
        }
        if (!stTitleIn.value.trim()) {
          stTitleIn.value = f.name.replace(/\.[^.]+$/, "").replace(/[_-]+/g, " ").trim();
        }
      });

      function uploadBinaryMedia(file, qs, onProgress) {
        return new Promise((resolve, reject) => {
          const xhr = new XMLHttpRequest();
          xhr.open("POST", `/nexus-api/junior/media/upload?${qs.toString()}`, true);
          xhr.withCredentials = true;
          xhr.setRequestHeader("Content-Type", "application/octet-stream");
          xhr.upload.onprogress = (ev) => {
            if (ev.lengthComputable && onProgress) {
              onProgress(Math.round((ev.loaded / ev.total) * 100));
            }
          };
          xhr.onload = () => {
            try {
              const parsed = JSON.parse(xhr.responseText || "{}");
              if (xhr.status >= 200 && xhr.status < 300) resolve(parsed);
              else reject(new Error(parsed?.error?.message || parsed?.detail || `Upload failed (HTTP ${xhr.status})`));
            } catch {
              if (xhr.status >= 200 && xhr.status < 300) resolve({ ok: true });
              else reject(new Error(`Upload failed (HTTP ${xhr.status})`));
            }
          };
          xhr.onerror = () => reject(new Error("Network error during upload."));
          xhr.send(file);
        });
      }

      const uploadBtn = el("button", {
        type: "button",
        class: "btn-primary btn-sm",
        onClick: async () => {
          const mediaFile = stAudioIn.files && stAudioIn.files[0];
          if (!stTitleIn.value.trim() || !mediaFile) {
            N().toast("Enter a title and choose an audio (MP3/WAV/M4A) or video (MP4/MOV/WEBM) file.", true);
            return;
          }
          uploadBtn.disabled = true;
          uploadStatus.textContent = "Uploading media… 0%";
          try {
            const qs = new URLSearchParams({
              title: stTitleIn.value.trim(),
              description: stDescIn.value.trim(),
              filename: mediaFile.name,
              media_type: stTypeIn.value || "bedtime",
              published: stPubChk.checked ? "1" : "0",
            });
            const uploaded = await uploadBinaryMedia(mediaFile, qs, (pct) => {
              uploadStatus.textContent = pct < 100 ? `Uploading media… ${pct}%` : "Processing media…";
            });
            const coverFile = stCoverIn.files && stCoverIn.files[0];
            if (coverFile && uploaded?.story?.id) {
              uploadStatus.textContent = "Uploading cover artwork…";
              await N().api(`/nexus-api/junior/stories/${encodeURIComponent(uploaded.story.id)}`, {
                method: "POST",
                body: {
                  cover_filename: coverFile.name,
                  cover_base64: await fileToBase64(coverFile),
                },
              });
            }
            const meta = metaForType(stTypeIn.value);
            N().toast(`Uploaded "${stTitleIn.value.trim()}" to ${meta.short}.`);
            load();
          } catch (ex) {
            uploadStatus.textContent = ex?.message || "Upload failed.";
            N().toast(ex?.message || "Media upload failed.", true);
          } finally {
            uploadBtn.disabled = false;
          }
        },
      }, "Upload Media");

      const moveStory = async (idx, dir) => {
        const ids = stories.map((s) => s.id);
        const target = idx + dir;
        if (target < 0 || target >= ids.length) return;
        const tmp = ids[idx]; ids[idx] = ids[target]; ids[target] = tmp;
        await N().api("/nexus-api/junior/stories/reorder", { method: "POST", body: { ids } });
        load();
      };

      const countByType = (t) => stories.filter((s) => (s.media_type || "bedtime") === t).length;
      let activeMediaFilter = "all";
      const mediaListHost = el("div", {});

      function renderMediaList() {
        mediaListHost.textContent = "";
        const filtered = activeMediaFilter === "all"
          ? stories
          : stories.filter((s) => (s.media_type || "bedtime") === activeMediaFilter);

        if (!filtered.length) {
          mediaListHost.appendChild(el("p", { class: "mono-muted" },
            stories.length
              ? "No uploaded items in this category yet. You can change any existing item's type below or upload a new file above."
              : "No media uploaded yet. Upload an MP3 song, bedtime story, or MP4 movie above to build Jensen's library."
          ));
          return;
        }

        mediaListHost.appendChild(
          el("div", { class: "feed-list" }, ...filtered.map((s) => {
            const idx = stories.findIndex((x) => x.id === s.id);
            const curType = s.media_type || "bedtime";
            const meta = metaForType(curType);
            const typeSelect = el("select", {
              class: "apex-input",
              style: "width:auto;min-width:190px;padding:4px 8px;font-size:12px",
              onChange: async () => {
                const nextType = typeSelect.value;
                typeSelect.disabled = true;
                try {
                  await N().api(`/nexus-api/junior/stories/${encodeURIComponent(s.id)}`, {
                    method: "POST",
                    body: { media_type: nextType },
                  });
                  const nm = metaForType(nextType);
                  N().toast(`Moved "${s.title}" to ${nm.short}.`);
                  load();
                } catch (ex) {
                  N().toast(ex?.message || "Could not update media type.", true);
                  typeSelect.value = curType;
                  typeSelect.disabled = false;
                }
              },
            }, ...MEDIA_TYPES.map((m) => {
              const opt = el("option", { value: m.value }, m.label);
              if (m.value === curType) opt.selected = true;
              return opt;
            }));

            return el("div", { class: "feed-item", style: "align-items:center;gap:12px;flex-wrap:wrap" },
              s.nexus_cover_url
                ? el("img", { src: s.nexus_cover_url, alt: s.title, style: "width:54px;height:54px;object-fit:cover;border-radius:10px" })
                : el("div", { style: "width:54px;height:54px;border-radius:10px;background:rgba(128,222,244,0.14);display:grid;place-items:center;font-weight:700;font-size:22px" }, meta.icon),
              el("div", { class: "feed-item-main", style: "min-width:220px" },
                el("div", { class: "feed-item-title" },
                  s.title, " ",
                  N().statusPill(meta.short, meta.pill), " ",
                  N().statusPill(s.published ? "Published" : "Draft", s.published ? "ok" : "muted")
                ),
                el("div", { class: "feed-item-meta" }, `${fmtDur(s.duration_sec)} · ${s.description || "No description"}`),
                s.is_video
                  ? el("video", { controls: "true", preload: "none", src: s.nexus_media_url || s.nexus_audio_url, style: "max-height:90px;margin-top:6px;max-width:240px;border-radius:8px;background:#000" })
                  : el("audio", { controls: "true", preload: "none", src: s.nexus_audio_url, style: "height:32px;margin-top:6px;max-width:300px" })
              ),
              el("div", { class: "cc-att-actions", style: "display:flex;align-items:center;gap:6px;flex-wrap:wrap" },
                typeSelect,
                el("button", { type: "button", class: "btn-ghost btn-xs", disabled: idx <= 0, onClick: () => moveStory(idx, -1) }, "↑"),
                el("button", { type: "button", class: "btn-ghost btn-xs", disabled: idx < 0 || idx >= stories.length - 1, onClick: () => moveStory(idx, 1) }, "↓"),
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
            );
          }))
        );
      }

      const filterBtns = [
        { k: "all",     l: `All (${stories.length})` },
        { k: "bedtime", l: `🌙 Bedtime (${countByType("bedtime")})` },
        { k: "music",   l: `🎵 Music (${countByType("music")})` },
        { k: "video",   l: `🎬 Movies (${countByType("video")})` },
      ];
      const filterBar = el("div", { style: "display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px" });
      function drawFilterBar() {
        filterBar.textContent = "";
        filterBtns.forEach((fb) => {
          filterBar.appendChild(el("button", {
            type: "button",
            class: activeMediaFilter === fb.k ? "btn-primary btn-xs" : "btn-ghost btn-xs",
            onClick: () => { activeMediaFilter = fb.k; drawFilterBar(); renderMediaList(); },
          }, fb.l));
        });
      }
      drawFilterBar();
      renderMediaList();

      root.appendChild(
        el("section", { class: "glass-card" },
          el("div", { class: "card-head" },
            el("div", {},
              el("h3", { class: "card-title" }, `Media Upload & Library (${stories.length})`),
              el("span", { class: "card-subtitle" }, "Upload MP3/WAV/M4A songs & bedtime stories or MP4/MOV/WEBM movies — pick where each appears, or re-categorize existing uploads anytime")
            )
          ),
          el("div", { style: "display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:10px;margin-bottom:10px" },
            el("label", {}, "Title", stTitleIn),
            el("label", {}, "Destination / Media Type", stTypeIn),
            el("label", {}, "Description / Artist", stDescIn),
            el("label", {}, "Media File (MP3/WAV/M4A/MP4/MOV/WEBM)", stAudioIn),
            el("label", {}, "Optional Cover Art (JPG/PNG/WEBP)", stCoverIn)
          ),
          el("div", { style: "display:flex;align-items:center;gap:14px;margin-bottom:14px;flex-wrap:wrap" },
            el("label", { style: "display:inline-flex;align-items:center;gap:6px" }, stPubChk, "Published immediately"),
            uploadBtn,
            uploadStatus
          ),
          filterBar,
          mediaListHost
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

      // 5. Saved Kids Art Gallery (with Download & Print)
      const artworks = Array.isArray(d.artworks) ? d.artworks : [];
      function printArtwork(imgUrl, title) {
        const w = window.open("", "_blank", "width=900,height=700");
        if (!w) { N().toast("Allow pop-ups to print artwork.", true); return; }
        const safeTitle = String(title || "ASTRA-KIDS Artwork").replace(/[<>&"]/g, "");
        w.document.write(`<!doctype html><html><head><title>${safeTitle}</title><style>body{margin:0;display:flex;flex-direction:column;align-items:center;justify-content:center;min-height:100vh;font-family:sans-serif}img{max-width:94vw;max-height:86vh;object-fit:contain}h2{margin:12px 0}</style></head><body><h2>${safeTitle}</h2><img src="${imgUrl}" onload="setTimeout(function(){window.print()},250)"></body></html>`);
        w.document.close();
      }
      root.appendChild(
        el("section", { class: "glass-card" },
          el("div", { class: "card-head" },
            el("div", {},
              el("h3", { class: "card-title" }, `${p.child_name || "Jensen"}'s Art Gallery (${artworks.length})`),
              el("span", { class: "card-subtitle" }, "Drawings & Magic Art creations from ASTRA-KIDS Create Studio — view, download, or print")
            )
          ),
          artworks.length
            ? el("div", { style: "display:grid;grid-template-columns:repeat(auto-fill,minmax(195px,1fr));gap:12px" },
                ...artworks.map((a) =>
                  el("div", { class: "feed-item", style: "flex-direction:column;align-items:stretch;gap:8px;padding:10px" },
                    el("a", { href: a.nexus_image_url, target: "_blank", rel: "noopener" },
                      el("img", { src: a.nexus_image_url, alt: a.title, style: "width:100%;height:126px;object-fit:cover;border-radius:10px;background:#090D18" })
                    ),
                    el("div", { class: "feed-item-title", style: "font-size:13px" }, a.title),
                    el("div", { style: "display:flex;gap:5px;justify-content:space-between;flex-wrap:wrap" },
                      el("a", { class: "btn-primary btn-xs", href: a.nexus_image_url, download: `${a.title || "drawing"}.png`, style: "text-decoration:none" }, "Save"),
                      el("button", { type: "button", class: "btn-ghost btn-xs", onClick: () => printArtwork(a.nexus_image_url, a.title) }, "🖨 Print"),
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
            : el("p", { class: "mono-muted" }, "No saved drawings yet — tap Save or the Magic Wand in ASTRA-KIDS Create Studio and masterpieces appear here!")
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
