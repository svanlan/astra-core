/* ASTRA-KIDS Web — EXTREME BUILD WORKSHOPS:
 * 1. 🧱 EXTREME 3D Neon Block City (3D LEGO studs, drag-build, blueprints, TNT physics demolition!)
 * 2. 🤖 Mega Mech Robot Lab (custom weapons/armor, laser blast, jetpack flight, robot dance!)
 * 3. 🦖 Cyber Dino Creator (T-Rex/Dragon/Triceratops + jet wings, laser shades, fire breath, mega stomp!)
 * 4. 🎢 Extreme Coaster & Hot Wheels Track Builder (draw tracks, add loops/ramps/boosts, LIVE RIDE!)
 */
(() => {
  "use strict";
  const K = () => window.KidsWeb;

  function playBuildSfx(type) {
    try {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;
      if (!window._kidsBuildAC) window._kidsBuildAC = new AC();
      const ac = window._kidsBuildAC;
      if (ac.state === "suspended") ac.resume().catch(() => {});
      const now = ac.currentTime;
      const o = ac.createOscillator(), g = ac.createGain();
      if (type === "snap") {
        o.type = "triangle"; o.frequency.setValueAtTime(520, now); o.frequency.exponentialRampToValueAtTime(760, now + 0.06);
        g.gain.setValueAtTime(0.14, now); g.gain.exponentialRampToValueAtTime(0.001, now + 0.08);
        o.connect(g); g.connect(ac.destination); o.start(now); o.stop(now + 0.09);
      } else if (type === "boom") {
        o.type = "sawtooth"; o.frequency.setValueAtTime(160, now); o.frequency.exponentialRampToValueAtTime(28, now + 0.45);
        g.gain.setValueAtTime(0.28, now); g.gain.exponentialRampToValueAtTime(0.001, now + 0.48);
        o.connect(g); g.connect(ac.destination); o.start(now); o.stop(now + 0.50);
      } else if (type === "laser") {
        o.type = "sawtooth"; o.frequency.setValueAtTime(1180, now); o.frequency.exponentialRampToValueAtTime(180, now + 0.24);
        g.gain.setValueAtTime(0.18, now); g.gain.exponentialRampToValueAtTime(0.001, now + 0.26);
        o.connect(g); g.connect(ac.destination); o.start(now); o.stop(now + 0.28);
      } else if (type === "roar") {
        o.type = "sawtooth"; o.frequency.setValueAtTime(190, now); o.frequency.linearRampToValueAtTime(95, now + 0.22);
        o.frequency.linearRampToValueAtTime(240, now + 0.35); o.frequency.exponentialRampToValueAtTime(55, now + 0.65);
        g.gain.setValueAtTime(0.22, now); g.gain.exponentialRampToValueAtTime(0.001, now + 0.68);
        o.connect(g); g.connect(ac.destination); o.start(now); o.stop(now + 0.70);
      } else if (type === "boost") {
        o.type = "triangle"; o.frequency.setValueAtTime(280, now); o.frequency.exponentialRampToValueAtTime(920, now + 0.28);
        g.gain.setValueAtTime(0.18, now); g.gain.exponentialRampToValueAtTime(0.001, now + 0.30);
        o.connect(g); g.connect(ac.destination); o.start(now); o.stop(now + 0.32);
      }
    } catch (_) {}
  }

  // ==================== 1. EXTREME 3D NEON BLOCK CITY ====================
  function mountBlocks(panel, stage, onBack) {
    const el = K().el;
    const COLS = 18, ROWS = 10;
    let col = "#EF4444", btype = "brick2", world = "night", placed = [], backup = null;
    let debris = [], sparks = [], lasers = [], shake = 0, tick = 0, rafId = 0, painting = false;

    const loadBlueprint = (kind) => {
      debris = []; backup = null; placed = [];
      const add = (c, r, w, color, type) => placed.push({ c, r, w, col: color, type });
      if (kind === "castle") {
        for (let r = 5; r <= 9; r++) { add(3, r, 2, "#6366F1", "brick2"); add(13, r, 2, "#6366F1", "brick2"); }
        for (let c = 5; c <= 11; c += 2) { add(c, 7, 2, "#8B5CF6", "brick2"); add(c, 8, 2, "#8B5CF6", "brick2"); add(c, 9, 2, "#8B5CF6", "brick2"); }
        add(8, 8, 2, "#78350F", "door"); add(8, 9, 2, "#78350F", "door");
        add(3, 4, 2, "#EC4899", "roof"); add(13, 4, 2, "#EC4899", "roof");
        add(6, 7, 1, "#38BDF8", "window"); add(11, 7, 1, "#38BDF8", "window");
        add(8, 6, 2, "#FACC15", "turret"); add(1, 9, 1, "#22C55E", "tree"); add(16, 9, 1, "#22C55E", "tree");
        add(8, 5, 1, "#EF4444", "tnt");
      } else if (kind === "space") {
        for (let c = 3; c <= 13; c += 2) add(c, 9, 2, "#334155", "brick2");
        for (let r = 6; r <= 8; r++) { add(4, r, 2, "#0EA5E9", "brick2"); add(12, r, 2, "#0EA5E9", "brick2"); }
        add(6, 8, 4, "#38BDF8", "brick4"); add(7, 7, 2, "#FACC15", "window");
        add(4, 5, 2, "#A855F7", "turret"); add(12, 5, 2, "#A855F7", "turret");
        add(8, 6, 2, "#EF4444", "rocket"); add(15, 9, 1, "#F97316", "lava"); add(2, 9, 1, "#F97316", "lava");
      } else if (kind === "volcano") {
        for (let c = 4; c <= 13; c++) add(c, 9, 1, "#451A03", "brick1");
        for (let c = 5; c <= 12; c++) add(c, 8, 1, "#78350F", "brick1");
        for (let c = 6; c <= 11; c++) add(c, 7, 1, "#9A3412", "brick1");
        for (let c = 7; c <= 10; c++) add(c, 6, 1, "#B91C1C", "brick1");
        add(8, 5, 2, "#F97316", "lava"); add(8, 6, 2, "#F97316", "lava");
        add(2, 9, 1, "#22C55E", "tree"); add(15, 9, 1, "#22C55E", "tree"); add(9, 7, 1, "#EF4444", "tnt");
      } else if (kind === "garage") {
        for (let r = 6; r <= 9; r++) { add(2, r, 2, "#FACC15", "brick2"); add(14, r, 2, "#FACC15", "brick2"); }
        add(4, 5, 4, "#EF4444", "brick4"); add(8, 5, 4, "#EF4444", "brick4"); add(12, 5, 4, "#EF4444", "brick4");
        add(6, 4, 2, "#38BDF8", "turret"); add(10, 4, 2, "#38BDF8", "turret");
        add(3, 7, 1, "#38BDF8", "window"); add(14, 7, 1, "#38BDF8", "window");
        add(8, 9, 2, "#38BDF8", "rocket");
      }
      playBuildSfx("snap");
    };

    const detonate = () => {
      if (!placed.length) return;
      backup = placed.map((b) => ({ ...b }));
      const w = canvas.width || 800, h = canvas.height || 420;
      const cw = w / COLS, ch = h / ROWS;
      debris = placed.map((b) => ({
        x: b.c * cw + (b.w * cw) / 2, y: b.r * ch + ch / 2,
        w: b.w * cw - 4, h: ch - 4, col: b.col, type: b.type,
        vx: (Math.random() - 0.5) * 20, vy: -9 - Math.random() * 14,
        rot: 0, vr: (Math.random() - 0.5) * 0.35,
      }));
      for (let i = 0; i < 48; i++) {
        sparks.push({
          x: w * 0.5 + (Math.random() - 0.5) * 260, y: h * 0.65 + (Math.random() - 0.5) * 140,
          vx: (Math.random() - 0.5) * 18, vy: -6 - Math.random() * 14,
          r: 6 + Math.random() * 12, col: ["#EF4444", "#F97316", "#FACC15", "#FFFFFF"][i % 4], life: 36,
        });
      }
      placed = []; shake = 18;
      playBuildSfx("boom");
      K().speak("Ka-boom! What an awesome blast!");
      buildCtrl();
    };

    const rebuild = () => {
      if (backup) { placed = backup.map((b) => ({ ...b })); debris = []; backup = null; playBuildSfx("snap"); buildCtrl(); }
    };

    const wrap = el("div", { class: "canvas-stage", style: "flex:1;min-height:0" });
    const canvas = el("canvas", { style: "touch-action:none;width:100%;height:100%;display:block" });
    wrap.appendChild(canvas);

    const placeAtClient = (cx, cy) => {
      const r = canvas.getBoundingClientRect();
      const c = Math.max(0, Math.min(COLS - 1, Math.floor(((cx - r.left) / Math.max(1, r.width)) * COLS)));
      const row = Math.max(0, Math.min(ROWS - 1, Math.floor(((cy - r.top) / Math.max(1, r.height)) * ROWS)));
      const bw = btype === "brick4" ? 4 : btype === "brick2" ? 2 : 1;
      const cc = Math.min(COLS - bw, c);
      const exists = placed.find((b) => b.r === row && b.c === cc && b.type === btype && b.col === col && b.w === bw);
      if (exists && btype !== "erase") return;
      placed = placed.filter((b) => !(b.r === row && b.c < cc + bw && b.c + b.w > cc));
      if (btype !== "erase") {
        placed.push({ c: cc, r: row, w: bw, col, type: btype });
        playBuildSfx("snap");
        const cw = (canvas.width || 800) / COLS, ch = (canvas.height || 420) / ROWS;
        for (let i = 0; i < 6; i++) sparks.push({ x: (cc + bw / 2) * cw, y: (row + 0.5) * ch, vx: (Math.random() - 0.5) * 6, vy: -2 - Math.random() * 4, r: 4, col, life: 16 });
      }
    };

    canvas.addEventListener("touchstart", (e) => { e.preventDefault(); painting = true; if (e.touches[0]) placeAtClient(e.touches[0].clientX, e.touches[0].clientY); }, { passive: false });
    canvas.addEventListener("touchmove", (e) => { e.preventDefault(); if (painting && e.touches[0]) placeAtClient(e.touches[0].clientX, e.touches[0].clientY); }, { passive: false });
    canvas.addEventListener("touchend", () => { painting = false; });
    canvas.addEventListener("mousedown", (e) => { painting = true; placeAtClient(e.clientX, e.clientY); });
    canvas.addEventListener("mousemove", (e) => { if (painting) placeAtClient(e.clientX, e.clientY); });
    const onUp = () => { painting = false; };
    window.addEventListener("mouseup", onUp);

    const ctrl = el("div", { class: "workshop-controls" });
    const buildCtrl = () => {
      ctrl.textContent = "";
      const row = (lbl, items, cur, cls, set) => {
        ctrl.appendChild(el("div", { class: "ctrl-label" }, lbl));
        ctrl.appendChild(el("div", { class: "ctrl-row" }, ...items.map((x) =>
          el("button", { type: "button", class: `mini-pill ${cls}${cur === x.k ? " active" : ""}`, onClick: () => { set(x.k); buildCtrl(); } }, x.l)
        )));
      };
      row("3D LEGO & SPECIAL BLOCKS", [
        { k: "brick1", l: "1×1" }, { k: "brick2", l: "2×1" }, { k: "brick4", l: "4×1 Beam" },
        { k: "roof", l: "▲ Roof" }, { k: "window", l: "⊞ Glow Win" }, { k: "door", l: "🚪 Door" },
        { k: "tree", l: "🌳 Tree" }, { k: "lava", l: "🔥 Lava" }, { k: "turret", l: "⚡ Laser" },
        { k: "rocket", l: "🚀 Pad" }, { k: "tnt", l: "💣 TNT" }, { k: "erase", l: "🧽 Erase" },
      ], btype, "purple", (v) => btype = v);

      ctrl.appendChild(el("div", { class: "ctrl-label" }, "BRICK COLOR"));
      ctrl.appendChild(el("div", { class: "ctrl-row" }, ...["#EF4444","#F97316","#FACC15","#22C55E","#06B6D4","#3B82F6","#8B5CF6","#EC4899","#F8FAFC","#475569"].map((c) =>
        el("button", { type: "button", class: `swatch-dot${col === c ? " active" : ""}`, style: `background:${c}`, onClick: () => { col = c; if (btype === "erase") btype = "brick2"; buildCtrl(); } })
      )));

      ctrl.appendChild(el("div", { class: "ctrl-label" }, "INSTANT STARTER BASES"));
      ctrl.appendChild(el("div", { class: "ctrl-row" },
        el("button", { type: "button", class: "mini-pill amber", onClick: () => loadBlueprint("castle") }, "🏰 Castle"),
        el("button", { type: "button", class: "mini-pill", onClick: () => loadBlueprint("space") }, "🚀 Space Base"),
        el("button", { type: "button", class: "mini-pill pink", onClick: () => loadBlueprint("volcano") }, "🌋 Volcano"),
        el("button", { type: "button", class: "mini-pill amber", onClick: () => loadBlueprint("garage") }, "🏎️ Garage")
      ));

      row("WORLD BACKDROP", [
        { k: "night", l: "🌙 Night" }, { k: "day", l: "☀️ City" }, { k: "mars", l: "🌌 Mars" }, { k: "lava", l: "🌋 Lava" },
      ], world, "", (v) => world = v);

      ctrl.appendChild(el("div", { class: "ctrl-label" }, "EXTREME ACTIONS"));
      ctrl.appendChild(el("div", { class: "ctrl-row" },
        el("button", { type: "button", class: "mini-pill red active", style: "width:100%;min-height:52px;font-size:16px;border-radius:16px", onClick: detonate }, "💣 DETONATE BOOM!"),
        backup ? el("button", { type: "button", class: "mini-pill green active", style: "min-height:46px;font-size:15px", onClick: rebuild }, "↩️ Rebuild") : null,
        el("button", { type: "button", class: "mini-pill", style: "min-height:46px;font-size:15px", onClick: () => { placed = []; debris = []; backup = null; buildCtrl(); } }, "🗑️ Clear")
      ));
    };
    loadBlueprint("castle");
    const design = K().designSession();
    [col, btype, world, placed] = design.restore([["col", col], ["btype", btype], ["world", world], ["placed", placed]]);
    buildCtrl();

    panel.appendChild(el("div", { class: "panel-head" },
      el("button", { type: "button", class: "pill-btn", onClick: onBack }, "← Workshops"),
      el("h2", { class: "panel-title", style: "color:#DDD6FE" }, "🧱 EXTREME 3D NEON BLOCK CITY"),
      el("div", { style: "flex:1" }),
      el("button", { type: "button", class: "pill-btn green", onClick: () => design.save(canvas, "block_city", "My Extreme Block City", { col, btype, world, placed }) }, "💾 Save City")
    ));
    panel.appendChild(el("div", { class: "workshop-split" }, ctrl, wrap));
    stage.appendChild(panel);

    const draw3DBrick = (ctx, x, y, w, h, color, type, span) => {
      if (type === "roof") {
        ctx.fillStyle = color; ctx.strokeStyle = "rgba(255,255,255,0.65)"; ctx.lineWidth = 2;
        ctx.beginPath(); ctx.moveTo(x + w / 2, y); ctx.lineTo(x + w, y + h); ctx.lineTo(x, y + h); ctx.closePath(); ctx.fill(); ctx.stroke();
        ctx.fillStyle = "rgba(255,255,255,0.22)";
        ctx.beginPath(); ctx.moveTo(x + w / 2, y); ctx.lineTo(x + w * 0.5, y + h); ctx.lineTo(x, y + h); ctx.closePath(); ctx.fill();
        return;
      }
      if (type === "tree") {
        ctx.fillStyle = "#78350F"; ctx.fillRect(x + w * 0.36, y + h * 0.52, w * 0.28, h * 0.48);
        ctx.fillStyle = "#22C55E"; ctx.strokeStyle = "#86EFAC"; ctx.lineWidth = 2;
        ctx.beginPath(); ctx.moveTo(x + w / 2, y - 6); ctx.lineTo(x + w + 4, y + h * 0.64); ctx.lineTo(x - 4, y + h * 0.64); ctx.closePath(); ctx.fill(); ctx.stroke();
        return;
      }
      if (type === "rocket") {
        ctx.fillStyle = "#334155"; ctx.fillRect(x, y + h * 0.72, w, h * 0.28);
        const cx = x + w / 2, bob = Math.sin(tick * 0.14) * 3;
        ctx.fillStyle = "#F97316"; ctx.beginPath(); ctx.moveTo(cx - 7, y + h * 0.68 + bob); ctx.lineTo(cx, y + h * 0.94 + bob); ctx.lineTo(cx + 7, y + h * 0.68 + bob); ctx.closePath(); ctx.fill();
        ctx.fillStyle = "#F8FAFC"; ctx.beginPath(); ctx.moveTo(cx, y - 14 + bob); ctx.quadraticCurveTo(cx + 16, y + 12 + bob, cx + 11, y + h * 0.72 + bob); ctx.lineTo(cx - 11, y + h * 0.72 + bob); ctx.quadraticCurveTo(cx - 16, y + 12 + bob, cx, y - 14 + bob); ctx.closePath(); ctx.fill();
        ctx.fillStyle = "#38BDF8"; ctx.beginPath(); ctx.arc(cx, y + h * 0.28 + bob, 6, 0, Math.PI * 2); ctx.fill();
        return;
      }
      if (type === "turret") {
        ctx.fillStyle = "#1E293B"; ctx.strokeStyle = "#38BDF8"; ctx.lineWidth = 2;
        ctx.beginPath(); ctx.roundRect(x + 2, y + h * 0.36, w - 4, h * 0.64, 6); ctx.fill(); ctx.stroke();
        ctx.fillStyle = "#38BDF8"; ctx.beginPath(); ctx.arc(x + w / 2, y + h * 0.36, Math.min(w, h) * 0.34, Math.PI, 0); ctx.fill();
        ctx.strokeStyle = "#FACC15"; ctx.lineWidth = 5;
        ctx.beginPath(); ctx.moveTo(x + w / 2, y + h * 0.24); ctx.lineTo(x + w / 2 + Math.sin(tick * 0.08) * 18, y - 8); ctx.stroke();
        return;
      }
      // Standard 3D LEGO Brick with raised top studs & bevel shading!
      const studCount = Math.max(1, span * 2);
      const sw = w / studCount;
      ctx.fillStyle = type === "lava" ? "#F97316" : type === "tnt" ? "#DC2626" : color;
      for (let s = 0; s < studCount; s++) {
        ctx.fillRect(x + s * sw + sw * 0.22, y + 1, sw * 0.56, 6);
        ctx.fillStyle = "rgba(255,255,255,0.35)"; ctx.fillRect(x + s * sw + sw * 0.22, y + 1, sw * 0.56, 2);
        ctx.fillStyle = type === "lava" ? "#F97316" : type === "tnt" ? "#DC2626" : color;
      }
      ctx.fillStyle = type === "lava" ? (tick % 16 < 8 ? "#F97316" : "#EA580C") : type === "tnt" ? "#DC2626" : color;
      ctx.fillRect(x, y + 6, w, h - 6);
      // 3D top highlight + bottom shadow bevel
      ctx.fillStyle = "rgba(255,255,255,0.28)"; ctx.fillRect(x, y + 6, w, 4);
      ctx.fillStyle = "rgba(0,0,0,0.28)"; ctx.fillRect(x, y + h - 5, w, 5);
      ctx.strokeStyle = "rgba(255,255,255,0.45)"; ctx.lineWidth = 1.4; ctx.strokeRect(x, y + 6, w, h - 6);

      if (type === "window") {
        ctx.fillStyle = "#FEF08A"; ctx.fillRect(x + w * 0.2, y + h * 0.28, w * 0.6, h * 0.52);
        ctx.strokeStyle = "#1E293B"; ctx.lineWidth = 2;
        ctx.beginPath(); ctx.moveTo(x + w * 0.5, y + h * 0.28); ctx.lineTo(x + w * 0.5, y + h * 0.8);
        ctx.moveTo(x + w * 0.2, y + h * 0.54); ctx.lineTo(x + w * 0.8, y + h * 0.54); ctx.stroke();
      } else if (type === "door") {
        ctx.fillStyle = "#451A03"; ctx.beginPath(); ctx.roundRect(x + w * 0.2, y + h * 0.16, w * 0.6, h * 0.84, [12, 12, 0, 0]); ctx.fill();
        ctx.fillStyle = "#FACC15"; ctx.beginPath(); ctx.arc(x + w * 0.66, y + h * 0.6, 3.5, 0, Math.PI * 2); ctx.fill();
      } else if (type === "tnt") {
        ctx.fillStyle = "#FFFFFF"; ctx.fillRect(x + 2, y + h * 0.36, w - 4, h * 0.36);
        ctx.fillStyle = "#0F172A"; ctx.font = "900 11px system-ui"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
        ctx.fillText("TNT", x + w / 2, y + h * 0.55);
      } else if (type === "lava") {
        ctx.fillStyle = "#FEF08A"; ctx.fillRect(x + 4, y + h * 0.35 + Math.sin(tick * 0.2 + x) * 3, w - 8, 5);
      }
    };

    const loop = () => {
      const w = Math.max(320, canvas.clientWidth || 720), h = Math.max(260, canvas.clientHeight || 420);
      if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
      const ctx = canvas.getContext("2d"), cw = w / COLS, ch = h / ROWS;
      tick++; if (shake > 0.5) shake *= 0.88;

      ctx.save();
      if (shake > 0.5) ctx.translate((Math.random() - 0.5) * shake, (Math.random() - 0.5) * shake);

      const g = ctx.createLinearGradient(0, 0, 0, h);
      if (world === "night") { g.addColorStop(0, "#05091E"); g.addColorStop(0.65, "#1E1B4B"); g.addColorStop(1, "#0F172A"); }
      else if (world === "day") { g.addColorStop(0, "#0284C7"); g.addColorStop(0.65, "#38BDF8"); g.addColorStop(1, "#BAE6FD"); }
      else if (world === "mars") { g.addColorStop(0, "#1C0A16"); g.addColorStop(0.6, "#7C2D12"); g.addColorStop(1, "#C2410C"); }
      else { g.addColorStop(0, "#1A0505"); g.addColorStop(0.65, "#7F1D1D"); g.addColorStop(1, "#EA580C"); }
      ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);

      if (world === "night" || world === "mars") {
        ctx.fillStyle = "rgba(255,255,255,0.72)";
        for (let s = 0; s < 32; s++) {
          const al = 0.35 + 0.65 * Math.abs(Math.sin(tick * 0.04 + s));
          ctx.globalAlpha = al; ctx.beginPath(); ctx.arc((s * 97) % w, (s * 43) % (h * 0.65), (s % 2) + 1.2, 0, Math.PI * 2); ctx.fill();
        }
        ctx.globalAlpha = 1;
      }

      // Subtle blueprint grid
      ctx.strokeStyle = world === "day" ? "rgba(15,23,42,0.10)" : "rgba(148,163,184,0.11)"; ctx.lineWidth = 1;
      for (let c = 1; c < COLS; c++) { ctx.beginPath(); ctx.moveTo(c * cw, 0); ctx.lineTo(c * cw, h); ctx.stroke(); }
      for (let r = 1; r < ROWS; r++) { ctx.beginPath(); ctx.moveTo(0, r * ch); ctx.lineTo(w, r * ch); ctx.stroke(); }

      // Ground baseplate
      ctx.fillStyle = world === "mars" ? "#9A3412" : world === "lava" ? "#F97316" : "#16A34A";
      ctx.fillRect(0, h - 8, w, 8);

      // Periodic laser turret beams!
      if (tick % 55 === 0) {
        for (const b of placed) {
          if (b.type === "turret") {
            lasers.push({ x1: (b.c + b.w / 2) * cw, y1: b.r * ch, x2: (b.c + b.w / 2) * cw + Math.sin(tick * 0.08) * 140, y2: -20, life: 14 });
          }
        }
      }
      lasers = lasers.filter((l) => {
        ctx.strokeStyle = "#38BDF8"; ctx.lineWidth = 5; ctx.globalAlpha = l.life / 14;
        ctx.beginPath(); ctx.moveTo(l.x1, l.y1); ctx.lineTo(l.x2, l.y2); ctx.stroke();
        ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 2; ctx.stroke();
        ctx.globalAlpha = 1; l.life--; return l.life > 0;
      });

      // Draw placed 3D blocks
      for (const b of placed) draw3DBrick(ctx, b.c * cw + 2, b.r * ch + 2, b.w * cw - 4, ch - 4, b.col, b.type, b.w);

      // Flying TNT debris physics!
      debris = debris.filter((d) => {
        d.x += d.vx; d.y += d.vy; d.vy += 0.58; d.rot += d.vr;
        if (d.y > h - 14) { d.y = h - 14; d.vy *= -0.45; d.vx *= 0.78; }
        ctx.save(); ctx.translate(d.x, d.y); ctx.rotate(d.rot);
        draw3DBrick(ctx, -d.w / 2, -d.h / 2, d.w, d.h, d.col, d.type, 1);
        ctx.restore();
        return true;
      });

      sparks = sparks.filter((p) => {
        p.x += p.vx; p.y += p.vy; p.vy += 0.3; p.life--;
        ctx.globalAlpha = Math.max(0, p.life / 36); ctx.fillStyle = p.col;
        ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2); ctx.fill();
        ctx.globalAlpha = 1; return p.life > 0;
      });

      ctx.restore();
      rafId = requestAnimationFrame(loop);
    };
    rafId = requestAnimationFrame(loop);

    return () => { cancelAnimationFrame(rafId); window.removeEventListener("mouseup", onUp); };
  }

  // ==================== 2. MEGA MECH ROBOT LAB ====================
  function mountMechLab(panel, stage, onBack) {
    const el = K().el;
    let head = "visor", core = "arc", weapon = "plasma", legs = "titan", paint = "#3B82F6", glow = "#38BDF8";
    const design = K().designSession();
    [head, core, weapon, legs, paint, glow] = design.restore([["head", head], ["core", core], ["weapon", weapon], ["legs", legs], ["paint", paint], ["glow", glow]]);
    let laserT = 0, flying = false, dancing = false, flyY = 0, tick = 0, rafId = 0, sparks = [];

    const wrap = el("div", { class: "canvas-stage", style: "flex:1;min-height:0" });
    const canvas = el("canvas", { style: "touch-action:none;width:100%;height:100%;display:block" });
    wrap.appendChild(canvas);

    const ctrl = el("div", { class: "workshop-controls" });
    const buildCtrl = () => {
      ctrl.textContent = "";
      const row = (lbl, items, cur, cls, set) => {
        ctrl.appendChild(el("div", { class: "ctrl-label" }, lbl));
        ctrl.appendChild(el("div", { class: "ctrl-row" }, ...items.map((x) =>
          el("button", { type: "button", class: `mini-pill ${cls}${cur === x.k ? " active" : ""}`, onClick: () => { set(x.k); playBuildSfx("snap"); buildCtrl(); } }, x.l)
        )));
      };
      row("ROBOT HEAD", [
        { k: "visor", l: "🤖 Visor" }, { k: "dino", l: "🦖 Dino" }, { k: "samurai", l: "⚔️ Samurai" }, { k: "astro", l: "👩‍🚀 Dome" }, { k: "crown", l: "👑 King" },
      ], head, "amber", (v) => head = v);
      row("POWER CORE", [
        { k: "arc", l: "⚡ Arc" }, { k: "lava", l: "🔥 Lava" }, { k: "matrix", l: "💎 Cyber" }, { k: "shield", l: "🛡️ Crest" },
      ], core, "pink", (v) => core = v);
      row("MEGA WEAPONS", [
        { k: "plasma", l: "⚡ Plasma" }, { k: "sword", l: "🗡️ Laser Blade" }, { k: "missile", l: "🚀 Missiles" }, { k: "hammer", l: "🔨 Hammer" },
      ], weapon, "purple", (v) => weapon = v);
      row("LEGS & MOBILITY", [
        { k: "titan", l: "🦵 Titan" }, { k: "jets", l: "🚀 Hover Jets" }, { k: "claws", l: "🦖 Claws" }, { k: "treads", l: "🚜 Treads" },
      ], legs, "", (v) => legs = v);

      ctrl.appendChild(el("div", { class: "ctrl-label" }, "ARMOR METALLIC PAINT"));
      ctrl.appendChild(el("div", { class: "ctrl-row" }, ...["#3B82F6","#EF4444","#FACC15","#22C55E","#A855F7","#EC4899","#F97316","#E2E8F0"].map((c) =>
        el("button", { type: "button", class: `swatch-dot${paint === c ? " active" : ""}`, style: `background:${c}`, onClick: () => { paint = c; buildCtrl(); } })
      )));
      ctrl.appendChild(el("div", { class: "ctrl-label" }, "NEON ENERGY GLOW"));
      ctrl.appendChild(el("div", { class: "ctrl-row" }, ...["#38BDF8","#FACC15","#4ADE80","#EC4899","#F97316","#A855F7"].map((c) =>
        el("button", { type: "button", class: `swatch-dot${glow === c ? " active" : ""}`, style: `background:${c}`, onClick: () => { glow = c; buildCtrl(); } })
      )));

      ctrl.appendChild(el("div", { class: "ctrl-label" }, "LIVE BATTLE ACTIONS"));
      ctrl.appendChild(el("div", { class: "ctrl-row" },
        el("button", { type: "button", class: `mini-pill${flying ? " active" : ""}`, onClick: () => { flying = !flying; if (flying) playBuildSfx("boost"); buildCtrl(); } }, flying ? "⏹ Land Mech" : "🚀 Jetpack Fly"),
        el("button", { type: "button", class: `mini-pill pink${dancing ? " active" : ""}`, onClick: () => { dancing = !dancing; if (dancing) K().speak("Engage mega robot dance mode!"); buildCtrl(); } }, dancing ? "⏹ Stop Dance" : "💃 Robot Dance")
      ));
      ctrl.appendChild(el("button", {
        type: "button", class: "pill-btn red active", style: "width:100%;min-height:54px;justify-content:center;font-size:16px;border-radius:16px;border:2px solid #FEF08A;margin-top:6px",
        onClick: () => { laserT = 42; playBuildSfx("laser"); K().speak("Firing mega plasma cannons!"); },
      }, "⚡ FIRE MEGA LASERS!"));
    };
    buildCtrl();

    panel.appendChild(el("div", { class: "panel-head" },
      el("button", { type: "button", class: "pill-btn", onClick: onBack }, "← Workshops"),
      el("h2", { class: "panel-title", style: "color:#38BDF8" }, "🤖 MEGA MECH ROBOT LAB"),
      el("div", { style: "flex:1" }),
      el("button", { type: "button", class: "pill-btn green", onClick: () => design.save(canvas, "robot", "My Mega Mech Robot", { head, core, weapon, legs, paint, glow }) }, "💾 Save Mech")
    ));
    panel.appendChild(el("div", { class: "workshop-split" }, ctrl, wrap));
    stage.appendChild(panel);

    const loop = () => {
      const w = Math.max(320, canvas.clientWidth || 640), h = Math.max(260, canvas.clientHeight || 420);
      if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
      const ctx = canvas.getContext("2d");
      tick++; if (laserT > 0) laserT--;
      flyY += ((flying ? 64 + Math.sin(tick * 0.14) * 14 : 0) - flyY) * 0.14;

      // Robotics Hangar Background
      const bg = ctx.createLinearGradient(0, 0, 0, h);
      bg.addColorStop(0, "#050A1F"); bg.addColorStop(0.65, "#172554"); bg.addColorStop(1, "#0B1120");
      ctx.fillStyle = bg; ctx.fillRect(0, 0, w, h);
      // Disco spotlights when dancing!
      if (dancing) {
        const cols = ["rgba(236,72,153,0.22)", "rgba(56,189,248,0.22)", "rgba(250,204,21,0.22)"];
        for (let i = 0; i < 3; i++) {
          ctx.fillStyle = cols[i];
          const sx = w * (0.2 + i * 0.3) + Math.sin(tick * 0.08 + i * 2) * 90;
          ctx.beginPath(); ctx.moveTo(w * (0.2 + i * 0.3), 0); ctx.lineTo(sx - 65, h); ctx.lineTo(sx + 65, h); ctx.closePath(); ctx.fill();
        }
      }
      // Holographic platform pad
      const cx = w * 0.5 + (laserT > 26 ? (Math.random() - 0.5) * 6 : 0);
      const baseY = h * 0.84;
      ctx.strokeStyle = glow; ctx.lineWidth = 3; ctx.globalAlpha = 0.55;
      ctx.beginPath(); ctx.ellipse(cx, baseY, 155, 28, 0, 0, Math.PI * 2); ctx.stroke();
      ctx.beginPath(); ctx.ellipse(cx, baseY, 110, 18, 0, 0, Math.PI * 2); ctx.stroke();
      ctx.globalAlpha = 1;

      const sc = Math.min(1.08, h / 410);
      const danceBob = dancing ? Math.abs(Math.sin(tick * 0.2)) * 16 : Math.sin(tick * 0.06) * 4;
      const danceTilt = dancing ? Math.sin(tick * 0.15) * 0.14 : 0;
      const armWave = dancing ? Math.sin(tick * 0.25) * 0.65 : (laserT > 0 ? -0.35 : Math.sin(tick * 0.05) * 0.08);

      ctx.save();
      ctx.translate(cx, baseY - 125 * sc - flyY - danceBob);
      ctx.scale(sc, sc);
      ctx.rotate(danceTilt);

      // Jetpack thrusters behind back
      if (flying || legs === "jets") {
        for (const jx of [-56, 56]) {
          ctx.fillStyle = "#334155"; ctx.fillRect(jx - 14, -46, 28, 70);
          const fl = (flying ? 86 : 38) + Math.random() * 24;
          ctx.fillStyle = glow; ctx.beginPath(); ctx.moveTo(jx - 10, 24); ctx.lineTo(jx, 24 + fl); ctx.lineTo(jx + 10, 24); ctx.closePath(); ctx.fill();
          ctx.fillStyle = "#FEF08A"; ctx.beginPath(); ctx.moveTo(jx - 5, 24); ctx.lineTo(jx, 24 + fl * 0.55); ctx.lineTo(jx + 5, 24); ctx.closePath(); ctx.fill();
        }
      }

      // LEGS
      if (legs === "treads") {
        ctx.fillStyle = "#1E293B"; ctx.strokeStyle = "#94A3B8"; ctx.lineWidth = 4;
        ctx.beginPath(); ctx.roundRect(-84, 58, 168, 54, 24); ctx.fill(); ctx.stroke();
        for (let wx = -58; wx <= 58; wx += 29) {
          ctx.fillStyle = glow; ctx.beginPath(); ctx.arc(wx, 85, 13, 0, Math.PI * 2); ctx.fill();
        }
      } else {
        for (const side of [-1, 1]) {
          const lx = side * 34, stepY = dancing ? Math.sin(tick * 0.2 + side) * 10 : 0;
          ctx.fillStyle = "#1E293B"; ctx.fillRect(lx - 14, 46 + stepY, 28, 34);
          ctx.fillStyle = paint; ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 2;
          ctx.beginPath(); ctx.roundRect(lx - 18, 66 + stepY, 36, 46, 8); ctx.fill(); ctx.stroke();
          ctx.fillStyle = glow; ctx.fillRect(lx - 10, 74 + stepY, 20, 8);
          if (legs === "claws") {
            ctx.fillStyle = "#FACC15";
            for (const c of [-12, 0, 12]) { ctx.beginPath(); ctx.moveTo(lx + c - 5, 112 + stepY); ctx.lineTo(lx + c, 128 + stepY); ctx.lineTo(lx + c + 5, 112 + stepY); ctx.closePath(); ctx.fill(); }
          }
        }
      }

      // TORSO ARMOR
      const tg = ctx.createLinearGradient(-64, -55, 64, 55);
      tg.addColorStop(0, "#FFFFFF"); tg.addColorStop(0.22, paint); tg.addColorStop(0.82, paint); tg.addColorStop(1, "#0F172A");
      ctx.fillStyle = tg; ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 2.5;
      ctx.beginPath(); ctx.moveTo(-64, -52); ctx.lineTo(64, -52); ctx.lineTo(48, 52); ctx.lineTo(-48, 52); ctx.closePath(); ctx.fill(); ctx.stroke();

      // POWER CORE
      ctx.fillStyle = "#0F172A"; ctx.beginPath(); ctx.arc(0, -4, 24, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = core === "lava" ? "#F97316" : core === "shield" ? "#FACC15" : glow;
      ctx.beginPath();
      if (core === "matrix") { ctx.rect(-14, -18, 28, 28); }
      else if (core === "shield") { ctx.moveTo(0, -22); ctx.lineTo(18, -10); ctx.lineTo(12, 16); ctx.lineTo(0, 22); ctx.lineTo(-12, 16); ctx.lineTo(-18, -10); ctx.closePath(); }
      else { ctx.arc(0, -4, 17 + Math.sin(tick * 0.16) * 2.5, 0, Math.PI * 2); }
      ctx.fill();
      ctx.fillStyle = "#FFFFFF"; ctx.beginPath(); ctx.arc(0, -4, 7, 0, Math.PI * 2); ctx.fill();

      // ARMS & MEGA WEAPONS
      for (const side of [-1, 1]) {
        ctx.save();
        ctx.translate(side * 68, -36);
        ctx.rotate(side * (armWave + 0.12));
        // Shoulder pauldron
        ctx.fillStyle = paint; ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 2;
        ctx.beginPath(); ctx.roundRect(-22, -20, 44, 34, 12); ctx.fill(); ctx.stroke();
        // Forearm
        ctx.fillStyle = "#1E293B"; ctx.fillRect(-13, 14, 26, 52);
        ctx.fillStyle = paint; ctx.beginPath(); ctx.roundRect(-16, 40, 32, 34, 8); ctx.fill(); ctx.stroke();

        // Weapon attachment
        if (weapon === "plasma") {
          ctx.fillStyle = "#334155"; ctx.fillRect(-14, 72, 28, 36);
          ctx.fillStyle = glow; ctx.fillRect(-9, 102, 18, 12);
          if (laserT > 0) {
            ctx.fillStyle = glow; ctx.fillRect(-8, 110, 16, 280);
            ctx.fillStyle = "#FFFFFF"; ctx.fillRect(-3, 110, 6, 280);
          }
        } else if (weapon === "sword") {
          ctx.fillStyle = "#CBD5E1"; ctx.fillRect(-6, 72, 12, 16);
          ctx.fillStyle = glow; ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 2;
          ctx.beginPath(); ctx.moveTo(-7, 88); ctx.lineTo(7, 88); ctx.lineTo(0, 196); ctx.closePath(); ctx.fill(); ctx.stroke();
        } else if (weapon === "missile") {
          ctx.fillStyle = "#334155"; ctx.strokeStyle = "#FACC15"; ctx.lineWidth = 2;
          ctx.fillRect(-20, -44, 40, 26); ctx.strokeRect(-20, -44, 40, 26);
          for (const mx of [-10, 0, 10]) { ctx.fillStyle = "#EF4444"; ctx.beginPath(); ctx.arc(mx, -31, 4.5, 0, Math.PI * 2); ctx.fill(); }
          if (laserT > 0) {
            const d = (42 - laserT) * 10;
            ctx.fillStyle = "#F97316"; ctx.beginPath(); ctx.arc(0, -46 - d, 9, 0, Math.PI * 2); ctx.fill();
          }
        } else if (weapon === "hammer") {
          ctx.fillStyle = "#94A3B8"; ctx.fillRect(-5, 72, 10, 62);
          ctx.fillStyle = "#FACC15"; ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 2;
          ctx.beginPath(); ctx.roundRect(-28, 126, 56, 30, 8); ctx.fill(); ctx.stroke();
        }
        ctx.restore();
      }

      // HEAD
      ctx.save(); ctx.translate(0, -82);
      ctx.fillStyle = paint; ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 2.5;
      if (head === "astro") {
        ctx.beginPath(); ctx.arc(0, 4, 32, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
        ctx.fillStyle = glow; ctx.beginPath(); ctx.arc(0, 2, 22, 0, Math.PI * 2); ctx.fill();
      } else {
        ctx.beginPath(); ctx.roundRect(-32, -24, 64, 50, 14); ctx.fill(); ctx.stroke();
        if (head === "samurai") {
          ctx.fillStyle = "#FACC15"; ctx.beginPath(); ctx.moveTo(0, -24); ctx.lineTo(-34, -48); ctx.lineTo(-10, -24); ctx.lineTo(10, -24); ctx.lineTo(34, -48); ctx.closePath(); ctx.fill();
        } else if (head === "crown") {
          ctx.fillStyle = "#FACC15"; ctx.beginPath(); ctx.moveTo(-24, -24); ctx.lineTo(-24, -46); ctx.lineTo(-8, -32); ctx.lineTo(0, -52); ctx.lineTo(8, -32); ctx.lineTo(24, -46); ctx.lineTo(24, -24); ctx.closePath(); ctx.fill();
        } else if (head === "dino") {
          ctx.fillStyle = "#FACC15"; for (const sx of [-18, 0, 18]) { ctx.beginPath(); ctx.moveTo(sx - 6, -24); ctx.lineTo(sx, -42); ctx.lineTo(sx + 6, -24); ctx.closePath(); ctx.fill(); }
        }
        // Glowing visor eyes!
        ctx.fillStyle = glow; ctx.beginPath(); ctx.roundRect(-22, -6, 44, 14, 6); ctx.fill();
        ctx.fillStyle = "#FFFFFF"; ctx.fillRect(-16, -3, 32, 4);
      }
      ctx.restore();
      ctx.restore();

      if (laserT > 36) {
        for (let i = 0; i < 6; i++) sparks.push({ x: cx + (Math.random() - 0.5) * 140, y: baseY - 20, vx: (Math.random() - 0.5) * 9, vy: -3 - Math.random() * 6, r: 5, col: glow, life: 22 });
      }
      sparks = sparks.filter((p) => { p.x += p.vx; p.y += p.vy; p.life--; ctx.globalAlpha = p.life / 22; ctx.fillStyle = p.col; ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2); ctx.fill(); ctx.globalAlpha = 1; return p.life > 0; });

      rafId = requestAnimationFrame(loop);
    };
    rafId = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(rafId);
  }

  // ==================== 3. CYBER DINO CREATOR ====================
  function mountDinoLab(panel, stage, onBack) {
    const el = K().el;
    let species = "trex", backMod = "wings", gear = "shades", tailMod = "laser", pattern = "stripes", color = "#22C55E", accent = "#FACC15";
    const design = K().designSession();
    [species, backMod, gear, tailMod, pattern, color, accent] = design.restore([["species", species], ["backMod", backMod], ["gear", gear], ["tailMod", tailMod], ["pattern", pattern], ["color", color], ["accent", accent]]);
    let fireT = 0, stompT = 0, jumpY = 0, jumpVy = 0, tick = 0, rafId = 0, dust = [];

    const wrap = el("div", { class: "canvas-stage", style: "flex:1;min-height:0" });
    const canvas = el("canvas", { style: "touch-action:none;width:100%;height:100%;display:block" });
    wrap.appendChild(canvas);

    const ctrl = el("div", { class: "workshop-controls" });
    const buildCtrl = () => {
      ctrl.textContent = "";
      const row = (lbl, items, cur, cls, set) => {
        ctrl.appendChild(el("div", { class: "ctrl-label" }, lbl));
        ctrl.appendChild(el("div", { class: "ctrl-row" }, ...items.map((x) =>
          el("button", { type: "button", class: `mini-pill ${cls}${cur === x.k ? " active" : ""}`, onClick: () => { set(x.k); playBuildSfx("snap"); buildCtrl(); } }, x.l)
        )));
      };
      row("DINO SPECIES", [
        { k: "trex", l: "🦖 T-Rex" }, { k: "tri", l: "🛡️ Triceratops" }, { k: "stego", l: "🌵 Stego" }, { k: "dragon", l: "🐉 Cyber Dragon" },
      ], species, "amber", (v) => species = v);
      row("BACK SUPER-MOD", [
        { k: "spikes", l: "💎 Crystals" }, { k: "wings", l: "🚀 Jet Wings" }, { k: "fire", l: "🔥 Fire Mane" }, { k: "plates", l: "🛡️ Iron Armor" },
      ], backMod, "pink", (v) => backMod = v);
      row("HEAD GEAR", [
        { k: "shades", l: "😎 Laser Shades" }, { k: "crown", l: "👑 Crown" }, { k: "helmet", l: "🪖 Mech Helm" }, { k: "horn", l: "🦄 Turbo Horn" }, { k: "none", l: "Clean" },
      ], gear, "purple", (v) => gear = v);
      row("TAIL WEAPON & PATTERN", [
        { k: "club", l: "Spiky Club" }, { k: "laser", l: "⚡ Laser Tail" }, { k: "flame", l: "🔥 Flame Whip" },
      ], tailMod, "", (v) => tailMod = v);
      row("SKIN STYLE", [
        { k: "stripes", l: "Stripes" }, { k: "spots", l: "Galaxy" }, { k: "chrome", l: "🤖 Chrome" }, { k: "clean", l: "Smooth" },
      ], pattern, "amber", (v) => pattern = v);

      ctrl.appendChild(el("div", { class: "ctrl-label" }, "DINO COLOR & ACCENT"));
      ctrl.appendChild(el("div", { class: "ctrl-row" }, ...["#22C55E","#EF4444","#3B82F6","#A855F7","#F97316","#06B6D4","#EC4899","#FACC15"].map((c) =>
        el("button", { type: "button", class: `swatch-dot${color === c ? " active" : ""}`, style: `background:${c}`, onClick: () => { color = c; buildCtrl(); } })
      )));
      ctrl.appendChild(el("div", { class: "ctrl-row" }, ...["#FACC15","#38BDF8","#EC4899","#F97316","#FFFFFF","#4ADE80"].map((c) =>
        el("button", { type: "button", class: `swatch-dot${accent === c ? " active" : ""}`, style: `background:${c}`, onClick: () => { accent = c; buildCtrl(); } })
      )));

      ctrl.appendChild(el("div", { class: "ctrl-label" }, "DINO SUPER POWERS"));
      ctrl.appendChild(el("div", { class: "ctrl-row" },
        el("button", { type: "button", class: "mini-pill amber active", onClick: () => { stompT = 26; playBuildSfx("boom"); for (let i = 0; i < 16; i++) dust.push({ x: (canvas.width || 600) * 0.5 + (Math.random() - 0.5) * 140, y: (canvas.height || 400) * 0.82, vx: (Math.random() - 0.5) * 9, vy: -2 - Math.random() * 5, r: 9 + Math.random() * 10, life: 28 }); } }, "💥 Mega Stomp!"),
        el("button", { type: "button", class: "mini-pill active", onClick: () => { jumpVy = 15; playBuildSfx("boost"); } }, "🚀 Super Leap!")
      ));
      ctrl.appendChild(el("button", {
        type: "button", class: "pill-btn red active", style: "width:100%;min-height:54px;justify-content:center;font-size:16px;border-radius:16px;border:2px solid #FEF08A;margin-top:6px",
        onClick: () => { fireT = 48; playBuildSfx("roar"); K().speak("Roooaaar! Super cyber dino fire blast!"); },
      }, "🔥 BREATHE FIRE & ROAR!"));
    };
    buildCtrl();

    panel.appendChild(el("div", { class: "panel-head" },
      el("button", { type: "button", class: "pill-btn", onClick: onBack }, "← Workshops"),
      el("h2", { class: "panel-title", style: "color:#86EFAC" }, "🦖 CYBER DINO CREATOR"),
      el("div", { style: "flex:1" }),
      el("button", { type: "button", class: "pill-btn green", onClick: () => design.save(canvas, "dino", "My Cyber Super-Dino", { species, backMod, gear, tailMod, pattern, color, accent }) }, "💾 Save Dino")
    ));
    panel.appendChild(el("div", { class: "workshop-split" }, ctrl, wrap));
    stage.appendChild(panel);

    const loop = () => {
      const w = Math.max(320, canvas.clientWidth || 640), h = Math.max(260, canvas.clientHeight || 420);
      if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
      const ctx = canvas.getContext("2d");
      tick++; if (fireT > 0) fireT--; if (stompT > 0) stompT--;
      jumpY += jumpVy;
      if (jumpY > 0 || jumpVy > 0) jumpVy -= 0.72;
      if (jumpY < 0) { jumpY = 0; jumpVy = 0; stompT = 14; }

      ctx.save();
      if (stompT > 0) ctx.translate((Math.random() - 0.5) * stompT * 0.55, (Math.random() - 0.5) * stompT * 0.55);

      // Volcanic Neon Jungle Backdrop
      const bg = ctx.createLinearGradient(0, 0, 0, h);
      bg.addColorStop(0, "#090821"); bg.addColorStop(0.58, "#1E1B4B"); bg.addColorStop(0.76, "#14532D"); bg.addColorStop(1, "#052E16");
      ctx.fillStyle = bg; ctx.fillRect(0, 0, w, h);
      // Distant glowing volcano
      ctx.fillStyle = "#1E1B4B"; ctx.beginPath(); ctx.moveTo(w * 0.55, h * 0.76); ctx.lineTo(w * 0.74, h * 0.24); ctx.lineTo(w * 0.80, h * 0.24); ctx.lineTo(w * 0.98, h * 0.76); ctx.closePath(); ctx.fill();
      ctx.fillStyle = "#F97316"; ctx.beginPath(); ctx.arc(w * 0.77, h * 0.24, 18, 0, Math.PI * 2); ctx.fill();

      const groundY = h * 0.82, cx = w * 0.48, sc = Math.min(1.06, h / 400);
      if (stompT > 0) {
        ctx.strokeStyle = "#FACC15"; ctx.lineWidth = 4; ctx.globalAlpha = stompT / 26;
        ctx.beginPath(); ctx.ellipse(cx, groundY, (28 - stompT) * 10, (28 - stompT) * 2.2, 0, 0, Math.PI * 2); ctx.stroke();
        ctx.globalAlpha = 1;
      }

      const bodyCol = pattern === "chrome" ? "#94A3B8" : color;
      ctx.save(); ctx.translate(cx, groundY - 82 * sc - jumpY); ctx.scale(sc, sc);
      const breath = Math.sin(tick * 0.08) * 3;

      // Back Super-Mod (Jet Wings / Crystal Spikes / Fire Mane)
      if (backMod === "wings") {
        const flap = Math.sin(tick * (jumpY > 0 ? 0.5 : 0.12)) * 18;
        ctx.fillStyle = accent; ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 2.5;
        ctx.beginPath(); ctx.moveTo(-25, -26); ctx.lineTo(-105, -108 + flap); ctx.lineTo(-18, -76 + flap * 0.5); ctx.lineTo(15, -32); ctx.closePath(); ctx.fill(); ctx.stroke();
        // Jet thruster on wing!
        ctx.fillStyle = "#38BDF8"; ctx.beginPath(); ctx.moveTo(-88, -86 + flap); ctx.lineTo(-142 - Math.random() * 18, -76 + flap); ctx.lineTo(-76, -66 + flap); ctx.closePath(); ctx.fill();
      } else {
        for (let i = 0; i < 6; i++) {
          const sx = -95 + i * 26, sy = -18 - Math.sin((i / 5) * Math.PI) * 34;
          ctx.fillStyle = backMod === "fire" ? (i % 2 ? "#F97316" : "#FACC15") : accent;
          ctx.beginPath(); ctx.moveTo(sx - 10, sy + 12); ctx.lineTo(sx, sy - 24 - (backMod === "fire" ? Math.random() * 8 : 0)); ctx.lineTo(sx + 10, sy + 12); ctx.closePath(); ctx.fill();
        }
      }

      // Sweeping Tail + Tail Weapon!
      ctx.fillStyle = bodyCol; ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 2.5;
      ctx.beginPath(); ctx.moveTo(-45, 0); ctx.quadraticCurveTo(-125, -10, -172, -32 + Math.sin(tick * 0.12) * 10);
      ctx.quadraticCurveTo(-120, 34, -36, 36); ctx.closePath(); ctx.fill(); ctx.stroke();
      const tx = -172, ty = -32 + Math.sin(tick * 0.12) * 10;
      if (tailMod === "club") {
        ctx.fillStyle = accent; ctx.beginPath(); ctx.arc(tx, ty, 18, 0, Math.PI * 2); ctx.fill();
      } else if (tailMod === "laser") {
        ctx.fillStyle = "#38BDF8"; ctx.beginPath(); ctx.moveTo(tx, ty - 12); ctx.lineTo(tx - 38, ty); ctx.lineTo(tx, ty + 12); ctx.closePath(); ctx.fill();
      } else if (tailMod === "flame") {
        ctx.fillStyle = "#F97316"; ctx.beginPath(); ctx.arc(tx - 10, ty, 16 + Math.random() * 6, 0, Math.PI * 2); ctx.fill();
      }

      // Legs
      ctx.fillStyle = bodyCol;
      for (const lx of [-34, 24]) {
        ctx.beginPath(); ctx.roundRect(lx - 18, 22, 36, 62, 14); ctx.fill(); ctx.stroke();
        ctx.fillStyle = "#FEF9C3"; ctx.fillRect(lx + 10, 74, 14, 10);
        ctx.fillStyle = bodyCol;
      }

      // Muscular Dino Torso
      ctx.beginPath(); ctx.ellipse(0, 6 + breath, 76, 48, -0.15, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      if (pattern === "stripes") {
        ctx.fillStyle = accent; ctx.globalAlpha = 0.65;
        for (const sx of [-28, -4, 20]) ctx.fillRect(sx, -24 + breath, 12, 40);
        ctx.globalAlpha = 1;
      } else if (pattern === "spots") {
        ctx.fillStyle = accent;
        for (const [px, py] of [[-25, -4], [0, 12], [24, -8], [-8, -16]]) { ctx.beginPath(); ctx.arc(px, py + breath, 8, 0, Math.PI * 2); ctx.fill(); }
      }

      // Neck & Head
      const hx = species === "tri" ? 86 : 74, hy = (species === "tri" ? -26 : -62) + breath;
      ctx.fillStyle = bodyCol;
      ctx.beginPath(); ctx.moveTo(32, -16); ctx.lineTo(hx - 14, hy + 20); ctx.lineTo(hx + 16, hy + 26); ctx.lineTo(54, 26); ctx.closePath(); ctx.fill();
      // Triceratops Frill
      if (species === "tri") {
        ctx.fillStyle = accent; ctx.beginPath(); ctx.arc(hx - 18, hy - 6, 38, Math.PI * 0.65, Math.PI * 1.9); ctx.fill(); ctx.stroke();
      }
      // Head Jaw
      ctx.fillStyle = bodyCol; ctx.beginPath(); ctx.roundRect(hx - 24, hy - 26, 78, 48, 18); ctx.fill(); ctx.stroke();
      // Sharp White Teeth!
      ctx.fillStyle = "#FFFFFF";
      for (let t = 0; t < 4; t++) { ctx.beginPath(); ctx.moveTo(hx + 6 + t * 11, hy + 18); ctx.lineTo(hx + 11 + t * 11, hy + 30); ctx.lineTo(hx + 16 + t * 11, hy + 18); ctx.closePath(); ctx.fill(); }
      // Eye
      ctx.fillStyle = "#FEF08A"; ctx.beginPath(); ctx.arc(hx + 12, hy - 8, 9, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = "#0F172A"; ctx.beginPath(); ctx.arc(hx + 14, hy - 8, 4, 0, Math.PI * 2); ctx.fill();

      // Head Gear!
      if (gear === "shades") {
        ctx.fillStyle = "#0F172A"; ctx.strokeStyle = "#38BDF8"; ctx.lineWidth = 2.5;
        ctx.beginPath(); ctx.roundRect(hx - 2, hy - 18, 34, 16, 4); ctx.fill(); ctx.stroke();
        ctx.fillStyle = "#38BDF8"; ctx.fillRect(hx + 2, hy - 14, 26, 5);
      } else if (gear === "crown") {
        ctx.fillStyle = "#FACC15"; ctx.beginPath(); ctx.moveTo(hx - 16, hy - 24); ctx.lineTo(hx - 16, hy - 48); ctx.lineTo(hx - 4, hy - 34); ctx.lineTo(hx + 6, hy - 54); ctx.lineTo(hx + 16, hy - 34); ctx.lineTo(hx + 26, hy - 46); ctx.lineTo(hx + 26, hy - 24); ctx.closePath(); ctx.fill();
      } else if (gear === "helmet") {
        ctx.fillStyle = "#CBD5E1"; ctx.strokeStyle = "#38BDF8"; ctx.lineWidth = 2.5;
        ctx.beginPath(); ctx.arc(hx + 8, hy - 16, 30, Math.PI, 0); ctx.closePath(); ctx.fill(); ctx.stroke();
      } else if (gear === "horn" || species === "tri") {
        ctx.fillStyle = "#FEF08A"; ctx.beginPath(); ctx.moveTo(hx + 46, hy - 16); ctx.lineTo(hx + 78, hy - 44); ctx.lineTo(hx + 54, hy - 4); ctx.closePath(); ctx.fill();
      }

      // ROARING FIRE / PLASMA BREATH!!
      if (fireT > 0) {
        const fl = 175 + Math.random() * 55;
        const fg = ctx.createLinearGradient(hx + 50, hy + 10, hx + 50 + fl, hy + 10);
        fg.addColorStop(0, "#FFFFFF"); fg.addColorStop(0.25, "#FACC15"); fg.addColorStop(0.65, "#F97316"); fg.addColorStop(1, "rgba(239,68,68,0)");
        ctx.fillStyle = fg;
        ctx.beginPath(); ctx.moveTo(hx + 48, hy + 2); ctx.lineTo(hx + 48 + fl, hy - 36); ctx.lineTo(hx + 48 + fl, hy + 52); ctx.lineTo(hx + 48, hy + 22); ctx.closePath(); ctx.fill();
      }

      ctx.restore();

      dust = dust.filter((d) => { d.x += d.vx; d.y += d.vy; d.life--; ctx.globalAlpha = d.life / 28; ctx.fillStyle = "#CBD5E1"; ctx.beginPath(); ctx.arc(d.x, d.y, d.r, 0, Math.PI * 2); ctx.fill(); ctx.globalAlpha = 1; return d.life > 0; });
      ctx.restore();
      rafId = requestAnimationFrame(loop);
    };
    rafId = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(rafId);
  }

  // ==================== 4. EXTREME COASTER & HOT WHEELS TRACK BUILDER ====================
  function mountTrackBuilder(panel, stage, onBack) {
    const el = K().el;
    let ride = "bugatti", world = "tokyo", points = [], boosts = [], riding = false, drawing = false;
    const design = K().designSession();
    [ride, world, points, boosts] = design.restore([["ride", ride], ["world", world], ["points", points], ["boosts", boosts]]);
    let rideIdx = 0, rideSpeed = 3.2, stuntScore = 0, sparks = [], tick = 0, rafId = 0;

    const wrap = el("div", { class: "canvas-stage", style: "flex:1;min-height:0" });
    const canvas = el("canvas", { style: "touch-action:none;width:100%;height:100%;display:block" });
    wrap.appendChild(canvas);

    const makePresetTrack = (kind) => {
      const w = canvas.clientWidth || 720, h = canvas.clientHeight || 400;
      points = []; boosts = []; riding = false; rideIdx = 0; stuntScore = 0;
      const base = h * 0.72;
      if (kind === "crazy") {
        for (let i = 0; i <= 24; i++) points.push({ x: 30 + i * 7, y: base - Math.sin((i / 24) * Math.PI) * 55 });
        // GIANT 360° LOOP-DE-LOOP!!
        const lx = 260, ly = base - 95, lr = 85;
        for (let a = 0; a <= 42; a++) {
          const ang = Math.PI * 0.5 - (a / 42) * Math.PI * 2;
          points.push({ x: lx + Math.cos(ang) * lr + a * 0.8, y: ly + Math.sin(ang) * lr });
        }
        boosts.push(points.length - 44);
        // Mega Camelback Hills + Boost!
        const sx = points[points.length - 1].x;
        for (let i = 1; i <= 48; i++) {
          const t = i / 48;
          points.push({ x: sx + t * Math.max(260, w - sx - 40), y: base - Math.abs(Math.sin(t * Math.PI * 2.5)) * 135 });
        }
        boosts.push(Math.floor(points.length * 0.74));
      } else if (kind === "loop") {
        const last = points.length ? points[points.length - 1] : { x: 40, y: base };
        const lx = Math.min(w - 110, last.x + 85), ly = Math.max(105, last.y - 82), lr = 78;
        for (let a = 0; a <= 36; a++) {
          const ang = Math.PI * 0.5 - (a / 36) * Math.PI * 2;
          points.push({ x: lx + Math.cos(ang) * lr + a * 0.6, y: ly + Math.sin(ang) * lr });
        }
        boosts.push(Math.max(0, points.length - 36));
      } else if (kind === "hill") {
        const last = points.length ? points[points.length - 1] : { x: 40, y: base };
        for (let i = 1; i <= 24; i++) {
          const t = i / 24;
          points.push({ x: Math.min(w - 30, last.x + t * 180), y: last.y - Math.sin(t * Math.PI) * 145 });
        }
      } else if (kind === "boost") {
        const last = points.length ? points[points.length - 1] : { x: 40, y: base };
        boosts.push(points.length);
        for (let i = 1; i <= 16; i++) points.push({ x: Math.min(w - 30, last.x + i * 10), y: last.y });
      }
      playBuildSfx("snap");
    };

    const addPt = (cx, cy) => {
      const r = canvas.getBoundingClientRect();
      const x = Math.max(16, Math.min(r.width - 16, cx - r.left));
      const y = Math.max(24, Math.min(r.height - 24, cy - r.top));
      const prev = points[points.length - 1];
      if (!prev || Math.hypot(x - prev.x, y - prev.y) >= 10) points.push({ x, y });
    };

    canvas.addEventListener("touchstart", (e) => { e.preventDefault(); riding = false; drawing = true; if (e.touches[0]) addPt(e.touches[0].clientX, e.touches[0].clientY); }, { passive: false });
    canvas.addEventListener("touchmove", (e) => { e.preventDefault(); if (drawing && e.touches[0]) addPt(e.touches[0].clientX, e.touches[0].clientY); }, { passive: false });
    canvas.addEventListener("touchend", () => { drawing = false; });
    canvas.addEventListener("mousedown", (e) => { riding = false; drawing = true; addPt(e.clientX, e.clientY); });
    canvas.addEventListener("mousemove", (e) => { if (drawing) addPt(e.clientX, e.clientY); });
    const onUp = () => { drawing = false; };
    window.addEventListener("mouseup", onUp);

    const ctrl = el("div", { class: "workshop-controls" });
    const buildCtrl = () => {
      ctrl.textContent = "";
      const row = (lbl, items, cur, cls, set) => {
        ctrl.appendChild(el("div", { class: "ctrl-label" }, lbl));
        ctrl.appendChild(el("div", { class: "ctrl-row" }, ...items.map((x) =>
          el("button", { type: "button", class: `mini-pill ${cls}${cur === x.k ? " active" : ""}`, onClick: () => { set(x.k); buildCtrl(); } }, x.l)
        )));
      };
      row("CHOOSE YOUR RIDE", [
        { k: "bugatti", l: "💎 Bugatti" }, { k: "monster", l: "🛻 Monster" }, { k: "coaster", l: "🎢 Coaster" }, { k: "rocket", l: "🚀 Sled" }, { k: "dino", l: "🦖 Dino" },
      ], ride, "amber", (v) => ride = v);

      ctrl.appendChild(el("div", { class: "ctrl-label" }, "ADD STUNT PIECES (OR DRAW!)"));
      ctrl.appendChild(el("div", { class: "ctrl-row" },
        el("button", { type: "button", class: "mini-pill pink", onClick: () => makePresetTrack("loop") }, "⭕ +360° Loop"),
        el("button", { type: "button", class: "mini-pill purple", onClick: () => makePresetTrack("hill") }, "🏔️ +Mega Hill"),
        el("button", { type: "button", class: "mini-pill amber", onClick: () => makePresetTrack("boost") }, "⚡ +Turbo Boost"),
        el("button", { type: "button", class: "mini-pill active", onClick: () => makePresetTrack("crazy") }, "🎲 Crazy Track!"),
        el("button", { type: "button", class: "mini-pill", onClick: () => { points = []; boosts = []; riding = false; } }, "🗑️ Clear")
      ));

      row("TRACK WORLD", [
        { k: "tokyo", l: "🌃 Neon" }, { k: "volcano", l: "🌋 Volcano" }, { k: "space", l: "🌌 Space" }, { k: "rainbow", l: "🌈 Rainbow" },
      ], world, "purple", (v) => world = v);

      ctrl.appendChild(el("div", { style: "font-size:13px;color:#BAE6FD;line-height:1.4;padding:4px 2px" }, "👆 Draw ANY wild loop or jump with your finger, then hit RIDE TRACK!"));
      ctrl.appendChild(el("button", {
        type: "button", class: `pill-btn ${riding ? "red active" : "green active"}`,
        style: "width:100%;min-height:56px;justify-content:center;font-size:18px;border-radius:16px;border:2px solid #FEF08A;margin-top:6px",
        onClick: () => {
          if (points.length < 4) makePresetTrack("crazy");
          riding = !riding;
          if (riding) { rideIdx = 0; rideSpeed = 3.2; stuntScore = 0; playBuildSfx("boost"); K().speak("Hold on tight! Here we go!"); }
          buildCtrl();
        },
      }, riding ? "⏹ STOP RIDE" : "▶️ RIDE TRACK!"));
    };
    buildCtrl();

    panel.appendChild(el("div", { class: "panel-head" },
      el("button", { type: "button", class: "pill-btn", onClick: onBack }, "← Workshops"),
      el("h2", { class: "panel-title", style: "color:#F9A8D4" }, "🎢 EXTREME COASTER & TRACK BUILDER"),
      el("div", { style: "flex:1" }),
      el("button", { type: "button", class: "pill-btn green", onClick: () => design.save(canvas, "track", "My Extreme Stunt Track", { ride, world, points, boosts }) }, "💾 Save Track")
    ));
    panel.appendChild(el("div", { class: "workshop-split" }, ctrl, wrap));
    stage.appendChild(panel);
    if (!K().state.editingDesign?.id) requestAnimationFrame(() => makePresetTrack("crazy"));

    const loop = () => {
      const w = Math.max(320, canvas.clientWidth || 640), h = Math.max(260, canvas.clientHeight || 420);
      if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
      const ctx = canvas.getContext("2d");
      tick++;

      // World backdrop
      const bg = ctx.createLinearGradient(0, 0, 0, h);
      if (world === "tokyo") { bg.addColorStop(0, "#09041A"); bg.addColorStop(0.62, "#2E1065"); bg.addColorStop(1, "#090D1F"); }
      else if (world === "volcano") { bg.addColorStop(0, "#1C0806"); bg.addColorStop(0.62, "#7C2D12"); bg.addColorStop(1, "#180A08"); }
      else if (world === "space") { bg.addColorStop(0, "#020617"); bg.addColorStop(1, "#0F172A"); }
      else { bg.addColorStop(0, "#0284C7"); bg.addColorStop(0.55, "#A855F7"); bg.addColorStop(1, "#EC4899"); }
      ctx.fillStyle = bg; ctx.fillRect(0, 0, w, h);

      // Draw Hot Wheels / Coaster Support Pillars + Glowing Neon Rails!
      if (points.length > 1) {
        ctx.strokeStyle = "rgba(148,163,184,0.28)"; ctx.lineWidth = 4;
        for (let i = 0; i < points.length; i += 8) {
          ctx.beginPath(); ctx.moveTo(points[i].x, points[i].y); ctx.lineTo(points[i].x, h); ctx.stroke();
        }
        // Orange Hot Wheels Outer Track + Neon Core
        ctx.lineCap = "round"; ctx.lineJoin = "round";
        ctx.strokeStyle = "#F97316"; ctx.lineWidth = 14;
        ctx.beginPath(); points.forEach((p, i) => i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y)); ctx.stroke();
        ctx.strokeStyle = "#FEF08A"; ctx.lineWidth = 4; ctx.stroke();

        // Boost chevrons
        for (const bi of boosts) {
          const bp = points[bi];
          if (!bp) continue;
          ctx.fillStyle = "#38BDF8"; ctx.beginPath(); ctx.arc(bp.x, bp.y, 12 + Math.sin(tick * 0.2) * 3, 0, Math.PI * 2); ctx.fill();
          ctx.fillStyle = "#FFFFFF"; ctx.font = "900 13px system-ui"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
          ctx.fillText("⚡", bp.x, bp.y);
        }
      }

      // Live Physics Ride Animation!
      if (riding && points.length > 2) {
        const i0 = Math.floor(rideIdx);
        const p0 = points[i0], p1 = points[Math.min(points.length - 1, i0 + 1)];
        const ang = Math.atan2(p1.y - p0.y, p1.x - p0.x);
        // Gravity speeds you up downhill and blasts on boost pads!
        rideSpeed = Math.max(1.2, Math.min(4.8, rideSpeed + Math.sin(ang) * 0.14));
        if (boosts.some((b) => Math.abs(b - i0) < 3)) { rideSpeed = 4.6; playBuildSfx("boost"); }
        rideIdx += rideSpeed * 0.45;
        stuntScore += Math.round(rideSpeed * 2);
        if (rideIdx >= points.length - 1) { rideIdx = 0; rideSpeed = 3.2; }

        // Rainbow nitro sparks behind ride!
        const cols = ["#38BDF8", "#FACC15", "#EC4899", "#4ADE80", "#F97316"];
        sparks.push({ x: p0.x, y: p0.y, vx: -Math.cos(ang) * 4 + (Math.random() - 0.5) * 2, vy: -Math.sin(ang) * 4 + (Math.random() - 0.5) * 2, r: 6, col: cols[tick % cols.length], life: 18 });

        ctx.save(); ctx.translate(p0.x, p0.y); ctx.rotate(ang);
        ctx.translate(0, -16);
        if (ride === "bugatti") {
          ctx.fillStyle = "#2563EB"; ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 2;
          ctx.beginPath(); ctx.roundRect(-24, -10, 48, 18, 8); ctx.fill(); ctx.stroke();
          ctx.fillStyle = "#0F172A"; ctx.fillRect(-10, -16, 20, 9);
          ctx.fillStyle = "#38BDF8"; ctx.beginPath(); ctx.arc(-14, 8, 7, 0, Math.PI * 2); ctx.arc(14, 8, 7, 0, Math.PI * 2); ctx.fill();
        } else if (ride === "monster") {
          ctx.fillStyle = "#EF4444"; ctx.strokeStyle = "#FEF08A"; ctx.lineWidth = 2;
          ctx.fillRect(-22, -16, 44, 18); ctx.strokeRect(-22, -16, 44, 18);
          ctx.fillStyle = "#0F172A"; ctx.beginPath(); ctx.arc(-14, 8, 11, 0, Math.PI * 2); ctx.arc(14, 8, 11, 0, Math.PI * 2); ctx.fill();
        } else {
          ctx.font = "34px system-ui"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
          ctx.fillText(ride === "coaster" ? "🎢" : ride === "rocket" ? "🚀" : "🦖", 0, 0);
        }
        ctx.restore();

        // Live MPH Speedometer & Stunt Score HUD
        const mph = Math.round(rideSpeed * 64);
        ctx.fillStyle = "rgba(9,14,32,0.82)"; ctx.beginPath(); ctx.roundRect(12, 12, 230, 34, 17); ctx.fill();
        ctx.strokeStyle = "#38BDF8"; ctx.lineWidth = 1.5; ctx.stroke();
        ctx.fillStyle = "#FEF08A"; ctx.font = "900 13px system-ui"; ctx.textAlign = "left"; ctx.textBaseline = "middle";
        ctx.fillText(`⚡ ${mph} MPH  ·  ★ ${stuntScore} STUNT PTS`, 24, 29);
      }

      sparks = sparks.filter((s) => { s.x += s.vx; s.y += s.vy; s.life--; ctx.globalAlpha = s.life / 18; ctx.fillStyle = s.col; ctx.beginPath(); ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2); ctx.fill(); ctx.globalAlpha = 1; return s.life > 0; });

      rafId = requestAnimationFrame(loop);
    };
    rafId = requestAnimationFrame(loop);
    return () => { cancelAnimationFrame(rafId); window.removeEventListener("mouseup", onUp); };
  }

  window.KidsBuildExtreme = { mountBlocks, mountMechLab, mountDinoLab, mountTrackBuilder };
})();
