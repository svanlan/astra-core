/* ASTRA-KIDS Web — Learn Studio, Build Workshops (Supercar/Rocket/Blocks) & Discover Wonder Deck */
(() => {
  "use strict";
  const K = () => window.KidsWeb;

  // Both the sculpted studio and the lightweight garage use the same touch controls.
  window.mountGarageDrive = function(panel, wrap, ctrl, camBar) {
    const el=K().el, head=panel.querySelector(".panel-head");
    const hud=el("strong",{style:"color:#fef08a;font-size:clamp(13px,2vw,19px);margin:auto"});
    const controls=el("div",{style:"position:absolute;bottom:7px;left:7px;right:7px;display:flex;gap:7px;touch-action:none;user-select:none;-webkit-touch-callout:none"});
    const state={drive:null};
    function reset(){if(state.drive)releaseDrive(state.drive);}
    function park(){
      reset(); state.drive=null;
      controls.remove(); raceHead.remove();
      ctrl.style.display=""; head.style.display="";
      if(camBar)camBar.style.display="";
      window.removeEventListener("blur",reset);
      document.removeEventListener("visibilitychange",reset);
    }
    const raceHead=el("div",{class:"panel-head"},
      el("button",{type:"button",class:"pill-btn",onClick:park},"← Garage"),hud);
    for(const [key,label,color] of [["left","◀ Left","#075985"],["right","Right ▶","#075985"],["brake","Brake","#b91c45"],["turbo","Turbo","#6d28d9"]]){
      const button=el("button",{type:"button",class:"pill-btn",style:"flex:0 1 18%;min-width:0;justify-content:center;height:clamp(48px,8vh,68px);border:2px solid #ffffff99;touch-action:none;font-size:clamp(14px,2vw,21px);padding:0;background:"+color+(key==="brake"?";margin-left:auto":"")},label);
      button.onpointerdown=e=>{
        e.preventDefault();
        if(!state.drive)return;
        button.setPointerCapture(e.pointerId);
        state.drive[key]=true;button.style.filter="brightness(1.6)";
      };
      button.onlostpointercapture=button.onpointerup=button.onpointercancel=()=>{
        if(state.drive)state.drive[key]=false;
        button.style.filter="";
      };
      button.oncontextmenu=e=>e.preventDefault();
      controls.appendChild(button);
    }
    state.start=()=>{
      if (!K().state.data.profile?.enabled_apps?.includes("games")) return K().toast("Games are paused.");
      state.drive=newDrive();
      ctrl.style.display="none"; head.style.display="none";
      if(camBar)camBar.style.display="none";
      panel.insertBefore(raceHead,head);
      wrap.appendChild(controls);
      window.addEventListener("blur",reset);
      document.addEventListener("visibilitychange",reset);
    };
    head.insertBefore(el("button",{type:"button",class:"pill-btn amber",onClick:state.start},"🏁 Drive car"),head.lastElementChild);
    state.frame=(ctx,w,h)=>{
      const d=state.drive;
      advanceDrive(d,performance.now());
      const text="★ "+d.stars+"   ·   "+Math.round(d.speed*2.237)+" mph   ·   "+Math.floor(d.distance)+" m";
      if(hud.textContent!==text)hud.textContent=text;
      return road(ctx,w,h,d);
    };
    state.close=park;
    return state;
  };

  // ==================== 1. LEARN STUDIO ====================
  function renderLearn(stage) {
    const el = K().el;
    let mode = "hub";

    function draw() {
      stage.textContent = "";
      const panel = el("div", { class: "kids-panel" });
      if (mode === "hub") {
        panel.appendChild(el("div", { class: "panel-head" }, el("h2", { class: "panel-title", style: "color:#86EFAC" }, "📚 ASTRA-KIDS LEARN STUDIO")));
        const acts = [
          { k: "abc",   i: "🔤", t: "ABC Phonics Explorer", s: "Tap A–Z to hear sounds & words!", c1: "#22C55E", c2: "#14532D" },
          { k: "math",  i: "🚀", t: "Rocket Math Blast",    s: "Count rockets & blast off!",       c1: "#3B82F6", c2: "#1E3A8A" },
          { k: "shape", i: "🔷", t: "Shape Quest",          s: "Find stars, circles & diamonds!",  c1: "#A855F7", c2: "#4C1D95" },
          { k: "word",  i: "✏️", t: "Mini Word Builder",    s: "Tap letters to spell fun words!",  c1: "#F59E0B", c2: "#78350F" },
        ];
        panel.appendChild(el("div", { class: "scroll-grid", style: "grid-template-columns:1fr 1fr;gap:14px" }, ...acts.map((a) =>
          el("button", { type: "button", class: "media-card", style: `height:215px;background:linear-gradient(155deg,${a.c1},${a.c2});align-items:center;justify-content:center;text-align:center;gap:6px`, onClick: () => { mode = a.k; draw(); } },
            el("div", { style: "font-size:56px" }, a.i),
            el("div", { style: "font-size:21px;font-weight:900" }, a.t),
            el("div", { style: "font-size:13px;color:rgba(255,255,255,0.86)" }, a.s)
          )
        )));
        stage.appendChild(panel);
        return;
      }

      const backHead = (title, col) => el("div", { class: "panel-head" },
        el("button", { type: "button", class: "pill-btn", onClick: () => { mode = "hub"; draw(); } }, "← Learn Hub"),
        el("h2", { class: "panel-title", style: `color:${col}` }, title)
      );

      if (mode === "abc") {
        const ABC = [
          ["A","Astronaut","👩‍🚀"],["B","Bear","🐻"],["C","Car","🏎️"],["D","Dinosaur","🦖"],["E","Elephant","🐘"],["F","Frog","🐸"],
          ["G","Galaxy","🌌"],["H","Helicopter","🚁"],["I","Ice Cream","🍦"],["J","Jet","✈️"],["K","Kangaroo","🦘"],["L","Lamborghini","🏎️"],
          ["M","Moon","🌙"],["N","Nebula","✨"],["O","Octopus","🐙"],["P","Planet","🪐"],["Q","Queen","👑"],["R","Rocket","🚀"],
          ["S","Star","⭐"],["T","T-Rex","🦖"],["U","Unicorn","🦄"],["V","Volcano","🌋"],["W","Whale","🐋"],["X","Xylophone","🎵"],
          ["Y","Yo-Yo","🪀"],["Z","Zebra","🦓"],
        ];
        const banner = el("div", { style: "padding:12px 18px;border-radius:18px;background:rgba(34,197,94,0.22);border:2px solid #4ADE80;font-size:20px;font-weight:900;text-align:center" }, "Tap any letter to hear it!");
        panel.appendChild(backHead("🔤 ABC PHONICS", "#86EFAC"));
        panel.appendChild(banner);
        panel.appendChild(el("div", { class: "scroll-grid", style: "grid-template-columns:repeat(auto-fill,minmax(92px,1fr));gap:8px" }, ...ABC.map(([l, w, ic], i) =>
          el("button", {
            type: "button",
            style: `height:86px;border-radius:18px;background:hsl(${(i * 27) % 360},62%,34%);border:2px solid rgba(255,255,255,0.4);display:flex;flex-direction:column;align-items:center;justify-content:center`,
            onClick: () => { banner.textContent = `${ic}  ${l} is for ${w}!`; K().speak(`${l} is for ${w}!`); },
          }, el("span", { style: "font-size:28px;font-weight:900" }, l), el("span", { style: "font-size:18px" }, ic))
        )));
        stage.appendChild(panel);
      } else if (mode === "math") {
        let a = 2, b = 3, streak = 0;
        const nextQ = () => { a = 1 + Math.floor(Math.random() * 5); b = 1 + Math.floor(Math.random() * 5); renderQ(); };
        const body = el("div", { style: "flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:16px" });
        const renderQ = () => {
          body.textContent = "";
          const ans = a + b;
          const choices = [ans, ans + 1, Math.max(1, ans - 1), ans + 2].sort(() => Math.random() - 0.5);
          body.appendChild(el("div", { style: "font-size:16px;color:#FDE047;font-weight:800" }, `🔥 Streak: ${streak}`));
          body.appendChild(el("div", { style: "font-size:36px" }, `${"🚀".repeat(a)}  +  ${"🚀".repeat(b)}`));
          body.appendChild(el("div", { style: "font-size:46px;font-weight:900" }, `${a} + ${b} = ?`));
          body.appendChild(el("div", { style: "display:flex;gap:14px" }, ...choices.map((c) =>
            el("button", {
              type: "button", class: "pill-btn active", style: "width:96px;height:68px;justify-content:center;font-size:30px;border-radius:20px",
              onClick: () => {
                if (c === ans) { streak++; K().speak(`Blast off! ${a} plus ${b} equals ${ans}!`); nextQ(); }
                else { K().speak("Almost! Count the rockets and try again!"); }
              },
            }, c)
          )));
        };
        panel.appendChild(backHead("🚀 ROCKET MATH", "#93C5FD"));
        panel.appendChild(body);
        stage.appendChild(panel);
        renderQ();
      } else if (mode === "shape") {
        const SHAPES = [{ n: "Circle", i: "🔵" }, { n: "Star", i: "⭐" }, { n: "Triangle", i: "🔺" }, { n: "Square", i: "🟪" }, { n: "Heart", i: "❤️" }, { n: "Diamond", i: "🔷" }];
        let target = SHAPES[0];
        const promptEl = el("div", { style: "font-size:26px;font-weight:900;text-align:center;color:#FEF08A" }, "");
        const pickNext = () => { target = SHAPES[Math.floor(Math.random() * SHAPES.length)]; promptEl.textContent = `Tap the ${target.n}!`; K().speak(`Find the ${target.n}!`); };
        panel.appendChild(backHead("🔷 SHAPE QUEST", "#DDD6FE"));
        panel.appendChild(promptEl);
        panel.appendChild(el("div", { style: "flex:1;display:grid;grid-template-columns:repeat(3,1fr);gap:14px;align-content:center" }, ...SHAPES.map((s) =>
          el("button", {
            type: "button", style: "height:148px;border-radius:22px;background:rgba(255,255,255,0.09);border:2px solid rgba(196,181,253,0.45);display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px",
            onClick: () => {
              if (s.n === target.n) { K().speak(`Yes! That's the ${s.n}!`); pickNext(); }
              else K().speak(`That is a ${s.n}. Try finding the ${target.n}!`);
            },
          }, el("span", { style: "font-size:58px" }, s.i), el("span", { style: "font-size:18px;font-weight:800" }, s.n))
        )));
        stage.appendChild(panel);
        pickNext();
      } else {
        const WORDS = [{ w: "CAR", i: "🏎️" }, { w: "SUN", i: "☀️" }, { w: "DOG", i: "🐶" }, { w: "STAR", i: "⭐" }, { w: "MOON", i: "🌙" }, { w: "DINO", i: "🦖" }];
        let wi = 0, typed = "";
        const body = el("div", { style: "flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:14px" });
        const drawW = () => {
          body.textContent = "";
          const cur = WORDS[wi];
          const letters = (cur.w + "ABM").split("").slice(0, 7).sort(() => Math.random() - 0.5);
          body.appendChild(el("div", { style: "font-size:66px" }, cur.i));
          body.appendChild(el("div", { style: "display:flex;gap:10px" }, ...cur.w.split("").map((ch, idx) =>
            el("div", { style: "width:64px;height:68px;border-radius:16px;background:rgba(255,255,255,0.12);border:2.5px solid #FDE047;display:grid;place-items:center;font-size:34px;font-weight:900" }, typed[idx] || "")
          )));
          body.appendChild(el("div", { style: "display:flex;gap:10px;flex-wrap:wrap;justify-content:center" }, ...letters.map((ch) =>
            el("button", {
              type: "button", class: "pill-btn amber", style: "width:62px;height:62px;justify-content:center;font-size:26px;border-radius:16px",
              onClick: () => {
                if (cur.w[typed.length] === ch) {
                  typed += ch; K().speak(ch);
                  if (typed === cur.w) { K().speak(`You spelled ${cur.w}!`); wi = (wi + 1) % WORDS.length; typed = ""; }
                  drawW();
                } else K().speak("Try another letter!");
              },
            }, ch)
          )));
        };
        panel.appendChild(backHead("✏️ MINI WORD BUILDER", "#FDE68A"));
        panel.appendChild(body);
        stage.appendChild(panel);
        drawW();
      }
    }
    draw();
  }

  // ==================== 2. BUILD WORKSHOPS (SUPERCAR GARAGE, ROCKET SPACEPORT & BLOCKS) ====================
  function renderBuild(stage) {
    const el = K().el;
    const item = K().state.pendingBuild;
    K().state.pendingBuild = null;
    const studio = { supercar:"car", monster_truck:"car", rocket:"rocket", robot:"mech", dino:"dino", block_city:"blocks", track:"track" };
    let mode = studio[item?.kind] || "hub", rafId = 0, subCleanup = null;
    K().state.editingDesign = item;
    const stopAnim = () => { cancelAnimationFrame(rafId); if (typeof subCleanup === "function") { subCleanup(); subCleanup = null; } };

    function draw() {
      stopAnim();
      stage.textContent = "";
      const panel = el("div", { class: "kids-panel" });

      if (mode === "hub") {
        K().state.editingDesign = null;
        panel.appendChild(el("div", { class: "panel-head" }, el("h2", { class: "panel-title", style: "color:#DDD6FE" }, "🧱 ASTRA-KIDS EXTREME BUILD WORKSHOPS")));
        panel.appendChild(el("div", { class: "scroll-grid", style: "grid-template-columns:repeat(3,1fr);gap:12px" },
          ...[
            { k: "car",    i: "💎", t: "Supercar Garage", s: "Customize a car in 360° and drive it to collect stars!", bg: "url('/kids/kids_garage_bg.jpg') center/cover" },
            { k: "rocket", i: "🚀", t: "Rocket Spaceport",     s: "Assemble starships with smoke-cloud liftoff!",             bg: "url('/kids/kids_launchpad_bg.jpg') center/cover" },
            { k: "blocks", i: "🧱", t: "3D Neon Block City",   s: "3D LEGO bricks, castles, laser turrets & TNT BLASTS!",     bg: "linear-gradient(155deg,#7C3AED,#1E1B4B)" },
            { k: "mech",   i: "🤖", t: "Mega Mech Robot Lab",  s: "Build giant battle robots with lasers, jetpacks & dance!", bg: "linear-gradient(155deg,#0284C7,#172554)" },
            { k: "dino",   i: "🦖", t: "Cyber Dino Creator",   s: "Mix T-Rex, Dragons, jet wings & fire-breathing roars!",    bg: "linear-gradient(155deg,#15803D,#052E16)" },
            { k: "track",  i: "🎢", t: "Extreme Track Builder", s: "Draw loops & ramps, then RIDE your Bugatti or Coaster!",  bg: "linear-gradient(155deg,#EC4899,#4C1D95)" },
          ].map((c) =>
            el("button", { type: "button", class: "media-card", style: `height:192px;background:${c.bg};align-items:center;justify-content:center;text-align:center;gap:6px`, onClick: () => { mode = c.k; draw(); } },
              el("div", { style: "position:absolute;inset:0;background:rgba(7,11,30,0.44)" }),
              el("div", { style: "position:relative;z-index:2;font-size:48px" }, c.i),
              el("div", { style: "position:relative;z-index:2;font-size:19px;font-weight:900" }, c.t),
              el("div", { style: "position:relative;z-index:2;font-size:12px;color:#E2E8F0;max-width:220px" }, c.s)
            )
          )
        ));
        stage.appendChild(panel);
        return;
      }

      if (mode === "car") {
        if (window.KidsHypercar3D && window.KidsHypercar3D.mount) {
          subCleanup = window.KidsHypercar3D.mount(panel, stage, () => { mode = "hub"; draw(); });
          return;
        }
        return mountCarGarage(panel);
      }
      if (mode === "rocket") return mountRocketPort(panel);
      if (window.KidsBuildExtreme) {
        const back = () => { mode = "hub"; draw(); };
        if (mode === "blocks") { subCleanup = window.KidsBuildExtreme.mountBlocks(panel, stage, back); return; }
        if (mode === "mech")   { subCleanup = window.KidsBuildExtreme.mountMechLab(panel, stage, back); return; }
        if (mode === "dino")   { subCleanup = window.KidsBuildExtreme.mountDinoLab(panel, stage, back); return; }
        if (mode === "track")  { subCleanup = window.KidsBuildExtreme.mountTrackBuilder(panel, stage, back); return; }
      }
      return mountBlocks(panel);
    }

    function mountCarGarage(panel) {
      let model = "lambo", paint = "#FACC15", spoiler = "gt", decal = "stripe", glow = "#38BDF8", rim = "#F8FAFC";
      let wheelAng = 0, tick = 0;
      const bgImg = new Image(); bgImg.src = "/kids/kids_garage_bg.jpg";
      const wrap = el("div", { class: "canvas-stage" });
      const canvas = el("canvas"); wrap.appendChild(canvas);
      const ctrl = el("div", { class: "workshop-controls" });

      const buildCtrl = () => {
        ctrl.textContent = "";
        const row = (lbl, items, cur, cls, set) => {
          ctrl.appendChild(el("div", { class: "ctrl-label" }, lbl));
          ctrl.appendChild(el("div", { class: "ctrl-row" }, ...items.map((x) =>
            el("button", { type: "button", class: `mini-pill ${cls}${cur === x.k ? " active" : ""}`, onClick: () => { set(x.k); buildCtrl(); } }, x.l)
          )));
        };
        row("VEHICLE MODEL", [{k:"lambo",l:"Lambo"},{k:"cyber",l:"Cyber GT"},{k:"monster",l:"Monster"},{k:"f1",l:"F1"}], model, "amber", (v) => model = v);
        ctrl.appendChild(el("div", { class: "ctrl-label" }, "METALLIC PAINT"));
        ctrl.appendChild(el("div", { class: "ctrl-row" }, ...["#FACC15","#EF4444","#06B6D4","#22C55E","#A855F7","#E2E8F0","#1E293B"].map((c) =>
          el("button", { type: "button", class: `swatch-dot${paint === c ? " active" : ""}`, style: `background:${c}`, onClick: () => { paint = c; buildCtrl(); } })
        )));
        row("SPOILER & WING", [{k:"none",l:"None"},{k:"lip",l:"Lip"},{k:"gt",l:"GT Wing"},{k:"rocket",l:"Jet"}], spoiler, "", (v) => spoiler = v);
        row("RACING DECALS", [{k:"none",l:"Clean"},{k:"stripe",l:"Stripe"},{k:"bolt",l:"⚡ Bolt"},{k:"flames",l:"🔥 Fire"}], decal, "pink", (v) => decal = v);
        ctrl.appendChild(el("div", { class: "ctrl-label" }, "NEON UNDERGLOW"));
        ctrl.appendChild(el("div", { class: "ctrl-row" }, ...["#38BDF8","#EC4899","#4ADE80","#FACC15","#A855F7","none"].map((c) =>
          el("button", { type: "button", class: `swatch-dot${glow === c ? " active" : ""}`, style: `background:${c === "none" ? "#1E293B" : c}`, onClick: () => { glow = c; buildCtrl(); } }, c === "none" ? "✕" : "")
        )));
        row("ALLOY RIMS", [{k:"#F8FAFC",l:"Silver"},{k:"#FACC15",l:"Gold"},{k:"#38BDF8",l:"Neon"},{k:"#EF4444",l:"Red"}], rim, "purple", (v) => rim = v);
        ctrl.appendChild(el("div", { style: "flex:1" }));
      };
      buildCtrl();

      panel.appendChild(el("div", { class: "panel-head" },
        el("button", { type: "button", class: "pill-btn", onClick: () => { mode = "hub"; draw(); } }, "← Workshops"),
        el("h2", { class: "panel-title", style: "color:#FDE047" }, "🏎️ SUPERCAR GARAGE"),
        el("div", { style: "flex:1" }),
        el("button", { type: "button", class: "pill-btn green", onClick: () => K().saveCanvasArtwork(canvas, "My Custom Supercar") }, "💾 Save")
      ));
      panel.appendChild(el("div", { class: "workshop-split" }, ctrl, wrap));
      stage.appendChild(panel);

      const race = window.mountGarageDrive(panel,wrap,ctrl);
      subCleanup = race.close;
      const loop = () => {
        const w = canvas.clientWidth || 620, h = canvas.clientHeight || 440;
        if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
        const ctx = canvas.getContext("2d");
        const car = race.drive && race.frame(ctx,w,h);
        if (!car && bgImg.complete && bgImg.naturalWidth) {
          const sc = Math.max(w / bgImg.naturalWidth, h / bgImg.naturalHeight);
          const dw = bgImg.naturalWidth * sc, dh = bgImg.naturalHeight * sc;
          ctx.drawImage(bgImg, (w - dw) / 2, (h - dh) / 2, dw, dh);
        } else if (!car) { ctx.fillStyle = "#090D18"; ctx.fillRect(0, 0, w, h); }

        const zooming = car && race.drive.turbo && !race.drive.brake;
        if (car) { tick++; wheelAng += race.drive.speed*0.014; }
        const isM = model === "monster", scale = car ? car.scale*0.47 : Math.min(1, w / 660);
        const cx = car ? car.x : w*0.5, cy = car ? car.y-45*scale : h*(isM ? 0.65 : 0.73);
        ctx.save(); ctx.translate(cx, cy); ctx.scale(scale, scale);
        const floorY = isM ? 80 : 46;
        if (glow !== "none") {
          ctx.save(); ctx.fillStyle = glow;
          ctx.globalAlpha = 0.18; ctx.beginPath(); ctx.ellipse(0, floorY, 240, 26, 0, 0, Math.PI * 2); ctx.fill();
          ctx.globalAlpha = 0.34; ctx.beginPath(); ctx.ellipse(0, floorY, 195, 16, 0, 0, Math.PI * 2); ctx.fill();
          ctx.restore();
        }
        ctx.fillStyle = "rgba(2,6,23,0.78)"; ctx.beginPath(); ctx.ellipse(0, floorY + 2, 210, 12, 0, 0, Math.PI * 2); ctx.fill();
        if (zooming || spoiler === "rocket") {
          const fl = (zooming ? 110 : 50) + (tick % 6) * 8;
          const fg = ctx.createLinearGradient(-205, 0, -205 - fl, 0);
          fg.addColorStop(0, "#FFF"); fg.addColorStop(0.3, "#38BDF8"); fg.addColorStop(1, "rgba(168,85,247,0)");
          ctx.fillStyle = fg; ctx.beginPath(); ctx.moveTo(-206, 6); ctx.lineTo(-206 - fl, 16); ctx.lineTo(-206, 26); ctx.closePath(); ctx.fill();
        }
        const hb = ctx.createLinearGradient(204, 0, 440, 0);
        hb.addColorStop(0, "rgba(254,249,195,0.48)"); hb.addColorStop(1, "rgba(254,249,195,0)");
        ctx.fillStyle = hb; ctx.beginPath(); ctx.moveTo(205, -6); ctx.lineTo(440, -52); ctx.lineTo(440, 42); ctx.lineTo(205, 18); ctx.closePath(); ctx.fill();

        if (spoiler === "gt" || spoiler === "rocket") {
          ctx.fillStyle = "#0F172A"; ctx.fillRect(-190, -56, 10, 42); ctx.fillRect(-164, -52, 9, 38);
          ctx.fillStyle = "#1E293B"; ctx.beginPath(); ctx.moveTo(-226, -64); ctx.lineTo(-148, -56); ctx.lineTo(-152, -47); ctx.lineTo(-230, -52); ctx.closePath(); ctx.fill();
          ctx.fillStyle = paint; ctx.fillRect(-230, -67, 14, 18);
        } else if (spoiler === "lip") {
          ctx.fillStyle = "#0F172A"; ctx.fillRect(-210, -26, 42, 12);
        }

        const bg = ctx.createLinearGradient(0, -82, 0, 32);
        bg.addColorStop(0, "#FFFFFF"); bg.addColorStop(0.28, paint); bg.addColorStop(0.8, paint); bg.addColorStop(1, "#0F172A");
        ctx.fillStyle = bg; ctx.beginPath();
        if (model === "f1") { ctx.moveTo(-218, 22); ctx.lineTo(-212, -26); ctx.lineTo(-82, -52); ctx.lineTo(-22, -52); ctx.lineTo(18, -32); ctx.lineTo(160, -10); ctx.lineTo(234, 8); ctx.lineTo(234, 24); ctx.lineTo(-218, 24); }
        else if (model === "cyber") { ctx.moveTo(-216, 22); ctx.lineTo(-212, -32); ctx.lineTo(-44, -84); ctx.lineTo(132, -32); ctx.lineTo(222, -6); ctx.lineTo(216, 24); ctx.lineTo(-216, 24); }
        else if (model === "monster") { ctx.moveTo(-206, 18); ctx.lineTo(-206, -42); ctx.lineTo(-96, -42); ctx.lineTo(-68, -90); ctx.lineTo(66, -90); ctx.lineTo(100, -38); ctx.lineTo(206, -30); ctx.lineTo(206, 18); }
        else { ctx.moveTo(-216, 22); ctx.lineTo(-222, -10); ctx.lineTo(-206, -28); ctx.lineTo(-104, -40); ctx.lineTo(-42, -68); ctx.lineTo(22, -68); ctx.lineTo(118, -28); ctx.lineTo(196, -14); ctx.quadraticCurveTo(228, -4, 232, 12); ctx.lineTo(224, 26); ctx.lineTo(-210, 26); }
        ctx.closePath(); ctx.fill();
        ctx.strokeStyle = "rgba(255,255,255,0.7)"; ctx.lineWidth = 2; ctx.stroke();

        ctx.fillStyle = "#0B1120"; ctx.fillRect(-216, 15, 444, 11);
        if (model !== "monster") { ctx.beginPath(); ctx.moveTo(-76, -18); ctx.lineTo(6, -12); ctx.lineTo(-10, 14); ctx.lineTo(-88, 12); ctx.closePath(); ctx.fill(); }
        if (decal === "stripe") { ctx.fillStyle = "rgba(255,255,255,0.9)"; ctx.fillRect(-194, -4, 396, 6); }
        else if (decal === "bolt") { ctx.fillStyle = "#38BDF8"; ctx.beginPath(); ctx.moveTo(-132, -8); ctx.lineTo(24, -20); ctx.lineTo(4, -3); ctx.lineTo(156, -8); ctx.lineTo(-10, 14); ctx.lineTo(8, -1); ctx.closePath(); ctx.fill(); }
        else if (decal === "flames") { ctx.fillStyle = "#F97316"; ctx.beginPath(); ctx.moveTo(200, 4); ctx.quadraticCurveTo(95, -24, 24, -4); ctx.quadraticCurveTo(56, 4, -38, -14); ctx.quadraticCurveTo(10, 12, -88, 6); ctx.lineTo(196, 16); ctx.closePath(); ctx.fill(); }

        if (model !== "f1") {
          ctx.fillStyle = "#0F172A"; ctx.beginPath();
          if (model === "monster") { ctx.moveTo(-64, -42); ctx.lineTo(-50, -82); ctx.lineTo(54, -82); ctx.lineTo(84, -42); }
          else { ctx.moveTo(-90, -28); ctx.lineTo(-38, -62); ctx.lineTo(20, -62); ctx.lineTo(102, -26); }
          ctx.closePath(); ctx.fill(); ctx.strokeStyle = "rgba(186,230,253,0.55)"; ctx.stroke();
        }
        ctx.fillStyle = "#FFF"; ctx.beginPath(); ctx.moveTo(168, -10); ctx.lineTo(222, 2); ctx.lineTo(186, 6); ctx.closePath(); ctx.fill();
        ctx.fillStyle = "#EF4444"; ctx.fillRect(-220, -14, 18, 9);

        const wr = isM ? 56 : 40, wy = isM ? 40 : 20;
        for (const wx of [-126, 130]) {
          ctx.save(); ctx.translate(wx, wy);
          ctx.fillStyle = "#020617"; ctx.beginPath(); ctx.arc(0, 0, wr + 7, Math.PI * 0.9, Math.PI * 2.1); ctx.fill();
          ctx.fillStyle = "#090D16"; ctx.beginPath(); ctx.arc(0, 0, wr, 0, Math.PI * 2); ctx.fill();
          ctx.strokeStyle = "#334155"; ctx.lineWidth = 2.5; ctx.stroke();
          ctx.fillStyle = "#475569"; ctx.beginPath(); ctx.arc(0, 0, wr * 0.56, 0, Math.PI * 2); ctx.fill();
          ctx.fillStyle = "#EF4444"; ctx.beginPath(); ctx.arc(0, 0, wr * 0.54, -0.75, 0.75); ctx.lineTo(0, 0); ctx.closePath(); ctx.fill();
          ctx.rotate(wheelAng);
          ctx.strokeStyle = rim; ctx.lineWidth = 4; ctx.beginPath(); ctx.arc(0, 0, wr * 0.68, 0, Math.PI * 2); ctx.stroke();
          for (let sp = 0; sp < 5; sp++) { const a = sp * (Math.PI * 2 / 5); ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(Math.cos(a) * wr * 0.66, Math.sin(a) * wr * 0.66); ctx.stroke(); }
          ctx.fillStyle = paint; ctx.beginPath(); ctx.arc(0, 0, wr * 0.19, 0, Math.PI * 2); ctx.fill();
          ctx.restore();
        }
        ctx.restore();
        rafId = requestAnimationFrame(loop);
      };
      rafId = requestAnimationFrame(loop);
    }

    function mountRocketPort(panel) {
      let nose = "pointed", boosters = "twin", body = "#E2E8F0", accent = "#EF4444", emblem = "star", flame = "fire";
      const design = K().designSession();
      [nose, boosters, body, accent, emblem, flame] = design.restore([["nose", nose], ["boosters", boosters], ["body", body], ["accent", accent], ["emblem", emblem], ["flame", flame]]);
      let launching = false, liftY = 0, tick = 0, smokes = [];
      const bgImg = new Image(); bgImg.src = "/kids/kids_launchpad_bg.jpg";
      const wrap = el("div", { class: "canvas-stage" });
      const canvas = el("canvas"); wrap.appendChild(canvas);
      const ctrl = el("div", { class: "workshop-controls" });

      const buildCtrl = () => {
        ctrl.textContent = "";
        const row = (lbl, items, cur, cls, set) => {
          ctrl.appendChild(el("div", { class: "ctrl-label" }, lbl));
          ctrl.appendChild(el("div", { class: "ctrl-row" }, ...items.map((x) =>
            el("button", { type: "button", class: `mini-pill ${cls}${cur === x.k ? " active" : ""}`, onClick: () => { set(x.k); buildCtrl(); } }, x.l)
          )));
        };
        row("NOSE CONE", [{k:"pointed",l:"Sharp"},{k:"capsule",l:"Capsule"},{k:"needle",l:"Spire"},{k:"dome",l:"Dome"}], nose, "", (v) => nose = v);
        row("SIDE BOOSTERS", [{k:"none",l:"Single"},{k:"twin",l:"Twin"},{k:"heavy",l:"Heavy"}], boosters, "purple", (v) => boosters = v);
        ctrl.appendChild(el("div", { class: "ctrl-label" }, "HULL PAINT"));
        ctrl.appendChild(el("div", { class: "ctrl-row" }, ...["#E2E8F0","#FACC15","#38BDF8","#4ADE80","#A855F7","#F43F5E","#334155"].map((c) =>
          el("button", { type: "button", class: `swatch-dot${body === c ? " active" : ""}`, style: `background:${c}`, onClick: () => { body = c; buildCtrl(); } })
        )));
        ctrl.appendChild(el("div", { class: "ctrl-label" }, "FINS & ACCENT"));
        ctrl.appendChild(el("div", { class: "ctrl-row" }, ...["#EF4444","#F97316","#22C55E","#3B82F6","#EC4899","#06B6D4"].map((c) =>
          el("button", { type: "button", class: `swatch-dot${accent === c ? " active" : ""}`, style: `background:${c}`, onClick: () => { accent = c; buildCtrl(); } })
        )));
        row("EMBLEM", [{k:"star",l:"★ Star"},{k:"bolt",l:"⚡ Bolt"},{k:"stripe",l:"≡ Bands"}], emblem, "", (v) => emblem = v);
        row("THRUSTER FLAME", [{k:"fire",l:"Solar"},{k:"cyan",l:"Plasma"},{k:"rainbow",l:"Ion"}], flame, "amber", (v) => flame = v);
        ctrl.appendChild(el("div", { style: "flex:1" }));
        ctrl.appendChild(el("button", {
          type: "button", class: `pill-btn ${launching ? "red active" : "green"}`,
          style: "height:48px;justify-content:center;font-size:17px;border-radius:16px",
          onClick: () => { launching = !launching; liftY = 0; smokes = []; if (launching) K().speak("3, 2, 1, Blast off!"); buildCtrl(); },
        }, launching ? "⏹ RESET PAD" : "🚀 LAUNCH ROCKET!"));
      };
      buildCtrl();

      panel.appendChild(el("div", { class: "panel-head" },
        el("button", { type: "button", class: "pill-btn", onClick: () => { mode = "hub"; draw(); } }, "← Workshops"),
        el("h2", { class: "panel-title", style: "color:#93C5FD" }, "🚀 ROCKET SPACEPORT"),
        el("div", { style: "flex:1" }),
        el("button", { type: "button", class: "pill-btn green", onClick: () => design.save(canvas, "rocket", "My Starship Rocket", { nose, boosters, body, accent, emblem, flame }) }, "💾 Save")
      ));
      panel.appendChild(el("div", { class: "workshop-split" }, ctrl, wrap));
      stage.appendChild(panel);

      const loop = () => {
        const w = canvas.clientWidth || 620, h = canvas.clientHeight || 440;
        if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
        const ctx = canvas.getContext("2d");
        if (bgImg.complete && bgImg.naturalWidth) {
          const sc = Math.max(w / bgImg.naturalWidth, h / bgImg.naturalHeight);
          const dw = bgImg.naturalWidth * sc, dh = bgImg.naturalHeight * sc;
          ctx.drawImage(bgImg, (w - dw) / 2, (h - dh) / 2, dw, dh);
        } else { ctx.fillStyle = "#090D18"; ctx.fillRect(0, 0, w, h); }

        const padY = h * 0.80;
        if (launching) {
          tick++;
          if (tick % 2 === 0 && liftY < 220) smokes.push({ x: (Math.random() - 0.5) * 40, y: 0, vx: (Math.random() - 0.5) * 7, vy: -1.1, r: 18, life: 42 });
          liftY += 4.5 + liftY * 0.032;
          if (liftY > h + 220) { launching = false; liftY = 0; smokes = []; buildCtrl(); }
        }
        smokes = smokes.filter((s) => { s.x += s.vx; s.y += s.vy; s.r += 0.9; s.life--; return s.life > 0; });

        const rx = w * 0.52, ry = padY - 110 - liftY;
        ctx.save(); ctx.translate(rx, ry);
        if (launching) {
          const fl = 90 + (tick % 8) * 10;
          ctx.fillStyle = flame === "cyan" ? "#38BDF8" : flame === "rainbow" ? "#EC4899" : "#F97316";
          ctx.beginPath(); ctx.moveTo(-30, 102); ctx.lineTo(0, 102 + fl); ctx.lineTo(30, 102); ctx.closePath(); ctx.fill();
          ctx.fillStyle = "#FEF08A";
          ctx.beginPath(); ctx.moveTo(-14, 102); ctx.lineTo(0, 102 + fl * 0.58); ctx.lineTo(14, 102); ctx.closePath(); ctx.fill();
        }
        // Fins
        ctx.fillStyle = accent;
        ctx.beginPath(); ctx.moveTo(-40, 20); ctx.lineTo(-95, 100); ctx.lineTo(-40, 86); ctx.closePath(); ctx.fill();
        ctx.beginPath(); ctx.moveTo(40, 20); ctx.lineTo(95, 100); ctx.lineTo(40, 86); ctx.closePath(); ctx.fill();
        // Side Boosters
        if (boosters !== "none") {
          const offs = boosters === "heavy" ? [-66, -48, 48, 66] : [-58, 58];
          for (const bx of offs) {
            const bg = ctx.createLinearGradient(bx - 12, 0, bx + 12, 0);
            bg.addColorStop(0, "#CBD5E1"); bg.addColorStop(0.5, "#FFF"); bg.addColorStop(1, "#64748B");
            ctx.fillStyle = bg; ctx.fillRect(bx - 12, -26, 24, 118);
            ctx.fillStyle = accent; ctx.beginPath(); ctx.moveTo(bx, -52); ctx.lineTo(bx + 12, -26); ctx.lineTo(bx - 12, -26); ctx.closePath(); ctx.fill();
          }
        }
        // 3D Cylindrical Hull
        const hg = ctx.createLinearGradient(-44, 0, 44, 0);
        hg.addColorStop(0, "#475569"); hg.addColorStop(0.3, "#FFF"); hg.addColorStop(0.6, body); hg.addColorStop(1, "#334155");
        ctx.fillStyle = hg; ctx.fillRect(-44, -68, 88, 168);
        // Nose cone
        ctx.fillStyle = accent; ctx.beginPath();
        if (nose === "dome") { ctx.arc(0, -68, 44, Math.PI, 0); }
        else if (nose === "capsule") { ctx.moveTo(-44, -68); ctx.lineTo(-24, -124); ctx.lineTo(24, -124); ctx.lineTo(44, -68); }
        else if (nose === "needle") { ctx.moveTo(-44, -68); ctx.lineTo(0, -168); ctx.lineTo(44, -68); }
        else { ctx.moveTo(-44, -68); ctx.quadraticCurveTo(-30, -125, 0, -148); ctx.quadraticCurveTo(30, -125, 44, -68); }
        ctx.closePath(); ctx.fill();
        // Porthole
        ctx.fillStyle = "#38BDF8"; ctx.strokeStyle = "#CBD5E1"; ctx.lineWidth = 4;
        ctx.beginPath(); ctx.arc(0, -12, 22, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
        // Emblem
        if (emblem === "star") {
          ctx.fillStyle = "#FACC15"; ctx.beginPath();
          for (let i = 0; i < 10; i++) { const a = i * Math.PI / 5 - Math.PI / 2, r = i % 2 === 0 ? 16 : 7; i ? ctx.lineTo(Math.cos(a) * r, 48 + Math.sin(a) * r) : ctx.moveTo(Math.cos(a) * r, 48 + Math.sin(a) * r); }
          ctx.closePath(); ctx.fill();
        } else if (emblem === "bolt") {
          ctx.fillStyle = "#FACC15"; ctx.beginPath(); ctx.moveTo(4, 30); ctx.lineTo(-10, 50); ctx.lineTo(0, 50); ctx.lineTo(-4, 68); ctx.lineTo(10, 46); ctx.lineTo(0, 46); ctx.closePath(); ctx.fill();
        } else {
          ctx.fillStyle = accent; ctx.fillRect(-44, 38, 88, 10); ctx.fillRect(-44, 56, 88, 10);
        }
        ctx.restore();

        for (const s of smokes) {
          ctx.save(); ctx.globalAlpha = (s.life / 42) * 0.72;
          const sg = ctx.createRadialGradient(rx + s.x, padY + s.y, 2, rx + s.x, padY + s.y, s.r);
          sg.addColorStop(0, "#FEF3C7"); sg.addColorStop(0.55, "#CBD5E1"); sg.addColorStop(1, "rgba(148,163,184,0)");
          ctx.fillStyle = sg; ctx.beginPath(); ctx.arc(rx + s.x, padY + s.y, s.r, 0, Math.PI * 2); ctx.fill();
          ctx.restore();
        }
        rafId = requestAnimationFrame(loop);
      };
      rafId = requestAnimationFrame(loop);
    }

    function mountBlocks(panel) {
      let col = "#EF4444", btype = "brick2", night = true, placed = [];
      const cols = 14, rows = 9;
      const wrap = el("div", { class: "canvas-stage" });
      const canvas = el("canvas"); wrap.appendChild(canvas);

      const paintBlocks = () => {
        const w = canvas.clientWidth || 780, h = canvas.clientHeight || 420;
        if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
        const ctx = canvas.getContext("2d"), cw = w / cols, ch = h / rows;
        const g = ctx.createLinearGradient(0, 0, 0, h);
        if (night) { g.addColorStop(0, "#060B22"); g.addColorStop(1, "#172554"); } else { g.addColorStop(0, "#38BDF8"); g.addColorStop(1, "#BAE6FD"); }
        ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);
        ctx.strokeStyle = night ? "rgba(255,255,255,0.08)" : "rgba(15,23,42,0.10)";
        for (let c = 1; c < cols; c++) { ctx.beginPath(); ctx.moveTo(c * cw, 0); ctx.lineTo(c * cw, h); ctx.stroke(); }
        for (let r = 1; r < rows; r++) { ctx.beginPath(); ctx.moveTo(0, r * ch); ctx.lineTo(w, r * ch); ctx.stroke(); }
        ctx.fillStyle = "#16A34A"; ctx.fillRect(0, h - 8, w, 8);
        for (const b of placed) {
          const bx = b.c * cw + 2, by = b.r * ch + 2, bw = b.w * cw - 4, bh = ch - 4;
          ctx.fillStyle = b.col; ctx.strokeStyle = "rgba(255,255,255,0.45)"; ctx.lineWidth = 2;
          if (b.type === "roof") { ctx.beginPath(); ctx.moveTo(bx + bw / 2, by); ctx.lineTo(bx + bw, by + bh); ctx.lineTo(bx, by + bh); ctx.closePath(); ctx.fill(); ctx.stroke(); }
          else { ctx.fillRect(bx, by + 6, bw, bh - 6); ctx.strokeRect(bx, by + 6, bw, bh - 6); if (b.type === "window") { ctx.fillStyle = "#FEF08A"; ctx.fillRect(bx + bw * 0.22, by + bh * 0.28, bw * 0.56, bh * 0.5); } }
        }
      };

      canvas.addEventListener("pointerdown", (e) => {
        const r = canvas.getBoundingClientRect();
        const c = Math.floor(((e.clientX - r.left) / r.width) * cols);
        const row = Math.floor(((e.clientY - r.top) / r.height) * rows);
        const bw = btype === "brick2" ? 2 : 1;
        placed = placed.filter((b) => !(b.r === row && b.c < c + bw && b.c + b.w > c));
        if (btype !== "erase") placed.push({ c: Math.min(cols - bw, c), r: row, w: bw, col, type: btype });
        paintBlocks();
      });

      const bar = el("div", { class: "panel-head" });
      const drawBar = () => {
        bar.textContent = "";
        bar.appendChild(el("button", { type: "button", class: "pill-btn", onClick: () => { mode = "hub"; draw(); } }, "← Workshops"));
        [{k:"brick1",l:"1×1"},{k:"brick2",l:"2×1"},{k:"roof",l:"▲ Roof"},{k:"window",l:"⊞ Win"},{k:"erase",l:"🧽 Erase"}].forEach((t) =>
          bar.appendChild(el("button", { type: "button", class: `pill-btn purple${btype === t.k ? " active" : ""}`, onClick: () => { btype = t.k; drawBar(); } }, t.l))
        );
        bar.appendChild(el("div", { style: "flex:1" }));
        bar.appendChild(el("button", { type: "button", class: "pill-btn", onClick: () => { night = !night; drawBar(); paintBlocks(); } }, night ? "🌙 Night" : "☀️ Day"));
        bar.appendChild(el("button", { type: "button", class: "pill-btn", onClick: () => { placed = []; paintBlocks(); } }, "Clear"));
        bar.appendChild(el("button", { type: "button", class: "pill-btn green", onClick: () => K().saveCanvasArtwork(canvas, "My Block Build") }, "💾 Save"));
      };
      drawBar();
      const swatches = el("div", { style: "display:flex;justify-content:center;gap:10px" }, ...["#EF4444","#F97316","#FACC15","#22C55E","#38BDF8","#A855F7","#EC4899","#F8FAFC"].map((c) =>
        el("button", { type: "button", class: "swatch-dot", style: `background:${c};width:36px;height:36px;border-radius:18px`, onClick: () => { col = c; if (btype === "erase") btype = "brick2"; } })
      ));
      panel.appendChild(bar); panel.appendChild(wrap); panel.appendChild(swatches);
      stage.appendChild(panel);
      requestAnimationFrame(paintBlocks);
    }

    draw();
    return stopAnim;
  }

  // ==================== 3. DISCOVER WONDER DECK ====================
  function renderDiscover(stage) {
    const el = K().el;
    let tab = "solar", rafId = 0, selPlanet = 2;
    const stopAnim = () => cancelAnimationFrame(rafId);

    const PLANETS = [
      { n: "Mercury", col: "#94A3B8", r: 9,  d: 58,  sp: 0.028, fact: "Mercury is the closest planet to the Sun and zooms around it in just 88 days!" },
      { n: "Venus",   col: "#FBBF24", r: 12, d: 86,  sp: 0.020, fact: "Venus is the hottest planet in our Solar System with golden clouds!" },
      { n: "Earth",   col: "#38BDF8", r: 14, d: 118, sp: 0.015, fact: "Earth is our home planet with blue oceans, dinosaurs' fossils, and awesome supercars!" },
      { n: "Mars",    col: "#EF4444", r: 11, d: 148, sp: 0.012, fact: "Mars is the Red Planet! NASA rovers drive around exploring its giant volcanoes!" },
      { n: "Jupiter", col: "#F97316", r: 22, d: 190, sp: 0.008, fact: "Jupiter is the biggest planet — over 1,000 Earths could fit inside it!" },
      { n: "Saturn",  col: "#FDE047", r: 18, d: 236, sp: 0.006, fact: "Saturn has sparkling icy rings that stretch wider than 20 Earths!", ring: true },
    ];
    const DINOS = [
      { i: "🦖", n: "T-Rex",         f: "Tyrannosaurus Rex had teeth as big as bananas and one of the strongest bites ever!" },
      { i: "🦕", n: "Brachiosaurus", f: "Brachiosaurus was taller than a 4-story building so it could snack on treetops!" },
      { i: "🛡️", n: "Triceratops",   f: "Triceratops had 3 awesome horns and a giant bony frill to protect itself!" },
      { i: "⚡", n: "Velociraptor",  f: "Velociraptor was super fast and actually covered in feathers!" },
      { i: "🌵", n: "Stegosaurus",   f: "Stegosaurus had giant armored plates down its back and a spiky tail!" },
      { i: "🦅", n: "Pteranodon",    f: "Pteranodon soared across ancient skies with wings wider than a school bus!" },
    ];
    const ANIMALS = [
      { i: "🐆", n: "Cheetah",      f: "The Cheetah is the fastest land animal — faster than a car on the highway!" },
      { i: "🐋", n: "Blue Whale",   f: "The Blue Whale is the biggest animal to EVER live — even bigger than dinosaurs!" },
      { i: "🐙", n: "Octopus",      f: "An Octopus has 3 hearts, 9 brains, and can change colors like magic!" },
      { i: "🦅", n: "Peregrine Falcon", f: "The Peregrine Falcon dives at over 200 miles per hour!" },
      { i: "🐧", n: "Emperor Penguin", f: "Emperor Penguins slide on their bellies and dive deep under Antarctic ice!" },
      { i: "🦁", n: "African Lion", f: "A Lion's roar is so loud you can hear it 5 miles away!" },
    ];

    function draw() {
      stopAnim();
      stage.textContent = "";
      const panel = el("div", { class: "kids-panel" });
      panel.appendChild(el("div", { class: "panel-head" },
        el("h2", { class: "panel-title", style: "color:#5EEAD4" }, "🔭 DISCOVER"),
        ...[{k:"solar",l:"🪐 Solar System"},{k:"dinos",l:"🦖 Dinosaurs"},{k:"animals",l:"🦁 Animals"}].map((t) =>
          el("button", { type: "button", class: `pill-btn${tab === t.k ? " active" : ""}`, onClick: () => { tab = t.k; draw(); } }, t.l)
        )
      ));

      if (tab === "solar") {
        const factBox = el("div", { style: "padding:10px 16px;border-radius:16px;background:rgba(14,165,233,0.20);border:1.5px solid #38BDF8;display:flex;align-items:center;gap:12px" },
          el("span", { style: "font-size:15px;font-weight:800;flex:1" }, `🪐 ${PLANETS[selPlanet].n}: ${PLANETS[selPlanet].fact}`),
          el("button", { type: "button", class: "pill-btn active", style: "height:34px", onClick: () => K().speak(`${PLANETS[selPlanet].n}. ${PLANETS[selPlanet].fact}`) }, "🔊 Read Aloud")
        );
        const wrap = el("div", { class: "canvas-stage" });
        const canvas = el("canvas"); wrap.appendChild(canvas);
        const pills = el("div", { class: "panel-head" }, ...PLANETS.map((p, idx) =>
          el("button", { type: "button", class: `pill-btn${selPlanet === idx ? " active" : ""}`, style: "height:32px;font-size:12px", onClick: () => { selPlanet = idx; K().speak(`${p.n}. ${p.fact}`); draw(); } }, p.n)
        ));
        panel.appendChild(pills); panel.appendChild(wrap); panel.appendChild(factBox);
        stage.appendChild(panel);

        let t = 0;
        const loop = () => {
          const w = canvas.clientWidth || 800, h = canvas.clientHeight || 360;
          if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
          const ctx = canvas.getContext("2d"), cx = w / 2, cy = h / 2, sc = Math.min(w, h) / 520;
          ctx.fillStyle = "#060A1D"; ctx.fillRect(0, 0, w, h);
          t += 0.6;
          // Sun
          const sg = ctx.createRadialGradient(cx, cy, 4, cx, cy, 46 * sc);
          sg.addColorStop(0, "#FEF9C3"); sg.addColorStop(0.5, "#F59E0B"); sg.addColorStop(1, "rgba(245,158,11,0)");
          ctx.fillStyle = sg; ctx.beginPath(); ctx.arc(cx, cy, 46 * sc, 0, Math.PI * 2); ctx.fill();
          PLANETS.forEach((p, idx) => {
            const dist = p.d * sc, ang = t * p.sp + idx * 1.1;
            ctx.strokeStyle = idx === selPlanet ? "rgba(56,189,248,0.55)" : "rgba(255,255,255,0.14)";
            ctx.lineWidth = idx === selPlanet ? 2 : 1;
            ctx.beginPath(); ctx.arc(cx, cy, dist, 0, Math.PI * 2); ctx.stroke();
            const px = cx + Math.cos(ang) * dist, py = cy + Math.sin(ang) * dist;
            ctx.fillStyle = p.col; ctx.beginPath(); ctx.arc(px, py, p.r * sc, 0, Math.PI * 2); ctx.fill();
            if (p.ring) { ctx.strokeStyle = "#FEF08A"; ctx.lineWidth = 2.5; ctx.beginPath(); ctx.ellipse(px, py, p.r * 1.75 * sc, p.r * 0.52 * sc, -0.3, 0, Math.PI * 2); ctx.stroke(); }
          });
          rafId = requestAnimationFrame(loop);
        };
        rafId = requestAnimationFrame(loop);
      } else {
        const list = tab === "dinos" ? DINOS : ANIMALS;
        panel.appendChild(el("div", { class: "scroll-grid", style: "grid-template-columns:repeat(3,1fr);gap:12px" }, ...list.map((d, i) =>
          el("button", {
            type: "button", class: "media-card",
            style: `height:195px;background:linear-gradient(155deg,${i % 2 === 0 ? "#0F766E" : "#1D4ED8"},#0B1026);justify-content:flex-start;gap:6px`,
            onClick: () => K().speak(`${d.n}! ${d.f}`),
          },
            el("div", { style: "font-size:44px" }, d.i),
            el("div", { style: "font-size:18px;font-weight:900" }, d.n),
            el("div", { style: "font-size:12px;color:#E2E8F0;line-height:1.35" }, d.f),
            el("div", { style: "margin-top:auto;font-size:11px;color:#5EEAD4;font-weight:800" }, "🔊 Tap to Hear Fact")
          )
        )));
        stage.appendChild(panel);
      }
    }

    draw();
    return stopAnim;
  }

  window.KidsWeb.register("learn", renderLearn);
  window.KidsWeb.register("build", renderBuild);
  window.KidsWeb.register("discover", renderDiscover);
})();
