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

  const grid = "display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:14px;align-items:end;margin:12px 0";
  const field = (value, attrs={}) => el("input",{class:"apex-input",value,...attrs});
  const check = checked => field("",{type:"checkbox",class:"",checked});
  const label = (s,x) => el("label",{},s," ",x);
  const num = (v,max=999999999) => field(v,{type:"number",min:0,max});
  function commit(title, send, reload) {
    return el("button",{type:"button",class:"btn-primary btn-sm",onClick:async e=>{
      const button=e.currentTarget;
      button.disabled=true;
      try { await send(); N().toast("FORGE saved"); await reload(); }
      catch(err){button.disabled=false;N().toast(err.message || "Save failed",true);}
    }},title);
  }
  function mediaEditor(s,load) {
    const title=field(s.title), desc=field(s.description), cover=field("",{type:"file",accept:"image/png,image/jpeg,image/webp"});
    const targets=field(s.assigned_terminals.join(", "),{placeholder:"All terminals"});
    return el("details",{style:"flex-basis:100%"},el("summary",{},"Edit details and artwork"),
      el("div",{style:grid},label("Title",title),label("Description",desc),label("Terminal names, comma separated",targets),label("Replace cover",cover),
        commit("Save media",async()=>{
          const body={title:title.value,description:desc.value,assigned_terminals:targets.value.split(",").map(x=>x.trim()).filter(Boolean)};
          const file=cover.files[0];
          if(file){body.cover_base64=await fileToBase64(file);body.cover_filename=file.name;}
          return N().api("/nexus-api/junior/stories/"+encodeURIComponent(s.id),{method:"POST",body});
        },load)));
  }

  function forgePanel(root,d,load,selection) {
    const f=d.forge, games=Object.entries(f.games);
    const targets=new Map(d.terminals.map(t=>[t.id,t.name]));
    targets.set("IPAD-KIDS","iPad");
    const select=el("select",{class:"apex-input","aria-label":"Game",onChange:draw},
      ...games.map(([k,g])=>el("option",{value:k},g.title+(g.enabled?"":" · Hidden"))));
    select.value=selection.key || games[0][0];
    const panel=el("section",{class:"glass-card"}),body=el("div",{});
    root.appendChild(panel);
    panel.append(el("div",{class:"card-head"},el("h3",{class:"card-title"},"Game library"),
      N().statusPill(games.filter(([,g])=>g.enabled).length+" of "+games.length+" enabled","ok")),select,body);
    function draw(){
      const game=selection.key=select.value,g=f.games[game];
      const post=patch=>N().api("/nexus-api/junior/forge",{method:"POST",body:{child:f.child,game,epoch:g.epoch,...patch}});
      const title=field(g.title,{maxlength:64}),desc=field(g.description,{maxlength:180}),enabled=check(g.enabled);
      const art=el("select",{class:"apex-input"},el("option",{value:""},"Original cover"),
        ...d.artworks.map(a=>el("option",{value:a.id},a.title)));
      art.value=g.art;
      const assigned=field(g.assigned.join(", "),{placeholder:"All terminals"});
      const score=num(g.score),stage=num(g.stage,99);
      const seconds=Object.entries(g.seconds).map(([id,v])=>[id,num(v)]);
      const badges=f.badges.map(b=>[b,check(g.badges.includes(b))]);
      const levels=game==="jensen"?f.levels.map(k=>{
        const r=g.records[k]||{};
        return [k,check(r.cleared),check(r.bone),num(r.best||0,999)];
      }):[];
      const total=seconds.reduce((sum,[,v])=>sum+Number(v.value),0);
      body.replaceChildren(
        el("div",{style:grid},label("Title",title),label("Description",desc),label("Gallery artwork",art),label("Available",enabled)),
        el("div",{class:"mono-muted"},"Terminal IDs • "+[...targets].map(([id,name])=>name+" = "+id).join(" · ")),
        el("div",{style:grid},label("Restrict to IDs, comma separated",assigned),
          commit("Save game",()=>post({title:title.value,description:desc.value,art:art.value,enabled:enabled.checked,assigned:assigned.value.split(",").map(t=>t.trim()).filter(Boolean)}),load)),
        el("h3",{class:"card-title"},d.profile.child_name+" · "+fmtDur(total)+" played"),
        el("div",{class:"mono-muted"},"Shared best and unlocks · Time in seconds by terminal · "+g.badges.length+" achievements"),
        el("div",{style:grid},label("High score",score),label("Unlocked stage",stage),...seconds.map(([id,v])=>label(targets.get(id)||id,v))),
        el("div",{style:grid},...badges.map(([b,v])=>label(b,v))),
        ...(levels.length?[el("details",{},el("summary",{},"Jensen’s World • level saves"),
          ...levels.map(([id,c,b,v])=>el("div",{style:grid},id,label("Cleared",c),label("Golden bone",b),label("Gems",v))))]:[]),
        commit("Apply progress changes",()=>{
          if(!window.confirm("Replace this game’s saved statistics for the current child on all terminals?"))throw Error("No changes saved");
          return post({score:Number(score.value),stage:Number(stage.value),seconds:Object.fromEntries(seconds.map(([k,v])=>[k,Number(v.value)])),
            badges:badges.filter(([,v])=>v.checked).map(([k])=>k),
            records:Object.fromEntries(levels.map(([k,c,b,v])=>[k,{cleared:c.checked,bone:b.checked,best:Number(v.value)}]))});
        },load));
    }
    draw();
  }

  function explorePanel(root) {
    const path="/nexus-api/junior/explore";
    const card=el("details",{class:"glass-card"},el("summary",{class:"card-title",style:"cursor:pointer"},"Explore · Illustrated library"));
    const body=el("div",{});
    card.append(body);root.append(card);
    let loaded=false;
    card.ontoggle=async()=>{
      if(!card.open||loaded)return;
      try{draw(await N().api(path));loaded=true;}
      catch(err){body.textContent=err.message;}
    };
    function draw(d,category,selection) {
      const hidden=new Set(d.hidden), index=new Map(d.items.map(i=>[i.id,i]));
      const cat=category||d.categories[0].id;
      const list=d.items.filter(i=>i.category===cat);
      const pick=list.find(r=>r.id===selection)||list[0];
      const btn=(name,fn)=>el("button",{type:"button",class:"btn-ghost btn-sm",onClick:fn},name);
      const save=async patch=>{
        try{
          const next=await N().api(path,{method:"POST",body:{...patch,child:d.child}});
          draw(next,cat,patch.op==="publish"&&!patch.id?next.items.at(-1).id:pick.id);
          N().toast("Explore saved");
        }catch(err){N().toast(err.message,true);}
      };
      const visibility=(id,what)=>btn((hidden.has(id)?"Show ":"Hide ")+what,
        ()=>save({op:"visibility",id,visible:hidden.has(id)}));
      const select=(items,value,onChange)=>{
        const input=el("select",{class:"apex-input",onChange:e=>onChange(e.target.value)},
          ...items.map(i=>el("option",{value:i.id},(hidden.has(i.id)?"Hidden · ":"")+i.name)));
        input.value=value;return input;
      };
      const name=field(pick.art?pick.name:"",{placeholder:"Discovery title",maxlength:64});
      const text=el("textarea",{class:"apex-input",rows:4,maxlength:900,placeholder:"Approved facts in plain text",value:pick.art?pick.fact:""});
      const art=select(list.filter(i=>!i.art),pick.art||pick.id,preview);
      const image=el("div",{style:"width:150px;height:150px;border-radius:14px;background-size:408% 408%"});
      function preview(id) {
        const i=index.get(id);
        image.style.backgroundImage="url(/kids/field"+i.plate+".jpg)";
        image.style.backgroundPosition=(i.tile%4*100/3)+"% "+(Math.floor(i.tile/4)*100/3)+"%";
      }
      preview(art.value);
      const publish=id=>save({op:"publish",id,name:name.value,fact:text.value,art:art.value});
      body.replaceChildren(
        el("p",{},d.child+" · "+d.items.length+" discoveries · Parent locks and paused adventure worlds still apply."),
        el("div",{style:grid},select(d.categories,cat,id=>draw(d,id)),visibility(cat,"category"),
          select(list,pick.id,id=>draw(d,cat,id)),visibility(pick.id,"entry")),
        el("p",{},pick.fact),
        el("h4",{},pick.art?"Edit your discovery":"Add an approved discovery"),
        el("div",{style:grid},image,label("Illustration",art),label("Title",name),label("Narration",text)),
        btn("Publish new",()=>publish("")),
        ...(pick.art?[btn("Save edits",()=>publish(pick.id)),btn("Delete",()=>{if(confirm("Delete this custom discovery?"))save({op:"delete",id:pick.id});})]:[]),
        el("h4",{},"Favorites · tap to remove"),
        ...d.favorites.map(id=>btn("★ "+index.get(id).name,()=>save({op:"unstar",id}))),
        el("h4",{},"Last 40 discoveries"),
        el("div",{style:"max-height:190px;overflow:auto"},...d.history.map(h=>el("p",{},h.time+" · "+index.get(h.id).name))),
        btn("Clear history",()=>{if(confirm("Clear Explore history for this child?"))save({op:"clear"});}));
    }
  }

  function renderJuniorHub(main, forgeMode=false) {
    const selection={};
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
            el("h2", { class: "view-title" }, forgeMode ? "PROJECT FORGE" : "ASTRA-KIDS (PROJECT JUNIOR)"),
            el("p", { class: "view-sub" }, forgeMode ? "ASTRA-KIDS · Games, saves, audiobooks, music and artwork" : "Remote Kids Mode switching, JUNIOR parental controls, and local Media Upload & Library (Bedtime, Listen & Watch)")
          ),
          el("div", { class: "view-header-actions" },
            el("button", { type: "button", class: "btn-ghost btn-sm", onClick: () => N().navigate("junior-challenges") }, "🏆 Challenges & Rewards"),
            el("button", { type: "button", class: "btn-primary btn-sm", onClick: load }, "Refresh")
          )
        )
      );

      if (forgeMode) forgePanel(root,d,load,selection);
      else {
      explorePanel(root);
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

      }
      // 3. Unified Media Upload & Library (Bedtime Stories, Listen Music/Songs & Watch Movies/Videos)
      const MEDIA_TYPES = [
        { value: "bedtime", label: "🌙 Audiobook / Bedtime Story", short: "Bedtime", icon: "📖", pill: "warn" },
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
              ), forgeMode ? mediaEditor(s,load) : null
            );
          }))
        );
      }

      const filterBtns = [
        { k: "all",     l: `All (${stories.length})` },
        { k: "bedtime", l: `🌙 Audiobooks (${countByType("bedtime")})` },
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

      if (!forgeMode) {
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
      }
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
    window.NEXUS.registerView("forge", main=>renderJuniorHub(main,true), { group:"ASTRA MANAGEMENT",title:"FORGE · Kids Library" });
    window.NEXUS.registerView("junior-hub", main=>renderJuniorHub(main), { group: "ASTRA MANAGEMENT", title: "ASTRA-KIDS (JUNIOR)" });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
