"""04 §1: seasonal-naive vs damped ETS, rolling-origin backtests, MASE selection, scorecard."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from mosaic.ai import forecast as fc

HONESTY = (
    "forecasts are computed from noisy DP releases; "
    "interval includes model error, not DP noise alone"
)


def test_interval_coverage_on_a_toy_series() -> None:
    y = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
    lo = np.array([0.0, 2.5, 3.0, 0.0, 6.0])
    hi = np.array([2.0, 3.0, 3.0, 5.0, 7.0])
    # inside: 1 yes, 2 no (below lo), 3 yes (bounds inclusive), 4 yes, 5 no (below lo)
    assert fc.interval_coverage(y, lo, hi) == pytest.approx(0.6)


def test_mase_and_smape_known_values() -> None:
    train = np.array([10.0, 12.0, 11.0, 13.0])  # lag-1 MAE scale = (2 + 1 + 2) / 3
    y = np.array([14.0, 12.0])
    f = np.array([13.0, 13.0])
    assert fc.mase(y, f, train) == pytest.approx(1.0 / (5 / 3))
    assert fc.smape(y, f) == pytest.approx(100 * (2 / 27 + 2 / 25) / 2)


def test_seasonal_naive_uses_lag_52_when_available_else_lag_1() -> None:
    y = np.arange(60, dtype=float)
    f, _, _ = fc.seasonal_naive(y, h=3, m=52, z=1.28)
    assert list(f) == [8.0, 9.0, 10.0]  # y[60-52+k]
    short = np.arange(10, dtype=float)
    f2, _, _ = fc.seasonal_naive(short, h=3, m=52, z=1.28)
    assert list(f2) == [9.0, 9.0, 9.0]


def test_rolling_origins_cover_the_last_folds_times_horizon_weeks() -> None:
    assert fc.fold_origins(n=104, folds=6, h=8) == [56, 64, 72, 80, 88, 96]
    with pytest.raises(ValueError):
        fc.fold_origins(n=20, folds=6, h=8)


def test_selection_ignores_the_held_out_folds() -> None:
    folds = pd.DataFrame(
        {
            "fold": [1, 2, 3, 4, 5, 6] * 2,
            "model": ["seasonal_naive"] * 6 + ["damped_ets"] * 6,
            # ETS is better on folds 1-4, much worse on the held-out 5-6
            "mase": [1.0, 1.0, 1.0, 1.0, 0.1, 0.1, 0.5, 0.5, 0.5, 0.5, 9.0, 9.0],
        }
    )
    assert fc.select_model(folds, selection_folds=4) == "damped_ets"


def test_ets_intervals_cover_about_80_percent_on_white_noise() -> None:
    rng = np.random.default_rng(11)
    hits = []
    for rep in range(6):
        y = 100 + rng.normal(0, 5, 72)
        train, test = y[:64], y[64:]
        f, lo, hi = fc.damped_ets(
            train, h=8, z=None, sims=500, interval=0.8, rng=np.random.default_rng(rep)
        )
        hits.append(fc.interval_coverage(test, lo, hi))
        assert np.all(lo <= f) and np.all(f <= hi)
    assert 0.6 <= float(np.mean(hits)) <= 0.95


def test_forecast_artefacts_schema_scorecard_and_reproducibility(
    tmp_path: Path, toy_releases: Path
) -> None:
    outs = []
    for k in range(2):
        out = tmp_path / f"out{k}"
        fc.build(toy_releases, out, county_names={1: "One", 2: "Two"})
        outs.append(out)
    f0 = pd.read_parquet(outs[0] / "forecasts.parquet")
    f1 = pd.read_parquet(outs[1] / "forecasts.parquet")
    pd.testing.assert_frame_equal(f0, f1)
    assert list(f0.columns) == ["unit_id", "week", "yhat", "lo80", "hi80", "model"]
    assert len(f0) == 4 * 8
    assert set(f0["model"]) <= {"seasonal_naive", "damped_ets"}
    assert (f0["lo80"] <= f0["yhat"]).all() and (f0["yhat"] <= f0["hi80"]).all()
    assert str(f0["week"].min())[:10] == "2026-11-30"  # first Monday after the last release week

    s0 = json.loads((outs[0] / "forecast_scorecard.json").read_text())
    s1 = json.loads((outs[1] / "forecast_scorecard.json").read_text())
    assert s0 == s1
    assert set(s0) == {"meta", "honesty_note", "settings", "national", "counties", "target"}
    assert s0["honesty_note"] == HONESTY
    assert len(s0["meta"]["release_ids"]) == 104 and s0["meta"]["synthetic"] is True
    nat = s0["national"]
    assert set(nat) == {
        "n_units",
        "pct_units_beating_baseline",
        "median",
        "selected_counts",
        "pct_units_selected_beating_baseline_held_out",
        "fit_failures",
    }
    assert set(nat["median"]) == {"seasonal_naive", "damped_ets", "selected_held_out"}
    assert set(nat["median"]["damped_ets"]) == {"mase", "smape", "coverage80"}
    assert set(s0["counties"][0]) == {
        "county_code",
        "county_name",
        "n_units",
        "pct_units_beating_baseline",
        "median",
    }
    assert set(s0["target"]) == {"pct_units_beating_baseline", "met", "note"}
    assert s0["settings"]["folds"] == 6 and s0["settings"]["horizon_weeks"] == 8

    bt = pd.read_parquet(outs[0] / "forecast_backtests.parquet")
    assert list(bt.columns) == [
        "unit_id",
        "fold",
        "origin_week",
        "model",
        "mase",
        "smape",
        "coverage80",
    ]
    assert len(bt) == 4 * 6 * 2
