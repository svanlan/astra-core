"""Curated Home Assistant multi-domain adapter for NEXUS Home Command.

Reuses the existing HomeAssistant client and Lighting service without
duplicating lighting logic or exposing arbitrary Home Assistant services.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import re
from typing import Any

from .client import HomeError

ENTITY_RE = re.compile(r"^[a-z_]+\.[a-z0-9_]+$")

# Domains surfaced in Home Command (excluding noisy sensors/diagnostics)
CONTROLLABLE_DOMAINS = {"switch", "climate", "fan", "cover", "lock", "scene", "script", "automation"}

# Explicitly allowlisted (domain, action) -> HA service name
ALLOWLISTED_SERVICES: dict[tuple[str, str], str] = {
    ("switch", "turn_on"): "turn_on",
    ("switch", "turn_off"): "turn_off",
    ("switch", "toggle"): "toggle",
    ("climate", "set_temperature"): "set_temperature",
    ("climate", "set_hvac_mode"): "set_hvac_mode",
    ("climate", "turn_on"): "turn_on",
    ("climate", "turn_off"): "turn_off",
    ("fan", "turn_on"): "turn_on",
    ("fan", "turn_off"): "turn_off",
    ("fan", "toggle"): "toggle",
    ("fan", "set_percentage"): "set_percentage",
    ("cover", "open_cover"): "open_cover",
    ("cover", "close_cover"): "close_cover",
    ("cover", "stop_cover"): "stop_cover",
    ("lock", "lock"): "lock",
    ("lock", "unlock"): "unlock",
    ("scene", "turn_on"): "turn_on",
    ("script", "turn_on"): "turn_on",
    ("automation", "turn_on"): "turn_on",
    ("automation", "turn_off"): "turn_off",
    ("automation", "trigger"): "trigger",
}

SENSITIVE_KEYWORDS = (
    "heater", "garage", "lock", "alarm", "siren", "security", "camera",
    "boiler", "furnace", "stove", "oven", "door", "gate", "valve", "water_main",
)

DIAGNOSTIC_SKIP_KEYWORDS = (
    "led_indicator", "child_lock", "overheat", "auto_update", "reboot",
    "restart", "identify", "firmware", "diagnostic", "do_not_disturb",
)


def is_sensitive_entity(entity_id: str, name: str = "", domain: str = "") -> bool:
    dom = domain or entity_id.split(".", 1)[0]
    if dom in {"lock", "cover", "automation"}:
        return True
    haystack = f"{entity_id} {name}".lower()
    return any(kw in haystack for kw in SENSITIVE_KEYWORDS)


def _is_diagnostic(entity_id: str, attrs: dict[str, Any]) -> bool:
    cat = str(attrs.get("entity_category") or "").lower()
    if cat in {"diagnostic", "config"}:
        return True
    lower = entity_id.lower()
    return any(kw in lower for kw in DIAGNOSTIC_SKIP_KEYWORDS)


class HomeEntities:
    """Builds curated multi-domain household snapshots and executes allowlisted HA controls."""

    def __init__(self, lighting):
        self.lighting = lighting

    @property
    def client(self):
        return getattr(self.lighting, "client", None)

    async def overview(self, favorites: list[dict] | None = None, recent: list[dict] | None = None) -> dict[str, Any]:
        if self.lighting is None or not getattr(self.lighting.config, "enabled", False):
            return {
                "status": "disabled",
                "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "summary": {"rooms": 0, "lights_on": 0, "lights_total": 0, "switches_on": 0, "climate_count": 0, "unavailable": 0, "scenes": 0},
                "rooms": [],
                "scenes": [],
                "scripts": [],
                "automations": [],
                "unavailable_devices": [],
                "favorites": favorites or [],
                "recent": recent or [],
            }

        dash = await self.lighting.dashboard()
        raw_states: list[dict[str, Any]] = []
        reg_areas: dict[str, str] = {}
        entity_area: dict[str, str] = {}
        try:
            if self.client is not None:
                raw_states = await self.client.states()
                if hasattr(self.lighting, "registry"):
                    reg = await self.lighting.registry()
                    if isinstance(reg, dict):
                        reg_areas = dict(reg.get("areas") or {})
                        entity_area = dict(reg.get("entities") or {})
        except Exception:
            raw_states = []

        # Build room map seeded from lighting dashboard
        rooms_map: dict[str, dict[str, Any]] = {}
        unavailable: list[dict[str, Any]] = []
        lights_total = 0
        lights_on = 0

        for area in dash.areas:
            aid = area.id or "unassigned"
            lights_payload = []
            for lt in area.lights:
                lights_total += 1
                if lt.state == "on":
                    lights_on += 1
                item = lt.model_dump(mode="json")
                item["domain"] = "light"
                item["area_id"] = aid
                item["area_name"] = area.name
                item["sensitive"] = False
                lights_payload.append(item)
                if not lt.available:
                    unavailable.append({
                        "entity_id": lt.entity_id,
                        "name": lt.name,
                        "domain": "light",
                        "area_name": area.name,
                        "state": lt.state,
                    })
            rooms_map[aid] = {
                "id": aid,
                "name": area.name,
                "lights": lights_payload,
                "lights_on": area.on,
                "lights_total": area.count,
                "can_dim": area.can_dim,
                "switches": [],
                "climate": [],
                "fans": [],
                "security": [],
            }

        def ensure_room(aid: str | None) -> dict[str, Any]:
            key = aid or "unassigned"
            if key not in rooms_map:
                rooms_map[key] = {
                    "id": key,
                    "name": reg_areas.get(key) or ("Unassigned" if key == "unassigned" else key.replace("_", " ").title()),
                    "lights": [],
                    "lights_on": 0,
                    "lights_total": 0,
                    "can_dim": False,
                    "switches": [],
                    "climate": [],
                    "fans": [],
                    "security": [],
                }
            return rooms_map[key]

        scenes: list[dict[str, Any]] = []
        scripts: list[dict[str, Any]] = []
        automations: list[dict[str, Any]] = []
        switches_on = 0
        climate_count = 0

        for st in raw_states:
            if not isinstance(st, dict):
                continue
            eid = str(st.get("entity_id") or "")
            if "." not in eid:
                continue
            domain = eid.split(".", 1)[0]
            if domain not in CONTROLLABLE_DOMAINS:
                continue
            attrs = st.get("attributes") or {}
            if _is_diagnostic(eid, attrs):
                continue
            state_val = str(st.get("state") or "unknown")
            avail = state_val not in {"unavailable", "unknown"}
            name = str(attrs.get("friendly_name") or eid.split(".", 1)[1].replace("_", " ").title())
            aid = entity_area.get(eid) or "unassigned"
            sensitive = is_sensitive_entity(eid, name, domain)

            if domain == "scene":
                scenes.append({
                    "entity_id": eid,
                    "name": name,
                    "domain": "scene",
                    "area_id": aid,
                    "area_name": reg_areas.get(aid, ""),
                    "available": True,
                    "sensitive": False,
                })
                continue

            if domain == "script":
                scripts.append({
                    "entity_id": eid,
                    "name": name,
                    "domain": "script",
                    "state": state_val,
                    "available": avail,
                    "sensitive": sensitive,
                })
                continue

            if domain == "automation":
                automations.append({
                    "entity_id": eid,
                    "name": name,
                    "domain": "automation",
                    "state": state_val,
                    "available": avail,
                    "last_triggered": attrs.get("last_triggered"),
                    "sensitive": True,
                })
                continue

            room = ensure_room(aid)
            if not avail:
                unavailable.append({
                    "entity_id": eid,
                    "name": name,
                    "domain": domain,
                    "area_name": room["name"],
                    "state": state_val,
                })

            if domain == "switch":
                dev_class = str(attrs.get("device_class") or "").lower()
                is_plug = dev_class == "outlet" or any(k in f"{eid} {name}".lower() for k in ("plug", "outlet", "socket"))
                if state_val == "on":
                    switches_on += 1
                room["switches"].append({
                    "entity_id": eid,
                    "name": name,
                    "domain": "switch",
                    "kind": "plug" if is_plug else "switch",
                    "state": state_val,
                    "available": avail,
                    "area_id": room["id"],
                    "area_name": room["name"],
                    "sensitive": sensitive,
                })
            elif domain == "climate":
                climate_count += 1
                room["climate"].append({
                    "entity_id": eid,
                    "name": name,
                    "domain": "climate",
                    "state": state_val,
                    "available": avail,
                    "current_temperature": attrs.get("current_temperature"),
                    "temperature": attrs.get("temperature"),
                    "min_temp": attrs.get("min_temp", 45),
                    "max_temp": attrs.get("max_temp", 90),
                    "hvac_modes": list(attrs.get("hvac_modes") or []),
                    "hvac_action": attrs.get("hvac_action"),
                    "unit": attrs.get("temperature_unit") or "°F",
                    "area_id": room["id"],
                    "area_name": room["name"],
                    "sensitive": sensitive,
                })
            elif domain == "fan":
                room["fans"].append({
                    "entity_id": eid,
                    "name": name,
                    "domain": "fan",
                    "state": state_val,
                    "available": avail,
                    "percentage": attrs.get("percentage"),
                    "area_id": room["id"],
                    "area_name": room["name"],
                    "sensitive": sensitive,
                })
            elif domain in {"cover", "lock"}:
                room["security"].append({
                    "entity_id": eid,
                    "name": name,
                    "domain": domain,
                    "state": state_val,
                    "available": avail,
                    "area_id": room["id"],
                    "area_name": room["name"],
                    "sensitive": True,
                })

        # Sort rooms (named rooms first, Unassigned last) and inner device lists
        ordered_rooms = sorted(
            [r for r in rooms_map.values() if r["lights"] or r["switches"] or r["climate"] or r["fans"] or r["security"]],
            key=lambda r: (r["id"] == "unassigned", r["name"].casefold()),
        )
        for r in ordered_rooms:
            r["switches"].sort(key=lambda x: x["name"].casefold())
            r["climate"].sort(key=lambda x: x["name"].casefold())
            r["fans"].sort(key=lambda x: x["name"].casefold())
            r["security"].sort(key=lambda x: x["name"].casefold())
            r["active_count"] = (
                r["lights_on"]
                + sum(1 for s in r["switches"] if s["state"] == "on")
                + sum(1 for f in r["fans"] if f["state"] == "on")
                + sum(1 for c in r["climate"] if c["state"] not in {"off", "unavailable", "unknown"})
            )
            r["total_devices"] = len(r["lights"]) + len(r["switches"]) + len(r["climate"]) + len(r["fans"]) + len(r["security"])

        scenes.sort(key=lambda x: x["name"].casefold())
        scripts.sort(key=lambda x: x["name"].casefold())
        automations.sort(key=lambda x: x["name"].casefold())

        return {
            "status": dash.status,
            "stale": dash.stale,
            "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "summary": {
                "rooms": len(ordered_rooms),
                "lights_on": lights_on,
                "lights_total": lights_total,
                "switches_on": switches_on,
                "climate_count": climate_count,
                "unavailable": len(unavailable),
                "scenes": len(scenes),
                "scripts": len(scripts),
                "automations": len(automations),
            },
            "rooms": ordered_rooms,
            "scenes": scenes,
            "scripts": scripts,
            "automations": automations,
            "unavailable_devices": unavailable,
            "favorites": favorites or [],
            "recent": recent or [],
        }

    async def read_entity(self, entity_id: str) -> dict[str, Any] | None:
        if self.client is None or not ENTITY_RE.fullmatch(entity_id):
            return None
        try:
            return await self.client.state(entity_id)
        except Exception:
            return None

    async def control_entity(self, entity_id: str, action: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        if not ENTITY_RE.fullmatch(entity_id):
            raise HomeError(422, "invalid_entity", f"Invalid Home Assistant entity ID: {entity_id}")
        domain = entity_id.split(".", 1)[0]
        service = ALLOWLISTED_SERVICES.get((domain, action))
        if not service:
            raise HomeError(422, "unsupported_action", f"Action '{action}' is not allowed for domain '{domain}'.")
        if self.client is None:
            raise HomeError(503, "home_unavailable", "Home Assistant client is not configured.")

        before = await self.read_entity(entity_id)
        before_state = (before or {}).get("state")

        payload: dict[str, Any] = {"entity_id": entity_id}
        extra = params or {}
        if domain == "climate":
            if action == "set_temperature":
                temp = extra.get("temperature")
                if temp is None or not isinstance(temp, (int, float)) or not (40 <= float(temp) <= 95):
                    raise HomeError(422, "invalid_temperature", "Temperature must be between 40 and 95.")
                payload["temperature"] = float(temp)
                if extra.get("hvac_mode"):
                    payload["hvac_mode"] = str(extra["hvac_mode"])
            elif action == "set_hvac_mode":
                mode = str(extra.get("hvac_mode") or "").strip()
                if mode not in {"off", "heat", "cool", "heat_cool", "auto", "dry", "fan_only"}:
                    raise HomeError(422, "invalid_hvac_mode", f"Unsupported HVAC mode: {mode}")
                payload["hvac_mode"] = mode
        elif domain == "fan" and action == "set_percentage":
            pct = extra.get("percentage")
            if pct is None or not isinstance(pct, (int, float)) or not (0 <= int(pct) <= 100):
                raise HomeError(422, "invalid_percentage", "Fan percentage must be 0–100.")
            payload["percentage"] = int(pct)

        await self.client.call(domain, service, payload)

        # Brief state readback verification (up to 3 polls, 0.25s apart)
        verified = domain in {"scene", "script"} or (domain == "automation" and action == "trigger")
        after = before
        for _ in range(3):
            await asyncio.sleep(0.25)
            after = await self.read_entity(entity_id)
            if not after:
                continue
            cur = after.get("state")
            attrs = after.get("attributes") or {}
            if action == "turn_on" and cur == "on":
                verified = True
                break
            if action == "turn_off" and cur == "off":
                verified = True
                break
            if action == "toggle" and before_state in {"on", "off"} and cur != before_state:
                verified = True
                break
            if action == "set_hvac_mode" and cur == payload.get("hvac_mode"):
                verified = True
                break
            if action == "set_temperature" and attrs.get("temperature") is not None and abs(float(attrs["temperature"]) - float(payload["temperature"])) <= 0.5:
                verified = True
                break
            if action == "set_percentage" and attrs.get("percentage") is not None and abs(int(attrs["percentage"]) - int(payload["percentage"])) <= 5:
                verified = True
                break
            if action == "lock" and cur == "locked":
                verified = True
                break
            if action == "unlock" and cur == "unlocked":
                verified = True
                break

        friendly = ((after or before or {}).get("attributes") or {}).get("friendly_name") or entity_id
        after_state = (after or {}).get("state")
        return {
            "entity_id": entity_id,
            "name": friendly,
            "domain": domain,
            "action": action,
            "verified": verified,
            "previous_state": before_state,
            "current_state": after_state,
            "attributes": {
                k: ((after or {}).get("attributes") or {}).get(k)
                for k in ("temperature", "current_temperature", "hvac_action", "percentage")
                if ((after or {}).get("attributes") or {}).get(k) is not None
            },
        }
