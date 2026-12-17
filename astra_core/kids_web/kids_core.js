/* ASTRA-KIDS Web — Core Shell, Home, Watch (Fullscreen Plex/Movies/YouTube), Listen, Bedtime, Chat, Routines, My Stuff */
(() => {
  "use strict";

  const state = {
    view: "home",
    data: {
      profile: {
        child_name: "Jensen",
        greeting_subtitle: "What do you want to do tonight?",
        talk_label: "Talk to Dad",
        talk_target: "ATLAS",
        enabled_apps: ["games","watch","listen","learn","create","explore","challenges","bedtime","build","discover"],
        routines: [],
      },
      stories: [],
      calming_sounds: [],
      approved_plex: [],
      artworks: [],
      lights: [],
      entertainment_locked: false,
    },
    online: true,
    orbState: "idle", // idle | thinking | speaking
    bannerMsg: "",
    chatHistory: [],
    watchTab: "plex",
    selectedShow: null,
    showEpisodes: [],
    selectedSeason: -1,
    currentEpIdx: -1,
    listenTab: "music",
    listenTrack: null,
    listenShuffle: false,
    bedtimeTrack: null,
    bedtimeCalming: null,
    bedtimeCat: "all",
    sleepTimerMin: 0,
    sleepTimerHandle: null,
    activeCleanup: null,
  };

  const modules = {};
  const audioEl = new Audio();
  audioEl.preload = "auto";
  let audioOwner = ""; // "listen" | "bedtime"

  // ==================== HELPERS ====================
  function el(tag, attrs, ...children) {
    const node = document.createElement(tag);
    if (attrs) {
      for (const [k, v] of Object.entries(attrs)) {
        if (v === undefined || v === null || v === false) continue;
        if (k.startsWith("on") && typeof v === "function") node.addEventListener(k.slice(2).toLowerCase(), v);
        else if (k === "style" && typeof v === "string") node.setAttribute("style", v);
        else if (k === "class") node.className = v;
        else if (k === "html") node.innerHTML = v;
        else if (k === "value") node.value = v;
        else node.setAttribute(k, v === true ? "" : String(v));
      }
    }
    for (const c of children.flat(Infinity)) {
      if (c === null || c === undefined || c === false) continue;
      node.appendChild(typeof c === "string" || typeof c === "number" ? document.createTextNode(String(c)) : c);
    }
    return node;
  }

  let toastTimer = null;
  function toast(msg, ms = 2800) {
    const t = document.getElementById("kids-toast");
    if (!t) return;
    t.textContent = msg;
    t.classList.remove("hidden");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => t.classList.add("hidden"), ms);
  }

  let speechSeq = 0;
  let speechAudio = null;

  function fallbackSpeak(clean, done) {
    if (!("speechSynthesis" in window)) return;
    try {
      window.speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(clean);
      u.rate = 0.98;
      u.pitch = 1.04;
      u.onstart = () => setOrbState("speaking");
      u.onend = done || (() => setOrbState("idle"));
      u.onerror = () => setOrbState("idle");
      window.speechSynthesis.speak(u);
    } catch (_) {}
  }

  function speak(text) {
    let rest = String(text || "").trim();
    if (!rest) return;
    stopSpeech();
    const seq = speechSeq;
    function next() {
      if (seq !== speechSeq) return;
      speechAudio = null;
      if (!rest) { setOrbState("idle"); return; }
      let cut = Math.min(480, rest.length);
      if (rest.length > cut) {
        const end = Math.max(...[". ", "! ", "? "].map(mark=>rest.lastIndexOf(mark,cut-1)+1));
        const space = rest.lastIndexOf(" ",cut);
        cut = end > 170 ? end : space > 0 ? space : cut;
        if (/[\uD800-\uDBFF]/.test(rest[cut-1])) cut--;
      }
      const part = rest.slice(0,cut);
      rest = rest.slice(cut).trimStart();
      let failed = false;
      function fallback() {
        if (seq !== speechSeq || failed) return;
        failed = true;
        speechAudio = null;
        fallbackSpeak(part, next);
      }
      try {
        const a = new Audio("/kids-api/tts?text="+encodeURIComponent(part));
        speechAudio = a;
        a.onplay = () => { if (seq === speechSeq) setOrbState("speaking"); };
        a.onended = () => { if (!failed) next(); };
        a.onerror = fallback;
        a.play()?.catch(fallback);
      } catch (_) { fallback(); }
    }
    next();
  }

  function stopSpeech() {
    speechSeq++;
    if (speechAudio) {
      try { speechAudio.pause(); speechAudio.src = ""; } catch (_) {}
      speechAudio = null;
    }
    if ("speechSynthesis" in window) {
      try { window.speechSynthesis.cancel(); } catch (_) {}
    }
    setOrbState("idle");
  }

  function setOrbState(mode) {
    state.orbState = mode;
    document.querySelectorAll(".astra-orb").forEach((o) => {
      o.classList.remove("speaking", "thinking");
      if (mode === "speaking" || mode === "thinking") o.classList.add(mode);
    });
  }

  function fmtTime12(d) {
    let h = d.getHours();
    const m = String(d.getMinutes()).padStart(2, "0");
    const ampm = h >= 12 ? "PM" : "AM";
    h = h % 12 || 12;
    return `${h}:${m} ${ampm}`;
  }

  function fmtDur(sec) {
    const s = Math.max(0, Math.round(Number(sec || 0)));
    if (!s) return "";
    const m = Math.floor(s / 60);
    const r = s % 60;
    return `${m}:${String(r).padStart(2, "0")}`;
  }

  async function api(url, opts = {}) {
    const res = await fetch(url, {
      method: opts.method || "GET",
      headers: opts.body ? { "Content-Type": "application/json" } : undefined,
      body: opts.body ? JSON.stringify(opts.body) : undefined,
      cache: "no-store",
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data?.error?.message || data?.detail || `HTTP ${res.status}`);
    return data;
  }

  function allMedia() { return state.data.stories || []; }
  function bedtimeStories() { return allMedia().filter((x) => (x.media_type || "bedtime") === "bedtime"); }
  function musicItems() { return allMedia().filter((x) => x.media_type === "music"); }
  function videoItems() { return allMedia().filter((x) => x.media_type === "video"); }

  function stopAllAudio() {
    audioEl.pause();
    audioEl.removeAttribute("src");
    audioOwner = "";
    state.listenTrack = null;
    state.bedtimeTrack = null;
    state.bedtimeCalming = null;
  }

  async function refreshState(force = false) {
    try {
      const d = await api(`/kids-api/state${force ? "?force=1" : ""}`);
      state.data = d;
      if(state.view==="games")window.dispatchEvent(new Event("kids-catalog"));
      if (["mystuff","saved","build","games","create","explore","challenges"].includes(state.view) &&
          (d.entertainment_locked || d.profile?.entertainment_locked ||
           (!["mystuff","saved"].includes(state.view) && !d.profile?.enabled_apps?.includes(state.view)))) {
        navigate("home");
      }
      state.online = true;
      updateChrome();
      if (state.view === "home" || state.view === "listen" || state.view === "routines" || (state.view === "watch" && !state.selectedShow)) {
        renderView();
      }
      if (state.view === "bedtime") renderBedtime();
    } catch (_) {
      state.online = false;
      updateChrome();
    }
  }

  function updateChrome() {
    const p = state.data.profile || {};
    const talkLbl = document.getElementById("talk-dad-label");
    if (talkLbl) talkLbl.textContent = p.talk_label || "Talk to Dad";
    const conn = document.getElementById("conn-pill");
    if (conn) conn.textContent = state.online ? "📶" : "⚠️";
  }

  function updateClocks() {
    const now = new Date();
    const t = fmtTime12(now);
    const dt = now.toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" });
    const ct = document.getElementById("header-clock-time");
    const cd = document.getElementById("header-clock-date");
    if (ct) ct.textContent = t;
    if (cd) cd.textContent = dt;
    const bc = document.getElementById("bedtime-big-clock");
    if (bc) bc.textContent = t;
  }

  // ==================== MULTICOLOR ILLUSTRATED TILE SVG ICONS ====================
  const TILE_SVGS = {
    games: `<svg viewBox="0 0 80 80" width="64" height="64"><rect x="10" y="24" width="60" height="36" rx="18" fill="#DDD6FE" stroke="#FFFFFF" stroke-width="2.5"/><path d="M26 36v12M20 42h12" stroke="#5B21B6" stroke-width="4.5" stroke-linecap="round"/><circle cx="52" cy="37" r="3.5" fill="#EC4899"/><circle cx="58" cy="43" r="3.5" fill="#22C55E"/><circle cx="46" cy="43" r="3.5" fill="#3B82F6"/><circle cx="52" cy="49" r="3.5" fill="#FACC15"/></svg>`,
    watch: `<svg viewBox="0 0 80 80" width="64" height="64"><rect x="12" y="24" width="56" height="40" rx="8" fill="#BAE6FD" stroke="#FFFFFF" stroke-width="2.5"/><path d="M12 24l12-10h12l-12 10M34 24l12-10h12l-12 10" fill="#1D4ED8"/><polygon points="34,36 52,44 34,52" fill="#1D4ED8"/></svg>`,
    listen: `<svg viewBox="0 0 80 80" width="64" height="64"><path d="M18 46a22 22 0 0144 0" fill="none" stroke="#FBCFE8" stroke-width="6" stroke-linecap="round"/><rect x="12" y="42" width="14" height="22" rx="7" fill="#F472B6" stroke="#FFF" stroke-width="2"/><rect x="54" y="42" width="14" height="22" rx="7" fill="#F472B6" stroke="#FFF" stroke-width="2"/><path d="M35 54V36l14-4v18" fill="none" stroke="#FEF08A" stroke-width="3.5" stroke-linecap="round"/><circle cx="32" cy="54" r="4" fill="#FEF08A"/><circle cx="46" cy="50" r="4" fill="#FEF08A"/></svg>`,
    learn: `<svg viewBox="0 0 80 80" width="64" height="64"><path d="M12 24q14-6 28 4 14-10 28-4v36q-14-6-28 4-14-10-28-4z" fill="#DCFCE7" stroke="#FFFFFF" stroke-width="2.5"/><line x1="40" y1="28" x2="40" y2="62" stroke="#15803D" stroke-width="3"/><line x1="20" y1="36" x2="34" y2="38" stroke="#22C55E" stroke-width="3" stroke-linecap="round"/><line x1="46" y1="38" x2="60" y2="36" stroke="#22C55E" stroke-width="3" stroke-linecap="round"/></svg>`,
    create: `<svg viewBox="0 0 80 80" width="64" height="64"><circle cx="38" cy="42" r="24" fill="#FEF3C7" stroke="#FFFFFF" stroke-width="2.5"/><circle cx="28" cy="34" r="5" fill="#EF4444"/><circle cx="40" cy="28" r="5" fill="#3B82F6"/><circle cx="50" cy="36" r="5" fill="#22C55E"/><circle cx="30" cy="49" r="5" fill="#A855F7"/><path d="M46 54l18-24 5 4-18 24z" fill="#F59E0B" stroke="#78350F" stroke-width="2"/></svg>`,
    explore: `<svg viewBox="0 0 80 80" width="64" height="64"><path d="M56 18c-14 2-24 12-30 24l12 12c12-6 22-16 24-30z" fill="#E0F2FE" stroke="#FFF" stroke-width="2.5"/><circle cx="46" cy="34" r="6" fill="#38BDF8" stroke="#1E3A8A" stroke-width="2.5"/><path d="M22 46l-8 14 14-8z" fill="#FACC15"/></svg>`,
    challenges: `<svg viewBox="0 0 80 80" width="64" height="64"><path d="M24 20h32v18a16 16 0 01-32 0z" fill="#FEF08A" stroke="#FFF" stroke-width="2.5"/><path d="M24 24H14c0 10 4 14 10 14M56 24h10c0 10-4 14-10 14" fill="none" stroke="#FDE047" stroke-width="4"/><rect x="34" y="52" width="12" height="8" fill="#FACC15"/><rect x="24" y="60" width="32" height="7" rx="3" fill="#F59E0B"/><polygon points="40,26 43,33 50,33 44,37 46,44 40,40 34,44 36,37 30,33 37,33" fill="#CA8A04"/></svg>`,
    bedtime: `<svg viewBox="0 0 80 80" width="64" height="64"><polygon points="40,14 48,30 66,32 52,44 56,62 40,53 24,62 28,44 14,32 32,30" fill="#FEF08A" stroke="#FFF" stroke-width="2.5"/><circle cx="34" cy="38" r="2.5" fill="#1E1B4B"/><circle cx="46" cy="38" r="2.5" fill="#1E1B4B"/><path d="M35 45q5 4 10 0" fill="none" stroke="#1E1B4B" stroke-width="2.5" stroke-linecap="round"/></svg>`,
    build: `<svg viewBox="0 0 80 80" width="64" height="64"><rect x="16" y="42" width="24" height="18" rx="3" fill="#C4B5FD" stroke="#FFF" stroke-width="2"/><rect x="40" y="42" width="24" height="18" rx="3" fill="#A78BFA" stroke="#FFF" stroke-width="2"/><rect x="28" y="24" width="24" height="18" rx="3" fill="#DDD6FE" stroke="#FFF" stroke-width="2"/><rect x="32" y="19" width="6" height="5" rx="1.5" fill="#EDE9FE"/><rect x="42" y="19" width="6" height="5" rx="1.5" fill="#EDE9FE"/></svg>`,
    discover: `<svg viewBox="0 0 80 80" width="64" height="64"><path d="M40 62V32" stroke="#86EFAC" stroke-width="5" stroke-linecap="round"/><path d="M40 42C22 42 18 28 24 20c12 0 18 8 16 22z" fill="#4ADE80" stroke="#FFF" stroke-width="2"/><path d="M40 38C58 38 62 24 56 16c-12 0-18 8-16 22z" fill="#2DD4BF" stroke="#FFF" stroke-width="2"/></svg>`,
  };

  const TILES = [
    { key: "games",      title: "Games",      c1: "#8B5CF6", c2: "#5B21B6", rim: "#C4B5FD" },
    { key: "watch",      title: "Watch",      c1: "#3B82F6", c2: "#1D4ED8", rim: "#93C5FD" },
    { key: "listen",     title: "Listen",     c1: "#EC4899", c2: "#9D174D", rim: "#F9A8D4" },
    { key: "learn",      title: "Learn",      c1: "#22C55E", c2: "#15803D", rim: "#86EFAC" },
    { key: "create",     title: "Create",     c1: "#F59E0B", c2: "#B45309", rim: "#FDE68A" },
    { key: "explore",    title: "Explore",    c1: "#2563EB", c2: "#1E3A8A", rim: "#93C5FD" },
    { key: "challenges", title: "Challenges", c1: "#CA8A04", c2: "#713F12", rim: "#FEF08A" },
    { key: "bedtime",    title: "Bedtime",    c1: "#4F46E5", c2: "#1E1B4B", rim: "#A5B4FC" },
    { key: "build",      title: "Build",      c1: "#7C3AED", c2: "#4C1D95", rim: "#DDD6FE" },
    { key: "discover",   title: "Discover",   c1: "#0D9488", c2: "#115E59", rim: "#99F6E4" },
  ];

  // ==================== NAVIGATION ====================
  function navigate(view) {
    const profile = state.data.profile || {};
    if (["mystuff","saved","build","games","create","explore","challenges"].includes(view) &&
        (state.data.entertainment_locked || profile.entertainment_locked ||
         (!["mystuff","saved"].includes(view) && !profile.enabled_apps?.includes(view)))) {
      toast("This activity is paused.");
      return;
    }
    if (typeof state.activeCleanup === "function") {
      try { state.activeCleanup(); } catch (_) {}
      state.activeCleanup = null;
    }
    stopSpeech();
    if (view === "watch") stopAllAudio();
    state.view = view;
    if (view !== "watch") state.selectedShow = null;

    const moonBtn = document.getElementById("kids-moon-btn");
    if (moonBtn) moonBtn.classList.toggle("hidden", view !== "home");

    const bedOverlay = document.getElementById("bedtime-overlay");
    if (view === "bedtime") {
      bedOverlay.classList.remove("hidden");
      renderBedtime();
    } else {
      bedOverlay.classList.add("hidden");
    }

    document.querySelectorAll(".rail-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.view === view);
    });

    if (view !== "bedtime") renderView();
    if (view === "routines") refreshState(false);
  }

  function renderView() {
    const stage = document.getElementById("kids-stage");
    if (!stage) return;
    if (typeof state.activeCleanup === "function") {
      try { state.activeCleanup(); } catch (_) {}
      state.activeCleanup = null;
    }
    stage.textContent = "";

    if (state.view === "home") return renderHome(stage);
    if (state.view === "watch") return renderWatch(stage);
    if (state.view === "listen") return renderListen(stage);
    if (state.view === "chat") return renderChat(stage);
    if (state.view === "saved") return renderMyStuff(stage);
    if (state.view === "routines") return renderRoutines(stage);
    if (modules[state.view]) {
      const cleanup = modules[state.view](stage);
      if (typeof cleanup === "function") state.activeCleanup = cleanup;
      return;
    }
    renderPlaceholder(stage, state.view);
  }

  // ==================== 1. HOME VIEW ====================
  function renderHome(stage) {
    const p = state.data.profile || {};
    const name = p.child_name || "Jensen";
    const locked = Boolean(state.data.entertainment_locked || p.entertainment_locked);
    const enabled = new Set(p.enabled_apps || TILES.map((t) => t.key));

    const orb = el("div", {
      class: `astra-orb ${state.orbState}`,
      onClick: () => speak(`Hey ${name}! ${p.greeting_subtitle || "What do you want to do tonight?"}`),
    }, el("div", { class: "orb-eyes" }, el("div", { class: "orb-eye" }), el("div", { class: "orb-eye" })));

    const subText = state.bannerMsg || (locked
      ? `Quiet time is active — Bedtime & ${p.talk_label || "Talk to Dad"} are open!`
      : (p.greeting_subtitle || "What do you want to do tonight?"));

    const grid = el("div", { class: "tiles-grid" }, ...TILES.map((t) => {
      const allowed = enabled.has(t.key) && (!locked || t.key === "bedtime");
      return el("button", {
        type: "button",
        class: `app-tile${allowed ? "" : " locked-tile"}`,
        style: `--c1:${t.c1};--c2:${t.c2};--rim:${t.rim}`,
        onClick: () => {
          if (!allowed) return;
          navigate(t.key);
        },
      },
        el("div", { class: "tile-icon", html: TILE_SVGS[t.key] || "" }),
        el("div", { class: "tile-title" }, t.title)
      );
    }));

    stage.appendChild(
      el("div", { class: "home-wrap" },
        el("div", { class: "home-hero" },
          orb,
          el("div", { class: "greeting-bubble" },
            el("h1", { class: "greeting-title" }, `Hey ${name}! ✨`),
            el("p", { class: "greeting-sub" }, subText)
          ),
          latestUnseenDadMsg ? el("button", {
            type: "button",
            class: "pill-btn active",
            style: "min-height:54px;padding:8px 18px;font-size:16px;border:2px solid #FEF08A;background:linear-gradient(135deg,#0284C7,#2563EB);box-shadow:0 0 22px rgba(56,189,248,0.65)",
            onClick: () => showIncomingDadMessageModal(latestUnseenDadMsg),
          }, `💙 New Message from ${latestUnseenDadMsg.sender_name || "Dad"}! Tap to Listen 🎙`) : null
        ),
        grid
      )
    );
  }

  // ==================== 2. WATCH VIEW (PLEX MOVIES & TV SHOWS + MY MOVIES + YOUTUBE — TRUE FULLSCREEN!) ====================
  function renderWatch(stage) {
    const plex = state.data.approved_plex || [];
    const movies = videoItems();
    const panel = el("div", { class: "kids-panel" });

    const head = el("div", { class: "panel-head" },
      el("button", {
        type: "button",
        class: `pill-btn${state.watchTab === "plex" ? " active" : ""}`,
        onClick: () => { state.watchTab = "plex"; state.selectedShow = null; renderView(); },
      }, `🎬 Plex (${plex.length})`),
      el("button", {
        type: "button",
        class: `pill-btn purple${state.watchTab === "movies" ? " active" : ""}`,
        onClick: () => { state.watchTab = "movies"; state.selectedShow = null; renderView(); },
      }, `🎞 My Movies (${movies.length})`),
      el("button", {
        type: "button",
        class: `pill-btn red${state.watchTab === "youtube" ? " active" : ""}`,
        onClick: () => { state.watchTab = "youtube"; state.selectedShow = null; renderView(); },
      }, "▶ YouTube"),
      el("div", { style: "flex:1" }),
      el("button", {
        type: "button",
        class: "pill-btn",
        onClick: async () => { toast("Syncing Watch library…"); await refreshState(true); toast("Updated!"); },
      }, "↻ Refresh")
    );
    panel.appendChild(head);

    if (state.watchTab === "plex") {
      if (state.selectedShow) {
        renderShowEpisodes(panel);
      } else if (!plex.length) {
        panel.appendChild(el("div", { style: "margin:auto;text-align:center;max-width:480px" },
          el("div", { style: "font-size:52px" }, "🎬"),
          el("h2", {}, "No Approved Plex Movies or Shows Yet"),
          el("p", { style: "color:#A9C4E4" }, "Open NEXUS → ASTRA-KIDS (JUNIOR) to approve Plex movies, shows, or tags for Jensen.")
        ));
      } else {
        const grid = el("div", { class: "scroll-grid" }, ...plex.map((it, idx) => {
          const isShow = String(it.kind || it.type || "movie").toLowerCase() === "show";
          const bg = idx % 3 === 0 ? "#1D4ED8" : idx % 3 === 1 ? "#6D28D9" : "#0F766E";
          return el("button", {
            type: "button",
            class: "media-card",
            style: `background:linear-gradient(180deg,${bg},#0B1026)`,
            onClick: () => openPlexItem(it),
          },
            it.poster_url ? el("img", { src: it.poster_url, alt: it.title }) : el("div", { class: "card-fallback" }, isShow ? "📺" : "🎬"),
            el("div", { class: "card-badge-tr" }, (isShow ? "TV SHOW" : "MOVIE") + (it.year ? ` · ${it.year}` : "")),
            el("div", { class: "card-scrim" }),
            el("div", { class: "card-meta" },
              el("div", { class: "card-title" }, it.title || it.name || "Movie"),
              el("div", { class: "card-sub" }, isShow ? "📺 Tap for Episodes" : "▶ Tap to Watch Fullscreen")
            )
          );
        }));
        panel.appendChild(grid);
      }
    } else if (state.watchTab === "movies") {
      if (!movies.length) {
        panel.appendChild(el("div", { style: "margin:auto;text-align:center;max-width:480px" },
          el("div", { style: "font-size:52px" }, "🎞"),
          el("h2", {}, "No Uploaded Movies Yet"),
          el("p", { style: "color:#A9C4E4" }, "Upload MP4 / MOV / WEBM videos in NEXUS → Media Upload & Library and assign them to Watch (Movie).")
        ));
      } else {
        panel.appendChild(el("div", { class: "scroll-grid" }, ...movies.map((m, idx) => {
          const bg = idx % 3 === 0 ? "#7E22CE" : idx % 3 === 1 ? "#2563EB" : "#0F766E";
          return el("button", {
            type: "button",
            class: "media-card",
            style: `background:linear-gradient(180deg,${bg},#0B1026)`,
            onClick: () => launchFullscreenVideo(m.media_url || m.audio_url, m.title, false),
          },
            m.cover_url ? el("img", { src: m.cover_url, alt: m.title }) : el("div", { class: "card-fallback" }, "🎬"),
            el("div", { class: "card-scrim" }),
            el("div", { class: "card-meta" },
              el("div", { class: "card-title" }, m.title),
              el("div", { class: "card-sub" }, "▶ Tap to Watch Fullscreen")
            )
          );
        })));
      }
    } else {
      // YouTube tab tuned cleanly for iPad Safari
      const ytWrap = el("div", { style: "flex:1;display:flex;flex-direction:column;gap:10px;min-height:0" });
      const ytSearch = el("input", { class: "ask-input", style: "background:rgba(255,255,255,0.10);padding:10px 14px;border-radius:16px", placeholder: "Search YouTube videos (e.g. Lamborghinis, Rocket launch, Dinosaurs)..." });
      const openYt = (q) => {
        const url = q ? `https://www.youtube.com/results?search_query=${encodeURIComponent(q)}` : "https://www.youtube.com/";
        window.open(url, "_blank", "noopener");
      };
      ytWrap.appendChild(
        el("div", { style: "display:flex;gap:8px;align-items:center" },
          ytSearch,
          el("button", { type: "button", class: "pill-btn red active", onClick: () => openYt(ytSearch.value.trim()) }, "🔍 Search YouTube ↗"),
          el("button", { type: "button", class: "pill-btn", onClick: () => openYt("") }, "▶ Open YouTube App ↗")
        )
      );
      const quickYt = [
        { title: "Lamborghini Supercars", q: "Lamborghini supercars for kids", icon: "🏎️", c: "#F59E0B" },
        { title: "NASA Rocket Launches", q: "NASA rocket launch kids", icon: "🚀", c: "#2563EB" },
        { title: "Dinosaurs World", q: "dinosaurs facts for kids", icon: "🦖", c: "#16A34A" },
        { title: "LEGO Master Builds", q: "cool LEGO builds for kids", icon: "🧱", c: "#8B5CF6" },
        { title: "Monster Jam Trucks", q: "Monster Jam trucks highlights", icon: "🛻", c: "#EF4444" },
        { title: "Cool Space Science", q: "solar system planets for kids", icon: "🪐", c: "#0D9488" },
      ];
      ytWrap.appendChild(el("div", { class: "scroll-grid" }, ...quickYt.map((c) =>
        el("button", {
          type: "button",
          class: "media-card",
          style: `height:170px;background:linear-gradient(180deg,${c.c},#0B1026)`,
          onClick: () => openYt(c.q),
        },
          el("div", { class: "card-fallback", style: "top:18px" }, c.icon),
          el("div", { class: "card-scrim" }),
          el("div", { class: "card-meta" },
            el("div", { class: "card-title" }, c.title),
            el("div", { class: "card-sub" }, "▶ Watch on YouTube")
          )
        )
      )));
      panel.appendChild(ytWrap);
    }

    stage.appendChild(panel);
  }

  async function openPlexItem(it) {
    const isShow = String(it.kind || it.type || "movie").toLowerCase() === "show";
    if (isShow) {
      state.selectedShow = it;
      state.showEpisodes = [];
      state.selectedSeason = -1;
      renderView();
      try {
        const res = await api(`/kids-api/plex/episodes/${encodeURIComponent(it.id)}`);
        state.showEpisodes = res.items || [];
        const seasons = [...new Set(state.showEpisodes.map((e) => Number(e.season ?? 1)))].sort((a, b) => a - b);
        state.selectedSeason = seasons.length ? seasons[0] : -1;
        renderView();
      } catch (ex) {
        toast(ex.message || "Could not load episodes from Plex.");
      }
      return;
    }
    state.currentEpIdx = -1;
    await playPlexMediaId(it.id, it.title || it.name || "Movie");
  }

  async function playPlexMediaId(id, title) {
    toast(`Starting ${title}…`);
    try {
      const res = await api(`/kids-api/plex/play/${encodeURIComponent(id)}`, { method: "POST" });
      if (!res.stream_url) throw new Error("Stream unavailable.");
      launchFullscreenVideo(res.stream_url, title, state.currentEpIdx >= 0);
    } catch (ex) {
      toast(ex.message || "Could not play Plex video.");
    }
  }

  function renderShowEpisodes(panel) {
    const show = state.selectedShow;
    const all = state.showEpisodes || [];
    const seasons = [...new Set(all.map((e) => Number(e.season ?? 1)))].sort((a, b) => a - b);
    const filtered = state.selectedSeason < 0 ? all : all.filter((e) => Number(e.season ?? 1) === state.selectedSeason);

    panel.appendChild(
      el("div", { class: "panel-head" },
        el("button", { type: "button", class: "pill-btn", onClick: () => { state.selectedShow = null; renderView(); } }, "← All Plex"),
        el("h2", { class: "panel-title" }, `📺 ${show.title || show.name}`),
        el("div", { style: "flex:1" }),
        all.length ? el("button", {
          type: "button",
          class: "pill-btn pink active",
          onClick: () => {
            const pick = Math.floor(Math.random() * all.length);
            state.currentEpIdx = pick;
            const ep = all[pick];
            playPlexMediaId(ep.id, `${show.title} — S${ep.season ?? 1}·E${ep.episode ?? ""} ${ep.name}`);
          },
        }, "🔀 Random Episode") : null
      )
    );

    if (seasons.length > 1) {
      panel.appendChild(el("div", { class: "panel-head" }, ...seasons.map((sn) =>
        el("button", {
          type: "button",
          class: `pill-btn${state.selectedSeason === sn ? " active" : ""}`,
          style: "height:32px;font-size:13px",
          onClick: () => { state.selectedSeason = sn; renderView(); },
        }, sn === 0 ? "Specials" : `Season ${sn}`)
      )));
    }

    if (!all.length) {
      panel.appendChild(el("div", { style: "margin:auto;text-align:center" },
        el("div", { style: "font-size:44px" }, "📺"),
        el("p", { style: "color:#93C5FD;font-weight:800" }, "Loading episodes from Plex…")
      ));
      return;
    }

    panel.appendChild(
      el("div", { class: "scroll-grid", style: "grid-template-columns:repeat(auto-fill,minmax(250px,1fr))" },
        ...filtered.map((ep, idx) => {
          const allIdx = all.findIndex((x) => x.id === ep.id);
          const mins = ep.duration ? Math.max(1, Math.round(Number(ep.duration) / 60000)) : 0;
          const bg = idx % 3 === 0 ? "#1E3A8A" : idx % 3 === 1 ? "#4C1D95" : "#115E59";
          return el("button", {
            type: "button",
            class: "media-card",
            style: `height:128px;background:linear-gradient(180deg,${bg},#0D132B);justify-content:flex-start;gap:4px`,
            onClick: () => {
              state.currentEpIdx = allIdx;
              playPlexMediaId(ep.id, `${show.title} — S${ep.season ?? 1}·E${ep.episode ?? ""} ${ep.name}`);
            },
          },
            el("div", { style: "display:flex;align-items:center;gap:6px;width:100%" },
              el("span", { style: "background:#3B82F6;padding:2px 8px;border-radius:10px;font-size:11px;font-weight:800" }, `S${ep.season ?? 1}·E${ep.episode ?? (idx + 1)}`),
              mins ? el("span", { style: "color:#93C5FD;font-size:11px;font-weight:700" }, `${mins}m`) : null,
              el("span", { style: "margin-left:auto;color:#4ADE80;font-size:12px;font-weight:800" }, "▶ Play")
            ),
            el("div", { class: "card-title", style: "white-space:nowrap;overflow:hidden;text-overflow:ellipsis;width:100%" }, ep.name || "Episode"),
            el("div", { style: "font-size:11px;color:#CBD5F5;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden" }, ep.summary || "Tap to play fullscreen!")
          );
        })
      )
    );
  }

  // ==================== TRUE FULLSCREEN VIDEO PLAYER (iPad Native + Custom Chrome) ====================
  function launchFullscreenVideo(streamUrl, title, hasNextEp) {
    stopAllAudio();
    const host = document.getElementById("fs-video-overlay");
    host.textContent = "";
    host.classList.remove("hidden", "fs-hidden-ui");

    const vid = el("video", {
      class: "fs-video-el",
      src: streamUrl,
      playsinline: "true",
      "webkit-playsinline": "true",
      autoplay: "true",
    });

    let hideT = null;
    const pokeUi = () => {
      host.classList.remove("fs-hidden-ui");
      clearTimeout(hideT);
      if (!vid.paused) hideT = setTimeout(() => host.classList.add("fs-hidden-ui"), 4200);
    };

    const closePlayer = () => {
      clearTimeout(hideT);
      vid.pause();
      vid.removeAttribute("src");
      host.classList.add("hidden");
      host.textContent = "";
      if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
    };

    const playNext = () => {
      const eps = state.showEpisodes || [];
      if (state.currentEpIdx >= 0 && state.currentEpIdx + 1 < eps.length) {
        state.currentEpIdx++;
        const ep = eps[state.currentEpIdx];
        const showTitle = state.selectedShow ? `${state.selectedShow.title} — ` : "";
        playPlexMediaId(ep.id, `${showTitle}S${ep.season ?? 1}·E${ep.episode ?? ""} ${ep.name}`);
      } else {
        closePlayer();
      }
    };

    vid.addEventListener("click", () => {
      if (host.classList.contains("fs-hidden-ui")) pokeUi();
      else host.classList.add("fs-hidden-ui");
    });
    vid.addEventListener("ended", playNext);

    const playBtn = el("button", {
      type: "button",
      class: "round-ctrl play-main",
      style: "background:#3B82F6;border-color:#93C5FD",
      onClick: () => { if (vid.paused) vid.play(); else vid.pause(); pokeUi(); },
    }, "⏸");

    const curLbl = el("span", { style: "font-size:12px;font-weight:800;min-width:44px" }, "0:00");
    const durLbl = el("span", { style: "font-size:12px;font-weight:800;min-width:44px" }, "0:00");
    const seek = el("input", { type: "range", min: 0, max: 1000, value: 0, style: "flex:1;accent-color:#38BDF8" });
    seek.addEventListener("input", () => {
      if (vid.duration) vid.currentTime = (Number(seek.value) / 1000) * vid.duration;
      pokeUi();
    });

    vid.addEventListener("play", () => { playBtn.textContent = "⏸"; pokeUi(); });
    vid.addEventListener("pause", () => { playBtn.textContent = "▶"; clearTimeout(hideT); host.classList.remove("fs-hidden-ui"); });
    vid.addEventListener("timeupdate", () => {
      curLbl.textContent = fmtDur(vid.currentTime);
      if (vid.duration) {
        durLbl.textContent = fmtDur(vid.duration);
        seek.value = Math.round((vid.currentTime / vid.duration) * 1000);
      }
    });

    const nativeFsBtn = el("button", {
      type: "button",
      class: "pill-btn",
      onClick: () => {
        if (vid.webkitEnterFullscreen) { try { vid.webkitEnterFullscreen(); return; } catch (_) {} }
        if (host.requestFullscreen) host.requestFullscreen().catch(() => {});
      },
    }, "⛶ iPad Fullscreen");

    const canNext = hasNextEp && state.currentEpIdx >= 0 && state.currentEpIdx + 1 < (state.showEpisodes || []).length;

    host.appendChild(vid);
    host.appendChild(
      el("div", { class: "fs-top-bar" },
        el("button", { type: "button", class: "fs-back-btn", onClick: closePlayer }, state.selectedShow ? "✕ Back to Episodes" : "✕ Back to Watch"),
        el("div", { class: "fs-title-chip" }, title || "Video"),
        el("div", { style: "flex:1" }),
        canNext ? el("button", { type: "button", class: "pill-btn active", onClick: playNext }, "⏭ Next Episode") : null,
        nativeFsBtn
      )
    );
    host.appendChild(
      el("div", { class: "fs-bottom-bar" },
        el("button", { type: "button", class: "round-ctrl", onClick: () => { vid.currentTime = Math.max(0, vid.currentTime - 15); pokeUi(); } }, "⏪"),
        playBtn,
        el("button", { type: "button", class: "round-ctrl", onClick: () => { vid.currentTime = Math.min(vid.duration || 0, vid.currentTime + 15); pokeUi(); } }, "⏩"),
        curLbl,
        seek,
        durLbl
      )
    );
    vid.play().catch(() => {});
    pokeUi();
  }

  // ==================== 3. LISTEN MUSIC & AUDIO PLAYER ====================
  function renderListen(stage) {
    const songs = musicItems();
    const stories = bedtimeStories();
    const all = [...songs, ...stories];
    const list = state.listenTab === "music" ? songs : state.listenTab === "stories" ? stories : all;

    const panel = el("div", { class: "kids-panel" });
    panel.appendChild(
      el("div", { class: "panel-head" },
        el("h2", { class: "panel-title", style: "color:#F9A8D4" }, "🎧 LISTEN"),
        el("button", { type: "button", class: `pill-btn pink${state.listenTab === "music" ? " active" : ""}`, onClick: () => { state.listenTab = "music"; renderView(); } }, `🎵 Songs (${songs.length})`),
        el("button", { type: "button", class: `pill-btn${state.listenTab === "stories" ? " active" : ""}`, onClick: () => { state.listenTab = "stories"; renderView(); } }, `📖 Stories (${stories.length})`),
        el("button", { type: "button", class: `pill-btn${state.listenTab === "all" ? " active" : ""}`, onClick: () => { state.listenTab = "all"; renderView(); } }, `✨ All (${all.length})`),
        el("div", { style: "flex:1" }),
        list.length ? el("button", { type: "button", class: "pill-btn green", onClick: () => playListenTrack(list[0], list) }, "▶ Play All") : null,
        el("button", { type: "button", class: "pill-btn", onClick: () => refreshState(true) }, "↻ Refresh")
      )
    );

    if (!list.length) {
      panel.appendChild(el("div", { style: "margin:auto;text-align:center;max-width:480px" },
        el("div", { style: "font-size:52px" }, "🎵"),
        el("h2", {}, "No Songs or Audio Yet"),
        el("p", { style: "color:#CBD5F5" }, "Upload MP3 songs or bedtime stories in NEXUS → Media Upload & Library.")
      ));
    } else {
      panel.appendChild(
        el("div", { class: "scroll-grid" }, ...list.map((tr, idx) => {
          const isSong = (tr.media_type || "bedtime") === "music";
          const isCur = state.listenTrack && state.listenTrack.id === tr.id;
          const colors = isSong ? ["#EC4899","#8B5CF6","#06B6D4","#F59E0B"] : ["#4338CA","#6D28D9","#0F766E"];
          return el("button", {
            type: "button",
            class: `media-card${isCur ? " playing" : ""}`,
            style: `height:192px;background:linear-gradient(180deg,${colors[idx % colors.length]},#111632)`,
            onClick: () => playListenTrack(tr, list),
          },
            tr.cover_url ? el("img", { src: tr.cover_url, alt: tr.title }) : el("div", { class: "card-fallback" }, isSong ? "🎵" : "📖"),
            el("div", { class: "card-badge-tl" }, isSong ? "🎵 SONG" : "📖 STORY"),
            tr.duration_sec ? el("div", { class: "card-badge-tr" }, fmtDur(tr.duration_sec)) : null,
            el("div", { class: "card-scrim" }),
            el("div", { class: "card-meta" },
              el("div", { class: "card-title" }, tr.title),
              el("div", { class: "card-sub" }, isCur && !audioEl.paused ? "🔊 Now Playing" : (tr.description || "Tap to play"))
            )
          );
        }))
      );
    }

    if (state.listenTrack) {
      const seek = el("input", { type: "range", min: 0, max: 1000, value: audioEl.duration ? Math.round((audioEl.currentTime / audioEl.duration) * 1000) : 0 });
      seek.addEventListener("input", () => { if (audioEl.duration) audioEl.currentTime = (Number(seek.value) / 1000) * audioEl.duration; });
      const curSpan = el("span", {}, fmtDur(audioEl.currentTime) || "0:00");
      const durSpan = el("span", {}, fmtDur(audioEl.duration || state.listenTrack.duration_sec) || "0:00");
      const playBtn = el("button", { type: "button", class: "round-ctrl play-main", onClick: () => { if (audioEl.paused) audioEl.play(); else audioEl.pause(); renderView(); } }, audioEl.paused ? "▶" : "⏸");

      const onTick = () => {
        curSpan.textContent = fmtDur(audioEl.currentTime) || "0:00";
        if (audioEl.duration) {
          durSpan.textContent = fmtDur(audioEl.duration);
          seek.value = Math.round((audioEl.currentTime / audioEl.duration) * 1000);
        }
      };
      audioEl.addEventListener("timeupdate", onTick);
      state.activeCleanup = () => audioEl.removeEventListener("timeupdate", onTick);

      panel.appendChild(
        el("div", { class: "now-playing-bar" },
          el("div", { class: "np-info" },
            el("div", { class: "np-title" }, `🎵 ${state.listenTrack.title}`),
            el("div", { class: "np-seek-row" }, curSpan, seek, durSpan)
          ),
          el("button", { type: "button", class: "round-ctrl", onClick: () => stepListen(-1, list) }, "⏮"),
          playBtn,
          el("button", { type: "button", class: "round-ctrl", onClick: () => stepListen(1, list) }, "⏭"),
          el("button", { type: "button", class: "round-ctrl", style: state.listenShuffle ? "background:#3B82F6" : "", onClick: () => { state.listenShuffle = !state.listenShuffle; renderView(); } }, "🔀"),
          el("button", { type: "button", class: "round-ctrl", style: "background:rgba(239,68,68,0.35)", onClick: () => { stopAllAudio(); renderView(); } }, "⏹")
        )
      );
    }

    stage.appendChild(panel);
  }

  function playListenTrack(track, playlist) {
    if (!track) return;
    if (state.listenTrack && state.listenTrack.id === track.id && audioOwner === "listen") {
      if (audioEl.paused) audioEl.play(); else audioEl.pause();
      renderView();
      return;
    }
    audioOwner = "listen";
    state.listenTrack = track;
    state.bedtimeTrack = null;
    state.bedtimeCalming = null;
    audioEl.src = track.audio_url || track.media_url;
    audioEl.onended = () => stepListen(1, playlist || musicItems());
    audioEl.play().catch(() => toast("Tap Play to start audio."));
    renderView();
  }

  function stepListen(delta, playlist) {
    const list = (playlist && playlist.length) ? playlist : [...musicItems(), ...bedtimeStories()];
    if (!list.length) return;
    if (state.listenShuffle && list.length > 1) {
      const pick = Math.floor(Math.random() * list.length);
      return playListenTrack(list[pick], list);
    }
    const idx = state.listenTrack ? list.findIndex((x) => x.id === state.listenTrack.id) : -1;
    playListenTrack(list[(idx + delta + list.length) % list.length], list);
  }

  // ==================== 4. BEDTIME EXPERIENCE ====================
  function renderBedtime() {
    const host = document.getElementById("bedtime-overlay");
    if (!host) return;
    host.textContent = "";
    const stories = bedtimeStories();
    const calming = state.data.calming_sounds || [];
    const lights = state.data.lights || [
      { key: "ceiling", label: "CEILING", icon: "💡", on: false, ids: [] },
      { key: "lamp", label: "LAMP", icon: "🛋️", on: false, ids: [] },
      { key: "strip", label: "STRIP", icon: "🌈", on: false, ids: [] },
    ];
    const p = state.data.profile || {};

    host.appendChild(
      el("div", { class: "panel-head" },
        el("button", { type: "button", class: "pill-btn", onClick: () => navigate("home") }, "← Home"),
        el("div", { class: "bed-clock", id: "bedtime-big-clock", style: "margin-left:8px" }, fmtTime12(new Date())),
        el("div", { style: "flex:1" }),
        ...[15, 30, 45].map((m) =>
          el("button", {
            type: "button",
            class: `pill-btn${state.sleepTimerMin === m ? " active" : ""}`,
            onClick: () => setSleepTimer(state.sleepTimerMin === m ? 0 : m),
          }, state.sleepTimerMin === m ? `⏱ ${m}m ✓` : `⏱ ${m}m`)
        ),
        el("button", { type: "button", class: "talk-dad-btn", onClick: openTalkToDadModal }, `🎙 ${p.talk_label || "Talk to Dad"}`)
      )
    );

    const leftCard = el("div", { class: "bed-card" },
      el("div", { class: "panel-head" },
        el("h3", { class: "panel-title", style: "font-size:18px;color:#C7D2FE" }, `📖 Bedtime Stories (${stories.length})`),
        el("div", { style: "flex:1" }),
        (state.bedtimeTrack || state.bedtimeCalming) ? el("button", { type: "button", class: "pill-btn", style: "height:32px;background:rgba(239,68,68,0.35)", onClick: () => { stopAllAudio(); renderBedtime(); } }, "⏹ Stop Audio") : null
      ),
      stories.length
        ? el("div", { class: "scroll-grid", style: "grid-template-columns:repeat(auto-fill,minmax(160px,1fr))" },
            ...stories.map((s) => {
              const active = state.bedtimeTrack && state.bedtimeTrack.id === s.id;
              return el("button", {
                type: "button",
                class: `media-card${active ? " playing" : ""}`,
                style: "height:170px;background:linear-gradient(180deg,#4338CA,#1E1B4B)",
                onClick: () => {
                  audioOwner = "bedtime";
                  state.bedtimeTrack = s;
                  state.bedtimeCalming = null;
                  state.listenTrack = null;
                  audioEl.src = s.audio_url;
                  audioEl.onended = () => { state.bedtimeTrack = null; renderBedtime(); };
                  audioEl.play().catch(() => {});
                  renderBedtime();
                },
              },
                s.cover_url ? el("img", { src: s.cover_url, alt: s.title }) : el("div", { class: "card-fallback" }, "📖"),
                el("div", { class: "card-scrim" }),
                el("div", { class: "card-meta" },
                  el("div", { class: "card-title" }, s.title),
                  el("div", { class: "card-sub" }, active ? "🔊 Playing Story" : (fmtDur(s.duration_sec) || "Tap to listen"))
                )
              );
            }))
        : el("p", { style: "color:#A5B4FC" }, "No bedtime stories uploaded yet. Upload in NEXUS → Media Upload & Library."),
      el("div", { style: "margin-top:auto" },
        el("div", { class: "ctrl-label", style: "margin-bottom:6px;color:#A5B4FC" }, `${p.child_name || "Jensen"}'s Bedroom Lights`),
        el("div", { class: "lights-row" }, ...lights.map((lg) =>
          el("button", {
            type: "button",
            class: `light-pill${lg.on ? " is-on" : ""}`,
            onClick: async () => {
              const nextAct = lg.on ? "off" : "on";
              lg.on = !lg.on;
              renderBedtime();
              try {
                const res = await api("/kids-api/lights/toggle", { method: "POST", body: { group: lg.key, action: nextAct } });
                if (res.lights) state.data.lights = res.lights;
                renderBedtime();
              } catch (ex) {
                toast(ex.message || "Light control unavailable.");
              }
            },
          }, el("span", { style: "font-size:22px" }, lg.icon), el("span", {}, lg.label), el("span", { style: "font-size:11px;opacity:0.8" }, lg.on ? "ON" : "OFF"))
        ))
      )
    );

    const rightCard = el("div", { class: "bed-card" },
      el("div", { class: "panel-head" },
        el("h3", { class: "panel-title", style: "font-size:18px;color:#93C5FD" }, "🌙 Calming Night Sounds")
      ),
      el("div", { class: "scroll-grid", style: "grid-template-columns:repeat(auto-fill,minmax(145px,1fr));gap:8px" },
        ...calming.map((c) => {
          const active = state.bedtimeCalming && state.bedtimeCalming.id === c.id;
          return el("button", {
            type: "button",
            class: `media-card${active ? " playing" : ""}`,
            style: `height:96px;background:linear-gradient(135deg,${c.c1 || "#1D4ED8"},${c.c2 || "#1E1B4B"});padding:10px`,
            onClick: () => {
              if (active && !audioEl.paused) { stopAllAudio(); renderBedtime(); return; }
              audioOwner = "bedtime";
              state.bedtimeCalming = c;
              state.bedtimeTrack = null;
              state.listenTrack = null;
              audioEl.src = c.stream_url;
              audioEl.onended = () => { audioEl.currentTime = 0; audioEl.play().catch(() => {}); };
              audioEl.play().catch(() => toast("Connecting calming stream…"));
              renderBedtime();
            },
          },
            el("div", { style: "font-size:26px" }, c.icon),
            el("div", { class: "card-title", style: "font-size:13px" }, c.title),
            el("div", { class: "card-sub", style: "font-size:10px" }, active ? "🔊 Playing…" : c.subtitle)
          );
        })
      )
    );

    host.appendChild(el("div", { class: "bedtime-grid" }, leftCard, rightCard));
  }

  function setSleepTimer(min) {
    clearTimeout(state.sleepTimerHandle);
    state.sleepTimerMin = min;
    if (min > 0) {
      toast(`Sleep timer set for ${min} minutes 🌙`);
      state.sleepTimerHandle = setTimeout(() => {
        stopAllAudio();
        state.sleepTimerMin = 0;
        renderBedtime();
      }, min * 60 * 1000);
    } else {
      toast("Sleep timer cleared.");
    }
    renderBedtime();
  }

  // ==================== 5. CHAT, ROUTINES, MY STUFF & PLACEHOLDERS ====================
  function renderChat(stage) {
    const p = state.data.profile || {};
    const panel = el("div", { class: "kids-panel" },
      el("div", { class: "panel-head" },
        el("h2", { class: "panel-title" }, "💬 Chat with ASTRA"),
        el("span", { style: "color:#93C5FD;font-size:13px" }, `Safe JUNIOR companion for ${p.child_name || "Jensen"}`)
      )
    );
    const list = el("div", { style: "flex:1;overflow-y:auto;display:flex;flex-direction:column;gap:10px;padding:6px" });
    if (!state.chatHistory.length) {
      list.appendChild(el("div", { style: "padding:18px;border-radius:18px;background:rgba(255,255,255,0.07);font-size:17px" },
        `Hi ${p.child_name || "Jensen"}! Ask me anything below — about dinosaurs, space, supercars, or say "play" + a bedtime story!`
      ));
    } else {
      state.chatHistory.forEach((m) => {
        list.appendChild(el("div", {
          style: `align-self:${m.who === "kid" ? "flex-end" : "flex-start"};max-width:78%;padding:12px 16px;border-radius:18px;font-size:16px;background:${m.who === "kid" ? "#2563EB" : "rgba(255,255,255,0.10)"};border:1px solid rgba(147,197,253,0.35)`,
        }, m.text));
      });
    }
    panel.appendChild(list);
    stage.appendChild(panel);
    list.scrollTop = list.scrollHeight;
  }

  async function askAstra(text) {
    const clean = String(text || "").trim();
    if (!clean) return;
    state.chatHistory.push({ who: "kid", text: clean });
    state.bannerMsg = `Thinking about "${clean}"…`;
    setOrbState("thinking");
    if (state.view === "chat" || state.view === "home") renderView();
    try {
      const res = await api("/kids-api/chat", { method: "POST", body: { text: clean } });
      const reply = res.response || "That's awesome!";
      state.chatHistory.push({ who: "astra", text: reply });
      state.bannerMsg = reply;
      if (!res.action?.discovery) speak(reply);
      if (["launch_game","open_universe","launch_explore"].includes(res.action?.type)) {
        await launchExperience(res.action);
        return;
      }
      if (res.action && res.action.type === "play_bedtime_story" && res.action.story) {
        const s = res.action.story;
        if (s.media_type === "music") { navigate("listen"); playListenTrack(s, musicItems()); }
        else if (s.media_type === "video") { navigate("watch"); launchFullscreenVideo(s.media_url || s.audio_url, s.title, false); }
        else { navigate("bedtime"); audioOwner = "bedtime"; state.bedtimeTrack = s; audioEl.src = s.audio_url; audioEl.play().catch(() => {}); renderBedtime(); }
        return;
      }
      if (res.action && (res.action.type === "open_challenges" || res.action.type === "challenge_completed")) {
        navigate("challenges");
        return;
      }
      if (state.view === "chat" || state.view === "home") renderView();
    } catch (_) {
      setOrbState("idle");
      toast("ASTRA couldn't reach Core right now.");
    }
  }

  function renderRoutines(stage) {
    const reset = state.data.profile?.routine_reset_ms;
    if (reset > Date.now()) {
      const timer = setTimeout(()=>refreshState(false), reset - Date.now() + 100);
      state.activeCleanup = ()=>clearTimeout(timer);
    }
    const routines = (state.data.profile && state.data.profile.routines) || [];
    const doneCount = routines.filter((r) => r.done).length;
    const panel = el("div", { class: "kids-panel" },
      el("div", { class: "panel-head" },
        el("h2", { class: "panel-title", style: "color:#86EFAC" }, "📅 Daily Missions"),
        el("span", { class: "pill-btn", style: "height:30px;font-size:12px" }, `${doneCount} / ${routines.length} Done ⭐`)
      ),
      el("div", { style: "display:flex;flex-direction:column;gap:10px;overflow-y:auto" },
        ...routines.map((r) =>
          el("button", {
            type: "button",
            style: `display:flex;align-items:center;gap:14px;padding:16px 20px;border-radius:18px;text-align:left;background:${r.done ? "rgba(34,197,94,0.24)" : "rgba(255,255,255,0.08)"};border:2px solid ${r.done ? "#4ADE80" : "rgba(255,255,255,0.20)"}`,
            onClick: async () => {
              try {
                state.data = await api("/kids-api/routines/toggle", { method: "POST", body: { id: r.id } });
                if (!r.done) speak(`Awesome job! ${r.title} complete!`);
                renderView();
              } catch (_) {}
            },
          },
            el("span", { style: "font-size:28px" }, r.done ? "✅" : "⬜"),
            el("span", { style: "font-size:20px;font-weight:800" }, r.title)
          )
        )
      )
    );
    stage.appendChild(panel);
  }

  function renderMyStuff(stage) {
    const arts = state.data.artworks || [];
    const media = allMedia();
    const panel = el("div", { class: "kids-panel" },
      el("div", { class: "panel-head" },
        el("h2", { class: "panel-title", style: "color:#FDE68A" }, `⭐ ${(state.data.profile && state.data.profile.child_name) || "Jensen"}'s Saved Art & Media`),
        el("div", { style: "flex:1" }),
        el("button", { type: "button", class: "pill-btn amber", onClick: () => navigate("create") }, "🎨 New Drawing")
      ),
      el("div", { class: "scroll-grid" },
        ...arts.map((a) =>
          el("button", {
            type: "button",
            class: "media-card",
            style: "height:190px;background:linear-gradient(180deg,#B45309,#151A38)",
            onClick: () => openModal(el("div", { style: "display:flex;flex-direction:column;gap:12px" },
              el("h2", { style: "margin:0" }, `🎨 ${a.title}`),
              el("img", { src: a.image_url, style: "width:100%;max-height:58vh;object-fit:contain;border-radius:16px;background:#090D18" }),
              el("button", { type: "button", class: "pill-btn active", onClick: closeModal }, "Close")
            )),
          },
            el("img", { src: a.image_url, alt: a.title }),
            el("div", { class: "card-scrim" }),
            el("div", { class: "card-meta" }, el("div", { class: "card-title" }, a.title), el("div", { class: "card-sub", style: "color:#FDE68A" }, "🎨 Saved Drawing"))
          )
        ),
        ...media.map((m) =>
          el("button", {
            type: "button",
            class: "media-card",
            style: "height:190px;background:linear-gradient(180deg,#4338CA,#151A38)",
            onClick: () => {
              if (m.media_type === "music") { navigate("listen"); playListenTrack(m, musicItems()); }
              else if (m.media_type === "video") { navigate("watch"); launchFullscreenVideo(m.media_url || m.audio_url, m.title, false); }
              else { navigate("bedtime"); audioOwner = "bedtime"; state.bedtimeTrack = m; audioEl.src = m.audio_url; audioEl.play().catch(() => {}); renderBedtime(); }
            },
          },
            m.cover_url ? el("img", { src: m.cover_url, alt: m.title }) : el("div", { class: "card-fallback" }, m.media_type === "music" ? "🎵" : m.media_type === "video" ? "🎬" : "📖"),
            el("div", { class: "card-scrim" }),
            el("div", { class: "card-meta" }, el("div", { class: "card-title" }, m.title), el("div", { class: "card-sub" }, m.media_type === "music" ? "🎵 Song" : m.media_type === "video" ? "🎬 Movie" : "📖 Bedtime Story"))
          )
        )
      )
    );
    stage.appendChild(panel);
  }

  function renderPlaceholder(stage, key) {
    const title = key.charAt(0).toUpperCase() + key.slice(1);
    stage.appendChild(
      el("div", { class: "kids-panel", style: "align-items:center;justify-content:center;text-align:center" },
        el("div", { html: TILE_SVGS[key] || "" }),
        el("h1", { style: "margin:8px 0 4px" }, title),
        el("p", { style: "color:#FDE68A;font-size:18px;font-weight:800" }, "Coming Soon to ASTRA-KIDS!"),
        el("button", { type: "button", class: "pill-btn active", onClick: () => navigate("home") }, "← Back to Home")
      )
    );
  }

  // ==================== MODALS (TALK TO DAD + PARENT PIN) ====================
  function openModal(content) {
    const bd = document.getElementById("kids-modal-backdrop");
    const box = document.getElementById("kids-modal");
    box.textContent = "";
    box.appendChild(content);
    bd.classList.remove("hidden");
  }
  function closeModal() {
    document.getElementById("kids-modal-backdrop").classList.add("hidden");
  }

  // ==================== WAV VOICE RECORDER (16kHz PCM, WORKS ON iPAD SAFARI!) ====================
  function encodeWav16k(floatChunks, inputRate) {
    const ratio = inputRate / 16000;
    let total = 0;
    for (const c of floatChunks) total += c.length;
    const outLen = Math.max(1, Math.floor(total / ratio));
    const pcm = new Int16Array(outLen);
    let srcIdx = 0, chunkIdx = 0, offInChunk = 0;
    const sampleAt = (pos) => {
      const idx = Math.floor(pos);
      while (chunkIdx < floatChunks.length && srcIdx + floatChunks[chunkIdx].length <= idx) {
        srcIdx += floatChunks[chunkIdx].length;
        chunkIdx++;
      }
      if (chunkIdx >= floatChunks.length) return 0;
      return floatChunks[chunkIdx][idx - srcIdx] || 0;
    };
    for (let i = 0; i < outLen; i++) {
      const s = Math.max(-1, Math.min(1, sampleAt(i * ratio)));
      pcm[i] = s < 0 ? s * 32768 : s * 32767;
    }
    const buf = new ArrayBuffer(44 + pcm.byteLength);
    const v = new DataView(buf);
    const wStr = (o, s) => { for (let i = 0; i < s.length; i++) v.setUint8(o + i, s.charCodeAt(i)); };
    wStr(0, "RIFF"); v.setUint32(4, 36 + pcm.byteLength, true); wStr(8, "WAVE");
    wStr(12, "fmt "); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
    v.setUint32(24, 16000, true); v.setUint32(28, 32000, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true);
    wStr(36, "data"); v.setUint32(40, pcm.byteLength, true);
    new Int16Array(buf, 44).set(pcm);
    const bytes = new Uint8Array(buf);
    let bin = "";
    for (let i = 0; i < bytes.length; i += 8192) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 8192));
    return { b64: btoa(bin), durationMs: Math.round((outLen / 16000) * 1000) };
  }

  let dadMsgAudio = null;
  let shownDadMsgIds = new Set();
  let latestMessages = [];
  let latestUnseenDadMsg = null;

  function playDadVoiceMessage(url) {
    if (!url) return;
    try {
      if (!dadMsgAudio) dadMsgAudio = new Audio();
      dadMsgAudio.pause();
      dadMsgAudio.src = url + (url.includes("?") ? "&" : "?") + "t=" + Date.now();
      dadMsgAudio.play().catch(() => {});
    } catch (_) {}
  }

  function showIncomingDadMessageModal(msg) {
    if (!msg || !msg.id) return;
    shownDadMsgIds.add(msg.id);
    if (msg.kids_audio_url) playDadVoiceMessage(msg.kids_audio_url);
    else if (msg.text) speak(`Message from Dad: ${msg.text}`);

    const ackAndClose = () => {
      latestUnseenDadMsg = null;
      api("/kids-api/messages/ack", { method: "POST", body: { id: msg.id } }).catch(() => {});
      closeModal();
      if (state.view === "home") renderView();
    };
    openModal(el("div", { style: "display:flex;flex-direction:column;gap:14px;text-align:center" },
      el("div", { style: "font-size:48px" }, "💙🎙"),
      el("h2", { style: "margin:0;color:#67E8F9;font-size:24px" }, `${msg.sender_name || "Dad"} Sent a Message!`),
      msg.text ? el("div", { style: "padding:14px 16px;border-radius:16px;background:rgba(56,189,248,0.16);border:2px solid #38BDF8;font-size:19px;font-weight:800;color:#FFFFFF" }, `"${msg.text}"`) : null,
      msg.kids_audio_url ? el("button", {
        type: "button", class: "pill-btn active",
        style: "min-height:56px;justify-content:center;font-size:19px;border-radius:18px;border:2px solid #FEF08A",
        onClick: () => playDadVoiceMessage(msg.kids_audio_url),
      }, "▶ PLAY DAD'S VOICE!") : null,
      el("div", { style: "display:flex;gap:10px;justify-content:center;flex-wrap:wrap;margin-top:4px" },
        el("button", { type: "button", class: "pill-btn pink active", style: "min-height:48px;font-size:16px", onClick: () => { api("/kids-api/messages/ack", { method: "POST", body: { id: msg.id } }).catch(() => {}); openTalkToDadModal(); } }, "🎙 Reply to Dad"),
        el("button", { type: "button", class: "pill-btn green", style: "min-height:48px;font-size:16px", onClick: ackAndClose }, "✓ Got it!")
      )
    ));
  }

  async function pollDadMessages() {
    try {
      const r = await api("/kids-api/messages");
      latestMessages = r.messages || [];
      const prevUnseenId = latestUnseenDadMsg ? latestUnseenDadMsg.id : "";
      latestUnseenDadMsg = r.latest_from_dad || null;
      const badge = document.getElementById("talk-dad-label");
      const p = state.data.profile || {};
      const baseLbl = p.talk_label || "Talk to Dad";
      if (badge) badge.textContent = r.unseen_from_dad > 0 ? `${baseLbl} (${r.unseen_from_dad} New!)` : baseLbl;
      const nextUnseenId = latestUnseenDadMsg ? latestUnseenDadMsg.id : "";
      if (nextUnseenId !== prevUnseenId && state.view === "home") renderView();
      if (r.latest_from_dad && !shownDadMsgIds.has(r.latest_from_dad.id)) {
        const bd = document.getElementById("kids-modal-backdrop");
        if (bd && bd.classList.contains("hidden")) {
          showIncomingDadMessageModal(r.latest_from_dad);
        }
      }
    } catch (_) {}
  }

  function openTalkToDadModal() {
    const p = state.data.profile || {};
    const customIn = el("input", { class: "ask-input", style: "background:rgba(255,255,255,0.10);padding:12px 14px;border-radius:14px;font-size:16px", placeholder: "Or type a message for Dad..." });
    let recStream = null, recCtx = null, recNode = null, recChunks = [], recording = false;

    const stopRec = () => {
      recording = false;
      try { if (recNode) recNode.disconnect(); } catch (_) {}
      try { if (recStream) recStream.getTracks().forEach((t) => t.stop()); } catch (_) {}
      try { if (recCtx && recCtx.state !== "closed") recCtx.close(); } catch (_) {}
      recNode = null; recStream = null; recCtx = null;
    };

    const sendMsg = async (msg, audioObj = null) => {
      try {
        const body = { message: msg };
        if (audioObj && audioObj.b64) {
          body.audio_b64 = audioObj.b64;
          body.audio_mime = "audio/wav";
          body.duration_ms = audioObj.durationMs || 0;
        }
        const res = await api("/kids-api/talk-to-dad", { method: "POST", body });
        if (audioObj && !res.item?.has_audio) throw Error("Missing recording");
        toast("Message sent to Dad.", 4000);
        speak("Message sent to Dad.");
        stopRec();
        closeModal();
        pollDadMessages();
      } catch (_) { toast("Could not send message right now."); }
    };

    const recBtn = el("button", {
      type: "button", class: "pill-btn active",
      style: "min-height:54px;justify-content:center;font-size:17px;border-radius:16px;border:2px solid #93C5FD",
      onClick: async () => {
        if (!recording) {
          if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
            toast("Mic recording needs HTTPS or tap a quick message below!");
            return;
          }
          try {
            recStream = await navigator.mediaDevices.getUserMedia({ audio: true });
            const AC = window.AudioContext || window.webkitAudioContext;
            recCtx = new AC();
            await recCtx.resume();
            const src = recCtx.createMediaStreamSource(recStream);
            recNode = recCtx.createScriptProcessor(4096, 1, 1);
            recChunks = [];
            recNode.onaudioprocess = (ev) => { if (recording) recChunks.push(new Float32Array(ev.inputBuffer.getChannelData(0))); };
            src.connect(recNode);
            recNode.connect(recCtx.destination);
            recording = true;
            recBtn.textContent = "🔴 RECORDING… Tap to Send Voice to Dad!";
            recBtn.className = "pill-btn red active";
          } catch (_) {
            stopRec();
            toast("Microphone not available on this connection — tap a message below!");
          }
        } else {
          const rate = recCtx ? recCtx.sampleRate : 44100;
          const chunks = recChunks.slice();
          stopRec();
          recBtn.textContent = "📤 Sending Voice…";
          recBtn.textContent = "🎙 Record Voice Message for Dad";
          recBtn.className = "pill-btn green";
          if (!chunks.some(chunk => chunk.some(sample => sample !== 0))) {
            toast("No audio captured. Please record again.");
            return;
          }
          if (chunks.reduce((n, chunk) => n + chunk.length, 0) > rate * 60) {
            toast("Please record a message under one minute.");
            return;
          }
          const wav = encodeWav16k(chunks, rate);
          await sendMsg(customIn.value.trim() || "Voice message for Dad!", wav);
        }
      },
    }, "🎙 Record Voice Message for Dad");

    const defaultPresets = [
      "I LOVE YOU! ❤️",
      "Come see what I'm doing!",
      "Can you come help me please?",
      "Goodnight Dad! 🌙",
      "Can I have a snack please?",
    ];
    const presets = (Array.isArray(p.quick_messages) && p.quick_messages.length) ? p.quick_messages : defaultPresets;

    const historyBox = el("div", { style: "display:flex;flex-direction:column;gap:8px;max-height:165px;overflow-y:auto;padding-top:4px" });
    const dadReplies = latestMessages.filter((m) => m.sender === "dad").slice(0, 5);
    if (dadReplies.length) {
      historyBox.appendChild(el("div", { style: "font-size:12px;font-weight:900;color:#67E8F9;letter-spacing:1px" }, "RECENT MESSAGES FROM DAD"));
      for (const m of dadReplies) {
        historyBox.appendChild(el("div", { style: "display:flex;align-items:center;gap:10px;padding:10px 12px;border-radius:14px;background:rgba(56,189,248,0.14);border:1.5px solid rgba(56,189,248,0.45)" },
          el("div", { style: "flex:1;font-size:14px;font-weight:700" }, `${m.sender_name}: ${m.text}`),
          m.kids_audio_url ? el("button", { type: "button", class: "pill-btn active", style: "min-height:38px;padding:4px 12px;font-size:13px", onClick: () => playDadVoiceMessage(m.kids_audio_url) }, "▶ Play Voice") : null
        ));
      }
      api("/kids-api/messages/ack", { method: "POST", body: {} }).catch(() => {});
    }

    openModal(el("div", { style: "display:flex;flex-direction:column;gap:10px;max-height:84vh;overflow-y:auto" },
      el("div", { style: "display:flex;justify-content:space-between;align-items:center" },
        el("h2", { style: "margin:0;color:#FB7185" }, `🎙 ${p.talk_label || "Talk to Dad"}`),
        el("button", { type: "button", class: "pill-btn", onClick: () => { stopRec(); closeModal(); } }, "✕")
      ),
      el("p", { style: "margin:0;color:#CBD5F5;font-size:14px" }, "Choose a message or record your voice."),
      recBtn,
      ...presets.map((txt) => el("button", { type: "button", class: "pill-btn pink active", style: "min-height:48px;justify-content:center;font-size:16px", onClick: () => sendMsg(txt) }, txt)),
      el("div", { style: "display:flex;gap:8px;margin-top:4px" },
        customIn,
        el("button", { type: "button", class: "pill-btn green", onClick: () => sendMsg(customIn.value.trim()) }, "Send")
      ),
      dadReplies.length ? historyBox : null
    ));
  }

  function openParentPinModal() {
    const pinIn = el("input", { type: "password", inputmode: "numeric", class: "ask-input", style: "background:rgba(255,255,255,0.10);padding:12px 14px;border-radius:14px;font-size:20px;text-align:center;letter-spacing:6px", placeholder: "••••" });
    const errP = el("div", { style: "color:#FCA5A5;font-size:13px;font-weight:700" }, "");
    openModal(el("div", { style: "display:flex;flex-direction:column;gap:12px" },
      el("h2", { style: "margin:0" }, "🔒 Parent Settings"),
      el("p", { style: "margin:0;color:#CBD5F5;font-size:14px" }, "Enter Parent PIN to view iPad status & parental settings."),
      pinIn,
      errP,
      el("div", { style: "display:flex;gap:10px;justify-content:flex-end" },
        el("button", { type: "button", class: "pill-btn", onClick: closeModal }, "Cancel"),
        el("button", {
          type: "button",
          class: "pill-btn active",
          onClick: async () => {
            try {
              const r = await api("/kids-api/verify-pin", { method: "POST", body: { pin: pinIn.value.trim() } });
              if (!r.ok) { errP.textContent = "Incorrect Parent PIN"; return; }
              openModal(el("div", { style: "display:flex;flex-direction:column;gap:12px" },
                el("h2", { style: "margin:0;color:#4ADE80" }, "✓ Parent Controls Unlocked"),
                el("p", { style: "margin:0;color:#CBD5F5;font-size:14px" }, "ASTRA-KIDS Web (9.7\" iPad PWA) syncs live with ASTRA Core & NEXUS parental controls."),
                el("p", { style: "margin:0;color:#93C5FD;font-size:13px" }, "Tip: In iPad Safari, tap Share → Add to Home Screen for a full-screen dedicated app icon!"),
                el("div", { style: "display:flex;gap:10px;flex-wrap:wrap" },
                  el("button", { type: "button", class: "pill-btn active", onClick: async () => { await refreshState(true); toast("Synced with ASTRA Core!"); closeModal(); } }, "↻ Force Sync Now"),
                  el("button", { type: "button", class: "pill-btn", onClick: closeModal }, "Done")
                )
              ));
            } catch (_) { errP.textContent = "Could not verify PIN."; }
          },
        }, "Unlock")
      )
    ));
    setTimeout(() => pinIn.focus(), 50);
  }

  async function saveCanvasArtwork(canvas, title) {
    try {
      const dataUrl = canvas.toDataURL("image/png");
      const res = await api("/kids-api/artwork", { method: "POST", body: { title, png_base64: dataUrl } });
      if (res.state) state.data = res.state;
      toast("💾 Saved to My Stuff & NEXUS!");
      speak("Awesome artwork! Saved to My Stuff!");
    } catch (ex) {
      toast(ex.message || "Could not save artwork.");
    }
  }

  // ==================== BOOTSTRAP ====================
  function init() {
    document.getElementById("kids-brand-home").addEventListener("click", () => navigate("home"));
    document.getElementById("kids-moon-btn").addEventListener("click", () => navigate("bedtime"));
    document.getElementById("talk-dad-btn").addEventListener("click", openTalkToDadModal);
    document.getElementById("settings-pin-btn").addEventListener("click", openParentPinModal);
    document.getElementById("kids-modal-backdrop").addEventListener("click", (e) => {
      if (e.target.id === "kids-modal-backdrop") closeModal();
    });
    document.querySelectorAll(".rail-btn").forEach((b) => {
      b.addEventListener("click", () => navigate(b.dataset.view));
    });
    document.getElementById("kids-ask-form").addEventListener("submit", (e) => {
      e.preventDefault();
      const inp = document.getElementById("kids-ask-input");
      const q = inp.value.trim();
      if (!q) return;
      inp.value = "";
      askAstra(q);
    });
    document.getElementById("kids-ask-mic").addEventListener("click", () => {
      if (state.orbState === "speaking") { stopSpeech(); return; }
      const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (SR) {
        const rec = new SR();
        rec.lang = "en-US";
        rec.onresult = (ev) => {
          const txt = ev.results?.[0]?.[0]?.transcript || "";
          if (txt) askAstra(txt);
        };
        rec.start();
        toast("🎙 Listening…");
      } else {
        document.getElementById("kids-ask-input").focus();
      }
    });

    updateClocks();
    setInterval(updateClocks, 1000);
    renderView();
    refreshState(false);
    setInterval(() => refreshState(false), 30000);
    pollDadMessages();
    setInterval(pollDadMessages, 4000);
    document.addEventListener("visibilitychange", () => { if (!document.hidden) { refreshState(false); pollDadMessages(); } });
    window.addEventListener("focus", () => { pollDadMessages(); });
  }

  let universeRequest = 0;
  async function loadUniverse() {
    const request = ++universeRequest;
    const data = await api("/kids-api/universe/state");
    if (request === universeRequest) state.universe = data;
    return data;
  }

  async function launchExperience(action) {
    const { type, creation_id, world, game } = action;
    let item = action.creation;
    if (creation_id) {
      const data = await loadUniverse().catch(() => null);
      item = data?.creations.find(c => c.id === creation_id);
      if (!item) return toast("That design is unavailable.");
    }
    if (type === "open_universe") {
      state.pendingUniverse = action;
      navigate("mystuff");
    } else if (type === "launch_explore") {
      if (!action.discovery && state.universe && !state.universe.worlds.some(w => w.id === world))
        return toast("That world is paused.");
      state.pendingExplore = action;
      navigate("explore");
    } else if (type === "edit_creation" || (type === "launch_game" && item && game !== "rocket")) {
      if (type === "launch_game" && !state.data.profile?.enabled_apps?.includes("games"))
        return toast("Games are paused.");
      state.pendingBuild = { ...item, drive: type === "launch_game" };
      navigate("build");
    } else if (type === "launch_game") {
      state.pendingGame = { game, item };
      navigate("games");
    }
  }

  function openArtViewer(a) {
    openModal(el("div", {},
      el("h2", {}, a.title),
      el("img", { src:a.image_url, alt:a.title, style:"width:100%;max-height:62vh;object-fit:contain" }),
      el("button", { type:"button", class:"pill-btn active", onClick:closeModal }, "Close")));
  }

  // Each mounted studio owns its save ID. Opening another studio starts a new design.
  function designSession() {
    const item = state.editingDesign || {};
    const params = item.params || {};
    let id = item.id, saving = false;
    return {
      drive: item.drive,
      restore(defaults) {
        return defaults.map(([key, fallback]) => {
          const value = params[key];
          if (Array.isArray(fallback)) return Array.isArray(value) ? value : fallback;
          return typeof value === typeof fallback ? value : fallback;
        });
      },
      async save(canvas, kind, title, values) {
        if (saving) return;
        saving = true;
        try {
          const thumb = document.createElement("canvas");
          thumb.width = 360;
          thumb.height = Math.round(360 * canvas.height / Math.max(1, canvas.width));
          thumb.getContext("2d").drawImage(canvas, 0, 0, thumb.width, thumb.height);
          const result = await api("/kids-api/universe/creations", { method:"POST",
            body:{ id, kind, name:item.name || title, params:values, thumb_b64:thumb.toDataURL("image/png") } });
          id = result.item.id;
          toast("Saved to My Stuff! " + result.new_achievements.map(a => a.title).join(" · "));
        } catch (err) { toast(err.message || "Could not save design."); }
        finally { saving = false; }
      }
    };
  }

  window.KidsWeb = {
    loadUniverse, launchExperience, designSession, openArtViewer,
    state,
    el,
    api,
    toast,
    speak,
    stopSpeech,
    navigate,
    saveCanvasArtwork,
    register(name, fn) { modules[name] = fn; },
  };

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
