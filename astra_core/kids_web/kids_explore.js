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
      if(kind.startsWith("note")){
        o.frequency.value=[392,494,587,784][Number(kind.slice(-1))];
        g.gain.setValueAtTime(.11,now);g.gain.exponentialRampToValueAtTime(.001,now+.38);
        o.connect(g);g.connect(ac.destination);o.start(now);o.stop(now+.4);
      }else if (kind === "sonar") {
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

    let paused = false;
    let rafId = 0;
    let cleanupFns = [];

    const stopLoop = () => {
      round++;
      K().stopSpeech();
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

    const guide = {
      galactic: ["Star voyage", "Tap a planet, then tap Land. Drive the rover to the glowing rock.", "Star map"],
      jurassic: ["Dino valley", "Rub a golden dig site to uncover a fossil.", "Fossil pairs"],
      deep_sea: ["Ocean rescue", "Tap Sonar, then guide your sub to a glowing animal.", "Bubble rescue"],
      extreme_terrain: ["Canyon rally", "Hold Drive to reach the beacons. Jump for the high ones!", "Ramp jump"],
      crystal_caverns: ["Crystal caves", "Sweep the light with your finger. Tap a gem twice.", "Crystal music"]
    };
    const tiles = Object.keys(guide);
    const atlas = new Image();
    atlas.src = "/kids/adventure.jpg";
    function landscape(ctx,w,h,slot=tiles.indexOf(activeWorld)) {
      if (!atlas.naturalWidth) {ctx.fillStyle="#112044"; ctx.fillRect(0,0,w,h);return;}
      const tw=atlas.naturalWidth/2, th=atlas.naturalHeight/3;
      const scale=Math.max(w/(tw-8),h/(th-8)), sw=w/scale, sh=h/scale;
      ctx.drawImage(atlas,(slot%2+.5)*tw-sw/2,(Math.floor(slot/2)+.5)*th-sh/2,sw,sh,0,0,w,h);
      ctx.fillStyle="rgba(5,12,30,.22)";ctx.fillRect(0,0,w,h);
    }
    function enamel(ctx,color,y=-28,height=46){
      const g=ctx.createLinearGradient(0,y,0,y+height);
      g.addColorStop(0,"#edffff");g.addColorStop(.28,color);g.addColorStop(.65,color);g.addColorStop(1,"#112240");
      return g;
    }
    function shape(ctx,path,fill,edge="#111c38",width=2){
      const outline=new Path2D(path);
      ctx.fillStyle=fill;ctx.fill(outline);
      if(edge){ctx.strokeStyle=edge;ctx.lineWidth=width;ctx.stroke(outline);}
    }
    function port(ctx,x,y,r){
      ctx.save();ctx.translate(x,y);
      ctx.fillStyle=enamel(ctx,"#29bdff",-r,2*r);
      ctx.beginPath();ctx.arc(0,0,r,0,Math.PI*2);ctx.fill();
      ctx.lineWidth=3;ctx.strokeStyle="#132040";ctx.stroke();
      ctx.fillStyle="white";ctx.beginPath();ctx.arc(-r*.28,-r*.3,r*.22,0,Math.PI*2);ctx.fill();
      ctx.restore();
    }
    function marker(ctx,x,y,tick,r=33) {
      ctx.save();
      ctx.translate(x,y);
      ctx.strokeStyle="#ffe17b";ctx.lineWidth=3;
      ctx.shadowColor="#ffae15";ctx.shadowBlur=9;
      ctx.beginPath();ctx.arc(0,0,r+(cfg().reduced_motion?0:3*Math.sin(tick*.07)),0,2*Math.PI);ctx.stroke();
      ctx.fillStyle="#fff5b6";ctx.beginPath();ctx.moveTo(-9,-r-16);ctx.lineTo(9,-r-16);ctx.lineTo(0,-r-5);ctx.fill();
      ctx.restore();
    }
    const shuffled = list => {
      const out=list.slice();
      for(let i=out.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[out[i],out[j]]=[out[j],out[i]];}
      return out;
    };
    const button=(label,fn,cls="")=>el("button",{type:"button",class:"pill-btn "+cls,onClick:fn},label);
    let practice=false, run=null, round=0, gameLayer, goal, counter, busy=false;
    const found=()=>run.discoveries.filter(x=>x.discovered).length;
    function startWorld(w,preview=false) {
      activeWorld=w.id;
      practice=preview;
      run=JSON.parse(JSON.stringify(w));
      if (preview) {
        run.discoveries=shuffled(run.discoveries);
        run.discoveries.forEach(d=>d.discovered=false);
      } else {
        K().api("/kids-api/universe/progress",{method:"POST",body:{world:w.id}}).catch(()=>{});
      }
      renderWorld();
    }
    function renderHub(){
      stopLoop();
      activeWorld=null;
      const worlds=uniState().worlds;
      const panel=el("div",{class:"kids-panel adventure"});
      const head=el("div",{class:"panel-head"}, el("h2",{class:"panel-title"},"Explore"),
        button(practice?"Practice on · Exit":"Practice",()=>{practice=!practice;renderHub();},practice?"amber":""),
        button("Field guide",()=>K().navigate("explore")),
        button("Museum",()=>K().launchExperience({type:"open_universe",tab:"discoveries"}),"purple active"));
      const grid=el("div",{class:"exp-grid"});
      panel.append(head,el("strong",{class:"exp-tip"},!worlds.length?"Explore is paused.":practice?
        "Practice starts fresh. No stars or discoveries are saved.":"Choose a world. Follow the gold rings to find all 8 treasures."),grid);
      for (const w of worlds) {
        const i=tiles.indexOf(w.id), n=w.discoveries.filter(d=>d.discovered).length;
        const replay=n===w.discoveries.length;
        const card=el("button",{class:"exp-card",type:"button",onClick:()=>{
          selectedCreationId="";startWorld(w,practice||replay);
        }},el("small",{},practice?"Practice":replay?"Replay":n?"Continue":"Start"),
          el("strong",{},guide[w.id][0]),el("span",{},guide[w.id][2]+"   ·   "+(practice?0:n)+"/"+w.discoveries.length));
        card.style.setProperty("--position", (i%2)*100+"% "+Math.floor(i/2)*50+"%");
        grid.appendChild(card);
      }
      if(worlds.length) grid.appendChild(el("button",{class:"exp-card",type:"button",style:"--position:100% 100%",
        onClick:()=>startWorld(worlds[Math.floor(Math.random()*worlds.length)],true)},
        el("small",{},"Practice"),el("strong",{},"Surprise me"),el("span",{},"Random world · Fresh map")));
      stage.replaceChildren(panel);
    }

    function showRound(item,win){
      paused=true;
      const level=found(), size=Math.min(6,3+Math.floor(level/2));
      const title=el("strong",{}), status=el("span",{}), field=el("div",{class:"exp-field"});
      const layer=gameLayer;
      layer.replaceChildren(el("div",{class:"exp-task"},title,status),field);
      layer.hidden=false;
      function done(){
        if(!field.isConnected)return;
        field.replaceChildren();
        title.textContent="Treasure found!";
        status.textContent=item.name;
        win();
      }
      function play(label){
        title.textContent=label;
        narrate(label);
      }
      function pad(label,fn){
        const b=button(label,fn,"exp-pad");
        field.appendChild(b);
        return b;
      }
      function progress(n,total){status.textContent=n+" / "+total;}
      if(activeWorld==="galactic"){
        play("Join the stars in number order.");
        const total=size+2, path=shuffled(Array.from({length:total},(_,i)=>i));
        let step=0;
        progress(0,total);
        const links=el("canvas",{width:1000,height:400,style:"position:absolute;inset:0;width:100%;height:100%"});
        field.appendChild(links);
        const pen=links.getContext("2d"); pen.strokeStyle="#fff1a8";pen.lineWidth=6;
        path.forEach((k,i)=>{
          const x=11+(k%4)*26, y=(k<4?26:74)+Math.random()*10-5;
          const b=pad(String(i+1),()=>{
            if(step!==i){title.textContent="Tap star "+(step+1)+" next.";return;}
            if(step)pen.lineTo(x*10,y*4);else pen.moveTo(x*10,y*4);
            pen.stroke();b.disabled=true;b.textContent="★";progress(++step,total);
            if(step===total)done();
          });
          b.style.cssText="position:absolute;left:"+x+"%;top:"+y+"%;transform:translate(-50%,-50%);border-radius:100%";
        });
      } else if(activeWorld==="jurassic"){
        play("Flip the stones to match fossil pairs.");
        const deck=["🐚","🦴","🦕","🥚","🐾","🌿"].slice(0,size);
        let first=null, lock=false, pairs=0;
        progress(0,size);
        field.classList.add("exp-pairs");
        field.style.gridTemplateColumns="repeat("+(size<4?3:4)+",1fr)";
        for(const icon of shuffled(deck.concat(deck))){
          const b=pad("?",()=>{
            if(lock||b===first)return;
            b.textContent=icon;
            if(!first){first=b;return;}
            if(first.textContent===icon){
              first.disabled=b.disabled=true;first=null;progress(++pairs,size);
              if(pairs===size)done();
            }else{
              lock=true;
              setTimeout(()=>{first.textContent=b.textContent="?";first=null;lock=false;},740);
            }
          });
        }
      } else if(activeWorld==="deep_sea"){
        play("Free the animals. Tap the bubble I show you.");
        const animals=shuffled(["🐠","🐢","🐙","🐬","🦀","🐡","🐳"]).slice(0,size);
        const order=shuffled(animals);let index=0;
        function next(){ status.textContent=order[index]+"  "+(index+1)+" / "+size; }
        next();
        for(const icon of animals){
          const b=pad(icon,()=>{
            if(icon!==order[index]){title.textContent="Look for "+order[index];return;}
            b.disabled=true;b.textContent="✓";title.textContent="Rescued! Find the next one.";
            if(++index===size)done();else next();
          });
          b.classList.add("exp-bubble");
          if(!cfg().reduced_motion)b.style.animationDelay=(-3*Math.random())+"s";
        }
      } else if(activeWorld==="extreme_terrain"){
        const aim=cfg().reduced_motion;
        play(aim?"Tap the gold flag.":"Tap Jump when the car reaches gold.");
        let score=0, fraction=.5, left=.35, width=.36-level*.019;
        const strip=el("div",{class:"exp-track"});
        const zone=el("div",{class:"exp-zone"},"⚑"), car=el("div",{class:"exp-car"},"🏎️");
        function ramp(){
          left=.07+Math.random()*(.86-width);
          zone.style.left=left*100+"%";zone.style.width=width*100+"%";
          progress(score,size);
        }
        function jump(){
          if(!aim&&(fraction<left-.025||fraction>left+width+.025)){title.textContent="Try again when the car is on gold.";return;}
          if(++score===size){done();return;}
          title.textContent="Landed!";ramp();
        }
        strip.append(zone,car);field.appendChild(strip);ramp();
        if(aim){zone.onclick=jump;car.hidden=true;}
        else{
          const move=t=>{
            if(!strip.isConnected)return;
            fraction=.5+.46*Math.sin(t*(.0018+level*.00012));
            car.style.left=fraction*100+"%";
            requestAnimationFrame(move);
          };
          requestAnimationFrame(move);pad("Jump",jump);
        }
      } else {
        play("Watch the crystals. Repeat the pattern.");
        const notes=["◆","▲","●","■"];
        const tune=Array.from({length:size},()=>Math.floor(Math.random()*4));
        let index=0, listening=false;
        const pads=notes.map((note,i)=>{
          const b=pad(note,()=>{
            if(!listening)return;
            if(tune[index]!==i){title.textContent="Try that tune again.";show();return;}
            flash(i);progress(++index,size);
            if(index===size)done();
          });
          b.style.background=["#a22aac","#076ca7","#c36116","#037456"][i];return b;
        });
        function flash(i){
          const b=pads[i];b.classList.add("lit");
          if(cfg().sfx_enabled)playExploreSfx("note"+i);
          setTimeout(()=>b.classList.remove("lit"),390);
        }
        const repeat=pad("Replay",()=>{if(listening)show();});
        function show(){
          listening=false;index=0;repeat.disabled=true;status.textContent="Watch";
          tune.forEach((note,i)=>setTimeout(()=>{if(field.isConnected)flash(note);},500+i*660));
          setTimeout(()=>{listening=true;repeat.disabled=false;status.textContent="Your turn";},500+size*660);
        }
        show();
      }
    }

    function collectDiscovery(worldId,item,onCollected){
      if(busy || paused || item.discovered)return;
      busy=true;
      const session=round;
      const layer=gameLayer;
      showRound(item,async function finish(){
        if(!active || session!==round)return;
        let reward="";
        if(!practice){
          try{
            const res=await K().api("/kids-api/universe/discover",{method:"POST",body:{world:worldId,item_id:item.id}});
            if(res.award?.is_new) reward=" · +"+res.award.stars_awarded+" stars";
            K().loadUniverse().catch(()=>{});
          }catch(_){
            if(active && session===round)layer.replaceChildren(el("strong",{},"Couldn’t save this find."),button("Retry",finish,"amber"));
            return;
          }
        }
        if(!active||session!==round)return;
        if(!practice){
          const saved=getWorld(worldId)?.discoveries.find(d=>d.id===item.id);
          if(saved)saved.discovered=true;
        }
        item.discovered=true;
        run.discoveries.find(d=>d.id===item.id).discovered=true;
        const count=found(), all=count===run.discoveries.length;
        counter.textContent=count+" / "+run.discoveries.length;
        if(onCollected)onCollected(item);
        playExploreSfx("discover",cfg().sfx_enabled);
        narrate(item.name+". "+item.fact);
        const resume=()=>{layer.hidden=true;paused=false;busy=false;goal.textContent=guide[worldId][1];};
        layer.replaceChildren(el("strong",{style:"color:#ffde83"},(all?"World complete!":counter.textContent+" found")+reward),
          el("strong",{},item.name),el("span",{style:"max-width:560px;font-size:18px"},item.fact),
          el("div",{class:"exp-row"},button("Worlds",renderHub),all?
            button("Play again",()=>startWorld(getWorld(worldId),true),"amber"):
            button("Keep exploring",resume,"green")));
      });
    }

    function renderWorld(){
      stopLoop();
      paused=false;busy=false;
      const wobj=run;
      const compat=creationsByKinds(wobj.compatible_kinds||[]);
      const curCreation=pickCreation(wobj.compatible_kinds||[]);
      const [title,tip]=guide[activeWorld];
      const panel=el("div",{class:"kids-panel adventure",style:"gap:8px"});
      counter=el("strong",{},found()+" / "+wobj.discoveries.length);
      const header=el("div",{class:"panel-head"},
        button("‹ Worlds",renderHub),el("strong",{class:"exp-title"},title),counter,
        compat.length>1?button("Switch design",()=>{
          selectedCreationId=compat[(compat.indexOf(curCreation)+1)%compat.length].id;renderWorld();
        }):null,
        button(practice?"Restart practice":"Play from start",()=>startWorld(getWorld(activeWorld),true),"amber"),
        button("Pause",()=>{
          if(busy)return;
          paused=true;gameLayer.hidden=false;
          gameLayer.replaceChildren(el("strong",{},tip),button("Resume",()=>{paused=false;gameLayer.hidden=true;},"green"));
        }));
      goal=el("div",{class:"exp-tip"},tip);
      const setFact=txt=>{goal.textContent=txt;};
      gameLayer=el("div",{class:"exp-layer"});
      gameLayer.hidden=true;
      const canvas=el("canvas",{style:"touch-action:none;width:100%;height:100%;display:block"});
      const controlsBar=el("div",{class:"exp-controls"});
      for(const event of ["touchstart","mousedown","click"])controlsBar.addEventListener(event,e=>{
        if(busy||paused){e.preventDefault();e.stopPropagation();}
      },{capture:true,passive:false});
      panel.append(header,goal,el("div",{class:"canvas-stage"},canvas,gameLayer),controlsBar);
      stage.replaceChildren(panel);
      if(found()===wobj.discoveries.length){startWorld(getWorld(activeWorld),true);return;}
      narrate(tip);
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
        nx: .125+(i%4)*.25,
        ny: .28+Math.floor(i/4)*.42,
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
            mode = "space"; landedNode = null; setFact(guide.galactic[1]); playExploreSfx("boost", cfg().sfx_enabled !== false);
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
        if (!paused && !busy) {
          const w = Math.max(320, canvas.clientWidth || 760), h = Math.max(240, canvas.clientHeight || 380);
          if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
          const ctx = canvas.getContext("2d");
          if (tick === 0 && destination) { tx = destination.nx * w; ty = destination.ny * h; }
          tick++;

          if (mode === "surface" && landedNode) {
            // Planetary Surface Exploration!
            landscape(ctx,w,h,5);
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
              collectDiscovery("galactic",landedNode,()=>{mode="space";landedNode=null;});
            }
          } else {
            // Deep Space Flight
            landscape(ctx,w,h);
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
              const planet=ctx.createRadialGradient(px-n.r*.4,py-n.r*.5,1,px,py,n.r);
              planet.addColorStop(0,"#fff");planet.addColorStop(.39,n.col);planet.addColorStop(1,"#151139");
              if(!n.discovered)marker(ctx,px,py,tick,n.r+4);
              ctx.fillStyle=planet;ctx.beginPath(); ctx.arc(px, py, n.r, 0, Math.PI * 2); ctx.fill();
              if (n.id === "gal_saturn_rings") {
                ctx.strokeStyle = "#FEF08A"; ctx.lineWidth = 4; ctx.beginPath(); ctx.ellipse(px, py, n.r * 1.85, n.r * 0.45, -0.3, 0, Math.PI * 2); ctx.stroke();
              }
              ctx.strokeStyle = n.discovered ? "#4ADE80" : "#FFFFFF"; ctx.lineWidth = n.discovered ? 3.5 : 1.8; ctx.stroke();
              ctx.fillStyle = "#FFFFFF"; ctx.font = "900 12px system-ui"; ctx.textAlign = "center";
              ctx.shadowBlur=4;ctx.shadowColor="black";ctx.fillText((n.discovered ? "✓ " : "") + n.name.split(" ")[0], px, py + n.r + 14);
              ctx.shadowBlur=0;if (Math.hypot(px-rx,py-ry)<n.r+64 && (!nearNode||Math.hypot(px-rx,py-ry)<Math.hypot(nearNode.nx*w-rx,nearNode.ny*h-ry)))nearNode=n;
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
            shape(ctx,"M-10 -4 L-30 13 L-31 30 L0 17 L31 30 L30 13 L10 -4Z",rp.accent);
            shape(ctx,"M0 -42 Q-22 -19 -12 24 L12 24 Q22 -19 0 -42Z",enamel(ctx,rp.body,-32,60));
            shape(ctx,"M0 -42 Q-10 -30 -12 -19 Q0 -15 12 -19 Q10 -30 0 -42Z",rp.accent);
            port(ctx,0,-4,9);
            ctx.fillStyle=rp.accent;ctx.fillRect(-12,13,24,5);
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
        nx: 0.1 + i * 0.114,
        ny: 0.49 + (i % 2) * 0.29,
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
        if (!paused && !busy) {
          const w = Math.max(320, canvas.clientWidth || 760), h = Math.max(240, canvas.clientHeight || 380);
          if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
          const ctx = canvas.getContext("2d");
          tick++; if (roarT > 0) roarT--;
          px += (tx - px) * 0.14; py += (ty - py) * 0.14;

          landscape(ctx,w,h);
          // Fossil dig mounds & wild dinos
          for (const s of sites) {
            const sx = s.nx * w, sy = s.ny * h;
            ctx.fillStyle = s.discovered ? "rgba(74,222,128,0.28)" : "rgba(250,204,21,0.26)";
            ctx.beginPath(); ctx.arc(sx, sy, 30, 0, Math.PI * 2); ctx.fill();
            if (!s.discovered) {
              marker(ctx,sx,sy,tick);ctx.fillStyle = "#92400E"; ctx.beginPath(); ctx.ellipse(sx, sy + 6, 26, 16, 0, 0, Math.PI * 2); ctx.fill();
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
          const hide=enamel(ctx,dp.color||"#24c57c",-34,60);
          const stride=Math.min(1,Math.hypot(px-tx,py-ty)/25)*Math.sin(tick*.34)*8;
          ctx.fillStyle="#0a15285c";ctx.beginPath();ctx.ellipse(0,25,40,6,0,0,Math.PI*2);ctx.fill();
          shape(ctx,"M-22 -5 L-34 -21 L-17 -17 L-16 -32 L-2 -20 L8 -34 L12 -13Z",dp.accent||"#f6b13e");
          for(const side of [-1,1]){
            ctx.save();ctx.translate(side*(14+stride),0);
            shape(ctx,"M-8 6 L6 6 L6 17 Q17 17 13 25 L-7 25Z",hide);
            ctx.restore();
          }
          shape(ctx,"M-15 -16 Q-32 -2 -58 -13 Q-48 7 -23 9 Q4 31 21 4 L30 -11 L14 -26 Q6 -18 -15 -16Z",hide);
          shape(ctx,"M-13 4 Q8 9 16 -7 L23 -4 Q14 20 -8 13Z","#f9df91",null);
          if(dp.backMod==="wings")shape(ctx,"M0 -6 Q-15 -40 -44 -34 L-31 -22 L-39 -18 Q-20 -6 0 -6Z",dp.accent);
          shape(ctx,"M10 -14 Q0 -44 24 -44 Q38 -44 40 -32 Q57 -33 53 -17 Q49 -4 24 -7 Q17 -5 10 -14Z",hide);
          port(ctx,24,-29,8);
          shape(ctx,"M29 -17 Q38 -13 52 -19 Q39 -6 29 -17Z","#fff");
          if(dp.gear==="shades")shape(ctx,"M11 -35 L37 -34 L33 -23 L18 -23Z","#153252","#8af4ff");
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
        nx: 0.13 + (i%4)*0.245,
        ny: 0.3 + Math.floor(i/4)*0.4,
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
            if (!practice) K().api("/kids-api/universe/progress", { method: "POST", body: { world: "deep_sea", sub_config: subCfg } }).catch(() => {});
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
        if (!paused && !busy) {
          const w = Math.max(320, canvas.clientWidth || 760), h = Math.max(240, canvas.clientHeight || 380);
          if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
          const ctx = canvas.getContext("2d");
          tick++;
          sx += (tx - sx) * 0.13; sy += (ty - sy) * 0.13;

          landscape(ctx,w,h);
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
            if (dist < 85 && !t.revealed) setFact("Tap Sonar to reveal the hidden animal.");
            if(!t.discovered)marker(ctx,x,y,tick,26);
            if (t.revealed || t.discovered) {
              ctx.fillStyle = t.discovered ? "rgba(74,222,128,0.26)" : "rgba(56,189,248,0.28)";
              ctx.beginPath(); ctx.arc(x, y, 26, 0, Math.PI * 2); ctx.fill();
              ctx.font = "30px system-ui"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
              ctx.fillText(t.icon, x, y);
              if (!t.discovered && dist < 44) {
                collectDiscovery("deep_sea", t, (it) => setFact(`🤿 ${it.icon} ${it.name}: ${it.fact}`));
              }
            } else {
              ctx.fillStyle = "rgba(56,189,248,0.30)";
              ctx.beginPath(); ctx.arc(x, y, 8 + Math.sin(tick * 0.12) * 3, 0, Math.PI * 2); ctx.fill();
            }
          }

          // Customizable Submarine
          ctx.save(); ctx.translate(sx, sy); ctx.scale(dir, 1);
          shape(ctx,"M-18 -10 L-16 -25 L3 -25 L11 -12 M-22 1 L-47 -14 L-47 14Z",subCfg.hull);
          shape(ctx,"M-9 -25 L-9 -34 L4 -34 L4 -30 L-4 -30 L-4 -25Z","#d0eeff");
          shape(ctx,"M-39 0 Q-29 -25 12 -22 Q40 -21 40 0 Q39 22 11 22 Q-29 23 -39 0Z",enamel(ctx,subCfg.hull,-22,44));
          port(ctx,13,-1,14);port(ctx,-15,-1,7);
          ctx.fillStyle="#fff7a5";ctx.fillRect(36,-5,8,10);
          ctx.fillStyle="#aecde9";ctx.fillRect(-46,-14*Math.cos(tick*.3),5,28*Math.cos(tick*.3));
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
      const relics = (wobj.discoveries || []).map((d, i) => ({ ...d, wx: 360 + i * 710, high: i%2===1 }));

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
        if (!paused && !busy) {
          const w = Math.max(320, canvas.clientWidth || 760), h = Math.max(240, canvas.clientHeight || 380);
          if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
          const ctx = canvas.getContext("2d");
          tick++;
          const b = biomes[biomeIdx];
          speed = speed * 0.88 + gasDir * .55;
          worldX = Math.min(relics[relics.length-1].wx+100,Math.max(0,worldX+speed*1.65));
          carY += carVy;
          if (carY > 0 || carVy > 0) carVy -= 0.78;
          if (carY < 0) { carY = 0; carVy = 0; }

          const sky = ctx.createLinearGradient(0, 0, 0, h);
          sky.addColorStop(0, b.sky1); sky.addColorStop(0.68, b.sky2); sky.addColorStop(1, b.ground);
          landscape(ctx,w,h);ctx.globalAlpha=.21;ctx.fillStyle=sky;ctx.fillRect(0,0,w,h);ctx.globalAlpha=1;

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
            const sy = hillAt(r.wx) - (r.high?108:28);
            if(!r.discovered)marker(ctx,sx,sy,tick,31);
            ctx.fillStyle = r.discovered ? "rgba(74,222,128,0.28)" : "rgba(250,204,21,0.34)";
            ctx.beginPath(); ctx.arc(sx, sy, 28, 0, Math.PI * 2); ctx.fill();
            ctx.font = "30px system-ui"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
            ctx.fillText(r.icon, sx, sy);
            if(!r.discovered && r.high && carY<18 && sx < carScreenX+45 && sx>carScreenX-20){
              worldX=r.wx-44;speed=0;setFact("Tap Jump to grab the high beacon!");
            }
            if (!r.discovered && Math.abs(sx - carScreenX) < 52 && (!r.high||carY>18)) {
              speed=0;gasDir=0;
              collectDiscovery("extreme_terrain", r, (it) => setFact(`🏔️ ${it.icon} ${it.name}: ${it.fact}`));
            }
          }

          // Draw Jensen's Custom Supercar / Monster Truck!
          const gY = hillAt(worldX + carScreenX);
          const slope = Math.atan2(hillAt(worldX + carScreenX + 18) - hillAt(worldX + carScreenX - 18), 36);
          const isBig = vp.model === "monster" || vp.wheelStyle === "monster" || (vehCreation && vehCreation.kind === "monster_truck");
          const wr = isBig ? 22 : 14;
          ctx.save(); ctx.translate(carScreenX, gY - wr - carY - 8); ctx.rotate(carY > 4 ? -0.14 : slope);
          const trim=vp.glow && vp.glow!=="none"?vp.glow:"#88edff";
          shape(ctx,"M-56 -9 L-52 -26 L-25 -28 L-13 -40 L11 -40 L32 -25 L53 -19 L58 -3 L44 4 L-49 4Z",enamel(ctx,vp.paint,-40,44));
          shape(ctx,"M-19 -28 L-10 -37 L8 -37 L25 -25Z","#173253","#bcf4ff",1);
          shape(ctx,"M-13 -20 L41 -22 L10 -14 L-5 0Z",vp.accent||"#233050",null);
          shape(ctx,"M-51 -26 L-55 -35 L-62 -35 L-62 -40 L-37 -40 L-37 -35 L-48 -35 L-44 -26Z","#132547");
          ctx.fillStyle="#fff8b2";ctx.fillRect(43,-17,11,5);
          ctx.fillStyle=trim;ctx.fillRect(-25,0,47,3);
          for (const wx of [-33,34]) {
            ctx.save();ctx.translate(wx,6);ctx.rotate(worldX/wr);
            ctx.fillStyle="#070d1b"; ctx.beginPath();ctx.arc(0,0,wr,0,Math.PI*2);ctx.fill();
            ctx.strokeStyle=trim;ctx.lineWidth=2;ctx.beginPath();ctx.arc(0,0,wr*.68,0,Math.PI*2);ctx.stroke();
            for(let j=0;j<5;j++){ctx.rotate(Math.PI*.4);ctx.fillStyle="#abc8e8";ctx.fillRect(-1.6,0,3.2,wr*.6);}
            ctx.restore();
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
        nx: .125+(i%4)*.25,
        ny: .28+Math.floor(i/4)*.42,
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
        if (!paused && !busy) {
          const w = Math.max(320, canvas.clientWidth || 760), h = Math.max(240, canvas.clientHeight || 380);
          if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
          const ctx = canvas.getContext("2d");
          tick++;

          landscape(ctx,w,h);
          // Flashlight beam radial illumination!
          const beam = ctx.createRadialGradient(lx, ly, 12, lx, ly, 185);
          beam.addColorStop(0, "rgba(254,249,195,0.34)"); beam.addColorStop(0.55, "rgba(168,85,247,0.16)"); beam.addColorStop(1, "rgba(9,6,22,0)");
          ctx.fillStyle = beam; ctx.fillRect(0, 0, w, h);

          // Glowing Gems (sparkle brighter when flashlight hits them!)
          for (const g of gems) {
            const gx = g.nx * w, gy = g.ny * h;
            const lit = Math.hypot(gx - lx, gy - ly) < 175 || g.discovered;
            ctx.globalAlpha = lit ? 1 : 0.22;
            if(!g.discovered)marker(ctx,gx,gy,tick,27);
            const facet=ctx.createLinearGradient(gx-18,gy-22,gx+17,gy+24);
            facet.addColorStop(0,"white");facet.addColorStop(.5,g.col);facet.addColorStop(.51,"white");facet.addColorStop(1,g.col);
            ctx.fillStyle = facet;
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
      if (world) startWorld(world);
      else renderHub();
    }).catch(() => { if (active) K().toast("Explore is unavailable."); });

    return () => { active = false; stopLoop(); stage.textContent=""; };
  }

  // Fourteen fixed keys, no arbitrary URLs or unbounded picture downloads.
  async function fieldPictures() {
    const db = await new Promise((resolve,reject) => {
      const req = indexedDB.open("JuniorFieldArt",1);
      req.onupgradeneeded = () => req.result.createObjectStore("plates");
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => reject(req.error);
    });
    return async index => {
      const load = await new Promise((resolve,reject) => {
        const req = db.transaction("plates").objectStore("plates").get(index);
        req.onsuccess = () => resolve(req.result);
        req.onerror = () => reject(req.error);
      });
      if (load) return load;
      const response = await fetch("/kids/field"+index+".jpg");
      if (!response.ok) throw Error();
      const blob = await response.blob();
      if (blob.type !== "image/jpeg" || blob.size > 2*1024*1024) throw Error();
      db.transaction("plates","readwrite").objectStore("plates").put(blob,index);
      return blob;
    };
  }

  function renderField(stage) {
    const k=K(), el=k.el, child=fieldChild(k.state.data.profile?.child_name);
    const request=k.state.pendingExplore;
    if (request?.world && !request.discovery) return renderExplore(stage);
    k.state.pendingExplore=null;
    let active=true, group="", entry=null, busy=false, data, events=[], timer, sound, oldCleanup;
    const cacheKey="kids.field.1", photos=new Map(), urls=[];
    const db=fieldPictures().catch(()=>null);
    const save=()=>{try{localStorage.setItem(cacheKey,JSON.stringify({data,events}));}catch{}};
    const panel=el("section",{class:"kids-panel",style:"background:linear-gradient(150deg,#183965,#091935);color:white"});
    const button=(text,label,onClick,style="")=>el("button",{type:"button","aria-label":label,title:label,
      class:"pill-btn active",style:"font-size:23px;min-width:58px;min-height:54px;padding:7px 14px;"+style,onClick},text);
    const say=text=>{sound?.pause();if(data?.narration) k.speak(text);};
    function picture(i,style="") {
      const box=el("div",{style:"border-radius:18px;background-color:#214373;background-size:408% 408%;background-position:"+
        (i.tile%4*100/3)+"% "+(Math.floor(i.tile/4)*100/3)+"%;"+style});
      if (!photos.has(i.plate)) photos.set(i.plate,db.then(async get=>{
        if (!get) throw Error();
        const file=await get(i.plate);
        if (!active) return "";
        const url=URL.createObjectURL(file);
        urls.push(url);
        return url;
      }).catch(()=>"/kids/field"+i.plate+".jpg"));
      photos.get(i.plate).then(url=>{if(active)box.style.backgroundImage="url("+url+")";});
      return box;
    }
    function stop() {
      active=false;
      clearInterval(periodic);clearTimeout(timer);
      k.stopSpeech();sound?.pause();
      urls.forEach(u=>URL.revokeObjectURL(u));
    }
    function track(event) {
      fieldEvent(data,event);
      events=events.concat([event]).slice(-64);
      save();clearTimeout(timer);timer=setTimeout(sync,450);
    }
    function open(item,jump=true) {
      if(!item)return;
      if(jump)group=item.category;
      entry=item;
      track({id:item.id,op:"visit"});
      draw();say(item.name+". "+item.fact);
    }
    function browse(id,label) {
      group=id;entry=null;draw();say(label);
    }
    function step(n) {
      const rows=fieldRows(data,group);
      open(rows[(rows.findIndex(i=>i.id===entry.id)+n+rows.length)%rows.length],false);
    }
    function draw() {
      if(!active||!data)return;
      const name=data.categories.find(c=>c.id===group)?.name||({stars:"Favorites",recent:"Recent"})[group]||"Explore";
      const row="display:flex;align-items:center;gap:9px;";
      const header=el("div",{style:row},
        button("‹","Back",()=>entry?browse(group,name):group?browse("","Explore"):k.navigate("home")),
        el("strong",{style:"font-size:clamp(16px,2.4vw,28px);flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap",onClick:()=>say(entry?.name||name)},entry?.name||name),
        button("☀","Today",()=>open(fieldPick(data,true))),
        button("🎲","Surprise",()=>open(fieldPick(data,false,entry?.id))),
        button("★","Favorites",()=>browse("stars","Your favorites"),"background:#975813"),
        button("◷","Recent",()=>browse("recent","Recent discoveries")),
        button("🗺️","Adventure worlds",()=>{stop();oldCleanup=renderExplore(stage);}));
      panel.replaceChildren(header);
      if(!entry) {
        const grid=el("div",{style:"display:grid;grid-template-columns:repeat(auto-fit,minmax(172px,1fr));gap:13px;overflow-y:auto;min-height:0;align-content:start"});
        const rows=group?fieldRows(data,group):fieldCategories(data);
        if(!rows.length)grid.append(el("p",{},"Explore to fill this page!"));
        for(const i of rows) {
          const tile=el("button",{type:"button",style:"padding:0;border-radius:20px;border:2px solid #6387ae;background:#142e50;position:relative;color:white;overflow:hidden",
            onClick:()=>group?open(i,false):browse(i.id,i.name)},
            picture(i,"aspect-ratio:1"),el("strong",{style:"position:absolute;bottom:0;left:0;right:0;background:#081832db;font-size:18px;padding:10px"},i.name));
          grid.append(tile);
        }
        panel.append(grid);
        return;
      }
      const i=entry, liked=data.favorites.includes(i.id), spot=fieldSpot(i), tone=fieldSound(i);
      const hero=picture(i,"position:relative;aspect-ratio:1;max-height:100%;max-width:49%;flex:1;touch-action:pan-y");
      let start;
      hero.onpointerdown=e=>{start=e.clientX;hero.setPointerCapture(e.pointerId);};
      hero.onpointerup=e=>{
        if(start==null)return;
        const dx=e.clientX-start;start=null;
        if(Math.abs(dx)>45)step(dx<0?1:-1);else say(i.name);
      };
      if(spot) {
        const pin=button("+","Look closer",()=>say(spot[2]),"position:absolute;background:#bd5b13;border:3px solid white;transform:translate(-50%,-50%);left:"+spot[0]+"%;top:"+spot[1]+"%");
        pin.onpointerdown=e=>e.stopPropagation();
        hero.append(pin);
      }
      const side=el("div",{style:"flex:1;min-width:0;overflow:auto;max-height:100%"},
        el("div",{style:row+"flex-wrap:wrap"},
          button("🔊","Read aloud",()=>say(i.name+". "+i.fact)),
          button(liked?"★":"☆","Favorite",()=>{track({op:"star",id:i.id,on:!liked});if(group==="stars")entry=null;draw();}),
          tone&&data.sound?button("♫","Sound",()=>{k.stopSpeech();sound?.pause();sound=new Audio("/kids/field"+tone+".wav");sound.play().catch(()=>{});}):null,
          button("‹","Previous",()=>step(-1)),button("›","Next",()=>step(1))),
        el("p",{style:"font-size:clamp(18px,2.1vw,26px);line-height:1.32;margin:12px 0"},i.fact));
      const scales=fieldScale(data,i);
      for(const r of scales) {
        const percent=100*r.value/Math.max(...scales.map(x=>x.value));
        side.append(button(r.name+" ≈ "+r.value+" "+r.unit,"Compare",()=>say(fieldSize(r)),
          "display:block;width:100%;margin:5px 0;font-size:16px;min-height:40px;background:linear-gradient(90deg,#147673 "+percent+"%,#203d65 "+percent+"%)"));
      }
      const more=el("div",{style:row+"margin-top:12px"});
      for(const other of fieldRelated(data,i))more.append(el("button",{type:"button","aria-label":other.name,onClick:()=>open(other),style:"border:none;background:none;padding:0"},picture(other,"width:86px;height:86px")));
      side.append(more);
      panel.append(el("div",{style:row+"flex:1;min-height:0;gap:18px"},hero,side));
    }
    let requested=request?.discovery;
    async function sync() {
      if(busy||!active)return;
      if(data && Date.now()>=data.expires){k.navigate("home");return;}
      busy=true;
      const count=events.length;
      try {
        const next=await k.api("/kids-api/explore",count?{method:"POST",body:{child,events}}:{});
        if(!active)return;
        if(next.child!==child)throw Error("Profile changed");
        events=events.slice(count);
        for(const e of events)fieldEvent(next,e);
        const changed=!data||JSON.stringify(next.items)!==JSON.stringify(data.items)||JSON.stringify(next.favorites)!==JSON.stringify(data.favorites);
        data=next;
        if(entry) {
          entry=data.items.find(i=>i.id===entry.id);
          if(!entry){group="";k.stopSpeech();sound?.pause();}
        }
        save();
        if(changed)draw();
        if(requested){const choice=data.items.find(i=>i.id===requested);requested="";open(choice);}
      }catch(err){
        if(!active)return;
        if(!(err instanceof TypeError)) {
          try{localStorage.removeItem(cacheKey);}catch{}
          k.navigate("home");return;
        }
        if(!data) {
          try{const snapshot=JSON.parse(localStorage.getItem(cacheKey));
            if(snapshot.data.child===child&&snapshot.data.expires>Date.now()){data=snapshot.data;draw();return;}
          }catch{}
          panel.replaceChildren(button("↻","Retry",sync),"Connect to ASTRA to start");
        }
      }finally{busy=false;}
    }
    try{const snapshot=JSON.parse(localStorage.getItem(cacheKey));if(snapshot?.data.child===child)events=snapshot.events;}catch{}
    stage.replaceChildren(panel);
    panel.textContent="Loading Explore…";
    const periodic=setInterval(sync,30000);
    sync();
    return ()=>{stop();oldCleanup?.();};
  }

  window.KidsWeb.register("explore", renderField);
})();
