/* ASTRA-KIDS Web — EXTREME 360° Sculpted 3D Hypercar Studio (Bugatti Chiron + Unlimited Mods!)
 * Smooth multi-station lofted 3D hypercar body mesh, true 50mm photographic perspective,
 * glossy clearcoat specular shading, Bugatti curved horseshoe grille & sweeping C-line,
 * animated scissor doors, Monster Lift Kit, Dyno Burnout smoke, and W16 Flame Blast!
 */
(() => {
  "use strict";
  const K = () => window.KidsWeb;

  function parseHex(hex) {
    const h = String(hex || "#2563EB").replace("#", "");
    const n = parseInt(h.length === 3 ? h.split("").map((c) => c + c).join("") : h, 16);
    return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
  }

  function shadeColor(hex, factor, finish, yawRad, tick, seed = 0) {
    let r, g, b;
    if (finish === "chameleon") {
      const hue = (((yawRad * 180 / Math.PI) * 1.4 + tick * 1.5 + seed * 2.5) % 360 + 360) % 360;
      const l = Math.max(18, Math.min(78, Math.round(45 * factor)));
      return `hsl(${hue.toFixed(0)}, 92%, ${l}%)`;
    }
    if (finish === "galaxy") {
      const hue = (250 + Math.sin(yawRad * 2 + seed * 0.5 + tick * 0.04) * 52 + 360) % 360;
      const l = Math.max(15, Math.min(70, Math.round(38 * factor)));
      return `hsl(${hue.toFixed(0)}, 88%, ${l}%)`;
    }
    if (finish === "magma") {
      const hue = (14 + Math.sin(tick * 0.08 + seed * 0.6) * 16 + 360) % 360;
      const l = Math.max(18, Math.min(66, Math.round(44 * factor)));
      return `hsl(${hue.toFixed(0)}, 98%, ${l}%)`;
    }
    if (finish === "gold") { [r, g, b] = [250, 204, 21]; factor *= 1.14; }
    else if (finish === "carbon") { [r, g, b] = [32, 41, 56]; }
    else { [r, g, b] = parseHex(hex); }
    const cl = (v) => Math.max(0, Math.min(255, Math.round(v)));
    const spec = factor > 1.06 ? (factor - 1.06) * 240 : 0;
    return `rgb(${cl(r * factor + spec)},${cl(g * factor + spec)},${cl(b * factor + spec)})`;
  }

  // Smooth multi-station sculpted 3D profile definitions: [x, yBot, yMid, yTop, wBot, wMid, wTop]
  const CAR_PROFILES = {
    bugatti: [
      [ 148,  6, 16, 20, 44, 48, 36], // Sculpted nose splitter
      [ 130,  4, 26, 33, 56, 62, 52], // Front fenders / quad headlights
      [  88,  4, 34, 41, 60, 66, 56], // Muscular front wheel arch crown
      [  44,  4, 37, 45, 58, 63, 52], // Base of windshield / hood cowl
      [   8,  4, 40, 70, 58, 64, 40], // Top of raked windshield
      [ -42,  4, 41, 71, 60, 66, 41], // Teardrop roof crest
      [ -92,  4, 42, 53, 62, 68, 54], // Sculpted W16 engine deck & rear haunches
      [-132,  6, 38, 46, 58, 64, 52], // Rear quarter taper
      [-146, 10, 32, 38, 52, 56, 46], // Chiron full-width tail & diffuser
    ],
    lambo: [
      [ 158,  4, 13, 16, 46, 50, 36],
      [ 132,  3, 22, 29, 60, 66, 54],
      [  86,  3, 30, 37, 64, 70, 58],
      [  36,  3, 33, 41, 62, 68, 54],
      [  -2,  3, 35, 63, 62, 68, 38],
      [ -50,  3, 37, 63, 64, 70, 40],
      [-104,  4, 38, 46, 64, 70, 56],
      [-144,  8, 34, 40, 58, 64, 52],
      [-152, 12, 28, 34, 52, 56, 46],
    ],
    ferrari: [
      [ 152,  5, 16, 20, 44, 48, 36],
      [ 124,  4, 26, 33, 58, 63, 52],
      [  82,  4, 34, 40, 60, 65, 54],
      [  38,  4, 36, 44, 57, 62, 50],
      [   2,  4, 38, 67, 58, 63, 38],
      [ -46,  4, 39, 67, 60, 65, 40],
      [ -98,  5, 40, 49, 62, 67, 54],
      [-138,  8, 35, 42, 56, 62, 50],
      [-146, 12, 30, 36, 50, 54, 44],
    ],
    monster: [
      [ 130, 18, 42, 56, 54, 58, 50],
      [  90, 18, 46, 62, 58, 62, 54],
      [  44, 18, 48, 64, 58, 62, 54],
      [  18, 18, 50, 96, 58, 62, 46],
      [ -42, 18, 50, 96, 58, 62, 46],
      [ -56, 18, 48, 64, 58, 62, 54],
      [-126, 18, 44, 60, 56, 60, 52],
    ],
    batjet: [
      [ 172,  4, 12, 15, 22, 28, 18],
      [ 128,  3, 20, 26, 56, 64, 46],
      [  74,  3, 28, 36, 66, 74, 54],
      [  22,  3, 32, 62, 64, 72, 32],
      [ -44,  3, 34, 62, 66, 74, 34],
      [-104,  4, 36, 44, 68, 76, 52],
      [-150,  8, 30, 36, 60, 66, 48],
    ],
  };

  function playEngineRev() {
    try {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;
      if (!window._kidsCarAC) window._kidsCarAC = new AC();
      const ac = window._kidsCarAC;
      if (ac.state === "suspended") ac.resume().catch(() => {});
      const now = ac.currentTime;
      const o1 = ac.createOscillator(), o2 = ac.createOscillator(), g = ac.createGain();
      o1.type = "sawtooth"; o2.type = "triangle";
      o1.frequency.setValueAtTime(58, now);
      o1.frequency.exponentialRampToValueAtTime(220, now + 0.42);
      o1.frequency.exponentialRampToValueAtTime(165, now + 0.62);
      o1.frequency.exponentialRampToValueAtTime(300, now + 0.95);
      o1.frequency.exponentialRampToValueAtTime(72, now + 1.35);
      o2.frequency.setValueAtTime(116, now);
      o2.frequency.exponentialRampToValueAtTime(440, now + 0.42);
      o2.frequency.exponentialRampToValueAtTime(600, now + 0.95);
      o2.frequency.exponentialRampToValueAtTime(120, now + 1.35);
      g.gain.setValueAtTime(0.001, now);
      g.gain.linearRampToValueAtTime(0.22, now + 0.08);
      g.gain.setValueAtTime(0.24, now + 0.92);
      g.gain.exponentialRampToValueAtTime(0.001, now + 1.38);
      o1.connect(g); o2.connect(g); g.connect(ac.destination);
      o1.start(now); o2.start(now); o1.stop(now + 1.4); o2.stop(now + 1.4);
    } catch (_) {}
  }

  function mountExtremeSupercarStudio(panel, stage, onBack) {
    const el = K().el;

    let model = "bugatti", paint = "#2563EB", accent = "#0F172A", finish = "gloss", livery = "stripe";
    let spoiler = "gt", wheelStyle = "neon", glow = "#38BDF8", roofMod = "none", showroom = "garage";
    let doorsOpen = false, doorAnim = 0, burnout = false, headlights = true, autoSpin = true;
    const design = K().designSession();
    [model, paint, accent, finish, livery, spoiler, wheelStyle, glow, roofMod, showroom, headlights] = design.restore([["model", model], ["paint", paint], ["accent", accent], ["finish", finish], ["livery", livery], ["spoiler", spoiler], ["wheelStyle", wheelStyle], ["glow", glow], ["roofMod", roofMod], ["showroom", showroom], ["headlights", headlights]]);
    let yaw = -0.62, pitch = 0.24, wheelSpin = 0, revFlame = 0, tick = 0, rafId = 0;
    let smokes = [];

    const bgImgs = {};
    ["garage", "space"].forEach((k) => { const im = new Image(); im.src = `/kids/kids_${k}_bg.jpg`; bgImgs[k] = im; });

    const wrap = el("div", { class: "canvas-stage", style: "position:relative;flex:1;min-height:0;overflow:hidden" });
    const canvas = el("canvas", { style: "touch-action:none;width:100%;height:100%;display:block;cursor:grab" });
    wrap.appendChild(canvas);

    const camBar = el("div", { style: "position:absolute;top:10px;left:10px;right:10px;display:flex;gap:6px;flex-wrap:wrap;align-items:center;pointer-events:none" });
    const mkCam = (label, fn, activeFn) => el("button", {
      type: "button", class: `mini-pill${activeFn && activeFn() ? " active" : ""}`,
      style: "pointer-events:auto;flex:0 0 auto;min-height:38px;padding:6px 14px;font-size:13px;background:rgba(9,14,32,0.86);border-color:rgba(147,197,253,0.55)",
      onClick: () => { fn(); renderCamBar(); },
    }, label);
    const renderCamBar = () => {
      camBar.textContent = "";
      camBar.appendChild(mkCam(autoSpin ? "🔄 Spinning" : "⏸ Spin", () => { autoSpin = !autoSpin; }, () => autoSpin));
      camBar.appendChild(mkCam("3/4 Hero", () => { autoSpin = false; yaw = -0.62; pitch = 0.24; }));
      camBar.appendChild(mkCam("Front", () => { autoSpin = false; yaw = -Math.PI * 0.5; pitch = 0.16; }));
      camBar.appendChild(mkCam("Side", () => { autoSpin = false; yaw = 0.0; pitch = 0.14; }));
      camBar.appendChild(mkCam("Rear", () => { autoSpin = false; yaw = Math.PI * 0.5; pitch = 0.18; }));
      camBar.appendChild(mkCam("Top", () => { autoSpin = false; yaw = -0.55; pitch = 0.72; }));
      camBar.appendChild(el("div", { style: "flex:1" }));
      camBar.appendChild(el("span", { style: "background:rgba(9,14,32,0.78);color:#FEF08A;padding:4px 10px;border-radius:999px;font-size:11px;font-weight:800;border:1px solid rgba(250,204,21,0.5)" }, "👆 Drag car to spin 360°!"));
    };
    renderCamBar();
    wrap.appendChild(camBar);

    let dragging = false, lastX = 0, lastY = 0;
    const startDrag = (cx, cy) => { if(race.drive)return; dragging = true; autoSpin = false; lastX = cx; lastY = cy; renderCamBar(); };
    const moveDrag = (cx, cy) => {
      if (!dragging) return;
      yaw += (cx - lastX) * 0.011;
      pitch = Math.max(0.08, Math.min(0.80, pitch + (cy - lastY) * 0.007));
      lastX = cx; lastY = cy;
    };
    const endDrag = () => { dragging = false; };
    const onMouseMove = (e) => moveDrag(e.clientX, e.clientY);
    canvas.addEventListener("touchstart", (e) => { e.preventDefault(); if (e.touches[0]) startDrag(e.touches[0].clientX, e.touches[0].clientY); }, { passive: false });
    canvas.addEventListener("touchmove", (e) => { e.preventDefault(); if (e.touches[0]) moveDrag(e.touches[0].clientX, e.touches[0].clientY); }, { passive: false });
    canvas.addEventListener("touchend", endDrag);
    canvas.addEventListener("mousedown", (e) => startDrag(e.clientX, e.clientY));
    window.addEventListener("mousemove", onMouseMove);
    window.addEventListener("mouseup", endDrag);

    const ctrl = el("div", { class: "workshop-controls" });
    const buildCtrl = () => {
      ctrl.textContent = "";
      const row = (lbl, items, cur, cls, set) => {
        ctrl.appendChild(el("div", { class: "ctrl-label" }, lbl));
        ctrl.appendChild(el("div", { class: "ctrl-row" }, ...items.map((x) =>
          el("button", { type: "button", class: `mini-pill ${cls}${cur === x.k ? " active" : ""}`, onClick: () => { set(x.k); buildCtrl(); } }, x.l)
        )));
      };

      row("HYPERCAR MODEL", [
        { k: "bugatti", l: "💎 Bugatti" }, { k: "lambo", l: "⚡ Lambo" },
        { k: "ferrari", l: "🏎️ Cyber GT" }, { k: "monster", l: "🛻 Monster" }, { k: "batjet", l: "🛸 Bat-Jet" },
      ], model, "amber", (v) => { model = v; if (v === "bugatti") { paint = "#2563EB"; accent = "#0F172A"; } });

      row("EXOTIC PAINT FINISH", [
        { k: "gloss", l: "✨ Gloss" }, { k: "chameleon", l: "🌈 Chameleon" }, { k: "gold", l: "🏆 24K Gold" },
        { k: "carbon", l: "⬛ Carbon" }, { k: "galaxy", l: "🌌 Galaxy" }, { k: "magma", l: "🌋 Magma" },
      ], finish, "pink", (v) => finish = v);

      ctrl.appendChild(el("div", { class: "ctrl-label" }, "PRIMARY BODY COLOR"));
      ctrl.appendChild(el("div", { class: "ctrl-row" }, ...["#2563EB","#EF4444","#FACC15","#22C55E","#06B6D4","#A855F7","#EC4899","#F97316","#F8FAFC","#1E293B"].map((c) =>
        el("button", { type: "button", class: `swatch-dot${paint === c ? " active" : ""}`, style: `background:${c}`, onClick: () => { paint = c; if (finish !== "gloss") finish = "gloss"; buildCtrl(); } })
      )));

      ctrl.appendChild(el("div", { class: "ctrl-label" }, "TWO-TONE C-LINE & ACCENT"));
      ctrl.appendChild(el("div", { class: "ctrl-row" }, ...["#0F172A","#38BDF8","#FACC15","#EF4444","#FFFFFF","#EC4899","#22C55E","#F97316"].map((c) =>
        el("button", { type: "button", class: `swatch-dot${accent === c ? " active" : ""}`, style: `background:${c}`, onClick: () => { accent = c; buildCtrl(); } })
      )));

      row("LIVERY & DECALS", [
        { k: "none", l: "Clean" }, { k: "stripe", l: "Stripes" }, { k: "flames", l: "🔥 Flames" }, { k: "bolt", l: "⚡ Bolt" }, { k: "grid", l: "Cyber" },
      ], livery, "purple", (v) => livery = v);

      row("AERO WING & JETS", [
        { k: "none", l: "Stock" }, { k: "active", l: "Active" }, { k: "gt", l: "GT Wing" }, { k: "rocket", l: "🚀 Twin Jets" },
      ], spoiler, "", (v) => spoiler = v);

      row("WHEELS & LIFT KIT", [
        { k: "alloy", l: "Alloy" }, { k: "gold", l: "Gold" }, { k: "neon", l: "Neon LED" }, { k: "monster", l: "🛻 LIFT KIT!" },
      ], wheelStyle, "amber", (v) => wheelStyle = v);

      row("CRAZY ROOF & ENGINE MODS", [
        { k: "none", l: "Clean" }, { k: "turbo", l: "🔧 Twin Turbo" }, { k: "police", l: "🚨 Police" }, { k: "rockets", l: "🚀 Rockets" }, { k: "crown", l: "👑 Crown" },
      ], roofMod, "pink", (v) => roofMod = v);

      ctrl.appendChild(el("div", { class: "ctrl-label" }, "NEON UNDERGLOW"));
      ctrl.appendChild(el("div", { class: "ctrl-row" }, ...[
        { k: "#38BDF8", l: "", bg: "#38BDF8" }, { k: "#EC4899", l: "", bg: "#EC4899" }, { k: "#4ADE80", l: "", bg: "#4ADE80" },
        { k: "#FACC15", l: "", bg: "#FACC15" }, { k: "rainbow", l: "🌈", bg: "linear-gradient(135deg,#EF4444,#FACC15,#38BDF8,#EC4899)" }, { k: "none", l: "✕", bg: "#1E293B" },
      ].map((g) => el("button", { type: "button", class: `swatch-dot${glow === g.k ? " active" : ""}`, style: `background:${g.bg}`, onClick: () => { glow = g.k; buildCtrl(); } }, g.l))));

      row("SHOWROOM WORLD", [
        { k: "garage", l: "🏎️ Garage" }, { k: "tokyo", l: "🌃 Tokyo" }, { k: "space", l: "🌌 Space" }, { k: "volcano", l: "🌋 Volcano" },
      ], showroom, "purple", (v) => showroom = v);

      ctrl.appendChild(el("div", { class: "ctrl-label" }, "LIVE CAR CONTROLS"));
      ctrl.appendChild(el("div", { class: "ctrl-row" },
        el("button", { type: "button", class: `mini-pill${doorsOpen ? " active" : ""}`, onClick: () => { doorsOpen = !doorsOpen; buildCtrl(); } }, doorsOpen ? "🚪 Close Doors" : "🚪 Open Doors"),
        el("button", { type: "button", class: `mini-pill amber${burnout ? " active" : ""}`, onClick: () => { burnout = !burnout; if (burnout) playEngineRev(); buildCtrl(); } }, burnout ? "⏹ Stop Burnout" : "💨 Burnout!"),
        el("button", { type: "button", class: `mini-pill pink${headlights ? " active" : ""}`, onClick: () => { headlights = !headlights; buildCtrl(); } }, headlights ? "💡 Beams ON" : "💡 Beams OFF")
      ));

      ctrl.appendChild(el("button", {
        type: "button", class: "pill-btn red active",
        style: "width:100%;min-height:54px;justify-content:center;font-size:16px;border-radius:16px;margin-top:6px;border:2px solid #FEF08A;white-space:normal;text-align:center",
        onClick: () => { revFlame = 75; playEngineRev(); K().speak(model === "bugatti" ? "Vroom! Listen to that Bugatti W16!" : "Turbo blast off!"); },
      }, "🔥 REV ENGINE & FLAME BLAST!"));
    };
    buildCtrl();

    panel.appendChild(el("div", { class: "panel-head" },
      el("button", { type: "button", class: "pill-btn", onClick: onBack }, "← Workshops"),
      el("h2", { class: "panel-title", style: "color:#FDE047" }, "Supercar Garage"),
      el("div", { style: "flex:1" }),
      el("button", { type: "button", class: "pill-btn green", onClick: () => design.save(canvas, model === "monster" ? "monster_truck" : "supercar", model === "bugatti" ? "My Custom Bugatti Chiron" : "My Extreme Supercar", { model, paint, accent, finish, livery, spoiler, wheelStyle, glow, roofMod, showroom, headlights }) }, "💾 Save")
    ));
    panel.appendChild(el("div", { class: "workshop-split" }, ctrl, wrap));
    stage.appendChild(panel);

    const race = window.mountGarageDrive(panel,wrap,ctrl,camBar);
    if (design.drive) race.start();
    // ---- SCULPTED 3D LOFTED HYPERCAR RENDER LOOP ----
    const loop = () => {
      const w = Math.max(320, canvas.clientWidth || 620), h = Math.max(260, canvas.clientHeight || 440);
      if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
      const ctx = canvas.getContext("2d");

      tick++;
      const car = race.drive && race.frame(ctx,w,h);
      if (car) wheelSpin += race.drive.speed*0.014;
      if (!car && autoSpin && !dragging) yaw += 0.010;
      doorAnim += ((!car && doorsOpen ? 1 : 0) - doorAnim) * 0.14;
      if (revFlame > 0) revFlame--;
      if (burnout || revFlame > 10) wheelSpin += burnout ? 0.45 : 0.25;

      // 1. SHOWROOM BACKGROUND
      if (!car) {
      if (showroom === "garage" && bgImgs.garage.complete && bgImgs.garage.naturalWidth) {
        const im = bgImgs.garage, sc = Math.max(w / im.naturalWidth, h / im.naturalHeight);
        ctx.drawImage(im, (w - im.naturalWidth * sc) / 2, (h - im.naturalHeight * sc) / 2, im.naturalWidth * sc, im.naturalHeight * sc);
        ctx.fillStyle = "rgba(5,9,24,0.34)"; ctx.fillRect(0, 0, w, h);
      } else if (showroom === "space" && bgImgs.space.complete && bgImgs.space.naturalWidth) {
        const im = bgImgs.space, sc = Math.max(w / im.naturalWidth, h / im.naturalHeight);
        ctx.drawImage(im, (w - im.naturalWidth * sc) / 2, (h - im.naturalHeight * sc) / 2, im.naturalWidth * sc, im.naturalHeight * sc);
      } else if (showroom === "tokyo") {
        const g = ctx.createLinearGradient(0, 0, 0, h);
        g.addColorStop(0, "#09041A"); g.addColorStop(0.54, "#2E1065"); g.addColorStop(0.64, "#EC4899"); g.addColorStop(1, "#090D1F");
        ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);
        ctx.strokeStyle = "rgba(56,189,248,0.28)"; ctx.lineWidth = 1.2;
        for (let gy = h * 0.64; gy < h; gy += 18) { ctx.beginPath(); ctx.moveTo(0, gy); ctx.lineTo(w, gy); ctx.stroke(); }
        for (let gx = -w; gx < w * 2; gx += 72) { ctx.beginPath(); ctx.moveTo(w / 2, h * 0.62); ctx.lineTo(gx, h); ctx.stroke(); }
      } else if (showroom === "volcano") {
        const g = ctx.createLinearGradient(0, 0, 0, h);
        g.addColorStop(0, "#1C0806"); g.addColorStop(0.56, "#7C2D12"); g.addColorStop(0.66, "#F97316"); g.addColorStop(1, "#180A08");
        ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);
      } else {
        const g = ctx.createRadialGradient(w / 2, h * 0.45, 30, w / 2, h * 0.5, w * 0.7);
        g.addColorStop(0, "#1E293B"); g.addColorStop(1, "#050816");
        ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);
      }

      }
      // CORRECT 50mm PHOTOGRAPHIC PERSPECTIVE (camera ABOVE looking DOWN by pitch!)
      const shakeX = revFlame > 0 ? (Math.random() - 0.5) * 5 : 0;
      const shakeY = revFlame > 0 ? (Math.random() - 0.5) * 3.5 : 0;
      const cx = car ? car.x : w*0.5+shakeX, cy = car ? car.y-56*car.scale : h*0.64+shakeY;
      const fov = car ? car.scale*610 : Math.min(w,h)*1.48;
      const camDist = 610;
      const angle = car ? Math.PI/2 - race.drive.velocity*0.08 : yaw;
      const tilt = car ? 0.32 : pitch;
      const cosY = Math.cos(angle), sinY = Math.sin(angle);
      const cosP = Math.cos(tilt), sinP = Math.sin(tilt);

      const project = (x, y, z) => {
        const x1 = x * cosY - z * sinY;
        const z1 = x * sinY + z * cosY; // +z1 = farther away, -z1 = closer to camera
        const y2 = y * cosP + z1 * sinP; // camera above -> farther (+z1) sits higher on screen!
        const z2 = -y * sinP + z1 * cosP + camDist;
        const sc = fov / Math.max(120, z2);
        return { x: cx + x1 * sc, y: cy - y2 * sc, z: z2, sc };
      };

      const isBigTire = model === "monster" || wheelStyle === "monster";
      const wheelR = isBigTire ? 40 : 28;
      const liftY = isBigTire ? 28 : 0;
      const floorY = -(wheelR - (isBigTire ? 18 : 16));

      // Glowing 3D Showroom Turntable Ring & Realistic Contact Shadow!
      const glowCol = glow === "rainbow" ? `hsl(${(tick * 4) % 360}, 95%, 58%)` : glow;
      ctx.save();
      ctx.beginPath();
      for (let i = 0; i <= 40; i++) {
        const a = (i / 40) * Math.PI * 2;
        const p = project(Math.cos(a) * 195, floorY, Math.sin(a) * 195);
        i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y);
      }
      ctx.strokeStyle = "rgba(125,211,252,0.48)"; ctx.lineWidth = 3; if(!car)ctx.stroke();
      if (glowCol !== "none") {
        const fc = project(0, floorY, 0);
        const ug = ctx.createRadialGradient(fc.x, fc.y, 10, fc.x, fc.y, 190 * fc.sc);
        ug.addColorStop(0, glowCol); ug.addColorStop(1, "rgba(0,0,0,0)");
        ctx.globalAlpha = 0.50; ctx.fillStyle = ug;
        ctx.beginPath();
        for (let i = 0; i <= 32; i++) {
          const a = (i / 32) * Math.PI * 2;
          const p = project(Math.cos(a) * 170, floorY, Math.sin(a) * 95);
          i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y);
        }
        ctx.fill(); ctx.globalAlpha = 1;
      }
      // Crisp floor contact shadow right beneath chassis
      ctx.beginPath();
      for (let i = 0; i <= 32; i++) {
        const a = (i / 32) * Math.PI * 2;
        const p = project(Math.cos(a) * 150, floorY + 0.5, Math.sin(a) * 72);
        i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y);
      }
      ctx.fillStyle = "rgba(2,6,23,0.72)"; ctx.fill();
      ctx.restore();

      const faces = [];
      const addQuad = (pts, baseCol, opts = {}) => {
        const pr = pts.map(([x, y, z]) => project(x, y + liftY, z));
        const avgZ = pr.reduce((a, p) => a + p.z, 0) / pr.length;
        const v1 = [pts[1][0] - pts[0][0], pts[1][1] - pts[0][1], pts[1][2] - pts[0][2]];
        const v2 = [pts[2][0] - pts[0][0], pts[2][1] - pts[0][1], pts[2][2] - pts[0][2]];
        const nx = v1[1] * v2[2] - v1[2] * v2[1], ny = v1[2] * v2[0] - v1[0] * v2[2], nz = v1[0] * v2[1] - v1[1] * v2[0];
        const len = Math.hypot(nx, ny, nz) || 1;
        const dot = Math.abs((nx * 0.35 + ny * 0.86 + nz * 0.36) / len);
        const shade = opts.unlit ? baseCol : shadeColor(baseCol, 0.52 + dot * 0.78, opts.rawColor ? "gloss" : finish, yaw, tick, opts.seed || 0);
        faces.push({ pr, avgZ: avgZ + (opts.zBias || 0), fill: shade, stroke: opts.stroke || "rgba(255,255,255,0.16)", lw: opts.lw || 1.0, drawExtra: opts.drawExtra });
      };

      const addBox = (x0, x1, y0, y1, z0, z1, col, opts = {}) => {
        addQuad([[x0, y1, z0], [x1, y1, z0], [x1, y1, z1], [x0, y1, z1]], col, { ...opts, seed: 1 });
        addQuad([[x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]], col, { ...opts, seed: 2 });
        addQuad([[x1, y0, z0], [x0, y0, z0], [x0, y1, z0], [x1, y1, z0]], col, { ...opts, seed: 3 });
        addQuad([[x1, y0, z0], [x1, y0, z1], [x1, y1, z1], [x1, y1, z0]], col, { ...opts, seed: 4 });
        addQuad([[x0, y0, z1], [x0, y0, z0], [x0, y1, z0], [x0, y1, z1]], col, { ...opts, seed: 5 });
      };

      // ---- SCULPTED MULTI-STATION LOFTED 3D HYPERCAR HULL ----
      const prof = CAR_PROFILES[model] || CAR_PROFILES.bugatti;
      const isBug = model === "bugatti";
      for (let i = 0; i < prof.length - 1; i++) {
        const a = prof[i], b = prof[i + 1];
        const segMidX = (a[0] + b[0]) * 0.5;
        const isRearTwoTone = isBug && segMidX < -4;
        const segCol = isRearTwoTone ? accent : paint;
        const isWindshield = (model !== "monster" && i === 3) || (model === "monster" && i === 2);
        const isSideGlass = (model !== "monster" && i === 4) || (model === "monster" && i === 3);
        const isRearGlass = (model !== "monster" && i === 5);

        // Top sculpted hood / windshield / roof / W16 engine deck
        const topCol = isWindshield ? "#0C4A6E" : isRearGlass ? "#0F172A" : segCol;
        const topOpts = (isWindshield || isRearGlass)
          ? { rawColor: true, stroke: "#7DD3FC", lw: 1.5, seed: i }
          : { seed: i + 1 };
        addQuad([[a[0], a[3], -a[6]], [b[0], b[3], -b[6]], [b[0], b[3], b[6]], [a[0], a[3], a[6]]], topCol, topOpts);

        // Curved upper flanks + sculpted lower rocker panels (both Left & Right!)
        for (const s of [-1, 1]) {
          // Upper greenhouse / shoulder flank
          if (isSideGlass) {
            // Animated 3D Scissor Door swings upward cleanly around front hinge!
            const lift = doorAnim * 44;
            const out = doorAnim * 20;
            addQuad([
              [a[0], a[2], s * a[5]],
              [b[0], b[2] + lift * 0.3, s * (b[5] + out)],
              [b[0], b[3] + lift, s * (b[6] + out * 1.1)],
              [a[0], a[3] + lift * 0.35, s * (a[6] + out * 0.5)],
            ], "#1E3A8A", { rawColor: true, stroke: "#93C5FD", lw: 1.8, seed: i + 10 });
          } else {
            addQuad([
              [a[0], a[2], s * a[5]], [b[0], b[2], s * b[5]],
              [b[0], b[3], s * b[6]], [a[0], a[3], s * a[6]],
            ], segCol, { seed: i + 20 });
          }
          // Sculpted lower side rocker panel
          addQuad([
            [a[0], a[1], s * a[4]], [b[0], b[1], s * b[4]],
            [b[0], b[2], s * b[5]], [a[0], a[2], s * a[5]],
          ], segCol, { seed: i + 30 });
        }
      }

      // Front & Rear End Caps
      const fn = prof[0], rn = prof[prof.length - 1];
      addQuad([[fn[0], fn[1], -fn[4]], [fn[0], fn[1], fn[4]], [fn[0], fn[2], fn[5]], [fn[0], fn[2], -fn[5]]], paint, { seed: 40 });
      addQuad([[fn[0], fn[2], -fn[5]], [fn[0], fn[2], fn[5]], [fn[0], fn[3], fn[6]], [fn[0], fn[3], -fn[6]]], paint, { seed: 41 });
      addQuad([[rn[0], rn[1], rn[4]], [rn[0], rn[1], -rn[4]], [rn[0], rn[2], -rn[5]], [rn[0], rn[2], rn[5]]], "#0F172A", { rawColor: true, seed: 42 });
      addQuad([[rn[0], rn[2], rn[5]], [rn[0], rn[2], -rn[5]], [rn[0], rn[3], -rn[6]], [rn[0], rn[3], rn[6]]], "#0F172A", { rawColor: true, seed: 43 });

      // ---- BUGATTI CHIRON ICONIC DETAILS ----
      if (isBug) {
        // 1. Curved Chrome Horseshoe Front Grille!
        const hsPts = [
          [fn[0] + 1.5, 6, -15], [fn[0] + 1.5, 6, 15], [fn[0] + 1.5, 17, 17],
          [fn[0] + 1.5, 25, 11], [fn[0] + 1.5, 25, -11], [fn[0] + 1.5, 17, -17],
        ];
        addQuad(hsPts, "#090D16", { unlit: true, stroke: "#F1F5F9", lw: 3.2, zBias: -3 });
        // Red Bugatti EB badge at top of horseshoe!
        addQuad([[fn[0] + 2.2, 23, -4], [fn[0] + 2.2, 23, 4], [fn[0] + 2.2, 27, 4], [fn[0] + 2.2, 27, -4]], "#EF4444", { unlit: true, stroke: "#FFFFFF", lw: 1.2, zBias: -4 });
        // 2. Sweeping Chrome C-Line Curve on Both Sides!
        for (const s of [-1, 1]) {
          const zc = s * 66.5;
          addQuad([[18, 6, zc], [26, 6, zc], [-12, 39, zc], [-20, 39, zc]], "#F1F5F9", { unlit: true, stroke: "#FFFFFF", lw: 1.8, zBias: -2 });
          addQuad([[-20, 39, zc], [-12, 39, zc], [2, 68, s * 44], [-6, 68, s * 44]], "#F1F5F9", { unlit: true, stroke: "#FFFFFF", lw: 1.8, zBias: -2 });
        }
        // 3. Quad-Dot Bugatti LED Headlamps + Full-Width Crimson Tail Bar + Quad Titanium Exhausts!
        for (const s of [-1, 1]) {
          for (let d = 0; d < 4; d++) {
            const z0 = s * (24 + d * 6.5);
            addQuad([[fn[0] - 4, 21, z0], [fn[0] - 4, 21, z0 + s * 4], [fn[0] - 4, 24.5, z0 + s * 4], [fn[0] - 4, 24.5, z0]], headlights ? "#FEF9C3" : "#475569", { unlit: true, zBias: -4 });
          }
        }
        for (const ez of [-18, -6, 6, 18]) addBox(rn[0] - 4, rn[0] + 1, 12, 18, ez - 3.5, ez + 3.5, "#CBD5E1", { rawColor: true });
      } else {
        // Sleek LED headlights for Lambo/Ferrari/Monster/Bat-Jet
        for (const s of [-1, 1]) {
          addQuad([[fn[0] + 1, fn[2] - 4, s * 22], [fn[0] + 1, fn[2] - 4, s * (fn[5] - 6)], [fn[0] + 1, fn[2] + 2, s * (fn[5] - 8)], [fn[0] + 1, fn[2] + 2, s * 20]], headlights ? "#FEF9C3" : "#475569", { unlit: true, stroke: "#FFFFFF", lw: 1.2, zBias: -3 });
        }
        if (model === "batjet") {
          for (const s of [-1, 1]) addQuad([[-150, 32, s * 62], [-96, 32, s * 62], [-162, 78, s * 72], [-168, 36, s * 66]], accent, { rawColor: true, stroke: "#38BDF8", lw: 2 });
        }
      }

      // Full-width Crimson Rear LED Lightbar (all hypercars)
      addQuad([[rn[0] - 1.5, rn[2] - 4, -rn[5] * 0.88], [rn[0] - 1.5, rn[2] - 4, rn[5] * 0.88], [rn[0] - 1.5, rn[2] + 2, rn[5] * 0.88], [rn[0] - 1.5, rn[2] + 2, -rn[5] * 0.88]], "#EF4444", { unlit: true, stroke: "#FCA5A5", lw: 2, zBias: -3 });

      // Volumetric 3D Headlight Beams
      if (headlights) {
        for (const s of [-1, 1]) {
          addQuad([[fn[0] + 2, fn[2] - 2, s * 30], [fn[0] + 145, 0, s * 66], [fn[0] + 145, 22, s * 66], [fn[0] + 2, fn[2] + 2, s * 26]], "rgba(254,249,195,0.20)", { unlit: true, stroke: "transparent" });
        }
      }

      // Livery Racing Stripes / Flames / Lightning along sculpted top & flanks
      if (livery === "stripe") {
        for (let i = 0; i < prof.length - 1; i++) {
          const a = prof[i], b = prof[i + 1];
          if ((model !== "monster" && (i === 3 || i === 5)) || (model === "monster" && i === 2)) continue;
          for (const sz of [-10, 10]) {
            addQuad([[a[0], a[3] + 1.2, sz - 4], [b[0], b[3] + 1.2, sz - 4], [b[0], b[3] + 1.2, sz + 4], [a[0], a[3] + 1.2, sz + 4]], "#FFFFFF", { unlit: true, zBias: -2 });
          }
        }
      } else if (livery === "flames") {
        for (const s of [-1, 1]) {
          const zf = s * 66.5;
          addQuad([[118, 14, zf], [104, 24, zf], [22, 32, zf], [-36, 16, zf]], "#F97316", { unlit: true, stroke: "#FEF08A", lw: 2, zBias: -3 });
        }
      } else if (livery === "bolt") {
        for (const s of [-1, 1]) {
          const zf = s * 66.5;
          addQuad([[112, 22, zf], [36, 30, zf], [16, 16, zf], [-64, 24, zf]], "#38BDF8", { unlit: true, stroke: "#FFFFFF", lw: 2, zBias: -3 });
        }
      } else if (livery === "grid") {
        addQuad([[130, 34, -36], [44, 46, -36], [44, 46, 36], [130, 34, 36]], "rgba(56,189,248,0.42)", { unlit: true, stroke: "#38BDF8", lw: 2, zBias: -2 });
      }

      // AERO SPOILER & TWIN JET ROCKET THRUSTERS
      const tailX = rn[0], tailY = rn[3];
      if (spoiler === "active") {
        addBox(tailX - 6, tailX + 18, tailY + 6, tailY + 11, -50, 50, accent, { rawColor: true });
      } else if (spoiler === "gt" || spoiler === "rocket") {
        addBox(tailX + 2, tailX + 12, tailY - 2, tailY + 26, -38, -32, "#0F172A", { rawColor: true });
        addBox(tailX + 2, tailX + 12, tailY - 2, tailY + 26, 32, 38, "#0F172A", { rawColor: true });
        addBox(tailX - 14, tailX + 18, tailY + 24, tailY + 30, -64, 64, "#1E293B", { rawColor: true, stroke: "#38BDF8", lw: 1.5 });
        addBox(tailX - 16, tailX + 18, tailY + 16, tailY + 34, -67, -63, paint, { rawColor: true });
        addBox(tailX - 16, tailX + 18, tailY + 16, tailY + 34, 63, 67, paint, { rawColor: true });
      }
      if (spoiler === "rocket" || revFlame > 0 || burnout) {
        if (spoiler === "rocket") {
          for (const rz of [-22, 22]) addBox(tailX - 16, tailX + 8, 16, 34, rz - 9, rz + 9, "#475569", { rawColor: true, stroke: "#38BDF8", lw: 1.8 });
        }
        const flLen = (revFlame > 0 ? 115 : (burnout ? 74 : 48)) + Math.random() * 24;
        for (const fz of [-16, 16]) {
          addQuad([[tailX - 2, 14, fz - 7], [tailX - flLen, 20, fz], [tailX - 2, 26, fz + 7], [tailX - 2, 20, fz]], "#38BDF8", { unlit: true, stroke: "#FFFFFF", lw: 1.5 });
          addQuad([[tailX - 2, 17, fz - 3.5], [tailX - flLen * 0.62, 20, fz], [tailX - 2, 23, fz + 3.5], [tailX - 2, 20, fz]], "#FEF08A", { unlit: true });
        }
      }

      // CRAZY ROOF & ENGINE MODS!
      const roofTop = model === "monster" ? 96 : (model === "lambo" ? 63 : 71);
      if (roofMod === "turbo") {
        addBox(56, 98, 40, 62, -18, 18, "#CBD5E1", { rawColor: true, stroke: "#FFFFFF", lw: 2 });
        addBox(94, 102, 46, 58, -12, 12, "#EF4444", { unlit: true });
      } else if (roofMod === "police") {
        const flash = Math.floor(tick / 6) % 2 === 0;
        addBox(-24, -6, roofTop, roofTop + 12, -30, -2, flash ? "#EF4444" : "#7F1D1D", { unlit: true, stroke: "#FFFFFF", lw: 1.5 });
        addBox(-24, -6, roofTop, roofTop + 12, 2, 30, flash ? "#1E3A8A" : "#38BDF8", { unlit: true, stroke: "#FFFFFF", lw: 1.5 });
      } else if (roofMod === "rockets") {
        addBox(-42, 12, roofTop + 1, roofTop + 20, -24, 24, "#334155", { rawColor: true, stroke: "#FACC15", lw: 2 });
        for (const mz of [-13, 0, 13]) addBox(10, 24, roofTop + 5, roofTop + 16, mz - 3.5, mz + 3.5, "#EF4444", { unlit: true });
      } else if (roofMod === "crown") {
        addBox(-24, 8, roofTop + 1, roofTop + 24, -20, 20, "#FACC15", { unlit: true, stroke: "#FEF9C3", lw: 2.5 });
      }

      // 4 REALISTIC 3D WHEELS SITTING FLUSH ON THE SHOWROOM FLOOR!
      const wheelY = floorY + wheelR;
      const wheelZ = isBigTire ? 68 : 60;
      const rimCol = wheelStyle === "gold" ? "#FACC15" : wheelStyle === "neon" ? "#38BDF8" : "#E2E8F0";
      const wheelPositions = [[86, wheelY, wheelZ], [86, wheelY, -wheelZ], [-86, wheelY, wheelZ], [-86, wheelY, -wheelZ]];

      for (const [wx, wy, wz] of wheelPositions) {
        const wp = project(wx, wy, wz);
        // Suspension axle strut when lifted!
        if (isBigTire) {
          addBox(wx - 5, wx + 5, wy, liftY + 8, wz * 0.65, wz * 0.92, "#FACC15", { rawColor: true });
        }
        faces.push({
          avgZ: wp.z - 4,
          pr: [wp],
          drawExtra: () => {
            const rad = wheelR * wp.sc;
            const squish = Math.max(0.36, Math.abs(cosY));
            ctx.save(); ctx.translate(wp.x, wp.y);
            ctx.fillStyle = "#090D16"; ctx.strokeStyle = "#334155"; ctx.lineWidth = isBigTire ? 5 : 2.5;
            ctx.beginPath(); ctx.ellipse(0, 0, rad * squish + 4, rad, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
            ctx.fillStyle = burnout ? "#FB923C" : "#EF4444";
            ctx.beginPath(); ctx.ellipse(0, 0, rad * 0.50 * squish, rad * 0.50, 0, -0.7, 0.7); ctx.lineTo(0, 0); ctx.closePath(); ctx.fill();
            ctx.strokeStyle = rimCol; ctx.lineWidth = 3;
            ctx.beginPath(); ctx.ellipse(0, 0, rad * 0.64 * squish, rad * 0.64, 0, 0, Math.PI * 2); ctx.stroke();
            for (let s = 0; s < 5; s++) {
              const a = wheelSpin + s * (Math.PI * 2 / 5);
              ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(Math.cos(a) * rad * 0.62 * squish, Math.sin(a) * rad * 0.62); ctx.stroke();
            }
            ctx.fillStyle = paint; ctx.beginPath(); ctx.arc(0, 0, Math.max(3, rad * 0.16), 0, Math.PI * 2); ctx.fill();
            ctx.restore();
          },
        });
      }

      // Depth-sort back-to-front and render!
      faces.sort((a, b) => b.avgZ - a.avgZ);
      for (const f of faces) {
        if (f.drawExtra) { f.drawExtra(); continue; }
        ctx.save();
        ctx.fillStyle = f.fill; ctx.strokeStyle = f.stroke; ctx.lineWidth = f.lw;
        ctx.beginPath();
        f.pr.forEach((p, idx) => idx ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y));
        ctx.closePath(); ctx.fill();
        if (f.stroke !== "transparent") ctx.stroke();
        ctx.restore();
      }

      // Dyno Burnout Tire Smoke!
      if (!car && burnout && tick % 2 === 0) {
        const rearP = project(-92, floorY + 8, (Math.random() - 0.5) * 90);
        smokes.push({ x: rearP.x, y: rearP.y, vx: (Math.random() - 0.5) * 3.5, vy: -1.4 - Math.random() * 1.6, r: 12, life: 34 });
      }
      smokes = smokes.filter((s) => { s.x += s.vx; s.y += s.vy; s.r += 1.0; s.life--; return s.life > 0; });
      for (const s of smokes) {
        ctx.save(); ctx.globalAlpha = (s.life / 34) * 0.55;
        ctx.fillStyle = "#E2E8F0"; ctx.beginPath(); ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2); ctx.fill();
        ctx.restore();
      }

      if (!car) {
      const modelLabels = { bugatti: "💎 BUGATTI CHIRON W16", lambo: "⚡ LAMBORGHINI AVENTADOR", ferrari: "🏎️ FERRARI CYBER GT", monster: "🛻 MEGA MONSTER TRUCK", batjet: "🛸 HYPER BAT-JET" };
      ctx.fillStyle = "rgba(9,14,32,0.78)";
      ctx.beginPath(); ctx.roundRect(12, h - 42, 260, 30, 15); ctx.fill();
      ctx.strokeStyle = "#FACC15"; ctx.lineWidth = 1.5; ctx.stroke();
      ctx.fillStyle = "#FEF08A"; ctx.font = "900 13px system-ui"; ctx.textAlign = "left"; ctx.textBaseline = "middle";
      ctx.fillText(modelLabels[model] || "HYPERCAR", 24, h - 27);

      }
      rafId = requestAnimationFrame(loop);
    };
    rafId = requestAnimationFrame(loop);

    return () => {
      race.close();
      cancelAnimationFrame(rafId);
      window.removeEventListener("mousemove", onMouseMove);
      window.removeEventListener("mouseup", endDrag);
    };
  }

  window.KidsHypercar3D = { mount: mountExtremeSupercarStudio };
})();
