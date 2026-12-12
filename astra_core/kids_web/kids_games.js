/* ASTRA-KIDS Web — Games Arcade (All 5 60fps Touch Games for 9.7" iPad) */
(() => {
  "use strict";
  const K = () => window.KidsWeb;

  function drawStar(ctx, cx, cy, r, fill, stroke) {
    ctx.save(); ctx.beginPath();
    for (let i = 0; i < 10; i++) {
      const a = (i * Math.PI / 5) - Math.PI / 2;
      const rad = i % 2 === 0 ? r : r * 0.46;
      if (i === 0) ctx.moveTo(cx + Math.cos(a) * rad, cy + Math.sin(a) * rad);
      else ctx.lineTo(cx + Math.cos(a) * rad, cy + Math.sin(a) * rad);
    }
    ctx.closePath(); ctx.fillStyle = fill; ctx.fill();
    if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = 2; ctx.stroke(); }
    ctx.restore();
  }

  function playTone(freq, dur = 0.22) {
    try {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;
      if (!window._kidsAC) window._kidsAC = new AC();
      const ac = window._kidsAC;
      const osc = ac.createOscillator(), gain = ac.createGain();
      osc.type = "sine"; osc.frequency.value = freq;
      gain.gain.setValueAtTime(0.22, ac.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.001, ac.currentTime + dur);
      osc.connect(gain); gain.connect(ac.destination);
      osc.start(); osc.stop(ac.currentTime + dur);
    } catch (_) {}
  }

  function renderGames(stage) {
    const el = K().el;
    let activeGame = "hub";
    let rafId = 0;
    let timers = [];
    const cleanup = () => {
      cancelAnimationFrame(rafId);
      timers.forEach((t) => clearTimeout(t));
      timers = [];
    };

    function draw() {
      cleanup();
      stage.textContent = "";
      const panel = el("div", { class: "kids-panel" });

      if (activeGame === "hub") {
        panel.appendChild(
          el("div", { class: "panel-head" },
            el("h2", { class: "panel-title", style: "color:#DDD6FE" }, "🎮 ASTRA-KIDS GAMES ARCADE"),
            el("span", { style: "color:#A5B4FC;font-size:13px;margin-left:auto" }, "Pick a game to play!")
          )
        );
        const cards = [
          { k: "racer",  icon: "🏎️", title: "Supercar Turbo Dash",  sub: "Dodge cones, grab stars & hit TURBO!", c1: "#F59E0B", c2: "#78350F" },
          { k: "rocket", icon: "🚀", title: "Rocket Star Collector", sub: "Fly through the cosmic nebula!",       c1: "#3B82F6", c2: "#1E1B4B" },
          { k: "memory", icon: "🃏", title: "Cosmic Memory Match",   sub: "Flip cards & find matching pairs!",    c1: "#8B5CF6", c2: "#3B0764" },
          { k: "simon",  icon: "🎵", title: "ASTRA Glow Simon",      sub: "Watch & repeat the glowing beats!",    c1: "#EC4899", c2: "#831843" },
          { k: "bubble", icon: "🫧", title: "Neon Bubble Pop",       sub: "Pop glowing space bubbles fast!",      c1: "#06B6D4", c2: "#164E63" },
        ];
        panel.appendChild(
          el("div", { class: "scroll-grid", style: "grid-template-columns:repeat(3,1fr);gap:14px" },
            ...cards.map((c) =>
              el("button", {
                type: "button",
                class: "media-card",
                style: `height:218px;background:linear-gradient(155deg,${c.c1},${c.c2});align-items:center;justify-content:center;text-align:center;gap:8px`,
                onClick: () => { activeGame = c.k; draw(); },
              },
                el("div", { style: "font-size:58px" }, c.icon),
                el("div", { style: "font-size:20px;font-weight:900" }, c.title),
                el("div", { style: "font-size:13px;color:rgba(255,255,255,0.85)" }, c.sub)
              )
            )
          )
        );
        stage.appendChild(panel);
        return;
      }

      if (activeGame === "racer") return mountRacer(panel);
      if (activeGame === "rocket") return mountRocket(panel);
      if (activeGame === "memory") return mountMemory(panel);
      if (activeGame === "simon") return mountSimon(panel);
      if (activeGame === "bubble") return mountBubble(panel);
    }

    // ---- 1. SUPERCAR TURBO DASH ----
    function mountRacer(panel) {
      let lane = 1, carX = 0.5, roadOff = 0, score = 0, best = 0, turbo = 0, bounce = 0, tick = 0;
      let items = [
        { lane: 0, y: 120, kind: "cone" },
        { lane: 1, y: 210, kind: "star" },
        { lane: 2, y: 80, kind: "turbo" },
      ];
      let popups = [];
      const scoreBadge = el("span", { class: "pill-btn amber", style: "height:34px;font-size:13px" }, "★ 0 (Best 0)");
      const reset = () => { lane = 1; carX = 0.5; score = 0; turbo = 0; bounce = 0; popups = []; items = [{ lane: 0, y: 120, kind: "cone" }, { lane: 1, y: 210, kind: "star" }, { lane: 2, y: 80, kind: "turbo" }]; scoreBadge.textContent = `★ 0 (Best ${best})`; };

      panel.appendChild(el("div", { class: "panel-head" },
        el("button", { type: "button", class: "pill-btn", onClick: () => { activeGame = "hub"; draw(); } }, "← All Games"),
        el("h2", { class: "panel-title", style: "color:#FDE047" }, "🏎️ SUPERCAR TURBO DASH"),
        el("div", { style: "flex:1" }),
        scoreBadge,
        el("button", { type: "button", class: "pill-btn active", onClick: reset }, "↻ Reset")
      ));

      const wrap = el("div", { class: "canvas-stage" });
      const canvas = el("canvas");
      wrap.appendChild(canvas);
      panel.appendChild(wrap);
      stage.appendChild(panel);

      const handleLaneTap = (clientX) => {
        const rect = canvas.getBoundingClientRect();
        const rel = (clientX - rect.left) / Math.max(1, rect.width);
        lane = rel < 0.36 ? 0 : rel > 0.64 ? 2 : 1;
      };
      canvas.addEventListener("pointerdown", (e) => handleLaneTap(e.clientX));

      const loop = () => {
        const w = canvas.clientWidth || 800, h = canvas.clientHeight || 460;
        if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
        const ctx = canvas.getContext("2d");
        const spd = turbo > 0 ? 9.5 : 5.6;
        roadOff = (roadOff + spd) % 72;
        if (turbo > 0) turbo--;
        if (bounce > 0) bounce--;
        carX += (((lane + 0.5) / 3) - carX) * 0.26;
        tick++;
        if (tick >= (turbo > 0 ? 22 : 34)) {
          tick = 0;
          const r = Math.random();
          items.push({ lane: Math.floor(Math.random() * 3), y: -40, kind: r < 0.55 ? "star" : r < 0.76 ? "turbo" : "cone" });
        }
        const roadL = w * 0.14, roadW = w * 0.72, carY = h - 84;
        const kept = [];
        for (const it of items) {
          it.y += spd;
          if (Math.abs(it.y - carY) < 46 && it.lane === lane) {
            const px = roadL + ((it.lane + 0.5) / 3) * roadW;
            if (it.kind === "star") { score += 10; popups.push({ x: px, y: carY - 28, txt: "+10", col: "#FDE047", life: 28 }); playTone(660, 0.12); }
            else if (it.kind === "turbo") { score += 25; turbo = 130; popups.push({ x: px, y: carY - 28, txt: "TURBO +25!", col: "#38BDF8", life: 36 }); playTone(880, 0.18); }
            else { bounce = 24; popups.push({ x: px, y: carY - 28, txt: "BONK!", col: "#FB923C", life: 28 }); playTone(180, 0.16); }
            if (score > best) best = score;
            scoreBadge.textContent = `★ ${score} (Best ${best})`;
            continue;
          }
          if (it.y < h + 50) kept.push(it);
        }
        items = kept;
        popups = popups.filter((p) => { p.y -= 1.8; p.life--; return p.life > 0; });

        // Grass + Multi-puff trees
        const gg = ctx.createLinearGradient(0, 0, 0, h);
        gg.addColorStop(0, "#052E16"); gg.addColorStop(1, "#14532D");
        ctx.fillStyle = gg; ctx.fillRect(0, 0, w, h);
        for (let ty = (roadOff * 2) - 144; ty < h + 80; ty += 144) {
          for (const tx of [roadL * 0.48, roadL + roadW + roadL * 0.52]) {
            ctx.fillStyle = "rgba(0,0,0,0.4)"; ctx.beginPath(); ctx.arc(tx + 5, ty + 7, 23, 0, Math.PI * 2); ctx.fill();
            ctx.fillStyle = "#15803D"; ctx.beginPath(); ctx.arc(tx - 9, ty + 4, 15, 0, Math.PI * 2); ctx.arc(tx + 9, ty + 5, 15, 0, Math.PI * 2); ctx.arc(tx, ty - 8, 16, 0, Math.PI * 2); ctx.fill();
            ctx.fillStyle = "#22C55E"; ctx.beginPath(); ctx.arc(tx - 5, ty - 2, 12, 0, Math.PI * 2); ctx.arc(tx + 5, ty - 2, 11, 0, Math.PI * 2); ctx.fill();
          }
        }
        // Asphalt + F1 curbs
        const ag = ctx.createLinearGradient(roadL, 0, roadL + roadW, 0);
        ag.addColorStop(0, "#111827"); ag.addColorStop(0.5, "#1F2937"); ag.addColorStop(1, "#111827");
        ctx.fillStyle = ag; ctx.fillRect(roadL, 0, roadW, h);
        for (let cy = roadOff - 72; cy < h + 72; cy += 36) {
          ctx.fillStyle = (Math.floor((cy - roadOff + 720) / 36) % 2) === 0 ? "#EF4444" : "#F8FAFC";
          ctx.fillRect(roadL - 10, cy, 10, 36); ctx.fillRect(roadL + roadW, cy, 10, 36);
        }
        ctx.strokeStyle = turbo > 0 ? "rgba(56,189,248,0.85)" : "rgba(255,255,255,0.55)"; ctx.lineWidth = 5;
        for (let d = 1; d <= 2; d++) {
          const lx = roadL + (roadW / 3) * d;
          for (let y = roadOff - 72; y < h; y += 72) { ctx.beginPath(); ctx.moveTo(lx, y); ctx.lineTo(lx, y + 36); ctx.stroke(); }
        }
        // Items
        for (const it of items) {
          const ix = roadL + ((it.lane + 0.5) / 3) * roadW;
          if (it.kind === "star") {
            ctx.fillStyle = "rgba(250,204,21,0.28)"; ctx.beginPath(); ctx.arc(ix, it.y, 30, 0, Math.PI * 2); ctx.fill();
            drawStar(ctx, ix, it.y, 22, "#FACC15", "#FEF9C3");
          } else if (it.kind === "turbo") {
            ctx.fillStyle = "rgba(6,182,212,0.28)"; ctx.beginPath(); ctx.arc(ix, it.y, 28, 0, Math.PI * 2); ctx.fill();
            ctx.strokeStyle = "#38BDF8"; ctx.lineWidth = 3; ctx.beginPath(); ctx.arc(ix, it.y, 23, 0, Math.PI * 2); ctx.stroke();
            ctx.fillStyle = "#FEF08A"; ctx.beginPath(); ctx.moveTo(ix + 4, it.y - 16); ctx.lineTo(ix - 10, it.y + 2); ctx.lineTo(ix, it.y + 2); ctx.lineTo(ix - 4, it.y + 17); ctx.lineTo(ix + 10, it.y - 2); ctx.lineTo(ix, it.y - 2); ctx.closePath(); ctx.fill();
          } else {
            ctx.fillStyle = "#EA580C"; ctx.fillRect(ix - 20, it.y + 10, 40, 8);
            ctx.fillStyle = "#F97316"; ctx.beginPath(); ctx.moveTo(ix, it.y - 22); ctx.lineTo(ix + 16, it.y + 12); ctx.lineTo(ix - 16, it.y + 12); ctx.closePath(); ctx.fill();
            ctx.fillStyle = "#FFFFFF"; ctx.fillRect(ix - 8, it.y - 4, 16, 6);
          }
        }
        // Top-Down Metallic Yellow Lambo
        const cx = roadL + carX * roadW, cy = carY + (bounce > 0 ? Math.sin(bounce * 1.1) * 9 : 0);
        ctx.save(); ctx.translate(cx, cy);
        if (turbo > 0) {
          for (const ex of [-10, 10]) {
            const fg = ctx.createLinearGradient(ex, 42, ex, 102);
            fg.addColorStop(0, "#FFF"); fg.addColorStop(0.35, "#38BDF8"); fg.addColorStop(1, "rgba(236,72,153,0)");
            ctx.fillStyle = fg; ctx.beginPath(); ctx.moveTo(ex - 6, 42); ctx.lineTo(ex, 102); ctx.lineTo(ex + 6, 42); ctx.fill();
          }
        }
        const hlg = ctx.createLinearGradient(0, -46, 0, -155);
        hlg.addColorStop(0, "rgba(254,249,195,0.42)"); hlg.addColorStop(1, "rgba(254,249,195,0)");
        ctx.fillStyle = hlg;
        ctx.beginPath(); ctx.moveTo(-20, -44); ctx.lineTo(-44, -155); ctx.lineTo(-4, -155); ctx.fill();
        ctx.beginPath(); ctx.moveTo(20, -44); ctx.lineTo(4, -155); ctx.lineTo(44, -155); ctx.fill();
        ctx.fillStyle = "#090D16"; ctx.fillRect(-32, -32, 8, 20); ctx.fillRect(24, -32, 8, 20); ctx.fillRect(-33, 14, 9, 22); ctx.fillRect(24, 14, 9, 22);
        const cg = ctx.createLinearGradient(-28, 0, 28, 0);
        cg.addColorStop(0, "#CA8A04"); cg.addColorStop(0.35, "#FEF08A"); cg.addColorStop(0.65, "#FACC15"); cg.addColorStop(1, "#A16207");
        ctx.fillStyle = cg;
        ctx.beginPath(); ctx.moveTo(0, -52); ctx.quadraticCurveTo(27, -42, 29, -14); ctx.lineTo(30, 32); ctx.quadraticCurveTo(28, 46, 16, 48); ctx.lineTo(-16, 48); ctx.quadraticCurveTo(-28, 46, -30, 32); ctx.lineTo(-29, -14); ctx.quadraticCurveTo(-27, -42, 0, -52); ctx.closePath(); ctx.fill();
        ctx.fillStyle = "#0F172A"; ctx.fillRect(-5, -48, 3, 24); ctx.fillRect(2, -48, 3, 24);
        ctx.beginPath(); ctx.moveTo(-17, -14); ctx.lineTo(17, -14); ctx.lineTo(13, 10); ctx.lineTo(-13, 10); ctx.closePath(); ctx.fill();
        ctx.fillStyle = "#1E293B"; ctx.fillRect(-13, 16, 26, 18);
        ctx.fillStyle = "#EF4444"; ctx.fillRect(-24, 42, 18, 4); ctx.fillRect(6, 42, 18, 4);
        ctx.fillStyle = "#090D16"; ctx.fillRect(-30, 36, 60, 6);
        ctx.restore();
        ctx.textAlign = "center"; ctx.font = "bold 20px sans-serif";
        for (const p of popups) { ctx.save(); ctx.globalAlpha = Math.min(1, p.life / 16); ctx.fillStyle = p.col; ctx.fillText(p.txt, p.x, p.y); ctx.restore(); }

        rafId = requestAnimationFrame(loop);
      };
      rafId = requestAnimationFrame(loop);
    }

    // ---- 2. ROCKET STAR COLLECTOR ----
    function mountRocket(panel) {
      let rx = 140, ry = 220, tx = 140, ty = 220, score = 0, tick = 0, objs = [];
      const badge = el("span", { class: "pill-btn active", style: "height:34px;font-size:13px" }, "★ 0");
      panel.appendChild(el("div", { class: "panel-head" },
        el("button", { type: "button", class: "pill-btn", onClick: () => { activeGame = "hub"; draw(); } }, "← All Games"),
        el("h2", { class: "panel-title", style: "color:#93C5FD" }, "🚀 ROCKET STAR COLLECTOR"),
        el("div", { style: "flex:1" }),
        badge
      ));
      const wrap = el("div", { class: "canvas-stage", style: "background:url('/kids/kids_space_bg.jpg') center/cover no-repeat" });
      const canvas = el("canvas");
      wrap.appendChild(canvas);
      panel.appendChild(wrap);
      stage.appendChild(panel);

      const moveTo = (e) => { const r = canvas.getBoundingClientRect(); tx = e.clientX - r.left; ty = e.clientY - r.top; };
      canvas.addEventListener("pointerdown", moveTo);
      canvas.addEventListener("pointermove", (e) => { if (e.buttons > 0 || e.pointerType === "touch") moveTo(e); });

      const loop = () => {
        const w = canvas.clientWidth || 800, h = canvas.clientHeight || 460;
        if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
        const ctx = canvas.getContext("2d");
        ctx.clearRect(0, 0, w, h);
        tick++;
        rx += (tx - rx) * 0.16; ry += (ty - ry) * 0.16;
        if (tick % 28 === 0) {
          const r = Math.random();
          objs.push({ x: w + 36, y: 40 + Math.random() * (h - 80), spd: 3.4 + Math.random() * 2.4, kind: r < 0.60 ? "star" : r < 0.80 ? "rainbow" : "rock" });
        }
        // Warp stars
        ctx.fillStyle = "rgba(255,255,255,0.8)";
        for (let s = 0; s < 26; s++) {
          const sx = (((s * 137) - tick * (1.8 + (s % 3))) % w + w) % w;
          const sy = (s * 67) % Math.max(10, h);
          ctx.beginPath(); ctx.arc(sx, sy, (s % 2) + 1.2, 0, Math.PI * 2); ctx.fill();
        }
        objs = objs.filter((o) => {
          o.x -= o.spd;
          if (Math.hypot(o.x - rx, o.y - ry) < 42) {
            if (o.kind === "star") { score += 10; playTone(660, 0.1); }
            else if (o.kind === "rainbow") { score += 30; playTone(980, 0.16); }
            else { playTone(160, 0.16); }
            badge.textContent = `★ ${score}`;
            return false;
          }
          if (o.kind === "star") drawStar(ctx, o.x, o.y, 20, "#FACC15", "#FEF9C3");
          else if (o.kind === "rainbow") { ctx.fillStyle = "rgba(236,72,153,0.32)"; ctx.beginPath(); ctx.arc(o.x, o.y, 32, 0, Math.PI * 2); ctx.fill(); drawStar(ctx, o.x, o.y, 24, "#38BDF8", "#F472B6"); }
          else {
            ctx.fillStyle = "#7C3AED"; ctx.strokeStyle = "#C4B5FD"; ctx.lineWidth = 2.5;
            ctx.beginPath(); ctx.arc(o.x, o.y, 22, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
            ctx.fillStyle = "#FFF"; ctx.beginPath(); ctx.arc(o.x - 6, o.y - 4, 4, 0, Math.PI * 2); ctx.arc(o.x + 6, o.y - 4, 4, 0, Math.PI * 2); ctx.fill();
            ctx.fillStyle = "#0F172A"; ctx.beginPath(); ctx.arc(o.x - 5, o.y - 4, 2, 0, Math.PI * 2); ctx.arc(o.x + 7, o.y - 4, 2, 0, Math.PI * 2); ctx.fill();
          }
          return o.x > -45;
        });
        // 3D Metallic Starship
        const s = 30, fl = 22 + (tick % 8) * 3;
        ctx.save(); ctx.translate(rx, ry);
        const fg = ctx.createLinearGradient(-s * 0.6, 0, -s * 0.6 - fl * 1.4, 0);
        fg.addColorStop(0, "#FFF"); fg.addColorStop(0.3, "#FDE047"); fg.addColorStop(0.7, "#F97316"); fg.addColorStop(1, "rgba(239,68,68,0)");
        ctx.fillStyle = fg; ctx.beginPath(); ctx.moveTo(-s * 0.6, -s * 0.3); ctx.lineTo(-s * 0.6 - fl * 1.3, 0); ctx.lineTo(-s * 0.6, s * 0.3); ctx.closePath(); ctx.fill();
        ctx.fillStyle = "#EF4444";
        ctx.beginPath(); ctx.moveTo(-s * 0.25, -s * 0.32); ctx.lineTo(-s * 0.75, -s * 0.76); ctx.lineTo(-s * 0.6, -s * 0.22); ctx.closePath(); ctx.fill();
        ctx.beginPath(); ctx.moveTo(-s * 0.25, s * 0.32); ctx.lineTo(-s * 0.75, s * 0.76); ctx.lineTo(-s * 0.6, s * 0.22); ctx.closePath(); ctx.fill();
        const hg = ctx.createLinearGradient(0, -s * 0.45, 0, s * 0.45);
        hg.addColorStop(0, "#FFF"); hg.addColorStop(0.35, "#E2E8F0"); hg.addColorStop(0.8, "#94A3B8"); hg.addColorStop(1, "#475569");
        ctx.fillStyle = hg; ctx.beginPath(); ctx.moveTo(s, 0); ctx.quadraticCurveTo(s * 0.38, -s * 0.5, -s * 0.58, -s * 0.38); ctx.lineTo(-s * 0.58, s * 0.38); ctx.quadraticCurveTo(s * 0.38, s * 0.5, s, 0); ctx.closePath(); ctx.fill();
        ctx.fillStyle = "#EF4444"; ctx.beginPath(); ctx.moveTo(s, 0); ctx.lineTo(s * 0.4, -s * 0.3); ctx.lineTo(s * 0.4, s * 0.3); ctx.closePath(); ctx.fill();
        ctx.fillStyle = "#38BDF8"; ctx.strokeStyle = "#CBD5E1"; ctx.lineWidth = 3; ctx.beginPath(); ctx.arc(s * 0.05, 0, s * 0.22, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
        ctx.restore();
        rafId = requestAnimationFrame(loop);
      };
      rafId = requestAnimationFrame(loop);
    }

    // ---- 3. COSMIC MEMORY MATCH ----
    function mountMemory(panel) {
      const pool = ["🚀","🏎️","🦖","🪐","⭐","🤖","🌈","🛸"];
      let pairs = 6, deck = [], flipped = [], lock = false, matched = 0;
      const startDeck = (n) => {
        pairs = n; matched = 0; flipped = []; lock = false;
        deck = [];
        for (let i = 0; i < n; i++) { deck.push({ icon: pool[i], up: false, done: false }, { icon: pool[i], up: false, done: false }); }
        for (let i = deck.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [deck[i], deck[j]] = [deck[j], deck[i]]; }
        renderDeck();
      };
      const board = el("div", { style: "flex:1;display:grid;gap:12px;align-content:center" });
      panel.appendChild(el("div", { class: "panel-head" },
        el("button", { type: "button", class: "pill-btn", onClick: () => { activeGame = "hub"; draw(); } }, "← All Games"),
        el("h2", { class: "panel-title", style: "color:#DDD6FE" }, "🃏 COSMIC MEMORY MATCH"),
        el("div", { style: "flex:1" }),
        el("button", { type: "button", class: "pill-btn", onClick: () => startDeck(3) }, "Easy (6)"),
        el("button", { type: "button", class: "pill-btn active", onClick: () => startDeck(6) }, "Medium (12)"),
        el("button", { type: "button", class: "pill-btn", onClick: () => startDeck(8) }, "Big Kid (16)")
      ));
      panel.appendChild(board);
      stage.appendChild(panel);

      function renderDeck() {
        board.textContent = "";
        board.style.gridTemplateColumns = `repeat(${pairs === 3 ? 3 : 4}, 1fr)`;
        deck.forEach((c, idx) => {
          board.appendChild(el("button", {
            type: "button",
            style: `height:${pairs === 8 ? 105 : 138}px;border-radius:20px;font-size:48px;border:2.5px solid ${c.done ? "#4ADE80" : c.up ? "#38BDF8" : "#A78BFA"};background:${c.done ? "rgba(34,197,94,0.28)" : c.up ? "#1E293B" : "linear-gradient(155deg,#6D28D9,#1E1B4B)"}`,
            onClick: () => {
              if (lock || c.up || c.done) return;
              c.up = true; flipped.push(idx); playTone(520, 0.1); renderDeck();
              if (flipped.length === 2) {
                const [a, b] = flipped;
                if (deck[a].icon === deck[b].icon) {
                  deck[a].done = deck[b].done = true; matched++; flipped = []; playTone(880, 0.18);
                  if (matched === pairs) K().speak("You matched them all! Great job!");
                  renderDeck();
                } else {
                  lock = true;
                  timers.push(setTimeout(() => { deck[a].up = deck[b].up = false; flipped = []; lock = false; renderDeck(); }, 720));
                }
              }
            },
          }, (c.up || c.done) ? c.icon : "✨"));
        });
      }
      startDeck(6);
    }

    // ---- 4. ASTRA GLOW SIMON ----
    function mountSimon(panel) {
      const pads = [
        { k: 0, label: "🚀 Blue",  col: "#3B82F6", lit: "#93C5FD", freq: 330 },
        { k: 1, label: "🌟 Gold",  col: "#EAB308", lit: "#FEF08A", freq: 440 },
        { k: 2, label: "🦖 Green", col: "#22C55E", lit: "#86EFAC", freq: 554 },
        { k: 3, label: "🔥 Pink",  col: "#EC4899", lit: "#FBCFE8", freq: 659 },
      ];
      let seq = [], step = 0, showing = false, litIdx = -1;
      const status = el("span", { class: "pill-btn active" }, "Tap Start!");
      const grid = el("div", { style: "flex:1;display:grid;grid-template-columns:1fr 1fr;gap:14px" });
      const drawPads = () => {
        grid.textContent = "";
        pads.forEach((p, i) => {
          const on = litIdx === i;
          grid.appendChild(el("button", {
            type: "button",
            style: `border-radius:26px;font-size:26px;font-weight:900;background:${on ? p.lit : p.col};color:${on ? "#0F172A" : "#FFF"};border:3px solid #FFF;box-shadow:${on ? "0 0 36px " + p.lit : "none"}`,
            onClick: () => {
              if (showing || !seq.length) return;
              litIdx = i; playTone(p.freq, 0.22); drawPads();
              timers.push(setTimeout(() => { litIdx = -1; drawPads(); }, 220));
              if (seq[step] === i) {
                step++;
                if (step === seq.length) { status.textContent = `Awesome! Round ${seq.length + 1}`; timers.push(setTimeout(nextRound, 650)); }
              } else {
                playTone(150, 0.3); status.textContent = `Oops! Score: ${Math.max(0, seq.length - 1)} — Tap Start!`; seq = [];
              }
            },
          }, p.label));
        });
      };
      const nextRound = () => {
        showing = true; step = 0; seq.push(Math.floor(Math.random() * 4));
        status.textContent = `Watch Round ${seq.length}…`;
        seq.forEach((padId, idx) => {
          timers.push(setTimeout(() => { litIdx = padId; playTone(pads[padId].freq, 0.25); drawPads(); }, idx * 560 + 250));
          timers.push(setTimeout(() => { litIdx = -1; drawPads(); if (idx === seq.length - 1) { showing = false; status.textContent = "Your Turn!"; } }, idx * 560 + 520));
        });
      };
      panel.appendChild(el("div", { class: "panel-head" },
        el("button", { type: "button", class: "pill-btn", onClick: () => { activeGame = "hub"; draw(); } }, "← All Games"),
        el("h2", { class: "panel-title", style: "color:#F9A8D4" }, "🎵 ASTRA GLOW SIMON"),
        el("div", { style: "flex:1" }),
        status,
        el("button", { type: "button", class: "pill-btn green", onClick: () => { seq = []; nextRound(); } }, "▶ Start")
      ));
      panel.appendChild(grid);
      stage.appendChild(panel);
      drawPads();
    }

    // ---- 5. NEON BUBBLE POP ----
    function mountBubble(panel) {
      let popped = 0, bubbles = [], tick = 0;
      const cols = ["#38BDF8","#EC4899","#4ADE80","#FACC15","#A855F7"];
      const badge = el("span", { class: "pill-btn active" }, "🫧 Popped: 0");
      panel.appendChild(el("div", { class: "panel-head" },
        el("button", { type: "button", class: "pill-btn", onClick: () => { activeGame = "hub"; draw(); } }, "← All Games"),
        el("h2", { class: "panel-title", style: "color:#67E8F9" }, "🫧 NEON BUBBLE POP"),
        el("div", { style: "flex:1" }),
        badge
      ));
      const wrap = el("div", { class: "canvas-stage", style: "background:url('/kids/kids_space_bg.jpg') center/cover no-repeat" });
      const canvas = el("canvas");
      wrap.appendChild(canvas);
      panel.appendChild(wrap);
      stage.appendChild(panel);

      canvas.addEventListener("pointerdown", (e) => {
        const r = canvas.getBoundingClientRect();
        const px = e.clientX - r.left, py = e.clientY - r.top;
        bubbles = bubbles.filter((b) => {
          if (Math.hypot(b.x - px, b.y - py) <= b.r + 12) {
            popped++; badge.textContent = `🫧 Popped: ${popped}`; playTone(520 + (popped % 8) * 60, 0.1);
            return false;
          }
          return true;
        });
      });

      const loop = () => {
        const w = canvas.clientWidth || 800, h = canvas.clientHeight || 460;
        if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
        const ctx = canvas.getContext("2d");
        ctx.clearRect(0, 0, w, h);
        tick++;
        if (tick % 24 === 0 && bubbles.length < 18) {
          bubbles.push({ x: 50 + Math.random() * (w - 100), y: h + 40, r: 28 + Math.random() * 24, vy: 1.6 + Math.random() * 1.8, col: cols[Math.floor(Math.random() * cols.length)] });
        }
        bubbles = bubbles.filter((b) => {
          b.y -= b.vy;
          ctx.save();
          ctx.fillStyle = b.col + "55"; ctx.strokeStyle = b.col; ctx.lineWidth = 3;
          ctx.beginPath(); ctx.arc(b.x, b.y, b.r, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
          ctx.fillStyle = "rgba(255,255,255,0.65)";
          ctx.beginPath(); ctx.arc(b.x - b.r * 0.32, b.y - b.r * 0.32, b.r * 0.22, 0, Math.PI * 2); ctx.fill();
          ctx.restore();
          return b.y > -b.r;
        });
        rafId = requestAnimationFrame(loop);
      };
      rafId = requestAnimationFrame(loop);
    }

    draw();
    return cleanup;
  }

  window.KidsWeb.register("games", renderGames);
})();
