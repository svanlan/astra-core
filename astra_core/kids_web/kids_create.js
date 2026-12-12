/* ASTRA-KIDS Web — SUPERCHARGED Create Art Studio (9.7" iPad)
 * 10 Magic Brushes (Paint, Glow, Rainbow, Lightning, Flame, Glitter, Firework Splat, Magic Fill Bucket, Stickers, Eraser),
 * Kaleidoscope Mirror Symmetry (1x/2x/4x/8x), 10 Coloring Book Pages, 6 Scene Backdrops,
 * Multi-Step Undo/Redo, "Watch Me Draw!" Time-Lapse Replay, Disco Pulse, Tool Sound FX, & Gemini Magic Wand!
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
    ctx.save();
    ctx.translate(x, y);
    if (kind === "eyes") {
      // Giant goofy googly eyes!
      for (const sx of [-r * 0.56, r * 0.56]) {
        ctx.fillStyle = "#FFFFFF"; ctx.strokeStyle = "#0F172A"; ctx.lineWidth = 3;
        ctx.beginPath(); ctx.arc(sx, 0, r * 0.54, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
        ctx.fillStyle = "#090D16";
        ctx.beginPath(); ctx.arc(sx + r * 0.14, r * 0.06, r * 0.24, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = "#FFFFFF";
        ctx.beginPath(); ctx.arc(sx + r * 0.20, -r * 0.04, r * 0.09, 0, Math.PI * 2); ctx.fill();
      }
    } else if (kind === "star") {
      ctx.fillStyle = col; ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 2.5;
      ctx.beginPath();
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
      ctx.fillStyle = "#0F172A"; ctx.beginPath(); ctx.arc(-r * 0.52, r * 0.28, r * 0.26, 0, Math.PI * 2); ctx.arc(r * 0.54, r * 0.28, r * 0.26, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = "#E2E8F0"; ctx.beginPath(); ctx.arc(-r * 0.52, r * 0.28, r * 0.11, 0, Math.PI * 2); ctx.arc(r * 0.54, r * 0.28, r * 0.11, 0, Math.PI * 2); ctx.fill();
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
      ctx.strokeStyle = "#FEF08A"; ctx.lineWidth = 4; ctx.beginPath(); ctx.ellipse(0, 0, r * 1.15, r * 0.34, -0.26, 0, Math.PI * 2); ctx.stroke();
    } else if (kind === "dino") {
      ctx.fillStyle = col; ctx.strokeStyle = "#DCFCE7"; ctx.lineWidth = 2.2;
      ctx.beginPath(); ctx.ellipse(-r * 0.1, r * 0.22, r * 0.55, r * 0.36, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.beginPath(); ctx.arc(r * 0.48, -r * 0.38, r * 0.32, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.fillStyle = "#FFF"; ctx.beginPath(); ctx.arc(r * 0.58, -r * 0.46, r * 0.09, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = "#0F172A"; ctx.beginPath(); ctx.arc(r * 0.60, -r * 0.46, r * 0.04, 0, Math.PI * 2); ctx.fill();
    } else if (kind === "robot") {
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
    ctx.lineWidth = 4.5;
    ctx.lineCap = "round"; ctx.lineJoin = "round";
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
      ctx.strokeRect(-56, 4, 112, 68);
      ctx.strokeRect(-162, -16, 54, 106); ctx.strokeRect(108, -16, 54, 106);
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
      ctx.strokeRect(-130, -32, 260, 168);
      ctx.strokeRect(-208, -96, 78, 232); ctx.strokeRect(130, -96, 78, 232);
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

  function floodFill(ctx, w, h, sx, sy, fillHex) {
    const x0 = Math.floor(sx), y0 = Math.floor(sy);
    if (x0 < 0 || y0 < 0 || x0 >= w || y0 >= h) return;
    const img = ctx.getImageData(0, 0, w, h);
    const d = img.data;
    const idx0 = (y0 * w + x0) * 4;
    const tr = d[idx0], tg = d[idx0 + 1], tb = d[idx0 + 2], ta = d[idx0 + 3];
    const [fr, fg, fb, fa] = hexToRgba(fillHex);
    if (Math.abs(tr - fr) < 12 && Math.abs(tg - fg) < 12 && Math.abs(tb - fb) < 12 && Math.abs(ta - fa) < 12) return;
    const tol = 46;
    const match = (i) => Math.abs(d[i] - tr) <= tol && Math.abs(d[i + 1] - tg) <= tol && Math.abs(d[i + 2] - tb) <= tol && Math.abs(d[i + 3] - ta) <= tol;
    const stack = [[x0, y0]];
    const seen = new Uint8Array(w * h);
    let safety = 0;
    while (stack.length && safety++ < w * h) {
      const [x, y] = stack.pop();
      let lx = x;
      while (lx >= 0 && !seen[y * w + lx] && match((y * w + lx) * 4)) lx--;
      lx++;
      let spanUp = false, spanDown = false;
      while (lx < w && !seen[y * w + lx] && match((y * w + lx) * 4)) {
        const p = y * w + lx, pi = p * 4;
        seen[p] = 1; d[pi] = fr; d[pi + 1] = fg; d[pi + 2] = fb; d[pi + 3] = fa;
        if (y > 0) {
          const up = !seen[(y - 1) * w + lx] && match(((y - 1) * w + lx) * 4);
          if (!spanUp && up) { stack.push([lx, y - 1]); spanUp = true; } else if (spanUp && !up) spanUp = false;
        }
        if (y < h - 1) {
          const dn = !seen[(y + 1) * w + lx] && match(((y + 1) * w + lx) * 4);
          if (!spanDown && dn) { stack.push([lx, y + 1]); spanDown = true; } else if (spanDown && !dn) spanDown = false;
        }
        lx++;
      }
    }
    ctx.putImageData(img, 0, 0);
  }

  function renderCreate(stage) {
    const el = K().el;
    const COLORS = ["#EF4444","#F97316","#FACC15","#22C55E","#06B6D4","#3B82F6","#A855F7","#EC4899","#FFFFFF","#94A3B8","#78350F","#111827"];
    let tool = "glow", color = "#38BDF8", size = 14, paper = "night", coloring = "none", sticker = "eyes";
    let symmetry = 1, discoPulse = false, muted = false, replaying = false, replayLimit = -1;
    let ops = [], redoStack = [], curOp = null, hue = 0, pulseTick = 0, rafId = 0;

    const bgImgs = {};
    ["space", "garage", "launchpad"].forEach((k) => {
      const im = new Image();
      im.src = `/kids/kids_${k}_bg.jpg`;
      bgImgs[k] = im;
    });

    const panel = el("div", { class: "kids-panel" });
    const wrap = el("div", { class: "canvas-stage" });
    const canvas = el("canvas");
    wrap.appendChild(canvas);

    function mirroredPoints(p, w, h, sym) {
      const cx = w / 2, cy = h / 2, dx = p.x - cx, dy = p.y - cy;
      if (sym === 1) return [p];
      if (sym === 2) return [p, { x: cx - dx, y: p.y }];
      if (sym === 4) return [p, { x: cx - dx, y: p.y }, { x: p.x, y: cy - dy }, { x: cx - dx, y: cy - dy }];
      const out = [];
      for (let i = 0; i < 8; i++) {
        const a = i * (Math.PI / 4);
        const rx = dx * Math.cos(a) - dy * Math.sin(a), ry = dx * Math.sin(a) + dy * Math.cos(a);
        out.push({ x: cx + rx, y: cy + ry });
      }
      return out;
    }

    function drawOneOp(ctx, op, w, h, pulse) {
      const sym = op.sym || 1;
      if (op.kind === "fill") {
        floodFill(ctx, w, h, op.x, op.y, op.col);
        return;
      }
      if (op.kind === "sticker") {
        for (const p of mirroredPoints({ x: op.x, y: op.y }, w, h, sym)) {
          drawStickerVector(ctx, op.sticker, p.x, p.y, op.sz * 2.1, op.col);
        }
        return;
      }
      if (op.kind === "firework") {
        for (const c of mirroredPoints({ x: op.x, y: op.y }, w, h, sym)) {
          ctx.save();
          ctx.shadowColor = op.col; ctx.shadowBlur = discoPulse ? 24 * pulse : 16;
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
        ctx.save();
        for (const g of op.gems) {
          for (const p of mirroredPoints(g, w, h, sym)) {
            ctx.fillStyle = g.col;
            const rr = g.r * (discoPulse ? (0.75 + 0.45 * Math.abs(Math.sin(pulseTick * 0.25 + g.ph))) : 1);
            ctx.beginPath(); ctx.moveTo(p.x, p.y - rr); ctx.lineTo(p.x + rr * 0.35, p.y - rr * 0.35); ctx.lineTo(p.x + rr, p.y); ctx.lineTo(p.x + rr * 0.35, p.y + rr * 0.35); ctx.lineTo(p.x, p.y + rr); ctx.lineTo(p.x - rr * 0.35, p.y + rr * 0.35); ctx.lineTo(p.x - rr, p.y); ctx.lineTo(p.x - rr * 0.35, p.y - rr * 0.35); ctx.closePath(); ctx.fill();
          }
        }
        ctx.restore();
        return;
      }
      if (!op.pts || !op.pts.length) return;
      const branches = Array.from({ length: sym }, () => []);
      for (const p of op.pts) {
        const mp = mirroredPoints(p, w, h, sym);
        mp.forEach((pt, bi) => branches[bi].push(pt));
      }
      for (const pts of branches) {
        ctx.save();
        ctx.lineCap = "round"; ctx.lineJoin = "round";
        if (op.kind === "lightning") {
          ctx.shadowColor = "#38BDF8"; ctx.shadowBlur = discoPulse ? 26 * pulse : 18;
          ctx.strokeStyle = "#38BDF8"; ctx.lineWidth = op.sz * 0.9;
          ctx.beginPath();
          pts.forEach((p, idx) => { const j = idx % 2 === 0 ? 6 : -6; idx ? ctx.lineTo(p.x + j, p.y - j) : ctx.moveTo(p.x, p.y); });
          ctx.stroke();
          ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = Math.max(2, op.sz * 0.32); ctx.stroke();
        } else if (op.kind === "flame") {
          ctx.shadowColor = "#F97316"; ctx.shadowBlur = discoPulse ? 28 * pulse : 20;
          ctx.strokeStyle = "#EF4444"; ctx.lineWidth = op.sz * 1.45;
          ctx.beginPath(); pts.forEach((p, i) => i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y)); ctx.stroke();
          ctx.strokeStyle = "#F97316"; ctx.lineWidth = op.sz * 0.95; ctx.stroke();
          ctx.strokeStyle = "#FEF08A"; ctx.lineWidth = op.sz * 0.45; ctx.stroke();
        } else {
          if (op.kind === "glow" || op.kind === "rainbow") {
            ctx.shadowColor = op.col; ctx.shadowBlur = discoPulse ? 26 * pulse : 18;
          }
          ctx.strokeStyle = op.kind === "eraser" ? (paper === "white" ? "#F8FAFC" : "#0F172A") : op.col;
          ctx.lineWidth = op.kind === "eraser" ? op.sz * 1.9 : op.sz;
          ctx.beginPath();
          pts.forEach((p, i) => i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y));
          ctx.stroke();
        }
        ctx.restore();
      }
    }

    function repaint() {
      const w = canvas.clientWidth || 720, h = canvas.clientHeight || 460;
      if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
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

      // Draw coloring outlines BEFORE fills so Magic Paint Bucket fills cleanly inside lines!
      drawColoringOutline(ctx, coloring, w, h, darkPaper);

      const pulse = 0.8 + 0.4 * Math.sin(pulseTick * 0.16);
      const limit = replayLimit >= 0 ? Math.min(replayLimit, ops.length) : ops.length;
      for (let i = 0; i < limit; i++) drawOneOp(ctx, ops[i], w, h, pulse);

      // Re-draw crisp coloring outline on top so lines stay razor clean!
      drawColoringOutline(ctx, coloring, w, h, darkPaper);

      // Subtle mirror guide lines when symmetry > 1
      if (symmetry > 1 && !replaying) {
        ctx.save(); ctx.strokeStyle = "rgba(56,189,248,0.22)"; ctx.setLineDash([6, 6]); ctx.lineWidth = 1.5;
        ctx.beginPath(); ctx.moveTo(w / 2, 0); ctx.lineTo(w / 2, h); ctx.stroke();
        if (symmetry >= 4) { ctx.beginPath(); ctx.moveTo(0, h / 2); ctx.lineTo(w, h / 2); ctx.stroke(); }
        ctx.restore();
      }
    }

    const pt = (e) => { const r = canvas.getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top }; };

    canvas.addEventListener("pointerdown", (e) => {
      if (replaying) return;
      canvas.setPointerCapture(e.pointerId);
      const p = pt(e);
      redoStack = [];
      if (tool === "fill") {
        ops.push({ kind: "fill", x: p.x, y: p.y, col: color });
        playFx("splat", muted);
        repaint();
        return;
      }
      if (tool === "sticker") {
        ops.push({ kind: "sticker", sticker, x: p.x, y: p.y, col: color, sz: size, sym: symmetry });
        playFx("pop", muted);
        repaint();
        return;
      }
      if (tool === "firework") {
        const rays = [];
        const fcols = [color, "#FEF08A", "#38BDF8", "#EC4899", "#4ADE80"];
        for (let i = 0; i < 16; i++) {
          const a = (i / 16) * Math.PI * 2 + Math.random() * 0.2;
          const len = size * (1.8 + Math.random() * 2.4);
          rays.push({ dx: Math.cos(a) * len, dy: Math.sin(a) * len, w: 2 + Math.random() * 3, col: fcols[i % fcols.length] });
        }
        ops.push({ kind: "firework", x: p.x, y: p.y, col: color, rays, sym: symmetry });
        playFx("boom", muted);
        repaint();
        return;
      }
      if (tool === "glitter") {
        curOp = { kind: "glitter", gems: [], sym: symmetry };
        ops.push(curOp);
        playFx("sparkle", muted);
      } else {
        const col = tool === "rainbow" ? `hsl(${(hue = (hue + 22) % 360)},95%,60%)` : color;
        curOp = { kind: tool, col, sz: size, pts: [p], sym: symmetry };
        ops.push(curOp);
        if (tool === "lightning") playFx("zap", muted);
      }
      repaint();
    });

    canvas.addEventListener("pointermove", (e) => {
      if (!curOp || replaying) return;
      const p = pt(e);
      if (curOp.kind === "glitter") {
        const cols = [color, "#FEF08A", "#FFFFFF", "#38BDF8", "#F472B6"];
        for (let i = 0; i < 4; i++) {
          curOp.gems.push({ x: p.x + (Math.random() - 0.5) * size * 2.8, y: p.y + (Math.random() - 0.5) * size * 2.8, r: 4 + Math.random() * 7, col: cols[Math.floor(Math.random() * cols.length)], ph: Math.random() * 6 });
        }
      } else if (curOp.kind === "rainbow") {
        curOp.pts.push(p);
        curOp = { kind: "rainbow", col: `hsl(${(hue = (hue + 10) % 360)},95%,60%)`, sz: size, pts: [p], sym: symmetry };
        ops.push(curOp);
      } else {
        curOp.pts.push(p);
      }
      repaint();
    });
    const endDraw = () => { curOp = null; };
    canvas.addEventListener("pointerup", endDraw);
    canvas.addEventListener("pointercancel", endDraw);

    // Watch Me Draw! Time-lapse replay
    function startReplay() {
      if (!ops.length || replaying) return;
      replaying = true; replayLimit = 0;
      K().speak("Watch me draw!");
      const step = () => {
        if (!replaying) return;
        replayLimit++;
        repaint();
        if (replayLimit < ops.length) setTimeout(step, Math.max(45, Math.min(220, 2600 / ops.length)));
        else { replaying = false; replayLimit = -1; repaint(); }
      };
      step();
    }

    // Magic Wand ("Bring My Drawing to Life!" via Gemini / Nano Banana)
    function openMagicWandModal() {
      const styles = [
        { k: "pixar",     i: "🎬", t: "3D Movie Magic",   s: "Pixar-style 3D animated world!" },
        { k: "comic",     i: "💥", t: "Comic Book Hero",  s: "Vibrant superhero comic art!" },
        { k: "lego",      i: "🧱", t: "Brick World",      s: "Shiny LEGO-style toy diorama!" },
        { k: "storybook", i: "📖", t: "Painted Storybook", s: "Magical cozy picture book!" },
      ];
      let chosen = "pixar";
      const modalBody = el("div", { style: "display:flex;flex-direction:column;gap:12px" });
      const drawChoice = () => {
        modalBody.textContent = "";
        modalBody.appendChild(el("h2", { style: "margin:0;color:#FDE047" }, "🪄 Bring My Drawing to Life!"));
        modalBody.appendChild(el("p", { style: "margin:0;color:#CBD5F5;font-size:14px" }, "Pick a magic style and ASTRA will transform your drawing into real artwork (saves both to My Stuff & NEXUS!):"));
        modalBody.appendChild(el("div", { style: "display:grid;grid-template-columns:1fr 1fr;gap:8px" }, ...styles.map((st) =>
          el("button", {
            type: "button",
            style: `padding:12px;border-radius:16px;text-align:left;background:${chosen === st.k ? "rgba(139,92,246,0.45)" : "rgba(255,255,255,0.08)"};border:2px solid ${chosen === st.k ? "#FDE047" : "rgba(255,255,255,0.2)"}`,
            onClick: () => { chosen = st.k; drawChoice(); },
          }, el("div", { style: "font-size:26px" }, st.i), el("div", { style: "font-weight:900;font-size:15px" }, st.t), el("div", { style: "font-size:11px;color:#CBD5F5" }, st.s))
        )));
        modalBody.appendChild(el("div", { style: "display:flex;gap:10px;justify-content:flex-end" },
          el("button", { type: "button", class: "pill-btn", onClick: () => document.getElementById("kids-modal-backdrop").classList.add("hidden") }, "Cancel"),
          el("button", {
            type: "button",
            class: "pill-btn pink active",
            style: "height:44px;padding:0 22px;font-size:16px",
            onClick: async () => {
              modalBody.textContent = "";
              modalBody.appendChild(el("div", { style: "text-align:center;padding:28px 10px" },
                el("div", { style: "font-size:64px" }, "🪄✨"),
                el("h2", { style: "color:#FDE047" }, "ASTRA is bringing your drawing to life…"),
                el("p", { style: "color:#93C5FD" }, "Mixing stardust & 3D magic — hang tight!")
              ));
              K().speak("Mixing magic stardust! Bringing your drawing to life!");
              try {
                const dataUrl = canvas.toDataURL("image/png");
                const res = await K().api("/kids-api/artwork/magic", { method: "POST", body: { title: "Jensen's Creation", style: chosen, png_base64: dataUrl } });
                if (res.state) K().state.data = res.state;
                modalBody.textContent = "";
                modalBody.appendChild(el("h2", { style: "margin:0;color:#4ADE80;text-align:center" }, "✨ WHOA! IT CAME TO LIFE! ✨"));
                modalBody.appendChild(el("div", { style: "display:grid;grid-template-columns:1fr 1fr;gap:10px" },
                  el("div", { style: "text-align:center" },
                    el("div", { style: "font-size:12px;color:#93C5FD;font-weight:800;margin-bottom:4px" }, "YOUR DRAWING"),
                    el("img", { src: res.original?.image_url || dataUrl, style: "width:100%;height:220px;object-fit:contain;border-radius:14px;background:#090D18" })
                  ),
                  el("div", { style: "text-align:center" },
                    el("div", { style: "font-size:12px;color:#FDE047;font-weight:800;margin-bottom:4px" }, "✨ MAGIC VERSION"),
                    el("img", { src: res.magic?.image_url || "", style: "width:100%;height:220px;object-fit:contain;border-radius:14px;background:#090D18;border:2px solid #FDE047" })
                  )
                ));
                modalBody.appendChild(el("div", { style: "display:flex;justify-content:center;gap:10px" },
                  el("button", { type: "button", class: "pill-btn green", onClick: () => document.getElementById("kids-modal-backdrop").classList.add("hidden") }, "Awesome! Saved to My Stuff ✓")
                ));
                K().speak("Whoa! Look at your drawing come to life! I saved both to My Stuff!");
              } catch (ex) {
                modalBody.textContent = "";
                modalBody.appendChild(el("h2", { style: "margin:0;color:#FCA5A5" }, "Magic Wand Needs Setup"));
                modalBody.appendChild(el("p", { style: "color:#CBD5F5" }, ex.message || "Could not transform drawing right now."));
                modalBody.appendChild(el("button", { type: "button", class: "pill-btn active", onClick: () => document.getElementById("kids-modal-backdrop").classList.add("hidden") }, "OK"));
              }
            },
          }, "🪄 Make It Real!")
        ));
      };
      drawChoice();
      const bd = document.getElementById("kids-modal-backdrop");
      const box = document.getElementById("kids-modal");
      box.textContent = ""; box.appendChild(modalBody); bd.classList.remove("hidden");
    }

    // Left Supercharged Tool Rail
    const rail = el("div", { class: "workshop-controls", style: "width:236px" });
    function buildControls() {
      rail.textContent = "";
      rail.appendChild(el("div", { class: "ctrl-label" }, "MAGIC BRUSHES & FX"));
      rail.appendChild(el("div", { class: "ctrl-row" }, ...[
        { k: "paint", l: "🖌 Paint" }, { k: "glow", l: "✨ Glow" }, { k: "rainbow", l: "🌈 Rain" },
        { k: "lightning", l: "⚡ Bolt" }, { k: "flame", l: "🔥 Fire" }, { k: "glitter", l: "💎 Glit" },
        { k: "firework", l: "🎆 Boom" }, { k: "fill", l: "🪣 Fill" }, { k: "sticker", l: "⭐ Stick" }, { k: "eraser", l: "🧽 Erase" },
      ].map((t) => el("button", { type: "button", class: `mini-pill pink${tool === t.k ? " active" : ""}`, style: "min-width:68px", onClick: () => { tool = t.k; buildControls(); } }, t.l))));

      if (tool === "sticker") {
        rail.appendChild(el("div", { class: "ctrl-label" }, "STICKER PACK"));
        rail.appendChild(el("div", { class: "ctrl-row" }, ...[
          { k: "eyes", l: "👀 Eyes" }, { k: "rocket", l: "🚀 Rkt" }, { k: "car", l: "🏎️ Car" }, { k: "dino", l: "🦖 Dino" },
          { k: "robot", l: "🤖 Bot" }, { k: "crown", l: "👑 King" }, { k: "star", l: "★ Star" }, { k: "bolt", l: "⚡ Zap" },
          { k: "flame", l: "🔥 Fire" }, { k: "planet", l: "🪐 Ring" },
        ].map((s) => el("button", { type: "button", class: `mini-pill${sticker === s.k ? " active" : ""}`, style: "min-width:68px", onClick: () => { sticker = s.k; buildControls(); } }, s.l))));
      }

      rail.appendChild(el("div", { class: "ctrl-label" }, "🪞 MIRROR MAGIC & SIZE"));
      rail.appendChild(el("div", { class: "ctrl-row" }, ...[1, 2, 4, 8].map((m) =>
        el("button", { type: "button", class: `mini-pill purple${symmetry === m ? " active" : ""}`, style: "min-width:48px", onClick: () => { symmetry = m; buildControls(); repaint(); } }, m === 1 ? "Off" : `${m}×`)
      )));
      rail.appendChild(el("div", { class: "ctrl-row" }, ...[6, 14, 24, 38].map((sz, i) =>
        el("button", { type: "button", class: `mini-pill${size === sz ? " active" : ""}`, style: "min-width:48px", onClick: () => { size = sz; buildControls(); } }, ["S","M","L","XL"][i])
      )));

      rail.appendChild(el("div", { class: "ctrl-label" }, "SCENES & BACKDROPS"));
      rail.appendChild(el("div", { class: "ctrl-row" }, ...[
        { k: "night", l: "🌙 Night" }, { k: "white", l: "📄 White" }, { k: "space", l: "🌌 Space" },
        { k: "garage", l: "🏎️ Garag" }, { k: "launchpad", l: "🚀 Pad" }, { k: "blueprint", l: "📐 Grid" },
      ].map((p) => el("button", { type: "button", class: `mini-pill purple${paper === p.k ? " active" : ""}`, style: "min-width:68px", onClick: () => { paper = p.k; buildControls(); repaint(); } }, p.l))));

      rail.appendChild(el("div", { class: "ctrl-label" }, "COLORING BOOK (10 PAGES)"));
      rail.appendChild(el("div", { class: "ctrl-row" }, ...[
        { k: "none", l: "Blank" }, { k: "lambo", l: "🏎️ Lambo" }, { k: "monster", l: "🛻 Truck" }, { k: "rocket", l: "🚀 Rkt" },
        { k: "dino", l: "🦖 Dino" }, { k: "robot", l: "🤖 Bot" }, { k: "shark", l: "🦈 Shark" }, { k: "dragon", l: "🐉 Drag" },
        { k: "castle", l: "🏰 Castl" }, { k: "space", l: "🪐 Space" }, { k: "track", l: "🏁 Track" },
      ].map((c) => el("button", { type: "button", class: `mini-pill amber${coloring === c.k ? " active" : ""}`, style: "min-width:68px", onClick: () => { coloring = c.k; buildControls(); repaint(); } }, c.l))));
    }
    buildControls();

    const paletteBar = el("div", { style: "display:flex;align-items:center;justify-content:center;gap:9px;padding-top:4px;flex-shrink:0" });
    function buildPaletteBar() {
      paletteBar.textContent = "";
      COLORS.forEach((c) => {
        const sel = color === c && tool !== "eraser";
        paletteBar.appendChild(el("button", {
          type: "button",
          class: `swatch-dot${sel ? " active" : ""}`,
          style: `background:${c};width:${sel ? 38 : 32}px;height:${sel ? 38 : 32}px;border-radius:50%`,
          onClick: () => { color = c; if (tool === "eraser") tool = "paint"; buildControls(); buildPaletteBar(); },
        }));
      });
    }
    buildPaletteBar();

    const discoBtn = el("button", { type: "button", class: "pill-btn", style: "height:34px;font-size:12px", onClick: () => { discoPulse = !discoPulse; discoBtn.classList.toggle("active", discoPulse); } }, "🪩 Pulse");
    const muteBtn = el("button", { type: "button", class: "pill-btn", style: "height:34px;font-size:12px", onClick: () => { muted = !muted; muteBtn.textContent = muted ? "🔇" : "🔊"; } }, "🔊");

    panel.appendChild(el("div", { class: "panel-head", style: "gap:6px" },
      el("h2", { class: "panel-title", style: "color:#FDE68A;font-size:19px" }, "🎨 CREATE"),
      el("button", { type: "button", class: "pill-btn", style: "height:34px;font-size:12px", onClick: () => { if (ops.length) { redoStack.push(ops.pop()); playFx("whoosh", muted); repaint(); } } }, "↩"),
      el("button", { type: "button", class: "pill-btn", style: "height:34px;font-size:12px", onClick: () => { if (redoStack.length) { ops.push(redoStack.pop()); repaint(); } } }, "↪"),
      el("button", { type: "button", class: "pill-btn", style: "height:34px;font-size:12px", onClick: startReplay }, "🎬 Replay"),
      discoBtn,
      muteBtn,
      el("div", { style: "flex:1" }),
      el("button", { type: "button", class: "pill-btn pink active", style: "height:36px;font-size:13px;border-color:#FDE047", onClick: openMagicWandModal }, "🪄 Bring to Life!"),
      el("button", { type: "button", class: "pill-btn", style: "height:34px;font-size:12px;background:rgba(239,68,68,0.32)", onClick: () => { ops = []; redoStack = []; repaint(); } }, "🗑"),
      el("button", { type: "button", class: "pill-btn green", style: "height:36px;font-size:13px", onClick: () => K().saveCanvasArtwork(canvas, "Jensen's Masterpiece") }, "💾 Save")
    ));
    const rightCol = el("div", { style: "flex:1;min-width:0;min-height:0;display:flex;flex-direction:column;gap:8px" }, wrap, paletteBar);
    panel.appendChild(el("div", { class: "workshop-split" }, rail, rightCol));
    stage.appendChild(panel);

    const pulseLoop = () => {
      if (discoPulse) { pulseTick++; repaint(); }
      rafId = requestAnimationFrame(pulseLoop);
    };
    requestAnimationFrame(repaint);
    rafId = requestAnimationFrame(pulseLoop);
    return () => { replaying = false; cancelAnimationFrame(rafId); };
  }

  window.KidsWeb.register("create", renderCreate);
})();
