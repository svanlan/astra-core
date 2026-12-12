/* ASTRA-KIDS Web — Create Finger-Paint, Glow, Stamps & Coloring Book Studio (9.7" iPad) */
(() => {
  "use strict";
  const K = () => window.KidsWeb;

  function renderCreate(stage) {
    const el = K().el;
    const COLORS = ["#EF4444","#F97316","#FACC15","#22C55E","#06B6D4","#3B82F6","#A855F7","#EC4899","#FFFFFF","#94A3B8","#78350F","#111827"];
    let tool = "paint", color = "#38BDF8", size = 14, paper = "night", coloring = "none", stamp = "star";
    let strokes = [], curStroke = null, rainbowHue = 0;

    const panel = el("div", { class: "kids-panel" });
    const wrap = el("div", { class: "canvas-stage" });
    const canvas = el("canvas");
    wrap.appendChild(canvas);

    function repaint() {
      const w = canvas.clientWidth || 760, h = canvas.clientHeight || 460;
      if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
      const ctx = canvas.getContext("2d");
      if (paper === "white") { ctx.fillStyle = "#F8FAFC"; ctx.fillRect(0, 0, w, h); }
      else if (paper === "space") {
        const g = ctx.createLinearGradient(0, 0, w, h);
        g.addColorStop(0, "#050817"); g.addColorStop(0.5, "#1E1B4B"); g.addColorStop(1, "#0B132B");
        ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);
        ctx.fillStyle = "rgba(255,255,255,0.65)";
        for (let i = 0; i < 42; i++) { ctx.beginPath(); ctx.arc((i * 173) % w, (i * 97) % h, (i % 2) + 1, 0, Math.PI * 2); ctx.fill(); }
      } else { ctx.fillStyle = "#0F172A"; ctx.fillRect(0, 0, w, h); }

      // Strokes
      for (const s of strokes) {
        ctx.save();
        if (s.kind === "stamp") {
          ctx.translate(s.x, s.y);
          ctx.fillStyle = s.col; ctx.strokeStyle = "#FFF"; ctx.lineWidth = 2;
          const r = s.sz * 1.4;
          if (s.stamp === "star") {
            ctx.beginPath();
            for (let i = 0; i < 10; i++) { const a = i * Math.PI / 5 - Math.PI / 2, rad = i % 2 === 0 ? r : r * 0.45; i ? ctx.lineTo(Math.cos(a) * rad, Math.sin(a) * rad) : ctx.moveTo(Math.cos(a) * rad, Math.sin(a) * rad); }
            ctx.closePath(); ctx.fill(); ctx.stroke();
          } else if (s.stamp === "heart") {
            ctx.beginPath(); ctx.moveTo(0, r * 0.7); ctx.bezierCurveTo(-r, 0, -r, -r, 0, -r * 0.3); ctx.bezierCurveTo(r, -r, r, 0, 0, r * 0.7); ctx.fill(); ctx.stroke();
          } else if (s.stamp === "planet") {
            ctx.beginPath(); ctx.arc(0, 0, r * 0.65, 0, Math.PI * 2); ctx.fill();
            ctx.strokeStyle = "#FEF08A"; ctx.lineWidth = 3; ctx.beginPath(); ctx.ellipse(0, 0, r * 1.1, r * 0.35, -0.25, 0, Math.PI * 2); ctx.stroke();
          } else {
            ctx.beginPath(); ctx.moveTo(0, -r); ctx.lineTo(r * 0.75, r * 0.75); ctx.lineTo(-r * 0.75, r * 0.75); ctx.closePath(); ctx.fill(); ctx.stroke();
          }
        } else if (s.kind === "spray") {
          ctx.fillStyle = s.col;
          for (const d of s.dots) { ctx.beginPath(); ctx.arc(d.x, d.y, 2.2, 0, Math.PI * 2); ctx.fill(); }
        } else if (s.pts.length > 0) {
          ctx.lineCap = "round"; ctx.lineJoin = "round";
          if (s.kind === "glow") { ctx.shadowColor = s.col; ctx.shadowBlur = 18; }
          ctx.strokeStyle = s.kind === "eraser" ? (paper === "white" ? "#F8FAFC" : "#0F172A") : s.col;
          ctx.lineWidth = s.kind === "eraser" ? s.sz * 1.8 : s.sz;
          ctx.beginPath();
          s.pts.forEach((p, idx) => { if (idx === 0) ctx.moveTo(p.x, p.y); else ctx.lineTo(p.x, p.y); });
          ctx.stroke();
        }
        ctx.restore();
      }

      // Coloring-book outlines on top
      if (coloring !== "none") {
        ctx.save();
        ctx.strokeStyle = paper === "white" ? "#0F172A" : "rgba(226,232,240,0.85)";
        ctx.lineWidth = 4;
        const cx = w / 2, cy = h / 2;
        if (coloring === "rocket") {
          ctx.beginPath(); ctx.moveTo(cx, cy - 150); ctx.quadraticCurveTo(cx + 68, cy - 60, cx + 52, cy + 100); ctx.lineTo(cx - 52, cy + 100); ctx.quadraticCurveTo(cx - 68, cy - 60, cx, cy - 150); ctx.stroke();
          ctx.beginPath(); ctx.arc(cx, cy - 20, 28, 0, Math.PI * 2); ctx.stroke();
          ctx.beginPath(); ctx.moveTo(cx - 52, cy + 40); ctx.lineTo(cx - 104, cy + 120); ctx.lineTo(cx - 52, cy + 100); ctx.stroke();
          ctx.beginPath(); ctx.moveTo(cx + 52, cy + 40); ctx.lineTo(cx + 104, cy + 120); ctx.lineTo(cx + 52, cy + 100); ctx.stroke();
        } else if (coloring === "car") {
          ctx.beginPath(); ctx.moveTo(cx - 190, cy + 40); ctx.lineTo(cx - 180, cy - 10); ctx.lineTo(cx - 80, cy - 68); ctx.lineTo(cx + 60, cy - 68); ctx.lineTo(cx + 150, cy - 12); ctx.lineTo(cx + 195, cy + 12); ctx.lineTo(cx + 190, cy + 44); ctx.closePath(); ctx.stroke();
          ctx.beginPath(); ctx.arc(cx - 110, cy + 44, 38, 0, Math.PI * 2); ctx.stroke();
          ctx.beginPath(); ctx.arc(cx + 112, cy + 44, 38, 0, Math.PI * 2); ctx.stroke();
        } else if (coloring === "dino") {
          ctx.beginPath(); ctx.ellipse(cx - 10, cy + 30, 95, 58, 0, 0, Math.PI * 2); ctx.stroke();
          ctx.beginPath(); ctx.arc(cx + 95, cy - 68, 42, 0, Math.PI * 2); ctx.stroke();
          ctx.beginPath(); ctx.moveTo(cx + 42, cy - 12); ctx.lineTo(cx + 76, cy - 38); ctx.stroke();
          ctx.beginPath(); ctx.moveTo(cx - 100, cy + 30); ctx.lineTo(cx - 190, cy + 70); ctx.lineTo(cx - 95, cy + 68); ctx.stroke();
        }
        ctx.restore();
      }
    }

    const pt = (e) => { const r = canvas.getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top }; };
    canvas.addEventListener("pointerdown", (e) => {
      canvas.setPointerCapture(e.pointerId);
      const p = pt(e);
      if (tool === "stamp") { strokes.push({ kind: "stamp", stamp, x: p.x, y: p.y, col: color, sz: size }); repaint(); return; }
      if (tool === "spray") { curStroke = { kind: "spray", col: color, dots: [] }; strokes.push(curStroke); }
      else {
        const col = tool === "rainbow" ? `hsl(${(rainbowHue = (rainbowHue + 18) % 360)},95%,60%)` : color;
        curStroke = { kind: tool, col, sz: size, pts: [p] };
        strokes.push(curStroke);
      }
      repaint();
    });
    canvas.addEventListener("pointermove", (e) => {
      if (!curStroke) return;
      const p = pt(e);
      if (curStroke.kind === "spray") {
        for (let i = 0; i < 8; i++) curStroke.dots.push({ x: p.x + (Math.random() - 0.5) * size * 2.4, y: p.y + (Math.random() - 0.5) * size * 2.4 });
      } else if (curStroke.kind === "rainbow") {
        curStroke.pts.push(p);
        curStroke = { kind: "rainbow", col: `hsl(${(rainbowHue = (rainbowHue + 8) % 360)},95%,60%)`, sz: size, pts: [p] };
        strokes.push(curStroke);
      } else {
        curStroke.pts.push(p);
      }
      repaint();
    });
    const endDraw = () => { curStroke = null; };
    canvas.addEventListener("pointerup", endDraw);
    canvas.addEventListener("pointercancel", endDraw);

    const rail = el("div", { class: "workshop-controls", style: "width:224px" });
    function buildControls() {
      rail.textContent = "";
      rail.appendChild(el("div", { class: "ctrl-label" }, "BRUSH TOOLS"));
      rail.appendChild(el("div", { class: "ctrl-row" }, ...[
        { k: "paint", l: "🖌 Paint" }, { k: "glow", l: "✨ Glow" }, { k: "rainbow", l: "🌈 Rainbow" },
        { k: "spray", l: "💨 Spray" }, { k: "stamp", l: "⭐ Stamp" }, { k: "eraser", l: "🧽 Erase" },
      ].map((t) => el("button", { type: "button", class: `mini-pill pink${tool === t.k ? " active" : ""}`, onClick: () => { tool = t.k; buildControls(); } }, t.l))));

      if (tool === "stamp") {
        rail.appendChild(el("div", { class: "ctrl-label" }, "STAMP SHAPE"));
        rail.appendChild(el("div", { class: "ctrl-row" }, ...[
          { k: "star", l: "★ Star" }, { k: "heart", l: "❤ Heart" }, { k: "planet", l: "🪐 Planet" }, { k: "tri", l: "▲ Rocket" },
        ].map((s) => el("button", { type: "button", class: `mini-pill${stamp === s.k ? " active" : ""}`, onClick: () => { stamp = s.k; buildControls(); } }, s.l))));
      }

      rail.appendChild(el("div", { class: "ctrl-label" }, "BRUSH SIZE"));
      rail.appendChild(el("div", { class: "ctrl-row" }, ...[6, 14, 24, 38].map((sz, i) =>
        el("button", { type: "button", class: `mini-pill${size === sz ? " active" : ""}`, onClick: () => { size = sz; buildControls(); } }, ["S","M","L","XL"][i])
      )));

      rail.appendChild(el("div", { class: "ctrl-label" }, "PAPER"));
      rail.appendChild(el("div", { class: "ctrl-row" }, ...[
        { k: "night", l: "🌙 Night" }, { k: "white", l: "📄 White" }, { k: "space", l: "🌌 Space" },
      ].map((p) => el("button", { type: "button", class: `mini-pill purple${paper === p.k ? " active" : ""}`, onClick: () => { paper = p.k; buildControls(); repaint(); } }, p.l))));

      rail.appendChild(el("div", { class: "ctrl-label" }, "COLORING BOOK"));
      rail.appendChild(el("div", { class: "ctrl-row" }, ...[
        { k: "none", l: "Blank" }, { k: "rocket", l: "🚀 Rocket" }, { k: "car", l: "🏎️ Car" }, { k: "dino", l: "🦖 Dino" },
      ].map((c) => el("button", { type: "button", class: `mini-pill amber${coloring === c.k ? " active" : ""}`, onClick: () => { coloring = c.k; buildControls(); repaint(); } }, c.l))));

      rail.appendChild(el("div", { class: "ctrl-label" }, "PAINT COLORS"));
      rail.appendChild(el("div", { class: "ctrl-row" }, ...COLORS.map((c) =>
        el("button", { type: "button", class: `swatch-dot${color === c ? " active" : ""}`, style: `background:${c}`, onClick: () => { color = c; if (tool === "eraser") tool = "paint"; buildControls(); } })
      )));
    }
    buildControls();

    panel.appendChild(el("div", { class: "panel-head" },
      el("h2", { class: "panel-title", style: "color:#FDE68A" }, "🎨 CREATE ART STUDIO"),
      el("div", { style: "flex:1" }),
      el("button", { type: "button", class: "pill-btn", onClick: () => { strokes.pop(); repaint(); } }, "↩ Undo"),
      el("button", { type: "button", class: "pill-btn", style: "background:rgba(239,68,68,0.30)", onClick: () => { strokes = []; repaint(); } }, "🗑 Clear"),
      el("button", { type: "button", class: "pill-btn green", onClick: () => K().saveCanvasArtwork(canvas, "Jensen's iPad Artwork") }, "💾 Save")
    ));
    panel.appendChild(el("div", { class: "workshop-split" }, rail, wrap));
    stage.appendChild(panel);
    requestAnimationFrame(repaint);
  }

  window.KidsWeb.register("create", renderCreate);
})();
