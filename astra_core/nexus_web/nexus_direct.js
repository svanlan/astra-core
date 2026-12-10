/* NEXUS ASTRA Direct — Conversational AI, Voice (STT/Kokoro TTS) & Timers (Milestone 2)
 * Reuses ASTRA Core's exact conversation, streaming, memory, tool, Whisper, and Kokoro pipelines.
 */
(() => {
  "use strict";

  let activeSessionId = null;
  let activeTurns = [];
  let activeTimers = [];
  let timerOffsetSec = 0;
  let timerTickInterval = null;
  let abortController = null;
  let currentAudio = null;
  let autoSpeak = false;
  let voiceState = "idle"; // idle | listening | processing | speaking
  let mediaRecorderCtx = null;

  function N() { return window.NEXUS; }
  function A() { return window.NEXUSActions; }
  function el(tag, attrs, ...children) { return N().el(tag, attrs, children); }

  function renderMarkdown(text) {
    const wrap = el("div", { class: "md-body" });
    const src = String(text || "");
    const parts = src.split(/(```[\s\S]*?```)/g);
    parts.forEach((part) => {
      if (part.startsWith("```") && part.endsWith("```")) {
        const inner = part.slice(3, -3).replace(/^[a-zA-Z0-9_-]*\n/, "");
        const pre = el("pre", { class: "md-code-block" }, el("code", {}, inner));
        const copyBtn = A().actionButton({
          label: "Copy",
          className: "btn-ghost btn-xs md-copy-btn",
          onClick: () => { navigator.clipboard?.writeText(inner); N().toast("Code copied."); },
        });
        wrap.appendChild(el("div", { class: "md-code-wrap" }, copyBtn, pre));
        return;
      }
      part.split(/\n{2,}/).forEach((para) => {
        const trimmed = para.trim();
        if (!trimmed) return;
        const p = el("p", { class: "md-p" });
        // Safe inline code and bold rendering without innerHTML
        const tokens = trimmed.split(/(`[^`]+`|\*\*[^*]+\*\*)/g);
        tokens.forEach((tok) => {
          if (tok.startsWith("`") && tok.endsWith("`")) {
            p.appendChild(el("code", { class: "md-inline-code" }, tok.slice(1, -1)));
          } else if (tok.startsWith("**") && tok.endsWith("**")) {
            p.appendChild(el("strong", {}, tok.slice(2, -2)));
          } else {
            p.appendChild(document.createTextNode(tok));
          }
        });
        wrap.appendChild(p);
      });
    });
    return wrap;
  }

  // Client-side 16kHz mono 16-bit PCM WAV encoder for direct Whisper STT compatibility
  function encodeWav16k(floatChunks, inputSampleRate) {
    const totalLen = floatChunks.reduce((acc, c) => acc + c.length, 0);
    const merged = new Float32Array(totalLen);
    let offset = 0;
    for (const c of floatChunks) { merged.set(c, offset); offset += c.length; }
    const targetRate = 16000;
    const ratio = inputSampleRate / targetRate;
    const outLen = Math.max(1, Math.floor(merged.length / ratio));
    const pcm = new Int16Array(outLen);
    for (let i = 0; i < outLen; i++) {
      const s = Math.max(-1, Math.min(1, merged[Math.floor(i * ratio)] || 0));
      pcm[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
    }
    const buf = new ArrayBuffer(44 + pcm.length * 2);
    const view = new DataView(buf);
    const writeStr = (off, s) => { for (let i = 0; i < s.length; i++) view.setUint8(off + i, s.charCodeAt(i)); };
    writeStr(0, "RIFF");
    view.setUint32(4, 36 + pcm.length * 2, true);
    writeStr(8, "WAVE");
    writeStr(12, "fmt ");
    view.setUint32(16, 16, true);
    view.setUint16(20, 1, true);
    view.setUint16(22, 1, true);
    view.setUint32(24, targetRate, true);
    view.setUint32(28, targetRate * 2, true);
    view.setUint16(32, 2, true);
    view.setUint16(34, 16, true);
    writeStr(36, "data");
    view.setUint32(40, pcm.length * 2, true);
    for (let i = 0; i < pcm.length; i++) view.setInt16(44 + i * 2, pcm[i], true);
    return new Blob([buf], { type: "audio/wav" });
  }

  function stopSpeech() {
    if (currentAudio) {
      currentAudio.pause();
      currentAudio.src = "";
      currentAudio = null;
    }
    voiceState = "idle";
  }

  async function speakText(text, onStateChange) {
    stopSpeech();
    if (!text || !text.trim()) return;
    voiceState = "speaking";
    if (onStateChange) onStateChange("speaking");
    try {
      const resp = await fetch("/nexus-api/direct/tts", {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: text.slice(0, 1800) }),
      });
      if (!resp.ok) throw new Error("Kokoro TTS unavailable");
      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      currentAudio = audio;
      audio.onended = () => {
        URL.revokeObjectURL(url);
        currentAudio = null;
        voiceState = "idle";
        if (onStateChange) onStateChange("idle");
      };
      audio.onerror = () => {
        URL.revokeObjectURL(url);
        currentAudio = null;
        voiceState = "idle";
        if (onStateChange) onStateChange("idle");
      };
      await audio.play();
    } catch (err) {
      voiceState = "idle";
      if (onStateChange) onStateChange("idle");
      N().toast(`Speech playback failed: ${err?.message || "unavailable"}`);
    }
  }

  function fmtCountdown(sec) {
    const s = Math.max(0, Math.floor(sec));
    const h = Math.floor(s / 3600);
    const m = Math.floor((s % 3600) / 60);
    const r = s % 60;
    return h > 0
      ? `${h}:${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}`
      : `${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}`;
  }

  function renderAstraDirect(main) {
    if (timerTickInterval) { clearInterval(timerTickInterval); timerTickInterval = null; }
    const root = el("section", { class: "view-wrap direct-view" });
    main.appendChild(root);

    let stateData = null;

    async function loadState(preserveTurns = false) {
      try {
        const data = await N().api("/nexus-api/direct/state");
        stateData = data;
        timerOffsetSec = (data.server_time || Date.now() / 1000) - Date.now() / 1000;
        activeTimers = data.timers || [];
        if (!preserveTurns) {
          activeSessionId = data.ai?.session || null;
          activeTurns = data.ai?.history || [];
        }
        render();
      } catch (err) {
        root.textContent = "";
        root.appendChild(el("div", { class: "glass-card form-error", role: "alert" }, err?.message || "ASTRA Direct unavailable."));
      }
    }

    function render() {
      root.textContent = "";
      const ai = stateData?.ai || {};
      const prefs = ai.preferences || {};
      const pers = stateData?.personality || {};
      const localDiag = ai.local_inference || {};
      const providerLabel = localDiag.active_node === "primary" ? "ASTRA-2 GPU" : localDiag.active_node === "fallback" ? "ASTRA-CORE CPU" : (ai.local_model || "Ollama");

      const voiceStatusPill = el("span", { class: `voice-pill voice-${voiceState}`, role: "status", "aria-live": "polite" }, voiceState.toUpperCase());
      const setVoiceUI = (st) => {
        voiceState = st;
        voiceStatusPill.textContent = st.toUpperCase();
        voiceStatusPill.className = `voice-pill voice-${st}`;
      };

      // --- Left Sidebar: Conversations + Timers ---
      const convList = el("div", { class: "direct-conv-list" });
      (stateData?.conversations || []).slice(0, 15).forEach((c) => {
        const cid = c.id || c.session || "";
        const isCur = cid === activeSessionId;
        const btn = el(
          "button",
          { type: "button", class: `conv-item ${isCur ? "is-active" : ""}` },
          el("span", { class: "conv-title" }, c.title || c.preview || "Conversation"),
          el("span", { class: "conv-meta mono-muted" }, c.updated ? N().fmtRelative(c.updated) : `${c.turns || 0} turns`)
        );
        btn.addEventListener("click", async () => {
          try {
            const res = await N().api(`/nexus-api/direct/conversations/${encodeURIComponent(cid)}`);
            activeSessionId = res.session_id;
            activeTurns = res.turns || [];
            render();
          } catch (e) { N().toast(e?.message || "Failed to load conversation."); }
        });
        convList.appendChild(btn);
      });

      const timersList = el("div", { class: "timers-list" });
      function drawTimers() {
        timersList.textContent = "";
        const nowServer = Date.now() / 1000 + timerOffsetSec;
        const live = (activeTimers || []).filter((t) => !t.cancelled && (t.due || t.due_at || t.expires_at || 0) > nowServer - 5);
        if (!live.length) {
          timersList.appendChild(el("p", { class: "mono-muted" }, "No active timers."));
          return;
        }
        live.forEach((t) => {
          const rem = (t.due || t.due_at || t.expires_at || nowServer) - nowServer;
          timersList.appendChild(
            el(
              "div",
              { class: `timer-row ${rem <= 0 ? "timer-due" : ""}` },
              el("div", {}, el("div", { class: "timer-label" }, t.label || "Timer"), el("div", { class: "timer-rem mono" }, rem <= 0 ? "DUE" : fmtCountdown(rem))),
              A().actionButton({
                label: "×",
                ariaLabel: `Cancel timer ${t.label || ""}`,
                className: "btn-icon-xs",
                onClick: async (btn) => {
                  const r = await A().execute({ action: "direct.timer.cancel", target: String(t.id), params: { timer_id: String(t.id) }, buttonEl: btn });
                  if (r.ok && r.details?.timers) { activeTimers = r.details.timers; drawTimers(); }
                },
              })
            )
          );
        });
      }
      drawTimers();
      if (timerTickInterval) clearInterval(timerTickInterval);
      timerTickInterval = setInterval(drawTimers, 1000);

      const quickTimerRow = el(
        "div",
        { class: "quick-timers" },
        ...[
          { l: "1m", s: 60 },
          { l: "5m", s: 300 },
          { l: "10m", s: 600 },
          { l: "25m", s: 1500 },
        ].map((q) =>
          A().actionButton({
            label: `+${q.l}`,
            className: "btn-ghost btn-xs",
            onClick: async (btn) => {
              const r = await A().execute({ action: "direct.timer.create", target: q.l, params: { label: `${q.l} Timer`, seconds: q.s }, buttonEl: btn });
              if (r.ok && r.details?.timers) { activeTimers = r.details.timers; drawTimers(); }
            },
          })
        )
      );

      const leftPane = el(
        "aside",
        { class: "direct-sidebar glass-card", "aria-label": "Conversations and Timers" },
        el(
          "div",
          { class: "direct-side-head" },
          el("h3", {}, "Conversations"),
          A().actionButton({
            label: "+ New",
            className: "btn-primary btn-xs",
            onClick: async () => {
              const r = await N().api("/nexus-api/direct/conversations/new", { method: "POST" });
              activeSessionId = r.session_id;
              activeTurns = [];
              stateData.conversations = r.conversations || [];
              render();
            },
          })
        ),
        convList,
        el("div", { class: "direct-timers-box" },
          el("h4", { class: "detail-subhead" }, "Active Timers"),
          quickTimerRow,
          timersList
        )
      );

      // --- Center Stage: Header + Transcript + Composer ---
      const transcript = el("div", { class: "direct-transcript", role: "log", "aria-live": "polite", "aria-label": "ASTRA conversation" });
      if (!activeTurns.length) {
        transcript.appendChild(
          el(
            "div",
            { class: "direct-empty" },
            el("h3", {}, "ASTRA Direct"),
            el("p", { class: "mono-muted" }, `Connected to ${providerLabel} (${ai.local_model || "local"}) · Voice: ${pers.voice || "Kokoro"} · Profile: ${pers.profile || "family"}`),
            el("div", { class: "direct-starters" }, ...[
              "Turn off the office lights",
              "Set a 5 minute timer for coffee",
              "What lights are currently on?",
              "Summarize household infrastructure status",
            ].map((prompt) =>
              A().actionButton({
                label: prompt,
                className: "btn-ghost btn-sm",
                onClick: () => sendPrompt(prompt, false),
              })
            ))
          )
        );
      } else {
        activeTurns.forEach((turn) => {
          transcript.appendChild(
            el("div", { class: "chat-bubble chat-user" }, el("div", { class: "chat-role" }, "You"), el("div", { class: "chat-text" }, turn.heard))
          );
          const metaParts = [turn.provider, turn.model, turn.duration_ms ? `${turn.duration_ms} ms` : ""].filter(Boolean).join(" · ");
          const toolCard = (turn.tool || turn.lighting)
            ? el(
                "div",
                { class: "tool-feedback-card" },
                el("span", { class: "verify-badge verify-ok" }, "✓ Tool Executed"),
                el("span", { class: "mono-muted" }, turn.tool?.name || (turn.lighting ? "lighting" : "action"))
              )
            : null;
          transcript.appendChild(
            el(
              "div",
              { class: "chat-bubble chat-astra" },
              el(
                "div",
                { class: "chat-head" },
                el("span", { class: "chat-role" }, "ASTRA"),
                el("span", { class: "mono-muted chat-meta" }, metaParts),
                el("div", { class: "chat-msg-actions" },
                  A().actionButton({ label: "Speak", className: "btn-ghost btn-xs", onClick: () => speakText(turn.response, setVoiceUI) }),
                  A().actionButton({ label: "Copy", className: "btn-ghost btn-xs", onClick: () => { navigator.clipboard?.writeText(turn.response || ""); N().toast("Response copied."); } })
                )
              ),
              toolCard,
              renderMarkdown(turn.response)
            )
          );
        });
      }

      const input = el("textarea", {
        class: "apex-input direct-input",
        rows: "2",
        placeholder: "Message ASTRA… (Enter to send, Shift+Enter for newline)",
        "aria-label": "Message ASTRA",
      });
      const sendBtn = el("button", { type: "button", class: "btn-primary" }, "Send");
      const stopBtn = el("button", { type: "button", class: "btn-danger", hidden: true }, "Stop");
      const stopAudioBtn = A().actionButton({ label: "Mute", className: "btn-ghost btn-sm", onClick: () => { stopSpeech(); setVoiceUI("idle"); } });

      // Microphone PTT button
      const micSecure = window.isSecureContext && navigator.mediaDevices && navigator.mediaDevices.getUserMedia;
      const micBtn = el("button", {
        type: "button",
        class: "btn-ghost mic-btn",
        title: micSecure ? "Click to speak (Whisper STT + Kokoro TTS)" : "Microphone requires secure context (127.0.0.1:8766 or HTTPS)",
        "aria-label": "Voice input microphone",
      }, "🎙 Speak");
      micBtn.disabled = !micSecure || !stateData?.voice_available;

      micBtn.addEventListener("click", async () => {
        if (mediaRecorderCtx) {
          // Stop recording and transcribe
          const { stream, ctx, proc, chunks } = mediaRecorderCtx;
          mediaRecorderCtx = null;
          proc.disconnect();
          stream.getTracks().forEach((t) => t.stop());
          const rate = ctx.sampleRate;
          await ctx.close();
          micBtn.textContent = "🎙 Speak";
          micBtn.classList.remove("is-recording");
          setVoiceUI("processing");
          try {
            const wav = encodeWav16k(chunks, rate);
            const r = await fetch("/nexus-api/direct/stt", {
              method: "POST",
              credentials: "same-origin",
              headers: { "Content-Type": "audio/wav" },
              body: wav,
            });
            const data = await r.json();
            if (r.ok && data.text) {
              await sendPrompt(data.text, true);
            } else {
              N().toast(data?.error?.message || "No speech detected.");
              setVoiceUI("idle");
            }
          } catch (err) {
            N().toast(`Voice input failed: ${err?.message || "error"}`);
            setVoiceUI("idle");
          }
          return;
        }
        try {
          stopSpeech();
          const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
          const ctx = new (window.AudioContext || window.webkitAudioContext)();
          const source = ctx.createMediaStreamSource(stream);
          const proc = ctx.createScriptProcessor(4096, 1, 1);
          const chunks = [];
          proc.onaudioprocess = (e) => { chunks.push(new Float32Array(e.inputBuffer.getChannelData(0))); };
          source.connect(proc);
          proc.connect(ctx.destination);
          mediaRecorderCtx = { stream, ctx, proc, chunks };
          micBtn.textContent = "⏹ Stop";
          micBtn.classList.add("is-recording");
          setVoiceUI("listening");
        } catch (err) {
          N().toast(`Microphone access denied: ${err?.message || "check browser permissions"}`);
          setVoiceUI("idle");
        }
      });

      async function sendPrompt(text, spoken = false) {
        const clean = String(text || "").trim();
        if (!clean || abortController) return;
        input.value = "";
        sendBtn.disabled = true;
        stopBtn.hidden = false;
        setVoiceUI("processing");

        // Append optimistic user bubble + streaming assistant bubble
        const userBubble = el("div", { class: "chat-bubble chat-user" }, el("div", { class: "chat-role" }, "You"), el("div", { class: "chat-text" }, clean));
        const streamBody = el("div", { class: "chat-text mono-muted" }, "Thinking…");
        const streamBubble = el("div", { class: "chat-bubble chat-astra" }, el("div", { class: "chat-role" }, "ASTRA"), streamBody);
        if (transcript.querySelector(".direct-empty")) transcript.textContent = "";
        transcript.appendChild(userBubble);
        transcript.appendChild(streamBubble);
        transcript.scrollTop = transcript.scrollHeight;

        abortController = new AbortController();
        let accum = "";
        try {
          const resp = await fetch("/nexus-api/direct/turn/stream", {
            method: "POST",
            credentials: "same-origin",
            headers: { "Content-Type": "application/json" },
            signal: abortController.signal,
            body: JSON.stringify({
              text: clean,
              allow_cloud: !!prefs.cloud_allowed,
              spoken,
              session_id: activeSessionId,
            }),
          });
          const reader = resp.body.getReader();
          const dec = new TextDecoder();
          let buf = "";
          while (true) {
            const { value, done } = await reader.read();
            if (done) break;
            buf += dec.decode(value, { stream: true });
            const lines = buf.split("\n");
            buf = lines.pop() || "";
            for (const line of lines) {
              if (!line.trim()) continue;
              const ev = JSON.parse(line);
              if (ev.event === "chunk") {
                accum += ev.text || "";
                streamBody.className = "chat-text";
                streamBody.textContent = accum;
                transcript.scrollTop = transcript.scrollHeight;
              } else if (ev.event === "final" && ev.turn) {
                activeTurns.push(ev.turn);
                if (spoken || autoSpeak) {
                  speakText(ev.turn.response, setVoiceUI);
                } else {
                  setVoiceUI("idle");
                }
              } else if (ev.event === "error") {
                N().toast(ev.error?.message || "ASTRA turn failed.");
                setVoiceUI("idle");
              }
            }
          }
        } catch (err) {
          if (err.name === "AbortError") {
            N().toast("Response interrupted.");
          } else {
            N().toast(`Direct error: ${err?.message || "network error"}`);
          }
          setVoiceUI("idle");
        } finally {
          abortController = null;
          sendBtn.disabled = false;
          stopBtn.hidden = true;
          loadState(true);
        }
      }

      sendBtn.addEventListener("click", () => sendPrompt(input.value, false));
      stopBtn.addEventListener("click", () => { if (abortController) abortController.abort(); });
      input.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendPrompt(input.value, false); }
      });

      const autoSpeakToggle = el("label", { class: "inline-check" },
        (() => {
          const cb = el("input", { type: "checkbox" });
          cb.checked = autoSpeak;
          cb.addEventListener("change", () => { autoSpeak = cb.checked; });
          return cb;
        })(),
        el("span", {}, "Auto-speak (Kokoro)")
      );

      const centerPane = el(
        "div",
        { class: "direct-main glass-card" },
        el(
          "div",
          { class: "direct-header" },
          el("div", {},
            el("h2", { class: "view-title" }, "ASTRA Direct"),
            el("p", { class: "mono-muted" }, `${providerLabel} · ${ai.local_model || "local"} · ${pers.voice || "Kokoro"} · Privacy: ${prefs.cloud_allowed ? "Cloud Enabled" : "Local Only"}`)
          ),
          el("div", { class: "direct-header-controls" }, voiceStatusPill, autoSpeakToggle, stopAudioBtn)
        ),
        transcript,
        el("div", { class: "direct-composer" }, micBtn, input, stopBtn, sendBtn)
      );

      // --- Right Inspector: Provider/Privacy & Memory ---
      const modeSelect = el("select", { class: "apex-input", "aria-label": "Intelligence routing mode" },
        el("option", { value: "LOCAL_ONLY" }, "Local Only (Private)"),
        el("option", { value: "AUTO" }, "Auto (Local Preferred)"),
        el("option", { value: "CLOUD_PREFERRED" }, "Cloud Preferred")
      );
      modeSelect.value = prefs.mode || "AUTO";
      modeSelect.addEventListener("change", async () => {
        const allowCloud = modeSelect.value !== "LOCAL_ONLY";
        await A().execute({
          action: "direct.preferences.update",
          target: "astra-direct",
          params: { mode: modeSelect.value, cloud_allowed: allowCloud },
          confirmTitle: allowCloud ? "Enable Cloud Intelligence?" : "",
          confirmDesc: allowCloud ? "Allow ASTRA Direct to route queries to the configured external cloud provider?" : "",
          riskTier: allowCloud ? "sensitive" : "routine",
        });
        loadState(true);
      });

      const factsList = el("div", { class: "facts-list" });
      (stateData?.facts || []).slice(0, 12).forEach((f) => {
        const fname = f.name || f.key || "";
        factsList.appendChild(
          el("div", { class: "fact-row" },
            el("div", {}, el("strong", {}, fname), el("span", { class: "mono-muted" }, ` ${f.value || ""}`)),
            A().actionButton({
              label: "×",
              ariaLabel: `Forget memory ${fname}`,
              className: "btn-icon-xs",
              onClick: async (btn) => {
                await A().execute({
                  action: "direct.memory.delete", target: fname, params: { name: fname },
                  confirmTitle: "Forget Memory Fact?", confirmDesc: `Remove "${fname}" from ASTRA Direct memory?`,
                  riskTier: "sensitive", buttonEl: btn,
                });
                loadState(true);
              },
            })
          )
        );
      });

      const rightPane = el(
        "aside",
        { class: "direct-inspector glass-card", "aria-label": "Intelligence Controls and Memory" },
        el("h3", {}, "Intelligence"),
        el("label", { class: "field-label" }, el("span", {}, "Provider Policy"), modeSelect),
        el("div", { class: "inspector-meta mono-muted" },
          el("div", {}, `Local Model: ${ai.local_model || "—"}`),
          el("div", {}, `Profile: ${pers.profile || "family"}`),
          el("div", {}, `Voice: ${pers.voice || "Kokoro"} (${pers.speed || 1.0}x)`),
          el("div", {}, `Mic Context: ${micSecure ? "Secure (Ready)" : "Requires 127.0.0.1 / HTTPS"}`)
        ),
        el("h4", { class: "detail-subhead" }, "Saved Memory"),
        factsList.children.length ? factsList : el("p", { class: "mono-muted" }, "No saved memory facts.")
      );

      root.appendChild(el("div", { class: "direct-grid" }, leftPane, centerPane, rightPane));
      requestAnimationFrame(() => { transcript.scrollTop = transcript.scrollHeight; });
    }

    loadState(false);
  }

  window.NEXUSDirect = { renderAstraDirect };
  if (window.NEXUS && typeof window.NEXUS.registerView === "function") {
    window.NEXUS.registerView("astra-direct", renderAstraDirect);
  }
})();
