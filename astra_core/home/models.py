"""Normalized lighting state and the operation contract shared by terminals and AI."""

import math
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .client import AREA_ID, ENTITY_ID

Brightness = Annotated[int, Field(strict=True, ge=0, le=100)]
Channel = Annotated[int, Field(strict=True, ge=0, le=255)]
Hue = Annotated[float, Field(ge=0, le=360, allow_inf_nan=False)]
Saturation = Annotated[float, Field(ge=0, le=100, allow_inf_nan=False)]
Kelvin = Annotated[int, Field(strict=True, ge=1000, le=12000)]
LightId = Annotated[str, Field(pattern=ENTITY_ID.pattern.removesuffix(r"\Z") + "$")]
AreaId = Annotated[str, Field(pattern=AREA_ID.pattern.removesuffix(r"\Z") + "$")]

NAMED_COLORS = {
    "red": (255, 0, 0), "orange": (255, 110, 0), "yellow": (255, 215, 0),
    "green": (0, 255, 0), "cyan": (0, 255, 255), "blue": (0, 0, 255),
    "purple": (148, 0, 255), "pink": (255, 60, 145), "white": (255, 255, 255),
}
WHITE_TONES = {"warm white": 2700, "soft white": 3000, "neutral white": 4000,
               "cool white": 5000, "daylight": 6500}
COLOR_MODES = {"hs", "xy", "rgb", "rgbw", "rgbww"}
DIM_MODES = COLOR_MODES | {"brightness", "color_temp", "white"}


class Change(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["on", "off", "toggle", "brightness", "adjust", "color", "temperature"]
    brightness: Brightness | None = None
    delta: Annotated[int, Field(strict=True, ge=-100, le=100)] | None = None
    rgb: tuple[Channel, Channel, Channel] | None = None
    hs: tuple[Hue, Saturation] | None = None
    color: Literal["red", "orange", "yellow", "green", "cyan", "blue", "purple", "pink", "white"] | None = None
    kelvin: Kelvin | None = None
    white_tone: Literal["warm white", "soft white", "neutral white", "cool white", "daylight"] | None = None

    @model_validator(mode="after")
    def shape(self):
        accepted = {"on": (), "off": (), "toggle": (), "brightness": ("brightness",),
                    "adjust": ("delta",), "color": ("rgb", "hs", "color"),
                    "temperature": ("kelvin", "white_tone")}[self.action]
        values = self.model_dump(exclude_none=True, exclude={"action"})
        if any(key not in accepted for key in values) or len(values) != int(bool(accepted)):
            raise ValueError("Provide exactly the setting required by this action.")
        if self.delta == 0:
            raise ValueError("Relative brightness must change by at least one percentage point.")
        return self


class Control(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: Annotated[str, Field(pattern=r"^[0-9a-fA-F-]{36}$")]
    change: Change
    entities: list[LightId] = Field(default_factory=list, max_length=128)
    area: AreaId | None = None
    all_lights: bool = False
    exclude: list[LightId] = Field(default_factory=list, max_length=128)

    @model_validator(mode="after")
    def target(self):
        from uuid import UUID

        self.request_id = str(UUID(self.request_id))
        if sum((bool(self.entities), self.area is not None, self.all_lights)) != 1:
            raise ValueError("Select exactly one entity set, area, or all-lights target.")
        return self


class Light(BaseModel):
    entity_id: str
    name: str
    domain: Literal["light"] = "light"
    area_id: str | None
    area_name: str | None
    state: str
    available: bool
    brightness: int | None
    brightness_percent: int | None
    hs_color: tuple[float, float] | None
    rgb_color: tuple[int, int, int] | None
    color_temp_kelvin: int | None
    min_kelvin: int | None
    max_kelvin: int | None
    color_mode: str | None
    supported_color_modes: list[str]
    last_updated: str | None
    can_dim: bool
    can_color: bool
    can_temperature: bool
    aliases: list[str] = Field(exclude=True)


class Area(BaseModel):
    floor_id: str | None = None
    floor_name: str | None = None
    id: str | None
    name: str
    lights: list[Light]
    count: int
    on: int
    can_dim: bool


class Dashboard(BaseModel):
    status: str
    message: str
    stale: bool
    live: bool
    available: int
    on: int
    areas: list[Area]
    confirmed_request: str | None = None


class LightResult(BaseModel):
    entity_id: str
    name: str
    status: Literal["confirmed", "unconfirmed", "failed", "unknown"]
    accepted: bool | None
    message: str
    expected: dict = Field(default_factory=dict)
    state: Light | None = None


class ControlResult(BaseModel):
    status: Literal["confirmed", "partial", "unconfirmed", "failed"]
    results: list[LightResult]


def number(value, low, high):
    return value if type(value) in (int, float) and low <= value <= high and math.isfinite(value) else None


def array(value, ranges):
    if isinstance(value, list) and len(value) == len(ranges):
        items = [number(item, *limits) for item, limits in zip(value, ranges)]
        if all(item is not None for item in items):
            return items
    return None


def normalize(raw, entry, area):
    attributes = raw.get("attributes")
    attributes = attributes if isinstance(attributes, dict) else {}
    modes = attributes.get("supported_color_modes")
    modes = [mode for mode in modes if isinstance(mode, str)] if isinstance(modes, list) else []
    brightness = number(attributes.get("brightness"), 0, 255)
    rgb = array(attributes.get("rgb_color"), [(0, 255)] * 3)
    state = str(raw.get("state", "unknown"))
    friendly_name = next((value for value in (attributes.get("friendly_name"), entry.get("name"),
                                              entry.get("original_name"))
                          if isinstance(value, str) and value.strip()), raw["entity_id"])
    temperature = number(attributes.get("color_temp_kelvin"), 1000, 12000)
    minimum = number(attributes.get("min_color_temp_kelvin"), 1000, 12000)
    maximum = number(attributes.get("max_color_temp_kelvin"), 1000, 12000)
    aliases = entry.get("aliases")
    return Light(
        entity_id=raw["entity_id"], name=friendly_name[:160], area_id=area.get("area_id"),
        area_name=area.get("name"), state=state, available=state in ("on", "off"),
        brightness=int(brightness) if brightness is not None else None,
        brightness_percent=round(brightness * 100 / 255) if brightness is not None else None,
        rgb_color=tuple(map(int, rgb)) if rgb else None,
        hs_color=array(attributes.get("hs_color"), [(0, 360), (0, 100)]),
        color_temp_kelvin=int(temperature) if temperature is not None else None,
        min_kelvin=int(minimum) if minimum is not None else None,
        max_kelvin=int(maximum) if maximum is not None else None,
        color_mode=attributes.get("color_mode") if isinstance(attributes.get("color_mode"), str) else None,
        last_updated=raw.get("last_updated") if isinstance(raw.get("last_updated"), str) else None,
        supported_color_modes=modes, can_dim=bool(DIM_MODES.intersection(modes)),
        can_color=bool(COLOR_MODES.intersection(modes)), can_temperature="color_temp" in modes,
        aliases=[alias for alias in aliases if isinstance(alias, str)] if isinstance(aliases, list) else [],
    )
