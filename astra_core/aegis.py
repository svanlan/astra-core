"""Read-only discovery and a deterministic policy for explicitly enrolled recovery adapters."""
import asyncio
from collections import Counter, deque
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import StrEnum
import time
import re
from typing import Protocol


class Authority(StrEnum):
    OBSERVE = "observe"
    DIAGNOSE = "diagnose"
    AUTO_RECOVER = "auto-recover"
    APPROVAL_REQUIRED = "approval required"
    DENIED = "denied"


class Adapter(Protocol):
    async def status(self) -> str: ...
    async def start(self) -> None: ...
    async def verify(self) -> bool: ...


@dataclass(frozen=True)
class Target:
    adapter: Adapter
    authority: Authority = Authority.OBSERVE
    dependencies: tuple[str, ...] = ()
    maintenance: bool = False


class Recovery:
    """One bounded, allowlisted start per target per cooldown. Off by default."""

    def __init__(self, targets, *, enabled=False, cooldown=120, clock=time.monotonic):
        self.targets = dict(targets)
        self.enabled = enabled
        self.cooldown = cooldown
        self.clock = clock
        self.attempted = {}
        self.inflight = set()
        self.audit = deque(maxlen=128)

    def record(self, target, operation, actor, result):
        policy = self.targets[target].authority if target in self.targets else Authority.DENIED
        self.audit.appendleft({"target": target if target in self.targets else "unregistered",
                               "operation": "start" if operation == "start" else "unsupported",
                               "actor": actor if actor in {"operator", "scheduler", "simulation"} else "unknown",
                               "policy": policy, "result": result,
                               "time": datetime.now(timezone.utc).isoformat()})
        return result

    async def recover(self, target, operation, *, actor):
        entry = self.targets.get(target)
        def done(result):
            return self.record(target, operation, actor, result)

        if not self.enabled or entry is None or operation != "start":
            return done("denied")
        if entry.authority == Authority.APPROVAL_REQUIRED:
            return done("approval required")
        if entry.authority != Authority.AUTO_RECOVER:
            return done("denied")
        if entry.maintenance:
            return done("under maintenance")
        now = self.clock()
        if target in self.inflight or now - self.attempted.get(target, float("-inf")) < self.cooldown:
            return done("cooldown")
        self.inflight.add(target)
        try:
            async with asyncio.timeout(12):
                if await entry.adapter.status() != "stopped":
                    return done("not an approved stopped state")
                for dependency in entry.dependencies:
                    parent = self.targets.get(dependency)
                    if not parent or parent.maintenance or not await parent.adapter.verify():
                        return done("dependency unavailable")
                self.attempted[target] = self.clock()
                await entry.adapter.start()
                return done("verified" if await entry.adapter.verify() else "verification failed")
        except asyncio.CancelledError:
            done("cancelled")
            raise
        except Exception:
            return done("diagnostic or operation failed")
        finally:
            self.inflight.discard(target)


class HomeDiscovery:
    """Use the existing HA connection and publish only approved device fields."""
    SUPPORTED = {"light", "switch", "sensor", "binary_sensor", "camera", "climate", "media_player"}
    NUMERIC = {"brightness", "color_temp_kelvin", "current_temperature", "temperature",
               "target_temp_low", "target_temp_high", "volume_level"}
    TEXT = {"unit_of_measurement", "device_class", "hvac_action", "color_mode"}

    def __init__(self, lighting):
        self.lighting = lighting
        self.valid_until = float("-inf")
        self.value = {"status": "unknown"}
        self.lock = asyncio.Lock()
        self.states = {}
        self.changed = {}
        if hasattr(lighting, "state_observers"):
            lighting.state_observers.append(self.event)

    def event(self, data):
        entity = data.get("entity_id")
        if not isinstance(entity, str) or entity.split(".", 1)[0] not in self.SUPPORTED or "new_state" not in data:
            return
        row = data["new_state"]
        if row is None:
            self.states.pop(entity, None)
        elif isinstance(row, dict) and row.get("entity_id") == entity and isinstance(row.get("state"), str):
            self.states[entity] = row
        else:
            return
        if self.lock.locked():
            self.changed[entity] = row

    def result(self):
        if not self.value.get("checked"):
            return self.value
        registry = self.lighting.entities
        allowed = set(self.lighting.lights()) if hasattr(self.lighting, "lights") else set()
        entities = []
        for entry, row in self.states.items():
            metadata = registry.get(entry, {})
            device = self.lighting.devices.get(metadata.get("device_id"), {})
            if metadata.get("disabled_by") or metadata.get("hidden_by") or device.get("disabled_by"):
                continue
            domain = entry.split(".", 1)[0]
            attrs = row.get("attributes")
            attrs = attrs if isinstance(attrs, dict) else {}
            area = self.lighting.areas.get(metadata.get("area_id") or device.get("area_id"), {})
            state = row["state"][:120]
            # Sensor text may contain personal content; restrict it to numeric and known categorical states.
            if domain == "sensor" and state not in {"unavailable", "unknown", "on", "off", "idle", "active", "clear", "detected", "open", "closed"}:
                try:
                    float(state)
                except ValueError:
                    state = "text value"
            entities.append({"id": entry, "domain": domain, "state": state,
                             "available": state not in {"unknown", "unavailable"},
                             "name": str(metadata.get("name") or attrs.get("friendly_name") or device.get("name_by_user") or entry)[:120],
                             "room": area.get("name"), "power_control": entry in allowed and state in {"on", "off"},
                             "attributes": {key: value for key, value in attrs.items()
                                            if (key in self.NUMERIC and type(value) in (int, float) and -1e10 <= value <= 1e10)
                                            or (key in self.TEXT and isinstance(value, str) and len(value) <= 40)}})
        return {**self.value, "live": bool(getattr(self.lighting, "live", False)),
                "entity_states": sorted(entities, key=lambda item: (item["room"] or "", item["name"]))}

    async def snapshot(self):
        service = self.lighting
        if not service or not service.config.enabled:
            return {"status": "disabled"}
        if time.monotonic() < self.valid_until or self.lock.locked():
            return self.result()
        async with self.lock:
            self.changed.clear()
            try:
                async with asyncio.timeout(7):
                    _, states = await asyncio.gather(service.registry(), service.client.states())
                registry = service.entities
                inactive = lambda item: bool(item.get("disabled_by"))
                live = {}
                for row in states:
                    if not isinstance(row, dict):
                        continue
                    name = row.get("entity_id")
                    if (isinstance(name, str) and re.fullmatch(r"[a-z0-9_]+\.[a-z0-9_]{1,200}", name)
                            and isinstance(row.get("state"), str) and not inactive(registry.get(name, {}))):
                        live[name] = row
                self.states = {key: value for key, value in live.items() if key.split(".", 1)[0] in self.SUPPORTED}
                for key, row in self.changed.items():
                    if row is None:
                        self.states.pop(key, None)
                    else:
                        self.states[key] = row
                unavailable = sorted(name for name, row in live.items() if row.get("state") == "unavailable")
                self.value = {
                    "status": "connected",
                    "checked": datetime.now(timezone.utc).isoformat(),
                    "devices": len(service.devices), "entities": len(registry.keys() | live.keys()),
                    "areas": [{"name": str(item["name"])[:100]} for item in list(service.areas.values())[:40]],
                    "area_count": len(service.areas),
                    "integrations": sorted({item["platform"] for item in registry.values()
                                            if isinstance(item.get("platform"), str)})[:40],
                    "domains": dict(Counter(name.split(".", 1)[0] for name in live)),
                    "unavailable_count": len(unavailable),
                    "unavailable": unavailable[:24],
                    "unknown_count": sum(row.get("state") == "unknown" for row in live.values()),
                    "disabled_count": sum(inactive(item) for item in registry.values()),
                }
            except Exception:
                self.value = {**self.value, "status": "stale" if self.value.get("checked") else "unavailable"}
            finally:
                self.valid_until = time.monotonic() + 30
            return self.result()
