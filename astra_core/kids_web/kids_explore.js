/* ASTRA-KIDS Web — EXPLORE: 5 Interactive Connected Adventure Worlds!
 * 1. 🚀 Galactic Expeditions (Custom Rocket flight + atmospheric entry + planetary landing!)
 * 2. 🦖 Jurassic Expedition (Custom Cyber Dino companion + interactive finger-brush fossil excavation!)
 * 3. 🤿 Deep Sea Explorer (Customizable submarine + sonar pulse + bioluminescent trench!)
 * 4. 🏔️ Extreme Terrain (Custom Bugatti/Monster Truck + 5 biomes + suspension + jumps + weather!)
 * 5. 💎 Crystal Caverns (Sweeping flashlight beam + interactive gem mining + virtual museum!)
 */
(() => {
  "use strict";
  const K = () => window.KidsWeb;

  function playExploreSfx(kind, enabled = true) {
    if (!enabled) return;
    try {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;
      if (!window._kidsExploreAC) window._kidsExploreAC = new AC();
      const ac = window._kidsExploreAC;
      if (ac.state === "suspended") ac.resume().catch(() => {});
      const now = ac.currentTime;
      const o = ac.createOscillator(), g = ac.createGain();
      if (kind === "sonar") {
        o.type = "sine"; o.frequency.setValueAtTime(1040, now); o.frequency.exponentialRampToValueAtTime(620, now + 0.55);
        g.gain.setValueAtTime(0.18, now); g.gain.exponentialRampToValueAtTime(0.001, now + 0.58);
        o.connect(g); g.connect(ac.destination); o.start(now); o.stop(now + 0.60);
      } else if (kind === "discover") {
        o.type = "triangle"; o.frequency.setValueAtTime(523, now); o.frequency.setValueAtTime(659, now + 0.09); o.frequency.setValueAtTime(784, now + 0.18); o.frequency.setValueAtTime(1046, now + 0.27);
        g.gain.setValueAtTime(0.18, now); g.gain.exponentialRampToValueAtTime(0.001, now + 0.45);
        o.connect(g); g.connect(ac.destination); o.start(now); o.stop(now + 0.47);
      } else if (kind === "dig") {
        o.type = "triangle"; o.frequency.setValueAtTime(260 + Math.random() * 140, now); o.frequency.exponentialRampToValueAtTime(110, now + 0.07);
        g.gain.setValueAtTime(0.14, now); g.gain.exponentialRampToValueAtTime(0.001, now + 0.08);
        o.connect(g); g.connect(ac.destination); o.start(now); o.stop(now + 0.09);
      } else if (kind === "boost") {
        o.type = "sawtooth"; o.frequency.setValueAtTime(120, now); o.frequency.exponentialRampToValueAtTime(340, now + 0.28);
        g.gain.setValueAtTime(0.14, now); g.gain.exponentialRampToValueAtTime(0.001, now + 0.30);
        o.connect(g); g.connect(ac.destination); o.start(now); o.stop(now + 0.32);
      }
    } catch (_) {}
  }

  function renderExplore(stage) {
    const el = K().el;
    let activeWorld = null;
    let selectedCreationId = "";
    let activeMissionId = "";
    let paused = false;
    let rafId = 0;
    let cleanupFns = [];

    const stopLoop = () => {
      cancelAnimationFrame(rafId);
      rafId = 0;
      cleanupFns.forEach((fn) => { try { fn(); } catch (_) {} });
      cleanupFns = [];
    };

    const uniState = () => K().state.universe || { worlds: [], creations: [], settings: { narration_enabled: true, sfx_enabled: true, reduced_motion: false, difficulty: "normal" } };
    const cfg = () => uniState().settings || { narration_enabled: true, sfx_enabled: true, reduced_motion: false, difficulty: "normal" };
    const narrate = (txt) => { if (cfg().narration_enabled !== false && txt) K().speak(txt); };

    const getWorld = (wid) => (uniState().worlds || []).find((w) => w.id === wid) || null;
    const creationsByKinds = (kinds) => (uniState().creations || []).filter((c) => kinds.includes(c.kind));
    const pickCreation = (kinds) => {
      const list = creationsByKinds(kinds);
      if (selectedCreationId) {
        const hit = list.find((c) => c.id === selectedCreationId);
        if (hit) return hit;
      }
      return list[0] || null;
    };

    async function collectDiscovery(worldId, item, onCollected) {
      if (item.pending || item.discovered || performance.now() < (item.retryAt || 0)) return;
      item.pending = true;
      try {
        const res = await K().api("/kids-api/universe/discover", { method: "POST", body: { world: worldId, item_id: item.id } });
        if (!active || activeWorld !== worldId) return;
        playExploreSfx("discover", cfg().sfx_enabled !== false);
        item.discovered = true;
        K().toast(`${item.icon} Discovered: ${item.name}!`, 3800);
        narrate(`${item.name}! ${item.fact}`);
        if (res.new_achievements && res.new_achievements.length) {
          for (const a of res.new_achievements) K().toast(`🏆 Achievement Unlocked: ${a.title}! (+${a.bonus_stars} ★)`, 4200);
        }
        if (res.award?.is_new) {
          const m = res.award.mission;
          K().toast(`🎯 Mission Complete: ${m.title}! (+${res.award.stars_awarded} ★)`, 4200);
        }
        K().loadUniverse().catch(() => {});
        if (onCollected) onCollected(item);
      } catch (_) {
        item.retryAt = performance.now() + 5000;
        if (active) K().toast("Progress could not be saved. Please try again.");
      } finally { item.pending = false; }
    }

    function renderHub() {
      stopLoop();
      stage.textContent = "";
      const u = uniState();
      const worlds = u.worlds || [];
      const panel = el("div", { class: "kids-panel" });
      panel.appendChild(el("div", { class: "panel-head" },
        el("h2", { class: "panel-title", style: "color:#93C5FD" }, "🧭 EXPLORE — ADVENTURE WORLDS"),
        el("div", { style: "flex:1" }),
        el("span", { class: "pill-btn active", style: "min-height:38px;font-size:13px" }, `🏛️ ${u.stats?.total_discoveries || 0} / ${u.stats?.total_catalog_discoveries || 40} Discoveries`),
        el("button", { type: "button", class: "pill-btn purple active", style: "min-height:38px;font-size:13px", onClick: () => K().launchExperience({ type: "open_universe", tab: "discoveries" }) }, "🏛️ My Museum")
      ));

      if (!worlds.length) {
        panel.appendChild(el("div", { style: "flex:1;display:grid;place-items:center;text-align:center;color:#CBD5F5;font-size:18px" }, "Explore worlds are paused."));
        stage.appendChild(panel);
        return;
      }

      panel.appendChild(el("div", { class: "scroll-grid", style: "grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:12px" },
        ...worlds.map((w) => {
          const pct = Math.round(((w.discovered_count || 0) / Math.max(1, (w.discoveries || []).length)) * 100);
          return el("button", {
            type: "button", class: "media-card",
            style: `min-height:200px;background:linear-gradient(155deg,${w.color1},${w.color2});border:2.2px solid ${w.rim};align-items:center;justify-content:center;text-align:center;gap:6px;padding:16px`,
            onClick: () => {
              activeWorld = w.id;
              activeMissionId = (w.missions || []).find((m) => !m.completed)?.id || "";
              paused = false;
              K().api("/kids-api/universe/progress", { method: "POST", body: { world: w.id } }).catch(() => {});
              renderWorld();
            },
          },
            el("div", { style: "font-size:52px;line-height:1" }, w.icon),
            el("div", { style: "font-size:20px;font-weight:900" }, w.title),
            el("div", { style: "font-size:12px;color:#E2E8F0;line-height:1.35" }, w.subtitle),
            el("div", { style: "margin-top:4px;font-size:12px;font-weight:900;color:#FEF08A" }, `★ ${w.discovered_count || 0}/${(w.discoveries || []).length} Found (${pct}%) · 🎯 ${w.completed_missions_count || 0}/${(w.missions || []).length} Missions`)
          );
        })
      ));
      stage.appendChild(panel);
    }

    function renderWorld() {
      stopLoop();
      stage.textContent = "";
      const wobj = getWorld(activeWorld);
      if (!wobj) { activeWorld = null; renderHub(); return; }
      const panel = el("div", { class: "kids-panel", style: "gap:8px" });

      // Mission banner & creation picker strip
      const compat = creationsByKinds(wobj.compatible_kinds || []);
      const curCreation = pickCreation(wobj.compatible_kinds || []);
      const activeMission = (wobj.missions || []).find((m) => m.id === activeMissionId) || null;

      const missionPill = el("button", {
        type: "button", class: "pill-btn amber", style: "min-height:38px;padding:4px 14px;font-size:13px",
        onClick: () => {
          const ms = wobj.missions || [];
          if (!ms.length) return;
          const idx = ms.findIndex((m) => m.id === activeMissionId);
          const next = idx < 0 ? ms[0] : (idx + 1 < ms.length ? ms[idx + 1] : null);
          activeMissionId = next ? next.id : "";
          if (next) narrate(`Mission: ${next.title}. ${next.goal}`);
          else narrate("Free Explore mode! Go anywhere you like!");
          renderWorld();
        },
      }, activeMission ? `🎯 ${activeMission.title}${activeMission.completed ? " ✓" : ""}` : "🧭 Free Explore (Tap for Mission)");

      const pauseOverlay = el("div", {
        style: "position:absolute;inset:0;z-index:20;background:rgba(6,10,26,0.86);display:none;flex-direction:column;align-items:center;justify-content:center;gap:14px;text-align:center;padding:20px",
      },
        el("h2", { style: "margin:0;font-size:28px;color:#FEF08A" }, `⏸ ${wobj.title} Paused`),
        activeMission ? el("p", { style: "margin:0;max-width:440px;color:#BAE6FD;font-size:16px" }, `Current Mission: ${activeMission.goal}`) : null,
        el("div", { style: "display:flex;gap:12px;flex-wrap:wrap;justify-content:center" },
          el("button", { type: "button", class: "pill-btn green", style: "min-height:52px;font-size:18px", onClick: () => { paused = false; pauseOverlay.style.display = "none"; } }, "▶ Resume Adventure"),
          el("button", { type: "button", class: "pill-btn red active", style: "min-height:52px;font-size:18px", onClick: () => { activeWorld = null; renderHub(); } }, "← Exit to Explore Hub")
        )
      );

      const header = el("div", { class: "panel-head", style: "gap:6px" },
        el("button", { type: "button", class: "pill-btn", style: "min-height:38px;padding:4px 12px;font-size:13px", onClick: () => { activeWorld = null; renderHub(); } }, "← Worlds"),
        el("h2", { class: "panel-title", style: `color:${wobj.rim};font-size:19px` }, `${wobj.icon} ${wobj.title}`),
        missionPill,
        el("div", { style: "flex:1" }),
        compat.length ? el("button", {
          type: "button", class: "pill-btn purple active", style: "min-height:38px;padding:4px 12px;font-size:13px",
          onClick: () => {
            const idx = compat.findIndex((c) => c.id === (curCreation ? curCreation.id : ""));
            selectedCreationId = compat[(idx + 1) % compat.length].id;
            K().toast(`Switched to: ${compat[(idx + 1) % compat.length].name}!`);
            renderWorld();
          },
        }, `✨ ${curCreation ? curCreation.name : "Custom"} ↻`) : null,
        el("button", { type: "button", class: "pill-btn", style: "min-height:38px;padding:4px 12px;font-size:13px", onClick: () => { paused = !paused; pauseOverlay.style.display = paused ? "flex" : "none"; } }, "⏸ Pause")
      );
      panel.appendChild(header);

      const factBar = el("div", { style: "padding:8px 14px;border-radius:14px;background:rgba(14,165,233,0.18);border:1.5px solid rgba(56,189,248,0.45);font-size:14px;font-weight:800;color:#E0F2FE;display:flex;align-items:center;gap:10px;flex-shrink:0" },
        el("span", { style: "flex:1" }, activeMission ? `🎯 ${activeMission.goal}` : `✨ Tap or drag to explore ${wobj.title}! Discover all ${(wobj.discoveries || []).length} wonders!`)
      );
      const setFact = (txt) => { factBar.firstChild.textContent = txt; };
      panel.appendChild(factBar);

      const wrap = el("div", { class: "canvas-stage", style: "position:relative;flex:1;min-height:0;overflow:hidden" });
      const canvas = el("canvas", { style: "touch-action:none;width:100%;height:100%;display:block" });
      wrap.appendChild(canvas);
      wrap.appendChild(pauseOverlay);
      panel.appendChild(wrap);

      const controlsBar = el("div", { style: "display:flex;gap:10px;flex-shrink:0;flex-wrap:wrap;align-items:center" });
      panel.appendChild(controlsBar);
      stage.appendChild(panel);

      // Mount the specific playable world engine!
      if (activeWorld === "galactic") mountGalactic(wobj, curCreation, canvas, controlsBar, setFact);
      else if (activeWorld === "jurassic") mountJurassic(wobj, curCreation, canvas, controlsBar, setFact);
      else if (activeWorld === "deep_sea") mountDeepSea(wobj, canvas, controlsBar, setFact);
      else if (activeWorld === "extreme_terrain") mountExtremeTerrain(wobj, curCreation, canvas, controlsBar, setFact);
      else mountCrystalCaverns(wobj, curCreation, canvas, controlsBar, setFact);
    }

    // ==================== WORLD 1: GALACTIC EXPEDITIONS ====================
    function mountGalactic(wobj, rocketCreation, canvas, bar, setFact) {
      const rp = (rocketCreation && rocketCreation.params) || { nose: "pointed", boosters: "twin", body: "#E2E8F0", accent: "#EF4444", flame: "cyan" };
      const nodes = (wobj.discoveries || []).map((d, i) => ({
        ...d,
        nx: 0.14 + ((i * 0.23 + 0.08) % 0.76),
        ny: 0.20 + (i % 3) * 0.27,
        r: 28 + (i % 3) * 8,
        col: ["#EF4444", "#FDE047", "#38BDF8", "#F97316", "#FBBF24", "#67E8F9", "#CBD5E1", "#C084FC"][i % 8],
      }));
      const destination = pend?.target && nodes.find(n => n.id.startsWith("gal_" + pend.target));
      let mode = "space"; // launch | space | surface
      let launchY = 0, rx = 140, ry = 180, tx = 140, ty = 180, tick = 0, landedNode = null, roverX = 120, roverTarget = 120, dragging = false;
      let sparks = [];

      const landBtn = el("button", {
        type: "button", class: "pill-btn green", style: "flex:1;min-height:50px;font-size:17px",
        onClick: () => {
          if (mode === "surface") {
            mode = "space"; landedNode = null; playExploreSfx("boost", cfg().sfx_enabled !== false);
            narrate("Blasting back into deep space!");
            landBtn.textContent = "🛬 Fly Near a Planet to Land";
            return;
          }
          const distance = n => Math.hypot(n.nx * canvas.width - rx, n.ny * canvas.height - ry);
          const near = [...nodes].sort((a,b)=>distance(a)-distance(b)).find(n=>distance(n)<n.r+68);
          if (near) {
            mode = "surface"; landedNode = near; roverX = 120; roverTarget = 120;
            playExploreSfx("boost", cfg().sfx_enabled !== false);
            narrate(`Entering atmosphere! Touching down on ${near.name}! Drive to the glowing beacon to scan it!`);
            setFact(`🛬 Landed on ${near.name}! Drag or tap the surface to drive your rover to the glowing mineral!`);
            landBtn.textContent = "🚀 Blast Off to Space";
          } else {
            narrate("Fly closer to a glowing planet first!");
          }
        },
      }, "🛬 Fly Near a Planet to Land");
      const boostBtn = el("button", {
        type: "button", class: "pill-btn active", style: "min-height:50px;font-size:16px",
        onClick: () => {
          playExploreSfx("boost", cfg().sfx_enabled !== false);
          for (let i = 0; i < 16; i++) sparks.push({ x: rx, y: ry, vx: (Math.random() - 0.5) * 9, vy: (Math.random() - 0.5) * 9, r: 5, col: "#38BDF8", life: 22 });
        },
      }, "🔥 Warp Boost");
      bar.appendChild(landBtn); bar.appendChild(boostBtn);

      const movePtr = (cx, cy) => {
        const r = canvas.getBoundingClientRect();
        const x = cx - r.left, y = cy - r.top;
        if (mode === "surface") roverTarget = Math.max(40, Math.min(r.width - 40, x));
        else { tx = Math.max(36, Math.min(r.width - 36, x)); ty = Math.max(36, Math.min(r.height - 36, y)); }
      };
      canvas.addEventListener("touchstart", (e) => { e.preventDefault(); dragging = true; if (e.touches[0]) movePtr(e.touches[0].clientX, e.touches[0].clientY); }, { passive: false });
      canvas.addEventListener("touchmove", (e) => { e.preventDefault(); if (e.touches[0]) movePtr(e.touches[0].clientX, e.touches[0].clientY); }, { passive: false });
      canvas.addEventListener("mousedown", (e) => { dragging = true; movePtr(e.clientX, e.clientY); });
      canvas.addEventListener("mousemove", (e) => { if (dragging) movePtr(e.clientX, e.clientY); });
      const onUp = () => { dragging = false; };
      window.addEventListener("mouseup", onUp);
      cleanupFns.push(() => window.removeEventListener("mouseup", onUp));

      const loop = () => {
        if (!paused) {
          const w = Math.max(320, canvas.clientWidth || 760), h = Math.max(240, canvas.clientHeight || 380);
          if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
          const ctx = canvas.getContext("2d");
          if (tick === 0 && destination) { tx = destination.nx * w; ty = destination.ny * h; }
          tick++;

          if (mode === "surface" && landedNode) {
            // Planetary Surface Exploration!
            const sky = ctx.createLinearGradient(0, 0, 0, h);
            sky.addColorStop(0, "#040718"); sky.addColorStop(0.62, landedNode.col); sky.addColorStop(1, "#1E293B");
            ctx.fillStyle = sky; ctx.fillRect(0, 0, w, h);
            const gY = h * 0.72;
            ctx.fillStyle = "rgba(15,23,42,0.75)";
            ctx.beginPath(); ctx.moveTo(0, gY);
            for (let x = 0; x <= w; x += 60) ctx.lineTo(x, gY - Math.sin(x * 0.02 + landedNode.r) * 18);
            ctx.lineTo(w, h); ctx.lineTo(0, h); ctx.closePath(); ctx.fill();

            roverX += (roverTarget - roverX) * 0.14;
            const beaconX = w * 0.76, beaconY = gY - 22;
            // Parked custom rocket on left
            ctx.save(); ctx.translate(74, gY - 46); ctx.scale(0.55, 0.55);
            ctx.fillStyle = rp.body || "#E2E8F0"; ctx.fillRect(-28, -42, 56, 86);
            ctx.fillStyle = rp.accent || "#EF4444"; ctx.beginPath(); ctx.moveTo(-28, -42); ctx.lineTo(0, -90); ctx.lineTo(28, -42); ctx.closePath(); ctx.fill();
            ctx.restore();

            // Glowing Discovery Beacon
            ctx.fillStyle = landedNode.discovered ? "rgba(74,222,128,0.28)" : "rgba(250,204,21,0.34)";
            ctx.beginPath(); ctx.arc(beaconX, beaconY, 34 + Math.sin(tick * 0.15) * 6, 0, Math.PI * 2); ctx.fill();
            ctx.font = "38px system-ui"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
            ctx.fillText(landedNode.icon, beaconX, beaconY);

            // Space Rover
            ctx.save(); ctx.translate(roverX, gY - 18);
            ctx.fillStyle = "#38BDF8"; ctx.beginPath(); ctx.roundRect(-28, -22, 56, 26, 8); ctx.fill();
            ctx.fillStyle = "#FEF08A"; ctx.fillRect(10, -16, 14, 12);
            ctx.fillStyle = "#0F172A"; ctx.beginPath(); ctx.arc(-16, 8, 10, 0, Math.PI * 2); ctx.arc(16, 8, 10, 0, Math.PI * 2); ctx.fill();
            ctx.restore();

            if (!landedNode.discovered && Math.abs(roverX - beaconX) < 52) {
              collectDiscovery("galactic", landedNode, (it) => setFact(`✨ ${it.icon} ${it.name}: ${it.fact}`));
            }
          } else {
            // Deep Space Flight
            ctx.fillStyle = "#05091D"; ctx.fillRect(0, 0, w, h);
            ctx.fillStyle = "#FFFFFF";
            for (let s = 0; s < 55; s++) {
              ctx.globalAlpha = 0.35 + 0.65 * Math.abs(Math.sin(tick * 0.04 + s));
              ctx.beginPath(); ctx.arc((s * 97) % w, (s * 53) % h, (s % 2) + 1, 0, Math.PI * 2); ctx.fill();
            }
            ctx.globalAlpha = 1;

            rx += (tx - rx) * 0.14; ry += (ty - ry) * 0.14;
            let nearNode = null;
            for (const n of nodes) {
              const px = n.nx * w, py = n.ny * h;
              ctx.fillStyle = n.col; ctx.beginPath(); ctx.arc(px, py, n.r, 0, Math.PI * 2); ctx.fill();
              if (n.id === "gal_saturn_rings") {
                ctx.strokeStyle = "#FEF08A"; ctx.lineWidth = 4; ctx.beginPath(); ctx.ellipse(px, py, n.r * 1.85, n.r * 0.45, -0.3, 0, Math.PI * 2); ctx.stroke();
              }
              ctx.strokeStyle = n.discovered ? "#4ADE80" : "#FFFFFF"; ctx.lineWidth = n.discovered ? 3.5 : 1.8; ctx.stroke();
              ctx.fillStyle = "#FFFFFF"; ctx.font = "900 12px system-ui"; ctx.textAlign = "center";
              ctx.fillText((n.discovered ? "✓ " : "") + n.name.split(" ")[0], px, py + n.r + 14);
              if (Math.hypot(px - rx, py - ry) < n.r + 64) nearNode = n;
            }
            landBtn.textContent = nearNode ? `🛬 LAND ON ${nearNode.name.toUpperCase()}!` : "🛬 Fly Near a Planet to Land";

            // Draw Jensen's Custom Rocket!
            const ang = Math.atan2(ty - ry, tx - rx);
            ctx.save(); ctx.translate(rx, ry); ctx.rotate(Math.hypot(tx - rx, ty - ry) > 6 ? ang + Math.PI / 2 : 0);
            ctx.fillStyle = rp.flame === "cyan" ? "#38BDF8" : rp.flame === "rainbow" ? "#EC4899" : "#F97316";
            ctx.beginPath(); ctx.moveTo(-10, 24); ctx.lineTo(0, 44 + Math.random() * 14); ctx.lineTo(10, 24); ctx.closePath(); ctx.fill();
            if (rp.boosters && rp.boosters !== "none") {
              ctx.fillStyle = "#CBD5E1"; ctx.fillRect(-24, 0, 9, 26); ctx.fillRect(15, 0, 9, 26);
            }
            ctx.fillStyle = rp.body || "#E2E8F0"; ctx.fillRect(-14, -18, 28, 42);
            ctx.fillStyle = rp.accent || "#EF4444"; ctx.beginPath(); ctx.moveTo(-14, -18); ctx.lineTo(0, -40); ctx.lineTo(14, -18); ctx.closePath(); ctx.fill();
            ctx.fillStyle = "#38BDF8"; ctx.beginPath(); ctx.arc(0, -2, 7, 0, Math.PI * 2); ctx.fill();
            ctx.restore();
          }

          sparks = sparks.filter((p) => { p.x += p.vx; p.y += p.vy; p.life--; ctx.fillStyle = p.col; ctx.globalAlpha = p.life / 22; ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2); ctx.fill(); ctx.globalAlpha = 1; return p.life > 0; });
        }
        rafId = requestAnimationFrame(loop);
      };
      rafId = requestAnimationFrame(loop);
    }

    // ==================== WORLD 2: JURASSIC EXPEDITION ====================
    function mountJurassic(wobj, dinoCreation, canvas, bar, setFact) {
      const dp = (dinoCreation && dinoCreation.params) || { color: "#22C55E", accent: "#FACC15", backMod: "wings", gear: "shades" };
      const sites = (wobj.discoveries || []).map((d, i) => ({
        ...d,
        nx: 0.12 + (i * 0.115) % 0.80,
        ny: 0.56 + (i % 2) * 0.20,
        digLeft: d.discovered ? 0 : 100,
      }));
      let px = 140, py = 260, tx = 140, ty = 260, digSite = null, roarT = 0, tick = 0, dust = [], dragging = false;

      const roarBtn = el("button", {
        type: "button", class: "pill-btn red active", style: "min-height:50px;font-size:16px",
        onClick: () => { roarT = 32; playExploreSfx("boost", cfg().sfx_enabled !== false); narrate("Roooaaar! Your cyber dino is exploring the jungle!"); },
      }, "🔥 Dino Roar!");
      const digHint = el("span", { style: "font-size:14px;font-weight:800;color:#FEF08A;flex:1" }, "⛏️ Walk your Dino to glowing golden mounds & swipe to excavate fossils!");
      bar.appendChild(roarBtn); bar.appendChild(digHint);

      const handlePtr = (cx, cy) => {
        const r = canvas.getBoundingClientRect();
        const x = cx - r.left, y = cy - r.top;
        tx = Math.max(40, Math.min(r.width - 40, x));
        ty = Math.max(r.height * 0.45, Math.min(r.height - 36, y));
        for (const s of sites) {
          if (s.digLeft > 0 && Math.hypot(s.nx * r.width - x, s.ny * r.height - y) < 48) {
            digSite = s;
            s.digLeft = Math.max(0, s.digLeft - 14);
            playExploreSfx("dig", cfg().sfx_enabled !== false);
            for (let i = 0; i < 4; i++) dust.push({ x: s.nx * canvas.width, y: s.ny * canvas.height, vx: (Math.random() - 0.5) * 7, vy: -2 - Math.random() * 5, r: 6, life: 18 });
            digHint.textContent = s.digLeft > 0 ? `⛏️ Excavating ${s.name}: ${100 - s.digLeft}% brushed!` : `✨ Uncovered ${s.name}!`;
            if (s.digLeft === 0 && !s.discovered) {
              collectDiscovery("jurassic", s, (it) => setFact(`🦖 ${it.icon} ${it.name}: ${it.fact}`));
            }
          }
        }
      };
      canvas.addEventListener("touchstart", (e) => { e.preventDefault(); dragging = true; if (e.touches[0]) handlePtr(e.touches[0].clientX, e.touches[0].clientY); }, { passive: false });
      canvas.addEventListener("touchmove", (e) => { e.preventDefault(); if (e.touches[0]) handlePtr(e.touches[0].clientX, e.touches[0].clientY); }, { passive: false });
      canvas.addEventListener("mousedown", (e) => { dragging = true; handlePtr(e.clientX, e.clientY); });
      canvas.addEventListener("mousemove", (e) => { if (dragging) handlePtr(e.clientX, e.clientY); });
      const onUp = () => { dragging = false; };
      window.addEventListener("mouseup", onUp);
      cleanupFns.push(() => window.removeEventListener("mouseup", onUp));

      const loop = () => {
        if (!paused) {
          const w = Math.max(320, canvas.clientWidth || 760), h = Math.max(240, canvas.clientHeight || 380);
          if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
          const ctx = canvas.getContext("2d");
          tick++; if (roarT > 0) roarT--;
          px += (tx - px) * 0.14; py += (ty - py) * 0.14;

          const sky = ctx.createLinearGradient(0, 0, 0, h);
          sky.addColorStop(0, "#0B1120"); sky.addColorStop(0.45, "#1E1B4B"); sky.addColorStop(0.55, "#166534"); sky.addColorStop(1, "#052E16");
          ctx.fillStyle = sky; ctx.fillRect(0, 0, w, h);
          // Erupting volcano silhouette
          ctx.fillStyle = "#1E1B4B"; ctx.beginPath(); ctx.moveTo(w * 0.62, h * 0.52); ctx.lineTo(w * 0.78, h * 0.12); ctx.lineTo(w * 0.84, h * 0.12); ctx.lineTo(w, h * 0.52); ctx.closePath(); ctx.fill();
          ctx.fillStyle = "#F97316"; ctx.beginPath(); ctx.arc(w * 0.81, h * 0.12, 16 + Math.sin(tick * 0.15) * 4, 0, Math.PI * 2); ctx.fill();

          // Fossil dig mounds & wild dinos
          for (const s of sites) {
            const sx = s.nx * w, sy = s.ny * h;
            ctx.fillStyle = s.discovered ? "rgba(74,222,128,0.28)" : "rgba(250,204,21,0.26)";
            ctx.beginPath(); ctx.arc(sx, sy, 30, 0, Math.PI * 2); ctx.fill();
            if (!s.discovered) {
              ctx.fillStyle = "#92400E"; ctx.beginPath(); ctx.ellipse(sx, sy + 6, 26, 16, 0, 0, Math.PI * 2); ctx.fill();
              ctx.strokeStyle = "#FDE047"; ctx.lineWidth = 2; ctx.stroke();
              ctx.fillStyle = "#FEF08A"; ctx.font = "900 11px system-ui"; ctx.textAlign = "center";
              ctx.fillText(s.digLeft < 100 ? `⛏️ ${100 - s.digLeft}%` : "⛏️ DIG!", sx, sy - 14);
            } else {
              ctx.font = "30px system-ui"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
              ctx.fillText(s.icon, sx, sy);
            }
          }

          // Jensen's Custom Cyber Dino Companion!
          ctx.save(); ctx.translate(px, py);
          if (tx < px - 4) ctx.scale(-1, 1);
          if (dp.backMod === "wings") {
            ctx.fillStyle = dp.accent || "#FACC15"; ctx.beginPath(); ctx.moveTo(-10, -10); ctx.lineTo(-42, -40 + Math.sin(tick * 0.2) * 8); ctx.lineTo(2, -24); ctx.closePath(); ctx.fill();
          }
          ctx.fillStyle = dp.color || "#22C55E"; ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 2;
          ctx.beginPath(); ctx.ellipse(0, 0, 28, 18, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
          ctx.beginPath(); ctx.roundRect(14, -30, 28, 22, 8); ctx.fill(); ctx.stroke();
          if (dp.gear === "shades") { ctx.fillStyle = "#38BDF8"; ctx.fillRect(24, -24, 14, 6); }
          if (roarT > 0) {
            ctx.fillStyle = "#F97316"; ctx.beginPath(); ctx.moveTo(42, -18); ctx.lineTo(110, -34); ctx.lineTo(110, -2); ctx.closePath(); ctx.fill();
          }
          ctx.restore();

          dust = dust.filter((p) => { p.x += p.vx; p.y += p.vy; p.life--; ctx.fillStyle = "#D97706"; ctx.globalAlpha = p.life / 18; ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2); ctx.fill(); ctx.globalAlpha = 1; return p.life > 0; });
        }
        rafId = requestAnimationFrame(loop);
      };
      rafId = requestAnimationFrame(loop);
    }

    // ==================== WORLD 3: DEEP SEA EXPLORER ====================
    function mountDeepSea(wobj, canvas, bar, setFact) {
      const subCfg = Object.assign({ hull: "#FACC15", light: "#38BDF8" }, wobj.progress?.sub_config || {});
      const targets = (wobj.discoveries || []).map((d, i) => ({
        ...d,
        nx: 0.14 + ((i * 0.21 + 0.05) % 0.76),
        ny: 0.18 + Math.floor(i / 2) * 0.21,
        revealed: d.discovered,
      }));
      let sx = 140, sy = 140, tx = 140, ty = 140, sonarR = 0, tick = 0, dragging = false;
      const bubbles = Array.from({ length: 24 }, (_, i) => ({ x: Math.random() * 800, y: Math.random() * 400, r: 3 + (i % 5) }));

      const sonarBtn = el("button", {
        type: "button", class: "pill-btn active", style: "min-height:50px;font-size:17px",
        onClick: () => {
          sonarR = 14;
          playExploreSfx("sonar", cfg().sfx_enabled !== false);
          for (const t of targets) {
            if (Math.hypot(t.nx * canvas.width - sx, t.ny * canvas.height - sy) < 260) t.revealed = true;
          }
        },
      }, "📡 SONAR PULSE!");
      bar.appendChild(sonarBtn);
      bar.appendChild(el("span", { style: "font-size:12px;font-weight:900;color:#BAE6FD" }, "SUB COLOR:"));
      ["#FACC15", "#EF4444", "#38BDF8", "#A855F7", "#22C55E"].forEach((c) => {
        bar.appendChild(el("button", {
          type: "button", class: `swatch-dot${subCfg.hull === c ? " active" : ""}`, style: `background:${c}`,
          onClick: () => {
            subCfg.hull = c;
            K().api("/kids-api/universe/progress", { method: "POST", body: { world: "deep_sea", sub_config: subCfg } }).catch(() => {});
          },
        }));
      });

      const movePtr = (cx, cy) => { const r = canvas.getBoundingClientRect(); tx = Math.max(40, Math.min(r.width - 40, cx - r.left)); ty = Math.max(36, Math.min(r.height - 36, cy - r.top)); };
      canvas.addEventListener("touchstart", (e) => { e.preventDefault(); dragging = true; if (e.touches[0]) movePtr(e.touches[0].clientX, e.touches[0].clientY); }, { passive: false });
      canvas.addEventListener("touchmove", (e) => { e.preventDefault(); if (e.touches[0]) movePtr(e.touches[0].clientX, e.touches[0].clientY); }, { passive: false });
      canvas.addEventListener("mousedown", (e) => { dragging = true; movePtr(e.clientX, e.clientY); });
      canvas.addEventListener("mousemove", (e) => { if (dragging) movePtr(e.clientX, e.clientY); });
      const onUp = () => { dragging = false; };
      window.addEventListener("mouseup", onUp);
      cleanupFns.push(() => window.removeEventListener("mouseup", onUp));

      const loop = () => {
        if (!paused) {
          const w = Math.max(320, canvas.clientWidth || 760), h = Math.max(240, canvas.clientHeight || 380);
          if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
          const ctx = canvas.getContext("2d");
          tick++;
          sx += (tx - sx) * 0.13; sy += (ty - sy) * 0.13;

          const sea = ctx.createLinearGradient(0, 0, 0, h);
          sea.addColorStop(0, "#0284C7"); sea.addColorStop(0.45, "#0C4A6E"); sea.addColorStop(0.75, "#082F49"); sea.addColorStop(1, "#020617");
          ctx.fillStyle = sea; ctx.fillRect(0, 0, w, h);

          // Bubbles
          ctx.strokeStyle = "rgba(186,230,253,0.45)"; ctx.lineWidth = 1.5;
          for (const b of bubbles) {
            b.y -= 1.1; if (b.y < 0) { b.y = h; b.x = Math.random() * w; }
            ctx.beginPath(); ctx.arc(b.x, b.y, b.r, 0, Math.PI * 2); ctx.stroke();
          }

          // Submarine headlight cone
          const dir = tx < sx - 4 ? -1 : 1;
          ctx.fillStyle = "rgba(186,230,253,0.22)";
          ctx.beginPath(); ctx.moveTo(sx + dir * 28, sy); ctx.lineTo(sx + dir * 210, sy - 64); ctx.lineTo(sx + dir * 210, sy + 64); ctx.closePath(); ctx.fill();

          // Sonar Ring
          if (sonarR > 0) {
            sonarR += 8;
            ctx.strokeStyle = "#38BDF8"; ctx.lineWidth = 3.5; ctx.globalAlpha = Math.max(0, 1 - sonarR / 280);
            ctx.beginPath(); ctx.arc(sx, sy, sonarR, 0, Math.PI * 2); ctx.stroke();
            ctx.globalAlpha = 1;
            if (sonarR > 280) sonarR = 0;
          }

          // Ocean Discoveries
          for (const t of targets) {
            const x = t.nx * w, y = t.ny * h;
            const dist = Math.hypot(x - sx, y - sy);
            if (dist < 130) t.revealed = true;
            if (t.revealed || t.discovered) {
              ctx.fillStyle = t.discovered ? "rgba(74,222,128,0.26)" : "rgba(56,189,248,0.28)";
              ctx.beginPath(); ctx.arc(x, y, 26, 0, Math.PI * 2); ctx.fill();
              ctx.font = "30px system-ui"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
              ctx.fillText(t.icon, x, y);
              if (!t.discovered && dist < 48) {
                collectDiscovery("deep_sea", t, (it) => setFact(`🤿 ${it.icon} ${it.name}: ${it.fact}`));
              }
            } else {
              ctx.fillStyle = "rgba(56,189,248,0.30)";
              ctx.beginPath(); ctx.arc(x, y, 8 + Math.sin(tick * 0.12) * 3, 0, Math.PI * 2); ctx.fill();
            }
          }

          // Customizable Submarine
          ctx.save(); ctx.translate(sx, sy); ctx.scale(dir, 1);
          ctx.fillStyle = subCfg.hull; ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 2.2;
          ctx.fillRect(-10, -28, 16, 14);
          ctx.beginPath(); ctx.ellipse(0, 0, 36, 20, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
          ctx.fillStyle = "#38BDF8"; ctx.beginPath(); ctx.arc(10, -2, 10, 0, Math.PI * 2); ctx.fill();
          ctx.fillStyle = "#FEF08A"; ctx.fillRect(32, -5, 8, 10);
          ctx.restore();
        }
        rafId = requestAnimationFrame(loop);
      };
      rafId = requestAnimationFrame(loop);
    }

    // ==================== WORLD 4: EXTREME TERRAIN ====================
    function mountExtremeTerrain(wobj, vehCreation, canvas, bar, setFact) {
      const vp = (vehCreation && vehCreation.params) || { model: "bugatti", paint: "#2563EB", wheelStyle: "monster", glow: "#38BDF8" };
      const biomes = [
        { k: "desert", l: "🌵 Desert", sky1: "#7C2D12", sky2: "#F97316", ground: "#B45309", part: "#FDE68A" },
        { k: "snow",   l: "❄️ Snow",   sky1: "#0F172A", sky2: "#38BDF8", ground: "#E2E8F0", part: "#FFFFFF" },
        { k: "jungle", l: "🌴 Jungle", sky1: "#052E16", sky2: "#16A34A", ground: "#14532D", part: "#86EFAC" },
        { k: "volcano",l: "🌋 Volcano",sky1: "#1C0806", sky2: "#DC2626", ground: "#451A03", part: "#FB923C" },
        { k: "canyon", l: "🪨 Canyon", sky1: "#3B0764", sky2: "#EA580C", ground: "#7C2D12", part: "#FDBA74" },
      ];
      let biomeIdx = 0, worldX = 0, speed = 0, carY = 0, carVy = 0, gasDir = 0, tick = 0;
      const relics = (wobj.discoveries || []).map((d, i) => ({ ...d, wx: 360 + i * 320 }));

      const mkHold = (lbl, cls, onDown, onUpFn) => {
        const b = el("button", { type: "button", class: `pill-btn ${cls}`, style: "flex:1;min-height:52px;font-size:16px" }, lbl);
        b.addEventListener("touchstart", (e) => { e.preventDefault(); onDown(); }, { passive: false });
        b.addEventListener("touchend", onUpFn);
        b.addEventListener("touchcancel", onUpFn);
        b.addEventListener("mousedown", onDown);
        b.addEventListener("mouseup", onUpFn);
        b.addEventListener("mouseleave", onUpFn);
        return b;
      };
      bar.appendChild(mkHold("⬅️ REVERSE", "", () => { gasDir = -1; }, () => { gasDir = 0; }));
      bar.appendChild(el("button", {
        type: "button", class: "pill-btn pink active", style: "flex:1;min-height:52px;font-size:17px",
        onClick: () => { if (carY <= 4) { carVy = 15.5; playExploreSfx("boost", cfg().sfx_enabled !== false); } },
      }, "🚀 MEGA JUMP!"));
      bar.appendChild(mkHold("🔥 DRIVE ➡️", "green", () => { gasDir = 1; playExploreSfx("boost", cfg().sfx_enabled !== false); }, () => { gasDir = 0; }));
      bar.appendChild(el("button", {
        type: "button", class: "pill-btn purple active", style: "min-height:52px;font-size:14px",
        onClick: () => { biomeIdx = (biomeIdx + 1) % biomes.length; setFact(`🌍 Biome: ${biomes[biomeIdx].l}! Drive to find hidden relics!`); },
      }, "🌍 Biome ↻"));

      const loop = () => {
        if (!paused) {
          const w = Math.max(320, canvas.clientWidth || 760), h = Math.max(240, canvas.clientHeight || 380);
          if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
          const ctx = canvas.getContext("2d");
          tick++;
          const b = biomes[biomeIdx];
          speed = speed * 0.92 + gasDir * 1.15;
          worldX = Math.max(0, worldX + speed * 4.5);
          carY += carVy;
          if (carY > 0 || carVy > 0) carVy -= 0.78;
          if (carY < 0) { carY = 0; carVy = 0; }

          const sky = ctx.createLinearGradient(0, 0, 0, h);
          sky.addColorStop(0, b.sky1); sky.addColorStop(0.68, b.sky2); sky.addColorStop(1, b.ground);
          ctx.fillStyle = sky; ctx.fillRect(0, 0, w, h);

          // Weather particles
          if (!cfg().reduced_motion) {
            ctx.fillStyle = b.part;
            for (let i = 0; i < 24; i++) {
              const px = (((i * 91) - worldX * 0.4) % w + w) % w;
              const py = (((i * 47) + tick * (b.k === "snow" ? 2.2 : 1.1)) % (h * 0.72));
              ctx.beginPath(); ctx.arc(px, py, b.k === "snow" ? 3.2 : 2, 0, Math.PI * 2); ctx.fill();
            }
          }

          // Rolling hills terrain
          const hillAt = (wx) => h * 0.74 + Math.sin(wx * 0.008) * 28 + Math.cos(wx * 0.017) * 14;
          ctx.fillStyle = b.ground; ctx.beginPath(); ctx.moveTo(0, h);
          for (let sx = 0; sx <= w; sx += 16) ctx.lineTo(sx, hillAt(worldX + sx));
          ctx.lineTo(w, h); ctx.closePath(); ctx.fill();
          ctx.strokeStyle = "#FEF08A"; ctx.lineWidth = 3; ctx.stroke();

          // Relics & Rescue Beacons along terrain
          const carScreenX = w * 0.28;
          for (const r of relics) {
            const sx = r.wx - worldX + carScreenX;
            if (sx < -60 || sx > w + 60) continue;
            const sy = hillAt(r.wx) - 28;
            ctx.fillStyle = r.discovered ? "rgba(74,222,128,0.28)" : "rgba(250,204,21,0.34)";
            ctx.beginPath(); ctx.arc(sx, sy, 28, 0, Math.PI * 2); ctx.fill();
            ctx.font = "30px system-ui"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
            ctx.fillText(r.icon, sx, sy);
            if (!r.discovered && Math.abs(sx - carScreenX) < 48) {
              collectDiscovery("extreme_terrain", r, (it) => setFact(`🏔️ ${it.icon} ${it.name}: ${it.fact}`));
            }
          }

          // Draw Jensen's Custom Supercar / Monster Truck!
          const gY = hillAt(worldX + carScreenX);
          const slope = Math.atan2(hillAt(worldX + carScreenX + 18) - hillAt(worldX + carScreenX - 18), 36);
          const isBig = vp.model === "monster" || vp.wheelStyle === "monster" || (vehCreation && vehCreation.kind === "monster_truck");
          const wr = isBig ? 22 : 14;
          ctx.save(); ctx.translate(carScreenX, gY - wr - carY - 8); ctx.rotate(carY > 4 ? -0.14 : slope);
          ctx.fillStyle = vp.paint || "#2563EB"; ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 2.2;
          ctx.beginPath(); ctx.roundRect(-48, -26, 96, 26, 10); ctx.fill(); ctx.stroke();
          ctx.fillStyle = "#0F172A"; ctx.beginPath(); ctx.roundRect(-22, -40, 44, 18, 6); ctx.fill();
          for (const wx of [-28, 28]) {
            ctx.fillStyle = "#090D16"; ctx.beginPath(); ctx.arc(wx, 6, wr, 0, Math.PI * 2); ctx.fill();
            ctx.strokeStyle = vp.glow && vp.glow !== "none" ? vp.glow : "#38BDF8"; ctx.lineWidth = 3; ctx.stroke();
          }
          ctx.restore();
        }
        rafId = requestAnimationFrame(loop);
      };
      rafId = requestAnimationFrame(loop);
    }

    // ==================== WORLD 5: CRYSTAL CAVERNS ====================
    function mountCrystalCaverns(wobj, helperCreation, canvas, bar, setFact) {
      const gems = (wobj.discoveries || []).map((d, i) => ({
        ...d,
        nx: 0.14 + ((i * 0.23 + 0.06) % 0.74),
        ny: 0.22 + (i % 3) * 0.26,
        col: ["#67E8F9", "#4ADE80", "#F87171", "#C084FC", "#FACC15", "#E0F2FE", "#CBD5E1", "#F472B6"][i % 8],
        hits: d.discovered ? 3 : 0,
      }));
      let lx = 380, ly = 200, tick = 0, sparks = [], dragging = false;

      bar.appendChild(el("span", { style: "font-size:14px;font-weight:800;color:#E9D5FF;flex:1" }, "🔦 Sweep your flashlight across the dark cavern walls, then tap glowing gems to mine them!"));
      if (helperCreation) {
        bar.appendChild(el("span", { class: "pill-btn active", style: "min-height:40px;font-size:13px" }, `🤖 Helper: ${helperCreation.name}`));
      }

      const handlePtr = (cx, cy, isTap) => {
        const r = canvas.getBoundingClientRect();
        lx = cx - r.left; ly = cy - r.top;
        if (isTap) {
          for (const g of gems) {
            const gx = g.nx * r.width, gy = g.ny * r.height;
            if (!g.discovered && Math.hypot(gx - lx, gy - ly) < 54) {
              g.hits++;
              playExploreSfx("dig", cfg().sfx_enabled !== false);
              for (let i = 0; i < 12; i++) sparks.push({ x: gx, y: gy, vx: (Math.random() - 0.5) * 9, vy: (Math.random() - 0.5) * 9, r: 5, col: g.col, life: 22 });
              if (g.hits >= 2) collectDiscovery("crystal_caverns", g, (it) => setFact(`💎 ${it.icon} ${it.name}: ${it.fact}`));
            }
          }
        }
      };
      canvas.addEventListener("touchstart", (e) => { e.preventDefault(); dragging = true; if (e.touches[0]) handlePtr(e.touches[0].clientX, e.touches[0].clientY, true); }, { passive: false });
      canvas.addEventListener("touchmove", (e) => { e.preventDefault(); if (e.touches[0]) handlePtr(e.touches[0].clientX, e.touches[0].clientY, false); }, { passive: false });
      canvas.addEventListener("mousedown", (e) => { dragging = true; handlePtr(e.clientX, e.clientY, true); });
      canvas.addEventListener("mousemove", (e) => { if (dragging) handlePtr(e.clientX, e.clientY, false); });
      const onUp = () => { dragging = false; };
      window.addEventListener("mouseup", onUp);
      cleanupFns.push(() => window.removeEventListener("mouseup", onUp));

      const loop = () => {
        if (!paused) {
          const w = Math.max(320, canvas.clientWidth || 760), h = Math.max(240, canvas.clientHeight || 380);
          if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
          const ctx = canvas.getContext("2d");
          tick++;

          // Dark cavern rock
          ctx.fillStyle = "#090616"; ctx.fillRect(0, 0, w, h);
          // Stalactites
          ctx.fillStyle = "#1E1B4B";
          for (let x = 20; x < w; x += 88) {
            ctx.beginPath(); ctx.moveTo(x - 24, 0); ctx.lineTo(x, 42 + (x % 35)); ctx.lineTo(x + 24, 0); ctx.closePath(); ctx.fill();
          }

          // Flashlight beam radial illumination!
          const beam = ctx.createRadialGradient(lx, ly, 12, lx, ly, 185);
          beam.addColorStop(0, "rgba(254,249,195,0.34)"); beam.addColorStop(0.55, "rgba(168,85,247,0.16)"); beam.addColorStop(1, "rgba(9,6,22,0)");
          ctx.fillStyle = beam; ctx.fillRect(0, 0, w, h);

          // Glowing Gems (sparkle brighter when flashlight hits them!)
          for (const g of gems) {
            const gx = g.nx * w, gy = g.ny * h;
            const lit = Math.hypot(gx - lx, gy - ly) < 175 || g.discovered;
            ctx.globalAlpha = lit ? 1 : 0.22;
            ctx.fillStyle = g.col;
            ctx.beginPath(); ctx.moveTo(gx, gy - 24); ctx.lineTo(gx + 18, gy); ctx.lineTo(gx, gy + 24); ctx.lineTo(gx - 18, gy); ctx.closePath(); ctx.fill();
            ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 2; ctx.stroke();
            if (lit) {
              ctx.font = "22px system-ui"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
              ctx.fillText(g.icon, gx, gy);
              ctx.fillStyle = "#FEF08A"; ctx.font = "900 11px system-ui";
              ctx.fillText(g.discovered ? "✓ Collected" : "⛏️ Tap!", gx, gy + 34);
            }
            ctx.globalAlpha = 1;
          }

          sparks = sparks.filter((p) => { p.x += p.vx; p.y += p.vy; p.life--; ctx.fillStyle = p.col; ctx.globalAlpha = p.life / 22; ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2); ctx.fill(); ctx.globalAlpha = 1; return p.life > 0; });
        }
        rafId = requestAnimationFrame(loop);
      };
      rafId = requestAnimationFrame(loop);
    }

    // Boot: check if launched directly into a world via voice or My Stuff!
    const pend = K().state.pendingExplore;
    if (pend) {
      activeWorld = pend.world || null;
      selectedCreationId = pend.creation_id || "";
      K().state.pendingExplore = null;
    }
    let active = true;
    K().loadUniverse().then(() => {
      if (!active) return;
      const world = getWorld(activeWorld);
      if (world) {
        activeMissionId = world.missions.find(m => !m.completed)?.id || "";
        K().api("/kids-api/universe/progress", {method:"POST", body:{world:world.id}}).catch(()=>{});
      }
      if (activeWorld) renderWorld();
      else renderHub();
    }).catch(() => { if (active) K().toast("Explore is unavailable."); });

    return () => { active = false; stopLoop(); };
  }

  window.KidsWeb.register("explore", renderExplore);
})();
