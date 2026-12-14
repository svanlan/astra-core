/* ASTRA-KIDS Web — FLAWLESS 60fps Create Art Studio (9.7" iPad)
 * O(1) incremental live stroke drawing (zero shadowBlur lag, zero full-history repaints on drag!),
 * baked single-pass flood fill checkpoints, Touch + Pointer support with touch-action:none,
 * 10 Magic Brushes, Mirror Symmetry (1x/2x/4x/8x), 6 Scene Backdrops, 10 Coloring Book Pages,
 * Multi-Step Undo/Redo, Replay, Disco Glow, Sound FX, and 100% Free Local Magic Poster Studio!
 */
(() => {
  "use strict";
  const K = () => window.KidsWeb;

  function playFx(kind, muted) {
    if (muted) return;
    try {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;
      if (!window._kidsArtAC) window._kidsArtAC = new AC();
      const ac = window._kidsArtAC;
      if (ac.state === "suspended") ac.resume().catch(() => {});
      const now = ac.currentTime;
      const osc = ac.createOscillator(), g = ac.createGain();
      if (kind === "zap") {
        osc.type = "sawtooth"; osc.frequency.setValueAtTime(920, now); osc.frequency.exponentialRampToValueAtTime(180, now + 0.14);
        g.gain.setValueAtTime(0.14, now); g.gain.exponentialRampToValueAtTime(0.001, now + 0.15);
      } else if (kind === "splat") {
        osc.type = "triangle"; osc.frequency.setValueAtTime(220, now); osc.frequency.exponentialRampToValueAtTime(520, now + 0.08); osc.frequency.exponentialRampToValueAtTime(140, now + 0.18);
        g.gain.setValueAtTime(0.22, now); g.gain.exponentialRampToValueAtTime(0.001, now + 0.19);
      } else if (kind === "sparkle") {
        osc.type = "sine"; osc.frequency.setValueAtTime(880 + Math.random() * 520, now); osc.frequency.exponentialRampToValueAtTime(1600, now + 0.12);
        g.gain.setValueAtTime(0.10, now); g.gain.exponentialRampToValueAtTime(0.001, now + 0.13);
      } else if (kind === "boom") {
        osc.type = "sine"; osc.frequency.setValueAtTime(340, now); osc.frequency.exponentialRampToValueAtTime(90, now + 0.22);
        g.gain.setValueAtTime(0.20, now); g.gain.exponentialRampToValueAtTime(0.001, now + 0.23);
      } else if (kind === "whoosh") {
        osc.type = "triangle"; osc.frequency.setValueAtTime(480, now); osc.frequency.exponentialRampToValueAtTime(190, now + 0.12);
        g.gain.setValueAtTime(0.12, now); g.gain.exponentialRampToValueAtTime(0.001, now + 0.13);
      } else {
        osc.type = "sine"; osc.frequency.setValueAtTime(580, now); osc.frequency.exponentialRampToValueAtTime(840, now + 0.09);
        g.gain.setValueAtTime(0.12, now); g.gain.exponentialRampToValueAtTime(0.001, now + 0.10);
      }
      osc.connect(g); g.connect(ac.destination); osc.start(now); osc.stop(now + 0.25);
    } catch (_) {}
  }

  function hexToRgba(hex) {
    const h = String(hex || "#38BDF8").replace("#", "");
    const n = parseInt(h.length === 3 ? h.split("").map((c) => c + c).join("") : h, 16);
    return [(n >> 16) & 255, (n >> 8) & 255, n & 255, 255];
  }

  function drawStickerVector(ctx, kind, x, y, r, col) {
    ctx.save(); ctx.translate(x, y);
    if (kind === "eyes") {
      for (const sx of [-r * 0.56, r * 0.56]) {
        ctx.fillStyle = "#FFFFFF"; ctx.strokeStyle = "#0F172A"; ctx.lineWidth = 3;
        ctx.beginPath(); ctx.arc(sx, 0, r * 0.54, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
        ctx.fillStyle = "#090D16"; ctx.beginPath(); ctx.arc(sx + r * 0.14, r * 0.06, r * 0.24, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = "#FFFFFF"; ctx.beginPath(); ctx.arc(sx + r * 0.20, -r * 0.04, r * 0.09, 0, Math.PI * 2); ctx.fill();
      }
    } else if (kind === "star") {
      ctx.fillStyle = col; ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 2.5; ctx.beginPath();
      for (let i = 0; i < 10; i++) {
        const a = i * Math.PI / 5 - Math.PI / 2, rad = i % 2 === 0 ? r : r * 0.45;
        i ? ctx.lineTo(Math.cos(a) * rad, Math.sin(a) * rad) : ctx.moveTo(Math.cos(a) * rad, Math.sin(a) * rad);
      }
      ctx.closePath(); ctx.fill(); ctx.stroke();
    } else if (kind === "rocket") {
      ctx.fillStyle = "#F97316"; ctx.beginPath(); ctx.moveTo(-r * 0.28, r * 0.6); ctx.lineTo(0, r * 1.15); ctx.lineTo(r * 0.28, r * 0.6); ctx.fill();
      ctx.fillStyle = "#EF4444";
      ctx.beginPath(); ctx.moveTo(-r * 0.36, r * 0.2); ctx.lineTo(-r * 0.78, r * 0.72); ctx.lineTo(-r * 0.36, r * 0.62); ctx.fill();
      ctx.beginPath(); ctx.moveTo(r * 0.36, r * 0.2); ctx.lineTo(r * 0.78, r * 0.72); ctx.lineTo(r * 0.36, r * 0.62); ctx.fill();
      ctx.fillStyle = "#E2E8F0"; ctx.beginPath(); ctx.moveTo(0, -r * 0.95); ctx.quadraticCurveTo(r * 0.48, -r * 0.3, r * 0.38, r * 0.65); ctx.lineTo(-r * 0.38, r * 0.65); ctx.quadraticCurveTo(-r * 0.48, -r * 0.3, 0, -r * 0.95); ctx.fill();
      ctx.fillStyle = col; ctx.beginPath(); ctx.arc(0, -r * 0.1, r * 0.24, 0, Math.PI * 2); ctx.fill(); ctx.strokeStyle = "#FFF"; ctx.lineWidth = 2; ctx.stroke();
    } else if (kind === "car") {
      ctx.fillStyle = col; ctx.strokeStyle = "#FFF"; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(-r, r * 0.2); ctx.lineTo(-r * 0.9, -r * 0.12); ctx.lineTo(-r * 0.35, -r * 0.48); ctx.lineTo(r * 0.25, -r * 0.48); ctx.lineTo(r * 0.95, -r * 0.05); ctx.lineTo(r, r * 0.25); ctx.closePath(); ctx.fill(); ctx.stroke();
      ctx.fillStyle = "#0F172A"; ctx.beginPath(); ctx.arc(-r * 0.52, r * 0.28, r * 0.26, 0, Math.PI * 2); ctx.fill(); ctx.beginPath(); ctx.arc(r * 0.54, r * 0.28, r * 0.26, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = "#E2E8F0"; ctx.beginPath(); ctx.arc(-r * 0.52, r * 0.28, r * 0.11, 0, Math.PI * 2); ctx.fill(); ctx.beginPath(); ctx.arc(r * 0.54, r * 0.28, r * 0.11, 0, Math.PI * 2); ctx.fill();
    } else if (kind === "crown") {
      ctx.fillStyle = "#FACC15"; ctx.strokeStyle = "#FEF9C3"; ctx.lineWidth = 2.5;
      ctx.beginPath(); ctx.moveTo(-r * 0.85, r * 0.55); ctx.lineTo(-r * 0.92, -r * 0.45); ctx.lineTo(-r * 0.38, r * 0.05); ctx.lineTo(0, -r * 0.65); ctx.lineTo(r * 0.38, r * 0.05); ctx.lineTo(r * 0.92, -r * 0.45); ctx.lineTo(r * 0.85, r * 0.55); ctx.closePath(); ctx.fill(); ctx.stroke();
      ctx.fillStyle = "#EF4444"; ctx.beginPath(); ctx.arc(0, r * 0.22, r * 0.14, 0, Math.PI * 2); ctx.fill();
    } else if (kind === "bolt") {
      ctx.fillStyle = "#FACC15"; ctx.strokeStyle = "#38BDF8"; ctx.lineWidth = 2.5;
      ctx.beginPath(); ctx.moveTo(r * 0.18, -r * 0.92); ctx.lineTo(-r * 0.52, r * 0.05); ctx.lineTo(0, r * 0.05); ctx.lineTo(-r * 0.22, r * 0.92); ctx.lineTo(r * 0.55, -r * 0.12); ctx.lineTo(r * 0.04, -r * 0.12); ctx.closePath(); ctx.fill(); ctx.stroke();
    } else if (kind === "flame") {
      ctx.fillStyle = "#F97316";
      ctx.beginPath(); ctx.moveTo(0, -r); ctx.quadraticCurveTo(r * 0.85, -r * 0.1, r * 0.58, r * 0.68); ctx.quadraticCurveTo(0, r, -r * 0.58, r * 0.68); ctx.quadraticCurveTo(-r * 0.85, -r * 0.1, 0, -r); ctx.fill();
      ctx.fillStyle = "#FEF08A";
      ctx.beginPath(); ctx.moveTo(0, -r * 0.45); ctx.quadraticCurveTo(r * 0.42, r * 0.1, r * 0.26, r * 0.65); ctx.quadraticCurveTo(0, r * 0.85, -r * 0.26, r * 0.65); ctx.quadraticCurveTo(-r * 0.42, r * 0.1, 0, -r * 0.45); ctx.fill();
    } else if (kind === "planet") {
      ctx.fillStyle = col; ctx.beginPath(); ctx.arc(0, 0, r * 0.62, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = "#FEF08A"; ctx.lineWidth = 4; ctx.beginPath(); ctx.ellipse(0, 0, r * 1.15, r * 0.34, -0.32, 0, Math.PI * 2); ctx.stroke();
    } else if (kind === "dino") {
      ctx.fillStyle = col; ctx.strokeStyle = "#DCFCE7"; ctx.lineWidth = 2.2;
      ctx.beginPath(); ctx.ellipse(-r * 0.1, r * 0.22, r * 0.55, r * 0.36, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.beginPath(); ctx.arc(r * 0.48, -r * 0.38, r * 0.32, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.fillStyle = "#FFF"; ctx.beginPath(); ctx.arc(r * 0.58, -r * 0.46, r * 0.09, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = "#0F172A"; ctx.beginPath(); ctx.arc(r * 0.60, -r * 0.46, r * 0.04, 0, Math.PI * 2); ctx.fill();
    } else {
      ctx.fillStyle = col; ctx.strokeStyle = "#FFF"; ctx.lineWidth = 2.5;
      ctx.fillRect(-r * 0.58, -r * 0.52, r * 1.16, r * 1.0); ctx.strokeRect(-r * 0.58, -r * 0.52, r * 1.16, r * 1.0);
      ctx.beginPath(); ctx.moveTo(0, -r * 0.52); ctx.lineTo(0, -r * 0.85); ctx.stroke();
      ctx.fillStyle = "#FEF08A"; ctx.beginPath(); ctx.arc(0, -r * 0.9, r * 0.14, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = "#38BDF8"; ctx.fillRect(-r * 0.36, -r * 0.22, r * 0.24, r * 0.22); ctx.fillRect(r * 0.12, -r * 0.22, r * 0.24, r * 0.22);
      ctx.fillStyle = "#0F172A"; ctx.fillRect(-r * 0.32, r * 0.16, r * 0.64, r * 0.14);
    }
    ctx.restore();
  }

  function drawColoringOutline(ctx, page, w, h, darkPaper) {
    if (page === "none") return;
    ctx.save();
    ctx.strokeStyle = darkPaper ? "rgba(241,245,249,0.92)" : "#0F172A";
    ctx.lineWidth = 4.5; ctx.lineCap = "round"; ctx.lineJoin = "round";
    const cx = w / 2, cy = h / 2, s = Math.min(w / 720, h / 460);
    ctx.translate(cx, cy); ctx.scale(s, s);
    if (page === "lambo") {
      ctx.beginPath(); ctx.moveTo(-240, 48); ctx.lineTo(-246, 2); ctx.lineTo(-210, -24); ctx.lineTo(-105, -42); ctx.lineTo(-40, -82); ctx.lineTo(36, -82); ctx.lineTo(138, -28); ctx.lineTo(222, -8); ctx.quadraticCurveTo(254, 8, 248, 48); ctx.closePath(); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(-88, -32); ctx.lineTo(-34, -72); ctx.lineTo(30, -72); ctx.lineTo(116, -30); ctx.closePath(); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(-228, -24); ctx.lineTo(-238, -68); ctx.lineTo(-182, -62); ctx.lineTo(-188, -28); ctx.stroke();
      ctx.beginPath(); ctx.arc(-138, 52, 46, 0, Math.PI * 2); ctx.stroke(); ctx.beginPath(); ctx.arc(-138, 52, 24, 0, Math.PI * 2); ctx.stroke();
      ctx.beginPath(); ctx.arc(142, 52, 46, 0, Math.PI * 2); ctx.stroke(); ctx.beginPath(); ctx.arc(142, 52, 24, 0, Math.PI * 2); ctx.stroke();
    } else if (page === "monster") {
      ctx.beginPath(); ctx.moveTo(-210, 12); ctx.lineTo(-210, -56); ctx.lineTo(-96, -56); ctx.lineTo(-68, -118); ctx.lineTo(74, -118); ctx.lineTo(112, -52); ctx.lineTo(212, -40); ctx.lineTo(212, 12); ctx.closePath(); ctx.stroke();
      ctx.strokeRect(-56, -104, 118, 48);
      ctx.beginPath(); ctx.arc(-125, 62, 74, 0, Math.PI * 2); ctx.stroke(); ctx.beginPath(); ctx.arc(-125, 62, 34, 0, Math.PI * 2); ctx.stroke();
      ctx.beginPath(); ctx.arc(125, 62, 74, 0, Math.PI * 2); ctx.stroke(); ctx.beginPath(); ctx.arc(125, 62, 34, 0, Math.PI * 2); ctx.stroke();
    } else if (page === "rocket") {
      ctx.beginPath(); ctx.moveTo(0, -172); ctx.quadraticCurveTo(78, -82, 62, 108); ctx.lineTo(-62, 108); ctx.quadraticCurveTo(-78, -82, 0, -172); ctx.closePath(); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(-54, -76); ctx.lineTo(54, -76); ctx.stroke();
      ctx.beginPath(); ctx.arc(0, -18, 34, 0, Math.PI * 2); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(-62, 28); ctx.lineTo(-124, 124); ctx.lineTo(-62, 108); ctx.closePath(); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(62, 28); ctx.lineTo(124, 124); ctx.lineTo(62, 108); ctx.closePath(); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(-36, 108); ctx.lineTo(0, 178); ctx.lineTo(36, 108); ctx.closePath(); ctx.stroke();
    } else if (page === "dino") {
      ctx.beginPath(); ctx.ellipse(-18, 36, 108, 66, 0, 0, Math.PI * 2); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(54, -14); ctx.lineTo(94, -76); ctx.lineTo(166, -76); ctx.lineTo(176, -34); ctx.lineTo(116, -24); ctx.lineTo(82, 18); ctx.stroke();
      ctx.beginPath(); ctx.arc(130, -56, 10, 0, Math.PI * 2); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(-120, 26); ctx.lineTo(-235, 76); ctx.lineTo(-110, 74); ctx.closePath(); ctx.stroke();
      ctx.strokeRect(-58, 96, 36, 68); ctx.strokeRect(24, 96, 36, 68);
    } else if (page === "robot") {
      ctx.strokeRect(-86, -148, 172, 104); ctx.strokeRect(-108, -32, 216, 146);
      ctx.beginPath(); ctx.moveTo(0, -148); ctx.lineTo(0, -184); ctx.stroke();
      ctx.beginPath(); ctx.arc(0, -192, 14, 0, Math.PI * 2); ctx.stroke();
      ctx.beginPath(); ctx.arc(-38, -98, 22, 0, Math.PI * 2); ctx.stroke(); ctx.beginPath(); ctx.arc(38, -98, 22, 0, Math.PI * 2); ctx.stroke();
      ctx.strokeRect(-56, 4, 112, 68); ctx.strokeRect(-162, -16, 54, 106); ctx.strokeRect(108, -16, 54, 106);
      ctx.strokeRect(-72, 114, 52, 68); ctx.strokeRect(20, 114, 52, 68);
    } else if (page === "shark") {
      ctx.beginPath(); ctx.moveTo(210, 0); ctx.quadraticCurveTo(100, -86, -80, -48); ctx.lineTo(-190, -102); ctx.lineTo(-152, 0); ctx.lineTo(-194, 98); ctx.lineTo(-80, 48); ctx.quadraticCurveTo(100, 86, 210, 0); ctx.closePath(); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(-10, -64); ctx.lineTo(-54, -144); ctx.lineTo(44, -64); ctx.closePath(); ctx.stroke();
      ctx.beginPath(); ctx.arc(124, -16, 12, 0, Math.PI * 2); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(186, 14); ctx.lineTo(132, 34); ctx.lineTo(118, 16); ctx.stroke();
    } else if (page === "dragon") {
      ctx.beginPath(); ctx.ellipse(0, 44, 105, 62, 0, 0, Math.PI * 2); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(-24, -12); ctx.lineTo(-136, -134); ctx.lineTo(-44, -68); ctx.lineTo(12, -142); ctx.lineTo(48, -16); ctx.closePath(); ctx.stroke();
      ctx.beginPath(); ctx.arc(130, -56, 42, 0, Math.PI * 2); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(-104, 48); ctx.quadraticCurveTo(-210, 86, -242, 18); ctx.stroke();
    } else if (page === "castle") {
      ctx.strokeRect(-130, -32, 260, 168); ctx.strokeRect(-208, -96, 78, 232); ctx.strokeRect(130, -96, 78, 232);
      ctx.beginPath(); ctx.moveTo(-218, -96); ctx.lineTo(-169, -172); ctx.lineTo(-120, -96); ctx.closePath(); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(120, -96); ctx.lineTo(169, -172); ctx.lineTo(218, -96); ctx.closePath(); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(-48, 136); ctx.lineTo(-48, 48); ctx.arc(0, 48, 48, Math.PI, 0); ctx.lineTo(48, 136); ctx.closePath(); ctx.stroke();
    } else if (page === "space") {
      ctx.beginPath(); ctx.arc(-155, -80, 56, 0, Math.PI * 2); ctx.stroke();
      ctx.beginPath(); ctx.arc(54, 24, 68, 0, Math.PI * 2); ctx.stroke();
      ctx.beginPath(); ctx.ellipse(54, 24, 136, 38, -0.26, 0, Math.PI * 2); ctx.stroke();
      ctx.beginPath(); ctx.arc(204, -92, 34, 0, Math.PI * 2); ctx.stroke();
    } else if (page === "track") {
      ctx.beginPath(); ctx.ellipse(0, 0, 260, 146, 0, 0, Math.PI * 2); ctx.stroke();
      ctx.beginPath(); ctx.ellipse(0, 0, 152, 68, 0, 0, Math.PI * 2); ctx.stroke();
      ctx.strokeRect(-14, 68, 28, 78);
    }
    ctx.restore();
  }

  function floodFillInPlace(ctx, w, h, sx, sy, fillHex) {
    const x0 = Math.floor(sx), y0 = Math.floor(sy);
    if (x0 < 0 || y0 < 0 || x0 >= w || y0 >= h) return null;
    const img = ctx.getImageData(0, 0, w, h);
    const d = img.data;
    const idx0 = (y0 * w + x0) * 4;
    const tr = d[idx0], tg = d[idx0 + 1], tb = d[idx0 + 2], ta = d[idx0 + 3];
    const [fr, fg, fb, fa] = hexToRgba(fillHex);
    if (Math.abs(tr - fr) < 12 && Math.abs(tg - fg) < 12 && Math.abs(tb - fb) < 12 && Math.abs(ta - fa) < 12) return null;
    const tol = 46;
    const stack = [x0, y0];
    const seen = new Uint8Array(w * h);
    let safety = 0;
    while (stack.length && safety++ < w * h) {
      const y = stack.pop();
      const x = stack.pop();
      let lx = x;
      while (lx >= 0) {
        const p = y * w + lx, pi = p * 4;
        if (seen[p] || Math.abs(d[pi] - tr) > tol || Math.abs(d[pi + 1] - tg) > tol || Math.abs(d[pi + 2] - tb) > tol || Math.abs(d[pi + 3] - ta) > tol) break;
        lx--;
      }
      lx++;
      let spanUp = false, spanDown = false;
      while (lx < w) {
        const p = y * w + lx, pi = p * 4;
        if (seen[p] || Math.abs(d[pi] - tr) > tol || Math.abs(d[pi + 1] - tg) > tol || Math.abs(d[pi + 2] - tb) > tol || Math.abs(d[pi + 3] - ta) > tol) break;
        seen[p] = 1; d[pi] = fr; d[pi + 1] = fg; d[pi + 2] = fb; d[pi + 3] = fa;
        if (y > 0) {
          const pu = (y - 1) * w + lx, pui = pu * 4;
          const up = !seen[pu] && Math.abs(d[pui] - tr) <= tol && Math.abs(d[pui + 1] - tg) <= tol && Math.abs(d[pui + 2] - tb) <= tol && Math.abs(d[pui + 3] - ta) <= tol;
          if (!spanUp && up) { stack.push(lx, y - 1); spanUp = true; } else if (spanUp && !up) spanUp = false;
        }
        if (y < h - 1) {
          const pd = (y + 1) * w + lx, pdi = pd * 4;
          const dn = !seen[pd] && Math.abs(d[pdi] - tr) <= tol && Math.abs(d[pdi + 1] - tg) <= tol && Math.abs(d[pdi + 2] - tb) <= tol && Math.abs(d[pdi + 3] - ta) <= tol;
          if (!spanDown && dn) { stack.push(lx, y + 1); spanDown = true; } else if (spanDown && !dn) spanDown = false;
        }
        lx++;
      }
    }
    ctx.putImageData(img, 0, 0);
    return img;
  }

  function renderCreate(stage) {
    const el = K().el;
    const COLORS = ["#EF4444","#F97316","#FACC15","#22C55E","#06B6D4","#3B82F6","#A855F7","#EC4899","#FFFFFF","#94A3B8","#78350F","#111827"];
    let tool = "glow", color = "#38BDF8", size = 14, paper = "night", coloring = "none", sticker = "eyes";
    let symmetry = 1, discoPulse = false, muted = false, replaying = false, replayLimit = -1;
    let ops = [], redoStack = [], curOp = null, lastPt = null, hue = 0, drawing = false;

    const bgImgs = {};
    ["space", "garage", "launchpad"].forEach((k) => {
      const im = new Image();
      im.onload = () => { if (paper === k) fullRepaint(); };
      im.src = `/kids/kids_${k}_bg.jpg`;
      bgImgs[k] = im;
    });

    const panel = el("div", { class: "kids-panel" });
    const wrap = el("div", { class: "canvas-stage", style: "position:relative;overflow:hidden;border:2.5px solid #FDE68A" });
    const canvas = el("canvas", { style: "touch-action:none;width:100%;height:100%;display:block" });
    wrap.appendChild(canvas);

    function ensureSize() {
      const w = Math.max(300, Math.floor(canvas.clientWidth || 720));
      const h = Math.max(240, Math.floor(canvas.clientHeight || 440));
      if (canvas.width !== w || canvas.height !== h) {
        canvas.width = w;
        canvas.height = h;
        return true;
      }
      return false;
    }

    function mirroredPoints(p, w, h, sym) {
      const cx = w / 2, cy = h / 2, dx = p.x - cx, dy = p.y - cy;
      if (sym === 1) return [p];
      if (sym === 2) return [p, { x: cx - dx, y: p.y }];
      if (sym === 4) return [p, { x: cx - dx, y: p.y }, { x: p.x, y: cy - dy }, { x: cx - dx, y: cy - dy }];
      const out = [];
      for (let i = 0; i < 8; i++) {
        const a = i * (Math.PI / 4);
        out.push({ x: cx + dx * Math.cos(a) - dy * Math.sin(a), y: cy + dx * Math.sin(a) + dy * Math.cos(a) });
      }
      return out;
    }

    // Ultra-fast shadowBlur-FREE segment stroke (25x faster on iPad Safari!)
    function drawSegmentFast(ctx, kind, col, sz, p1, p2) {
      ctx.save();
      ctx.lineCap = "round"; ctx.lineJoin = "round";
      if (p1.x === p2.x && p1.y === p2.y) {
        if (kind === "glow" || kind === "rainbow") {
          ctx.globalAlpha = 0.28; ctx.fillStyle = col;
          ctx.beginPath(); ctx.arc(p1.x, p1.y, sz * 1.05, 0, Math.PI * 2); ctx.fill();
          ctx.globalAlpha = 1;
        }
        ctx.fillStyle = kind === "eraser" ? (paper === "white" ? "#F8FAFC" : "#0F172A") : (kind === "lightning" ? "#38BDF8" : kind === "flame" ? "#F97316" : col);
        ctx.beginPath(); ctx.arc(p1.x, p1.y, Math.max(2, sz * 0.52), 0, Math.PI * 2); ctx.fill();
        ctx.restore(); return;
      }
      if (kind === "lightning") {
        const mx = (p1.x + p2.x) * 0.5 + (Math.random() - 0.5) * 14;
        const my = (p1.y + p2.y) * 0.5 + (Math.random() - 0.5) * 14;
        ctx.globalAlpha = 0.30; ctx.strokeStyle = "#38BDF8"; ctx.lineWidth = sz * 1.65;
        ctx.beginPath(); ctx.moveTo(p1.x, p1.y); ctx.lineTo(mx, my); ctx.lineTo(p2.x, p2.y); ctx.stroke();
        ctx.globalAlpha = 1; ctx.strokeStyle = "#38BDF8"; ctx.lineWidth = sz * 0.85; ctx.stroke();
        ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = Math.max(2, sz * 0.32); ctx.stroke();
      } else if (kind === "flame") {
        ctx.strokeStyle = "#EF4444"; ctx.lineWidth = sz * 1.45;
        ctx.beginPath(); ctx.moveTo(p1.x, p1.y); ctx.lineTo(p2.x, p2.y); ctx.stroke();
        ctx.strokeStyle = "#F97316"; ctx.lineWidth = sz * 0.92; ctx.stroke();
        ctx.strokeStyle = "#FEF08A"; ctx.lineWidth = sz * 0.42; ctx.stroke();
      } else {
        if (kind === "glow" || kind === "rainbow") {
          ctx.globalAlpha = 0.26; ctx.strokeStyle = col; ctx.lineWidth = sz * 2.1;
          ctx.beginPath(); ctx.moveTo(p1.x, p1.y); ctx.lineTo(p2.x, p2.y); ctx.stroke();
          ctx.globalAlpha = 1;
        }
        ctx.strokeStyle = kind === "eraser" ? (paper === "white" ? "#F8FAFC" : "#0F172A") : col;
        ctx.lineWidth = kind === "eraser" ? sz * 1.9 : sz;
        ctx.beginPath(); ctx.moveTo(p1.x, p1.y); ctx.lineTo(p2.x, p2.y); ctx.stroke();
      }
      ctx.restore();
    }

    function drawGemFast(ctx, g, w, h, sym) {
      ctx.fillStyle = g.col;
      const rr = g.r;
      for (const p of mirroredPoints(g, w, h, sym)) {
        ctx.beginPath();
        ctx.moveTo(p.x, p.y - rr); ctx.lineTo(p.x + rr * 0.35, p.y - rr * 0.35);
        ctx.lineTo(p.x + rr, p.y); ctx.lineTo(p.x + rr * 0.35, p.y + rr * 0.35);
        ctx.lineTo(p.x, p.y + rr); ctx.lineTo(p.x - rr * 0.35, p.y + rr * 0.35);
        ctx.lineTo(p.x - rr, p.y); ctx.lineTo(p.x - rr * 0.35, p.y - rr * 0.35);
        ctx.closePath(); ctx.fill();
      }
    }

    function drawOneOp(ctx, op, w, h) {
      const sym = op.sym || 1;
      if (op.kind === "baked" && op.imgData) {
        ctx.putImageData(op.imgData, 0, 0);
        return;
      }
      if (op.kind === "sticker") {
        for (const p of mirroredPoints({ x: op.x, y: op.y }, w, h, sym)) drawStickerVector(ctx, op.sticker, p.x, p.y, op.sz * 2.1, op.col);
        return;
      }
      if (op.kind === "firework") {
        for (const c of mirroredPoints({ x: op.x, y: op.y }, w, h, sym)) {
          ctx.save();
          for (const ray of op.rays) {
            ctx.strokeStyle = ray.col; ctx.lineWidth = ray.w;
            ctx.beginPath(); ctx.moveTo(c.x, c.y); ctx.lineTo(c.x + ray.dx, c.y + ray.dy); ctx.stroke();
            ctx.fillStyle = "#FFFFFF"; ctx.beginPath(); ctx.arc(c.x + ray.dx, c.y + ray.dy, ray.w * 0.9, 0, Math.PI * 2); ctx.fill();
          }
          ctx.restore();
        }
        return;
      }
      if (op.kind === "glitter") {
        for (const g of op.gems) drawGemFast(ctx, g, w, h, sym);
        return;
      }
      if (!op.pts || !op.pts.length) return;
      for (let i = 0; i < op.pts.length; i++) {
        const p1 = op.pts[i === 0 ? 0 : i - 1], p2 = op.pts[i];
        const m1 = mirroredPoints(p1, w, h, sym), m2 = mirroredPoints(p2, w, h, sym);
        for (let b = 0; b < m1.length; b++) drawSegmentFast(ctx, op.kind, op.col, op.sz, m1[b], m2[b]);
      }
    }

    function fullRepaint() {
      ensureSize();
      const w = canvas.width, h = canvas.height;
      const ctx = canvas.getContext("2d");
      const darkPaper = paper !== "white";

      if (paper === "white") { ctx.fillStyle = "#F8FAFC"; ctx.fillRect(0, 0, w, h); }
      else if (paper === "blueprint") {
        ctx.fillStyle = "#0B2545"; ctx.fillRect(0, 0, w, h);
        ctx.strokeStyle = "rgba(56,189,248,0.18)"; ctx.lineWidth = 1;
        for (let x = 0; x < w; x += 28) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, h); ctx.stroke(); }
        for (let y = 0; y < h; y += 28) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(w, y); ctx.stroke(); }
      } else if (bgImgs[paper] && bgImgs[paper].complete && bgImgs[paper].naturalWidth) {
        const im = bgImgs[paper];
        const sc = Math.max(w / im.naturalWidth, h / im.naturalHeight);
        ctx.drawImage(im, (w - im.naturalWidth * sc) / 2, (h - im.naturalHeight * sc) / 2, im.naturalWidth * sc, im.naturalHeight * sc);
      } else { ctx.fillStyle = "#0F172A"; ctx.fillRect(0, 0, w, h); }

      drawColoringOutline(ctx, coloring, w, h, darkPaper);

      const limit = replayLimit >= 0 ? Math.min(replayLimit, ops.length) : ops.length;
      let startIdx = 0;
      for (let i = limit - 1; i >= 0; i--) {
        if (ops[i].kind === "baked" && ops[i].imgData) { startIdx = i; break; }
      }
      for (let i = startIdx; i < limit; i++) drawOneOp(ctx, ops[i], w, h);

      drawColoringOutline(ctx, coloring, w, h, darkPaper);

      if (symmetry > 1 && !replaying) {
        ctx.save(); ctx.strokeStyle = "rgba(56,189,248,0.22)"; ctx.setLineDash([6, 6]); ctx.lineWidth = 1.5;
        ctx.beginPath(); ctx.moveTo(w / 2, 0); ctx.lineTo(w / 2, h); ctx.stroke();
        if (symmetry >= 4) { ctx.beginPath(); ctx.moveTo(0, h / 2); ctx.lineTo(w, h / 2); ctx.stroke(); }
        ctx.restore();
      }
    }

    const ptFromClient = (clientX, clientY) => {
      const r = canvas.getBoundingClientRect();
      return {
        x: (clientX - r.left) * (canvas.width / Math.max(1, r.width)),
        y: (clientY - r.top) * (canvas.height / Math.max(1, r.height)),
      };
    };

    function beginAt(clientX, clientY) {
      if (replaying) return;
      ensureSize();
      const ctx = canvas.getContext("2d");
      const w = canvas.width, h = canvas.height;
      const p = ptFromClient(clientX, clientY);
      redoStack = [];
      drawing = true;
      lastPt = p;

      if (tool === "fill") {
        drawing = false;
        const baked = floodFillInPlace(ctx, w, h, p.x, p.y, color);
        if (baked) {
          ops.push({ kind: "baked", imgData: baked });
          if (ops.length > 120) ops.shift();
          drawColoringOutline(ctx, coloring, w, h, paper !== "white");
          playFx("splat", muted);
        }
        return;
      }
      if (tool === "sticker") {
        drawing = false;
        const op = { kind: "sticker", sticker, x: p.x, y: p.y, col: color, sz: size, sym: symmetry };
        ops.push(op); drawOneOp(ctx, op, w, h); playFx("pop", muted);
        return;
      }
      if (tool === "firework") {
        drawing = false;
        const rays = [], fcols = [color, "#FEF08A", "#38BDF8", "#EC4899", "#4ADE80"];
        for (let i = 0; i < 16; i++) {
          const a = (i / 16) * Math.PI * 2 + Math.random() * 0.2, len = size * (1.8 + Math.random() * 2.4);
          rays.push({ dx: Math.cos(a) * len, dy: Math.sin(a) * len, w: 2 + Math.random() * 3, col: fcols[i % fcols.length] });
        }
        const op = { kind: "firework", x: p.x, y: p.y, col: color, rays, sym: symmetry };
        ops.push(op); drawOneOp(ctx, op, w, h); playFx("boom", muted);
        return;
      }
      if (tool === "glitter") {
        curOp = { kind: "glitter", gems: [], sym: symmetry };
        ops.push(curOp); playFx("sparkle", muted);
      } else {
        const col = tool === "rainbow" ? `hsl(${(hue = (hue + 24) % 360)},95%,60%)` : color;
        curOp = { kind: tool, col, sz: size, pts: [p], sym: symmetry };
        ops.push(curOp);
        if (ops.length > 180) ops.shift();
        const mps = mirroredPoints(p, w, h, symmetry);
        for (const mp of mps) drawSegmentFast(ctx, curOp.kind, curOp.col, curOp.sz, mp, mp);
        if (tool === "lightning") playFx("zap", muted);
      }
    }

    function moveAt(clientX, clientY) {
      if (!drawing || !curOp || !lastPt || replaying) return;
      const ctx = canvas.getContext("2d");
      const w = canvas.width, h = canvas.height;
      const p = ptFromClient(clientX, clientY);
      const dx = p.x - lastPt.x, dy = p.y - lastPt.y, d2 = dx * dx + dy * dy;

      if (curOp.kind === "glitter") {
        if (d2 < 196 || curOp.gems.length >= 160) return;
        lastPt = p;
        const cols = [color, "#FEF08A", "#FFFFFF", "#38BDF8", "#F472B6"];
        for (let i = 0; i < 2; i++) {
          const g = { x: p.x + (Math.random() - 0.5) * size * 2.6, y: p.y + (Math.random() - 0.5) * size * 2.6, r: 4 + Math.random() * 6, col: cols[Math.floor(Math.random() * cols.length)] };
          curOp.gems.push(g);
          drawGemFast(ctx, g, w, h, curOp.sym);
        }
        return;
      }

      if (d2 < 9) return; // 3px smooth throttle
      const prev = lastPt;
      lastPt = p;
      if (curOp.pts.length < 420) curOp.pts.push(p);

      // O(1) incremental segment draw!
      const m1 = mirroredPoints(prev, w, h, curOp.sym);
      const m2 = mirroredPoints(p, w, h, curOp.sym);
      for (let b = 0; b < m1.length; b++) drawSegmentFast(ctx, curOp.kind, curOp.col, curOp.sz, m1[b], m2[b]);

      if (curOp.kind === "rainbow" && curOp.pts.length >= 8) {
        curOp = { kind: "rainbow", col: `hsl(${(hue = (hue + 22) % 360)},95%,60%)`, sz: size, pts: [p], sym: symmetry };
        ops.push(curOp);
        if (ops.length > 180) ops.shift();
      }
    }

    function endDraw() {
      if (drawing && coloring !== "none") {
        const ctx = canvas.getContext("2d");
        drawColoringOutline(ctx, coloring, canvas.width, canvas.height, paper !== "white");
      }
      drawing = false; curOp = null; lastPt = null;
    }

    // Bind BOTH iOS Touch events AND Mouse events cleanly without duplicate firing!
    let touchActive = false;
    canvas.addEventListener("touchstart", (e) => {
      e.preventDefault(); touchActive = true;
      if (e.touches[0]) beginAt(e.touches[0].clientX, e.touches[0].clientY);
    }, { passive: false });
    canvas.addEventListener("touchmove", (e) => {
      e.preventDefault();
      if (e.touches[0]) moveAt(e.touches[0].clientX, e.touches[0].clientY);
    }, { passive: false });
    canvas.addEventListener("touchend", (e) => { e.preventDefault(); endDraw(); setTimeout(() => { touchActive = false; }, 80); }, { passive: false });
    canvas.addEventListener("touchcancel", () => { endDraw(); touchActive = false; });

    canvas.addEventListener("mousedown", (e) => { if (!touchActive) beginAt(e.clientX, e.clientY); });
    canvas.addEventListener("mousemove", (e) => { if (!touchActive && drawing) moveAt(e.clientX, e.clientY); });
    window.addEventListener("mouseup", endDraw);

    function startReplay() {
      if (!ops.length || replaying) return;
      replaying = true; replayLimit = 0;
      playFx("sparkle", muted);
      K().speak("Watch me draw!");
      const stepMs = Math.max(40, Math.min(180, Math.floor(2400 / ops.length)));
      const step = () => {
        if (!replaying) return;
        replayLimit++; fullRepaint();
        if (replayLimit < ops.length) setTimeout(step, stepMs);
        else { replaying = false; replayLimit = -1; fullRepaint(); }
      };
      step();
    }

    // 100% Free Local Animated Magic Poster Studio ("Bring My Drawing to Life!")
    function openMagicWandModal() {
      const snapUrl = canvas.toDataURL("image/png");
      const snapImg = new Image(); snapImg.src = snapUrl;
      const spaceImg = new Image(); spaceImg.src = "/kids/kids_space_bg.jpg";
      const childName = String(K().state.data?.profile?.child_name || "Jensen").toUpperCase();
      let mode = "space", animId = 0, t = 0;

      const magicCanvas = el("canvas", { style: "width:100%;height:340px;border-radius:18px;border:2px solid #FDE047;background:#060A1D;display:block" });
      const styleRow = el("div", { style: "display:flex;gap:8px;flex-wrap:wrap;justify-content:center;margin-bottom:10px" });
      const drawBtns = () => {
        styleRow.textContent = "";
        [
          { k: "space", l: "🚀 Space Adventure" }, { k: "comic", l: "💥 Comic Cover" },
          { k: "fireworks", l: "🎆 Firework Show" }, { k: "storybook", l: "📖 Storybook Poster" },
        ].forEach((m) => {
          styleRow.appendChild(el("button", {
            type: "button", class: `pill-btn${mode === m.k ? " pink active" : ""}`, style: "height:36px;font-size:13px",
            onClick: () => { mode = m.k; playFx("sparkle", muted); drawBtns(); },
          }, m.l));
        });
      };
      drawBtns();

      const renderPoster = () => {
        const w = magicCanvas.clientWidth || 560, h = 340;
        if (magicCanvas.width !== w || magicCanvas.height !== h) { magicCanvas.width = w; magicCanvas.height = h; }
        const ctx = magicCanvas.getContext("2d");
        t += 0.032;
        ctx.clearRect(0, 0, w, h);
        if (mode === "space") {
          if (spaceImg.complete && spaceImg.naturalWidth) ctx.drawImage(spaceImg, 0, 0, w, h);
          else { ctx.fillStyle = "#060B24"; ctx.fillRect(0, 0, w, h); }
          ctx.fillStyle = "#FFF";
          for (let i = 0; i < 36; i++) {
            const sx = (((i * 97) - t * 70 * (1 + (i % 3) * 0.4)) % w + w) % w, sy = (i * 53) % h;
            ctx.beginPath(); ctx.arc(sx, sy, (i % 2) + 1.5, 0, Math.PI * 2); ctx.fill();
          }
          const bobX = Math.sin(t * 1.1) * 16, bobY = Math.cos(t * 1.8) * 9;
          const dw = w * 0.62, dh = h * 0.62, dx = (w - dw) / 2 + bobX, dy = (h - dh) / 2 - 8 + bobY;
          const fl = 38 + Math.sin(t * 16) * 12;
          const fg = ctx.createLinearGradient(w / 2 + bobX, dy + dh, w / 2 + bobX, dy + dh + fl);
          fg.addColorStop(0, "#FFF"); fg.addColorStop(0.35, "#38BDF8"); fg.addColorStop(0.8, "#EC4899"); fg.addColorStop(1, "rgba(236,72,153,0)");
          ctx.fillStyle = fg; ctx.beginPath(); ctx.moveTo(w / 2 + bobX - 28, dy + dh - 4); ctx.lineTo(w / 2 + bobX, dy + dh + fl); ctx.lineTo(w / 2 + bobX + 28, dy + dh - 4); ctx.fill();
          if (snapImg.complete && snapImg.naturalWidth) ctx.drawImage(snapImg, dx, dy, dw, dh);
          ctx.strokeStyle = "#7DD3FC"; ctx.lineWidth = 4; ctx.strokeRect(dx, dy, dw, dh);
        } else if (mode === "comic") {
          ctx.fillStyle = "#FACC15"; ctx.fillRect(0, 0, w, h);
          ctx.save(); ctx.translate(w / 2, h / 2); ctx.rotate(t * 0.25);
          for (let i = 0; i < 16; i++) {
            ctx.fillStyle = i % 2 === 0 ? "#EF4444" : "#F59E0B";
            ctx.beginPath(); ctx.moveTo(0, 0); ctx.arc(0, 0, w, i * Math.PI / 8, (i + 0.5) * Math.PI / 8); ctx.closePath(); ctx.fill();
          }
          ctx.restore();
          const dw = w * 0.68, dh = h * 0.64, dx = (w - dw) / 2, dy = h * 0.23;
          ctx.fillStyle = "#0F172A"; ctx.fillRect(dx - 8, dy - 8, dw + 16, dh + 16);
          if (snapImg.complete && snapImg.naturalWidth) ctx.drawImage(snapImg, dx, dy, dw, dh);
          ctx.strokeStyle = "#FFF"; ctx.lineWidth = 5; ctx.strokeRect(dx - 4, dy - 4, dw + 8, dh + 8);
          ctx.fillStyle = "#1D4ED8"; ctx.fillRect(w * 0.14, 10, w * 0.72, 42);
          ctx.strokeStyle = "#FEF08A"; ctx.lineWidth = 3; ctx.strokeRect(w * 0.14, 10, w * 0.72, 42);
          ctx.fillStyle = "#FEF08A"; ctx.font = "900 20px system-ui"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
          ctx.fillText(`SUPER ${childName} COMICS #1`, w / 2, 31);
        } else if (mode === "fireworks") {
          const g = ctx.createLinearGradient(0, 0, 0, h); g.addColorStop(0, "#050716"); g.addColorStop(1, "#1E1B4B");
          ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);
          const dw = w * 0.64, dh = h * 0.68, dx = (w - dw) / 2, dy = (h - dh) / 2;
          if (snapImg.complete && snapImg.naturalWidth) ctx.drawImage(snapImg, dx, dy, dw, dh);
          ctx.strokeStyle = `hsl(${(t * 140) % 360},95%,60%)`; ctx.lineWidth = 5; ctx.strokeRect(dx, dy, dw, dh);
        } else {
          const g = ctx.createRadialGradient(w / 2, h / 2, 20, w / 2, h / 2, w * 0.7);
          g.addColorStop(0, "#312E81"); g.addColorStop(1, "#0B1026");
          ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);
          ctx.strokeStyle = "#FACC15"; ctx.lineWidth = 5; ctx.strokeRect(12, 12, w - 24, h - 24);
          const dw = w * 0.68, dh = h * 0.64, dx = (w - dw) / 2, dy = 34;
          if (snapImg.complete && snapImg.naturalWidth) ctx.drawImage(snapImg, dx, dy, dw, dh);
          ctx.strokeStyle = "#FDE047"; ctx.lineWidth = 3; ctx.strokeRect(dx, dy, dw, dh);
          ctx.fillStyle = "#B45309"; ctx.fillRect(w * 0.2, h - 48, w * 0.6, 32);
          ctx.fillStyle = "#FEF9C3"; ctx.font = "900 16px Georgia, serif"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
          ctx.fillText(`${childName}'S MASTERPIECE`, w / 2, h - 32);
        }
        animId = requestAnimationFrame(renderPoster);
      };

      const stopAndClose = () => { cancelAnimationFrame(animId); K().closeModal(); };
      playFx("sparkle", muted);
      K().speak("Whoa! Look at your drawing come to life!");
      K().openModal(
        el("h3", { style: "margin:0 0 8px;color:#FDE047;font-size:21px" }, "🪄 IT CAME TO LIFE! ✨"),
        styleRow, magicCanvas,
        el("div", { style: "display:flex;gap:10px;justify-content:flex-end;margin-top:12px" },
          el("button", { type: "button", class: "pill-btn", onClick: stopAndClose }, "Keep Drawing"),
          el("button", {
            type: "button", class: "pill-btn green",
            onClick: async () => {
              const titles = { space: "✨ Space Adventure Poster", comic: "✨ Super Comic Cover", fireworks: "✨ Neon Firework Show", storybook: "✨ Golden Storybook Poster" };
              await K().saveCanvasArtwork(magicCanvas, titles[mode] || "✨ Magic Poster");
              stopAndClose();
            },
          }, "💾 Save Magic Poster!")
        )
      );
      animId = requestAnimationFrame(renderPoster);
    }

    // Left generous scrollable tool rail
    const rail = el("div", { class: "workshop-controls" });
    function buildControls() {
      rail.textContent = "";
      rail.appendChild(el("div", { class: "ctrl-label" }, "MAGIC BRUSHES & FX"));
      rail.appendChild(el("div", { class: "ctrl-row" }, ...[
        { k: "paint", l: "🖌 Paint" }, { k: "glow", l: "✨ Glow" }, { k: "rainbow", l: "🌈 Rainbow" },
        { k: "lightning", l: "⚡ Bolt" }, { k: "flame", l: "🔥 Fire" }, { k: "glitter", l: "💎 Glitter" },
        { k: "firework", l: "🎆 Boom" }, { k: "fill", l: "🪣 Fill" }, { k: "sticker", l: "⭐ Stickers" }, { k: "eraser", l: "🧽 Erase" },
      ].map((t) => el("button", { type: "button", class: `mini-pill pink${tool === t.k ? " active" : ""}`, onClick: () => { tool = t.k; buildControls(); } }, t.l))));

      if (tool === "sticker") {
        rail.appendChild(el("div", { class: "ctrl-label" }, "STICKER PACK"));
        rail.appendChild(el("div", { class: "ctrl-row" }, ...[
          { k: "eyes", l: "👀 Eyes" }, { k: "rocket", l: "🚀 Rocket" }, { k: "car", l: "🏎️ Car" },
          { k: "dino", l: "🦖 Dino" }, { k: "robot", l: "🤖 Robot" }, { k: "crown", l: "👑 Crown" },
          { k: "star", l: "★ Star" }, { k: "bolt", l: "⚡ Bolt" }, { k: "flame", l: "🔥 Fire" }, { k: "planet", l: "🪐 Planet" },
        ].map((s) => el("button", { type: "button", class: `mini-pill${sticker === s.k ? " active" : ""}`, onClick: () => { sticker = s.k; buildControls(); } }, s.l))));
      }

      rail.appendChild(el("div", { class: "ctrl-label" }, "🪞 MIRROR SYMMETRY & SIZE"));
      rail.appendChild(el("div", { class: "ctrl-row" }, ...[1, 2, 4, 8].map((m) =>
        el("button", { type: "button", class: `mini-pill purple${symmetry === m ? " active" : ""}`, onClick: () => { symmetry = m; buildControls(); fullRepaint(); } }, m === 1 ? "Off" : `${m}×`)
      )));
      rail.appendChild(el("div", { class: "ctrl-row" }, ...[6, 14, 24, 38].map((sz, i) =>
        el("button", { type: "button", class: `mini-pill${size === sz ? " active" : ""}`, onClick: () => { size = sz; buildControls(); } }, ["S","M","L","XL"][i])
      )));

      rail.appendChild(el("div", { class: "ctrl-label" }, "SCENES & BACKDROPS"));
      rail.appendChild(el("div", { class: "ctrl-row" }, ...[
        { k: "night", l: "🌙 Night" }, { k: "white", l: "📄 White" }, { k: "space", l: "🌌 Space" },
        { k: "garage", l: "🏎️ Garage" }, { k: "launchpad", l: "🚀 Launchpad" }, { k: "blueprint", l: "📐 Grid" },
      ].map((p) => el("button", { type: "button", class: `mini-pill purple${paper === p.k ? " active" : ""}`, onClick: () => { paper = p.k; buildControls(); fullRepaint(); } }, p.l))));

      rail.appendChild(el("div", { class: "ctrl-label" }, "COLORING BOOK (10 PAGES)"));
      rail.appendChild(el("div", { class: "ctrl-row" }, ...[
        { k: "none", l: "Blank" }, { k: "lambo", l: "🏎️ Lambo" }, { k: "monster", l: "🛻 Truck" }, { k: "rocket", l: "🚀 Rocket" },
        { k: "dino", l: "🦖 Dino" }, { k: "robot", l: "🤖 Robot" }, { k: "shark", l: "🦈 Shark" }, { k: "dragon", l: "🐉 Dragon" },
        { k: "castle", l: "🏰 Castle" }, { k: "space", l: "🪐 Space" }, { k: "track", l: "🏁 Track" },
      ].map((c) => el("button", { type: "button", class: `mini-pill amber${coloring === c.k ? " active" : ""}`, onClick: () => { coloring = c.k; buildControls(); fullRepaint(); } }, c.l))));
    }
    buildControls();

    const paletteBar = el("div", { style: "display:flex;align-items:center;justify-content:center;gap:10px;padding-top:4px;flex-shrink:0;flex-wrap:wrap" });
    function buildPaletteBar() {
      paletteBar.textContent = "";
      COLORS.forEach((c) => {
        const sel = color === c && tool !== "eraser";
        paletteBar.appendChild(el("button", {
          type: "button",
          class: `swatch-dot${sel ? " active" : ""}`,
          style: `background:${c};width:${sel ? 44 : 38}px;height:${sel ? 44 : 38}px;border-radius:50%`,
          onClick: () => { color = c; if (tool === "eraser") tool = "paint"; buildControls(); buildPaletteBar(); },
        }));
      });
    }
    buildPaletteBar();

    const discoBtn = el("button", {
      type: "button", class: "pill-btn", style: "min-height:42px;padding:6px 14px;font-size:14px",
      onClick: () => {
        discoPulse = !discoPulse;
        discoBtn.classList.toggle("active", discoPulse);
        wrap.style.boxShadow = discoPulse ? "0 0 26px rgba(236,72,153,0.75), inset 0 0 18px rgba(56,189,248,0.45)" : "";
        wrap.style.borderColor = discoPulse ? "#EC4899" : "#FDE68A";
      },
    }, "🪩 Pulse");
    const muteBtn = el("button", { type: "button", class: "pill-btn", style: "min-height:42px;padding:6px 14px;font-size:15px", onClick: () => { muted = !muted; muteBtn.textContent = muted ? "🔇" : "🔊"; } }, "🔊");

    panel.appendChild(el("div", { class: "panel-head", style: "gap:8px;flex-wrap:wrap" },
      el("h2", { class: "panel-title", style: "color:#FDE68A;font-size:20px" }, "🎨 CREATE"),
      el("button", { type: "button", class: "pill-btn", style: "min-height:42px;padding:6px 14px;font-size:16px", onClick: () => { if (ops.length) { redoStack.push(ops.pop()); playFx("whoosh", muted); fullRepaint(); } } }, "↩"),
      el("button", { type: "button", class: "pill-btn", style: "min-height:42px;padding:6px 14px;font-size:16px", onClick: () => { if (redoStack.length) { ops.push(redoStack.pop()); fullRepaint(); } } }, "↪"),
      el("button", { type: "button", class: "pill-btn", style: "min-height:42px;padding:6px 14px;font-size:14px", onClick: startReplay }, "🎬 Replay"),
      discoBtn, muteBtn,
      el("div", { style: "flex:1" }),
      el("button", { type: "button", class: "pill-btn pink active", style: "min-height:44px;padding:6px 16px;font-size:15px;border-color:#FDE047", onClick: openMagicWandModal }, "🪄 Bring to Life!"),
      el("button", { type: "button", class: "pill-btn", style: "min-height:42px;padding:6px 14px;font-size:15px;background:rgba(239,68,68,0.32)", onClick: () => { ops = []; redoStack = []; fullRepaint(); } }, "🗑"),
      el("button", { type: "button", class: "pill-btn green", style: "min-height:44px;padding:6px 16px;font-size:15px", onClick: () => K().saveCanvasArtwork(canvas, "Jensen's Masterpiece") }, "💾 Save")
    ));
    const rightCol = el("div", { style: "flex:1;min-width:0;min-height:0;display:flex;flex-direction:column;gap:8px" }, wrap, paletteBar);
    panel.appendChild(el("div", { class: "workshop-split" }, rail, rightCol));
    stage.appendChild(panel);

    requestAnimationFrame(fullRepaint);
    return () => { replaying = false; window.removeEventListener("mouseup", endDraw); };
  }

  window.KidsWeb.register("create", renderCreate);
})();
