"""Discovery, state reconciliation, and the shared lighting command executor."""

import asyncio
import colorsys
import json
import logging
from collections import OrderedDict, defaultdict
from contextlib import suppress
from time import monotonic

from .client import ENTITY_ID, HomeError
from .models import (NAMED_COLORS, WHITE_TONES, Area, Control, ControlResult, Dashboard,
                     Light, LightResult, normalize)


log = logging.getLogger(__name__)


class Lighting:
    def __init__(self, config, client):
        self.config, self.client = config, client
        self.raw = {}
        self.state_observers = []
        self.entities = {}
        self.devices = {}
        self.areas = {}
        self.floors = {}
        self.status = "loading" if config.enabled else "disabled"
        self.message = ("Waiting for Home Assistant." if config.enabled
                        else "Home Assistant is disabled in Core configuration.")
        self.live = False
        self._last_state = float("-inf")
        self._last_registry = float("-inf")
        self._refresh_after = float("-inf")
        self._state_lock = asyncio.Lock()
        self._registry_lock = asyncio.Lock()
        self._operations = OrderedDict()
        self._monitor = None
        self._event_revision = 0
        self._events = {}
        self._state_changed = asyncio.Event()
        self.camera_activity = None

    async def scene_choices(self):
        self._ready()
        return [{"id":item["entity_id"],"name":item.get("attributes",{}).get("friendly_name",item["entity_id"])}
                for item in await self.client.states() if item.get("entity_id") in self.config.allow_scenes]

    async def activate_scene(self, entity):
        self._ready()
        if entity not in self.config.allow_scenes:
            raise HomeError("scene_forbidden","This scene is not allowlisted.",403)
        path = "/api/states/"+entity
        before = await self.client._rest("GET",path,dict)
        await self.client._rest("POST","/api/services/scene/turn_on",list,json={"entity_id":entity})
        deadline = monotonic()+self.config.confirmation
        while monotonic()<deadline:
            after = await self.client._rest("GET",path,dict)
            if after.get("state") not in (None,"unknown","unavailable") and after.get("state")!=before.get("state"):
                return {"text":"Home Assistant confirmed scene activation. Scene devices have not been individually verified.","confirmed":True}
            await asyncio.sleep(0.25)
        return {"text":"Home Assistant accepted the scene request; activation could not be confirmed.","confirmed":False}

    def start(self):
        if self.config.enabled:
            self._monitor = asyncio.create_task(self.monitor())

    async def close(self):
        if self._monitor is not None:
            self._monitor.cancel()
            with suppress(asyncio.CancelledError):
                await self._monitor
        tasks = [task for _, _, task in self._operations.values() if not task.done()]
        if tasks:
            _, pending = await asyncio.wait(tasks, timeout=5)
            for task in pending:
                task.cancel()
            await asyncio.gather(*pending, return_exceptions=True)
        await self.client.close()

    def _ready(self):
        if not self.config.enabled:
            raise HomeError("ha_disabled", self.message, 409)

    async def registry(self, max_age=90):
        async with self._registry_lock:
            if monotonic() - self._last_registry < max_age:
                return
            bundles = await self.client.registries()
            self.entities = {item["entity_id"]: item for item in bundles["entity"]
                             if isinstance(item.get("entity_id"), str)}
            self.devices = {item["id"]: item for item in bundles["device"]
                            if isinstance(item.get("id"), str)}
            self.areas = {item["area_id"]: item for item in bundles["area"]
                          if isinstance(item.get("area_id"), str) and isinstance(item.get("name"), str)}
            self.floors = {item["floor_id"]: item["name"] for item in bundles.get("floor", [])
                           if isinstance(item.get("floor_id"), str) and isinstance(item.get("name"), str)}
            self._last_registry = monotonic()

    async def refresh(self, age=30, require_registry=True):
        self._ready()
        if age and monotonic() - self._last_state < age and self.status == "connected":
            return
        async with self._state_lock:
            now = monotonic()
            if age and now - self._last_state < age and self.status == "connected":
                return
            if now < self._refresh_after:
                raise HomeError(self.status, self.message)
            try:
                if require_registry:
                    await self.registry()
                revision = self._event_revision
                values = await self.client.states()
                snapshot = {item["entity_id"]: item for item in values if isinstance(item, dict)
                            and isinstance(item.get("entity_id"), str) and ENTITY_ID.fullmatch(item["entity_id"])
                            and isinstance(item.get("state"), str)}
                for entity, (changed, state) in self._events.items():
                    if changed > revision:
                        if state is None:
                            snapshot.pop(entity, None)
                        else:
                            snapshot[entity] = state
                self.raw = snapshot
                self._events.clear()
                self._last_state = monotonic()
                self.status, self.message = "connected", "Connected to Home Assistant."
            except HomeError as error:
                self.status, self.message = error.code, error.message
                self._refresh_after = monotonic() + 5
                raise

    def event(self, message):
        event = message.get("event")
        if not isinstance(event, dict) or event.get("event_type") != "state_changed":
            return
        data = event.get("data")
        if not isinstance(data, dict):
            return
        for observer in self.state_observers:
            observer(data)
        if self.camera_activity:
            self.camera_activity(data)
        entity, state = data.get("entity_id"), data.get("new_state")
        if not isinstance(entity, str) or not ENTITY_ID.fullmatch(entity) or "new_state" not in data:
            return
        if state is None:
            self.raw.pop(entity, None)
        elif isinstance(state, dict) and state.get("entity_id") == entity and isinstance(state.get("state"), str):
            self.raw[entity] = state
        else:
            return
        self._event_revision += 1
        self._events[entity] = self._event_revision, state
        self._state_changed.set()
        self._state_changed = asyncio.Event()

    async def monitor(self):
        delay = 1
        while True:
            try:
                async with self.client.events() as stream:
                    self.live = True
                    # Reconcile changes missed while disconnected.
                    self._last_state = float("-inf")
                    while True:
                        self.event(await self.client.receive(stream))
                        delay = 1
            except HomeError:
                self.live = False
                await asyncio.sleep(delay)
                delay = min(delay * 2, 30)

    def lights(self):
        permitted = {}
        for entity, raw in self.raw.items():
            entry = self.entities.get(entity, {})
            device_id = entry.get("device_id")
            device = self.devices.get(device_id, {}) if isinstance(device_id, str) else {}
            attrs = raw.get("attributes")
            attrs = attrs if isinstance(attrs, dict) else {}
            if (entity in self.config.deny_lights or entry.get("disabled_by") or device.get("disabled_by")
                    or entry.get("hidden_by") or entry.get("platform") in ("group", "light_group")
                    or attrs.get("entity_id")):
                continue
            if device_id and not device:
                continue
            area_id = entry.get("area_id") or device.get("area_id")
            area = self.areas.get(area_id, {}) if isinstance(area_id, str) else {}
            if entity not in self.config.allow_lights and area.get("area_id") not in self.config.allow_areas:
                continue
            permitted[entity] = normalize(raw, entry, area)
        return permitted

    async def dashboard(self):
        if self.config.enabled:
            with suppress(HomeError):
                await self.refresh()
        permit = self.lights()
        groups = defaultdict(list)
        for light in permit.values():
            if light.available or self.config.show_unavailable:
                groups[(light.area_id, light.area_name or "Unassigned")].append(light)
        for area_id, area in self.areas.items():
            groups.setdefault((area_id, area["name"]), [])
        areas = []
        for (area_id, name), lights in groups.items():
            floor_id = self.areas.get(area_id, {}).get("floor_id")
            floor_id = floor_id if isinstance(floor_id, str) and floor_id in self.floors else None
            areas.append(Area(id=area_id, name=name, floor_id=floor_id,
                              floor_name=self.floors.get(floor_id),
                              lights=sorted(lights, key=lambda light: light.name.casefold()),
                              count=len(lights), on=sum(light.state == "on" for light in lights),
                              can_dim=any(light.available and light.can_dim for light in lights)))
        return Dashboard(status=self.status, message=self.message, live=self.live,
                         stale=self.status != "connected",
                         available=sum(light.available for light in permit.values()),
                         on=sum(light.state == "on" for light in permit.values()),
                         areas=sorted(areas, key=lambda area: area.name.casefold()))

    async def light(self, entity):
        if not ENTITY_ID.fullmatch(entity):
            raise HomeError("invalid_light", "Invalid light identifier.", 422)
        await self.refresh()
        light = self.lights().get(entity)
        if light is None:
            raise HomeError("not_permitted", "This light is outside the permitted inventory.", 404)
        return light

    async def control(self, terminal, command: Control):
        key = (terminal, command.request_id)
        signature = command.model_dump_json(exclude={"request_id"})
        now = monotonic()
        for old, (created, _, pending) in list(self._operations.items()):
            if pending.done() and now - created > 600:
                del self._operations[old]
        existing = self._operations.get(key)
        if existing is not None:
            if existing[1] != signature:
                raise HomeError("reused_command", "This request ID belongs to a different lighting command.", 409)
            return await asyncio.shield(existing[2])
        if any(not record[2].done() for record in self._operations.values()):
            raise HomeError("lighting_busy", "Another lighting command is still running.", 409)
        if len(self._operations) >= 256:
            self._operations.popitem(last=False)
        task = asyncio.create_task(self._execute(command))

        def release_rejected(finished):
            # Rejected preflight calls may be retried once connectivity or inventory recovers.
            if not finished.cancelled() and finished.exception() is not None:
                self._operations.pop(key, None)

        task.add_done_callback(release_rejected)
        self._operations[key] = now, signature, task
        return await asyncio.shield(task)

    def reconcile_confirmation(self, terminal, dashboard):
        """Report a late observation for the terminal's latest accepted command."""
        states = {light.entity_id: light for area in dashboard.areas for light in area.lights}
        superseded = set()
        for (owner, request_id), (created, _, task) in reversed(self._operations.items()):
            if monotonic() - created > 60:
                break
            if not task.done() or task.cancelled() or task.exception() is not None:
                if owner == terminal or not task.done():
                    return None
                continue
            result = task.result()
            if owner != terminal:
                superseded.update(item.entity_id for item in result.results if item.accepted is not False)
                continue
            if not result.results or any(item.accepted is not True or item.entity_id in superseded
                                         for item in result.results):
                return None
            if all(item.status == "confirmed" or (item.entity_id in states
                   and matches(states[item.entity_id], item.expected)) for item in result.results):
                return str(request_id)
            return None
        return None

    async def _execute(self, command):
        self._ready()
        await self.refresh(age=0)
        permitted = self.lights()
        if command.entities:
            if any(entity not in permitted for entity in command.entities):
                raise HomeError("not_permitted", "One or more selected lights are outside the permitted inventory.", 403)
            targets = dict.fromkeys(command.entities)
        else:
            targets = {entity: None for entity, light in permitted.items()
                       if command.all_lights or light.area_id == command.area}
        if any(entity not in targets for entity in command.exclude):
            raise HomeError("invalid_exclusion", "Every excluded light must belong to the selected target.", 422)
        for excluded in command.exclude:
            targets.pop(excluded)
        if not targets:
            raise HomeError("empty_target", "No permitted lights match this selection.", 404)
        if len(targets) > 128:
            raise HomeError("too_many_lights", "Select at most 128 lights per command.", 422)

        buckets = defaultdict(list)
        results = {}
        for entity in targets:
            light = permitted[entity]
            try:
                power, options = service_parameters(light, command.change)
                buckets[(power, json.dumps(options, sort_keys=True))].append(entity)
            except HomeError as error:
                results[entity] = LightResult(entity_id=entity, name=light.name, status="failed",
                                              accepted=False, message=error.message, state=light)

        # Bound the command budget even when relative brightness yields many different levels.
        stop_at = monotonic() + self.config.timeout
        for (power, encoded), entities in buckets.items():
            options = json.loads(encoded)
            expected = {"state": "on" if power else "off", **options}
            if monotonic() >= stop_at:
                for entity in entities:
                    results[entity] = LightResult(entity_id=entity, name=permitted[entity].name, status="failed",
                                                  accepted=False, message="Command budget expired before sending.",
                                                  state=permitted[entity])
                continue
            try:
                async with asyncio.timeout_at(stop_at):
                    await self.client.set_light(power, entities, options)
            except (TimeoutError, HomeError) as error:
                code = error.code if isinstance(error, HomeError) else "ha_timeout"
                uncertain = code in {"ha_timeout", "ha_unreachable", "ha_response", "ha_rejected"}
                for entity in entities:
                    results[entity] = LightResult(
                        entity_id=entity, name=permitted[entity].name,
                        status="unknown" if uncertain else "failed", accepted=None if uncertain else False,
                        message=error.message if isinstance(error, HomeError) else "Home Assistant timed out.",
                        state=permitted[entity], expected=expected,
                    )
            else:
                for entity in entities:
                    results[entity] = LightResult(
                        entity_id=entity, name=permitted[entity].name, status="unconfirmed", accepted=True,
                        message="Home Assistant accepted the command, but the requested state was not observed during verification.",
                        expected=expected, state=permitted[entity],
                    )

        await self._confirm(results)
        ordered = [results[entity] for entity in targets]
        confirmed = sum(result.status == "confirmed" for result in ordered)
        accepted = any(result.accepted is not False for result in ordered)
        status = ("confirmed" if confirmed == len(ordered) else "partial" if confirmed
                  or (accepted and any(result.accepted is False for result in ordered))
                  else "unconfirmed" if accepted else "failed")
        return ControlResult(status=status, results=ordered)

    async def _confirm(self, results):
        pending = {entity: result for entity, result in results.items() if result.accepted is True}
        if not pending:
            return

        def observe(states):
            for entity, result in tuple(pending.items()):
                current = states.get(entity)
                if current is not None:
                    result.state = current
                    if matches(current, result.expected):
                        result.status = "confirmed"
                        result.message = "Requested state observed in Home Assistant."
                        del pending[entity]

        # State events are subscribed before dispatch and update raw even while
        # the service call is in flight. Never wait on REST before checking them.
        observe(self.lights())
        if not pending:
            return

        limiter = asyncio.Semaphore(8)

        async def read(entity):
            try:
                async with limiter:
                    original = self.raw.get(entity)
                    raw = await self.client.state(entity)
                    # Prefer any newer event or state snapshot received in flight.
                    if self.raw.get(entity) is not original:
                        return
                    self.raw[entity] = raw
                    self._event_revision += 1
                    self._events[entity] = self._event_revision, raw
                    observe({entity: self.lights().get(entity)})
                    self._state_changed.set()
                    self._state_changed = asyncio.Event()
            except HomeError:
                return

        async def fallback():
            # Give an in-flight event a brief head start, then query only the
            # missing states without blocking the event listener.
            await asyncio.sleep(min(0.35, self.config.confirmation / 4))
            for delay in (0, 0.8, 1.5, 2.5, 3.5, 4.5):
                if not pending:
                    return
                if delay:
                    await asyncio.sleep(delay)
                await asyncio.gather(*(read(entity) for entity in tuple(pending)))

        query = asyncio.create_task(fallback())
        try:
            # Keep listening while bounded per-entity reads reconcile late bridge
            # reports. The dispatch itself is never retried.
            budget = self.config.confirmation + min(self.config.timeout, 10)
            async with asyncio.timeout(budget):
                while pending:
                    signal = self._state_changed
                    observe(self.lights())
                    if not pending:
                        break
                    wake = asyncio.create_task(signal.wait())
                    try:
                        if query.done():
                            await wake
                        else:
                            await asyncio.wait((wake, query), return_when=asyncio.FIRST_COMPLETED)
                    finally:
                        wake.cancel()
                        await asyncio.gather(wake, return_exceptions=True)
        except TimeoutError:
            pass
        finally:
            query.cancel()
            await asyncio.gather(query, return_exceptions=True)
        if pending:
            log.warning("Home Assistant accepted command; confirmation missing for %d target(s); websocket=%s",
                        len(pending), "connected" if self.live else "disconnected")


def service_parameters(light: Light, change):
    if not light.available:
        raise HomeError("light_unavailable", "Light is unavailable.", 409)
    action = change.action
    if action in ("on", "off", "toggle"):
        return action == "on" or (action == "toggle" and light.state == "off"), {}
    if action in ("brightness", "adjust"):
        if change.brightness == 0:
            return False, {}
        if not light.can_dim:
            raise HomeError("unsupported", "Light does not support brightness control.", 422)
        if change.delta is not None:
            current = 0 if light.state == "off" else light.brightness_percent
            if current is None:
                raise HomeError("unknown_brightness", "Current brightness is unavailable.", 409)
            percent = max(0, min(100, current + change.delta))
        else:
            percent = change.brightness
        return (True, {"brightness": max(1, round(percent * 255 / 100))}) if percent else (False, {})
    if action == "color":
        if not light.can_color:
            raise HomeError("unsupported", "Light does not support RGB or HS color.", 422)
        if change.hs is not None:
            return True, {"hs_color": list(change.hs)}
        return True, {"rgb_color": list(change.rgb or NAMED_COLORS[change.color])}
    if not light.can_temperature:
        raise HomeError("unsupported", "Light does not support color temperature.", 422)
    kelvin = change.kelvin or WHITE_TONES[change.white_tone]
    if ((light.min_kelvin is not None and kelvin < light.min_kelvin)
            or (light.max_kelvin is not None and kelvin > light.max_kelvin)):
        if change.kelvin is not None:
            raise HomeError("kelvin_range", "Requested Kelvin is outside the light's advertised range.", 422)
        kelvin = max(light.min_kelvin or kelvin, kelvin)
        kelvin = min(light.max_kelvin or kelvin, kelvin)
    return True, {"color_temp_kelvin": kelvin}


def matches(light, expected):
    if not light.available or light.state != expected["state"]:
        return False
    if "brightness" in expected:
        return light.brightness is not None and abs(light.brightness - expected["brightness"]) <= 3
    if "color_temp_kelvin" in expected:
        return (light.color_temp_kelvin is not None
                and abs(light.color_temp_kelvin - expected["color_temp_kelvin"]) <= 50)
    if "rgb_color" in expected and light.rgb_color is not None:
        if max(abs(a - b) for a, b in zip(light.rgb_color, expected["rgb_color"])) <= 20:
            return True
    if "hs_color" in expected or "rgb_color" in expected:
        actual = light.hs_color
        if actual is None and light.rgb_color is not None:
            h, s, _ = colorsys.rgb_to_hsv(*(value / 255 for value in light.rgb_color))
            actual = h * 360, s * 100
        if actual is None:
            return False
        desired = expected.get("hs_color")
        if desired is None:
            h, s, _ = colorsys.rgb_to_hsv(*(value / 255 for value in expected["rgb_color"]))
            desired = h * 360, s * 100
        hue_error = abs((actual[0] - desired[0] + 180) % 360 - 180)
        return (desired[1] < 8 or hue_error <= 10) and abs(actual[1] - desired[1]) <= 10
    return True
