"""04 §2: one-step residuals, robust z, events, type rules, explanations and the evaluation."""

from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest

from mosaic.ai import alerts as al
from mosaic.config import SynthEvent, get_config

ADJ = {1: {2}, 2: {1}, 3: set()}


def test_one_step_forecasts_never_look_ahead() -> None:
    rng = np.random.default_rng(1)
    y = 100 + np.cumsum(rng.normal(0, 1, (40, 3)), axis=0)
    grid = get_config().ai.alerts.ets_grid
    f = al.one_step_forecasts(y, grid, min_fit=8)
    assert np.isnan(f[:8]).all() and np.isfinite(f[8:]).all()
    y2 = y.copy()
    y2[25:] += 500  # changing the future must not change any earlier forecast
    f2 = al.one_step_forecasts(y2, grid, min_fit=8)
    np.testing.assert_array_equal(f[:26], f2[:26])
    assert not np.allclose(f[26:], f2[26:])


def test_one_step_forecasts_track_a_straight_line() -> None:
    y = np.arange(30, dtype=float)[:, None] * 2 + 10
    f = al.one_step_forecasts(y, get_config().ai.alerts.ets_grid, min_fit=8)
    assert np.abs(f[20:, 0] - y[20:, 0]).max() < 1.0


def test_robust_z_uses_only_the_trailing_window() -> None:
    r = np.tile(np.array([1.0, -1.0, 2.0, -2.0, 0.0]), 8)[:, None].astype(float)
    r[35, 0] = 30.0
    z = al.robust_z(r, window=26, scale=1.4826)
    assert np.isnan(z[:26]).all()
    window = r[9:35, 0]
    med = np.median(window)
    mad = np.median(np.abs(window - med))
    assert z[35, 0] == pytest.approx((30.0 - med) / (1.4826 * mad))
    assert abs(z[34, 0]) < 3


def test_network_drops_need_more_than_k_mad() -> None:
    a = np.full((40, 2), 99.5)
    a[::2, :] = 99.4  # MAD of 0.05
    a[30, 0] = 99.2  # 0.25 below the median 99.45: > 3 x 0.05
    a[30, 1] = 99.35  # 0.10 below: < 0.15
    d = al.network_drops(a, window=26, k=3.0)
    assert d[30, 0] and not d[30, 1]
    assert not d[:26].any()


def test_grouping_by_week_county_and_adjacency() -> None:
    county_of = [1, 1, 2, 3]
    pts = [
        (10, 0, -4.0),
        (10, 2, 5.0),  # same week, adjacent counties: one event
        (11, 1, -4.0),  # next week, same county as unit 0: same event
        (10, 3, 4.0),  # county 3 is not adjacent: separate
        (30, 0, 4.0),  # far later: separate
    ]
    events = al.group_events(pts, county_of, ADJ)
    assert sorted(len(e) for e in events) == [1, 1, 3]
    assert events == al.group_events(list(reversed(pts)), county_of, ADJ)


def test_type_rules() -> None:
    net = np.zeros((20, 4), dtype=bool)
    net[5, 3] = True
    assert al.classify([(5, 3, -6.0)], net, revert_weeks=2) == "outage"
    assert al.classify([(5, 0, 7.0)], net, revert_weeks=2) == "surge"
    assert al.classify([(5, 0, 7.0), (6, 0, -4.0)], net, revert_weeks=2) == "surge"  # reverts
    assert (
        al.classify([(5, 0, 7.0), (6, 0, 6.0), (7, 0, 5.0)], net, revert_weeks=2) == "unclassified"
    )
    assert al.classify([(5, 0, -5.0), (5, 2, 6.0)], net, revert_weeks=2) == "displacement"
    assert al.classify([(5, 0, -5.0), (6, 1, -4.0)], net, revert_weeks=2) == "unclassified"


def _numbers_in_fields(a: dict) -> set[str]:
    return {str(a["n_units"]), str(a["drops"]), str(a["rises"]), f"{abs(a['z']):.2f}"}


def test_explanation_uses_only_numbers_from_the_alert() -> None:
    a: dict[str, Any] = {
        "type": "displacement",
        "weeks": ["2025-07-28", "2025-08-04"],
        "units": ["U-1", "U-2", "U-3"],
        "counties": ["Turkana", "Marsabit"],
        "n_units": 3,
        "drops": 2,
        "rises": 1,
        "z": -6.31,
        "peak_unit_name": "Loima",
        "network_alert": False,
    }
    text = al.explain(a)
    rest = text
    for w in a["weeks"]:
        rest = rest.replace(w, "")
    assert set(re.findall(r"\d+(?:\.\d+)?", rest)) <= _numbers_in_fields(a)
    assert "Turkana" in text and "Loima" in text


def test_evaluation_counts_recall_and_false_alerts() -> None:
    codes = {"A": 1, "B": 2, "C": 3}
    events = [
        SynthEvent(
            type="surge", counties=["A"], start_week=dt.date(2025, 1, 6), weeks=1, inflow_share=0.05
        ),
        SynthEvent(
            type="outage",
            counties=["C"],
            start_week=dt.date(2025, 3, 3),
            weeks=1,
            availability_drop=0.3,
        ),
    ]
    alerts = [
        {"id": "a1", "type": "surge", "weeks": ["2025-01-06"], "county_codes": [1]},
        {
            "id": "a2",
            "type": "unclassified",
            "weeks": ["2025-01-13"],
            "county_codes": [2],
        },  # adjacent: attributed
        {"id": "a3", "type": "surge", "weeks": ["2025-06-02"], "county_codes": [1]},  # false
    ]
    weeks = [dt.date(2025, 1, 6) + dt.timedelta(weeks=k) for k in range(20)]
    ev = al.evaluate(alerts, events, codes, ADJ, weeks, {"surge": 2, "outage": 1})
    assert ev["recall"] == {"detected": 1, "events": 2, "share": 0.5}
    assert ev["false_alerts"] == {"count": 1, "weeks_evaluated": 20, "per_10_weeks": 0.5}
    assert [e["detected"] for e in ev["events"]] == [True, False]
    assert ev["events"][0]["type_matched"] is True and ev["events"][0]["alert_ids"] == ["a1", "a2"]
    assert set(ev["targets"]) == {"recall", "false_alerts_per_10_weeks", "met"}


def test_build_writes_schema_and_is_reproducible(
    tmp_path: Path,
    toy_releases_with_network: Path,
    toy_units: pd.DataFrame,
    toy_census: pd.DataFrame,
) -> None:
    codes = {"One": 1, "Two": 2}
    outs = []
    for k in range(2):
        out = tmp_path / f"o{k}"
        al.build(
            toy_releases_with_network,
            toy_units,
            toy_census,
            {1: {2}, 2: {1}},
            out,
            county_codes=codes,
        )
        outs.append(out)
    a = json.loads((outs[0] / "alerts.json").read_text())
    assert a == json.loads((outs[1] / "alerts.json").read_text())
    e = json.loads((outs[0] / "alerts_eval.json").read_text())
    assert e == json.loads((outs[1] / "alerts_eval.json").read_text())
    assert set(a) == {"meta", "method", "alerts", "network_alerts"}
    assert a["meta"]["synthetic"] is True and len(a["meta"]["release_ids"]) == 208
    for x in a["alerts"]:
        assert set(x) >= {
            "id",
            "type",
            "severity",
            "weeks",
            "units",
            "counties",
            "z",
            "release_ids",
            "explanation",
        }
        assert x["type"] in {"displacement", "surge", "outage", "unclassified"}
        assert x["release_ids"]
    assert set(e) >= {"meta", "recall", "false_alerts", "events", "targets"}
    assert e["meta"]["truth_source"] == "config/mosaic.yaml synth.events (public)"


def test_laplace_tail_z_matches_the_laplace_tail_probability() -> None:
    from scipy.stats import norm

    r = np.tile(np.array([1.0, -1.0, 2.0, -2.0, 0.0]), 8)[:, None].astype(float)
    # median 0, MAD 1 in every window: a deviation d has Laplace two-sided tail exp(-d ln 2)
    r[35, 0] = -12.0
    z = al.robust_z(r, window=26, scale=1.4826, tail="laplace")
    assert z[35, 0] == pytest.approx(-norm.isf(0.5 * np.exp(-12.0 * np.log(2))))
    assert z[35, 0] < -3.5 and abs(z[34, 0]) < 1
