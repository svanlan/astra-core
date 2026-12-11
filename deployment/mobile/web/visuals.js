/* ASTRA 2100 — High-DPI Additive-Blended Holographic Canvas & Vector Engine */

export function svgEl(tag, attrs = {}, children = []) {
  const n = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v !== null && v !== undefined) n.setAttribute(k, String(v));
  }
  for (const c of children) if (c) n.appendChild(c);
  return n;
}

export function bulbSvg(lit, size = 38) {
  const kids = [
    svgEl("path", {
      d: "M12 2.8a6.2 6.2 0 0 0-3.6 11.2c.6.45.95 1.12.95 1.85V17h5.3v-1.15c0-.73.35-1.4.95-1.85A6.2 6.2 0 0 0 12 2.8z",
      fill: lit ? "currentColor" : "none",
      "fill-opacity": lit ? "0.22" : "0",
      stroke: "currentColor",
      "stroke-width": "1.35",
    }),
    svgEl("path", {
      d: "M10.1 13.8V10.6l1.1 1.1 1.6-1.6 1.1 1.1v2.6M9.5 18.8h5M9.9 20.6h4.2",
      stroke: "currentColor",
      "stroke-width": "1.2",
      "stroke-linecap": "round",
      "stroke-linejoin": "round",
    }),
  ];
  if (lit) {
    kids.push(
      svgEl("ellipse", { cx: 12, cy: 10.5, rx: 10.2, ry: 7.4, fill: "none", stroke: "currentColor", "stroke-opacity": "0.35", "stroke-width": "0.8", transform: "rotate(-22 12 10.5)" }),
      svgEl("ellipse", { cx: 12, cy: 10.5, rx: 10.8, ry: 6.2, fill: "none", stroke: "currentColor", "stroke-opacity": "0.25", "stroke-width": "0.7", transform: "rotate(28 12 10.5)" })
    );
  }
  return svgEl("svg", { viewBox: "0 0 24 24", width: size, height: size, fill: "none", "aria-hidden": "true" }, kids);
}

export function dockIcon(kind) {
  const common = { viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", "stroke-width": "1.6", "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": "true" };
  if (kind === "home") return svgEl("svg", common, [svgEl("path", { d: "M3 10.5L12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z" })]);
  if (kind === "env") return svgEl("svg", common, [svgEl("path", { d: "M12 3a6 6 0 0 0-3.5 10.9c.5.4.9 1 .9 1.7V17h5.2v-1.4c0-.7.4-1.3.9-1.7A6 6 0 0 0 12 3zM9.5 20h5" })]);
  if (kind === "astra") return svgEl("svg", common, [
    svgEl("circle", { cx: 12, cy: 12, r: 8.5, "stroke-opacity": "0.45" }),
    svgEl("circle", { cx: 12, cy: 12, r: 5, "stroke-dasharray": "9 5" }),
    svgEl("circle", { cx: 12, cy: 12, r: 2.2, fill: "currentColor", stroke: "none" }),
  ]);
  if (kind === "media") return svgEl("svg", common, [
    svgEl("circle", { cx: 12, cy: 12, r: 9 }),
    svgEl("polygon", { points: "10,8.5 16,12 10,15.5", fill: "currentColor", stroke: "none" }),
  ]);
  if (kind === "apps") return svgEl("svg", common, [
    svgEl("rect", { x: 3.5, y: 3.5, width: 6.5, height: 6.5, rx: 1.4 }),
    svgEl("rect", { x: 14, y: 3.5, width: 6.5, height: 6.5, rx: 1.4 }),
    svgEl("rect", { x: 3.5, y: 14, width: 6.5, height: 6.5, rx: 1.4 }),
    svgEl("rect", { x: 14, y: 14, width: 6.5, height: 6.5, rx: 1.4 }),
  ]);
  return svgEl("svg", common, [svgEl("circle", { cx: 12, cy: 12, r: 8 })]);
}

export function createIsometricHouseSvg(rooms) {
  const r0 = rooms[0] || { name: "Living Room", on: 2, count: 3, lights: [{ state: "on", brightness_percent: 73 }] };
  const r1 = rooms[1] || { name: "Kitchen", on: 2, count: 2, lights: [{ state: "on", brightness_percent: 73 }] };
  const r2 = rooms[2] || { name: "Bedroom", on: 1, count: 2, lights: [{ state: "on", brightness_percent: 38 }] };
  const pct = r => r.on > 0
    ? Math.round(r.lights.filter(l => l.state === "on").reduce((s, l) => s + (l.brightness_percent ?? 100), 0) / Math.max(1, r.on))
    : 0;
  const p0 = pct(r0), p1 = pct(r1), p2 = pct(r2);

  return svgEl("svg", { viewBox: "0 0 360 218", class: "blueprint-svg", "aria-hidden": "true" }, [
    // Subtle isometric grid lines
    svgEl("polygon", { points: "180,50 338,124 180,206 22,124", fill: "rgba(126,228,250,0.05)", stroke: "var(--holo-cyan)", "stroke-width": "1.5" }),
    // Extruded translucent outer walls
    svgEl("polygon", { points: "22,124 180,206 180,180 22,98", fill: "rgba(126,228,250,0.07)", stroke: "var(--holo-cyan)", "stroke-opacity": "0.65", "stroke-width": "1.2" }),
    svgEl("polygon", { points: "338,124 180,206 180,180 338,98", fill: "rgba(126,228,250,0.05)", stroke: "var(--holo-cyan)", "stroke-opacity": "0.65", "stroke-width": "1.2" }),
    // Inner architectural walls
    svgEl("polyline", { points: "180,50 180,180", fill: "none", stroke: "var(--holo-cyan)", "stroke-opacity": "0.55", "stroke-width": "1.2" }),
    svgEl("polyline", { points: "98,88 260,164", fill: "none", stroke: "var(--holo-cyan)", "stroke-opacity": "0.55", "stroke-width": "1.2" }),
    svgEl("polyline", { points: "104,136 180,98 254,132", fill: "none", stroke: "var(--holo-cyan)", "stroke-opacity": "0.4", "stroke-width": "1" }),
    // Warm golden floor light energy paths
    svgEl("path", { d: "M110,132 Q155,148 180,126 T245,134", fill: "none", stroke: "var(--holo-gold)", "stroke-opacity": "0.75", "stroke-width": "1.6", "stroke-dasharray": "5 4" }),

    // Room 0 leader + floating bulb
    svgEl("line", { x1: 112, y1: 134, x2: 112, y2: 64, stroke: p0 > 0 ? "var(--holo-gold)" : "var(--holo-cyan)", "stroke-width": "1.1", "stroke-dasharray": "3 3" }),
    svgEl("circle", { cx: 112, cy: 52, r: 12, fill: p0 > 0 ? "rgba(245,195,107,0.28)" : "rgba(126,228,250,0.1)", stroke: p0 > 0 ? "var(--holo-gold)" : "var(--holo-cyan)", "stroke-width": "1.4" }),
    svgEl("text", { x: 18, y: 48, fill: "var(--ink)", "font-size": "12", "font-weight": "600" }, [document.createTextNode(r0.name.slice(0, 12))]),
    svgEl("text", { x: 18, y: 66, fill: p0 > 0 ? "var(--holo-gold)" : "var(--ink-muted)", "font-size": "16", "font-weight": "700" }, [document.createTextNode(p0 > 0 ? `${p0}%` : "OFF")]),

    // Room 1 leader + floating bulb
    svgEl("line", { x1: 196, y1: 98, x2: 196, y2: 34, stroke: p1 > 0 ? "var(--holo-gold)" : "var(--holo-cyan)", "stroke-width": "1.1", "stroke-dasharray": "3 3" }),
    svgEl("circle", { cx: 196, cy: 22, r: 12, fill: p1 > 0 ? "rgba(245,195,107,0.28)" : "rgba(126,228,250,0.1)", stroke: p1 > 0 ? "var(--holo-gold)" : "var(--holo-cyan)", "stroke-width": "1.4" }),
    svgEl("text", { x: 214, y: 20, fill: "var(--ink)", "font-size": "12", "font-weight": "600" }, [document.createTextNode(r1.name.slice(0, 12))]),
    svgEl("text", { x: 214, y: 38, fill: p1 > 0 ? "var(--holo-gold)" : "var(--ink-muted)", "font-size": "16", "font-weight": "700" }, [document.createTextNode(p1 > 0 ? `${p1}%` : "OFF")]),

    // Room 2 leader + floating bulb
    svgEl("line", { x1: 266, y1: 132, x2: 266, y2: 72, stroke: p2 > 0 ? "var(--holo-gold)" : "var(--holo-cyan)", "stroke-width": "1.1", "stroke-dasharray": "3 3" }),
    svgEl("circle", { cx: 266, cy: 60, r: 12, fill: p2 > 0 ? "rgba(245,195,107,0.28)" : "rgba(126,228,250,0.1)", stroke: p2 > 0 ? "var(--holo-gold)" : "var(--holo-cyan)", "stroke-width": "1.4" }),
    svgEl("text", { x: 284, y: 56, fill: "var(--ink)", "font-size": "12", "font-weight": "600" }, [document.createTextNode(r2.name.slice(0, 12))]),
    svgEl("text", { x: 284, y: 74, fill: p2 > 0 ? "var(--holo-gold)" : "var(--ink-muted)", "font-size": "16", "font-weight": "700" }, [document.createTextNode(p2 > 0 ? `${p2}%` : "OFF")]),
  ]);
}

function getColors() {
  const cs = getComputedStyle(document.body);
  return {
    cyan: cs.getPropertyValue("--holo-cyan").trim() || "#7EE4FA",
    gold: cs.getPropertyValue("--holo-gold").trim() || "#F5C36B",
    violet: cs.getPropertyValue("--holo-violet").trim() || "#A990FA",
    crimson: cs.getPropertyValue("--holo-crimson").trim() || "#FF4B5E",
  };
}

export function drawNeuralCore(canvas, t) {
  const ctx = canvas.getContext("2d");
  const w = canvas.width, h = canvas.height;
  const cx = w / 2, cy = h / 2;
  const { cyan, violet } = getColors();
  ctx.clearRect(0, 0, w, h);
  ctx.save();
  ctx.globalCompositeOperation = "lighter";

  // Acoustic harmonic waveforms flanking the core
  for (let i = -38; i <= 38; i++) {
    const d = Math.abs(i);
    if (d < 13) continue;
    const x = cx + i * 7.8;
    const env = Math.max(0, 1 - (d - 13) / 26);
    const amp = (8 + 44 * env) * (0.4 + 0.6 * Math.abs(Math.sin(t * 2.2 + i * 0.42)));
    ctx.strokeStyle = cyan;
    ctx.globalAlpha = 0.16 + 0.52 * env;
    ctx.lineWidth = 2.2;
    ctx.beginPath();
    ctx.moveTo(x, cy - amp);
    ctx.lineTo(x, cy + amp);
    ctx.stroke();
  }

  // Deep volumetric core bloom
  const bloom = ctx.createRadialGradient(cx, cy, 6, cx, cy, 138);
  bloom.addColorStop(0, "rgba(255,255,255,0.95)");
  bloom.addColorStop(0.18, cyan);
  bloom.addColorStop(0.45, "rgba(169,144,250,0.45)");
  bloom.addColorStop(1, "rgba(0,0,0,0)");
  ctx.fillStyle = bloom;
  ctx.beginPath();
  ctx.arc(cx, cy, 138, 0, Math.PI * 2);
  ctx.fill();

  // 10 Interwoven 3D luminous orbital rings
  for (let i = 0; i < 10; i++) {
    ctx.save();
    ctx.translate(cx, cy);
    ctx.rotate((i * Math.PI) / 10 + t * (i % 2 === 0 ? 0.34 : -0.26));
    ctx.strokeStyle = i % 3 === 0 ? violet : cyan;
    ctx.globalAlpha = i < 4 ? 0.68 : 0.4;
    ctx.lineWidth = i < 3 ? 2.6 : 1.5;
    ctx.beginPath();
    ctx.ellipse(0, 0, 114 + (i % 3) * 16, 42 + (i % 4) * 20, 0, 0, Math.PI * 2);
    ctx.stroke();
    ctx.restore();
  }

  // Outer fine HUD telemetry leader lines
  ctx.strokeStyle = cyan;
  ctx.globalAlpha = 0.35;
  ctx.lineWidth = 1.4;
  ctx.beginPath();
  ctx.moveTo(cx + 95, cy - 80); ctx.lineTo(cx + 135, cy - 115); ctx.lineTo(cx + 190, cy - 115);
  ctx.moveTo(cx - 95, cy + 76); ctx.lineTo(cx - 135, cy + 110); ctx.lineTo(cx - 190, cy + 110);
  ctx.stroke();
  ctx.restore();
}

export function drawRelaySonar(canvas, t) {
  const ctx = canvas.getContext("2d");
  const w = canvas.width, h = canvas.height;
  const cx = w / 2, cy = h / 2;
  const { crimson } = getColors();
  ctx.clearRect(0, 0, w, h);
  ctx.save();
  ctx.globalCompositeOperation = "lighter";

  // Concentric radar rings
  for (let i = 0; i < 4; i++) {
    const phase = ((t * 0.45 + i * 0.25) % 1);
    const r = 24 + phase * 86;
    ctx.strokeStyle = crimson;
    ctx.globalAlpha = (1 - phase) * 0.72;
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.arc(cx, cy, r, 0, Math.PI * 2);
    ctx.stroke();
  }
  // Tilted holographic orbit
  ctx.save();
  ctx.translate(cx, cy);
  ctx.rotate(-0.22 + Math.sin(t * 0.8) * 0.08);
  ctx.strokeStyle = crimson;
  ctx.globalAlpha = 0.45;
  ctx.lineWidth = 1.8;
  ctx.beginPath();
  ctx.ellipse(0, 0, 96, 30, 0, 0, Math.PI * 2);
  ctx.stroke();
  ctx.restore();

  // Glowing crimson core
  const g = ctx.createRadialGradient(cx, cy, 4, cx, cy, 48);
  g.addColorStop(0, "#ffffff");
  g.addColorStop(0.28, "#ff6b7a");
  g.addColorStop(0.6, crimson);
  g.addColorStop(1, "rgba(0,0,0,0)");
  ctx.fillStyle = g;
  ctx.beginPath();
  ctx.arc(cx, cy, 48, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();
}

export function drawPhotonicReactor(canvas, t, avgPct) {
  const ctx = canvas.getContext("2d");
  const w = canvas.width, h = canvas.height;
  const cx = w / 2, cy = h / 2;
  const { cyan, gold } = getColors();
  ctx.clearRect(0, 0, w, h);
  ctx.save();
  ctx.globalCompositeOperation = "lighter";

  // 36 Radial photon ticks
  const lit = Math.round((avgPct / 100) * 36);
  for (let i = 0; i < 36; i++) {
    const a = (-Math.PI / 2) + (i * Math.PI * 2) / 36;
    const on = i < lit;
    ctx.strokeStyle = on ? (i % 3 === 0 ? cyan : gold) : "rgba(126,228,250,0.16)";
    ctx.globalAlpha = on ? 0.92 : 0.25;
    ctx.lineWidth = on ? 5.5 : 3;
    ctx.lineCap = "round";
    ctx.beginPath();
    ctx.moveTo(cx + Math.cos(a) * 114, cy + Math.sin(a) * 114);
    ctx.lineTo(cx + Math.cos(a) * 140, cy + Math.sin(a) * 140);
    ctx.stroke();
  }

  // Tilted 3D gyroscopic holographic glass rings
  for (let r = 0; r < 3; r++) {
    ctx.save();
    ctx.translate(cx, cy);
    ctx.rotate(r * 1.05 + t * (r % 2 === 0 ? 0.3 : -0.24));
    ctx.strokeStyle = r === 1 ? gold : cyan;
    ctx.globalAlpha = 0.55;
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.ellipse(0, 0, 178, 72 + r * 14, 0, 0, Math.PI * 2);
    ctx.stroke();
    ctx.restore();
  }
  ctx.restore();
}

export function drawAstrolabe(canvas, t, progress, satText) {
  const ctx = canvas.getContext("2d");
  const w = canvas.width, h = canvas.height;
  const cx = w / 2, cy = h / 2 - 6;
  const { cyan, gold, violet } = getColors();
  ctx.clearRect(0, 0, w, h);
  ctx.save();
  ctx.globalCompositeOperation = "lighter";

  ctx.save();
  ctx.translate(cx, cy);
  ctx.rotate(-0.22);

  // Calibrated outer degree ticks
  for (let i = 0; i < 72; i++) {
    const a = (i * Math.PI * 2) / 72;
    const major = i % 6 === 0;
    ctx.strokeStyle = cyan;
    ctx.globalAlpha = major ? 0.65 : 0.28;
    ctx.lineWidth = major ? 2.2 : 1.2;
    ctx.beginPath();
    ctx.moveTo(Math.cos(a) * 265, Math.sin(a) * 176);
    ctx.lineTo(Math.cos(a) * (major ? 284 : 275), Math.sin(a) * (major ? 189 : 183));
    ctx.stroke();
  }

  // Concentric holographic ellipses
  const rings = [[285, 190, cyan, 0.45, 2], [244, 162, violet, 0.55, 2.2], [206, 136, gold, 0.5, 2]];
  for (const [rx, ry, col, a, lw] of rings) {
    ctx.strokeStyle = col;
    ctx.globalAlpha = a;
    ctx.lineWidth = lw;
    ctx.beginPath();
    ctx.ellipse(0, 0, rx, ry, 0, 0, Math.PI * 2);
    ctx.stroke();
  }

  // Sweeping glowing cyan-to-gold plasma countdown arc
  const grad = ctx.createLinearGradient(-220, 0, 220, 0);
  grad.addColorStop(0, gold);
  grad.addColorStop(1, cyan);
  ctx.strokeStyle = grad;
  ctx.globalAlpha = 0.95;
  ctx.lineWidth = 7;
  ctx.lineCap = "round";
  ctx.beginPath();
  ctx.ellipse(0, 0, 174, 118, 0, -Math.PI / 2, -Math.PI / 2 + Math.max(0.08, progress) * Math.PI * 2);
  ctx.stroke();
  ctx.restore();

  // Orbiting secondary timer satellite ring
  if (satText) {
    ctx.save();
    ctx.translate(cx + 165, cy + 132);
    ctx.rotate(-0.24);
    ctx.fillStyle = "rgba(4, 12, 24, 0.8)";
    ctx.strokeStyle = cyan;
    ctx.globalAlpha = 0.85;
    ctx.lineWidth = 2.4;
    ctx.beginPath();
    ctx.ellipse(0, 0, 108, 44, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    ctx.globalCompositeOperation = "source-over";
    ctx.fillStyle = gold;
    ctx.font = "700 22px Rajdhani, sans-serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(satText, 0, 2);
    ctx.restore();
  }
  ctx.restore();
}

export function drawPlasmaWave(canvas, t) {
  const ctx = canvas.getContext("2d");
  const w = canvas.width, h = canvas.height;
  const { cyan, gold } = getColors();
  ctx.clearRect(0, 0, w, h);
  ctx.save();
  ctx.globalCompositeOperation = "lighter";

  const grad = ctx.createLinearGradient(0, 0, w, 0);
  grad.addColorStop(0, cyan);
  grad.addColorStop(0.5, "#ffffff");
  grad.addColorStop(1, gold);

  for (let s = 0; s < 6; s++) {
    ctx.beginPath();
    ctx.strokeStyle = grad;
    ctx.globalAlpha = 0.18 + s * 0.14;
    ctx.lineWidth = s === 5 ? 3 : 1.5;
    for (let x = 0; x <= w; x += 6) {
      const n = x / w;
      const env = Math.sin(n * Math.PI);
      const y = h / 2
        + Math.sin(n * 13 + t * 2.5 + s * 0.45) * 34 * env
        + Math.cos(n * 21 - t * 1.8 + s * 0.8) * 14 * env;
      if (x === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    }
    ctx.stroke();
  }
  ctx.restore();
}
