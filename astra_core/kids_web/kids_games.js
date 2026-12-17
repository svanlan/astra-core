/* ASTRA-KIDS Web — Games Arcade (Touch Games for 9.7" iPad)
 * Includes fixed Supercar Turbo Dash (iPad touch/drag + big steering buttons)
 * and brand-new MONSTER TRUCK VOLCANO STUNT ARENA!
 */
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

  function playSfx(kind, freq = 660, dur = 0.16) {
    try {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;
      if (!window._kidsAC) window._kidsAC = new AC();
      const ac = window._kidsAC;
      if (ac.state === "suspended") ac.resume().catch(() => {});
      const now = ac.currentTime;
      const osc = ac.createOscillator(), gain = ac.createGain();
      if (kind === "crush") {
        osc.type = "sawtooth";
        osc.frequency.setValueAtTime(160, now);
        osc.frequency.exponentialRampToValueAtTime(42, now + 0.24);
        gain.gain.setValueAtTime(0.28, now);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.25);
        osc.connect(gain); gain.connect(ac.destination);
        osc.start(now); osc.stop(now + 0.26);
      } else if (kind === "jump") {
        osc.type = "triangle";
        osc.frequency.setValueAtTime(220, now);
        osc.frequency.exponentialRampToValueAtTime(720, now + 0.18);
        gain.gain.setValueAtTime(0.22, now);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.20);
        osc.connect(gain); gain.connect(ac.destination);
        osc.start(now); osc.stop(now + 0.21);
      } else if (kind === "flip") {
        osc.type = "sine";
        osc.frequency.setValueAtTime(440, now);
        osc.frequency.exponentialRampToValueAtTime(1180, now + 0.24);
        gain.gain.setValueAtTime(0.24, now);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.26);
        osc.connect(gain); gain.connect(ac.destination);
        osc.start(now); osc.stop(now + 0.27);
      } else if (kind === "nitro") {
        osc.type = "sawtooth";
        osc.frequency.setValueAtTime(110, now);
        osc.frequency.exponentialRampToValueAtTime(340, now + 0.26);
        gain.gain.setValueAtTime(0.20, now);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.28);
        osc.connect(gain); gain.connect(ac.destination);
        osc.start(now); osc.stop(now + 0.29);
      } else {
        osc.type = "sine"; osc.frequency.setValueAtTime(freq, now);
        gain.gain.setValueAtTime(0.20, now);
        gain.gain.exponentialRampToValueAtTime(0.001, now + dur);
        osc.connect(gain); gain.connect(ac.destination);
        osc.start(now); osc.stop(now + dur + 0.02);
      }
    } catch (_) {}
  }

  function renderGames(stage) {
    const el = K().el;
    const launch = K().state.pendingGame;
    K().state.pendingGame = null;
    const rocket = launch?.item?.params || {};
    let activeGame = launch?.game || "hub";
    let rafId = 0;
    let timers = [];
    let keyHandler = null;
    let stopWorld = null, retroPage=false, session=null, clock=0, peak=0, elapsed=0;
    let sample=()=>({}), running=()=>true;
    const retro=retroList();
    const isRetro=k=>retro.some(r=>r[0]===k);
    const config=k=>K().state.data?.forge?.games?.[k] || {};
    function flush(){
      if(!session)return;
      const current=sample();
      session.save(Math.max(peak,current.score||0,current.stars||0),1,elapsed);
      elapsed=0;
    }
    function begin(){
      const forge=K().state.data?.forge||{};
      session=forgeSession(forge,activeGame,k=>localStorage.getItem("forge."+k),
        (k,v)=>localStorage.setItem("forge."+k,v),body=>{
          K().api("/kids-api/universe/progress",{method:"POST",body:{forge:body}}).then(data=>{
            if(K().state.data?.forge?.child===data.child)K().state.data.forge=data;
          }).catch(()=>{});
        },()=>localStorage.getItem("kids.jensens-world.v1"));
      peak=session.data.score;
      clock=setInterval(()=>{
        if(!document.hidden && running() && ++elapsed>=15)flush();
      },1000);
      window.addEventListener("pagehide",flush);
      window.addEventListener("kids-catalog",checkCatalog);
    }
    function checkCatalog(){
      const current=K().state.data?.forge;
      if(session && current && (session.data.child!==current.child || config(activeGame).enabled===false || session.data.epoch!==config(activeGame).epoch)){
        activeGame="hub";draw();
      }
    }
    const cleanup = () => {
      window.removeEventListener("kids-catalog",checkCatalog);
      clearInterval(clock);
      window.removeEventListener("pagehide",flush);
      flush();
      session=null;sample=()=>({});running=()=>true;
      if (stopWorld) { stopWorld(); stopWorld = null; }
      cancelAnimationFrame(rafId);
      timers.forEach((t) => clearTimeout(t));
      timers = [];
      if (keyHandler) { window.removeEventListener("keydown", keyHandler); keyHandler = null; }
    };

    function cover(key) {
      const canvas = el("canvas", {width: 600, height: 240, style: "width:100%;height:118px;border-radius:12px"});
      if (key === "jensen" || isRetro(key)) {
        canvas.width = 384;
        canvas.height = 216;
        canvas.style.cssText = "height:118px;max-width:100%;image-rendering:pixelated;border-radius:10px";
        if(isRetro(key))retroGame(key,jensenArt(),jensenFont,{},1).paint(canvas.getContext("2d"),0,true);
        else jensenView(canvas.getContext("2d"), jensenArt(), jensenFont)();
        return canvas;
      }
      createArcade(key).frame(canvas.getContext("2d"),600,240,0,true);
      return canvas;
    }

    function playArcade(key) {
      const canvas = el("canvas", {style: "width:100%;height:100%;min-height:0;touch-action:none;user-select:none"});
      const holder = el("div", {style:"flex:1;min-height:0;overflow:hidden;border-radius:18px"},canvas);
      stage.appendChild(holder);
      const ctx = canvas.getContext("2d");
      const sounds = {};
      const AC = window.AudioContext || window.webkitAudioContext;
      const audio = AC && (window._kidsAC || (window._kidsAC = new AC()));
      if (audio) for (const name of ["star","jump","boost","thump","rip","pop","win"]) {
        fetch("/kids/arc_"+name+".wav").then(r=>r.arrayBuffer())
          .then(data=>audio.decodeAudioData(data)).then(buffer=>sounds[name]=buffer).catch(()=>{});
      }
      function sound(name) {
        if (!sounds[name]) return playSfx(name==="star"?"star":"crush");
        const source=audio.createBufferSource();
        source.buffer=sounds[name];
        source.playbackRate.value=.96+Math.random()*.08;
        source.connect(audio.destination);
        source.start();
      }
      const game=createArcade(key,sound,()=>{activeGame="hub";draw()});
      sample=game.state;
      let pointer=null;
      function input(e,action) {
        const r=canvas.getBoundingClientRect();
        action((e.clientX-r.left)*1000/r.width,(e.clientY-r.top)*560/r.height);
      }
      canvas.onpointerdown=e=>{
        if(pointer!==null)return;
        pointer=e.pointerId;
        canvas.setPointerCapture(pointer);
        if(audio?.state==="suspended")audio.resume().catch(()=>{});
        input(e,game.down);
      };
      canvas.onpointermove=e=>{if(pointer===e.pointerId)input(e,game.move)};
      canvas.onlostpointercapture=canvas.onpointercancel=canvas.onpointerup=e=>{
        if(pointer===e.pointerId){pointer=null;game.up()}
      };
      function loop(now) {
        if(!canvas.isConnected)return;
        const scale=Math.min(1.5,window.devicePixelRatio||1);
        const w=Math.round(holder.clientWidth*scale),h=Math.round(holder.clientHeight*scale);
        if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h}
        if(w&&h)game.frame(ctx,w,h,now,false);
        rafId=requestAnimationFrame(loop);
      }
      rafId=requestAnimationFrame(loop);
    }

    function draw() {
      cleanup();
      stage.textContent = "";
      const panel = el("div", { class: "kids-panel" });

      if(config(activeGame).enabled===false)activeGame="hub";
      if (activeGame === "hub") {
        panel.appendChild(
          el("div", { class: "panel-head" },
            el("h2", { class: "panel-title", style: "color:#DDD6FE" }, "🎮 ASTRA-KIDS GAMES ARCADE"),
            el("button",{class:"pill-btn active",style:"margin-left:auto",onClick:()=>{retroPage=!retroPage;draw();}},retroPage?"All Games":"Retro Arcade ▶")
          )
        );
        const cards = retroPage ? retro.map(r=>({k:r[0],title:r[1],sub:r[2],c1:r[4],c2:"#100e28"})) : [
          { k: "jensen", title: "Jensen's World", sub: "Nine adventures with Digger!", c1: "#276fa1", c2: "#21184d" },
          { k: "bugatti", title: "Bugatti Rainbow", sub: "Drift, jump and race for stars!", c1: "#146cbe", c2: "#151652" },
          { k: "crusher", title: "Cardboard Crusher", sub: "Smash towers with three tools!", c1: "#bf5724", c2: "#411835" },
          { k: "monster", icon: "🛻", title: "Monster Truck Volcano!", sub: "Mega jumps, backflips & crush junk cars!", c1: "#EF4444", c2: "#7C2D12", badge: "🔥 NEW!" },
          { k: "racer",   icon: "🏎️", title: "Supercar Turbo Dash",   sub: "Steer, dodge cones & hit NITRO BOOST!",   c1: "#F59E0B", c2: "#78350F" },
          { k: "rocket",  icon: "🚀", title: "Rocket Star Collector", sub: "Fly through the cosmic nebula!",        c1: "#3B82F6", c2: "#1E1B4B" },
          { k: "memory",  icon: "🃏", title: "Cosmic Memory Match",   sub: "Flip cards & find matching pairs!",     c1: "#8B5CF6", c2: "#3B0764" },
          { k: "simon",   icon: "🎵", title: "ASTRA Glow Simon",      sub: "Watch & repeat the glowing beats!",     c1: "#EC4899", c2: "#831843" },
          { k: "bubble",  icon: "🫧", title: "Neon Bubble Pop",       sub: "Pop glowing space bubbles fast!",       c1: "#06B6D4", c2: "#164E63" },
        ];
        panel.appendChild(
          el("div", { class: "scroll-grid", style: "grid-template-columns:repeat(3,1fr);gap:14px" },
            ...cards.filter(c=>config(c.k).enabled!==false).map(c=>{
              const info=config(c.k);
              const image=K().state.data?.artworks?.find(a=>a.id===info.art);
              return {...c,title:info.title||c.title,sub:info.description||c.sub,image:image?.image_url,
                badge:info.score ? "★ "+info.score+" · "+info.badges.length+" awards" : c.badge};
            }).map((c) =>
              el("button", {
                type: "button",
                class: "media-card",
                style: `height:212px;background:linear-gradient(155deg,${c.c1},${c.c2});align-items:center;justify-content:center;text-align:center;gap:6px;position:relative`,
                onClick: () => { activeGame = c.k; draw(); },
              },
                ...(c.badge ? [el("span", { style: "position:absolute;top:10px;right:10px;background:#FDE047;color:#1E1B4B;font-weight:900;font-size:11px;padding:3px 9px;border-radius:999px" }, c.badge)] : []),
                c.image ? el("img",{src:c.image,alt:"",style:"height:110px;max-width:95%;object-fit:contain"}) : c.icon ? el("div", { style: "font-size:54px" }, c.icon) : cover(c.k),
                el("div", { style: "font-size:19px;font-weight:900" }, c.title),
                el("div", { style: "font-size:12.5px;color:rgba(255,255,255,0.88)" }, c.sub)
              )
            )
          )
        );
        stage.appendChild(panel);
        return;
      }

      begin();
      if (activeGame === "jensen" || isRetro(activeGame)) {
        const canvas = el("canvas", { "aria-label": config(activeGame).title||"Arcade", style: "display:block;aspect-ratio:16/9;width:100%;max-height:100%;user-select:none" });
        const holder = el("div", { style: "display:flex;align-items:center;justify-content:center;flex:1;min-width:0;min-height:0;overflow:hidden;background:#100f28;border-radius:16px" }, canvas);
        stage.appendChild(holder);
        const resize = () => {
          const width = Math.min(holder.clientWidth, holder.clientHeight * 16 / 9);
          canvas.style.width = width + "px";
          canvas.style.height = width * 9 / 16 + "px";
        };
        const observer = new ResizeObserver(resize);
        observer.observe(holder);
        resize();
        const exit=()=>{activeGame="hub";draw();};
        if(isRetro(activeGame)){
          const game=mountRetro(canvas,activeGame,session,exit);
          sample=()=>game.state;
          running=()=>game.state.mode==="play";
          stopWorld=()=>{observer.disconnect();game.stop();};
        }else{
          const stop=mountJensen(canvas,"/kids/",exit,"kids.jensens-world.v1",session);
          running=()=>stop.game.mode==="play";
          stopWorld=()=>{observer.disconnect();stop();};
        }
        return;
      }
      if (activeGame === "bugatti" || activeGame === "crusher") return playArcade(activeGame);
      if (activeGame === "monster") return mountMonsterStunt(panel);
      if (activeGame === "racer") return mountRacer(panel);
      if (activeGame === "rocket") return mountRocket(panel);
      if (activeGame === "memory") return mountMemory(panel);
      if (activeGame === "simon") return mountSimon(panel);
      if (activeGame === "bubble") return mountBubble(panel);
    }

    // ---- 0. BRAND-NEW EXTREME GAME: MONSTER TRUCK VOLCANO STUNT ARENA! ----
    function mountMonsterStunt(panel) {
      let truckY = 0, truckVy = 0, truckAngle = 0, flipSpin = 0, wheelRot = 0;
      let speed = 6.2, nitro = 0, score = 0, best = 0, combo = 1, comboTimer = 0, shake = 0, dist = 0, spawnCd = 40;
      let obstacles = [
        { x: 520, kind: "ramp", w: 110, h: 46, hit: false },
        { x: 760, kind: "ring", y: 128, r: 44, hit: false },
        { x: 960, kind: "junkcar", w: 94, h: 40, col: "#38BDF8", crushed: false },
      ];
      let stars = [
        { x: 640, y: 120, taken: false },
        { x: 700, y: 145, taken: false },
        { x: 760, y: 128, taken: false },
      ];
      let particles = [];
      let popups = [];
      const embers = Array.from({ length: 28 }, (_, i) => ({
        x: (i * 89) % 900, y: (i * 53) % 360, r: 1.5 + (i % 3), spd: 0.4 + (i % 4) * 0.25, ph: i,
      }));

      const scoreBadge = el("span", { class: "pill-btn amber", style: "height:34px;font-size:13px" }, "🏆 0 (Best 0)");
      const updateScore = (pts, label, col, px, py) => {
        const gain = pts * combo;
        score += gain;
        if (score > best) best = score; peak=Math.max(peak,score);
        combo = Math.min(5, combo + 1);
        comboTimer = 150;
        popups.push({ x: px, y: py, txt: `${label} +${gain}${combo > 2 ? ` (x${combo - 1}!)` : ""}`, col, life: 42 });
        scoreBadge.textContent = `🏆 ${score} (Best ${best})`;
      };

      const spawnBurst = (x, y, cols, count = 18) => {
        for (let i = 0; i < count; i++) {
          const a = Math.random() * Math.PI * 2, sp = 2.5 + Math.random() * 6.5;
          particles.push({ x, y, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp - 2.5, r: 3 + Math.random() * 6, col: cols[i % cols.length], life: 26 + Math.random() * 18 });
        }
      };

      const doJump = () => {
        if (truckY <= 6) {
          truckVy = 15.8;
          playSfx("jump");
          spawnBurst(175, 340, ["#F97316", "#FACC15", "#CBD5E1"], 14);
        } else if (flipSpin === 0) {
          doFlip();
        }
      };
      const doFlip = () => {
        if (truckY > 18 && flipSpin === 0) {
          flipSpin = 22;
          playSfx("flip");
          updateScore(80, "🌀 MEGA BACKFLIP!", "#F472B6", 200, 170);
          spawnBurst(190, 260 - truckY, ["#EC4899", "#FDE047", "#38BDF8"], 22);
        } else if (truckY <= 18) {
          truckVy = 17.2;
          flipSpin = 22;
          playSfx("flip");
          updateScore(60, "🌀 LAUNCH FLIP!", "#F472B6", 200, 210);
        }
      };
      const doNitro = () => {
        nitro = 110;
        playSfx("nitro");
        shake = 8;
        popups.push({ x: 200, y: 230 - truckY, txt: "🔥 VOLCANO NITRO!", col: "#38BDF8", life: 36 });
      };
      const reset = () => {
        truckY = 0; truckVy = 0; truckAngle = 0; flipSpin = 0; nitro = 0; score = 0; combo = 1; comboTimer = 0; shake = 0; dist = 0;
        obstacles = [
          { x: 520, kind: "ramp", w: 110, h: 46, hit: false },
          { x: 760, kind: "ring", y: 128, r: 44, hit: false },
          { x: 960, kind: "junkcar", w: 94, h: 40, col: "#38BDF8", crushed: false },
        ];
        stars = [{ x: 640, y: 120, taken: false }, { x: 720, y: 145, taken: false }];
        particles = []; popups = [];
        scoreBadge.textContent = `🏆 0 (Best ${best})`;
      };

      panel.appendChild(el("div", { class: "panel-head" },
        el("button", { type: "button", class: "pill-btn", onClick: () => { activeGame = "hub"; draw(); } }, "← All Games"),
        el("h2", { class: "panel-title", style: "color:#FCA5A5" }, "🛻 MONSTER TRUCK VOLCANO STUNT!"),
        el("div", { style: "flex:1" }),
        scoreBadge,
        el("button", { type: "button", class: "pill-btn active", onClick: reset }, "↻ Reset")
      ));

      const wrap = el("div", { class: "canvas-stage", style: "flex:1;min-height:0" });
      const canvas = el("canvas", { style: "touch-action:none" });
      wrap.appendChild(canvas);
      panel.appendChild(wrap);

      // Giant kid-friendly arcade stunt buttons (instant touchstart + click)
      const mkBtn = (label, bg, border, fn) => {
        const b = el("button", {
          type: "button", class: "pill-btn",
          style: `flex:1;height:58px;font-size:18px;font-weight:900;justify-content:center;border-radius:18px;background:${bg};border:2.5px solid ${border};touch-action:manipulation`,
        }, label);
        b.addEventListener("touchstart", (e) => { e.preventDefault(); fn(); }, { passive: false });
        b.addEventListener("mousedown", (e) => { e.preventDefault(); fn(); });
        return b;
      };
      panel.appendChild(el("div", { style: "display:flex;gap:12px;flex-shrink:0" },
        mkBtn("🚀 MEGA JUMP!", "linear-gradient(135deg,#22C55E,#15803D)", "#86EFAC", doJump),
        mkBtn("🌀 BACKFLIP!", "linear-gradient(135deg,#EC4899,#9D174D)", "#F9A8D4", doFlip),
        mkBtn("🔥 VOLCANO NITRO!", "linear-gradient(135deg,#F97316,#B91C1C)", "#FEF08A", doNitro)
      ));
      stage.appendChild(panel);

      canvas.addEventListener("touchstart", (e) => { e.preventDefault(); doJump(); }, { passive: false });
      canvas.addEventListener("mousedown", () => doJump());
      keyHandler = (e) => {
        if (e.code === "Space" || e.code === "ArrowUp") { e.preventDefault(); doJump(); }
        else if (e.code === "KeyF" || e.code === "ArrowLeft") doFlip();
        else if (e.code === "ArrowRight" || e.code === "ShiftLeft") doNitro();
      };
      window.addEventListener("keydown", keyHandler);

      const loop = () => {
        const w = canvas.clientWidth || 840, h = canvas.clientHeight || 390;
        if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
        const ctx = canvas.getContext("2d");
        const groundY = h - 62;
        const truckX = Math.min(200, w * 0.24);

        const curSpd = (nitro > 0 ? 11.4 : speed) + Math.min(3, score / 900);
        if (nitro > 0) nitro--;
        if (comboTimer > 0) { comboTimer--; if (comboTimer === 0) combo = 1; }
        if (shake > 0) shake *= 0.86;
        dist += curSpd;
        wheelRot += curSpd * 0.055;

        // Truck physics
        truckY += truckVy;
        if (truckY > 0 || truckVy > 0) {
          truckVy -= 0.72;
          if (flipSpin > 0) {
            truckAngle -= (Math.PI * 2) / 22;
            flipSpin--;
          } else {
            truckAngle += (Math.max(-0.35, Math.min(0.28, -truckVy * 0.025)) - truckAngle) * 0.14;
          }
        }
        if (truckY <= 0) {
          if (truckVy < -9) {
            shake = 7;
            spawnBurst(truckX, groundY, ["#D97706", "#FDE047", "#92400E"], 12);
          }
          truckY = 0; truckVy = 0; flipSpin = 0;
          truckAngle += (0 - truckAngle) * 0.28;
        }

        // Spawn ramps, fire rings, junk cars, and star arcs
        spawnCd -= curSpd * 0.16;
        if (spawnCd <= 0) {
          spawnCd = 38 + Math.random() * 26;
          const r = Math.random();
          if (r < 0.34) {
            obstacles.push({ x: w + 80, kind: "ramp", w: 112, h: 48, hit: false });
            obstacles.push({ x: w + 310, kind: "ring", y: 120 + Math.random() * 50, r: 44, hit: false });
            for (let s = 0; s < 3; s++) stars.push({ x: w + 220 + s * 56, y: 105 + Math.sin(s * 1.1) * 40, taken: false });
          } else if (r < 0.72) {
            const cols = ["#38BDF8", "#A855F7", "#22C55E", "#FACC15", "#EC4899"];
            obstacles.push({ x: w + 80, kind: "junkcar", w: 94, h: 40, col: cols[Math.floor(Math.random() * cols.length)], crushed: false });
            stars.push({ x: w + 125, y: 95, taken: false });
          } else {
            obstacles.push({ x: w + 80, kind: "dino", w: 90, h: 66, hit: false });
            stars.push({ x: w + 120, y: 140, taken: false });
          }
        }

        // Collisions
        for (const o of obstacles) {
          o.x -= curSpd;
          if (o.kind === "ramp" && !o.hit && Math.abs(o.x + o.w * 0.5 - truckX) < 58 && truckY < 36) {
            o.hit = true;
            truckVy = 18.8;
            playSfx("jump");
            updateScore(25, "🚀 MEGA RAMP!", "#38BDF8", truckX + 20, groundY - 85);
            spawnBurst(truckX, groundY - 12, ["#38BDF8", "#FEF08A", "#F97316"], 16);
          } else if (o.kind === "ring" && !o.hit && Math.abs(o.x - truckX) < 52 && Math.abs((groundY - o.y) - (groundY - 46 - truckY)) < 68) {
            o.hit = true;
            playSfx("flip");
            updateScore(50, "🔥 RING OF FIRE!", "#FACC15", o.x, groundY - o.y - 30);
            spawnBurst(o.x, groundY - o.y, ["#EF4444", "#F97316", "#FEF08A"], 24);
          } else if (o.kind === "junkcar" && !o.crushed && Math.abs(o.x + o.w * 0.5 - truckX) < 62 && truckY < 56) {
            o.crushed = true;
            shake = 12;
            truckVy = Math.max(truckVy, 8.5);
            playSfx("crush");
            updateScore(35, "💥 MONSTER CRUSH!", "#FB923C", o.x + 30, groundY - 60);
            spawnBurst(o.x + 45, groundY - 18, [o.col, "#F97316", "#FEF08A", "#94A3B8"], 26);
          } else if (o.kind === "dino" && !o.hit && Math.abs(o.x + 40 - truckX) < 52 && truckY > 38) {
            o.hit = true;
            playSfx("tone", 820, 0.14);
            updateScore(40, "🦖 DINO LEAP!", "#4ADE80", o.x + 30, groundY - 110);
          }
        }
        obstacles = obstacles.filter((o) => o.x > -180);

        for (const st of stars) {
          st.x -= curSpd;
          if (!st.taken && Math.abs(st.x - truckX) < 54 && Math.abs((groundY - st.y) - (groundY - 46 - truckY)) < 64) {
            st.taken = true;
            playSfx("tone", 880, 0.12);
            updateScore(15, "⭐ STAR!", "#FDE047", st.x, groundY - st.y - 20);
            spawnBurst(st.x, groundY - st.y, ["#FDE047", "#FFFFFF"], 10);
          }
        }
        stars = stars.filter((s) => !s.taken && s.x > -60);

        if (nitro > 0 && Math.random() < 0.75) {
          particles.push({ x: truckX - 58, y: groundY - 40 - truckY, vx: -5 - Math.random() * 4, vy: (Math.random() - 0.5) * 2.5, r: 6 + Math.random() * 6, col: Math.random() < 0.5 ? "#38BDF8" : "#F97316", life: 16 });
        }
        particles = particles.filter((p) => { p.x += p.vx; p.y += p.vy; p.vy += 0.24; p.life--; return p.life > 0; });
        popups = popups.filter((p) => { p.y -= 1.6; p.life--; return p.life > 0; });

        // ---- RENDER VOLCANO STUNT ARENA ----
        ctx.save();
        if (shake > 0.6) ctx.translate((Math.random() - 0.5) * shake, (Math.random() - 0.5) * shake);

        // Twilight volcanic sky
        const sky = ctx.createLinearGradient(0, 0, 0, groundY);
        sky.addColorStop(0, "#090821"); sky.addColorStop(0.55, "#3B0764"); sky.addColorStop(1, "#9A3412");
        ctx.fillStyle = sky; ctx.fillRect(0, 0, w, h);

        // Glowing crescent moon
        ctx.fillStyle = "#FEF3C7"; ctx.beginPath(); ctx.arc(w * 0.84, 58, 30, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = "#1E1148"; ctx.beginPath(); ctx.arc(w * 0.84 + 10, 50, 26, 0, Math.PI * 2); ctx.fill();

        // Parallax erupting volcano
        const vx = ((w * 0.68 - (dist * 0.08) % (w + 360)) + (w + 360)) % (w + 360) - 180;
        const lavaGlow = ctx.createRadialGradient(vx, groundY - 190, 8, vx, groundY - 190, 120);
        lavaGlow.addColorStop(0, "rgba(251,146,60,0.85)"); lavaGlow.addColorStop(1, "rgba(251,146,60,0)");
        ctx.fillStyle = lavaGlow; ctx.beginPath(); ctx.arc(vx, groundY - 190, 120, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = "#1E1B4B";
        ctx.beginPath(); ctx.moveTo(vx - 190, groundY); ctx.lineTo(vx - 34, groundY - 185); ctx.lineTo(vx + 34, groundY - 185); ctx.lineTo(vx + 190, groundY); ctx.closePath(); ctx.fill();
        // Glowing lava rivers down volcano
        ctx.strokeStyle = "#F97316"; ctx.lineWidth = 6;
        ctx.beginPath(); ctx.moveTo(vx - 10, groundY - 184); ctx.quadraticCurveTo(vx - 40, groundY - 110, vx - 25, groundY - 40); ctx.stroke();
        ctx.strokeStyle = "#FACC15"; ctx.lineWidth = 3; ctx.stroke();

        // Floating magma embers
        for (const em of embers) {
          em.y -= em.spd; em.x -= curSpd * 0.2;
          if (em.y < 0) em.y = groundY;
          if (em.x < 0) em.x = w;
          ctx.fillStyle = em.ph % 2 ? "#FACC15" : "#FB923C";
          ctx.beginPath(); ctx.arc(em.x, em.y, em.r, 0, Math.PI * 2); ctx.fill();
        }

        // Stadium arena dirt floor + scrolling speed stripes
        const dg = ctx.createLinearGradient(0, groundY, 0, h);
        dg.addColorStop(0, "#78350F"); dg.addColorStop(1, "#451A03");
        ctx.fillStyle = dg; ctx.fillRect(0, groundY, w, h - groundY);
        ctx.fillStyle = "#F59E0B"; ctx.fillRect(0, groundY, w, 5);
        ctx.fillStyle = "rgba(254,240,138,0.22)";
        for (let gx = -(dist % 90); gx < w; gx += 90) ctx.fillRect(gx, groundY + 18, 42, 6);

        // Obstacles
        for (const o of obstacles) {
          if (o.kind === "ramp") {
            const rg = ctx.createLinearGradient(o.x, groundY - o.h, o.x + o.w, groundY);
            rg.addColorStop(0, "#38BDF8"); rg.addColorStop(1, "#1D4ED8");
            ctx.fillStyle = rg;
            ctx.beginPath(); ctx.moveTo(o.x, groundY); ctx.lineTo(o.x + o.w, groundY - o.h); ctx.lineTo(o.x + o.w, groundY); ctx.closePath(); ctx.fill();
            ctx.strokeStyle = "#FEF08A"; ctx.lineWidth = 3; ctx.stroke();
          } else if (o.kind === "ring") {
            ctx.save(); ctx.translate(o.x, groundY - o.y);
            ctx.strokeStyle = o.hit ? "#4ADE80" : "#F97316"; ctx.lineWidth = 9;
            ctx.beginPath(); ctx.ellipse(0, 0, 18, o.r, 0, 0, Math.PI * 2); ctx.stroke();
            ctx.strokeStyle = "#FEF08A"; ctx.lineWidth = 3;
            ctx.beginPath(); ctx.ellipse(0, 0, 18, o.r - 4, 0, 0, Math.PI * 2); ctx.stroke();
            ctx.restore();
          } else if (o.kind === "junkcar") {
            const ch = o.crushed ? 14 : o.h;
            ctx.fillStyle = o.col; ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 2;
            ctx.fillRect(o.x, groundY - ch, o.w, ch - 6); ctx.strokeRect(o.x, groundY - ch, o.w, ch - 6);
            if (!o.crushed) {
              ctx.fillStyle = "#0F172A"; ctx.fillRect(o.x + 20, groundY - ch - 14, o.w - 40, 14);
              ctx.fillStyle = "#0F172A"; ctx.beginPath(); ctx.arc(o.x + 20, groundY - 8, 12, 0, Math.PI * 2); ctx.arc(o.x + o.w - 20, groundY - 8, 12, 0, Math.PI * 2); ctx.fill();
            }
          } else if (o.kind === "dino") {
            ctx.fillStyle = "#E2E8F0"; ctx.strokeStyle = "#475569"; ctx.lineWidth = 2.5;
            ctx.beginPath(); ctx.arc(o.x + 42, groundY - 36, 30, Math.PI * 0.85, Math.PI * 2.15); ctx.lineTo(o.x + 80, groundY); ctx.lineTo(o.x + 12, groundY); ctx.closePath(); ctx.fill(); ctx.stroke();
            ctx.fillStyle = "#0F172A"; ctx.beginPath(); ctx.arc(o.x + 54, groundY - 40, 8, 0, Math.PI * 2); ctx.fill();
          }
        }

        // Floating stars
        for (const st of stars) drawStar(ctx, st.x, groundY - st.y, 18, "#FACC15", "#FFFFFF");

        // MONSTER TRUCK (with suspension, flames & giant treaded wheels!)
        ctx.save();
        ctx.translate(truckX, groundY - 48 - truckY);
        ctx.rotate(truckAngle);

        // Underglow aura
        ctx.fillStyle = nitro > 0 ? "rgba(56,189,248,0.45)" : "rgba(236,72,153,0.32)";
        ctx.beginPath(); ctx.ellipse(0, 32, 74, 14, 0, 0, Math.PI * 2); ctx.fill();

        // Exhaust flame
        const fl = (nitro > 0 ? 78 : 30) + Math.random() * 18;
        ctx.fillStyle = nitro > 0 ? "#38BDF8" : "#F97316";
        ctx.beginPath(); ctx.moveTo(-64, -6); ctx.lineTo(-64 - fl, 2); ctx.lineTo(-64, 10); ctx.closePath(); ctx.fill();
        ctx.fillStyle = "#FEF08A";
        ctx.beginPath(); ctx.moveTo(-64, -2); ctx.lineTo(-64 - fl * 0.55, 2); ctx.lineTo(-64, 6); ctx.closePath(); ctx.fill();

        // Suspension springs
        ctx.strokeStyle = "#FACC15"; ctx.lineWidth = 4;
        ctx.beginPath(); ctx.moveTo(-38, 0); ctx.lineTo(-42, 22); ctx.moveTo(38, 0); ctx.lineTo(42, 22); ctx.stroke();

        // Monster Truck Body
        const bodyG = ctx.createLinearGradient(0, -48, 0, 8);
        bodyG.addColorStop(0, "#FF6B6B"); bodyG.addColorStop(0.5, "#EF4444"); bodyG.addColorStop(1, "#7F1D1D");
        ctx.fillStyle = bodyG; ctx.strokeStyle = "#FEF08A"; ctx.lineWidth = 2.5;
        ctx.beginPath();
        ctx.moveTo(-64, 6); ctx.lineTo(-64, -20); ctx.lineTo(-30, -22); ctx.lineTo(-16, -48);
        ctx.lineTo(28, -48); ctx.lineTo(44, -20); ctx.lineTo(68, -14); ctx.lineTo(68, 6); ctx.closePath();
        ctx.fill(); ctx.stroke();
        // Flames decal on door
        ctx.fillStyle = "#FACC15";
        ctx.beginPath(); ctx.moveTo(58, -8); ctx.quadraticCurveTo(22, -20, -4, -6); ctx.quadraticCurveTo(18, 0, -28, -10); ctx.lineTo(54, 4); ctx.closePath(); ctx.fill();
        // Tinted windshield
        ctx.fillStyle = "#38BDF8"; ctx.beginPath(); ctx.moveTo(-10, -22); ctx.lineTo(-2, -42); ctx.lineTo(24, -42); ctx.lineTo(36, -22); ctx.closePath(); ctx.fill();

        // Giant Spinning Treaded Monster Wheels!
        for (const wx of [-42, 42]) {
          ctx.save(); ctx.translate(wx, 24); ctx.rotate(wheelRot);
          ctx.fillStyle = "#090D16"; ctx.beginPath(); ctx.arc(0, 0, 26, 0, Math.PI * 2); ctx.fill();
          ctx.strokeStyle = "#475569"; ctx.lineWidth = 5; ctx.setLineDash([7, 5]);
          ctx.beginPath(); ctx.arc(0, 0, 24, 0, Math.PI * 2); ctx.stroke(); ctx.setLineDash([]);
          ctx.fillStyle = "#FACC15"; ctx.beginPath(); ctx.arc(0, 0, 12, 0, Math.PI * 2); ctx.fill();
          ctx.fillStyle = "#EF4444"; ctx.beginPath(); ctx.arc(0, 0, 5, 0, Math.PI * 2); ctx.fill();
          ctx.restore();
        }
        ctx.restore();

        // Particles & Popups
        for (const p of particles) {
          ctx.globalAlpha = Math.min(1, p.life / 20);
          ctx.fillStyle = p.col; ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2); ctx.fill();
        }
        ctx.globalAlpha = 1;
        ctx.font = "900 20px system-ui"; ctx.textAlign = "center";
        for (const p of popups) {
          ctx.fillStyle = "#000000"; ctx.fillText(p.txt, p.x + 2, p.y + 2);
          ctx.fillStyle = p.col; ctx.fillText(p.txt, p.x, p.y);
        }
        ctx.restore();

        rafId = requestAnimationFrame(loop);
      };
      rafId = requestAnimationFrame(loop);
    }

    // ---- 1. SUPERCAR TURBO DASH (FIXED iPad Touch/Drag + Giant Steering Controls!) ----
    function mountRacer(panel) {
      let lane = 1, carX = 0.5, roadOff = 0, score = 0, best = 0, turbo = 0, bounce = 0, tick = 0, dragging = false;
      let items = [
        { lane: 0, y: 120, kind: "cone" },
        { lane: 1, y: 210, kind: "star" },
        { lane: 2, y: 80, kind: "turbo" },
      ];
      let popups = [];
      const scoreBadge = el("span", { class: "pill-btn amber", style: "height:34px;font-size:13px" }, "★ 0 (Best 0)");
      const reset = () => {
        lane = 1; carX = 0.5; score = 0; turbo = 0; bounce = 0; popups = [];
        items = [{ lane: 0, y: 120, kind: "cone" }, { lane: 1, y: 210, kind: "star" }, { lane: 2, y: 80, kind: "turbo" }];
        scoreBadge.textContent = `★ 0 (Best ${best})`;
      };
      const steerLeft = () => { lane = Math.max(0, lane - 1); playSfx("tone", 420, 0.06); };
      const steerRight = () => { lane = Math.min(2, lane + 1); playSfx("tone", 520, 0.06); };
      const triggerTurbo = () => { turbo = Math.max(turbo, 110); playSfx("nitro"); popups.push({ x: (canvas.width || 800) * 0.5, y: (canvas.height || 400) - 110, txt: "🔥 NITRO BOOST!", col: "#38BDF8", life: 32 }); };

      panel.appendChild(el("div", { class: "panel-head" },
        el("button", { type: "button", class: "pill-btn", onClick: () => { activeGame = "hub"; draw(); } }, "← All Games"),
        el("h2", { class: "panel-title", style: "color:#FDE047" }, "🏎️ SUPERCAR TURBO DASH"),
        el("div", { style: "flex:1" }),
        scoreBadge,
        el("button", { type: "button", class: "pill-btn active", onClick: reset }, "↻ Reset")
      ));

      const wrap = el("div", { class: "canvas-stage", style: "flex:1;min-height:0" });
      const canvas = el("canvas", { style: "touch-action:none" });
      wrap.appendChild(canvas);
      panel.appendChild(wrap);

      // Big responsive iPad steering controls right beneath the road!
      const mkSteer = (label, bg, border, fn) => {
        const b = el("button", {
          type: "button", class: "pill-btn",
          style: `flex:1;height:58px;font-size:19px;font-weight:900;justify-content:center;border-radius:18px;background:${bg};border:2.5px solid ${border};touch-action:manipulation`,
        }, label);
        b.addEventListener("touchstart", (e) => { e.preventDefault(); fn(); }, { passive: false });
        b.addEventListener("mousedown", (e) => { e.preventDefault(); fn(); });
        return b;
      };
      panel.appendChild(el("div", { style: "display:flex;gap:12px;flex-shrink:0" },
        mkSteer("⬅️ STEER LEFT", "linear-gradient(135deg,#2563EB,#1E3A8A)", "#93C5FD", steerLeft),
        mkSteer("🔥 NITRO BOOST", "linear-gradient(135deg,#F97316,#B45309)", "#FEF08A", triggerTurbo),
        mkSteer("STEER RIGHT ➡️", "linear-gradient(135deg,#2563EB,#1E3A8A)", "#93C5FD", steerRight)
      ));
      stage.appendChild(panel);

      // Direct touch/drag steering directly on the road canvas (works on ALL iPadOS versions!)
      const steerToClientX = (clientX) => {
        const rect = canvas.getBoundingClientRect();
        const rel = (clientX - rect.left) / Math.max(1, rect.width);
        lane = rel < 0.36 ? 0 : rel > 0.64 ? 2 : 1;
      };
      canvas.addEventListener("touchstart", (e) => { e.preventDefault(); if (e.touches[0]) steerToClientX(e.touches[0].clientX); }, { passive: false });
      canvas.addEventListener("touchmove", (e) => { e.preventDefault(); if (e.touches[0]) steerToClientX(e.touches[0].clientX); }, { passive: false });
      canvas.addEventListener("mousedown", (e) => { dragging = true; steerToClientX(e.clientX); });
      canvas.addEventListener("mousemove", (e) => { if (dragging) steerToClientX(e.clientX); });
      canvas.addEventListener("mouseup", () => { dragging = false; });
      canvas.addEventListener("mouseleave", () => { dragging = false; });

      keyHandler = (e) => {
        if (e.code === "ArrowLeft") steerLeft();
        else if (e.code === "ArrowRight") steerRight();
        else if (e.code === "Space" || e.code === "ArrowUp") triggerTurbo();
      };
      window.addEventListener("keydown", keyHandler);

      const loop = () => {
        const w = canvas.clientWidth || 800, h = canvas.clientHeight || 390;
        if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
        const ctx = canvas.getContext("2d");
        const spd = turbo > 0 ? 9.8 : 5.8;
        roadOff = (roadOff + spd) % 72;
        if (turbo > 0) turbo--;
        if (bounce > 0) bounce--;
        const targetX = (lane + 0.5) / 3;
        const steerTilt = (targetX - carX) * 1.1;
        carX += (targetX - carX) * 0.28;
        tick++;
        if (tick >= (turbo > 0 ? 22 : 34)) {
          tick = 0;
          const r = Math.random();
          items.push({ lane: Math.floor(Math.random() * 3), y: -40, kind: r < 0.55 ? "star" : r < 0.76 ? "turbo" : "cone" });
        }
        const roadL = w * 0.14, roadW = w * 0.72, carY = h - 78;
        const kept = [];
        for (const it of items) {
          it.y += spd;
          if (Math.abs(it.y - carY) < 46 && it.lane === lane) {
            const px = roadL + ((it.lane + 0.5) / 3) * roadW;
            if (it.kind === "star") { score += 10; popups.push({ x: px, y: carY - 28, txt: "+10", col: "#FDE047", life: 28 }); playSfx("tone", 660, 0.12); }
            else if (it.kind === "turbo") { score += 25; turbo = 130; popups.push({ x: px, y: carY - 28, txt: "TURBO +25!", col: "#38BDF8", life: 36 }); playSfx("nitro"); }
            else { bounce = 24; popups.push({ x: px, y: carY - 28, txt: "BONK!", col: "#FB923C", life: 28 }); playSfx("crush"); }
            if (score > best) best = score; peak=Math.max(peak,score);
            scoreBadge.textContent = `★ ${score} (Best ${best})`;
            continue;
          }
          if (it.y < h + 50) kept.push(it);
        }
        items = kept;
        popups = popups.filter((p) => { p.y -= 1.8; p.life--; return p.life > 0; });

        // Grass + Trees
        const gg = ctx.createLinearGradient(0, 0, 0, h);
        gg.addColorStop(0, "#052E16"); gg.addColorStop(1, "#14532D");
        ctx.fillStyle = gg; ctx.fillRect(0, 0, w, h);
        for (let ty = roadOff - 72; ty < h + 72; ty += 72) {
          for (const sx of [roadL * 0.5, w - roadL * 0.5]) {
            ctx.fillStyle = "#064E3B"; ctx.beginPath(); ctx.arc(sx, ty, 22, 0, Math.PI * 2); ctx.fill();
            ctx.fillStyle = "#16A34A"; ctx.beginPath(); ctx.arc(sx - 6, ty - 5, 13, 0, Math.PI * 2); ctx.fill();
          }
        }
        // Asphalt road
        const rg = ctx.createLinearGradient(roadL, 0, roadL + roadW, 0);
        rg.addColorStop(0, "#1E293B"); rg.addColorStop(0.5, "#334155"); rg.addColorStop(1, "#1E293B");
        ctx.fillStyle = rg; ctx.fillRect(roadL, 0, roadW, h);
        for (let cy = roadOff - 72; cy < h + 72; cy += 72) {
          ctx.fillStyle = "#EF4444"; ctx.fillRect(roadL - 10, cy, 10, 36); ctx.fillRect(roadL + roadW, cy, 10, 36);
          ctx.fillStyle = "#FFFFFF"; ctx.fillRect(roadL - 10, cy + 36, 10, 36); ctx.fillRect(roadL + roadW, cy + 36, 10, 36);
        }
        ctx.fillStyle = "rgba(250,204,21,0.85)";
        for (let l = 1; l <= 2; l++) {
          const lx = roadL + (roadW * l) / 3;
          for (let dy = roadOff - 72; dy < h + 72; dy += 72) ctx.fillRect(lx - 4, dy, 8, 36);
        }
        // Items
        for (const it of items) {
          const ix = roadL + ((it.lane + 0.5) / 3) * roadW;
          if (it.kind === "cone") {
            ctx.fillStyle = "#7C2D12"; ctx.fillRect(ix - 22, it.y + 12, 44, 10);
            ctx.fillStyle = "#F97316"; ctx.beginPath(); ctx.moveTo(ix, it.y - 24); ctx.lineTo(ix + 20, it.y + 16); ctx.lineTo(ix - 20, it.y + 16); ctx.closePath(); ctx.fill();
            ctx.fillStyle = "#FFFFFF"; ctx.beginPath(); ctx.moveTo(ix - 9, it.y - 6); ctx.lineTo(ix + 9, it.y - 6); ctx.lineTo(ix + 13, it.y + 4); ctx.lineTo(ix - 13, it.y + 4); ctx.closePath(); ctx.fill();
          } else if (it.kind === "star") {
            drawStar(ctx, ix, it.y, 22, "#FACC15", "#FFFFFF");
          } else {
            ctx.fillStyle = "#0EA5E9"; ctx.strokeStyle = "#E0F2FE"; ctx.lineWidth = 3;
            ctx.beginPath(); ctx.roundRect(ix - 30, it.y - 18, 60, 36, 10); ctx.fill(); ctx.stroke();
            ctx.fillStyle = "#FEF08A"; ctx.beginPath(); ctx.moveTo(ix, it.y - 12); ctx.lineTo(ix + 14, it.y + 4); ctx.lineTo(ix - 14, it.y + 4); ctx.closePath(); ctx.fill();
          }
        }
        // Sleek Hypercar (tilts smoothly as you steer!)
        const px = roadL + carX * roadW + (bounce > 0 ? Math.sin(bounce * 1.4) * 8 : 0);
        ctx.save(); ctx.translate(px, carY); ctx.rotate(steerTilt);
        ctx.fillStyle = "rgba(0,0,0,0.45)"; ctx.beginPath(); ctx.ellipse(0, 6, 36, 52, 0, 0, Math.PI * 2); ctx.fill();
        if (turbo > 0) {
          const fl = 44 + Math.random() * 24;
          ctx.fillStyle = "#38BDF8"; ctx.beginPath(); ctx.moveTo(-14, 44); ctx.lineTo(0, 44 + fl); ctx.lineTo(14, 44); ctx.closePath(); ctx.fill();
          ctx.fillStyle = "#FFFFFF"; ctx.beginPath(); ctx.moveTo(-6, 44); ctx.lineTo(0, 44 + fl * 0.55); ctx.lineTo(6, 44); ctx.closePath(); ctx.fill();
        }
        const cg = ctx.createLinearGradient(-28, -48, 28, 48);
        cg.addColorStop(0, turbo > 0 ? "#7DD3FC" : "#FEF08A"); cg.addColorStop(0.5, turbo > 0 ? "#0284C7" : "#FACC15"); cg.addColorStop(1, turbo > 0 ? "#1D4ED8" : "#B45309");
        ctx.fillStyle = cg; ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 2.5;
        ctx.beginPath(); ctx.roundRect(-28, -48, 56, 94, 18); ctx.fill(); ctx.stroke();
        ctx.fillStyle = "#0F172A"; ctx.beginPath(); ctx.roundRect(-18, -22, 36, 34, 9); ctx.fill();
        ctx.fillStyle = "#FEF9C3"; ctx.fillRect(-20, -48, 12, 8); ctx.fillRect(8, -48, 12, 8);
        ctx.fillStyle = "#EF4444"; ctx.fillRect(-22, 38, 44, 6);
        ctx.restore();

        ctx.font = "900 20px system-ui"; ctx.textAlign = "center";
        for (const p of popups) { ctx.fillStyle = p.col; ctx.fillText(p.txt, p.x, p.y); }
        rafId = requestAnimationFrame(loop);
      };
      rafId = requestAnimationFrame(loop);
    }

    // ---- 2. ROCKET STAR COLLECTOR (HORIZONTAL SIDE-SCROLLING SPACE FLIGHT!) ----
    function mountRocket(panel) {
      let rx = 140, ry = 220, tx = 140, ty = 220, score = 0, best = 0, tick = 0, objs = [], bursts = [], dragging = false;
      const badge = el("span", { class: "pill-btn active", style: "height:34px;font-size:13px" }, "★ 0 (Best 0)");
      panel.appendChild(el("div", { class: "panel-head" },
        el("button", { type: "button", class: "pill-btn", onClick: () => { activeGame = "hub"; draw(); } }, "← All Games"),
        el("h2", { class: "panel-title", style: "color:#93C5FD" }, "🚀 ROCKET STAR COLLECTOR"),
        el("div", { style: "flex:1" }),
        badge
      ));
      const wrap = el("div", { class: "canvas-stage", style: "background:url('/kids/kids_space_bg.jpg') center/cover no-repeat" });
      const canvas = el("canvas", { style: "touch-action:none" });
      wrap.appendChild(canvas);
      panel.appendChild(wrap);
      stage.appendChild(panel);

      const moveTo = (cx, cy) => {
        const r = canvas.getBoundingClientRect();
        tx = Math.max(40, Math.min(r.width - 40, cx - r.left));
        ty = Math.max(36, Math.min(r.height - 36, cy - r.top));
      };
      canvas.addEventListener("touchstart", (e) => { e.preventDefault(); if (e.touches[0]) moveTo(e.touches[0].clientX, e.touches[0].clientY); }, { passive: false });
      canvas.addEventListener("touchmove", (e) => { e.preventDefault(); if (e.touches[0]) moveTo(e.touches[0].clientX, e.touches[0].clientY); }, { passive: false });
      canvas.addEventListener("mousedown", (e) => { dragging = true; moveTo(e.clientX, e.clientY); });
      canvas.addEventListener("mousemove", (e) => { if (dragging) moveTo(e.clientX, e.clientY); });
      canvas.addEventListener("mouseup", () => { dragging = false; });
      canvas.addEventListener("mouseleave", () => { dragging = false; });

      const loop = () => {
        const w = canvas.clientWidth || 800, h = canvas.clientHeight || 460;
        if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
        const ctx = canvas.getContext("2d");
        ctx.clearRect(0, 0, w, h);
        tick++;
        rx += (tx - rx) * 0.20;
        ry += (ty - ry) * 0.20;
        const tilt = Math.max(-0.32, Math.min(0.32, (ty - ry) * 0.008));

        if (tick % 26 === 0) {
          const r = Math.random();
          objs.push({ x: w + 36, y: 40 + Math.random() * (h - 80), spd: 3.6 + Math.random() * 2.5, kind: r < 0.60 ? "star" : r < 0.80 ? "rainbow" : "rock" });
        }
        // Horizontal warp speed stars
        ctx.fillStyle = "rgba(255,255,255,0.85)";
        for (let s = 0; s < 28; s++) {
          const sx = (((s * 137) - tick * (2.2 + (s % 3))) % w + w) % w;
          const sy = (s * 67) % Math.max(10, h);
          ctx.beginPath(); ctx.arc(sx, sy, (s % 2) + 1.2, 0, Math.PI * 2); ctx.fill();
        }
        objs = objs.filter((o) => {
          o.x -= o.spd;
          if (Math.hypot(o.x - rx, o.y - ry) < 46) {
            if (o.kind === "star") { score += 10; playSfx("tone", 680, 0.10); bursts.push({ x: o.x, y: o.y, txt: "+10 ★", col: "#FDE047", life: 26 }); }
            else if (o.kind === "rainbow") { score += 30; playSfx("tone", 980, 0.16); bursts.push({ x: o.x, y: o.y, txt: "RAINBOW +30!", col: "#38BDF8", life: 32 }); }
            else { playSfx("crush"); bursts.push({ x: o.x, y: o.y, txt: "BOOP!", col: "#C4B5FD", life: 24 }); }
            if (score > best) best = score; peak=Math.max(peak,score);
            badge.textContent = `★ ${score} (Best ${best})`;
            return false;
          }
          if (o.kind === "star") {
            drawStar(ctx, o.x, o.y, 20, "#FACC15", "#FEF9C3");
          } else if (o.kind === "rainbow") {
            ctx.fillStyle = "rgba(236,72,153,0.34)"; ctx.beginPath(); ctx.arc(o.x, o.y, 32, 0, Math.PI * 2); ctx.fill();
            drawStar(ctx, o.x, o.y, 24, "#38BDF8", "#F472B6");
          } else {
            ctx.fillStyle = "#7C3AED"; ctx.strokeStyle = "#C4B5FD"; ctx.lineWidth = 2.5;
            ctx.beginPath(); ctx.arc(o.x, o.y, 22, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
            ctx.fillStyle = "#FFF"; ctx.beginPath(); ctx.arc(o.x - 6, o.y - 4, 4, 0, Math.PI * 2); ctx.arc(o.x + 6, o.y - 4, 4, 0, Math.PI * 2); ctx.fill();
            ctx.fillStyle = "#0F172A"; ctx.beginPath(); ctx.arc(o.x - 5, o.y - 4, 2, 0, Math.PI * 2); ctx.arc(o.x + 7, o.y - 4, 2, 0, Math.PI * 2); ctx.fill();
          }
          return o.x > -45;
        });

        // 3D Metallic Horizontal Starship pointing right!
        const s = 32, fl = 24 + (tick % 8) * 3.5;
        ctx.save(); ctx.translate(rx, ry); ctx.rotate(tilt);
        const fg = ctx.createLinearGradient(-s * 0.6, 0, -s * 0.6 - fl * 1.4, 0);
        fg.addColorStop(0, "#FFF"); fg.addColorStop(0.3, "#FDE047"); fg.addColorStop(0.7, "#F97316"); fg.addColorStop(1, "rgba(239,68,68,0)");
        ctx.fillStyle = fg; ctx.beginPath(); ctx.moveTo(-s * 0.6, -s * 0.3); ctx.lineTo(-s * 0.6 - fl * 1.35, 0); ctx.lineTo(-s * 0.6, s * 0.3); ctx.closePath(); ctx.fill();
        ctx.fillStyle = rocket.accent || "#EF4444";
        ctx.beginPath(); ctx.moveTo(-s * 0.25, -s * 0.32); ctx.lineTo(-s * 0.75, -s * 0.78); ctx.lineTo(-s * 0.6, -s * 0.22); ctx.closePath(); ctx.fill();
        ctx.beginPath(); ctx.moveTo(-s * 0.25, s * 0.32); ctx.lineTo(-s * 0.75, s * 0.78); ctx.lineTo(-s * 0.6, s * 0.22); ctx.closePath(); ctx.fill();
        const hg = ctx.createLinearGradient(0, -s * 0.45, 0, s * 0.45);
        hg.addColorStop(0, "#FFF"); hg.addColorStop(0.35, rocket.body || "#E2E8F0"); hg.addColorStop(0.8, "#94A3B8"); hg.addColorStop(1, "#475569");
        ctx.fillStyle = hg; ctx.beginPath(); ctx.moveTo(s, 0); ctx.quadraticCurveTo(s * 0.38, -s * 0.5, -s * 0.58, -s * 0.38); ctx.lineTo(-s * 0.58, s * 0.38); ctx.quadraticCurveTo(s * 0.38, s * 0.5, s, 0); ctx.closePath(); ctx.fill();
        ctx.fillStyle = rocket.accent || "#EF4444"; ctx.beginPath(); ctx.moveTo(s, 0); ctx.lineTo(s * 0.4, -s * 0.3); ctx.lineTo(s * 0.4, s * 0.3); ctx.closePath(); ctx.fill();
        ctx.fillStyle = "#38BDF8"; ctx.strokeStyle = "#CBD5E1"; ctx.lineWidth = 3; ctx.beginPath(); ctx.arc(s * 0.05, 0, s * 0.22, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
        ctx.restore();

        bursts = bursts.filter((b) => { b.y -= 1.6; b.life--; return b.life > 0; });
        ctx.font = "900 18px system-ui"; ctx.textAlign = "center";
        for (const b of bursts) { ctx.fillStyle = b.col; ctx.fillText(b.txt, b.x, b.y); }
        rafId = requestAnimationFrame(loop);
      };
      rafId = requestAnimationFrame(loop);
    }

    // ---- 3. COSMIC MEMORY MATCH (FIXED GRID MOUNT + DIFFICULTY MODES!) ----
    function mountMemory(panel) {
      const pool = ["🚀","🦖","🏎️","🪐","🤖","⭐","🌈","🛸"];
      let pairs = 6, deck = [], flipped = [], matched = new Set(), moves = 0, locked = false;
      const status = el("span", { class: "pill-btn purple", style: "min-height:36px;padding:4px 12px;font-size:13px" }, "Moves: 0");
      const boardWrap = el("div", { style: "position:relative;flex:1;min-height:0;width:100%" });
      const grid = el("div", { style: "position:absolute;inset:0;display:grid;grid-template-columns:repeat(4,minmax(0,1fr));grid-template-rows:repeat(3,minmax(0,1fr));gap:10px;padding:2px" });
      boardWrap.appendChild(grid);
      const diffBtns = [3, 6, 8].map((n) => el("button", {
        type: "button", class: `pill-btn${n === 6 ? " active" : ""}`,
        style: "min-height:36px;padding:4px 12px;font-size:13px",
        onClick: () => initDeck(n),
      }, n === 3 ? "6 Cards" : n === 6 ? "12 Cards" : "16 Cards"));
      const initDeck = (n = pairs) => {
        pairs = n;
        diffBtns.forEach((b, i) => b.classList.toggle("active", [3, 6, 8][i] === pairs));
        const chosen = pool.slice(0, pairs);
        deck = [...chosen, ...chosen].sort(() => Math.random() - 0.5);
        flipped = []; matched = new Set(); moves = 0; locked = false;
        status.textContent = "Moves: 0";
        renderGrid();
      };
      const renderGrid = () => {
        grid.textContent = "";
        const cols = pairs === 3 ? 3 : 4;
        const rows = pairs === 3 ? 2 : pairs === 6 ? 3 : 4;
        grid.style.gridTemplateColumns = `repeat(${cols}, minmax(0, 1fr))`;
        grid.style.gridTemplateRows = `repeat(${rows}, minmax(0, 1fr))`;
        deck.forEach((ic, idx) => {
          const open = flipped.includes(idx) || matched.has(idx);
          const btn = el("button", {
            type: "button",
            style: `width:100%;height:100%;min-height:0;min-width:0;padding:0;margin:0;border-radius:18px;display:grid;place-items:center;overflow:hidden;line-height:1;font-size:${pairs === 8 ? "clamp(26px,5.2vh,44px)" : pairs === 6 ? "clamp(32px,6.5vh,54px)" : "clamp(42px,8vh,64px)"};border:2.5px solid ${matched.has(idx) ? "#4ADE80" : open ? "#38BDF8" : "#A78BFA"};background:${matched.has(idx) ? "linear-gradient(135deg,#16A34A,#14532D)" : open ? "linear-gradient(135deg,#3B82F6,#1E3A8A)" : "linear-gradient(135deg,#4C1D95,#1E1B4B)"};touch-action:manipulation`,
            onClick: () => {
              if (locked || open) return;
              flipped.push(idx); playSfx("tone", 520, 0.08); renderGrid();
              if (flipped.length === 2) {
                moves++; status.textContent = `Moves: ${moves}`;
                const [a, b] = flipped;
                if (deck[a] === deck[b]) {
                  matched.add(a); matched.add(b); peak=Math.max(peak,matched.size*5); flipped = []; playSfx("tone", 820, 0.16); renderGrid();
                  if (matched.size === deck.length) { K().speak("Woohoo! You matched all the cosmic cards!"); K().toast("🎉 You matched them all!"); }
                } else {
                  locked = true;
                  timers.push(setTimeout(() => { flipped = []; locked = false; renderGrid(); }, 700));
                }
              }
            },
          }, open ? ic : "✨");
          grid.appendChild(btn);
        });
      };
      panel.appendChild(el("div", { class: "panel-head", style: "flex-wrap:wrap;gap:6px" },
        el("button", { type: "button", class: "pill-btn", style: "min-height:36px;padding:4px 12px;font-size:13px", onClick: () => { activeGame = "hub"; draw(); } }, "← Games"),
        el("h2", { class: "panel-title", style: "color:#C4B5FD;font-size:18px;white-space:nowrap" }, "🃏 MEMORY"),
        el("div", { style: "flex:1;min-width:8px" }),
        ...diffBtns,
        status
      ));
      panel.appendChild(boardWrap);
      stage.appendChild(panel);
      initDeck(6);
    }

    // ---- 4. ASTRA GLOW SIMON (FIXED GRID MOUNT + BRIGHT GLOW!) ----
    function mountSimon(panel) {
      const pads = [
        { c: "#EF4444", lit: "#FCA5A5", f: 330, l: "🔥 RED" },
        { c: "#3B82F6", lit: "#93C5FD", f: 440, l: "🚀 BLUE" },
        { c: "#22C55E", lit: "#86EFAC", f: 554, l: "🦖 GREEN" },
        { c: "#EAB308", lit: "#FEF08A", f: 659, l: "⭐ GOLD" },
      ];
      let seq = [], step = 0, lit = -1, playing = false;
      const badge = el("span", { class: "pill-btn pink", style: "height:34px;font-size:13px" }, "Tap Start!");
      const simonWrap = el("div", { style: "position:relative;flex:1;min-height:0;width:100%" });
      const grid = el("div", { style: "position:absolute;inset:0;display:grid;grid-template-columns:1fr 1fr;grid-template-rows:repeat(2,minmax(0,1fr));gap:14px" });
      simonWrap.appendChild(grid);
      const nextRound = () => {
        seq.push(Math.floor(Math.random() * 4)); step = 0; playing = true;
        badge.textContent = `Round ${seq.length} · Watch!`;
        seq.forEach((idx, n) => {
          timers.push(setTimeout(() => { lit = idx; playSfx("tone", pads[idx].f, 0.24); drawPads(); }, 520 * n + 260));
          timers.push(setTimeout(() => {
            lit = -1; drawPads();
            if (n === seq.length - 1) { playing = false; badge.textContent = `Round ${seq.length} · Your Turn!`; }
          }, 520 * n + 520));
        });
      };
      const drawPads = () => {
        grid.textContent = "";
        pads.forEach((p, i) => {
          const on = lit === i;
          grid.appendChild(el("button", {
            type: "button",
            style: `width:100%;height:100%;min-height:0;border-radius:26px;border:3px solid ${on ? "#FFFFFF" : "rgba(255,255,255,0.42)"};background:${on ? p.lit : p.c};opacity:${on ? 1 : 0.78};font-size:28px;font-weight:900;color:${on ? "#0F172A" : "#FFFFFF"};box-shadow:${on ? "0 0 38px " + p.lit : "none"};transform:${on ? "scale(0.97)" : "scale(1)"};touch-action:manipulation`,
            onClick: () => {
              if (playing) return;
              if (!seq.length) { nextRound(); return; }
              lit = i; playSfx("tone", p.f, 0.22); drawPads();
              timers.push(setTimeout(() => { lit = -1; drawPads(); }, 220));
              if (seq[step] === i) {
                step++;
                if (step === seq.length) {
                peak=Math.max(peak,seq.length*10);
                  badge.textContent = `★ Awesome! Level ${seq.length + 1}!`;
                  timers.push(setTimeout(nextRound, 680));
                }
              } else {
                playSfx("crush");
                K().toast("Nice try! Tap Start to play again!");
                seq = []; badge.textContent = "Try Again! Tap Start";
              }
            },
          }, p.l));
        });
      };
      panel.appendChild(el("div", { class: "panel-head" },
        el("button", { type: "button", class: "pill-btn", onClick: () => { activeGame = "hub"; draw(); } }, "← All Games"),
        el("h2", { class: "panel-title", style: "color:#F9A8D4" }, "🎵 ASTRA GLOW SIMON"),
        el("div", { style: "flex:1" }), badge,
        el("button", { type: "button", class: "pill-btn green", onClick: () => { timers.forEach(clearTimeout); timers = []; seq = []; nextRound(); } }, "▶ Start")
      ));
      panel.appendChild(simonWrap);
      stage.appendChild(panel);
      drawPads();
    }

    // ---- 5. NEON BUBBLE POP (BOTH TAP & CONTINUOUS FINGER DRAG/SWIPE!) ----
    function mountBubble(panel) {
      let bubbles = [], pops = [], score = 0, tick = 0, dragging = false;
      const badge = el("span", { class: "pill-btn", style: "height:34px;font-size:13px;background:#0891B2" }, "🫧 0 Popped");
      panel.appendChild(el("div", { class: "panel-head" },
        el("button", { type: "button", class: "pill-btn", onClick: () => { activeGame = "hub"; draw(); } }, "← All Games"),
        el("h2", { class: "panel-title", style: "color:#67E8F9" }, "🫧 NEON BUBBLE POP · Tap or Swipe!"),
        el("div", { style: "flex:1" }), badge
      ));
      const wrap = el("div", { class: "canvas-stage" });
      const canvas = el("canvas", { style: "touch-action:none" });
      wrap.appendChild(canvas); panel.appendChild(wrap); stage.appendChild(panel);
      const cols = ["#38BDF8","#EC4899","#FACC15","#4ADE80","#A855F7"];
      const popAt = (cx, cy) => {
        const r = canvas.getBoundingClientRect();
        const x = cx - r.left, y = cy - r.top;
        bubbles = bubbles.filter((b) => {
          if (Math.hypot(b.x - x, b.y - y) <= b.r + 22) {
            score++; peak=Math.max(peak,score); badge.textContent = `🫧 ${score} Popped`;
            playSfx("tone", 480 + Math.random() * 440, 0.09);
            pops.push({ x: b.x, y: b.y, r: b.r * 0.6, col: b.col, life: 16 });
            return false;
          }
          return true;
        });
      };
      canvas.addEventListener("touchstart", (e) => { e.preventDefault(); for (const t of e.touches) popAt(t.clientX, t.clientY); }, { passive: false });
      canvas.addEventListener("touchmove", (e) => { e.preventDefault(); for (const t of e.touches) popAt(t.clientX, t.clientY); }, { passive: false });
      canvas.addEventListener("mousedown", (e) => { dragging = true; popAt(e.clientX, e.clientY); });
      canvas.addEventListener("mousemove", (e) => { if (dragging) popAt(e.clientX, e.clientY); });
      canvas.addEventListener("mouseup", () => { dragging = false; });
      canvas.addEventListener("mouseleave", () => { dragging = false; });

      const loop = () => {
        const w = canvas.clientWidth || 800, h = canvas.clientHeight || 460;
        if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
        const ctx = canvas.getContext("2d");
        ctx.fillStyle = "#061126"; ctx.fillRect(0, 0, w, h);
        tick++;
        if (tick % 20 === 0 && bubbles.length < 22) {
          bubbles.push({ x: 50 + Math.random() * (w - 100), y: h + 40, r: 28 + Math.random() * 24, vy: 1.5 + Math.random() * 1.9, col: cols[tick % cols.length] });
        }
        bubbles = bubbles.filter((b) => {
          b.y -= b.vy; b.x += Math.sin(tick * 0.04 + b.r) * 0.6;
          ctx.fillStyle = b.col; ctx.globalAlpha = 0.44; ctx.beginPath(); ctx.arc(b.x, b.y, b.r, 0, Math.PI * 2); ctx.fill();
          ctx.globalAlpha = 1; ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 2.5; ctx.stroke();
          ctx.fillStyle = "rgba(255,255,255,0.72)"; ctx.beginPath(); ctx.arc(b.x - b.r * 0.3, b.y - b.r * 0.3, b.r * 0.22, 0, Math.PI * 2); ctx.fill();
          return b.y > -60;
        });
        pops = pops.filter((p) => {
          p.r += 3.2; p.life--;
          ctx.save(); ctx.globalAlpha = p.life / 16; ctx.strokeStyle = p.col; ctx.lineWidth = 4;
          ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2); ctx.stroke();
          ctx.restore();
          return p.life > 0;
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
