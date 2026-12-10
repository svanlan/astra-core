/* NEXUS Home Command — Interactive Household Operations Console (Milestone 2)
 * Room-centric control of lights, switches, smart plugs, climate, fans,
 * security devices, scenes, scripts, automations, favorites & recent actions.
 */
(() => {
  "use strict";

  let selectedRoomId = null;
  let lastSnapshot = null;

  function N() { return window.NEXUS; }
  function A() { return window.NEXUSActions; }
  function el(tag, attrs, ...children) { return N().el(tag, attrs, children); }

  function roomAccentColor(room) {
    const lit = (room.lights || []).find((l) => l.state === "on" && l.rgb_color);
    if (lit && lit.rgb_color) return `rgb(${lit.rgb_color.join(",")})`;
    if (room.lights_on > 0) return "#f59e0b";
    if (room.active_count > 0) return "#38bdf8";
    return "rgba(148,163,184,0.28)";
  }

  function renderLightCard(light, refresh) {
    const isOn = light.state === "on";
    const unavail = !light.available;
    const expanded = el("div", { class: "device-extra", hidden: true });
    const expandBtn = A().actionButton({
      label: "Controls",
      className: "btn-ghost btn-xs",
      disabled: unavail,
      ariaLabel: `Expand controls for ${light.name}`,
      onClick: () => {
        expanded.hidden = !expanded.hidden;
        expandBtn.textContent = expanded.hidden ? "Controls" : "Hide";
      },
    });
    const pinBtn = A().actionButton({
      label: "★",
      className: "btn-ghost btn-xs",
      ariaLabel: `Pin ${light.name} to Favorites`,
      title: "Pin to Quick Favorites",
      onClick: async (btn) => {
        await A().execute({
          action: "home.favorite.save",
          target: light.entity_id,
          params: { label: light.name, kind: "light", target: light.entity_id, action: "toggle", params: { entity_id: light.entity_id, action: "toggle" } },
          buttonEl: btn,
        });
        refresh();
      },
    });

    const sw = A().toggleSwitch({
      checked: isOn,
      disabled: unavail,
      ariaLabel: `Toggle ${light.name}`,
      onToggle: async (nextOn, btn) => {
        await A().execute({
          action: "home.light.control",
          target: light.entity_id,
          params: { entity_id: light.entity_id, action: nextOn ? "on" : "off" },
          buttonEl: btn,
        });
        refresh();
      },
    });

    if (light.can_dim) {
      expanded.appendChild(
        A().rangeSlider({
          label: "Brightness",
          min: 1,
          max: 100,
          value: light.brightness_percent ?? (isOn ? 100 : 0),
          unit: "%",
          disabled: unavail,
          onCommit: async (val) => {
            await A().execute({
              action: "home.light.control",
              target: light.entity_id,
              params: { entity_id: light.entity_id, action: "brightness", brightness: val },
            });
            refresh();
          },
        })
      );
    }
    if (light.can_temperature) {
      expanded.appendChild(
        A().rangeSlider({
          label: "Color Temp",
          min: light.min_kelvin || 2000,
          max: light.max_kelvin || 6500,
          step: 100,
          value: light.color_temp_kelvin || 3000,
          unit: "K",
          disabled: unavail,
          onCommit: async (val) => {
            await A().execute({
              action: "home.light.control",
              target: light.entity_id,
              params: { entity_id: light.entity_id, action: "temperature", kelvin: val },
            });
            refresh();
          },
        })
      );
    }
    if (light.can_color) {
      expanded.appendChild(
        A().colorControl({
          currentRgb: light.rgb_color,
          disabled: unavail,
          onColor: async (rgb) => {
            await A().execute({
              action: "home.light.control",
              target: light.entity_id,
              params: { entity_id: light.entity_id, action: "color", rgb },
            });
            refresh();
          },
        })
      );
    }

    const previewColor = isOn
      ? (light.rgb_color ? `rgb(${light.rgb_color.join(",")})` : "#fbbf24")
      : "rgba(148,163,184,0.25)";

    const sub = unavail
      ? "Unavailable"
      : isOn
        ? `On${light.brightness_percent != null ? ` · ${light.brightness_percent}%` : ""}${light.color_temp_kelvin ? ` · ${light.color_temp_kelvin}K` : ""}`
        : "Off";

    return el(
      "div",
      { class: `device-card ${isOn ? "device-active" : ""} ${unavail ? "device-unavail" : ""}` },
      el(
        "div",
        { class: "device-card-row" },
        el("span", { class: "light-orb", style: `background:${previewColor};box-shadow:${isOn ? `0 0 12px ${previewColor}` : "none"}`, "aria-hidden": "true" }),
        el("div", { class: "device-info" }, el("div", { class: "device-name" }, light.name), el("div", { class: "device-state mono-muted" }, sub)),
        el("div", { class: "device-actions" }, pinBtn, (light.can_dim || light.can_color || light.can_temperature) ? expandBtn : null, sw)
      ),
      expanded
    );
  }

  function renderSwitchCard(swItem, refresh) {
    const isOn = swItem.state === "on";
    const unavail = !swItem.available;
    const sw = A().toggleSwitch({
      checked: isOn,
      disabled: unavail,
      ariaLabel: `Toggle ${swItem.name}`,
      onToggle: async (nextOn, btn) => {
        await A().execute({
          action: "home.entity.control",
          target: swItem.entity_id,
          params: { entity_id: swItem.entity_id, action: nextOn ? "turn_on" : "turn_off" },
          confirmTitle: swItem.sensitive ? `Confirm ${swItem.name}` : "",
          confirmDesc: swItem.sensitive ? `${nextOn ? "Turn ON" : "Turn OFF"} sensitive device "${swItem.name}" (${swItem.entity_id})?` : "",
          riskTier: swItem.sensitive ? "sensitive" : "routine",
          buttonEl: btn,
        });
        refresh();
      },
    });
    return el(
      "div",
      { class: `device-card ${isOn ? "device-active" : ""} ${unavail ? "device-unavail" : ""}` },
      el(
        "div",
        { class: "device-card-row" },
        el("span", { class: "device-domain-pill" }, swItem.kind === "plug" ? "PLUG" : "SWITCH"),
        el("div", { class: "device-info" },
          el("div", { class: "device-name" }, swItem.name, swItem.sensitive ? el("span", { class: "tier-badge badge-tier-sensitive" }, "Sensitive") : null),
          el("div", { class: "device-state mono-muted" }, unavail ? "Unavailable" : (isOn ? "On" : "Off"))
        ),
        el("div", { class: "device-actions" }, sw)
      )
    );
  }

  function renderClimateCard(clim, refresh) {
    const unavail = !clim.available;
    const unit = clim.unit || "°F";
    const targetVal = clim.temperature ?? 70;
    const modes = (clim.hvac_modes || []).map((m) =>
      A().actionButton({
        label: m.replace("_", "/"),
        className: `btn-xs ${clim.state === m ? "btn-primary" : "btn-ghost"}`,
        disabled: unavail,
        ariaLabel: `Set ${clim.name} mode to ${m}`,
        onClick: async (btn) => {
          await A().execute({
            action: "home.entity.control",
            target: clim.entity_id,
            params: { entity_id: clim.entity_id, action: "set_hvac_mode", hvac_mode: m },
            confirmTitle: clim.sensitive ? `Confirm Climate Change` : "",
            confirmDesc: clim.sensitive ? `Change "${clim.name}" HVAC mode to "${m}"?` : "",
            riskTier: clim.sensitive ? "sensitive" : "routine",
            buttonEl: btn,
          });
          refresh();
        },
      })
    );

    const slider = A().rangeSlider({
      label: "Target",
      min: clim.min_temp || 50,
      max: clim.max_temp || 85,
      step: 1,
      value: Math.round(targetVal),
      unit,
      disabled: unavail,
      onCommit: async (val) => {
        await A().execute({
          action: "home.entity.control",
          target: clim.entity_id,
          params: { entity_id: clim.entity_id, action: "set_temperature", temperature: val },
          confirmTitle: clim.sensitive ? `Confirm Temperature Change` : "",
          confirmDesc: clim.sensitive ? `Set "${clim.name}" target temperature to ${val}${unit}?` : "",
          riskTier: clim.sensitive ? "sensitive" : "routine",
        });
        refresh();
      },
    });

    return el(
      "div",
      { class: `device-card climate-card ${clim.state !== "off" && !unavail ? "device-active" : ""}` },
      el(
        "div",
        { class: "device-card-row" },
        el("div", { class: "climate-temp-readout" }, clim.current_temperature != null ? `${clim.current_temperature}${unit}` : "--"),
        el("div", { class: "device-info" },
          el("div", { class: "device-name" }, clim.name),
          el("div", { class: "device-state mono-muted" }, `Mode: ${clim.state}${clim.hvac_action ? ` (${clim.hvac_action})` : ""} · Target ${targetVal}${unit}`)
        )
      ),
      slider,
      modes.length ? el("div", { class: "mode-pills" }, ...modes) : null
    );
  }

  function renderFanCard(fan, refresh) {
    const isOn = fan.state === "on";
    const unavail = !fan.available;
    const sw = A().toggleSwitch({
      checked: isOn,
      disabled: unavail,
      ariaLabel: `Toggle ${fan.name}`,
      onToggle: async (nextOn, btn) => {
        await A().execute({
          action: "home.entity.control",
          target: fan.entity_id,
          params: { entity_id: fan.entity_id, action: nextOn ? "turn_on" : "turn_off" },
          buttonEl: btn,
        });
        refresh();
      },
    });
    return el(
      "div",
      { class: `device-card ${isOn ? "device-active" : ""}` },
      el(
        "div",
        { class: "device-card-row" },
        el("span", { class: "device-domain-pill" }, "FAN"),
        el("div", { class: "device-info" }, el("div", { class: "device-name" }, fan.name), el("div", { class: "device-state mono-muted" }, isOn ? `On${fan.percentage != null ? ` · ${fan.percentage}%` : ""}` : "Off")),
        sw
      ),
      fan.percentage != null
        ? A().rangeSlider({
            label: "Speed",
            min: 0,
            max: 100,
            step: 10,
            value: fan.percentage,
            unit: "%",
            disabled: unavail,
            onCommit: async (val) => {
              await A().execute({
                action: "home.entity.control",
                target: fan.entity_id,
                params: { entity_id: fan.entity_id, action: "set_percentage", percentage: val },
              });
              refresh();
            },
          })
        : null
    );
  }

  function renderHomeCommand(main) {
    const root = el("section", { class: "view-wrap home-command-view" });
    main.appendChild(root);

    async function load() {
      try {
        const data = await N().api("/nexus-api/home/overview");
        lastSnapshot = data;
        if (!selectedRoomId && data.rooms && data.rooms.length) {
          selectedRoomId = data.rooms[0].id;
        }
        render(data);
      } catch (err) {
        root.textContent = "";
        root.appendChild(el("div", { class: "glass-card form-error", role: "alert" }, err?.message || "Home Assistant state unavailable."));
      }
    }

    function render(data) {
      root.textContent = "";
      const sum = data.summary || {};

      // Header with All Lights Off + Refresh
      const header = el(
        "div",
        { class: "view-header" },
        el("div", {},
          el("h2", { class: "view-title" }, "Home Command"),
          el("p", { class: "view-sub" }, `Live household control via Home Assistant · ${sum.rooms || 0} rooms · ${sum.lights_on || 0}/${sum.lights_total || 0} lights active`)
        ),
        el("div", { class: "view-header-actions" },
          A().actionButton({
            label: "All Lights Off",
            className: "btn-danger btn-sm",
            disabled: !sum.lights_on,
            onClick: async (btn) => {
              await A().execute({
                action: "home.light.control",
                target: "all_lights",
                params: { all_lights: true, action: "off" },
                confirmTitle: "Turn Off All Household Lights?",
                confirmDesc: `This will turn off all ${sum.lights_on} currently active lights across the household.`,
                riskTier: "routine",
                buttonEl: btn,
              });
              load();
            },
          }),
          A().actionButton({ label: "Refresh", className: "btn-ghost btn-sm", onClick: () => load() })
        )
      );
      root.appendChild(header);

      // Summary KPI Strip
      const kpis = el(
        "div",
        { class: "home-kpi-strip" },
        el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "Lights On"), el("strong", { class: "kpi-val" }, `${sum.lights_on || 0} / ${sum.lights_total || 0}`)),
        el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "Switches & Plugs"), el("strong", { class: "kpi-val" }, `${sum.switches_on || 0} on`)),
        el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "Climate"), el("strong", { class: "kpi-val" }, `${sum.climate_count || 0} active`)),
        el("div", { class: "kpi-mini glass-card" }, el("span", { class: "kpi-label" }, "Scenes"), el("strong", { class: "kpi-val" }, `${sum.scenes || 0}`)),
        el("div", { class: `kpi-mini glass-card ${sum.unavailable ? "kpi-warn" : ""}` }, el("span", { class: "kpi-label" }, "Unavailable"), el("strong", { class: "kpi-val" }, `${sum.unavailable || 0}`))
      );
      root.appendChild(kpis);

      // Favorites / Quick Actions + Scenes Bar
      const favs = data.favorites || [];
      const scenes = data.scenes || [];
      const recent = data.recent || [];
      if (favs.length || scenes.length || recent.length) {
        const quickRow = el("div", { class: "home-quick-bar glass-card" });
        if (favs.length) {
          quickRow.appendChild(
            el("div", { class: "quick-group" },
              el("span", { class: "quick-group-label" }, "Favorites"),
              el("div", { class: "quick-chips" }, ...favs.map((f) =>
                el("div", { class: "fav-chip" },
                  A().actionButton({
                    label: f.label,
                    className: "btn-ghost btn-xs",
                    onClick: async (btn) => {
                      const act = f.kind === "scene" ? "home.scene.activate" : f.kind === "light" || f.kind === "room" ? "home.light.control" : "home.entity.control";
                      await A().execute({ action: act, target: f.target, params: f.params || { entity_id: f.target, action: f.action || "toggle" }, buttonEl: btn });
                      load();
                    },
                  }),
                  A().actionButton({
                    label: "×",
                    ariaLabel: `Remove favorite ${f.label}`,
                    className: "btn-icon-xs",
                    onClick: async (btn) => {
                      await A().execute({ action: "home.favorite.delete", target: f.id, params: {}, buttonEl: btn });
                      load();
                    },
                  })
                )
              ))
            )
          );
        }
        if (scenes.length) {
          quickRow.appendChild(
            el("div", { class: "quick-group" },
              el("span", { class: "quick-group-label" }, "Scenes"),
              el("div", { class: "quick-chips" }, ...scenes.slice(0, 10).map((sc) =>
                A().actionButton({
                  label: sc.name,
                  className: "btn-primary btn-xs",
                  onClick: async (btn) => {
                    await A().execute({ action: "home.scene.activate", target: sc.entity_id, params: { entity_id: sc.entity_id }, buttonEl: btn });
                    load();
                  },
                })
              ))
            )
          );
        }
        if (recent.length) {
          quickRow.appendChild(
            el("div", { class: "quick-group" },
              el("span", { class: "quick-group-label" }, "Recent"),
              el("div", { class: "quick-chips" }, ...recent.slice(0, 6).map((r) =>
                el("span", { class: "recent-pill mono-muted" }, `${r.name}: ${r.state}`)
              ))
            )
          );
        }
        root.appendChild(quickRow);
      }

      // Main 2-Column Room Grid + Selected Room Detail Panel
      const rooms = data.rooms || [];
      const selectedRoom = rooms.find((r) => r.id === selectedRoomId) || rooms[0] || null;

      const roomCards = rooms.map((room) => {
        const isSel = selectedRoom && room.id === selectedRoom.id;
        const accent = roomAccentColor(room);
        const card = el(
          "article",
          {
            class: `room-card glass-card ${isSel ? "room-selected" : ""} ${room.active_count > 0 ? "room-active" : ""}`,
            tabindex: "0",
            role: "button",
            "aria-pressed": String(!!isSel),
            "aria-label": `${room.name}, ${room.lights_on} of ${room.lights_total} lights on`,
          },
          el("div", { class: "room-accent-bar", style: `background:${accent}`, "aria-hidden": "true" }),
          el(
            "div",
            { class: "room-card-top" },
            el("h3", { class: "room-name" }, room.name),
            el("span", { class: "room-badge mono-muted" }, `${room.active_count}/${room.total_devices} active`)
          ),
          el(
            "div",
            { class: "room-meta mono-muted" },
            `${room.lights_on}/${room.lights_total} lights`,
            room.switches.length ? ` · ${room.switches.length} switches` : "",
            room.climate.length ? ` · ${room.climate[0].current_temperature ?? "--"}${room.climate[0].unit || "°F"}` : ""
          ),
          room.lights_total > 0
            ? el(
                "div",
                { class: "room-quick-btns" },
                A().actionButton({
                  label: "On",
                  className: "btn-ghost btn-xs",
                  ariaLabel: `Turn on all lights in ${room.name}`,
                  onClick: async (btn) => {
                    await A().execute({ action: "home.light.control", target: room.id, params: { area: room.id, action: "on" }, buttonEl: btn });
                    load();
                  },
                }),
                A().actionButton({
                  label: "Off",
                  className: "btn-ghost btn-xs",
                  ariaLabel: `Turn off all lights in ${room.name}`,
                  onClick: async (btn) => {
                    await A().execute({ action: "home.light.control", target: room.id, params: { area: room.id, action: "off" }, buttonEl: btn });
                    load();
                  },
                })
              )
            : null
        );
        const select = () => {
          selectedRoomId = room.id;
          render(lastSnapshot);
        };
        card.addEventListener("click", select);
        card.addEventListener("keydown", (e) => {
          if (e.key === "Enter" || e.key === " ") { e.preventDefault(); select(); }
        });
        return card;
      });

      const detailPanel = el("section", { class: "room-detail glass-card", "aria-label": "Selected Room Controls" });
      if (selectedRoom) {
        detailPanel.appendChild(
          el(
            "div",
            { class: "room-detail-head" },
            el("div", {}, el("h3", { class: "room-detail-title" }, selectedRoom.name), el("p", { class: "mono-muted" }, `${selectedRoom.lights_on} of ${selectedRoom.lights_total} lights on · ${selectedRoom.switches.length} switches · ${selectedRoom.climate.length} climate`)),
            selectedRoom.lights_total > 0
              ? el("div", { class: "room-detail-actions" },
                  A().actionButton({ label: "Room On", className: "btn-primary btn-sm", onClick: async (b) => { await A().execute({ action: "home.light.control", target: selectedRoom.id, params: { area: selectedRoom.id, action: "on" }, buttonEl: b }); load(); } }),
                  A().actionButton({ label: "Room Off", className: "btn-ghost btn-sm", onClick: async (b) => { await A().execute({ action: "home.light.control", target: selectedRoom.id, params: { area: selectedRoom.id, action: "off" }, buttonEl: b }); load(); } })
                )
              : null
          )
        );
        if (selectedRoom.can_dim && selectedRoom.lights_total > 1) {
          detailPanel.appendChild(
            A().rangeSlider({
              label: "Room Brightness",
              min: 1,
              max: 100,
              value: selectedRoom.lights_on ? 80 : 50,
              unit: "%",
              onCommit: async (val) => {
                await A().execute({ action: "home.light.control", target: selectedRoom.id, params: { area: selectedRoom.id, action: "brightness", brightness: val } });
                load();
              },
            })
          );
        }
        if (selectedRoom.lights.length) {
          detailPanel.appendChild(el("h4", { class: "detail-subhead" }, "Lights"));
          detailPanel.appendChild(el("div", { class: "device-grid" }, ...selectedRoom.lights.map((lt) => renderLightCard(lt, load))));
        }
        if (selectedRoom.switches.length) {
          detailPanel.appendChild(el("h4", { class: "detail-subhead" }, "Switches & Smart Plugs"));
          detailPanel.appendChild(el("div", { class: "device-grid" }, ...selectedRoom.switches.map((s) => renderSwitchCard(s, load))));
        }
        if (selectedRoom.climate.length) {
          detailPanel.appendChild(el("h4", { class: "detail-subhead" }, "Climate"));
          detailPanel.appendChild(el("div", { class: "device-grid" }, ...selectedRoom.climate.map((c) => renderClimateCard(c, load))));
        }
        if (selectedRoom.fans.length) {
          detailPanel.appendChild(el("h4", { class: "detail-subhead" }, "Fans"));
          detailPanel.appendChild(el("div", { class: "device-grid" }, ...selectedRoom.fans.map((f) => renderFanCard(f, load))));
        }
        if (selectedRoom.security.length) {
          detailPanel.appendChild(el("h4", { class: "detail-subhead" }, "Security & Covers (Admin Confirmation Required)"));
          detailPanel.appendChild(el("div", { class: "device-grid" }, ...selectedRoom.security.map((s) =>
            el("div", { class: "device-card" },
              el("div", { class: "device-card-row" },
                el("span", { class: "tier-badge badge-tier-sensitive" }, s.domain.toUpperCase()),
                el("div", { class: "device-info" }, el("div", { class: "device-name" }, s.name), el("div", { class: "device-state mono-muted" }, s.state))
              )
            )
          )));
        }
      } else {
        detailPanel.appendChild(el("div", { class: "empty-state" }, "No Home Assistant rooms discovered yet."));
      }

      root.appendChild(
        el(
          "div",
          { class: "home-layout" },
          el("div", { class: "room-grid", role: "region", "aria-label": "Household Rooms" }, ...roomCards),
          detailPanel
        )
      );

      // Collapsible Automations, Scripts & Unavailable Devices Footer
      const extras = el("div", { class: "home-extras-row" });
      if ((data.automations || []).length) {
        const det = el("details", { class: "glass-card home-details" },
          el("summary", {}, `Automations (${data.automations.length}) — Sensitive`),
          el("div", { class: "device-grid" }, ...data.automations.slice(0, 24).map((au) =>
            el("div", { class: "device-card" },
              el("div", { class: "device-card-row" },
                el("div", { class: "device-info" }, el("div", { class: "device-name" }, au.name), el("div", { class: "device-state mono-muted" }, au.state)),
                el("div", { class: "device-actions" },
                  A().actionButton({
                    label: "Run",
                    className: "btn-ghost btn-xs",
                    onClick: async (b) => {
                      await A().execute({
                        action: "home.entity.control", target: au.entity_id,
                        params: { entity_id: au.entity_id, action: "trigger" },
                        confirmTitle: `Trigger Automation`, confirmDesc: `Manually trigger "${au.name}"?`,
                        riskTier: "sensitive", buttonEl: b,
                      });
                    },
                  }),
                  A().toggleSwitch({
                    checked: au.state === "on",
                    ariaLabel: `Toggle automation ${au.name}`,
                    onToggle: async (nextOn, b) => {
                      await A().execute({
                        action: "home.entity.control", target: au.entity_id,
                        params: { entity_id: au.entity_id, action: nextOn ? "turn_on" : "turn_off" },
                        confirmTitle: `${nextOn ? "Enable" : "Disable"} Automation`,
                        confirmDesc: `${nextOn ? "Enable" : "Disable"} "${au.name}"?`,
                        riskTier: "sensitive", buttonEl: b,
                      });
                      load();
                    },
                  })
                )
              )
            )
          ))
        );
        extras.appendChild(det);
      }
      if ((data.unavailable_devices || []).length) {
        extras.appendChild(
          el("details", { class: "glass-card home-details" },
            el("summary", {}, `Unavailable Devices (${data.unavailable_devices.length})`),
            el("div", { class: "unavail-list" }, ...data.unavailable_devices.map((u) =>
              el("span", { class: "unavail-chip mono-muted" }, `${u.name} (${u.area_name || u.domain})`)
            ))
          )
        );
      }
      if (extras.children.length) root.appendChild(extras);
    }

    load();
  }

  window.NEXUSHome = { renderHomeCommand };
  if (window.NEXUS && typeof window.NEXUS.registerView === "function") {
    window.NEXUS.registerView("home-command", renderHomeCommand);
  }
})();
