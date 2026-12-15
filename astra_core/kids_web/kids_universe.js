/* ASTRA-KIDS Web — "Jensen's Universe" (Expanded My Stuff Hub)
 * 6 Primary Illustrated Destinations:
 *  1. 🏎️ My Garage (Supercars & Monster Trucks: Preview, Edit, Duplicate, Race, Explore, Delete)
 *  2. 🚀 My Hangar (Rockets: Preview, Edit, Star Collector, Galactic Expedition, Duplicate, Delete)
 *  3. 🦖 My Creatures (Dinosaurs & Robots: Preview, Edit, Jurassic/Cavern Adventure, Duplicate, Delete)
 *  4. 🎨 My Gallery (Drawings, Magic Posters, Build Art: Fullscreen, Send to Dad, Delete)
 *  5. 🏛️ My Discoveries (Virtual Museum across all 5 Explore Worlds with spoken facts!)
 *  6. 🏆 My Achievements (Challenges + Universe milestones, stars & unlocked rewards!)
 */
(() => {
  "use strict";
  const K = () => window.KidsWeb;

  function renderUniverse(stage) {
    const el = K().el;
    let tab = "hub"; // hub | garage | hangar | creatures | gallery | discoveries | achievements
    let discWorld = "all";

    const pend = K().state.pendingUniverse;
    if (pend) {
      tab = pend.tab || "hub";
      if (pend.world) discWorld = pend.world;
      K().state.pendingUniverse = null;
    }

    const uni = () => K().state.universe || { worlds: [], creations: [], achievements: [], rewards: [], star_balance: 0, stats: {} };
    const prof = () => (K().state.data && K().state.data.profile) || {};
    const childName = () => prof().child_name || uni().child_name || "Jensen";

    async function confirmDelete(item) {
      if (!window.confirm(`Delete "${item.name}" from ${childName()}'s Universe?`)) return;
      try {
        await K().api(`/kids-api/universe/creations/${encodeURIComponent(item.id)}`, { method: "DELETE" });
        K().toast(`Deleted "${item.name}".`);
        await K().loadUniverse(true);
        draw();
      } catch (_) { K().toast("Could not delete right now."); }
    }

    async function dupItem(item) {
      try {
        await K().api(`/kids-api/universe/creations/${encodeURIComponent(item.id)}/duplicate`, { method: "POST", body: {} });
        K().toast(`✨ Duplicated "${item.name}"!`);
        await K().loadUniverse(true);
        draw();
      } catch (_) { K().toast("Could not duplicate right now."); }
    }

    function creationCard(c, actions) {
      return el("div", {
        class: "media-card",
        style: "height:auto;min-height:245px;background:linear-gradient(160deg,rgba(30,41,59,0.92),rgba(15,23,42,0.96));border:2px solid rgba(147,197,253,0.45);padding:12px;gap:8px;justify-content:flex-start",
      },
        c.thumb_url
          ? el("img", { src: c.thumb_url + "?t=" + encodeURIComponent(c.updated_at || ""), alt: c.name, style: "position:static;width:100%;height:126px;object-fit:cover;border-radius:12px;background:#05091E" })
          : el("div", { style: "height:126px;border-radius:12px;background:rgba(56,189,248,0.14);display:grid;place-items:center;font-size:48px" },
              c.kind === "rocket" ? "🚀" : c.kind === "dino" ? "🦖" : c.kind === "robot" ? "🤖" : c.kind === "monster_truck" ? "🛻" : "🏎️"
            ),
        el("div", { style: "font-size:16px;font-weight:900;color:#FEF08A" }, c.name),
        el("div", { style: "display:flex;gap:6px;flex-wrap:wrap;margin-top:auto" },
          ...actions,
          el("button", { type: "button", class: "mini-pill", style: "min-height:36px;padding:4px 10px;font-size:12px", onClick: () => K().launchExperience({ type: "edit_creation", creation: c }) }, "✏️ Edit"),
          el("button", { type: "button", class: "mini-pill", style: "min-height:36px;padding:4px 10px;font-size:12px", onClick: () => dupItem(c) }, "📋 Copy"),
          el("button", { type: "button", class: "mini-pill red active", style: "min-height:36px;padding:4px 10px;font-size:12px", onClick: () => confirmDelete(c) }, "🗑")
        )
      );
    }

    let active = true;
    function draw() {
      if (!active) return;
      stage.textContent = "";
      const u = uni();
      const creations = u.creations || [];
      const artworks = (K().state.data && K().state.data.artworks) || [];
      const panel = el("div", { class: "kids-panel" });

      if (tab === "hub") {
        const vehicles = creations.filter((c) => c.kind === "supercar" || c.kind === "monster_truck" || c.kind === "track");
        const rockets = creations.filter((c) => c.kind === "rocket");
        const creatures = creations.filter((c) => c.kind === "dino" || c.kind === "robot" || c.kind === "block_city");
        const unlockedAch = (u.achievements || []).filter((a) => a.unlocked).length;

        panel.appendChild(el("div", { class: "panel-head" },
          el("h2", { class: "panel-title", style: "color:#FEF08A" }, `✨ ${childName()}'s Universe`),
          el("div", { style: "flex:1" }),
          el("span", { class: "pill-btn amber", style: "min-height:38px;font-size:14px" }, `★ ${u.star_balance || 0} Stars`),
          el("button", { type: "button", class: "pill-btn active", style: "min-height:38px;font-size:13px", onClick: () => K().launchExperience({ type: "launch_explore", world: u.last_world || "galactic" }) }, "🧭 Continue Adventure")
        ));

        panel.firstChild.appendChild(el("button", {type:"button", class:"pill-btn", onClick:()=>K().navigate("saved")}, "Saved Media"));
        const cards = [
          { k: "garage",       i: "🏎️", t: "My Garage",       s: `${vehicles.length} Saved Supercars, Monster Trucks & Tracks`, c1: "#EA580C", c2: "#431407", rim: "#FDBA74" },
          { k: "hangar",       i: "🚀", t: "My Hangar",       s: `${rockets.length} Custom Starships & Rockets`,                c1: "#2563EB", c2: "#172554", rim: "#93C5FD" },
          { k: "creatures",    i: "🦖", t: "My Creatures",    s: `${creatures.length} Cyber Dinos, Mechs & Block Cities`,       c1: "#15803D", c2: "#052E16", rim: "#86EFAC" },
          { k: "gallery",      i: "🎨", t: "My Gallery",      s: `${artworks.length} Drawings, Magic Posters & Tell Dad`,    c1: "#DB2777", c2: "#500724", rim: "#F9A8D4" },
          { k: "discoveries",  i: "🏛️", t: "My Discoveries",  s: `${u.stats?.total_discoveries || 0}/${u.stats?.total_catalog_discoveries || 40} Museum Wonders`, c1: "#7C3AED", c2: "#2E1065", rim: "#DDD6FE" },
          { k: "achievements", i: "🏆", t: "My Achievements", s: `${unlockedAch}/${(u.achievements || []).length} Badges · ★ ${u.star_balance || 0} Stars`, c1: "#CA8A04", c2: "#422006", rim: "#FEF08A" },
        ];

        panel.appendChild(el("div", { class: "scroll-grid", style: "grid-template-columns:repeat(3,1fr);gap:12px" },
          ...cards.map((c) => el("button", {
            type: "button", class: "media-card",
            style: `min-height:185px;background:linear-gradient(155deg,${c.c1},${c.c2});border:2.2px solid ${c.rim};align-items:center;justify-content:center;text-align:center;gap:6px;padding:14px`,
            onClick: () => { tab = c.k; draw(); },
          },
            el("div", { style: "font-size:48px;line-height:1" }, c.i),
            el("div", { style: "font-size:20px;font-weight:900" }, c.t),
            el("div", { style: "font-size:12px;color:#F1F5F9" }, c.s)
          ))
        ));
        stage.appendChild(panel);
        return;
      }

      const head = (title, col, extra = []) => el("div", { class: "panel-head" },
        el("button", { type: "button", class: "pill-btn", onClick: () => { tab = "hub"; draw(); } }, `← ${childName()}'s Universe`),
        el("h2", { class: "panel-title", style: `color:${col}` }, title),
        el("div", { style: "flex:1" }),
        ...extra
      );

      if (tab === "garage") {
        const list = creations.filter((c) => c.kind === "supercar" || c.kind === "monster_truck" || c.kind === "track");
        panel.appendChild(head("🏎️ MY GARAGE", "#FDBA74", [
          el("button", { type: "button", class: "pill-btn amber", onClick: () => K().launchExperience({ type: "edit_creation", creation: { kind: "supercar", params: {} } }) }, "+ Build New Car"),
        ]));
        panel.appendChild(list.length
          ? el("div", { class: "scroll-grid", style: "grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:12px" },
              ...list.map((c) => creationCard(c, [
                el("button", { type: "button", class: "mini-pill amber active", style: "min-height:36px;padding:4px 10px;font-size:12px", onClick: () => K().launchExperience({ type: "launch_game", game: c.kind === "monster_truck" ? "monster" : "racer", creation_id: c.id }) }, c.kind === "track" ? "Open track" : "🏁 Drive car"),
                el("button", { type: "button", class: "mini-pill active", style: "min-height:36px;padding:4px 10px;font-size:12px", onClick: () => K().launchExperience({ type: "launch_explore", world: "extreme_terrain", creation_id: c.id }) }, "🏔️ Explore!"),
              ]))
            )
          : el("div", { style: "flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:12px;color:#CBD5F5" },
              el("div", { style: "font-size:56px" }, "💎"),
              el("div", { style: "font-size:18px;font-weight:800" }, "Build your first Bugatti or Monster Truck in Hypercar Studio!"),
              el("button", { type: "button", class: "pill-btn amber", onClick: () => K().navigate("build") }, "Open Build Workshops")
            )
        );
      } else if (tab === "hangar") {
        const list = creations.filter((c) => c.kind === "rocket");
        panel.appendChild(head("🚀 MY HANGAR", "#93C5FD", [
          el("button", { type: "button", class: "pill-btn active", onClick: () => K().launchExperience({ type: "edit_creation", creation: { kind: "rocket", params: {} } }) }, "+ Build New Rocket"),
        ]));
        panel.appendChild(list.length
          ? el("div", { class: "scroll-grid", style: "grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:12px" },
              ...list.map((c) => creationCard(c, [
                el("button", { type: "button", class: "mini-pill active", style: "min-height:36px;padding:4px 10px;font-size:12px", onClick: () => K().launchExperience({ type: "launch_explore", world: "galactic", creation_id: c.id }) }, "🌌 Explore Space!"),
                el("button", { type: "button", class: "mini-pill purple active", style: "min-height:36px;padding:4px 10px;font-size:12px", onClick: () => K().launchExperience({ type: "launch_game", game: "rocket", creation_id: c.id }) }, "⭐ Star Game!"),
              ]))
            )
          : el("div", { style: "flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:12px;color:#CBD5F5" },
              el("div", { style: "font-size:56px" }, "🚀"),
              el("div", { style: "font-size:18px;font-weight:800" }, "Assemble a custom Starship in Rocket Spaceport to fly it in Space!"),
              el("button", { type: "button", class: "pill-btn active", onClick: () => K().navigate("build") }, "Open Rocket Spaceport")
            )
        );
      } else if (tab === "creatures") {
        const list = creations.filter((c) => c.kind === "dino" || c.kind === "robot" || c.kind === "block_city");
        panel.appendChild(head("🦖 MY CREATURES & WORLDS", "#86EFAC", [
          el("button", { type: "button", class: "pill-btn green", onClick: () => K().navigate("build") }, "+ Create New"),
        ]));
        panel.appendChild(list.length
          ? el("div", { class: "scroll-grid", style: "grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:12px" },
              ...list.map((c) => creationCard(c, [
                c.kind === "dino"
                  ? el("button", { type: "button", class: "mini-pill green active", style: "min-height:36px;padding:4px 10px;font-size:12px", onClick: () => K().launchExperience({ type: "launch_explore", world: "jurassic", creation_id: c.id }) }, "🦖 Jurassic!")
                  : el("button", { type: "button", class: "mini-pill purple active", style: "min-height:36px;padding:4px 10px;font-size:12px", onClick: () => K().launchExperience({ type: "launch_explore", world: "crystal_caverns", creation_id: c.id }) }, "💎 Explore!"),
              ]))
            )
          : el("div", { style: "flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:12px;color:#CBD5F5" },
              el("div", { style: "font-size:56px" }, "🦖🤖"),
              el("div", { style: "font-size:18px;font-weight:800" }, "Build a Cyber Dino, Mega Mech, or Block City to see them here!"),
              el("button", { type: "button", class: "pill-btn green", onClick: () => K().navigate("build") }, "Open Build Workshops")
            )
        );
      } else if (tab === "gallery") {
        panel.appendChild(head("🎨 MY GALLERY", "#F9A8D4", [
          el("button", { type: "button", class: "pill-btn pink active", onClick: () => K().navigate("create") }, "+ Draw New Art"),
        ]));
        panel.appendChild(artworks.length
          ? el("div", { class: "scroll-grid", style: "grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:12px" },
              ...artworks.map((a) => el("div", {
                class: "media-card",
                style: "height:auto;min-height:230px;background:rgba(15,23,42,0.92);border:2px solid rgba(244,114,182,0.5);padding:10px;gap:8px;justify-content:flex-start",
              },
                el("img", {
                  src: a.image_url, alt: a.title,
                  style: "position:static;width:100%;height:132px;object-fit:cover;border-radius:12px;cursor:pointer",
                  onClick: () => K().openArtViewer(a),
                }),
                el("div", { style: "font-size:14px;font-weight:900;color:#FDE68A" }, a.title),
                el("div", { style: "display:flex;gap:6px;flex-wrap:wrap;margin-top:auto" },
                  el("button", { type: "button", class: "mini-pill active", style: "min-height:36px;padding:4px 10px;font-size:12px", onClick: () => K().openArtViewer(a) }, "🔍 View"),
                  el("button", {
                    type: "button", class: "mini-pill pink active", style: "min-height:36px;padding:4px 10px;font-size:12px",
                    onClick: async () => {
                      try {
                        await K().api("/kids-api/universe/send-artwork-to-dad", { method: "POST", body: { id: a.id, title: a.title } });
                        K().toast(`📤 Sent Dad a message about "${a.title}".`, 3800);
                        K().speak("I told Dad about your artwork!");
                      } catch (_) { K().toast("Could not send to Dad right now."); }
                    },
                  }, "📤 Tell Dad")
                )
              ))
            )
          : el("div", { style: "flex:1;display:grid;place-items:center;color:#CBD5F5;font-size:18px" }, "Save drawings in Create Studio to fill your Gallery!")
        );
      } else if (tab === "discoveries") {
        const worlds = u.worlds || [];
        const filterBar = el("div", { style: "display:flex;gap:6px;flex-wrap:wrap;flex-shrink:0" },
          el("button", { type: "button", class: `mini-pill${discWorld === "all" ? " active" : ""}`, style: "min-height:38px;flex:0 0 auto", onClick: () => { discWorld = "all"; draw(); } }, "All Worlds"),
          ...worlds.map((w) => el("button", { type: "button", class: `mini-pill purple${discWorld === w.id ? " active" : ""}`, style: "min-height:38px;flex:0 0 auto", onClick: () => { discWorld = w.id; draw(); } }, `${w.icon} ${w.title.split(" ")[0]} (${w.discovered_count}/${w.discoveries.length})`))
        );
        const shownWorlds = discWorld === "all" ? worlds : worlds.filter((w) => w.id === discWorld);
        const allItems = shownWorlds.flatMap((w) => (w.discoveries || []).map((d) => ({ ...d, worldTitle: w.title, worldRim: w.rim })));

        panel.appendChild(head("🏛️ MY DISCOVERIES MUSEUM", "#DDD6FE", [
          el("button", { type: "button", class: "pill-btn active", onClick: () => K().navigate("explore") }, "🧭 Go Explore"),
        ]));
        panel.appendChild(filterBar);
        panel.appendChild(el("div", { class: "scroll-grid", style: "grid-template-columns:repeat(auto-fill,minmax(215px,1fr));gap:10px" },
          ...allItems.map((d) => el("button", {
            type: "button", class: "media-card",
            style: `height:auto;min-height:175px;padding:12px;gap:6px;align-items:center;text-align:center;justify-content:center;border:2px solid ${d.discovered ? d.worldRim : "rgba(148,163,184,0.28)"};background:${d.discovered ? "linear-gradient(155deg,rgba(49,46,129,0.9),rgba(15,23,42,0.95))" : "rgba(15,23,42,0.58)"}`,
            onClick: () => {
              if (u.settings?.narration_enabled === false) return;
              if (d.discovered) K().speak(`${d.name}! ${d.fact}`);
              else K().speak(`Keep exploring ${d.worldTitle} to discover this mystery wonder!`);
            },
          },
            el("div", { style: `font-size:44px;filter:${d.discovered ? "none" : "grayscale(1) brightness(0.35)"}` }, d.discovered ? d.icon : "❔"),
            el("div", { style: "font-size:15px;font-weight:900;color:" + (d.discovered ? "#FEF08A" : "#94A3B8") }, d.discovered ? d.name : "Undiscovered Wonder"),
            el("div", { style: "font-size:11px;color:#CBD5E1;line-height:1.35" }, d.discovered ? d.fact : `Explore ${d.worldTitle} to find it!`),
            d.discovered ? el("div", { style: "font-size:11px;font-weight:800;color:#67E8F9;margin-top:auto" }, "🔊 Tap to Hear Fact") : null
          ))
        ));
      } else if (tab === "achievements") {
        const achs = u.achievements || [];
        panel.appendChild(head(`🏆 MY ACHIEVEMENTS · ★ ${u.star_balance || 0} Stars`, "#FEF08A", [
          el("button", { type: "button", class: "pill-btn amber", onClick: () => K().navigate("challenges") }, "Open Challenges & Rewards"),
        ]));
        panel.appendChild(el("div", { class: "scroll-grid", style: "grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:10px" },
          ...achs.map((a) => {
            const pct = Math.min(100, Math.round(((a.progress || 0) / Math.max(1, a.target || 1)) * 100));
            return el("div", {
              class: "media-card",
              style: `height:auto;min-height:168px;padding:14px;gap:6px;align-items:center;text-align:center;justify-content:center;border:2px solid ${a.unlocked ? "#FACC15" : "rgba(148,163,184,0.3)"};background:${a.unlocked ? "linear-gradient(155deg,rgba(120,53,15,0.72),rgba(15,23,42,0.95))" : "rgba(15,23,42,0.68)"}`,
            },
              el("div", { style: `font-size:40px;opacity:${a.unlocked ? 1 : 0.45}` }, a.icon || "🏅"),
              el("div", { style: "font-size:16px;font-weight:900;color:" + (a.unlocked ? "#FEF08A" : "#E2E8F0") }, a.title),
              el("div", { style: "font-size:12px;color:#CBD5F5" }, a.description),
              el("div", { style: "width:100%;height:8px;border-radius:4px;background:rgba(255,255,255,0.12);overflow:hidden;margin-top:4px" },
                el("div", { style: `width:${pct}%;height:100%;background:${a.unlocked ? "#4ADE80" : "#38BDF8"}` })
              ),
              el("div", { style: "font-size:11px;font-weight:800;color:" + (a.unlocked ? "#4ADE80" : "#93C5FD") }, a.unlocked ? `✓ UNLOCKED (+${a.bonus_stars || 0} ★)` : `${a.progress || 0} / ${a.target || 1}`)
            );
          })
        ));
      }

      stage.appendChild(panel);
    }

    K().loadUniverse().then(draw).catch(() => {
      if (active) K().navigate("saved");
    });
    return () => { active = false; };
  }

  window.KidsWeb.register("mystuff", renderUniverse);
})();
