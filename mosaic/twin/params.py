"""Pydantic input models for the scenario library (05 §3); ranges come from config.twin.scenario.

Only the context-free rules live here (types, ranges, list sizes, unknown keys). Rules that need
the county (a point inside it, a unit of it, an inflow under 20% of the unit) are checked by the
scenario runner and raise ScenarioError, which the API also answers with 422.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from mosaic.config import get_config

_SC = get_config().twin.scenario
_EC = get_config().economic.twin
SiteType = Literal["clinic", "school", "depot", "retail_outlet", "agent_outlet", "tower"]
UnitId = Annotated[str, Field(min_length=1, max_length=16)]


class _Params(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Point(_Params):
    lat: Annotated[float, Field(ge=-90, le=90)]
    lon: Annotated[float, Field(ge=-180, le=180)]


class FacilityPlacement(_Params):
    site_type: SiteType = "clinic"
    points: Annotated[list[Point], Field(min_length=1, max_length=_SC.max_sites)]
    radius_km: Annotated[float, Field(ge=_SC.radius_km[0], le=_SC.radius_km[1])] = 5.0
    condition: Literal["normal", "drought"] = "normal"


class Displacement(_Params):
    affected_units: Annotated[list[UnitId], Field(min_length=1, max_length=64)]
    severity: Annotated[float, Field(ge=_SC.severity[0], le=_SC.severity[1])]
    type: Literal["drought", "flood"]


class EventSurge(_Params):
    unit_id: UnitId
    inflow: Annotated[float, Field(gt=0)]
    weeks: Annotated[int, Field(ge=_SC.surge_weeks[0], le=_SC.surge_weeks[1])]


class RoadChange(_Params):
    unit_a: UnitId
    unit_b: UnitId
    friction_reduction_pct: Annotated[
        float, Field(ge=_SC.friction_reduction_pct[0], le=_SC.friction_reduction_pct[1])
    ]


class NetworkCapacity(_Params):
    growth_pct: Annotated[float, Field(ge=_SC.growth_pct[0], le=_SC.growth_pct[1])]


class EconomicShock(_Params):
    shock: Literal["drought", "flood", "price_supply", "event"]
    severity: Annotated[float, Field(ge=_EC.severity[0], le=_EC.severity[1])] = 1.0
    duration_weeks: Annotated[int, Field(ge=_EC.duration_weeks[0], le=_EC.duration_weeks[1])]
    extra_counties: Annotated[
        list[Annotated[int, Field(ge=1, le=47)]], Field(max_length=_EC.max_extra_counties)
    ] = []


MODELS: dict[str, type[_Params]] = {
    "facility_placement": FacilityPlacement,
    "displacement": Displacement,
    "event_surge": EventSurge,
    "road_change": RoadChange,
    "network_capacity": NetworkCapacity,
    "economic_shock": EconomicShock,
}
