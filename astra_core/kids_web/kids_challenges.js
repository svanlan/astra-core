/* ASTRA-KIDS Web (9.7" iPad) — Challenges Adventure Board, Interactive Missions, Achievements & Rewards */
(() => {
  "use strict";
  const K = () => window.KidsWeb;

  function badgeSvg(icon, accent = "#FACC15", locked = false) {
    const op = locked ? 'opacity="0.38"' : "";
    const k = String(icon || "star");
    if (k === "racer" || k === "lambo") {
      const col = k === "lambo" ? "#84CC16" : "#EF4444";
      return `<svg viewBox="0 0 80 80" width="60" height="60" ${op}><circle cx="40" cy="40" r="36" fill="rgba(255,255,255,0.16)"/><path d="M12 48 L16 36 L30 24 L52 24 L68 38 L70 48 Z" fill="${col}" stroke="#FFF" stroke-width="2.4"/><path d="M32 27 L50 27 L58 37 L26 37 Z" fill="#38BDF8"/><circle cx="24" cy="50" r="9" fill="#0F172A" stroke="#FEF08A" stroke-width="2.5"/><circle cx="56" cy="50" r="9" fill="#0F172A" stroke="#FEF08A" stroke-width="2.5"/></svg>`;
    }
    if (k === "monster_truck") {
      return `<svg viewBox="0 0 80 80" width="60" height="60" ${op}><circle cx="40" cy="40" r="36" fill="rgba(255,255,255,0.16)"/><path d="M16 40 V28 L28 18 H50 L58 30 L68 33 V40 Z" fill="#F97316" stroke="#FEF08A" stroke-width="2.4"/><circle cx="24" cy="52" r="13" fill="#0F172A" stroke="#94A3B8" stroke-width="3"/><circle cx="24" cy="52" r="5" fill="#FACC15"/><circle cx="56" cy="52" r="13" fill="#0F172A" stroke="#94A3B8" stroke-width="3"/><circle cx="56" cy="52" r="5" fill="#FACC15"/></svg>`;
    }
    if (k === "lego") {
      return `<svg viewBox="0 0 80 80" width="60" height="60" ${op}><circle cx="40" cy="40" r="36" fill="rgba(255,255,255,0.16)"/><rect x="16" y="46" width="48" height="16" rx="3" fill="#EF4444" stroke="#FFF" stroke-width="2"/><rect x="22" y="30" width="36" height="16" rx="3" fill="#FACC15" stroke="#FFF" stroke-width="2"/><rect x="28" y="16" width="24" height="14" rx="3" fill="#38BDF8" stroke="#FFF" stroke-width="2"/></svg>`;
    }
    if (k === "space" || k === "planet") {
      return `<svg viewBox="0 0 80 80" width="60" height="60" ${op}><circle cx="40" cy="40" r="36" fill="rgba(255,255,255,0.16)"/><polygon points="33,56 40,70 47,56" fill="#F97316"/><path d="M40 12 C56 26 54 50 50 56 H30 C26 50 24 26 40 12 Z" fill="#F8FAFC"/><circle cx="40" cy="36" r="8" fill="#38BDF8" stroke="#FFF" stroke-width="2"/></svg>`;
    }
    if (k === "dino") {
      return `<svg viewBox="0 0 80 80" width="60" height="60" ${op}><circle cx="40" cy="40" r="36" fill="rgba(255,255,255,0.16)"/><ellipse cx="36" cy="46" rx="19" ry="13" fill="#22C55E" stroke="#DCFCE7" stroke-width="2.2"/><circle cx="56" cy="28" r="12" fill="#22C55E" stroke="#DCFCE7" stroke-width="2.2"/><circle cx="60" cy="25" r="3.2" fill="#FFF"/><circle cx="61" cy="25" r="1.5" fill="#0F172A"/></svg>`;
    }
    if (k === "detective" || k === "treasure") {
      return `<svg viewBox="0 0 80 80" width="60" height="60" ${op}><circle cx="40" cy="40" r="36" fill="rgba(255,255,255,0.16)"/><line x1="48" y1="48" x2="66" y2="66" stroke="#FEF08A" stroke-width="6" stroke-linecap="round"/><circle cx="36" cy="36" r="18" fill="rgba(56,189,248,0.45)" stroke="#FFF" stroke-width="3.5"/></svg>`;
    }
    if (k === "kindness") {
      return `<svg viewBox="0 0 80 80" width="60" height="60" ${op}><circle cx="40" cy="40" r="36" fill="rgba(255,255,255,0.16)"/><path d="M40 62 C16 46 14 22 30 22 C36 22 40 27 40 31 C40 27 44 22 50 22 C66 22 64 46 40 62 Z" fill="#F472B6" stroke="#FFF" stroke-width="2.5"/></svg>`;
    }
    if (k === "orb") {
      return `<svg viewBox="0 0 80 80" width="60" height="60" ${op}><circle cx="40" cy="40" r="28" fill="#0F172A" stroke="${accent}" stroke-width="6"/><path d="M28 42 Q32 36 36 42 M44 42 Q48 36 52 42" stroke="#FFF" stroke-width="3.5" fill="none" stroke-linecap="round"/></svg>`;
    }
    if (k === "crown") {
      return `<svg viewBox="0 0 80 80" width="60" height="60" ${op}><circle cx="40" cy="40" r="36" fill="rgba(255,255,255,0.16)"/><polygon points="16,56 14,28 30,40 40,18 50,40 66,28 64,56" fill="#FACC15" stroke="#FEF9C3" stroke-width="2.5"/><circle cx="40" cy="46" r="4.5" fill="#EF4444"/></svg>`;
    }
    return `<svg viewBox="0 0 80 80" width="60" height="60" ${op}><circle cx="40" cy="40" r="36" fill="rgba(255,255,255,0.16)"/><polygon points="40,14 47,31 66,31 51,42 56,60 40,49 24,60 29,42 14,31 33,31" fill="#FACC15" stroke="#FFF" stroke-width="2.5"/></svg>`;
  }

  function renderChallenges(stage) {
    const { el, api, toast, speak } = K();
    let chState = null;
    let tab = "board"; // board | mission | achievements | rewards
    let typeFilter = "all";
    let catFilter = "All";
    let rewardTab = "cosmetic";
    let selected = null;
    let checkedSteps = {};
    let hintText = "";
    let timerSec = 0;
    let timerId = null;

    const panel = el("div", { class: "glass-panel" });
    stage.appendChild(panel);

    function stopTimer() { if (timerId) { clearInterval(timerId); timerId = null; } }
    function fmtClock(s) { const m = Math.floor(s / 60), r = s % 60; return `${m}:${String(r).padStart(2, "0")}`; }

    function applyCosmetics() {
      const bg = chState?.equipped?.backdrop?.preview;
      if (bg && bg.c1 && bg.c2) {
        panel.style.background = `linear-gradient(155deg, ${bg.c1}, ${bg.c2})`;
        panel.style.borderColor = bg.accent || "#FACC15";
      }
    }

    async function load(markDad = false) {
      try {
        chState = await api(`/kids-api/challenges/state${markDad ? "?mark_dad=1" : ""}`);
        applyCosmetics();
        if (markDad && chState?.dad_announcement?.title) {
          const da = chState.dad_announcement;
          toast(`💌 Special challenge from Dad: ${da.title}`);
          speak(`Hey ${chState.child_name}! Dad left you a special challenge: ${da.title}! ${da.activity}`);
        }
        draw();
      } catch (err) {
        panel.textContent = "";
        panel.appendChild(el("div", { class: "media-card" }, err?.message || "Could not load Challenges."));
      }
    }

    async function doAction(action, fields = {}) {
      try {
        const res = await api("/kids-api/challenges/action", { method: "POST", body: { action, ...fields } });
        if (res.state) chState = res.state;
        applyCosmetics();
        if (action === "start" && res.session?.challenge) {
          openMission(res.session.challenge);
          speak(`Let's go! ${res.session.challenge.title}! ${res.session.challenge.instructions}`);
          return;
        }
        if (action === "complete") {
          stopTimer();
          const r = res.result || {};
          if (r.pending_approval) {
            toast("📨 Sent to Dad for approval!", 4000);
            speak(`Way to go ${chState.child_name}! I sent this challenge to Dad for approval!`);
          } else if (r.stars_awarded > 0) {
            toast(`🏆 +${r.stars_awarded} Stars earned!`, 4200);
            speak(`Woohoo! Awesome job ${chState.child_name}! You earned ${r.stars_awarded} shiny stars!`);
          } else {
            toast("🏆 Awesome job doing it again!");
            speak(`Great job doing that challenge again, ${chState.child_name}!`);
          }
          tab = "board"; selected = null;
        } else if (action === "redeem") {
          const r = res.result || {};
          toast(r.reward_type === "real_world" ? `🎁 Requested ${r.reward_title}! Dad will fulfill it!` : `✨ Unlocked ${r.reward_title}!`);
          speak(`Awesome! You unlocked ${r.reward_title || "a new reward"}!`);
        } else if (action === "equip") {
          toast("✨ Equipped!");
        } else if (action === "suggest" && res.challenge) {
          openMission(res.challenge);
          speak(`I invented an idea for you: ${res.challenge.title}! ${res.challenge.activity}`);
          return;
        } else if (action === "abandon") {
          stopTimer(); tab = "board"; selected = null;
        }
        draw();
      } catch (err) {
        toast(err?.message || "Action failed.");
      }
    }

    function openMission(ch) {
      selected = ch; tab = "mission"; checkedSteps = {}; hintText = "";
      stopTimer(); timerSec = Number(ch.timer_seconds || 0);
      draw();
    }

    function badgeBox(ch, locked = false) {
      const box = el("div", { style: "width:64px;height:64px;flex-shrink:0;display:grid;place-items:center;border-radius:16px;overflow:hidden" });
      if (ch.artwork_url) {
        box.appendChild(el("img", { src: ch.artwork_url, alt: ch.title || "", style: "width:100%;height:100%;object-fit:cover" }));
      } else {
        box.innerHTML = badgeSvg(ch.icon, ch.preview?.rim2 || ch.color || "#FACC15", locked);
      }
      return box;
    }

    function draw() {
      panel.textContent = "";
      if (!chState) {
        panel.appendChild(el("div", { class: "media-card" }, "Loading Adventure Board…"));
        return;
      }
      const acc = chState.equipped?.accessory?.preview?.badge || "🏆";
      const header = el("div", { class: "panel-head" },
        el("h2", { class: "panel-title", style: "color:#FEF08A" }, `${acc} ${chState.child_name}'s Challenges`),
        el("button", { type: "button", class: "pill-btn active", style: "background:linear-gradient(135deg,#F59E0B,#B45309);border-color:#FEF08A", onClick: () => { tab = "rewards"; draw(); } }, `⭐ ${chState.star_balance} Stars`),
        el("div", { style: "flex:1" }),
        ...[
          { k: "board", l: "🗺️ Board" },
          { k: "mission", l: chState.active_session ? "⚡ Active ●" : "⚡ Mission" },
          { k: "achievements", l: "🏅 Badges" },
          { k: "rewards", l: "🎁 Rewards" },
        ].map((t) => el("button", {
          type: "button",
          class: `pill-btn${tab === t.k ? " active" : ""}`,
          onClick: () => {
            if (t.k === "mission" && !selected) selected = chState.active_session?.challenge || chState.featured_daily || null;
            tab = t.k; draw();
          },
        }, t.l))
      );
      panel.appendChild(header);

      const body = el("div", { style: "flex:1;min-height:0;overflow-y:auto;display:flex;flex-direction:column;gap:12px;padding-right:4px" });
      panel.appendChild(body);

      if (tab === "board") {
        // Prominent Dad Challenge Banner
        if ((chState.dad_challenges || []).length) {
          const d0 = chState.dad_challenges[0];
          body.appendChild(el("div", {
            style: "display:flex;align-items:center;gap:12px;padding:12px 14px;border-radius:20px;background:linear-gradient(135deg,#BE185D,#7C3AED);border:2px solid #FDE047;flex-shrink:0",
          },
            badgeBox(d0),
            el("div", { style: "flex:1;min-width:0" },
              el("div", { style: "font-size:11px;font-weight:900;color:#FEF08A" }, `💌 SPECIAL FROM DAD! · ⭐ +${d0.stars}`),
              el("div", { style: "font-size:19px;font-weight:900" }, d0.title),
              el("div", { style: "font-size:13px;color:#FCE7F3" }, d0.activity)
            ),
            el("button", { type: "button", class: "pill-btn green", onClick: () => openMission(d0) }, "🚀 Let's Do It!")
          ));
        }

        // Featured Daily Hero Card
        const daily = chState.featured_daily;
        if (daily) {
          body.appendChild(el("div", {
            style: `display:flex;align-items:center;gap:14px;padding:14px 16px;border-radius:22px;background:linear-gradient(135deg,${daily.color1},${daily.color2});border:2px solid #FEF08A;flex-shrink:0`,
          },
            badgeBox(daily),
            el("div", { style: "flex:1;min-width:0" },
              el("div", { style: "font-size:11px;font-weight:900;color:#FEF08A" }, `☀ TODAY'S DAILY QUEST · ⭐ +${daily.stars}${daily.supervision_required ? " · 👨‍👦 With Dad" : ""}`),
              el("div", { style: "font-size:22px;font-weight:900" }, daily.title),
              el("div", { style: "font-size:14px;color:#FEF9C3" }, daily.activity)
            ),
            el("div", { style: "display:flex;flex-direction:column;gap:6px;flex-shrink:0" },
              el("button", { type: "button", class: "pill-btn green", onClick: () => doAction("start", { challenge_id: daily.id }) }, "🚀 Start Challenge"),
              el("button", { type: "button", class: "pill-btn", onClick: () => speak(`Today's daily challenge is ${daily.title}! ${daily.instructions}`) }, "🔊 Read to Me")
            )
          ));
        }

        // Filters & Mystery Mission
        body.appendChild(el("div", { style: "display:flex;flex-wrap:wrap;gap:6px;align-items:center" },
          ...[
            { k: "all", l: "✨ All" }, { k: "quick", l: "⚡ Quick" }, { k: "epic", l: "🏔️ Epic" },
            { k: "dad", l: "💌 From Dad" }, { k: "completed", l: `✅ Done (${(chState.completed_sessions || []).length})` },
          ].map((f) => el("button", { type: "button", class: `mini-pill${typeFilter === f.k ? " active" : ""}`, onClick: () => { typeFilter = f.k; draw(); } }, f.l)),
          el("div", { style: "flex:1" }),
          el("button", {
            type: "button", class: "pill-btn pink active", style: "height:34px;font-size:12px",
            onClick: () => {
              const list = chState.challenges || [];
              if (!list.length) return;
              const p = list[Math.floor(Math.random() * list.length)];
              openMission(p);
              speak(`Mystery Mission! ${p.title}! ${p.activity}`);
            },
          }, "🎲 Mystery Mission"),
          ...(chState.config?.allow_astra_generated ? [el("button", {
            type: "button", class: "pill-btn", style: "height:34px;font-size:12px;background:#0284C7",
            onClick: () => doAction("suggest", { category: catFilter === "All" ? "" : catFilter }),
          }, "✨ ASTRA Idea")] : [])
        ));

        // Category pills
        body.appendChild(el("div", { style: "display:flex;gap:6px;overflow-x:auto;padding-bottom:2px;flex-shrink:0" },
          ...["All", ...(chState.categories || [])].map((c) => el("button", {
            type: "button", class: `mini-pill amber${catFilter === c ? " active" : ""}`, style: "flex-shrink:0",
            onClick: () => { catFilter = c; draw(); },
          }, c))
        ));

        // Cards Grid
        const list = typeFilter === "completed"
          ? (chState.completed_sessions || []).map((s) => s.challenge).filter(Boolean)
          : (chState.challenges || []).filter((c) =>
              (typeFilter === "all" || c.challenge_type === typeFilter) &&
              (catFilter === "All" || c.category === catFilter)
            );
        const grid = el("div", { class: "card-grid" });
        const doneIds = new Set(chState.completed_today_ids || []);
        list.forEach((c) => {
          const isActive = chState.active_session?.challenge_id === c.id;
          grid.appendChild(el("button", {
            type: "button",
            style: `text-align:left;display:flex;align-items:center;gap:12px;padding:12px;border-radius:20px;background:linear-gradient(135deg,${c.color1},${c.color2});border:${isActive ? "3px solid #4ADE80" : "2px solid rgba(255,255,255,0.3)"};color:#FFF;cursor:pointer`,
            onClick: () => openMission(c),
          },
            badgeBox(c),
            el("div", { style: "flex:1;min-width:0" },
              el("div", { style: "display:flex;align-items:center;gap:6px;justify-content:space-between" },
                el("strong", { style: "font-size:16px" }, c.title),
                el("span", { style: "background:#FACC15;color:#1E1B4B;padding:2px 8px;border-radius:999px;font-size:11px;font-weight:900;flex-shrink:0" }, `⭐ ${c.stars}`)
              ),
              el("div", { style: "font-size:12.5px;color:#F8FAFC;margin-top:3px" }, c.activity),
              el("div", { style: "font-size:11px;color:#E0F2FE;margin-top:4px;font-weight:700" },
                `${c.duration_min}m · ${c.category}${c.supervision_required ? " · 👨‍👦 With Dad" : ""}${isActive ? " · ⚡ ACTIVE" : doneIds.has(c.id) ? " · ✅ Done Today" : ""}`
              )
            )
          ));
        });
        body.appendChild(grid);
      } else if (tab === "mission") {
        const ch = selected || chState.active_session?.challenge || chState.featured_daily;
        if (!ch) { body.appendChild(el("div", { class: "media-card" }, "Pick a challenge from the Adventure Board!")); return; }
        const sess = chState.active_session?.challenge_id === ch.id ? chState.active_session : null;
        body.appendChild(el("div", { style: `display:flex;align-items:center;gap:14px;padding:14px;border-radius:20px;background:linear-gradient(135deg,${ch.color1},${ch.color2});border:2px solid #FEF08A` },
          badgeBox(ch),
          el("div", { style: "flex:1" },
            el("div", { style: "font-size:22px;font-weight:900" }, `${ch.title}  ⭐ +${ch.stars}`),
            el("div", { style: "font-size:14px;margin-top:4px" }, ch.instructions),
            el("div", { style: "font-size:12px;color:#FEF08A;margin-top:5px;font-weight:700" },
              `${ch.materials?.length ? `📦 Need: ${ch.materials.join(", ")}` : ""}${ch.supervision_required ? "  ·  👨‍👦 Do With Dad!" : ""}${ch.approval_required ? "  ·  ✋ Dad Approves Stars" : ""}`
            )
          )
        ));

        // Steps + Voice / Timer controls
        const stepsBox = el("div", { style: "display:flex;flex-direction:column;gap:8px" });
        (ch.steps || []).forEach((s, i) => {
          const done = Boolean(checkedSteps[i]);
          stepsBox.appendChild(el("button", {
            type: "button",
            style: `text-align:left;padding:10px 12px;border-radius:14px;background:${done ? "rgba(34,197,94,0.28)" : "rgba(255,255,255,0.08)"};border:1.5px solid ${done ? "#4ADE80" : "rgba(255,255,255,0.22)"};color:#FFF;font-size:14px;font-weight:700`,
            onClick: () => { checkedSteps[i] = !done; speak(s); draw(); },
          }, `${done ? "✅" : `${i + 1}.`}  ${s}`));
        });
        if (hintText) {
          stepsBox.appendChild(el("div", { style: "padding:10px 12px;border-radius:14px;background:rgba(168,85,247,0.28);border:1.5px solid #D8B4FE;color:#FEF08A;font-weight:800" }, `💡 ASTRA Hint: ${hintText}`));
        }
        body.appendChild(stepsBox);

        const toolsRow = el("div", { style: "display:flex;flex-wrap:wrap;gap:8px;align-items:center" },
          el("button", { type: "button", class: "pill-btn", style: "background:#2563EB", onClick: () => speak(`${ch.title}. ${ch.instructions}`) }, "🔊 Read Instructions"),
          el("button", {
            type: "button", class: "pill-btn purple",
            onClick: () => {
              const hints = ch.hints?.length ? ch.hints : [ch.instructions];
              const idx = sess ? (Number(sess.hint_index || 0) % hints.length) : 0;
              hintText = hints[idx];
              speak(`Here is a hint! ${hintText}`);
              if (sess) doAction("hint", { session_id: sess.id });
              else draw();
            },
          }, "💡 Give Me a Hint"),
          el("button", {
            type: "button", class: "pill-btn",
            onClick: () => {
              if (timerId) { stopTimer(); draw(); return; }
              if (timerSec <= 0) timerSec = Number(ch.timer_seconds || 120);
              timerId = setInterval(() => {
                timerSec = Math.max(0, timerSec - 1);
                if (timerSec === 0) { stopTimer(); speak(`Time's up! Amazing job, ${chState.child_name}!`); }
                draw();
              }, 1000);
              draw();
            },
          }, timerId ? `⏸ Timer ${fmtClock(timerSec)}` : `⏱ Timer ${fmtClock(timerSec || ch.timer_seconds || 120)}`)
        );
        body.appendChild(toolsRow);

        body.appendChild(el("div", { style: "display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-top:auto;padding-top:6px" },
          el("button", { type: "button", class: "pill-btn", onClick: () => { tab = "board"; draw(); } }, "← Board"),
          ...(sess ? [
            el("button", { type: "button", class: "pill-btn", style: "background:#F59E0B;color:#0F172A", onClick: () => doAction(sess.status === "paused" ? "resume" : "pause", { session_id: sess.id }) }, sess.status === "paused" ? "▶ Resume" : "⏸ Pause"),
            el("button", { type: "button", class: "pill-btn", style: "background:rgba(239,68,68,0.32)", onClick: () => doAction("abandon", { session_id: sess.id }) }, "✕ Stop"),
          ] : [
            el("button", { type: "button", class: "pill-btn", style: "background:#0284C7;height:46px;font-size:15px", onClick: () => doAction("start", { challenge_id: ch.id }) }, "🚀 START CHALLENGE"),
          ]),
          el("div", { style: "flex:1" }),
          el("button", {
            type: "button", class: "pill-btn green", style: "height:48px;font-size:16px",
            onClick: () => doAction("complete", sess ? { session_id: sess.id } : { challenge_id: ch.id }),
          }, "🏆 COMPLETE CHALLENGE!")
        ));
      } else if (tab === "achievements") {
        const grid = el("div", { class: "card-grid" });
        (chState.achievements || []).forEach((a) => {
          const pct = Math.min(100, Math.round((Number(a.progress || 0) / Math.max(1, Number(a.target || 1))) * 100));
          grid.appendChild(el("div", {
            style: `display:flex;align-items:center;gap:12px;padding:12px;border-radius:20px;background:${a.unlocked ? "rgba(250,204,21,0.22)" : "rgba(255,255,255,0.08)"};border:2px solid ${a.unlocked ? "#FACC15" : "rgba(255,255,255,0.2)"}`,
            onClick: () => speak(`${a.title}. ${a.description}`),
          },
            badgeBox(a, !a.unlocked),
            el("div", { style: "flex:1" },
              el("div", { style: "display:flex;justify-content:space-between;align-items:center" },
                el("strong", { style: `font-size:16px;color:${a.unlocked ? "#FEF08A" : "#FFF"}` }, a.title),
                el("span", { style: `padding:2px 8px;border-radius:999px;font-size:11px;font-weight:900;background:${a.unlocked ? "#22C55E" : "rgba(255,255,255,0.14)"};color:${a.unlocked ? "#052E16" : "#FFF"}` }, a.unlocked ? "✓ UNLOCKED" : `${a.progress}/${a.target}`)
              ),
              el("div", { style: "font-size:12px;color:#CBD5E1;margin:4px 0 6px" }, a.description),
              el("div", { style: "height:10px;border-radius:999px;background:rgba(0,0,0,0.35);overflow:hidden" },
                el("div", { style: `height:100%;width:${pct}%;background:${a.unlocked ? "#FACC15" : a.color};border-radius:999px` })
              )
            )
          ));
        });
        body.appendChild(grid);
      } else {
        body.appendChild(el("div", { style: "display:flex;gap:8px;align-items:center" },
          el("button", { type: "button", class: `pill-btn pink${rewardTab === "cosmetic" ? " active" : ""}`, onClick: () => { rewardTab = "cosmetic"; draw(); } }, "✨ Cool Unlocks & Gear"),
          el("button", { type: "button", class: `pill-btn pink${rewardTab === "real_world" ? " active" : ""}`, onClick: () => { rewardTab = "real_world"; draw(); } }, "🎁 Real-World Dad Rewards")
        ));
        const grid = el("div", { class: "card-grid" });
        (chState.rewards || []).filter((r) => r.reward_type === rewardTab).forEach((r) => {
          const canAfford = Number(chState.star_balance || 0) >= Number(r.cost_stars || 0);
          grid.appendChild(el("div", {
            style: `display:flex;align-items:center;gap:12px;padding:12px;border-radius:20px;background:${r.equipped ? "rgba(34,197,94,0.22)" : "rgba(255,255,255,0.08)"};border:2px solid ${r.equipped ? "#4ADE80" : "rgba(255,255,255,0.22)"}`,
          },
            badgeBox(r),
            el("div", { style: "flex:1" },
              el("strong", { style: "font-size:16px" }, r.title),
              el("div", { style: "font-size:12px;color:#CBD5E1;margin:3px 0 8px" }, r.description),
              el("div", { style: "display:flex;justify-content:space-between;align-items:center" },
                el("span", { style: "font-size:11px;color:#FDE68A;font-weight:800" }, r.reward_type === "real_world" ? (r.pending_count ? `⏳ ${r.pending_count} waiting on Dad` : "👨‍👦 Fulfilled by Dad") : String(r.slot || "").toUpperCase()),
                el("button", {
                  type: "button",
                  class: `pill-btn${r.equipped ? " green" : canAfford || r.owned ? " active" : ""}`,
                  style: "height:32px;font-size:12px",
                  onClick: () => {
                    if (r.owned) doAction("equip", { reward_id: r.id, equip: !r.equipped });
                    else if (canAfford) doAction("redeem", { reward_id: r.id });
                    else toast(`Earn ${r.cost_stars - chState.star_balance} more stars for ${r.title}!`);
                  },
                }, r.equipped ? "✓ Equipped" : r.owned ? "✨ Equip" : `⭐ ${r.cost_stars} Unlock`)
              )
            )
          ));
        });
        body.appendChild(grid);
      }
    }

    load(true);
    return () => stopTimer();
  }

  window.KidsWeb.register("challenges", renderChallenges);
})();
