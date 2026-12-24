"""05 §3-4, §6: scenario library, guardrails, determinism and performance."""

from __future__ import annotations

import json
import time
import tracemalloc
from typing import Any

import pytest

from mosaic.config import get_config
from mosaic.twin.scenarios import ScenarioError, context_for, run_scenario

CFG = get_config().twin
TURKANA, NAIROBI = 23, 47
# test pins inside Turkana (arbitrary points, 3 dp)
LODWAR = {"lat": 3.119, "lon": 35.597}
KAKUMA = {"lat": 3.712, "lon": 34.861}
LOKICHAR = {"lat": 2.381, "lon": 35.649}


def _run(code: int, kind: str, params: dict[str, Any], **kw: Any) -> dict[str, Any]:
    return run_scenario(context_for(code), kind, params, **kw)


def _units(code: int) -> list[dict[str, Any]]:
    return context_for(code).units


# --- guardrails (05 §4) -----------------------------------------------------------------


@pytest.mark.parametrize("kind", CFG.prohibited_scenario_types)
def test_prohibited_types_are_refused_with_the_reason(kind: str) -> None:
    with pytest.raises(ScenarioError, match="prohibited"):
        _run(TURKANA, kind, {})


def test_unknown_types_are_refused() -> None:
    with pytest.raises(ScenarioError, match="not in the scenario library"):
        _run(TURKANA, "evacuation_route", {})


@pytest.mark.parametrize(
    ("params", "match"),
    [
        ({"points": [], "radius_km": 5, "condition": "normal"}, "points"),
        ({"points": [LODWAR] * 4, "radius_km": 5, "condition": "normal"}, "points"),
        (
            {"points": [{"lat": -1.286, "lon": 36.817}], "radius_km": 5, "condition": "normal"},
            "inside",
        ),
        ({"points": [LODWAR], "radius_km": 0.5, "condition": "normal"}, "radius_km"),
        ({"points": [LODWAR], "radius_km": 51, "condition": "normal"}, "radius_km"),
        ({"points": [LODWAR], "radius_km": 5, "condition": "flood"}, "condition"),
        ({"points": [LODWAR], "radius_km": 5, "condition": "normal", "extra": 1}, "extra"),
    ],
)
def test_facility_inputs_are_validated(params: dict[str, Any], match: str) -> None:
    with pytest.raises(ScenarioError, match=match):
        _run(TURKANA, "facility_placement", params)


def test_every_result_is_labelled_and_sourced() -> None:
    r = _run(
        TURKANA, "facility_placement", {"points": [LODWAR], "radius_km": 10, "condition": "normal"}
    )
    assert r["label"] == "Scenario, not prediction"
    assert r["release_ids"] and r["calibrated_at"] and r["assumptions"]
    assert r["backtest"]["ref"].endswith("backtest.json")


# --- facility placement (T2) ------------------------------------------------------------


def test_facility_reports_populations_and_distances_only_with_pins_at_3dp() -> None:
    pin = {"lat": 3.1191234, "lon": 35.5971234}
    r = _run(
        TURKANA,
        "facility_placement",
        {"points": [pin, KAKUMA], "radius_km": 40, "condition": "normal"},
    )
    text = json.dumps(r)
    assert '"x"' not in text and '"y"' not in text and '"cohorts"' not in text
    assert r["sites"][0]["point"] == {"lat": 3.119, "lon": 35.597}
    for site in r["sites"]:
        assert set(site) <= {
            "site",
            "point",
            "population",
            "suppressed",
            "marginal_gain",
            "activity_index",
        }
        pop = site["population"]
        if not site["suppressed"]:
            assert pop["p5"] <= pop["p50"] <= pop["p95"]
    assert r["combined"]["p50"] >= max(s["population"]["p50"] or 0 for s in r["sites"])
    assert r["best_site"] in (1, 2)


def test_small_site_populations_are_suppressed() -> None:
    r = _run(
        TURKANA, "facility_placement", {"points": [LOKICHAR], "radius_km": 1, "condition": "normal"}
    )
    site = r["sites"][0]
    assert site["suppressed"] is True
    assert site["population"] == {"p5": None, "p50": None, "p95": None}
    assert "below minimum population" in r["notes"]


def test_drought_condition_changes_coverage_and_is_deterministic() -> None:
    p = {"points": [LODWAR, KAKUMA, LOKICHAR], "radius_km": 40}
    normal = _run(TURKANA, "facility_placement", {**p, "condition": "normal"})
    drought = _run(TURKANA, "facility_placement", {**p, "condition": "drought"})
    again = _run(TURKANA, "facility_placement", {**p, "condition": "drought"})
    assert drought == {**again, "duration_ms": drought["duration_ms"]}
    assert [s["population"] for s in normal["sites"]] != [s["population"] for s in drought["sites"]]


# --- displacement (T3) ------------------------------------------------------------------


def test_displacement_outflows_by_destination_with_bands() -> None:
    units = _units(TURKANA)
    affected = [u["unit_id"] for u in units[:2]]
    r = _run(
        TURKANA, "displacement", {"affected_units": affected, "severity": 0.12, "type": "drought"}
    )
    assert r["type"] == "displacement" and r["displacement_type"] == "drought"
    assert len(r["weeks"]) == CFG.horizon_weeks
    dests = {d["destination"] for w in r["weeks"] for d in w["destinations"]}
    assert not dests & set(affected)
    displaced = sum(u["population"] for u in units if u["unit_id"] in affected) * 0.12
    for w in r["weeks"]:
        rest = w["suppressed_p50"]
        assert rest is None or rest >= CFG.min_population_for_any_output
        total = sum(d["p50"] or 0 for d in w["destinations"]) + (rest or 0)
        assert total <= displaced * 1.5
        for d in w["destinations"]:
            assert d["p50"] is None or d["p50"] >= CFG.min_population_for_any_output


@pytest.mark.parametrize(
    "params",
    [
        {"affected_units": [], "severity": 0.1, "type": "drought"},
        {"affected_units": ["U-000"], "severity": 0.1, "type": "drought"},  # Mombasa unit
        {"affected_units": ["U-122"], "severity": 0.6, "type": "drought"},
        {"affected_units": ["U-122"], "severity": 0.1, "type": "earthquake"},
    ],
)
def test_displacement_inputs_are_validated(params: dict[str, Any]) -> None:
    with pytest.raises(ScenarioError):
        _run(TURKANA, "displacement", params)


# --- surge, road change, network capacity (T4) ------------------------------------------


def test_event_surge_raises_the_unit_peak() -> None:
    # Uplift over the twin's own baseline on the same seeds. A unit's peak is a maximum over 8
    # noisy weeks and the visitors stay for 2, so one unit's uplift moves with every DP redraw
    # (0.5 to 0.9 of the inflow); the mean over the five largest units is stable.
    uplift = []
    for unit in sorted(_units(NAIROBI), key=lambda u: -u["population"])[:5]:
        inflow = round(unit["population"] * 0.1)
        p = {"unit_id": unit["unit_id"], "inflow": inflow, "weeks": 2}
        r = _run(NAIROBI, "event_surge", p)
        peak = next(u for u in r["units"] if u["unit_id"] == unit["unit_id"])
        uplift.append((peak["peak"]["p50"] - peak["baseline_peak"]["p50"]) / inflow)
    assert min(uplift) > 0 and sum(uplift) / 5 >= 0.5
    assert abs(sum(o["share"] for o in r["origins"]) - 1) < 1e-6
    with pytest.raises(ScenarioError, match="20%"):
        _run(
            NAIROBI,
            "event_surge",
            {"unit_id": unit["unit_id"], "inflow": unit["population"], "weeks": 1},
        )
    with pytest.raises(ScenarioError, match="weeks"):
        _run(NAIROBI, "event_surge", {"unit_id": unit["unit_id"], "inflow": inflow, "weeks": 3})


def test_road_change_increases_flows_between_the_two_units() -> None:
    a, b = (u["unit_id"] for u in sorted(_units(NAIROBI), key=lambda u: -u["population"])[:2])
    r = _run(NAIROBI, "road_change", {"unit_a": a, "unit_b": b, "friction_reduction_pct": 60})
    shown = 0
    for key in ("a_to_b", "b_to_a"):
        base = r["flows"][key]["baseline"]["p50"] or 0.0  # None = suppressed (< 5,000)
        scen = r["flows"][key]["scenario"]["p50"]
        if scen is not None:
            shown += 1
            assert scen >= base
    assert shown
    assert len(r["units"]) == len(_units(NAIROBI))
    with pytest.raises(ScenarioError, match="different"):
        _run(NAIROBI, "road_change", {"unit_a": a, "unit_b": a, "friction_reduction_pct": 30})
    with pytest.raises(ScenarioError, match="friction_reduction_pct"):
        _run(NAIROBI, "road_change", {"unit_a": a, "unit_b": b, "friction_reduction_pct": 5})


def test_network_capacity_ranks_units_above_the_threshold() -> None:
    r = _run(NAIROBI, "network_capacity", {"growth_pct": 30})
    loads = [u["projected_peak_load_pct"] for u in r["units_over_threshold"]]
    assert loads == sorted(loads, reverse=True)
    assert all(x > CFG.scenario.network_load_threshold_pct for x in loads)
    assert any(i.startswith("MOS-NET-") for i in r["release_ids"])
    with pytest.raises(ScenarioError, match="growth_pct"):
        _run(NAIROBI, "network_capacity", {"growth_pct": 60})


# --- performance (05 §6) ----------------------------------------------------------------

PERF = [
    (
        NAIROBI,
        "facility_placement",
        {"points": [{"lat": -1.286, "lon": 36.817}], "radius_km": 5, "condition": "drought"},
    ),
    (
        NAIROBI,
        "displacement",
        {"affected_units": ["U-273", "U-274"], "severity": 0.3, "type": "flood"},
    ),
    (NAIROBI, "event_surge", {"unit_id": "U-273", "inflow": 5000, "weeks": 2}),
    (NAIROBI, "road_change", {"unit_a": "U-273", "unit_b": "U-274", "friction_reduction_pct": 40}),
    (NAIROBI, "network_capacity", {"growth_pct": 20}),
    (
        TURKANA,
        "facility_placement",
        {"points": [LODWAR, KAKUMA, LOKICHAR], "radius_km": 50, "condition": "drought"},
    ),
    (
        TURKANA,
        "displacement",
        {"affected_units": ["U-122", "U-123", "U-124"], "severity": 0.5, "type": "drought"},
    ),
    (TURKANA, "event_surge", {"unit_id": "U-122", "inflow": 5000, "weeks": 2}),
    (TURKANA, "road_change", {"unit_a": "U-122", "unit_b": "U-123", "friction_reduction_pct": 60}),
    (TURKANA, "network_capacity", {"growth_pct": 50}),
]


@pytest.mark.parametrize(("code", "kind", "params"), PERF)
def test_each_scenario_is_fast_and_small(code: int, kind: str, params: dict[str, Any]) -> None:
    """Cold: the county context (and its cached baseline runs) is rebuilt for each check."""
    context_for.cache_clear()
    start = time.perf_counter()
    run_scenario(context_for(code), kind, params)
    seconds = time.perf_counter() - start
    assert seconds <= CFG.max_scenario_seconds_local, seconds
    context_for.cache_clear()
    tracemalloc.start()
    run_scenario(context_for(code), kind, params)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    assert peak <= 150 * 1024 * 1024, peak


@pytest.mark.parametrize(("code", "kind", "params"), PERF)
def test_scenario_benchmark(benchmark: Any, code: int, kind: str, params: dict[str, Any]) -> None:
    """pytest-benchmark on Turkana and Nairobi (the largest county), warm context (Gate 4)."""
    ctx = context_for(code)
    benchmark.pedantic(run_scenario, args=(ctx, kind, params), rounds=3, iterations=1)
    if benchmark.stats is not None:  # None under --benchmark-disable (the call still runs)
        assert benchmark.stats.stats.max <= CFG.max_scenario_seconds_local


# --- Pydantic input models (05 §3 ranges from config) -----------------------------------

OUT_OF_RANGE = [
    (
        "facility_placement",
        {"points": [LODWAR], "radius_km": True, "condition": "normal"},
        "radius_km",
    ),
    ("facility_placement", {"points": [{"lat": "3.1", "lon": 35.6}]}, "points.0.lat"),
    ("facility_placement", {"points": [{"lat": 3.1, "lon": 35.6, "name": "x"}]}, "points.0.name"),
    (
        "displacement",
        {"affected_units": ["U-122"], "severity": 0.04, "type": "drought"},
        "severity",
    ),
    ("displacement", {"affected_units": ["U-122"], "severity": 0.1}, "type"),
    ("event_surge", {"unit_id": "U-122", "inflow": 0, "weeks": 1}, "inflow"),
    ("event_surge", {"unit_id": "U-122", "inflow": 100, "weeks": 1.5}, "weeks"),
    (
        "road_change",
        {"unit_a": "U-122", "unit_b": "U-123", "friction_reduction_pct": 61},
        "friction",
    ),
    ("network_capacity", {"growth_pct": -1}, "growth_pct"),
    ("network_capacity", {}, "growth_pct"),
]


@pytest.mark.parametrize(("kind", "params", "field"), OUT_OF_RANGE)
def test_pydantic_rejects_bad_inputs_naming_the_field(
    kind: str, params: dict[str, Any], field: str
) -> None:
    with pytest.raises(ScenarioError, match=field):
        _run(TURKANA, kind, params)


def test_defaults_are_echoed() -> None:
    r = _run(TURKANA, "facility_placement", {"points": [LODWAR]})
    assert r["params"] == {
        "site_type": "clinic",
        "points": [LODWAR],
        "radius_km": 5.0,
        "condition": "normal",
    }
