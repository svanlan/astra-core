"""Structured lighting intent resolution and factual reply rendering."""

import re
import unicodedata
from functools import partial
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from ..providers import Answer
from .client import HomeError
from .models import NAMED_COLORS, Change, Control


INTENT_PROMPT = """Extract one lighting intent as JSON with exactly action, targets, exclude, value.
Use chat for general questions, discussion, hypotheticals or quoted commands.
Use clarify for a room or light name in reply to a clarification. Copy complete target names
from the message. Use ALL for all lights and PREVIOUS for it/them. Only exclude what follows
the user's explicit exception. Use value for the requested percent, signed relative percentage
points, RGB color, white tone, or Kelvin. Otherwise use an empty string.
No device list is supplied. Use only the following action names and these example formats:
Turn on the porch lights -> {"action":"on","targets":["porch"],"exclude":[],"value":""}
Switch off Morgan's study -> {"action":"off","targets":["Morgan's study"],"exclude":[],"value":""}
Make the garage red -> {"action":"color","targets":["garage"],"exclude":[],"value":"red"}
Dim the office to 15% -> {"action":"brightness","targets":["office"],"exclude":[],"value":"15"}
Set the nursery to cool white -> {"action":"temperature","targets":["nursery"],"exclude":[],"value":"cool white"}
Which lights are on -> {"action":"status_on","targets":["ALL"],"exclude":[],"value":""}
Turn all lights off except the attic -> {"action":"off","targets":["ALL"],"exclude":["attic"],"value":""}
Make them brighter -> {"action":"adjust","targets":["PREVIOUS"],"exclude":[],"value":"10"}
Make them a little dimmer -> {"action":"adjust","targets":["PREVIOUS"],"exclude":[],"value":"-10"}
How big is Jupiter -> {"action":"chat","targets":[],"exclude":[],"value":""}
The back porch lamp -> {"action":"clarify","targets":["back porch lamp"],"exclude":[],"value":""}
"""


EXCLUSION = re.compile(r"\b(?:except(?: for)?|excluding|but not|apart from)\s+(.+)$")


class ModelIntent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["chat", "areas", "status", "status_on", "clarify", "on", "off", "toggle",
                    "brightness", "adjust", "color", "temperature"]
    targets: list[str] = Field(max_length=12)
    exclude: list[str] = Field(max_length=12)
    value: str = Field(max_length=100)

    def validated(self, utterance):
        action, value = self.action, self.value.lower().strip()
        if action == "chat":
            return Intent(request="chat")
        source = spoken_name(utterance)
        scope = {"ALL": "all", "PREVIOUS": "previous"}.get(
            self.targets[0] if len(self.targets) == 1 else "", "targets")
        arguments = {"scope": scope, "targets": self.targets if scope == "targets" else [],
                     "exclude": self.exclude if EXCLUSION.search(source) else []}
        if action in ("areas", "clarify", "status", "status_on"):
            return Intent(request="status" if action == "status_on" else action,
                          only_on=action == "status_on", **arguments)

        if (re.search(r"\b(?:dont|do not|never|what if|how (?:do|would|to)|for example|"
                      r"if i|if we|in theory)\b", source) or '"' in utterance):
            return Intent(request="chat")
        parameters = {"action": action}
        if action in ("on", "off"):
            reverse = "off" if action == "on" else "on"
            if re.search(r"\b" + reverse + r"\b", source):
                raise ValueError("The requested power state is unclear.")
        if action in ("brightness", "adjust", "temperature"):
            match = re.fullmatch(r"([+-]?\d+)\s*(?:%|percent|k|kelvin)?", value)
            if match:
                amount = int(match[1])
                if (action != "adjust" or abs(amount) != 10) and not re.search(
                        r"(?<!\d)" + str(abs(amount)) + r"(?!\d)", utterance):
                    raise ValueError("The requested value was not grounded in the message.")
                if action == "adjust":
                    darker = re.search(r"\b(dimmer|lower|less|decrease|reduce|down|dim)\b", source)
                    brighter = re.search(r"\b(brighter|higher|more|increase|raise|up|brighten)\b", source)
                    if (not darker and not brighter) or (darker and brighter):
                        raise ValueError("The requested direction is unclear.")
                    amount = -abs(amount) if darker else abs(amount)
                parameter = {"brightness": "brightness", "adjust": "delta", "temperature": "kelvin"}[action]
                parameters[parameter] = amount
            elif action == "temperature" and mentioned(value, source):
                parameters["white_tone"] = value
            else:
                raise ValueError("The lighting value is invalid.")
        elif action == "color":
            if value in NAMED_COLORS and mentioned(value, source):
                parameters["color"] = value
            else:
                rgb = re.fullmatch(r"rgb\s*\((\d+),\s*(\d+),\s*(\d+)\)", value)
                hs = re.fullmatch(r"hs\s*\((\d+(?:\.\d+)?),\s*(\d+(?:\.\d+)?)\)", value)
                if rgb and mentioned(value, source):
                    parameters["rgb"] = tuple(map(int, rgb.groups()))
                elif hs and mentioned(value, source):
                    parameters["hs"] = tuple(map(float, hs.groups()))
                else:
                    raise ValueError("The requested color was not grounded in the message.")
        return Intent(request="change", change=Change.model_validate(parameters), **arguments)


class Intent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request: Literal["chat", "status", "areas", "change", "clarify"]
    scope: Literal["targets", "all", "previous"] = "targets"
    targets: list[str] = Field(default_factory=list, max_length=12)
    exclude: list[str] = Field(default_factory=list, max_length=12)
    only_on: bool = False
    count_only: bool = False
    change: Change | None = None

    @model_validator(mode="after")
    def validate(self):
        if (self.request == "change") != (self.change is not None):
            raise ValueError("Only a lighting change can have command parameters.")
        if self.count_only and self.request != "status":
            raise ValueError("Only a lighting status request can ask for a count.")
        if any(not value.strip() or len(value) > 160 for value in (*self.targets, *self.exclude)):
            raise ValueError("Invalid lighting target.")
        if self.scope != "targets" and self.targets:
            raise ValueError("Name targets only with targets scope.")
        return self


def spoken_name(value):
    value = unicodedata.normalize("NFKC", value).casefold().replace("'", "").replace("’", "")
    return " ".join(re.findall(r"[^\W_]+", value))


def variants(value):
    name = spoken_name(value)
    simplified = re.sub(r"^the\s+", "", name)
    simplified = re.sub(r"\s+(lights?|bulbs?)$", "", simplified)
    return {name, simplified} - {""}


def mentioned(phrase, source):
    return any(f" {name} " in f" {source} " for name in variants(phrase))


def result_text(result):
    responses = []
    for status, label in (
        ("confirmed", "Home Assistant confirmed the requested state for"),
        ("unconfirmed", "Home Assistant accepted the command but I couldn't verify the state for"),
        ("unknown", "I couldn't tell whether Home Assistant applied the command to"),
        ("failed", "I couldn't apply the command to"),
    ):
        items = [item for item in result.results if item.status == status]
        if items:
            names = ", ".join(item.name for item in items[:8])
            if len(items) > 8:
                names += f" and {len(items) - 8} more"
            reasons = " ".join(dict.fromkeys(item.message for item in items)) if status in ("failed", "unknown") else ""
            responses.append(f"{label} {names}. {reasons}".strip())
    return " ".join(responses)


class LightingTools:
    def __init__(self, lighting):
        self.lighting = lighting
        self.guard = None

    def for_turn(self, text, previous, terminal, request_id):
        async def apply(adapter):
            planner = getattr(adapter, "lighting_intent", None)
            if planner is None:
                return None
            planned = await planner(INTENT_PROMPT, text, ModelIntent.model_json_schema())
            try:
                intent = ModelIntent.model_validate_json(planned.text).validated(text)
            except (ValidationError, ValueError):
                async def invalid():
                    return Answer("The model did not return a valid lighting intent. Please restate the request.",
                                  planned.provider, planned.model, planned.input_tokens, planned.output_tokens)
                return invalid
            if intent.request == "chat":
                return None
            if intent.request == "clarify" and not previous.get("pending"):
                return None
            return partial(self.execute, intent, text, previous, terminal, request_id, planned)
        return apply

    def choices(self):
        lights = self.lighting.lights()
        candidates = []

        def group(area_id):
            return {entity for entity, light in lights.items() if light.area_id == area_id}

        def reference(value):
            return group(value[5:]) if value.startswith("area:") else {value} & lights.keys()

        for entity, light in lights.items():
            names = set().union(*(variants(name) for name in (light.name, entity, *light.aliases)))
            candidates.append((names, light.name, {entity}))
        for area_id, area in self.lighting.areas.items():
            matches = group(area_id)
            if matches:
                aliases = area.get("aliases") or []
                aliases = [alias for alias in aliases if isinstance(alias, str)] if isinstance(aliases, list) else []
                names = set().union(*(variants(name) for name in (area_id, area["name"], *aliases)))
                candidates.append((names, area["name"], matches))
        for alias, target in self.lighting.config.aliases.items():
            if matches := reference(target):
                candidates.append((variants(alias), alias, matches))
        for zone, members in self.lighting.config.zones.items():
            if matches := set().union(*(reference(target) for target in members)):
                candidates.append((variants(zone), zone, matches))
        return lights, candidates

    @staticmethod
    def resolve(phrases, candidates, source):
        entities = set()
        for phrase in phrases:
            if not mentioned(phrase, source):
                return set(), "Which permitted light or room did you mean?"
            names = variants(phrase)
            # Preserve modifiers in the user's utterance when a small model emits only "bedroom".
            longer = {alias for aliases, _, _ in candidates for alias in aliases
                      if any(alias != name and mentioned(name, alias) for name in names)
                      and mentioned(alias, source)}
            if longer:
                length = max(len(name.split()) for name in longer)
                names = {name for name in longer if len(name.split()) == length}
            matches = {frozenset(ids): label for aliases, label, ids in candidates if names & aliases}
            if len(matches) > 1:
                labels = list(dict.fromkeys(matches.values()))[:5]
                if len(labels) == 1:
                    return set(), f"More than one light matches {labels[0]}. Please specify its room or entity name."
                return set(), f"Did you mean {' or '.join(labels)}?"
            if not matches:
                return set(), f"I couldn't match {phrase} to a permitted light, room, or zone."
            entities.update(next(iter(matches)))
        return entities, ""

    async def execute(self, intent, text, previous, terminal, request_id, planned, *, assigned_room=False):
        def answer(message, targets=(), pending=None):
            return Answer(message, planned.provider, planned.model, planned.input_tokens, planned.output_tokens,
                          {"targets": sorted(targets), "pending": pending})

        try:
            await self.lighting.refresh()
            lights, candidates = self.choices()
            if not lights:
                return answer("No permitted lights are configured or currently present in Home Assistant.")
            source = spoken_name(text)
            if intent.request == "areas":
                rooms = sorted({light.area_name for light in lights.values() if light.area_name})
                return answer("Permitted lighting areas: " + ", ".join(rooms[:40]) + "." if rooms
                              else "The permitted lights have no Home Assistant area assignments.")
            pending = previous.get("pending")
            if intent.request == "clarify" or (pending and intent.request == "chat"):
                if not pending:
                    return None
                intent = Intent.model_validate({**pending, "scope": "targets",
                                               "targets": intent.targets or [text], "exclude": []})
            elif intent.request == "chat":
                return None

            if assigned_room:
                room = intent.targets[0].casefold()
                matches = [light for light in lights.values() if light.area_name and light.area_name.casefold() == room]
                if not matches or len({light.area_id for light in matches}) != 1 or not matches[0].area_id:
                    return answer("Which permitted room should I use?")
                targets, error = {light.entity_id for light in matches}, ""
            elif intent.scope == "all":
                target_phrase = re.split(r"\b(?:except(?: for)?|excluding|but not|apart from)\b", source)[0].strip()
                explicit_all = re.search(r"\b(?:all (?:of )?(?:the )?|every )(?:light|lights|bulb|bulbs)\b", target_phrase)
                mentioned_specific = any(mentioned(name, target_phrase) for names, _, _ in candidates
                                         for name in names if name not in {"light", "lights", "bulb", "bulbs"})
                if intent.request == "change" and (not explicit_all or mentioned_specific):
                    return answer("Which permitted lights or room should I change?")
                targets, error = set(lights), ""
            elif intent.scope == "previous":
                if not re.search(r"\b(them|it|those|same|again|brighter|dimmer)\b", source):
                    return answer("Which lights should I change?")
                targets, error = set(previous.get("targets", [])) & lights.keys(), ""
            else:
                targets, error = self.resolve(intent.targets, candidates, source)

            exclusion = EXCLUSION.search(source)
            if exclusion and not intent.exclude:
                return answer("Which lights should I leave unchanged?")
            if intent.exclude:
                if exclusion is None:
                    return answer("Which lights should I leave unchanged?")
                excluded, exclusion_error = self.resolve(intent.exclude, candidates, exclusion.group(1))
                # A model must not silently drop one member of an explicit exclusion list.
                remainder = exclusion.group(1)
                for name in intent.exclude:
                    for variant in sorted(variants(name), key=len, reverse=True):
                        remainder = re.sub(r"\b" + re.escape(variant) + r"\b", " ", remainder)
                if exclusion_error or re.sub(r"\b(?:the|and|or|light|lights|bulbs?)\b", "", remainder).strip():
                    return answer("I couldn't resolve every exclusion. Which lights should I leave unchanged?")
                targets -= excluded

            if error or not targets:
                retry = intent.model_dump(exclude_none=True) if intent.request == "change" and not intent.exclude else None
                return answer(error or "Which permitted light or room should I use?", pending=retry)

            if intent.request == "status":
                selected = [lights[entity] for entity in sorted(targets)]
                if intent.only_on:
                    selected = [light for light in selected if light.state == "on"]
                if intent.count_only:
                    count = sum(light.available and light.state == "on" for light in selected)
                    unknown = sum(not lights[entity].available for entity in targets)
                    message = "One light is on." if count == 1 else f"{count} lights are on."
                    if unknown:
                        message += " One light is unavailable." if unknown == 1 else f" {unknown} lights are unavailable."
                    return answer(message, targets)
                states = [f"{light.name} is {light.state if light.available else 'unavailable'}"
                          for light in selected[:25]]
                if len(selected) > 25:
                    states.append(f"{len(selected) - 25} more lights")
                return answer(". ".join(states) + "." if states else "No lights in that selection are on.", targets)

            if len(targets) > 128:
                return answer("Select at most 128 lights per command.")
            command = Control(request_id=request_id, change=intent.change, entities=sorted(targets))
            if self.guard is not None:
                confirmation = await self.guard(terminal, request_id, command)
                if confirmation:
                    reply = answer(confirmation["confirmation"]["message"])
                    reply.tool = confirmation
                    return reply
            result = await self.lighting.control(terminal, command)
            reply = answer(result_text(result), [item.entity_id for item in result.results if item.accepted is not False])
            reply.tool = {'name': 'lighting', 'status': result.status,
                          'verification': result.model_dump(mode='json')}
            return reply
        except HomeError as error:
            return answer(error.message)
