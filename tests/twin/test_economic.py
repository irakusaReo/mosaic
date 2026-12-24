"""Economic side of the twin (05 §1b, §3, §5, ADR 0012)."""

from __future__ import annotations

import datetime as dt
import json
import time
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from mosaic.config import SynthEvent, get_config
from mosaic.twin import economic as eco
from mosaic.twin.scenarios import ScenarioError, context_for, run_scenario

CFG = get_config()
TURKANA, NAIROBI, LAMU = 23, 47, 5
LODWAR = {"lat": 3.119, "lon": 35.597}
SHOCK = {"shock": "drought", "severity": 1.0, "duration_weeks": 5}


def _run(code: int, kind: str, params: dict[str, Any]) -> dict[str, Any]:
    return run_scenario(context_for(code), kind, params)


# --- estimation on a toy panel with a known answer ---------------------------------------


def _toy() -> tuple[np.ndarray, list[dt.date], list[int], dict[str, int], SynthEvent]:
    """60 weeks, 8 counties, 2 keys; the drought counties 1 to 4 fall by 0.2 and rise by 0.1."""
    ev = next(e for e in CFG.synth.events if e.type == "drought")
    weeks = [ev.start_week + dt.timedelta(weeks=k - 20) for k in range(60)]
    codes = list(range(1, 13))
    names = {n: i + 1 for i, n in enumerate(ev.counties)}
    others = [c for e in eco.mpesa_events().values() if e.type != "drought" for c in e.counties]
    names |= {n: 5 + i for i, n in enumerate(dict.fromkeys(others))}
    x = np.zeros((60, 12, 2)) + np.linspace(0, 0.3, 60)[:, None, None]  # a shared trend
    x[20:30, :4] += np.array([-0.2, 0.1])
    return x, weeks, codes, names, ev


def test_event_study_recovers_a_known_effect_and_removes_the_shared_trend() -> None:
    x, weeks, codes, names, ev = _toy()
    on, rec, noise = eco.event_effects(x, weeks, codes, names, ev)
    assert on.shape == (4, 10, 2) and rec.shape == (4, 4, 2)
    assert np.allclose(on[:, :, 0], -0.2) and np.allclose(on[:, :, 1], 0.1)
    assert np.allclose(rec, 0) and np.allclose(noise, 0)


def test_path_follows_the_event_then_recovers() -> None:
    est = {"on": [[-0.1], [-0.2], [-0.2]], "recovery": [[-0.1], [0.0]]}
    long, _ = eco.path_for(est, 5, 8)
    assert np.allclose(long[:, 0], [-0.1, -0.2, -0.2, -0.2, -0.2, -0.1, 0, 0])
    short, shape = eco.path_for(est, 1, 4)
    assert np.allclose(short[:, 0], [-0.1, -0.05, 0, 0])
    assert shape.max() <= 1 and shape[-1] == 0


def test_activity_rates_recover_a_rural_and_urban_split() -> None:
    pop = np.array([1e5, 2e5, 3e5, 4e5])
    urban = np.array([0.0, 0.3, 0.6, 1.0])
    level = (pop * (2 * (1 - urban) + 5 * urban))[:, None]
    rural, urb, r2 = eco.activity_rates(level, pop, urban)
    assert rural[0] == pytest.approx(2) and urb[0] == pytest.approx(5)
    assert r2[0] == pytest.approx(1)


# --- built artefacts ----------------------------------------------------------------------


def _doc(name: str) -> dict[str, Any]:
    return dict(json.loads((eco.OUT_DIR / name).read_text(encoding="utf-8")))


def test_elasticities_name_their_releases_and_limits() -> None:
    d = _doc(eco.ELASTICITIES)
    assert set(d["events"]) == {"drought", "flood", "price_supply", "event"}
    assert d["notice"] == CFG.economic.notice
    assert all(r[:8] in ("MOS-MPX-", "MOS-MPC-") for r in d["meta"]["release_ids"])
    for shock, one in (("flood", True), ("event", True), ("drought", False)):
        assert d["events"][shock]["based_on_one_event"] is one
    change = d["events"]["drought"]["mean_change_pct"]
    assert change["merchant"] < change["total"] < 0 < change["cash_out"]


def test_backtest_leaves_each_county_out_and_reports_its_targets() -> None:
    b = _doc(eco.BACKTEST)
    assert b["targets"]["coverage"] == CFG.economic.twin.target_coverage
    assert len(b["rows"]) == 4 * 10 * 6 and b["categories"]["n"] == 200
    for c in b["counties"]:
        assert c["county_name"] not in c["elasticities_from"] and len(c["elasticities_from"]) == 3
    cat = [r for r in b["rows"] if r["key"] != "total"]
    share = np.mean([r["inside_band"] for r in cat])
    assert b["categories"]["coverage"] == pytest.approx(share, abs=1e-4)
    ok = share >= b["targets"]["coverage"] and (
        b["categories"]["mae"] < b["categories"]["mae_no_shock"]
    )
    assert b["met"] is bool(ok) and bool(b["shortfall"]) is not b["met"]
    assert "one synthetic event" in b["caveat"]


# --- economic_shock -----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("change", "match"),
    [
        ({"shock": "riot"}, "shock"),
        ({"severity": 0.1}, "severity"),
        ({"severity": 1.6}, "severity"),
        ({"duration_weeks": 0}, "duration_weeks"),
        ({"duration_weeks": 9}, "duration_weeks"),
        ({"extra_counties": [1, 2, 3, 4]}, "extra_counties"),
        ({"extra_counties": [48]}, "extra_counties"),
        ({"merchant_id": "x"}, "merchant_id"),
    ],
)
def test_shock_inputs_are_validated(change: dict[str, Any], match: str) -> None:
    with pytest.raises(ScenarioError, match=match):
        _run(TURKANA, "economic_shock", SHOCK | change)


def test_shock_result_is_labelled_banded_and_per_county() -> None:
    r = _run(TURKANA, "economic_shock", SHOCK | {"extra_counties": [NAIROBI, TURKANA]})
    assert r["label"] == "Scenario, not prediction" and r["notice"] == CFG.economic.notice
    assert [c["county_code"] for c in r["counties"]] == [TURKANA, NAIROBI]
    c = r["counties"][0]
    assert len(c["weeks"]) == 8
    assert [w["shock_active"] for w in c["weeks"]] == [True] * 5 + [False] * 3
    for w in c["weeks"]:
        for b in [w["total"], *w["categories"].values(), *w["mix"].values()]:
            assert b["p5"] <= b["p50"] <= b["p95"]
        assert sum(b["p50"] for b in w["mix"].values()) == pytest.approx(100, abs=1.5)
    peak = c["weeks"][4]
    assert peak["categories"]["merchant"]["p95"] < 100 < peak["categories"]["cash_out"]["p5"]
    assert r["elasticity"]["n_counties"] == 4 and r["beyond_history"] is False
    assert not any("cohorts" in a for a in r["assumptions"])


def test_shock_grows_with_severity_and_flags_the_unseen() -> None:
    mild = _run(TURKANA, "economic_shock", SHOCK | {"severity": 0.5})
    hard = _run(TURKANA, "economic_shock", SHOCK | {"severity": 1.5})
    at = [r["counties"][0]["weeks"][4]["total"]["p50"] for r in (mild, hard)]
    assert 100 > at[0] > at[1]
    assert hard["beyond_history"] is True


def test_shock_is_deterministic_and_fast() -> None:
    p = SHOCK | {"extra_counties": [1, 2, NAIROBI]}
    start = time.perf_counter()
    a = _run(TURKANA, "economic_shock", p)
    assert time.perf_counter() - start <= CFG.twin.max_scenario_seconds_local
    b = _run(TURKANA, "economic_shock", p)
    a.pop("duration_ms"), b.pop("duration_ms")
    assert a == b


def test_shock_hides_a_county_below_the_minimum_population(monkeypatch: Any) -> None:
    ctx = context_for(TURKANA)
    assert ctx.economy is not None
    doc = json.loads(json.dumps(ctx.economy))
    doc["activity"]["counties"][str(TURKANA)]["population"] = 100.0
    monkeypatch.setattr(ctx, "economy", doc)
    c = run_scenario(ctx, "economic_shock", SHOCK)["counties"][0]
    assert c["suppressed"] is True and c["weeks"] == [] and c["baseline_index"] is None


# --- economic outputs of the movement scenarios --------------------------------------------


def _site(site_type: str, **kw: Any) -> dict[str, Any]:
    return _run(TURKANA, "facility_placement", {"points": [LODWAR], "site_type": site_type, **kw})


def test_site_placement_reports_the_category_that_matters() -> None:
    shop, agent, clinic = (
        _site(k, radius_km=40) for k in ("retail_outlet", "agent_outlet", "clinic")
    )
    assert shop["economic"]["categories"] == ["merchant"]
    assert agent["economic"]["categories"] == ["cash_in", "cash_out"]
    assert clinic["economic"]["categories"] == ["total"]
    # the site type never changes who is counted, only the activity shown beside them
    assert shop["sites"][0]["population"] == clinic["sites"][0]["population"]
    assert shop["sites"][0]["activity_index"]["p50"] > 0
    with pytest.raises(ScenarioError, match="site_type"):
        _site("police_post")


def test_site_activity_is_hidden_with_its_population() -> None:
    r = _site("retail_outlet", radius_km=1)
    for s in r["sites"]:
        assert (s["activity_index"]["p50"] is None) == s["suppressed"]


def test_displacement_reports_losses_and_only_visible_hosts() -> None:
    unit = max(context_for(TURKANA).units, key=lambda u: u["population"])["unit_id"]
    p = {"affected_units": [unit], "severity": 0.4, "type": "drought"}
    r = _run(TURKANA, "displacement", p)
    e = r["economic"]
    assert e["origins"][0]["activity_lost_pct"]["p50"] == pytest.approx(40, abs=12)
    shown = {d["destination"] for d in r["weeks"][-1]["destinations"]}
    assert e["hosts"] and {h["destination"] for h in e["hosts"]} <= shown
    assert all(h["added_activity_pct"]["p50"] > 0 for h in e["hosts"])


def test_surge_uplift_is_a_range_that_rests_on_one_event() -> None:
    u = max(context_for(NAIROBI).units, key=lambda x: x["population"])
    p = {"unit_id": u["unit_id"], "inflow": round(0.05 * u["population"]), "weeks": 1}
    e = _run(NAIROBI, "event_surge", p)["economic"]
    m, t = e["merchant_uplift_pct"], e["total_uplift_pct"]
    assert m["p5"] < m["p50"] < m["p95"] and m["p50"] > t["p50"] > 0
    assert e["based_on_one_event"] is True and e["severity"] == pytest.approx(1.0, abs=0.01)


def test_no_economic_artefact_reads_the_raw_world() -> None:
    text = Path(eco.__file__).read_text(encoding="utf-8")
    assert "data/raw_synthetic" not in text and "import mosaic.synth" not in text
