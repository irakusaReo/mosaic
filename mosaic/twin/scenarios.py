"""Scenario library (05 §3) with guardrails (05 §4). Runtime-safe: numpy, pandas, mesa.

Every result is labelled "Scenario, not prediction", carries p5/p50/p95 bands over seeded
replications, the release IDs and calibration time, and its assumptions. Unit- and site-level
outputs below `twin.min_population_for_any_output` are suppressed. No result ever contains
cohort coordinates: facility placement reports populations and distances only, and echoes the
caller's own pins rounded to 3 dp.
"""

from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from pydantic import ValidationError

from mosaic.config import REPO_ROOT, get_config
from mosaic.twin import economic as eco
from mosaic.twin.geometry import contains, haversine_km, polygons_of
from mosaic.twin.model import AWAY, CohortAgent, CountyTwin, TwinCalibration
from mosaic.twin.params import MODELS

LABEL = "Scenario, not prediction"
LIBRARY = (
    "facility_placement",
    "displacement",
    "event_surge",
    "road_change",
    "network_capacity",
    "economic_shock",
)
COMMON_ASSUMPTIONS = [
    "Agents are cohorts of about 2,000 people built from DP presence releases; "
    "none is a person or SIM.",
    "Movement follows a gravity kernel rescaled to the DP OD outflow of the latest month.",
    "Bands are the 5th and 95th percentiles over seeded replications; they omit model error.",
]


class ScenarioError(ValueError):
    """Invalid or prohibited request; the API answers 422 with this message."""


@dataclass
class ScenarioContext:
    cal: TwinCalibration
    county_name: str
    calibrated_at: str
    release_ids: list[str]
    backtest: dict[str, Any]
    drought: dict[str, Any]
    units: list[dict[str, Any]]  # unit_id, unit_name, urban, population (baseline cohort weight)
    polygons: list[list[np.ndarray]]
    adjacent: set[int]
    county_names: dict[int, str]
    peak_load: dict[str, float]
    network_release_id: str | None
    economy: dict[str, Any] | None = None  # econ_elasticities.json (05 §1b)
    _cache: dict[str, Any] = field(default_factory=dict)

    @property
    def code(self) -> int:
        return self.cal.county_code


@lru_cache(maxsize=10)  # 05 §6: LRU of at most 10 counties
def context_for(county_code: int, data_dir: Path = REPO_ROOT / "data") -> ScenarioContext:
    path = data_dir / "artifacts" / "twin" / f"{county_code}.json"
    if not path.exists():
        raise ScenarioError(f"no twin calibration for county {county_code}")
    doc = json.loads(path.read_text(encoding="utf-8"))
    cal = TwinCalibration.from_dict(doc)
    totals = np.bincount(cal.cohort_unit, weights=cal.cohort_weight, minlength=len(cal.unit_ids))
    units = [
        {
            "unit_id": u["unit_id"],
            "unit_name": u["unit_name"],
            "urban": u["urban"],
            "population": float(t),
        }
        for u, t in zip(doc["units"], totals, strict=True)
    ]
    adm1 = json.loads((data_dir / "geo" / "adm1.geojson").read_text(encoding="utf-8"))
    names = {
        int(f["properties"]["county_code"]): str(f["properties"]["county_name"])
        for f in adm1["features"]
    }
    feat = next(f for f in adm1["features"] if int(f["properties"]["county_code"]) == county_code)
    adj = json.loads((data_dir / "geo" / "county_adjacency.json").read_text(encoding="utf-8"))
    peak, net_id = _latest_peak_load(data_dir / "releases" / "network_weekly")
    return ScenarioContext(
        cal=cal,
        county_name=doc["meta"]["county_name"],
        calibrated_at=doc["meta"]["calibrated_at"],
        release_ids=list(doc["meta"]["release_ids"]),
        backtest=doc["meta"]["backtest"],
        drought=doc["drought"],
        units=units,
        polygons=polygons_of(feat["geometry"]),
        adjacent={int(c) for c in adj["adjacency"].get(str(county_code), [])},
        county_names=names,
        peak_load=peak,
        network_release_id=net_id,
        economy=_economy(data_dir / "artifacts" / "twin" / eco.ELASTICITIES),
    )


@lru_cache(maxsize=2)
def _economy(path: Path) -> dict[str, Any] | None:
    """One shared copy for all county contexts."""
    return dict(json.loads(path.read_text(encoding="utf-8"))) if path.exists() else None


def _latest_peak_load(folder: Path) -> tuple[dict[str, float], str | None]:
    manifests = sorted(folder.glob("*.manifest.json"))
    if not manifests:
        return {}, None
    m = json.loads(manifests[-1].read_text(encoding="utf-8"))
    df = pd.read_parquet(
        folder / f"{m['period_start']}__{m['release_id']}.parquet",
        columns=["unit_id", "peak_load_pct"],
    )
    return dict(zip(df["unit_id"].astype(str), df["peak_load_pct"].astype(float), strict=True)), m[
        "release_id"
    ]


# --- helpers ------------------------------------------------------------------------------


def _seeds() -> list[int]:
    t = get_config().twin
    return [get_config().seed + t.seed_offset + r for r in range(t.replications)]


def _band(values: np.ndarray, floor: float | None = None) -> dict[str, float | None]:
    p5, p50, p95 = (float(np.percentile(values, q)) for q in (5, 50, 95))
    if floor is not None and p50 < floor:
        return {"p5": None, "p50": None, "p95": None}
    return {"p5": round(p5, 1), "p50": round(p50, 1), "p95": round(p95, 1)}


def _floor() -> float:
    return float(get_config().twin.min_population_for_any_output)


def _reason(exc: ValidationError) -> str:
    """Pydantic errors as one readable line: `field: message; field: message`."""
    parts = []
    for e in exc.errors():
        loc = ".".join(str(x) for x in e["loc"]) or "params"
        parts.append(f"{loc}: {e['msg']}")
    return "; ".join(parts)


def _unit(ctx: ScenarioContext, uid: Any, key: str) -> int:
    if uid not in ctx.cal.unit_ids:
        raise ScenarioError(f"{key} {uid!r} is not a release unit of {ctx.county_name}")
    return ctx.cal.unit_ids.index(uid)


def _cum(rows: np.ndarray, out_share: float) -> np.ndarray:
    full = np.hstack([rows, np.full((rows.shape[0], 1), out_share)])
    cum: np.ndarray = np.cumsum(full, axis=1)
    cum[:, -1] = 1.0
    return cum


def _baseline_runs(ctx: ScenarioContext) -> np.ndarray:
    """Unit populations per replication and week, (reps, weeks + 1, units); cached per county."""
    if "baseline" not in ctx._cache:
        weeks = get_config().twin.horizon_weeks
        runs = []
        for seed in _seeds():
            m = CountyTwin(ctx.cal, seed=seed)
            for _ in range(weeks):
                m.step()
            runs.append(m.datacollector.get_model_vars_dataframe()["unit_population"].tolist())
        ctx._cache["baseline"] = np.array(runs, dtype=float)
    out: np.ndarray = ctx._cache["baseline"]
    return out


# --- economic outputs shared by the scenarios (05 §3, ADR 0012) ------------------------------

HIDDEN: dict[str, float | None] = {"p5": None, "p50": None, "p95": None}


def _econ(ctx: ScenarioContext) -> dict[str, Any]:
    if ctx.economy is None:
        raise ScenarioError("the economic elasticities are not built yet (make twin)")
    return ctx.economy


def _unit_rates(ctx: ScenarioContext, keys: list[str]) -> np.ndarray:
    """Weekly transactions per person by unit, for the sum of `keys`, rescaled to the county."""
    act = _econ(ctx)["activity"]
    cols = [act["keys"].index(k) for k in keys]
    rural, urban = (float(sum(act[f"{r}_rate"][c] for c in cols)) for r in ("rural", "urban"))
    rate = np.array([urban if u["urban"] else rural for u in ctx.units])
    pop = np.array([u["population"] for u in ctx.units])
    county = float(sum(act["counties"][str(ctx.code)]["weekly_transactions"][c] for c in cols))
    out: np.ndarray = rate * county / float((rate * pop).sum())
    return out


def _county_rate(ctx: ScenarioContext, code: int) -> float:
    """Mean weekly transactions per person of a county (all categories)."""
    c = _econ(ctx)["activity"]["counties"][str(code)]
    return float(c["weekly_transactions"][0]) / float(c["population"])


def _econ_meta(ctx: ScenarioContext) -> dict[str, Any]:
    cfg = get_config()
    return {
        "notice": cfg.economic.notice,
        "lag_weeks": int(cfg.dp.datasets["mpesa_index_weekly"].lag_weeks or 0),
        "release_ids": list(_econ(ctx)["activity"]["release_ids"]),
    }


def _elasticity(ctx: ScenarioContext, shock: str) -> dict[str, Any]:
    out: dict[str, Any] = _econ(ctx)["events"][shock]
    return out


# --- 1. facility placement ----------------------------------------------------------------


def _facility(ctx: ScenarioContext, params: dict[str, Any]) -> dict[str, Any]:
    sc = get_config().twin.scenario
    pins = []
    for i, p in enumerate(params["points"], 1):
        lat = round(float(p["lat"]), sc.pin_decimals)
        lon = round(float(p["lon"]), sc.pin_decimals)
        if not contains(ctx.polygons, lon, lat):
            raise ScenarioError(f"points: site {i} must lie inside {ctx.county_name}")
        pins.append({"lat": lat, "lon": lon})
    radius = float(params["radius_km"])
    condition = str(params["condition"])
    shares = ctx.cal.drought_share if condition == "drought" else ctx.cal.baseline_share
    pools = [np.flatnonzero(ctx.cal.cohort_unit == i) for i in range(len(ctx.cal.unit_ids))]
    weight = float(ctx.cal.cohort_weight.mean())
    lons = np.array([p["lon"] for p in pins])
    lats = np.array([p["lat"] for p in pins])
    site_type = str(params["site_type"])
    keys = eco.SITE_KEYS[site_type]
    rates = _unit_rates(ctx, keys)
    unit_pop = np.array([u["population"] for u in ctx.units])
    average_unit = float((rates * unit_pop).sum()) / len(unit_pop)  # index 100
    site_pop, combined, gains, activity = [], [], [], []
    for seed in _seeds():
        rng = np.random.default_rng(seed)
        counts = rng.multinomial(ctx.cal.n_agents, shares / shares.sum())
        idx = np.concatenate(
            [rng.choice(pools[i], c) for i, c in enumerate(counts) if c and len(pools[i])]
        )
        d = haversine_km(
            lons[:, None],
            lats[:, None],
            ctx.cal.cohort_x[idx][None, :],
            ctx.cal.cohort_y[idx][None, :],
        )
        within = d <= radius
        site_pop.append(within.sum(axis=1) * weight)
        spend = rates[ctx.cal.cohort_unit[idx]] * weight
        activity.append((within * spend[None, :]).sum(axis=1) / average_unit * 100)
        any_site = within.any(axis=0)
        combined.append(any_site.sum() * weight)
        gains.append(
            [
                (any_site.sum() - np.delete(within, s, axis=0).any(axis=0).sum()) * weight
                for s in range(len(pins))
            ]
        )
    sp, gn, ac = np.array(site_pop), np.array(gains), np.array(activity)
    floor = _floor()
    sites: list[dict[str, Any]] = []
    for s, pin in enumerate(pins):
        band = _band(sp[:, s], floor)
        hidden = band["p50"] is None
        sites.append(
            {
                "site": s + 1,
                "point": pin,
                "population": band,
                "suppressed": hidden,
                "marginal_gain": {"p5": None, "p50": None, "p95": None}
                if hidden
                else _band(gn[:, s], floor),
                "activity_index": dict(HIDDEN) if hidden else _band(ac[:, s]),
            }
        )
    shown = [x for x in sites if not x["suppressed"]]
    best = max(shown, key=lambda x: float(x["population"]["p50"]))["site"] if shown else None
    return {
        "site_type": site_type,
        "condition": condition,
        "radius_km": radius,
        "sites": sites,
        "economic": {
            **_econ_meta(ctx),
            "categories": keys,
            "index_base": f"100 = an average sub-county of {ctx.county_name}",
        },
        "combined": _band(np.array(combined), floor),
        "best_site": best,
        "assumptions": [
            "Cohort positions are resampled with the condition's unit shares (drought: 05 §1.2, "
            f"method {ctx.drought['method']}); distances are great-circle (haversine).",
            "Catchment activity = people in range x a weekly transaction rate for urban or rural "
            "areas, fitted across the 47 counties and rescaled to this county's releases. No "
            "M-PESA data exists below county level, so this is a model estimate. The rate is the "
            "normal one, also in a drought.",
        ],
        "params": {
            "site_type": site_type,
            "points": pins,
            "radius_km": radius,
            "condition": condition,
        },
    }


# --- 2. displacement ----------------------------------------------------------------------


def blocked_kernel(cal: TwinCalibration, affected: set[int]) -> np.ndarray:
    """Kernel for displaced cohorts: affected units are blocked as destinations (05 §3)."""
    rows = cal.rows.copy()
    out = cal.out_share
    full = np.zeros((rows.shape[0], rows.shape[1] + 1))
    for i in range(rows.shape[0]):
        r = rows[i].copy()
        r[list(affected)] = 0.0
        if r.sum() > 0:
            full[i, :-1] = r / r.sum() * (1 - out)
            full[i, -1] = out
        else:
            full[i, -1] = 1.0  # nowhere left in the county: leave it
    cum: np.ndarray = np.cumsum(full, axis=1)
    cum[:, -1] = 1.0
    return cum


def _displacement(ctx: ScenarioContext, params: dict[str, Any]) -> dict[str, Any]:
    affected = {_unit(ctx, u, "affected unit") for u in params["affected_units"]}
    severity = float(params["severity"])
    kind = str(params["type"])
    weeks = get_config().twin.horizon_weeks
    kernel = blocked_kernel(ctx.cal, affected)
    per_rep: list[list[dict[str, float]]] = []
    left: list[list[float]] = []  # last week: displaced people by affected home unit
    for seed in _seeds():
        m = CountyTwin(ctx.cal, seed=seed, displaced_kernel=kernel)
        for a in m.agents:
            if a.home in affected and m.rng.random() < severity:
                a.displaced = True
        rep = []
        for _ in range(weeks):
            m.step()
            dest: dict[str, float] = {}
            for a in m.agents:
                if a.displaced:
                    key = f"C-{a.away_to}" if a.unit == AWAY else ctx.cal.unit_ids[a.unit]
                    dest[key] = dest.get(key, 0.0) + a.weight
            rep.append(dest)
        per_rep.append(rep)
        gone = dict.fromkeys(sorted(affected), 0.0)
        for a in m.agents:
            if a.displaced:
                gone[a.home] += a.weight * (a.unit != a.home)
        left.append([gone[u] for u in sorted(affected)])
    floor = _floor()
    out_weeks = []
    for w in range(weeks):
        keys = sorted({k for rep in per_rep for k in rep[w]})
        dests: list[dict[str, Any]] = []
        hidden: list[float] = []
        for k in keys:
            vals = np.array([rep[w].get(k, 0.0) for rep in per_rep])
            band = _band(vals, floor)
            if band["p50"] is None:
                hidden.append(float(np.median(vals)))
                continue
            is_county = k.startswith("C-")
            code = int(k[2:]) if is_county and k[2:] != "None" else -1
            name = (
                ctx.county_names.get(code, "another county")
                if is_county
                else ctx.units[ctx.cal.unit_ids.index(k)]["unit_name"]
            )
            dests.append(
                {"destination": k, "kind": "county" if is_county else "unit", "name": name, **band}
            )
        dests.sort(key=lambda d: -float(d["p50"] or 0))
        out_weeks.append(
            {
                "week": w + 1,
                "destinations": dests,
                # the hidden remainder is shown only when it is itself above the floor, so a
                # single small destination cannot be read back as total minus shown
                "suppressed_p50": round(sum(hidden), 1) if sum(hidden) >= floor else None,
                "suppressed_destinations": len(hidden),
            }
        )
    return {
        "displacement_type": kind,
        "weeks": out_weeks,
        "economic": _displaced_economy(ctx, sorted(affected), np.array(left), per_rep),
        "assumptions": [
            f"At week 0, {severity:.0%} of cohort weight homed in the affected units is displaced.",
            "Displaced cohorts move by the kernel with affected units blocked; those that "
            "leave the county go to destinations in proportion to its OD row and stay "
            "away over the horizon.",
            "Displaced people keep transacting at the average rate of the areas they left "
            "(ASSUMPTION: releases record the home county, so this cannot be observed). Lost "
            "activity counts only the people who left, not a fall among those who stay; the "
            "Economic shock scenario covers that.",
        ],
        "params": {
            "affected_units": sorted(ctx.cal.unit_ids[i] for i in affected),
            "severity": severity,
            "type": kind,
        },
    }


def _displaced_economy(
    ctx: ScenarioContext, affected: list[int], left: np.ndarray, per_rep: list[Any]
) -> dict[str, Any]:
    """Activity lost at the origins and pressure on the hosts in the last week of the horizon."""
    floor = _floor()
    rates = _unit_rates(ctx, ["total"])
    pop = np.array([u["population"] for u in ctx.units])
    origins = []
    for j, i in enumerate(affected):
        hidden = pop[i] < floor
        lost = np.minimum(left[:, j] / max(pop[i], 1.0), 1.0) * 100
        origins.append(
            {
                "unit_id": ctx.cal.unit_ids[i],
                "unit_name": ctx.units[i]["unit_name"],
                "activity_lost_pct": dict(HIDDEN) if hidden else _band(lost),
                "suppressed": bool(hidden),
            }
        )
    weight = pop[affected]
    guest_rate = float((rates[affected] * weight).sum() / max(float(weight.sum()), 1.0))
    counties = _econ(ctx)["activity"]["counties"]
    hosts = []
    for k in sorted({k for rep in per_rep for k in rep[-1]}):
        arrivals = np.array([rep[-1].get(k, 0.0) for rep in per_rep])
        if k.startswith("C-"):
            if k[2:] not in counties:
                continue
            code = int(k[2:])
            residents, host_rate = float(counties[k[2:]]["population"]), _county_rate(ctx, code)
            kind, name = "county", ctx.county_names.get(code, k)
        else:
            i = ctx.cal.unit_ids.index(k)
            residents, host_rate = float(pop[i]), float(rates[i])
            kind, name = "unit", str(ctx.units[i]["unit_name"])
        # both the guests and the residents must reach the minimum, or arrivals could be read back
        if residents < floor or float(np.median(arrivals)) < floor:
            continue
        share = arrivals / residents * 100
        hosts.append(
            {
                "destination": k,
                "kind": kind,
                "name": name,
                "arrivals_pct": _band(share),
                "added_activity_pct": _band(share * guest_rate / host_rate),
            }
        )
    hosts.sort(key=lambda h: -float(h["added_activity_pct"]["p50"] or 0))
    return {
        **_econ_meta(ctx),
        "week": get_config().twin.horizon_weeks,
        "origins": origins,
        "hosts": hosts,
    }


# --- 3. event surge -----------------------------------------------------------------------


def _surge(ctx: ScenarioContext, params: dict[str, Any]) -> dict[str, Any]:
    sc = get_config().twin.scenario
    u = _unit(ctx, params["unit_id"], "unit_id")
    unit_pop = ctx.units[u]["population"]
    limit = sc.surge_max_inflow_share * unit_pop
    inflow = float(params["inflow"])
    if inflow > limit:
        raise ScenarioError(
            f"inflow must be at most {limit:,.0f} people (20% of the unit population)"
        )
    weeks = int(params["weeks"])
    codes = [c for c in ctx.cal.dest_codes if c in ctx.adjacent]
    probs = np.array(
        [
            p
            for c, p in zip(ctx.cal.dest_codes, ctx.cal.dest_probs, strict=True)
            if c in ctx.adjacent
        ]
    )
    note = (
        "Origins: adjacent counties in proportion to this county's OD row "
        "(ASSUMPTION: OD is symmetric)."
    )
    if not len(codes):
        codes, probs = sorted(ctx.adjacent), np.ones(len(ctx.adjacent))
        note = "Origins: adjacent counties, equal shares (no OD flows to them in the latest month)."
    probs = probs / probs.sum() if len(probs) else probs
    horizon = get_config().twin.horizon_weeks
    k = sc.surge_cohorts
    runs = []
    for seed in _seeds():
        m = CountyTwin(ctx.cal, seed=seed)
        for _ in range(k):
            x, y = m.position_in(u)
            CohortAgent(m, u, x, y, float(inflow) / k, pinned_until=weeks)
        for _ in range(horizon):
            m.step()
        runs.append(m.datacollector.get_model_vars_dataframe()["unit_population"].tolist())
    arr = np.array(runs, dtype=float)[:, 1:, :]  # weeks 1..horizon
    peak = arr.max(axis=1)
    base = _baseline_runs(ctx)[:, 1:, :].max(axis=1)
    floor = _floor()
    units: list[dict[str, Any]] = [
        {
            "unit_id": uid,
            "unit_name": ctx.units[i]["unit_name"],
            "peak": _band(peak[:, i], floor),
            "baseline_peak": _band(base[:, i], floor),
        }
        for i, uid in enumerate(ctx.cal.unit_ids)
    ]
    for row in units:
        row["suppressed"] = row["peak"]["p50"] is None
    return {
        "units": units,
        "origins": [
            {
                "county_code": c,
                "county_name": ctx.county_names.get(c, str(c)),
                "share": round(float(p), 6),
            }
            for c, p in zip(codes, probs, strict=True)
        ],
        "economic": _surge_economy(ctx, u, inflow, weeks, codes, probs),
        "assumptions": [
            note,
            "Uplift = visitors at their home counties' average rate, plus the county-wide response "
            "measured in the injected one-week surge, scaled by the inflow's share of the unit "
            "population against that event's (at most 1.5 times). It rests on one event.",
            f"{k} temporary cohorts stay in the unit for {weeks} week(s), then leave.",
        ],
        "params": {"unit_id": ctx.cal.unit_ids[u], "inflow": float(inflow), "weeks": weeks},
    }


def _surge_economy(
    ctx: ScenarioContext, u: int, inflow: float, weeks: int, codes: list[int], probs: np.ndarray
) -> dict[str, Any]:
    """Expected uplift in the unit's merchant payments and total activity while the event runs."""
    cfg = get_config()
    est, act = _elasticity(ctx, "event"), _econ(ctx)["activity"]
    pop = float(ctx.units[u]["population"])
    reference = eco.mpesa_events()["surge"].inflow_share or 1.0
    severity = min(inflow / max(pop, 1.0) / reference, cfg.economic.twin.severity[1])
    rng = np.random.default_rng([cfg.seed + cfg.economic.twin.seed_offset, ctx.code, u])
    noise = np.zeros(len(act["keys"]))
    change = eco.draw_log_change(est, noise, severity, weeks, weeks, rng).mean(axis=1)
    out = {}
    for key in ("merchant", "total"):
        j = act["keys"].index(key)
        origin = [
            act["counties"][str(c)]["weekly_transactions"][j]
            / act["counties"][str(c)]["population"]
            for c in codes
        ]
        visitor = float(np.dot(origin, probs)) if codes else 0.0
        added = inflow * visitor / (pop * float(_unit_rates(ctx, [key])[u]))
        lift = ((1 + added) * np.exp(change[:, j]) - 1) * 100
        out[f"{key}_uplift_pct"] = dict(HIDDEN) if pop < _floor() else _band(lift)
    return {
        **_econ_meta(ctx),
        **out,
        "weeks": weeks,
        "severity": round(severity, 2),
        "based_on_one_event": bool(est["based_on_one_event"]),
    }


# --- 4. road change -----------------------------------------------------------------------


def _road(ctx: ScenarioContext, params: dict[str, Any]) -> dict[str, Any]:
    a = _unit(ctx, params["unit_a"], "unit_a")
    b = _unit(ctx, params["unit_b"], "unit_b")
    if a == b:
        raise ScenarioError("unit_a and unit_b must be different units")
    pct = float(params["friction_reduction_pct"])
    rows = ctx.cal.rows.copy()
    for i, j in ((a, b), (b, a)):
        within = rows[i].sum() - rows[i, i]
        rows[i, j] /= 1 - pct / 100
        moves = rows[i].sum() - rows[i, i]
        if moves > 0:
            off = np.arange(rows.shape[1]) != i
            rows[i, off] *= within / moves  # re-normalise: same within-county mass
    kernel = _cum(rows, ctx.cal.out_share)
    weeks = get_config().twin.horizon_weeks

    def flows(kern: np.ndarray | None) -> tuple[np.ndarray, np.ndarray]:
        """People homed in A who spend at least one week in B over the horizon (and B in A)."""
        ab, ba, final = [], [], []
        for seed in _seeds():
            m = CountyTwin(ctx.cal, seed=seed, kernel=kern)
            seen_ab: set[int] = set()
            seen_ba: set[int] = set()
            for _ in range(weeks):
                m.step()
                for ag in m.agents:
                    if ag.home == a and ag.unit == b:
                        seen_ab.add(ag.unique_id)
                    elif ag.home == b and ag.unit == a:
                        seen_ba.add(ag.unique_id)
            w = float(ctx.cal.cohort_weight.mean())
            ab.append(len(seen_ab) * w)
            ba.append(len(seen_ba) * w)
            final.append(m.unit_population())
        return np.array([ab, ba]), np.array(final)

    base_f, base_u = flows(None)
    scen_f, scen_u = flows(kernel)
    floor = _floor()
    units = []
    for i, uid in enumerate(ctx.cal.unit_ids):
        hidden = float(np.median(base_u[:, i])) < floor
        units.append(
            {
                "unit_id": uid,
                "unit_name": ctx.units[i]["unit_name"],
                "suppressed": hidden,
                "change": {"p5": None, "p50": None, "p95": None}
                if hidden
                else _band(scen_u[:, i] - base_u[:, i]),
            }
        )
    return {
        "flows": {
            "a_to_b": {"baseline": _band(base_f[0], floor), "scenario": _band(scen_f[0], floor)},
            "b_to_a": {"baseline": _band(base_f[1], floor), "scenario": _band(scen_f[1], floor)},
            "unit": "people who spend at least one week in the other unit over the horizon",
        },
        "units": units,
        "assumptions": [
            f"Gravity between the two units is multiplied by 1 / (1 - {pct:g}%); each row is "
            "re-normalised so the share of within-county moves is unchanged.",
            "Baseline and scenario use the same seeds, so differences are not seed noise.",
        ],
        "params": {
            "unit_a": ctx.cal.unit_ids[a],
            "unit_b": ctx.cal.unit_ids[b],
            "friction_reduction_pct": pct,
        },
    }


# --- 5. network capacity ------------------------------------------------------------------


def _network(ctx: ScenarioContext, params: dict[str, Any]) -> dict[str, Any]:
    sc = get_config().twin.scenario
    growth = float(params["growth_pct"])
    if not ctx.peak_load:
        raise ScenarioError("no network release is published")
    runs = _baseline_runs(ctx)
    start, end = runs[:, 0, :], runs[:, -1, :]
    floor = _floor()
    over = []
    for i, uid in enumerate(ctx.cal.unit_ids):
        load = ctx.peak_load.get(uid)
        if load is None or float(np.median(start[:, i])) < floor:
            continue
        ratio = np.where(start[:, i] > 0, end[:, i] / np.maximum(start[:, i], 1e-9), 1.0)
        proj = load * (1 + growth / 100) * ratio
        band = _band(proj)
        if (band["p50"] or 0) > sc.network_load_threshold_pct:
            over.append(
                {
                    "unit_id": uid,
                    "unit_name": ctx.units[i]["unit_name"],
                    "current_peak_load_pct": round(load, 1),
                    "projected_peak_load_pct": band["p50"],
                    "band": band,
                }
            )
    over.sort(key=lambda x: -x["projected_peak_load_pct"])
    return {
        "threshold_pct": sc.network_load_threshold_pct,
        "units_over_threshold": over,
        "extra_release_ids": [ctx.network_release_id] if ctx.network_release_id else [],
        "assumptions": [
            "Projected peak load = latest network release peak_load x (1 + growth) x the twin's "
            "change in unit population over the horizon.",
        ],
        "params": {"growth_pct": growth},
    }


# --- 6. economic shock (ADR 0012) ------------------------------------------------------------


def _economic_shock(ctx: ScenarioContext, params: dict[str, Any]) -> dict[str, Any]:
    cfg = get_config()
    tw, horizon = cfg.economic.twin, cfg.twin.horizon_weeks
    doc = _econ(ctx)
    act = doc["activity"]
    shock, severity = str(params["shock"]), float(params["severity"])
    duration = int(params["duration_weeks"])
    extra = sorted({int(c) for c in params["extra_counties"]} - {ctx.code})
    est = _elasticity(ctx, shock)
    keys: list[str] = act["keys"]
    cats = keys[1:]
    counties = []
    for code in [ctx.code, *extra]:
        c = act["counties"][str(code)]
        row: dict[str, Any] = {
            "county_code": code,
            "county_name": c["county_name"],
            "suppressed": c["population"] < _floor(),
            "baseline_index": None,
            "weeks": [],
        }
        counties.append(row)
        if row["suppressed"]:
            continue
        row["baseline_index"] = c["baseline_index"][0]
        rng = np.random.default_rng([cfg.seed + tw.seed_offset, code])
        noise = np.array(c["weekly_noise"])
        change = np.exp(eco.draw_log_change(est, noise, severity, duration, horizon, rng))
        level = np.array(c["weekly_transactions"][1:], float)
        mix = change[:, :, 1:] * level
        mix = mix / mix.sum(axis=2, keepdims=True) * 100
        row["baseline_mix"] = {
            k: round(float(v), 1) for k, v in zip(cats, level / level.sum() * 100, strict=True)
        }
        row["weeks"] = [
            {
                "week": w + 1,
                "shock_active": w < duration,
                "total": eco.bands(change[:, w, 0] * 100),
                "categories": {k: eco.bands(change[:, w, j + 1] * 100) for j, k in enumerate(cats)},
                "mix": {k: eco.bands(mix[:, w, j]) for j, k in enumerate(cats)},
            }
            for w in range(horizon)
        ]
    beyond = severity > 1 or duration > int(est["weeks"])
    return {
        **_econ_meta(ctx),
        "shock": shock,
        "index_base": "100 = the county's mean over the last 12 published weeks (no shock)",
        "counties": counties,
        "elasticity": {
            k: est[k]
            for k in (
                "event_type",
                "counties",
                "start_week",
                "weeks",
                "n_counties",
                "based_on_one_event",
                "spread_from",
                "mean_change_pct",
                "spread_pct_points",
            )
        }
        | {"method": doc["method"]["elasticity"], "uncertainty": doc["method"]["uncertainty"]},
        "beyond_history": beyond,
        "replications": tw.draws,
        "own_assumptions": True,
        "assumptions": [
            "Elasticities come only from DP releases during the injected synthetic event, and "
            "describe the published index, not true volume.",
            "The effect grows in proportion to severity on the log scale (ASSUMPTION); 1 means as "
            "strong as the injected event.",
            "The baseline is flat: no season, trend or December rise is added.",
            "Each county is projected on its own; no spill-over between counties is modelled.",
            "Bands are the 5th and 95th percentiles over seeded draws of the between-county "
            "spread and the weekly noise in the releases.",
        ],
        "params": {
            "shock": shock,
            "severity": severity,
            "duration_weeks": duration,
            "extra_counties": extra,
        },
    }


RUNNERS: dict[str, Callable[[ScenarioContext, dict[str, Any]], dict[str, Any]]] = {
    "facility_placement": _facility,
    "displacement": _displacement,
    "event_surge": _surge,
    "road_change": _road,
    "network_capacity": _network,
    "economic_shock": _economic_shock,
}


def params_sha256(kind: str, params: dict[str, Any]) -> str:
    text = json.dumps({"type": kind, "params": params}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode()).hexdigest()


def run_scenario(ctx: ScenarioContext, kind: str, params: dict[str, Any]) -> dict[str, Any]:
    t = get_config().twin
    if kind in t.prohibited_scenario_types:
        raise ScenarioError(f"{kind} is a prohibited use of Mosaic and is refused (10 §A.4)")
    if kind not in RUNNERS:
        raise ScenarioError(f"{kind!r} is not in the scenario library ({', '.join(LIBRARY)})")
    try:
        valid = MODELS[kind].model_validate(params).model_dump()
    except ValidationError as exc:
        raise ScenarioError(_reason(exc)) from exc
    start = time.perf_counter()
    body = RUNNERS[kind](ctx, valid)
    extra_ids = body.pop("extra_release_ids", [])
    # the economic shock runs no agents, so the cohort assumptions do not apply to it
    own = body.pop("own_assumptions", False)
    assumptions = body.pop("assumptions") + ([] if own else COMMON_ASSUMPTIONS)
    econ_ids = body.get("economic", {}).get("release_ids", []) + body.pop("release_ids", [])
    clean = body.pop("params")
    suppressed = '"p50": null' in json.dumps(body)
    notes = ["below minimum population"] if suppressed else []
    return {
        "type": kind,
        "county_code": ctx.code,
        "county_name": ctx.county_name,
        "label": LABEL,
        "params": clean,
        "params_sha256": params_sha256(kind, clean),
        "replications": t.replications,
        "horizon_weeks": t.horizon_weeks,
        **body,
        "assumptions": assumptions,
        "notes": notes,
        "release_ids": econ_ids if own else ctx.release_ids + extra_ids + econ_ids,
        "calibrated_at": ctx.calibrated_at,
        "backtest": ctx.backtest,
        "duration_ms": round((time.perf_counter() - start) * 1000),
    }
