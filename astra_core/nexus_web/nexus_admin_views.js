(function () {
  "use strict";
  const N = window.NEXUS;
  if (!N) return;
  const { el, api, state, toast, statusPill, severityKind, meterRow, fmtBytes, fmtRelative, requireAdminBanner, openModal, mountTerminalIframe, applyPrefs, registerView } = N;

  // 1. Personality Lab
  registerView("personality", (container) => {
    container.appendChild(el("div", { class: "hero-strip" }, [
      el("div", {}, [
        el("h2", { class: "hero-heading" }, ["Personality ", el("span", { class: "accent", text: "Lab" })]),
        el("p", { class: "hero-sub", text: "Instructions, voice synthesis, profile policies, and live audition" }),
      ]),
    ]));
    if (!state.session.unlocked) {
      container.appendChild(requireAdminBanner("Personality Lab is Locked", "Unlock administration to edit ASTRA personality, voice settings, or device profiles."));
      return;
    }

    const body = el("div", { class: "glass-card", text: "Loading personality configuration…" });
    container.appendChild(body);

    async function load() {
      try {
        const data = await api("/nexus-admin/personality");
        renderForm(data);
      } catch (e) {
        body.textContent = "";
        body.appendChild(el("div", { class: "empty-state", text: e.message }));
      }
    }

    function renderForm(data) {
      body.textContent = "";
      const s = data.settings;
      const fam = el("textarea", { class: "apex-textarea", maxlength: 8000, value: s.family_instructions || "" });
      const adu = el("textarea", { class: "apex-textarea", maxlength: 8000, value: s.adult_instructions || "" });
      const verb = el("select", { class: "apex-select" }, ["Concise", "Balanced", "Detailed"].map((v) => el("option", { value: v, text: v, selected: s.verbosity === v })));
      const loc = el("select", { class: "apex-select" }, ["en-US", "en-GB"].map((v) => el("option", { value: v, text: v, selected: s.locale === v })));
      const voiceOpts = (data.voices && data.voices.length ? data.voices : [s.voice || ""]).filter(Boolean);
      const voice = voiceOpts.length
        ? el("select", { class: "apex-select" }, voiceOpts.map((v) => el("option", { value: v, text: v, selected: s.voice === v })))
        : el("input", { class: "apex-input", value: s.voice || "", readonly: true });
      const speed = el("input", { class: "apex-input", type: "number", min: "0.65", max: "1.5", step: "0.05", value: s.speed ?? 1.05 });
      const humor = el("input", { type: "checkbox", checked: s.humor });
      const profanity = el("input", { type: "checkbox", checked: s.profanity });
      const followups = el("input", { type: "checkbox", checked: s.followups });
      const jokeWords = el("input", { class: "apex-input", value: s.adult_joke_words || "" });
      const jokePhrases = el("textarea", { class: "apex-textarea", value: s.adult_joke_phrases || "" });
      const jokeFallback = el("input", { type: "checkbox", checked: s.adult_joke_fallback });

      const form = el("form", {
        class: "apex-form",
        onSubmit: async (e) => {
          e.preventDefault();
          try {
            const payload = {
              revision: data.revision,
              settings: {
                profile: "family",
                family_instructions: fam.value,
                adult_instructions: adu.value,
                verbosity: verb.value,
                humor: humor.checked,
                profanity: profanity.checked,
                followups: followups.checked,
                adult_joke_words: jokeWords.value,
                adult_joke_phrases: jokePhrases.value,
                adult_joke_fallback: jokeFallback.checked,
                locale: loc.value,
                voice: voice.value || "",
                speed: Number(speed.value),
              },
            };
            const updated = await api("/nexus-admin/personality", { method: "PUT", body: payload });
            toast("Personality saved (revision " + updated.revision + ").");
            renderForm(updated);
          } catch (ex) {
            toast(ex.message, true);
          }
        },
      }, [
        el("div", { class: "card-head" }, [
          el("span", { class: "mono-muted", text: `Revision ${data.revision} · Engine: ${data.engine}` }),
          el("div", { style: "display:flex;gap:8px" }, [
            el("button", {
              type: "button",
              class: "btn-ghost btn-sm",
              text: "Rollback Previous",
              disabled: data.revision < 1,
              onClick: async () => {
                try {
                  const res = await api("/nexus-admin/personality/rollback", { method: "POST", body: { revision: data.revision } });
                  toast("Rolled back to previous personality revision.");
                  renderForm(res);
                } catch (ex) { toast(ex.message, true); }
              },
            }),
            el("button", { type: "submit", class: "btn-primary btn-sm", text: "Save Personality" }),
          ]),
        ]),
        el("div", { class: "form-grid-2" }, [
          el("label", { class: "field-label" }, [el("span", { text: "Family Instructions (max 8,000 chars)" }), fam]),
          el("label", { class: "field-label" }, [el("span", { text: "Adult Instructions (max 8,000 chars)" }), adu]),
        ]),
        el("div", { class: "form-grid-3" }, [
          el("label", { class: "field-label" }, [el("span", { text: "Verbosity" }), verb]),
          el("label", { class: "field-label" }, [el("span", { text: "Locale" }), loc]),
          el("label", { class: "field-label" }, [el("span", { text: "Voice" }), voice]),
        ]),
        el("div", { class: "form-grid-3" }, [
          el("label", { class: "field-label" }, [el("span", { text: "Speaking Speed (0.65–1.5)" }), speed]),
          el("label", { class: "check-row" }, [humor, "Allow Humor"]),
          el("label", { class: "check-row" }, [profanity, "Allow Profanity (Adult)"]),
        ]),
        el("div", { class: "form-grid-2" }, [
          el("label", { class: "check-row" }, [followups, "Proactive Follow-ups"]),
          el("label", { class: "check-row" }, [jokeFallback, "Enable Adult Joke Fallback"]),
        ]),
        el("div", { class: "form-grid-2" }, [
          el("label", { class: "field-label" }, [el("span", { text: "Adult Joke Trigger Words" }), jokeWords]),
          el("label", { class: "field-label" }, [el("span", { text: "Adult Joke Trigger Phrases (one per line)" }), jokePhrases]),
        ]),
      ]);
      body.appendChild(form);

      // Device Profile Assignments & Adult Policy
      const policyWrap = el("div", { style: "margin-top:20px;padding-top:16px;border-top:1px solid var(--border-subtle)" }, [
        el("div", { class: "card-head" }, [
          el("h3", { class: "card-title", text: "Device Profile Assignments" }),
          el("label", { class: "check-row" }, [
            el("input", {
              type: "checkbox",
              checked: data.adult_allowed,
              onChange: async (e) => {
                try {
                  const res = await api("/nexus-admin/personality/adult", { method: "PUT", body: { enabled: e.target.checked } });
                  toast("Adult profile policy updated.");
                  renderForm(res);
                } catch (ex) { toast(ex.message, true); }
              },
            }),
            "Allow Adult Profiles",
          ]),
        ]),
        data.devices && data.devices.length
          ? el("div", { class: "feed-list" }, data.devices.map((d) =>
              el("div", { class: "feed-item" }, [
                el("div", { class: "feed-item-main" }, [
                  el("div", { class: "feed-item-title", text: d.name }),
                  el("div", { class: "feed-item-meta", text: `Assigned: ${d.assigned} · Active: ${d.active}` }),
                ]),
                el("div", { style: "display:flex;gap:8px;align-items:center" }, [
                  el("button", {
                    type: "button",
                    class: "btn-ghost btn-sm",
                    text: "Inspect Prompt",
                    onClick: async () => {
                      try {
                        const pr = await api("/nexus-admin/personality/prompt/" + encodeURIComponent(d.id));
                        openModal("Effective Prompt · " + d.name, el("pre", { class: "mono", style: "white-space:pre-wrap;max-height:60vh;overflow:auto", text: pr.prompt }));
                      } catch (ex) { toast(ex.message, true); }
                    },
                  }),
                  el("button", {
                    type: "button",
                    class: "btn-secondary btn-sm",
                    text: d.assigned === "adult" ? "Set Family" : "Set Adult",
                    onClick: async () => {
                      try {
                        const res = await api("/nexus-admin/personality/devices/" + encodeURIComponent(d.id), {
                          method: "PUT",
                          body: { profile: d.assigned === "adult" ? "family" : "adult" },
                        });
                        toast("Updated profile for " + d.name);
                        renderForm(res);
                      } catch (ex) { toast(ex.message, true); }
                    },
                  }),
                ]),
              ])
            ))
          : el("div", { class: "empty-state", text: "No terminals registered yet." }),
      ]);
      body.appendChild(policyWrap);

      // Live Text & Voice Preview
      const previewInput = el("input", { class: "apex-input", placeholder: "Enter a sample prompt or phrase to preview…", value: "Give me a quick system status update." });
      const previewOut = el("div", { class: "mono-muted", style: "margin-top:8px;white-space:pre-wrap" });
      const audioSlot = el("div", { style: "margin-top:8px" });
      body.appendChild(el("div", { style: "margin-top:20px;padding-top:16px;border-top:1px solid var(--border-subtle)" }, [
        el("h3", { class: "card-title", text: "Live Response & Voice Audition" }),
        el("div", { style: "display:flex;gap:8px;margin-top:10px;flex-wrap:wrap" }, [
          el("div", { style: "flex:1;min-width:220px" }, previewInput),
          el("button", {
            type: "button",
            class: "btn-secondary btn-sm",
            text: "Preview Text",
            onClick: async () => {
              previewOut.textContent = "Generating local preview…";
              try {
                const res = await api("/nexus-admin/preview", { method: "POST", body: { text: previewInput.value } });
                previewOut.textContent = res.text;
              } catch (ex) { previewOut.textContent = ex.message; }
            },
          }),
          el("button", {
            type: "button",
            class: "btn-primary btn-sm",
            text: "Audition Voice",
            onClick: async () => {
              audioSlot.textContent = "Synthesizing audio…";
              try {
                const res = await api("/nexus-admin/voice-preview", { method: "POST", body: { text: previewInput.value }, raw: true });
                const blob = await res.blob();
                const url = URL.createObjectURL(blob);
                audioSlot.textContent = "";
                audioSlot.appendChild(el("audio", { controls: true, autoplay: true, src: url }));
              } catch (ex) { audioSlot.textContent = ex.message; }
            },
          }),
        ]),
        previewOut,
        audioSlot,
      ]));
    }

    load();
  });

  // 2. Knowledge Library
  registerView("knowledge", (container) => {
    container.appendChild(el("div", { class: "hero-strip" }, [
      el("div", {}, [
        el("h2", { class: "hero-heading" }, ["Knowledge ", el("span", { class: "accent", text: "Library" })]),
        el("p", { class: "hero-sub", text: "Local reference documents and curated joke entries scoped by access profile" }),
      ]),
    ]));
    if (!state.session.unlocked) {
      container.appendChild(requireAdminBanner("Knowledge Library is Locked"));
      return;
    }

    const searchInput = el("input", { class: "apex-input", type: "search", placeholder: "Search documents…" });
    const listPane = el("div", { class: "doc-list" });
    const editorPane = el("div", { class: "glass-card" });

    let docs = [];
    let selected = null;

    function openEditor(doc) {
      selected = doc;
      const isNew = !doc;
      const d = doc || { id: "new", revision: 0, title: "", category: "", tags: "", content: "", format: "text", kind: "reference", access: "family", enabled: true };
      editorPane.textContent = "";
      const title = el("input", { class: "apex-input", value: d.title, required: true, maxlength: 120 });
      const cat = el("input", { class: "apex-input", value: d.category || "", maxlength: 80 });
      const tags = el("input", { class: "apex-input", value: d.tags || "", maxlength: 200 });
      const kind = el("select", { class: "apex-select" }, ["reference", "jokes"].map((v) => el("option", { value: v, text: v, selected: d.kind === v })));
      const access = el("select", { class: "apex-select" }, ["family", "adult", "admin"].map((v) => el("option", { value: v, text: v, selected: d.access === v })));
      const format = el("select", { class: "apex-select" }, ["text", "markdown"].map((v) => el("option", { value: v, text: v, selected: d.format === v })));
      const enabled = el("input", { type: "checkbox", checked: d.enabled !== false });
      const content = el("textarea", { class: "apex-textarea", style: "min-height:220px", value: d.content, required: true });

      editorPane.appendChild(el("form", {
        class: "apex-form",
        onSubmit: async (e) => {
          e.preventDefault();
          try {
            const res = await api("/nexus-admin/documents/" + encodeURIComponent(isNew ? "new" : d.id), {
              method: "PUT",
              body: {
                revision: d.revision || 0,
                title: title.value,
                category: cat.value,
                tags: tags.value,
                kind: kind.value,
                access: access.value,
                format: format.value,
                enabled: enabled.checked,
                content: content.value,
              },
            });
            toast("Saved document: " + res.document.title);
            await loadDocs(searchInput.value);
            openEditor(res.document);
          } catch (ex) { toast(ex.message, true); }
        },
      }, [
        el("div", { class: "card-head" }, [
          el("h3", { class: "card-title", text: isNew ? "New Document" : d.title }),
          el("div", { style: "display:flex;gap:8px" }, [
            !isNew ? el("button", {
              type: "button",
              class: "btn-danger btn-sm",
              text: "Delete",
              onClick: async () => {
                try {
                  await api("/nexus-admin/documents/" + encodeURIComponent(d.id), { method: "DELETE", body: { revision: d.revision } });
                  toast("Document deleted.");
                  await loadDocs(searchInput.value);
                  openEditor(null);
                } catch (ex) { toast(ex.message, true); }
              },
            }) : null,
            el("button", { type: "submit", class: "btn-primary btn-sm", text: "Save Document" }),
          ]),
        ]),
        el("div", { class: "form-grid-3" }, [
          el("label", { class: "field-label" }, [el("span", { text: "Title" }), title]),
          el("label", { class: "field-label" }, [el("span", { text: "Category" }), cat]),
          el("label", { class: "field-label" }, [el("span", { text: "Tags" }), tags]),
        ]),
        el("div", { class: "form-grid-3" }, [
          el("label", { class: "field-label" }, [el("span", { text: "Kind" }), kind]),
          el("label", { class: "field-label" }, [el("span", { text: "Access" }), access]),
          el("label", { class: "field-label" }, [el("span", { text: "Format" }), format]),
        ]),
        el("label", { class: "check-row" }, [enabled, "Enabled for ASTRA lookup"]),
        el("label", { class: "field-label" }, [el("span", { text: "Content" }), content]),
      ]));
    }

    async function loadDocs(q) {
      try {
        const res = await api("/nexus-admin/documents?q=" + encodeURIComponent(q || ""));
        docs = res.items || [];
        listPane.textContent = "";
        if (!docs.length) {
          listPane.appendChild(el("div", { class: "empty-state", text: "No matching documents." }));
          return;
        }
        for (const item of docs) {
          listPane.appendChild(el("button", {
            type: "button",
            class: "doc-item" + (selected && selected.id === item.id ? " selected" : ""),
            onClick: () => { openEditor(item); loadDocs(searchInput.value); },
          }, [
            el("strong", { text: item.title }),
            el("span", { class: "mono-muted", text: `${item.kind} · ${item.access} · rev ${item.revision}` }),
          ]));
        }
      } catch (ex) {
        listPane.textContent = "";
        listPane.appendChild(el("div", { class: "empty-state", text: ex.message }));
      }
    }

    searchInput.addEventListener("input", () => loadDocs(searchInput.value));
    container.appendChild(el("div", { class: "split-pane" }, [
      el("div", { class: "glass-card", style: "display:flex;flex-direction:column;gap:10px" }, [
        el("div", { style: "display:flex;gap:8px" }, [
          searchInput,
          el("button", { type: "button", class: "btn-primary btn-sm", text: "+ New", onClick: () => openEditor(null) }),
        ]),
        listPane,
      ]),
      editorPane,
    ]));

    openEditor(null);
    loadDocs("");
  });

  // 3. Credential Vault (write-only)
  registerView("vault", (container) => {
    container.appendChild(el("div", { class: "hero-strip" }, [
      el("div", {}, [
        el("h2", { class: "hero-heading" }, ["Credential ", el("span", { class: "accent", text: "Vault" })]),
        el("p", { class: "hero-sub", text: "Write-only Fernet-encrypted service credentials. Stored secrets are never displayed." }),
      ]),
    ]));
    if (!state.session.unlocked) {
      container.appendChild(requireAdminBanner("Credential Vault is Locked"));
      return;
    }

    const wrap = el("div", { class: "glass-card", text: "Loading Credential Vault…" });
    container.appendChild(wrap);

    async function load() {
      try {
        const data = await api("/nexus-admin/vault");
        renderVault(data);
      } catch (ex) {
        wrap.textContent = "";
        wrap.appendChild(el("div", { class: "empty-state", text: ex.message }));
      }
    }

    function renderVault(data) {
      wrap.textContent = "";
      const services = data.services || [];
      const credList = data.credentials || [];
      const credMap = new Map(credList.map((c) => [c.service, c]));
      const builtInIds = new Set(services.map((s) => s.id));
      const allEntries = [
        ...services,
        ...credList.filter((c) => !builtInIds.has(c.service)).map((c) => ({ id: c.service, name: c.service, endpoint: "Custom credential", custom: true })),
      ];

      wrap.appendChild(el("div", { class: "card-head" }, [
        el("h3", { class: "card-title", text: "Managed & Custom Credentials" }),
        statusPill(data.ready ? "Vault Key Ready" : "Vault Key Missing", data.ready ? "ok" : "crit"),
      ]));

      const svcSelect = el("select", { class: "apex-select" }, [
        el("option", { value: "__custom__", text: "Custom new credential…" }),
        ...services.map((s) => el("option", { value: s.id, text: s.name })),
      ]);
      const customId = el("input", { class: "apex-input", placeholder: "e.g. eufy-nas, openai, github", pattern: "[a-z0-9][a-z0-9._-]{0,63}" });
      const customIdWrap = el("label", { class: "field-label" }, [el("span", { text: "New Service Name (lowercase, a-z 0-9 . _ -)" }), customId]);
      const inlineKind = el("select", { class: "apex-select" }, [
        el("option", { value: "token", text: "token" }),
        el("option", { value: "login", text: "login" }),
      ]);
      const inlineDesc = el("input", { class: "apex-input", placeholder: "Optional description", maxlength: 160 });
      const inlineTok = el("input", { class: "apex-input", type: "password", placeholder: "Enter API token / secret" });
      const inlineUser = el("input", { class: "apex-input", placeholder: "Username" });
      const inlinePwd = el("input", { class: "apex-input", type: "password", placeholder: "Password" });
      const inlineTokWrap = el("label", { class: "field-label" }, [el("span", { text: "API Token / Secret" }), inlineTok]);
      const inlineLoginWrap = el("div", { class: "form-grid-2" }, [
        el("label", { class: "field-label" }, [el("span", { text: "Username" }), inlineUser]),
        el("label", { class: "field-label" }, [el("span", { text: "Password" }), inlinePwd]),
      ]);
      function syncInline() {
        const isCustom = svcSelect.value === "__custom__";
        customIdWrap.hidden = !isCustom;
        const canLogin = isCustom || svcSelect.value === "qbittorrent";
        if (!canLogin && inlineKind.value === "login") inlineKind.value = "token";
        inlineKind.disabled = !canLogin;
        const isLogin = inlineKind.value === "login";
        inlineTokWrap.hidden = isLogin;
        inlineLoginWrap.hidden = !isLogin;
      }
      svcSelect.addEventListener("change", syncInline);
      inlineKind.addEventListener("change", syncInline);
      syncInline();

      wrap.appendChild(el("form", {
        class: "apex-form",
        style: "margin-bottom:18px;padding-bottom:16px;border-bottom:1px solid var(--border-subtle)",
        onSubmit: async (e) => {
          e.preventDefault();
          const target = svcSelect.value === "__custom__" ? customId.value.trim().toLowerCase() : svcSelect.value;
          if (!target) { toast("Enter a service name.", true); return; }
          const body = { description: inlineDesc.value, kind: inlineKind.value };
          if (inlineKind.value === "token" && inlineTok.value) body.token = inlineTok.value;
          if (inlineKind.value === "login" && (inlineUser.value || inlinePwd.value)) {
            body.username = inlineUser.value;
            body.password = inlinePwd.value;
          }
          try {
            await api("/nexus-admin/vault/" + encodeURIComponent(target), { method: "PUT", body });
            toast("Saved encrypted credential for " + target);
            load();
          } catch (ex) { toast(ex.message, true); }
        },
      }, [
        el("div", { class: "form-grid-3" }, [
          el("label", { class: "field-label" }, [el("span", { text: "Target" }), svcSelect]),
          el("label", { class: "field-label" }, [el("span", { text: "Credential Kind" }), inlineKind]),
          el("label", { class: "field-label" }, [el("span", { text: "Description" }), inlineDesc]),
        ]),
        customIdWrap,
        inlineTokWrap,
        inlineLoginWrap,
        el("div", { style: "display:flex;justify-content:flex-end" }, [
          el("button", { type: "submit", class: "btn-primary btn-sm", text: "Save Encrypted Credential" }),
        ]),
      ]));

      wrap.appendChild(el("div", { class: "feed-list" }, allEntries.map((svc) => {
        const c = credMap.get(svc.id);
        return el("div", { class: "feed-item" }, [
          el("div", { class: "feed-item-main" }, [
            el("div", { class: "feed-item-title", text: svc.name }),
            el("div", { class: "feed-item-meta", text: `${svc.endpoint || "No endpoint"} · ${c ? `Configured (${c.kind})${c.description ? " · " + c.description : ""} · Modified ${fmtRelative(c.modified)}` : "Not configured"}` }),
          ]),
          el("div", { style: "display:flex;gap:8px;flex-wrap:wrap" }, [
            !svc.custom ? el("button", {
              type: "button",
              class: "btn-ghost btn-sm",
              text: "Test",
              onClick: async () => {
                try {
                  const res = await api("/nexus-admin/vault/" + encodeURIComponent(svc.id) + "/test", { method: "POST" });
                  toast(`${svc.name}: ${res.status} — ${(res.details || []).join(" ")}`, res.status === "offline");
                } catch (ex) { toast(ex.message, true); }
              },
            }) : null,
            el("button", {
              type: "button",
              class: "btn-secondary btn-sm",
              text: c ? "Rotate" : "Add",
              onClick: () => openEditModal(svc, c),
            }),
            c ? el("button", {
              type: "button",
              class: "btn-danger btn-sm",
              text: "Delete",
              onClick: async () => {
                try {
                  await api("/nexus-admin/vault/" + encodeURIComponent(svc.id), { method: "DELETE" });
                  toast("Credential deleted for " + svc.name);
                  load();
                } catch (ex) { toast(ex.message, true); }
              },
            }) : null,
          ]),
        ]);
      })));
    }

    function openEditModal(svc, existing) {
      const kind = el("select", { class: "apex-select" }, svc.id === "qbittorrent"
        ? [el("option", { value: "login", text: "login", selected: !existing || existing.kind === "login" }), el("option", { value: "token", text: "token", selected: existing && existing.kind === "token" })]
        : [el("option", { value: "token", text: "token", selected: true })]);
      const desc = el("input", { class: "apex-input", value: (existing && existing.description) || "", maxlength: 160 });
      const tok = el("input", { class: "apex-input", type: "password", placeholder: "Leave blank to keep existing secret (metadata only)" });
      const user = el("input", { class: "apex-input", placeholder: "Username" });
      const pwd = el("input", { class: "apex-input", type: "password", placeholder: "Password" });
      const tokWrap = el("label", { class: "field-label" }, [el("span", { text: "API Token" }), tok]);
      const loginWrap = el("div", { class: "form-grid-2" }, [
        el("label", { class: "field-label" }, [el("span", { text: "Username" }), user]),
        el("label", { class: "field-label" }, [el("span", { text: "Password" }), pwd]),
      ]);
      function syncFields() {
        const isLogin = kind.value === "login";
        tokWrap.hidden = isLogin;
        loginWrap.hidden = !isLogin;
      }
      kind.addEventListener("change", syncFields);
      syncFields();

      const form = el("form", {
        class: "apex-form",
        onSubmit: async (e) => {
          e.preventDefault();
          const body = { description: desc.value, kind: kind.value };
          if (kind.value === "token" && tok.value) body.token = tok.value;
          if (kind.value === "login" && (user.value || pwd.value)) { body.username = user.value; body.password = pwd.value; }
          try {
            await api("/nexus-admin/vault/" + encodeURIComponent(svc.id), { method: "PUT", body });
            document.getElementById("modal-dialog").close();
            toast("Saved credential for " + svc.name);
            load();
          } catch (ex) { toast(ex.message, true); }
        },
      }, [
        el("label", { class: "field-label" }, [el("span", { text: "Credential Kind" }), kind]),
        el("label", { class: "field-label" }, [el("span", { text: "Description" }), desc]),
        tokWrap,
        loginWrap,
        el("div", { class: "dialog-actions" }, [el("button", { type: "submit", class: "btn-primary", text: "Save Encrypted" })]),
      ]);
      openModal("Configure Credential · " + svc.name, form);
    }

    load();
  });

  // 4. Integrations (Home Automation, Entertainment & Music Diagnostics, Media Management, Infrastructure)
  registerView("integrations", (container) => {
    container.appendChild(el("div", { class: "hero-strip" }, [
      el("div", {}, [
        el("h2", { class: "hero-heading" }, ["System ", el("span", { class: "accent", text: "Integrations" })]),
        el("p", { class: "hero-sub", text: "Home Automation, Music & Media Diagnostics, Sonarr/Radarr/Prowlarr/qBittorrent" }),
      ]),
      el("div", { class: "segmented-bar", role: "tablist" }, [
        { id: "home", label: "Home Automation" },
        { id: "music", label: "Entertainment & Music" },
        { id: "media", label: "Media Management" },
        { id: "monitors", label: "Monitor Intervals" },
      ].map((t) =>
        el("button", {
          type: "button",
          class: "seg-btn",
          role: "tab",
          "aria-selected": state.integrationTab === t.id ? "true" : "false",
          text: t.label,
          onClick: () => { state.integrationTab = t.id; N.navigate("integrations"); },
        })
      )),
    ]));

    const content = el("div", { style: "display:grid;gap:16px" });
    container.appendChild(content);

    if (state.integrationTab === "home") {
      const home = state.aegis && state.aegis.home;
      if (!home || home.status === "disabled" || home.status === "unavailable") {
        content.appendChild(el("div", { class: "glass-card empty-state", text: home && home.status === "disabled" ? "Home Assistant integration is disabled." : "Home Assistant is currently unavailable." }));
        return;
      }
      const allEntities = home.entity_states || [];
      const lights = allEntities.filter((e) => e.domain === "light" || String(e.id || "").startsWith("light."));
      const areaCount = home.area_count ?? (Array.isArray(home.areas) ? home.areas.length : 0);
      content.appendChild(el("section", { class: "glass-card" }, [
        el("div", { class: "card-head" }, [
          el("h3", { class: "card-title", text: `Home Assistant (${home.entities || allEntities.length} entities · ${areaCount} areas)` }),
          statusPill(home.status || "connected", severityKind(home.status === "connected" ? "operational" : home.status)),
        ]),
        lights.length
          ? el("div", { class: "feed-list" }, lights.slice(0, 24).map((lt) =>
              el("div", { class: "feed-item" }, [
                el("div", { class: "feed-item-main" }, [
                  el("div", { class: "feed-item-title", text: lt.name || lt.id }),
                  el("div", { class: "feed-item-meta", text: `${lt.id}${lt.room ? " · " + lt.room : ""} · State: ${lt.state}` }),
                ]),
                state.session.unlocked && lt.power_control !== false
                  ? el("div", { style: "display:flex;gap:6px" }, [
                      el("button", {
                        type: "button",
                        class: "btn-ghost btn-sm",
                        text: "On",
                        onClick: async () => {
                          try { await api("/nexus-admin/home/light", { method: "POST", body: { entities: [lt.id], change: { action: "on" } } }); toast("Turned on " + (lt.name || lt.id)); N.pollStatus(false); } catch (ex) { toast(ex.message, true); }
                        },
                      }),
                      el("button", {
                        type: "button",
                        class: "btn-ghost btn-sm",
                        text: "Off",
                        onClick: async () => {
                          try { await api("/nexus-admin/home/light", { method: "POST", body: { entities: [lt.id], change: { action: "off" } } }); toast("Turned off " + (lt.name || lt.id)); N.pollStatus(false); } catch (ex) { toast(ex.message, true); }
                        },
                      }),
                    ])
                  : statusPill(lt.state || "—", lt.state === "on" ? "ok" : "info"),
              ])
            ))
          : el("div", { class: "empty-state", text: "No light entities reported in Home Assistant inventory." }),
      ]));
    } else if (state.integrationTab === "music") {
      const music = (state.status && state.status.music) || {};
      const infra = (state.status && state.status.infrastructure) || [];
      const ma = infra.find((s) => s.id === "music-assistant");
      const plex = infra.find((s) => s.id === "plex");
      content.appendChild(el("div", { class: "view-grid-2" }, [
        el("section", { class: "glass-card" }, [
          el("div", { class: "card-head" }, [el("h3", { class: "card-title", text: "Music Stream & Ticket Diagnostics" })]),
          el("div", { class: "feed-list" }, [
            el("div", { class: "feed-item" }, [el("span", { text: "Allocated Tickets" }), el("span", { class: "mono", text: `${music.allocated_tickets ?? 0} / ${music.ticket_capacity ?? "—"}` })]),
            el("div", { class: "feed-item" }, [el("span", { text: "Ticket Utilization" }), el("span", { class: "mono", text: typeof music.ticket_utilization === "number" ? Math.round(music.ticket_utilization * 100) + "%" : "—" })]),
            el("div", { class: "feed-item" }, [el("span", { text: "Active Streams" }), el("span", { class: "mono", text: `${music.active_streams ?? 0} / ${music.stream_capacity ?? "—"}` })]),
            el("div", { class: "feed-item" }, [el("span", { text: "Expired / Revoked / Failed" }), el("span", { class: "mono", text: `${music.expired_tickets ?? 0} / ${music.revoked_tickets ?? 0} / ${music.failed_streams ?? 0}` })]),
          ]),
        ]),
        el("section", { class: "glass-card" }, [
          el("div", { class: "card-head" }, [el("h3", { class: "card-title", text: "Entertainment Services" })]),
          el("div", { class: "feed-list" }, [
            el("div", { class: "feed-item" }, [
              el("div", { class: "feed-item-main" }, [el("div", { class: "feed-item-title", text: "Music Assistant" }), el("div", { class: "feed-item-meta", text: ma ? (ma.details || []).join(" · ") : "Not polled" })]),
              statusPill(ma ? ma.status : "unknown", severityKind(ma && ma.status)),
            ]),
            el("div", { class: "feed-item" }, [
              el("div", { class: "feed-item-main" }, [el("div", { class: "feed-item-title", text: "Plex Media Server" }), el("div", { class: "feed-item-meta", text: plex ? (plex.details || []).join(" · ") : "Not polled" })]),
              statusPill(plex ? plex.status : "unknown", severityKind(plex && plex.status)),
            ]),
          ]),
        ]),
      ]));
    } else if (state.integrationTab === "media") {
      if (!state.session.unlocked) {
        content.appendChild(requireAdminBanner("Media Management Requires Admin Unlock"));
        return;
      }
      const svcBar = el("div", { class: "glass-card" });
      content.appendChild(svcBar);
      const q = el("input", { class: "apex-input", type: "search", placeholder: "Filter library…" });
      const activeApp = { key: "sonarr" };
      const results = el("div", { style: "margin-top:12px" });

      async function loadMedia() {
        results.textContent = "Loading " + activeApp.key + "…";
        try {
          if (activeApp.key === "prowlarr") {
            const res = await api("/nexus-admin/media/prowlarr/indexers");
            results.textContent = "";
            results.appendChild(el("div", { class: "feed-list" }, (res.indexers || []).map((idx) =>
              el("div", { class: "feed-item" }, [
                el("span", { text: idx.name }),
                statusPill(idx.enabled ? "Enabled" : "Disabled", idx.enabled ? "ok" : "warn"),
              ])
            )));
          } else if (activeApp.key === "qbittorrent") {
            const res = await api("/nexus-admin/media/qbittorrent/transfers");
            results.textContent = "";
            results.appendChild((res.items || []).length
              ? el("div", { class: "feed-list" }, res.items.map((t) =>
                  el("div", { class: "feed-item" }, [
                    el("div", { class: "feed-item-main" }, [el("div", { class: "feed-item-title", text: t.name }), el("div", { class: "feed-item-meta", text: `${t.state} · ${Math.round((t.progress || 0) * 100)}%` })]),
                    el("span", { class: "mono", text: `${fmtBytes(t.down || 0)}/s` }),
                  ])
                ))
              : el("div", { class: "empty-state", text: "No active transfers." }));
          } else {
            const res = await api(`/nexus-admin/media/${activeApp.key}/library?q=${encodeURIComponent(q.value)}`);
            results.textContent = "";
            const counts = res.counts || {};
            results.appendChild(el("p", { class: "mono-muted", style: "margin-bottom:10px", text: `Library: ${counts.library ?? 0} · Monitored: ${counts.monitored ?? 0} · Missing: ${counts.missing ?? 0}` }));
            results.appendChild((res.items || []).length
              ? el("div", { class: "feed-list" }, res.items.map((item) =>
                  el("div", { class: "feed-item" }, [
                    el("div", { class: "feed-item-main" }, [
                      el("div", { class: "feed-item-title", text: `${item.title} (${item.year || "—"})` }),
                      el("div", { class: "feed-item-meta", text: item.monitored ? "Monitored" : "Unmonitored" }),
                    ]),
                    el("button", {
                      type: "button",
                      class: "btn-ghost btn-sm",
                      text: item.monitored ? "Unmonitor" : "Monitor",
                      onClick: async () => {
                        try {
                          await api(`/nexus-admin/media/${activeApp.key}/library/${item.id}/monitor`, { method: "PUT", body: { monitored: !item.monitored } });
                          toast("Updated monitoring for " + item.title);
                          loadMedia();
                        } catch (ex) { toast(ex.message, true); }
                      },
                    }),
                  ])
                ))
              : el("div", { class: "empty-state", text: "No matching library items." }));
          }
        } catch (ex) {
          results.textContent = "";
          results.appendChild(el("div", { class: "empty-state", text: ex.message }));
        }
      }

      svcBar.appendChild(el("div", { style: "display:flex;gap:8px;flex-wrap:wrap;align-items:center" }, [
        ...["sonarr", "radarr", "prowlarr", "qbittorrent"].map((k) =>
          el("button", { type: "button", class: "btn-ghost btn-sm", text: k.toUpperCase(), onClick: () => { activeApp.key = k; loadMedia(); } })
        ),
        el("div", { style: "flex:1;min-width:180px" }, q),
        el("button", { type: "button", class: "btn-secondary btn-sm", text: "Search", onClick: loadMedia }),
      ]));
      svcBar.appendChild(results);
      loadMedia();
    } else {
      if (!state.session.unlocked) {
        content.appendChild(requireAdminBanner("Monitor Configuration Requires Admin Unlock"));
        return;
      }
      const card = el("section", { class: "glass-card", text: "Loading monitor configuration…" });
      content.appendChild(card);
      api("/nexus-admin/infrastructure").then((res) => {
        card.textContent = "";
        card.appendChild(el("div", { class: "feed-list" }, (res.services || []).map((svc) => {
          const en = el("input", { type: "checkbox", checked: svc.enabled });
          const iv = el("input", { class: "apex-input", type: "number", min: 60, max: 3600, value: svc.interval, style: "width:96px" });
          return el("div", { class: "feed-item" }, [
            el("div", { class: "feed-item-main" }, [el("div", { class: "feed-item-title", text: svc.name }), el("div", { class: "feed-item-meta", text: svc.endpoint || "No endpoint" })]),
            el("div", { style: "display:flex;gap:8px;align-items:center" }, [
              el("label", { class: "check-row" }, [en, "Enabled"]),
              iv,
              el("button", {
                type: "button",
                class: "btn-secondary btn-sm",
                text: "Save",
                onClick: async () => {
                  try {
                    await api("/nexus-admin/infrastructure/" + encodeURIComponent(svc.id), { method: "PUT", body: { enabled: en.checked, interval: Number(iv.value) } });
                    toast("Saved monitor settings for " + svc.name);
                  } catch (ex) { toast(ex.message, true); }
                },
              }),
            ]),
          ]);
        })));
      }).catch((ex) => { card.textContent = ex.message; });
    }
  });

  // 5. Recovery Center
  registerView("recovery", (container) => {
    container.appendChild(el("div", { class: "hero-strip" }, [
      el("div", {}, [
        el("h2", { class: "hero-heading" }, ["Recovery ", el("span", { class: "accent", text: "Center" })]),
        el("p", { class: "hero-sub", text: "Watchdog states, open incidents, diagnostic probes, and maintenance controls" }),
      ]),
    ]));
    if (!state.session.unlocked) {
      container.appendChild(requireAdminBanner("Recovery Center is Locked"));
      return;
    }

    const wrap = el("div", { style: "display:grid;gap:16px" }, el("div", { class: "glass-card", text: "Loading recovery telemetry…" }));
    container.appendChild(wrap);

    async function load() {
      try {
        const data = await api("/nexus-admin/recovery");
        state.recovery = data;
        wrap.textContent = "";
        const maintMap = data.maintenance || {};

        for (const host of data.hosts || []) {
          const services = host.services || [];
          const incidents = host.incidents || [];
          wrap.appendChild(el("section", { class: "glass-card" }, [
            el("div", { class: "card-head" }, [
              el("div", {}, [
                el("h3", { class: "card-title", text: `Host: ${host.host.toUpperCase()} (${host.source})` }),
                el("span", { class: "card-subtitle", text: `Last check: ${host.last_check ? fmtRelative(host.last_check) : "Never"} · Failure threshold: ${host.threshold ?? data.threshold ?? 3}` }),
              ]),
              statusPill(host.stale ? "Stale" : "Current", host.stale ? "warn" : "ok"),
            ]),
            services.length
              ? el("div", { class: "feed-list", style: "margin-bottom:14px" }, services.map((s) => {
                  const svcState = s.state || s.status || "unknown";
                  const inMaint = Boolean(maintMap[s.service] || s.maintenance);
                  return el("div", { class: "feed-item" }, [
                    el("div", { class: "feed-item-main" }, [
                      el("div", { class: "feed-item-title", text: s.service }),
                      el("div", { class: "feed-item-meta", text: `Failures: ${s.failures ?? 0} · Checked ${fmtRelative(s.checked)}${inMaint ? " · Maintenance" : ""}` }),
                    ]),
                    el("div", { style: "display:flex;gap:8px;align-items:center" }, [
                      statusPill(svcState, severityKind(svcState)),
                      host.host === "core" ? el("button", {
                        type: "button",
                        class: inMaint ? "btn-secondary btn-sm" : "btn-ghost btn-sm",
                        text: inMaint ? "End Maint" : "Maint",
                        onClick: async () => {
                          try {
                            await api("/nexus-admin/recovery/maintenance/" + encodeURIComponent(s.service), { method: "PUT", body: { enabled: !inMaint } });
                            toast("Updated maintenance mode for " + s.service);
                            load();
                          } catch (ex) { toast(ex.message, true); }
                        },
                      }) : null,
                    ]),
                  ]);
                }))
              : el("div", { class: "empty-state", style: "margin-bottom:12px", text: "No watchdog services reported for " + host.host }),
            incidents.length
              ? el("div", { class: "feed-list" }, incidents.slice(0, 10).map((inc) =>
                  el("div", { class: "feed-item" }, [
                    el("div", { class: "feed-item-main" }, [
                      el("div", { class: "feed-item-title", text: `${inc.service} (${inc.closed ? "Closed" : "Open"})` }),
                      el("div", { class: "feed-item-meta", text: `Updated ${fmtRelative(inc.updated)}` }),
                    ]),
                    el("button", {
                      type: "button",
                      class: "btn-ghost btn-sm",
                      text: "Evidence",
                      onClick: () => openModal("Incident Evidence · " + inc.service, el("pre", { class: "mono", style: "white-space:pre-wrap;max-height:55vh;overflow:auto", text: JSON.stringify(inc.evidence, null, 2) })),
                    }),
                  ])
                ))
              : el("div", { class: "empty-state", text: "No incidents recorded for " + host.host }),
          ]));
        }

        const thrInput = el("input", { class: "apex-input", type: "number", min: 2, max: 10, value: data.threshold ?? 3 });
        const stg = data.storage_thresholds || { warning: 80, critical: 90, emergency: 95 };
        const wInput = el("input", { class: "apex-input", type: "number", min: 1, max: 97, value: stg.warning });
        const cInput = el("input", { class: "apex-input", type: "number", min: 2, max: 98, value: stg.critical });
        const eInput = el("input", { class: "apex-input", type: "number", min: 3, max: 99, value: stg.emergency });
        wrap.appendChild(el("section", { class: "glass-card" }, [
          el("div", { class: "card-head" }, [el("h3", { class: "card-title", text: "Watchdog & Storage Thresholds" })]),
          el("div", { class: "form-grid-2" }, [
            el("form", {
              class: "apex-form",
              onSubmit: async (e) => {
                e.preventDefault();
                try {
                  await api("/nexus-admin/recovery/settings", { method: "PUT", body: { failure_threshold: Number(thrInput.value) } });
                  toast("Failure threshold saved.");
                  load();
                } catch (ex) { toast(ex.message, true); }
              },
            }, [
              el("label", { class: "field-label" }, [el("span", { text: "Failure Threshold (2–10)" }), thrInput]),
              el("button", { type: "submit", class: "btn-secondary btn-sm", text: "Save Threshold" }),
            ]),
            el("form", {
              class: "apex-form",
              onSubmit: async (e) => {
                e.preventDefault();
                try {
                  await api("/nexus-admin/recovery/storage-thresholds", { method: "PUT", body: { warning: Number(wInput.value), critical: Number(cInput.value), emergency: Number(eInput.value) } });
                  toast("Storage thresholds saved.");
                  load();
                } catch (ex) { toast(ex.message, true); }
              },
            }, [
              el("div", { class: "form-grid-3" }, [
                el("label", { class: "field-label" }, [el("span", { text: "Warn %" }), wInput]),
                el("label", { class: "field-label" }, [el("span", { text: "Crit %" }), cInput]),
                el("label", { class: "field-label" }, [el("span", { text: "Emerg %" }), eInput]),
              ]),
              el("button", { type: "submit", class: "btn-secondary btn-sm", text: "Save Storage Thresholds" }),
            ]),
          ]),
        ]));

        if (data.procedures && data.procedures.length) {
          wrap.appendChild(el("section", { class: "glass-card" }, [
            el("div", { class: "card-head" }, [el("h3", { class: "card-title", text: "Diagnostic Procedures" })]),
            el("div", { class: "feed-list" }, data.procedures.map((p) =>
              el("div", { class: "feed-item" }, [
                el("div", { class: "feed-item-main" }, [el("div", { class: "feed-item-title", text: p.name || p.id }), el("div", { class: "feed-item-meta", text: p.description || "" })]),
                el("button", {
                  type: "button",
                  class: "btn-secondary btn-sm",
                  text: "Diagnose",
                  onClick: async () => {
                    try {
                      const res = await api("/nexus-admin/recovery/diagnose/" + encodeURIComponent(p.id), { method: "POST" });
                      openModal("Diagnostic Result · " + p.id, el("pre", { class: "mono", style: "white-space:pre-wrap", text: JSON.stringify(res, null, 2) }));
                    } catch (ex) { toast(ex.message, true); }
                  },
                }),
              ])
            )),
          ]));
        }
      } catch (ex) {
        wrap.textContent = "";
        wrap.appendChild(el("div", { class: "glass-card empty-state", text: ex.message }));
      }
    }
    load();
  });

  // 6. Backup & Restore + Storage Monitoring & Release Retention
  registerView("backup", (container) => {
    container.appendChild(el("div", { class: "hero-strip" }, [
      el("div", {}, [
        el("h2", { class: "hero-heading" }, ["Backup, Storage & ", el("span", { class: "accent", text: "Releases" })]),
        el("p", { class: "hero-sub", text: "Encrypted NAS archives, filesystem growth monitoring, and Core release retention" }),
      ]),
    ]));

    const rel = state.status && state.status.releases;
    const relCard = el("section", { class: "glass-card" }, [
      el("div", { class: "card-head" }, [
        el("h3", { class: "card-title", text: "ASTRA-CORE Release Retention (/opt/astra)" }),
        statusPill(rel && rel.active ? "Active: " + rel.active : "Not local", rel && rel.active ? "ok" : "info"),
      ]),
      rel && rel.retained && rel.retained.length
        ? el("div", { class: "feed-list" }, rel.retained.map((r) =>
            el("div", { class: "feed-item" }, [
              el("span", { class: "mono", text: r }),
              r === rel.active ? statusPill("Active Release", "ok") : statusPill("Retained", "info"),
            ])
          ))
        : el("div", { class: "empty-state", text: "Release directory /opt/astra/releases is only reported when running on ASTRA-CORE." }),
    ]);
    container.appendChild(relCard);

    if (!state.session.unlocked) {
      container.appendChild(requireAdminBanner("Encrypted Backup Controls Locked"));
      return;
    }

    const backupCard = el("section", { class: "glass-card", text: "Loading NAS backup status…" });
    container.appendChild(backupCard);

    async function loadBackup() {
      try {
        const [b, rec] = await Promise.all([
          api("/nexus-admin/backup"),
          api("/nexus-admin/recovery").catch(() => null),
        ]);
        backupCard.textContent = "";
        const sum = b.summary || {};
        const included = Array.isArray(sum.included_services) ? sum.included_services : [];
        const failed = Array.isArray(sum.failed_components) ? sum.failed_components : [];
        const nextRun = (b.timer && b.timer.NextElapseUSecRealtime) || "03:00 daily";
        backupCard.appendChild(el("div", { class: "card-head" }, [
          el("div", {}, [
            el("h3", { class: "card-title", text: "Encrypted NAS Backups (Expanded Infrastructure)" }),
            el("span", { class: "card-subtitle", text: `Dest: ${b.destination || "FILES"} · Next: ${nextRun} · Retention: ${sum.retention_days || 30}d` }),
          ]),
          el("div", { style: "display:flex;gap:8px;align-items:center" }, [
            statusPill(sum.recovery_ready ? "Recovery Ready" : (b.available ? "Ready" : "Check"), sum.recovery_ready ? "ok" : "warn"),
            el("button", {
              type: "button",
              class: "btn-primary btn-sm",
              text: "Back Up Now",
              onClick: async () => {
                try {
                  await api("/nexus-admin/backup/start", { method: "POST" });
                  toast("Encrypted backup started.");
                  loadBackup();
                } catch (ex) { toast(ex.message, true); }
              },
            }),
          ]),
        ]));

        if (sum.archive_name) {
          backupCard.appendChild(el("div", { class: "feed-list", style: "margin-bottom:14px" }, [
            el("div", { class: "feed-item" }, [el("span", { text: "Last Successful Backup" }), el("span", { class: "mono", text: `${sum.archive_name} (${sum.completed_at ? fmtRelative(sum.completed_at) : "—"})` })]),
            el("div", { class: "feed-item" }, [el("span", { text: "Duration / Archive Size / Available NAS Space" }), el("span", { class: "mono", text: `${sum.duration_sec ?? "—"}s · ${sum.archive_size_bytes ? fmtBytes(sum.archive_size_bytes) : "—"} · ${b.nas_free_bytes ? fmtBytes(b.nas_free_bytes) + " free" : "—"}` })]),
            el("div", { class: "feed-item" }, [el("span", { text: "Encryption / Verification" }), el("span", { class: "mono", text: `${sum.encrypted ? "age encrypted" : "unencrypted"} · ${sum.verified ? "SHA-256 + SQLite verified" : "Pending"}` })]),
            el("div", { class: "feed-item" }, [el("span", { text: `Included Services (${included.length})` }), el("span", { class: "mono-muted", text: included.join(", ") || "—" })]),
            failed.length ? el("div", { class: "feed-item" }, [el("span", { text: "Missing / Failed Components" }), statusPill(failed.join(", "), "crit")]) : null,
          ]));
        }

        const archives = b.archives || b.items || [];
        backupCard.appendChild(archives.length
          ? el("div", { class: "feed-list" }, archives.map((a) => {
              const name = typeof a === "string" ? a : a.name;
              return el("div", { class: "feed-item" }, [
                el("div", { class: "feed-item-main" }, [
                  el("div", { class: "feed-item-title mono", text: name }),
                  el("div", { class: "feed-item-meta", text: typeof a === "object" && a.size ? fmtBytes(a.size) : "Encrypted age archive" }),
                ]),
                el("button", {
                  type: "button",
                  class: "btn-secondary btn-sm",
                  text: "Verify",
                  onClick: async () => {
                    try {
                      await api("/nexus-admin/backup/verify/" + encodeURIComponent(name), { method: "POST" });
                      toast("Archive verified: " + name);
                      loadBackup();
                    } catch (ex) { toast(ex.message, true); }
                  },
                }),
              ]);
            }))
          : el("div", { class: "empty-state", text: "No encrypted archives reported by backup adapter." }));

        if (rec && rec.hosts) {
          for (const h of rec.hosts) {
            if (!h.storage) continue;
            const stg = h.storage;
            backupCard.appendChild(el("div", { style: "margin-top:16px;padding-top:12px;border-top:1px solid var(--border-subtle)" }, [
              meterRow(`${h.host.toUpperCase()} Storage (${stg.severity || "ok"})`, `${fmtBytes(stg.used)} / ${fmtBytes(stg.total)} (${stg.percent}%)`, stg.percent, stg.percent > 85 ? "crit" : stg.percent > 75 ? "warn" : ""),
              el("p", { class: "mono-muted", text: `Growth rate: ${typeof stg.growth_per_day === "number" ? fmtBytes(stg.growth_per_day) + "/day" : "Insufficient history (<6h)"}` }),
            ]));
          }
        }
      } catch (ex) {
        backupCard.textContent = "";
        backupCard.appendChild(el("div", { class: "empty-state", text: ex.message }));
      }
    }
    loadBackup();
  });

  // 7. Remote Terminal
  registerView("terminal", (container) => {
    container.appendChild(el("div", { class: "hero-strip" }, [
      el("div", {}, [
        el("h2", { class: "hero-heading" }, ["Remote ", el("span", { class: "accent", text: "Terminal" })]),
        el("p", { class: "hero-sub", text: "Authenticated shell session via 127.0.0.1:8767 · Use Ctrl+` anywhere for Quick Terminal drawer" }),
      ]),
    ]));
    const slot = el("div", { class: "full-terminal-slot" });
    container.appendChild(slot);
    mountTerminalIframe(slot);
  });

  // 8. Activity & Audit
  registerView("activity", (container) => {
    container.appendChild(el("div", { class: "hero-strip" }, [
      el("div", {}, [
        el("h2", { class: "hero-heading" }, ["Activity & ", el("span", { class: "accent", text: "Audit" })]),
        el("p", { class: "hero-sub", text: "Live Core state transitions and persistent administration audit log" }),
      ]),
    ]));

    const events = (state.status && state.status.events) || [];
    container.appendChild(el("section", { class: "glass-card" }, [
      el("div", { class: "card-head" }, [el("h3", { class: "card-title", text: "Live System Events" })]),
      events.length
        ? el("div", { class: "feed-list" }, events.map((ev) =>
            el("div", { class: "feed-item" }, [
              el("div", { class: "feed-item-main" }, [el("div", { class: "feed-item-title", text: ev.message }), el("div", { class: "feed-item-meta", text: `${ev.source} · ${fmtRelative(ev.time)}` })]),
              statusPill(ev.severity, severityKind(ev.severity)),
            ])
          ))
        : el("div", { class: "empty-state", text: "No system events recorded yet." }),
    ]));

    const auditCard = el("section", { class: "glass-card" });
    container.appendChild(auditCard);
    if (!state.session.unlocked) {
      auditCard.appendChild(requireAdminBanner("Admin Audit Log Locked"));
    } else {
      auditCard.textContent = "Loading audit log…";
      api("/nexus-admin/audit?limit=80").then((res) => {
        auditCard.textContent = "";
        auditCard.appendChild(el("div", { class: "card-head" }, [el("h3", { class: "card-title", text: "Persistent Administration Audit" })]));
        const items = res.items || [];
        auditCard.appendChild(items.length
          ? el("div", { class: "data-table-wrap" }, el("table", { class: "data-table" }, [
              el("thead", {}, el("tr", {}, [el("th", { text: "Action" }), el("th", { text: "Target" }), el("th", { text: "Timestamp" })])),
              el("tbody", {}, items.map((r) => el("tr", {}, [el("td", { class: "mono", text: r.action }), el("td", { class: "mono-muted", text: r.target }), el("td", { class: "mono-muted", text: fmtRelative(r.modified) })]))),
            ]))
          : el("div", { class: "empty-state", text: "No audit records yet." }));
      }).catch((ex) => { auditCard.textContent = ex.message; });
    }
  });

  // 9. Settings
  registerView("settings", (container) => {
    container.appendChild(el("div", { class: "hero-strip" }, [
      el("div", {}, [
        el("h2", { class: "hero-heading" }, ["Console ", el("span", { class: "accent", text: "Settings" })]),
        el("p", { class: "hero-sub", text: "NEXUS 3.0 interface preferences, accessibility, and Adult Browser policy" }),
      ]),
    ]));

    const motionCheck = el("input", {
      type: "checkbox",
      checked: state.prefs.reducedMotion,
      onChange: (e) => {
        state.prefs.reducedMotion = e.target.checked;
        localStorage.setItem("nexus_motion", e.target.checked ? "off" : "on");
        applyPrefs();
        toast("Motion preference updated.");
      },
    });
    const compactCheck = el("input", {
      type: "checkbox",
      checked: state.prefs.compactSidebar,
      onChange: (e) => {
        state.prefs.compactSidebar = e.target.checked;
        localStorage.setItem("nexus_compact", e.target.checked ? "1" : "0");
        applyPrefs();
      },
    });
    const pollSelect = el("select", {
      class: "apex-select",
      onChange: (e) => {
        state.prefs.pollMs = Number(e.target.value);
        localStorage.setItem("nexus_poll_ms", String(state.prefs.pollMs));
        toast("Polling interval saved (applies on reload).");
      },
    }, [
      { v: 3000, l: "3 seconds" },
      { v: 5000, l: "5 seconds (Default)" },
      { v: 10000, l: "10 seconds" },
      { v: 30000, l: "30 seconds" },
    ].map((o) => el("option", { value: o.v, text: o.l, selected: state.prefs.pollMs === o.v })));

    container.appendChild(el("section", { class: "glass-card" }, [
      el("div", { class: "card-head" }, [el("h3", { class: "card-title", text: "Interface & Accessibility" })]),
      el("div", { class: "apex-form" }, [
        el("label", { class: "check-row" }, [motionCheck, "Reduce animations & orbital motion"]),
        el("label", { class: "check-row" }, [compactCheck, "Compact collapsed sidebar"]),
        el("label", { class: "field-label", style: "max-width:260px" }, [el("span", { text: "Telemetry Refresh Interval" }), pollSelect]),
      ]),
    ]));

    const abCard = el("section", { class: "glass-card" });
    container.appendChild(abCard);
    if (!state.session.unlocked) {
      abCard.appendChild(requireAdminBanner("Adult Browser Policy Locked"));
    } else {
      abCard.textContent = "Loading Adult Browser configuration…";
      api("/nexus-admin/adult-browser").then((res) => {
        abCard.textContent = "";
        abCard.appendChild(el("div", { class: "card-head" }, [
          el("h3", { class: "card-title", text: "Adult Browser Policy & Catalog" }),
          el("span", { class: "mono-muted", text: `Catalog rev ${res.revision}` }),
        ]));
        const devices = res.devices || [];
        abCard.appendChild(devices.length
          ? el("div", { class: "feed-list", style: "margin-bottom:16px" }, devices.map((d) =>
              el("div", { class: "feed-item" }, [
                el("span", { text: d.name }),
                el("button", {
                  type: "button",
                  class: d.enabled ? "btn-secondary btn-sm" : "btn-ghost btn-sm",
                  text: d.enabled ? "Enabled" : "Disabled",
                  onClick: async () => {
                    try {
                      await api("/nexus-admin/adult-browser/devices/" + encodeURIComponent(d.id), { method: "PUT", body: { enabled: !d.enabled } });
                      toast("Updated Adult Browser permission for " + d.name);
                      N.navigate("settings");
                    } catch (ex) { toast(ex.message, true); }
                  },
                }),
              ])
            ))
          : el("div", { class: "empty-state", style: "margin-bottom:16px", text: "No registered terminals." }));

        const sites = (res.sites || []).map((s) => ({ ...s }));
        const siteList = el("div", { class: "feed-list" });
        function renderSites() {
          siteList.textContent = "";
          sites.forEach((s, idx) => {
            const nameIn = el("input", { class: "apex-input", value: s.name || "", placeholder: "Site Name" });
            const urlIn = el("input", { class: "apex-input", value: s.url || "", placeholder: "https://..." });
            const enIn = el("input", { type: "checkbox", checked: s.enabled !== false });
            nameIn.addEventListener("input", () => { s.name = nameIn.value; });
            urlIn.addEventListener("input", () => { s.url = urlIn.value; });
            enIn.addEventListener("change", () => { s.enabled = enIn.checked; });
            siteList.appendChild(el("div", { class: "feed-item" }, [
              el("div", { class: "form-grid-2", style: "flex:1" }, [nameIn, urlIn]),
              el("label", { class: "check-row" }, [enIn, "On"]),
              el("button", { type: "button", class: "btn-danger btn-sm", text: "Remove", onClick: () => { sites.splice(idx, 1); renderSites(); } }),
            ]));
          });
        }
        renderSites();
        abCard.appendChild(siteList);
        abCard.appendChild(el("div", { style: "display:flex;gap:8px;margin-top:12px" }, [
          el("button", { type: "button", class: "btn-ghost btn-sm", text: "+ Add Site", onClick: () => { sites.push({ name: "", url: "https://", enabled: true }); renderSites(); } }),
          el("button", {
            type: "button",
            class: "btn-primary btn-sm",
            text: "Save Site Catalog",
            onClick: async () => {
              try {
                await api("/nexus-admin/adult-browser", { method: "PUT", body: { revision: res.revision, sites } });
                toast("Adult Browser catalog saved.");
                N.navigate("settings");
              } catch (ex) { toast(ex.message, true); }
            },
          }),
        ]));
      }).catch((ex) => { abCard.textContent = ex.message; });
    }
  });

  // 10. Incident Center
  registerView("incidents", (container) => {
    const viewState = {
      filter: "open", // open | critical | action_required | active | recovering | unknown_or_stale | resolved
      focusId: null,
    };

    function isSentinelIncident(inc) {
      const hay = [inc.component_id, inc.affected_component, inc.affected_functionality, inc.observed_failure].join(" ").toLowerCase();
      return /sentinel|camera|tapo|home-assistant|bed_noise|rtsp/.test(hay);
    }

    function stateMeta(st) {
      if (st === "action_required") return { label: "Action Required", prefix: "[ACT]", kind: "crit" };
      if (st === "recovering") return { label: "Recovering", prefix: "[REC]", kind: "info" };
      if (st === "unknown_or_stale") return { label: "Unknown / Stale", prefix: "[STALE]", kind: "warn" };
      if (st === "resolved") return { label: "Resolved", prefix: "[OK]", kind: "ok" };
      return { label: "Active", prefix: "[OPEN]", kind: "warn" };
    }

    function sevMeta(sev) {
      const s = String(sev || "warning").toLowerCase();
      if (s === "critical") return { label: "CRITICAL", prefix: "!!", kind: "crit" };
      if (s === "info") return { label: "INFO", prefix: "i", kind: "info" };
      return { label: "WARNING", prefix: "!", kind: "warn" };
    }

    function causeKind(causeText) {
      const low = String(causeText || "").toLowerCase();
      if (!low || /unknown|unverified|stale|suspect|could not|exceeded its freshness/.test(low)) {
        return "Suspected / Unknown Cause";
      }
      return "Confirmed Cause";
    }

    function recoverySummary(inc) {
      const attempts = Array.isArray(inc.recovery_attempts) ? inc.recovery_attempts : [];
      if (!attempts.length) {
        return {
          attempted: inc.recovery_eligible
            ? "Eligible for local watchdog recovery; awaiting next cycle."
            : "No automatic recovery attempted (observation-only or requires administrator action).",
          outcome: inc.state === "resolved" ? "Resolved" : inc.state === "recovering" ? "In progress" : "Not attempted",
        };
      }
      const last = attempts[attempts.length - 1];
      const out = String(last.outcome || "recorded");
      const owner = last.owner || "Recovery handler";
      const count = last.attempts !== undefined && last.attempts !== null ? ` (${last.attempts} attempt${last.attempts === 1 ? "" : "s"})` : "";
      const succeeded = out === "recovered" || inc.state === "resolved" ? "Succeeded" : out === "restarted" || out === "in_progress" ? "Recovering" : `Did not recover (${out})`;
      return {
        attempted: `${owner}: ${out}${count}`,
        outcome: succeeded,
      };
    }

    function actionNeededText(inc) {
      if (inc.state === "resolved") return { needed: "No (Resolved)", kind: "ok" };
      if (inc.state === "recovering") return { needed: "Monitor (Recovering)", kind: "info" };
      if (inc.state === "action_required") return { needed: "Yes — Action Required", kind: "crit" };
      if (inc.state === "unknown_or_stale") return { needed: "Yes — Verify Telemetry", kind: "warn" };
      return { needed: inc.recovery_eligible ? "Monitor" : "Yes — Review", kind: "warn" };
    }

    function sortIncidents(list) {
      const sevOrder = { critical: 0, warning: 1, info: 2 };
      const stOrder = { action_required: 0, active: 1, recovering: 2, unknown_or_stale: 3, resolved: 4 };
      return list.slice().sort((a, b) => {
        const sa = isSentinelIncident(a) ? 0 : 1;
        const sb = isSentinelIncident(b) ? 0 : 1;
        if (sa !== sb) return sa - sb;
        const sevd = (sevOrder[a.severity] ?? 9) - (sevOrder[b.severity] ?? 9);
        if (sevd !== 0) return sevd;
        const std = (stOrder[a.state] ?? 9) - (stOrder[b.state] ?? 9);
        if (std !== 0) return std;
        return String(a.affected_component || "").localeCompare(String(b.affected_component || ""));
      });
    }

    const body = el("div", { style: "display:grid;gap:16px" });

    async function copyDiagnosticText(text, label) {
      try {
        if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
          await navigator.clipboard.writeText(text);
        } else {
          const ta = document.createElement("textarea");
          ta.value = text;
          ta.setAttribute("readonly", "");
          ta.style.position = "fixed";
          ta.style.left = "-9999px";
          document.body.appendChild(ta);
          ta.select();
          const ok = document.execCommand("copy");
          document.body.removeChild(ta);
          if (!ok) throw new Error("Clipboard copy rejected.");
        }
        toast((label || "Diagnostic report") + " copied to clipboard.");
      } catch (ex) {
        toast("Clipboard copy failed: " + ex.message, true);
      }
    }

    function downloadDiagnosticMarkdown(filename, markdown) {
      try {
        const blob = new Blob([markdown], { type: "text/markdown;charset=utf-8" });
        const url = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = url;
        link.download = filename || "astra-diagnostic-report.md";
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        setTimeout(() => URL.revokeObjectURL(url), 1000);
        toast("Downloaded " + link.download);
      } catch (ex) {
        toast("Download failed: " + ex.message, true);
      }
    }

    async function fetchAndDeliverReport(path, mode, label) {
      try {
        const res = await api(path);
        if (mode === "download") {
          downloadDiagnosticMarkdown(res.filename, res.markdown);
        } else {
          await copyDiagnosticText(res.markdown, label);
        }
      } catch (ex) {
        toast("Diagnostic report failed: " + ex.message, true);
      }
    }

    container.appendChild(el("div", { class: "hero-strip" }, [
      el("div", {}, [
        el("h2", { class: "hero-heading" }, ["Incident ", el("span", { class: "accent", text: "Center" })]),
        el("p", { class: "hero-sub", text: "Plain-language diagnostics, SENTINEL priority, dependency correlation, and recovery timelines" }),
      ]),
      el("div", { class: "hero-actions" }, [
        state.session.unlocked ? el("button", { type: "button", class: "btn-secondary btn-sm", text: "Copy System Diagnostic Report", onClick: () => fetchAndDeliverReport("/nexus-admin/incidents/report", "copy", "System diagnostic report") }) : null,
        state.session.unlocked ? el("button", { type: "button", class: "btn-ghost btn-sm", text: "Download System (.md)", onClick: () => fetchAndDeliverReport("/nexus-admin/incidents/report", "download", "System diagnostic report") }) : null,
        el("button", { type: "button", class: "btn-ghost btn-sm", text: "Refresh Incidents", onClick: () => load() }),
      ]),
    ]));
    container.appendChild(body);

    function renderDisconnected(message) {
      body.textContent = "";
      body.appendChild(el("section", { class: "glass-card disconnected-banner", role: "alert" }, [
        el("div", { class: "card-head" }, [
          el("div", {}, [
            el("h3", { class: "card-title", text: "Telemetry Disconnected — Incident State Unverified" }),
            el("p", { class: "card-subtitle", text: message || "Unable to reach ASTRA Core incident endpoints. Do not assume systems are healthy." }),
          ]),
          statusPill("[OFFLINE] API DISCONNECTED", "crit"),
        ]),
        el("div", { style: "display:flex;gap:10px;align-items:center;flex-wrap:wrap" }, [
          el("button", { type: "button", class: "btn-primary btn-sm", text: "Retry Connection", onClick: () => load() }),
          el("span", { class: "mono-muted", text: "Check astra-core service and loopback tunnel 127.0.0.1:8766." }),
        ]),
      ]));
    }

    function renderSummaryStrip(summary, onSelect) {
      const byState = (summary && summary.by_state) || {};
      const crit = (summary && summary.open_by_severity && summary.open_by_severity.critical) || 0;
      const cards = [
        { id: "critical", label: "Critical", val: crit, kind: crit > 0 ? "crit" : "ok" },
        { id: "action_required", label: "Action Required", val: byState.action_required || 0, kind: (byState.action_required || 0) > 0 ? "crit" : "ok" },
        { id: "active", label: "Active", val: byState.active || 0, kind: (byState.active || 0) > 0 ? "warn" : "ok" },
        { id: "recovering", label: "Recovering", val: byState.recovering || 0, kind: (byState.recovering || 0) > 0 ? "info" : "ok" },
        { id: "unknown_or_stale", label: "Unknown / Stale", val: byState.unknown_or_stale || 0, kind: (byState.unknown_or_stale || 0) > 0 ? "warn" : "ok" },
      ];
      return el("div", { class: "incident-summary-grid" }, cards.map((c) => {
        const clickable = typeof onSelect === "function";
        return el("button", {
          type: "button",
          class: "glass-card incident-stat-card" + (viewState.filter === c.id ? " selected" : ""),
          disabled: !clickable,
          "aria-pressed": clickable ? String(viewState.filter === c.id) : null,
          onClick: clickable ? () => { viewState.filter = viewState.filter === c.id ? "open" : c.id; load(); } : null,
        }, [
          el("span", { class: "kpi-label", text: c.label }),
          el("div", { style: "display:flex;align-items:center;justify-content:space-between;gap:8px;margin-top:6px" }, [
            el("span", { class: "kpi-value", text: String(c.val) }),
            statusPill(c.val > 0 ? c.label.toUpperCase() : "0", c.kind),
          ]),
        ]);
      }));
    }

    function openLogsModal(inc, source) {
      const pre = el("pre", { class: "log-pre", text: `Loading redacted logs for ${source}…` });
      openModal(`Service Logs · ${inc.affected_component}`, pre);
      api(`/nexus-api/logs?source=${encodeURIComponent(source)}&page=1&page_size=40`).then((res) => {
        const lines = (res.lines || res.items || []).map((l) => typeof l === "string" ? l : `${l.ts || ""} ${l.level || ""} ${l.message || JSON.stringify(l)}`);
        pre.textContent = lines.length ? lines.join("\n") : (res.raw || "No log lines returned.");
      }).catch((ex) => { pre.textContent = "Failed to load logs: " + ex.message; });
    }

    function openConfigModal(inc, configId) {
      const pre = el("pre", { class: "log-pre", text: `Loading redacted config ${configId}…` });
      openModal(`Configuration · ${inc.affected_component}`, pre);
      api(`/nexus-api/config/read/${encodeURIComponent(configId)}`).then((res) => {
        pre.textContent = `# ${res.path}\n\n${res.content}`;
      }).catch((ex) => { pre.textContent = "Failed to load config: " + ex.message; });
    }

    function openManualResolveModal(inc) {
      const noteInput = el("textarea", { class: "apex-textarea", placeholder: "Describe what verified the resolution or why this incident is being manually closed…", required: true });
      const form = el("form", {
        class: "apex-form",
        onSubmit: async (e) => {
          e.preventDefault();
          const note = noteInput.value.trim();
          if (!note) { toast("A resolution note is required.", true); return; }
          try {
            await api(`/nexus-admin/incidents/${encodeURIComponent(inc.incident_id)}/resolve`, {
              method: "POST",
              body: { note },
            });
            document.getElementById("modal-dialog")?.close();
            toast(`Manually resolved ${inc.affected_component}.`);
            load();
          } catch (ex) { toast(ex.message, true); }
        },
      }, [
        el("p", { class: "dialog-desc", text: `Confirm manual resolution for ${inc.affected_component} (${inc.incident_id}). This records an audit entry and moves the incident to Resolved History.` }),
        el("label", { class: "field-label" }, [el("span", { text: "Resolution Note (Required)" }), noteInput]),
        el("div", { class: "dialog-actions" }, [el("button", { type: "submit", class: "btn-primary btn-sm", text: "Confirm Manual Resolution" })]),
      ]);
      openModal(`Resolve Incident · ${inc.affected_component}`, form);
    }

    function openRetryConfirmModal(inc) {
      const box = el("div", { class: "apex-form" }, [
        el("p", { class: "dialog-desc", text: `Run AUTONOMY contextual recovery for ${inc.affected_component} on ${inc.host}? The incident will remain open unless post-action health verification succeeds.` }),
        el("div", { class: "dialog-actions" }, [
          el("button", {
            type: "button",
            class: "btn-primary btn-sm",
            text: "Execute Recovery",
            onClick: async (e) => {
              e.currentTarget.disabled = true;
              e.currentTarget.textContent = "Running…";
              try {
                const res = await api(`/nexus-admin/incidents/${encodeURIComponent(inc.incident_id)}/retry`, { method: "POST" });
                document.getElementById("modal-dialog")?.close();
                const verified = res?.action_run?.verified;
                toast(res?.action_run?.summary || "Recovery attempt recorded.", !verified);
                load();
              } catch (ex) {
                toast(ex.message, true);
                document.getElementById("modal-dialog")?.close();
              }
            },
          }),
        ]),
      ]);
      openModal(`Retry Recovery · ${inc.affected_component}`, box);
    }

    function renderIncidentCard(inc, allOpen) {
      const sentinel = isSentinelIncident(inc);
      const st = stateMeta(inc.state);
      const sv = sevMeta(inc.severity);
      const rec = recoverySummary(inc);
      const act = actionNeededText(inc);
      const cKind = causeKind(inc.cause);
      const depIds = Array.isArray(inc.related_dependency_incidents) ? inc.related_dependency_incidents : [];
      const depNames = Array.isArray(inc.related_dependencies) ? inc.related_dependencies : [];
      const ctrl = inc.contextual_controls || {};
      const actionRuns = Array.isArray(inc.action_runs) ? inc.action_runs : [];

      const timelineSlot = el("div", { class: "incident-timeline", text: "Expand to load lifecycle timeline…" });
      let detailLoaded = false;

      const runsNode = actionRuns.length
        ? el("div", { style: "margin-bottom:10px" }, [
            el("h4", { class: "detail-subhead", text: `Operator & AUTONOMY Action History (${actionRuns.length})` }),
            el("div", { class: "feed-list" }, actionRuns.map((run) =>
              el("div", { class: "feed-item" }, [
                el("div", { class: "feed-item-main" }, [
                  el("div", { class: "feed-item-title", text: `${run.action_type}: ${run.summary}` }),
                  el("div", { class: "feed-item-meta", text: `${run.actor || "admin"} · ${fmtRelative(run.started_at)}` }),
                ]),
                statusPill(`${run.status}${run.verified ? " · Verified" : ""}`, run.verified ? "ok" : run.status === "failed" ? "crit" : "warn"),
              ])
            )),
          ])
        : null;

      const detailsEl = el("details", { class: "incident-evidence" }, [
        el("summary", { class: "incident-evidence-summary", text: `Technical Evidence, Action Runs & Lifecycle Timeline (Occurrences: ${inc.occurrence_count || 1})` }),
        el("div", { class: "incident-evidence-body" }, [
          el("div", { class: "feed-list", style: "margin-bottom:10px" }, [
            el("div", { class: "feed-item" }, [el("span", { class: "muted", text: "Incident ID" }), el("span", { class: "mono", text: inc.incident_id })]),
            el("div", { class: "feed-item" }, [el("span", { class: "muted", text: "First Detected / Last Observed" }), el("span", { class: "mono", text: `${fmtRelative(inc.first_detected_at)} / ${fmtRelative(inc.last_observed_at)}` })]),
            inc.resolved_at ? el("div", { class: "feed-item" }, [el("span", { class: "muted", text: "Resolved At" }), el("span", { class: "mono", text: `${inc.resolved_at} (${fmtRelative(inc.resolved_at)})` })]) : null,
            inc.manual_resolution_note ? el("div", { class: "feed-item" }, [el("span", { class: "muted", text: "Manual Resolution Note" }), el("span", { class: "mono", text: inc.manual_resolution_note })]) : null,
            el("div", { class: "feed-item" }, [el("span", { class: "muted", text: "Supporting Evidence" }), el("span", { class: "mono-muted", text: (inc.supporting_evidence || []).join(" · ") || "None recorded" })]),
          ]),
          runsNode,
          timelineSlot,
        ]),
      ]);

      detailsEl.addEventListener("toggle", async () => {
        if (!detailsEl.open || detailLoaded) return;
        detailLoaded = true;
        timelineSlot.textContent = "Loading lifecycle timeline…";
        try {
          const detail = await api("/nexus-admin/incidents/" + encodeURIComponent(inc.incident_id));
          timelineSlot.textContent = "";
          const evs = detail.events || [];
          if (!evs.length) {
            timelineSlot.appendChild(el("div", { class: "mono-muted", text: "No lifecycle transitions recorded." }));
            return;
          }
          timelineSlot.appendChild(el("div", { class: "feed-list" }, evs.map((ev) =>
            el("div", { class: "feed-item" }, [
              el("div", { class: "feed-item-main" }, [
                el("div", { class: "feed-item-title", text: `${ev.event_type}: ${ev.from_state ? ev.from_state + " -> " : ""}${ev.to_state}` }),
                el("div", { class: "feed-item-meta", text: `${ev.event_id} · ${fmtRelative(ev.created_at)}` }),
              ]),
              statusPill(ev.severity, severityKind(ev.severity)),
            ])
          )));
        } catch (ex) {
          timelineSlot.textContent = "Could not load incident timeline: " + ex.message;
        }
      });

      const depNodes = [];
      for (const did of depIds) {
        const match = allOpen.find((x) => x.incident_id === did);
        depNodes.push(el("button", {
          type: "button",
          class: "btn-ghost btn-sm",
          text: match ? `${match.affected_component} (${match.category_label})` : did,
          onClick: () => {
            const target = document.getElementById("card-" + did);
            if (target) {
              target.scrollIntoView({ behavior: "smooth", block: "center" });
              target.focus();
            }
          },
        }));
      }
      if (!depNodes.length && depNames.length) {
        for (const dn of depNames) depNodes.push(statusPill("Upstream: " + dn, "warn"));
      }

      const snoozeSel = el("select", { class: "apex-select incident-snooze-select", "aria-label": `Snooze duration for ${inc.affected_component}` }, [
        el("option", { value: "15", text: "Snooze 15m" }),
        el("option", { value: "60", text: "Snooze 1h", selected: true }),
        el("option", { value: "240", text: "Snooze 4h" }),
        el("option", { value: "1440", text: "Snooze 24h" }),
      ]);

      return el("article", {
        id: "card-" + inc.incident_id,
        tabindex: "-1",
        class: "glass-card incident-card" + (sentinel ? " sentinel-priority" : "") + (inc.is_snoozed ? " incident-snoozed" : "") + (viewState.focusId === inc.incident_id ? " focused" : ""),
        "aria-label": `${inc.affected_component} ${sv.label} ${st.label}`,
      }, [
        el("div", { class: "card-head" }, [
          el("div", {}, [
            el("div", { style: "display:flex;align-items:center;gap:8px;flex-wrap:wrap" }, [
              sentinel ? statusPill("SENTINEL PRIORITY", "crit") : null,
              statusPill(`${sv.prefix} ${sv.label}`, sv.kind),
              statusPill(`${st.prefix} ${st.label}`, st.kind),
              inc.acknowledged ? statusPill("ACKNOWLEDGED", "info") : null,
              inc.is_snoozed ? statusPill(`SNOOZED · ${fmtRelative(inc.snoozed_until)}`, "warn") : null,
              el("span", { class: "mono-muted", text: `${inc.host || "CORE"} · ${inc.category_label || inc.category}` }),
            ]),
            el("h3", { class: "card-title", style: "margin-top:6px", text: `${inc.affected_component} — ${inc.observed_failure}` }),
          ]),
          statusPill(act.needed, act.kind),
        ]),

        el("div", { class: "incident-qa-grid" }, [
          el("div", { class: "incident-qa-item" }, [
            el("span", { class: "incident-qa-label", text: "Affected Functionality" }),
            el("p", { text: inc.affected_functionality || "—" }),
          ]),
          el("div", { class: "incident-qa-item" }, [
            el("span", { class: "incident-qa-label", text: cKind }),
            el("p", { text: inc.cause || "Unknown" }),
          ]),
          el("div", { class: "incident-qa-item" }, [
            el("span", { class: "incident-qa-label", text: "ASTRA Recovery Attempted & Outcome" }),
            el("p", { text: `${rec.attempted} — Outcome: ${rec.outcome}` }),
          ]),
          el("div", { class: "incident-qa-item" }, [
            el("span", { class: "incident-qa-label", text: "Last Successful Health Observation" }),
            el("p", { class: "mono-muted", text: inc.last_successful_observation ? `${fmtRelative(inc.last_successful_observation)} (${inc.last_successful_observation})` : "Unknown / Never observed healthy" }),
          ]),
        ]),

        depNodes.length ? el("div", { class: "incident-deps-row" }, [
          el("span", { class: "incident-qa-label", text: "Related Dependency Incidents:" }),
          ...depNodes,
        ]) : null,

        inc.recommended_action ? el("div", { class: "incident-action-box" }, [
          el("strong", { text: "Recommended Action: " }),
          el("span", { text: inc.recommended_action }),
        ]) : null,

        el("div", { class: "incident-action-bar" }, [
          inc.state !== "resolved" && !inc.acknowledged ? el("button", {
            type: "button",
            class: "btn-secondary btn-sm",
            text: "Acknowledge",
            onClick: async () => {
              try {
                await api(`/nexus-admin/incidents/${encodeURIComponent(inc.incident_id)}/acknowledge`, { method: "POST" });
                toast(`Acknowledged ${inc.affected_component}.`);
                load();
              } catch (ex) { toast(ex.message, true); }
            },
          }) : null,
          inc.state !== "resolved" && !inc.is_snoozed ? el("div", { style: "display:inline-flex;gap:4px;align-items:center" }, [
            snoozeSel,
            el("button", {
              type: "button",
              class: "btn-ghost btn-sm",
              text: "Snooze",
              onClick: async () => {
                try {
                  await api(`/nexus-admin/incidents/${encodeURIComponent(inc.incident_id)}/snooze`, {
                    method: "POST",
                    body: { minutes: Number(snoozeSel.value || 60) },
                  });
                  toast(`Snoozed ${inc.affected_component}.`);
                  load();
                } catch (ex) { toast(ex.message, true); }
              },
            }),
          ]) : null,
          inc.state !== "resolved" && inc.is_snoozed ? el("button", {
            type: "button",
            class: "btn-ghost btn-sm",
            text: "Unsnooze",
            onClick: async () => {
              try {
                await api(`/nexus-admin/incidents/${encodeURIComponent(inc.incident_id)}/unsnooze`, { method: "POST" });
                toast(`Unsnoozed ${inc.affected_component}.`);
                load();
              } catch (ex) { toast(ex.message, true); }
            },
          }) : null,
          inc.state !== "resolved" ? el("button", {
            type: "button",
            class: "btn-ghost btn-sm",
            text: "Run Diagnostic",
            onClick: async (e) => {
              e.currentTarget.disabled = true;
              try {
                const res = await api(`/nexus-admin/incidents/${encodeURIComponent(inc.incident_id)}/diagnose`, { method: "POST" });
                toast(res?.action_run?.summary || "Diagnostic completed.");
                load();
              } catch (ex) { toast(ex.message, true); }
            },
          }) : null,
          inc.state !== "resolved" && ctrl.can_retry ? el("button", {
            type: "button",
            class: "btn-primary btn-sm",
            text: "Retry Recovery",
            onClick: () => openRetryConfirmModal(inc),
          }) : null,
          inc.state !== "resolved" ? el("button", {
            type: "button",
            class: "btn-danger btn-sm",
            text: "Resolve Manually",
            onClick: () => openManualResolveModal(inc),
          }) : null,
          ctrl.log_source ? el("button", {
            type: "button",
            class: "btn-ghost btn-sm",
            text: "View Logs",
            onClick: () => openLogsModal(inc, ctrl.log_source),
          }) : null,
          ctrl.config_id ? el("button", {
            type: "button",
            class: "btn-ghost btn-sm",
            text: "View Config",
            onClick: () => openConfigModal(inc, ctrl.config_id),
          }) : null,
          el("button", {
            type: "button",
            class: "btn-secondary btn-sm",
            text: "Copy Diagnostic Report",
            onClick: () => fetchAndDeliverReport("/nexus-admin/incidents/" + encodeURIComponent(inc.incident_id) + "/report", "copy", `${inc.affected_component} diagnostic report`),
          }),
          el("button", {
            type: "button",
            class: "btn-ghost btn-sm",
            text: "Download (.md)",
            onClick: () => fetchAndDeliverReport("/nexus-admin/incidents/" + encodeURIComponent(inc.incident_id) + "/report", "download", `${inc.affected_component} diagnostic report`),
          }),
        ]),

        detailsEl,
      ]);
    }

    async function load() {
      if (!state.status) {
        renderDisconnected("ASTRA Core status is currently unreachable.");
        return;
      }
      if (!state.session.unlocked) {
        body.textContent = "";
        if (state.status.incident_summary) {
          body.appendChild(renderSummaryStrip(state.status.incident_summary, null));
        }
        body.appendChild(requireAdminBanner("Incident Center is Locked", "Unlock administration to inspect detailed incidents, dependency correlation, and recovery timelines."));
        return;
      }

      body.textContent = "";
      body.appendChild(el("div", { class: "glass-card", text: "Loading Incident Center…" }));

      try {
        const [activeRes, histRes] = await Promise.all([
          api("/nexus-admin/incidents?limit=150"),
          viewState.filter === "resolved" ? api("/nexus-admin/incidents/history?limit=100") : Promise.resolve({ incidents: [] }),
        ]);

        body.textContent = "";
        const summary = activeRes.summary || {};
        body.appendChild(renderSummaryStrip(summary, true));

        // Filter bar
        const filters = [
          { id: "open", label: `Open (${summary.open ?? 0})` },
          { id: "critical", label: `Critical (${(summary.open_by_severity && summary.open_by_severity.critical) || 0})` },
          { id: "action_required", label: `Action Required (${(summary.by_state && summary.by_state.action_required) || 0})` },
          { id: "active", label: `Active (${(summary.by_state && summary.by_state.active) || 0})` },
          { id: "recovering", label: `Recovering (${(summary.by_state && summary.by_state.recovering) || 0})` },
          { id: "unknown_or_stale", label: `Unknown / Stale (${(summary.by_state && summary.by_state.unknown_or_stale) || 0})` },
          { id: "resolved", label: "Resolved History" },
        ];
        body.appendChild(el("div", { class: "segmented-bar", role: "tablist", "aria-label": "Incident Lifecycle Filter" }, filters.map((f) =>
          el("button", {
            type: "button",
            class: "seg-btn",
            role: "tab",
            "aria-selected": viewState.filter === f.id ? "true" : "false",
            text: f.label,
            onClick: () => { viewState.filter = f.id; load(); },
          })
        )));

        const allOpen = activeRes.incidents || [];
        const sourceList = viewState.filter === "resolved" ? (histRes.incidents || []) : allOpen;
        const filtered = sortIncidents(sourceList.filter((inc) => {
          if (viewState.filter === "open" || viewState.filter === "resolved") return true;
          if (viewState.filter === "critical") return inc.severity === "critical";
          return inc.state === viewState.filter;
        }));

        // Dependency group summary (without hiding individual affected components)
        if (viewState.filter !== "resolved") {
          const upstreamIds = new Set();
          for (const inc of filtered) {
            for (const depId of inc.related_dependency_incidents || []) upstreamIds.add(depId);
          }
          if (upstreamIds.size) {
            const groupItems = Array.from(upstreamIds).map((uid) => {
              const root = allOpen.find((x) => x.incident_id === uid);
              const impacted = filtered.filter((x) => (x.related_dependency_incidents || []).includes(uid));
              return el("div", { class: "feed-item" }, [
                el("div", { class: "feed-item-main" }, [
                  el("div", { class: "feed-item-title", text: root ? `Shared Dependency: ${root.affected_component} (${root.category_label})` : `Shared Dependency: ${uid}` }),
                  el("div", { class: "feed-item-meta", text: `Impacting ${impacted.length} downstream component(s): ${impacted.map((x) => x.affected_component).join(", ")}` }),
                ]),
                statusPill("CORRELATED", "warn"),
              ]);
            });
            body.appendChild(el("section", { class: "glass-card" }, [
              el("div", { class: "card-head" }, [
                el("h3", { class: "card-title", text: "Correlated Infrastructure Dependencies" }),
                el("span", { class: "card-subtitle", text: "All affected components remain listed individually below" }),
              ]),
              el("div", { class: "feed-list" }, groupItems),
            ]));
          }
        }

        if (!filtered.length) {
          if (viewState.filter === "open" && (summary.by_state && summary.by_state.unknown_or_stale || 0) === 0) {
            body.appendChild(el("div", { class: "glass-card empty-state" }, [
              statusPill("[OK] ALL SYSTEMS HEALTHY", "ok"),
              el("p", { style: "margin-top:8px", text: "No open incidents or stale telemetry reported by ASTRA Core." }),
            ]));
          } else {
            body.appendChild(el("div", { class: "glass-card empty-state", text: `No incidents match the "${viewState.filter}" filter.` }));
          }
          return;
        }

        for (const inc of filtered) {
          body.appendChild(renderIncidentCard(inc, allOpen));
        }
      } catch (ex) {
        renderDisconnected("Failed to retrieve incidents from ASTRA Core: " + ex.message);
      }
    }

    load();
  });
})();
