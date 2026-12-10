"""Forecasts with rolling-origin backtests (04 §1).

Per release unit, the weekly presence `value` (104 published releases) is forecast by
(a) seasonal-naive: lag `seasonal_period_weeks` when the history allows, else lag 1; and
(b) non-seasonal damped ETS (statsmodels ExponentialSmoothing, additive damped trend), refitted
in every fold and in the final fit.

Backtest: `backtest_folds` rolling origins, `forecast_horizon_weeks` ahead, non-overlapping test
windows that end at the last published week. Model choice per unit uses MASE on the first
`forecast_selection_folds` folds only; the remaining folds are held out, and the score reported
for the chosen model comes from them. ETS smoothing parameters are fitted by maximum likelihood
on each training window; there are no hyperparameters to tune.

MASE is scaled by the in-sample lag-1 MAE of each training window (ASSUMPTION: the training
windows hold too few lag-52 differences for a stable seasonal scale).
"""

from __future__ import annotations

import datetime as dt
import json
import warnings
import zlib
from pathlib import Path
from statistics import NormalDist
from typing import Any

import numpy as np
import numpy.typing as npt
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from mosaic.calibration import inputs
from mosaic.config import get_config

Array = npt.NDArray[np.float64]
MODELS = ("seasonal_naive", "damped_ets")
HONESTY_NOTE = (
    "forecasts are computed from noisy DP releases; "
    "interval includes model error, not DP noise alone"
)
TARGET_SHARE = 0.60  # 08 Gate 3: ≥ 60% of units beat seasonal-naive on MASE, or report honestly


# metrics ---------------------------------------------------------------------------------------
def mase(y: Array, f: Array, train: Array) -> float:
    scale = float(np.mean(np.abs(np.diff(train))))
    return float(np.mean(np.abs(y - f)) / scale) if scale > 0 else float("nan")


def smape(y: Array, f: Array) -> float:
    denom = np.abs(y) + np.abs(f)
    terms = np.where(denom > 0, 2 * np.abs(y - f) / np.where(denom > 0, denom, 1), 0.0)
    return float(100 * np.mean(terms))


def interval_coverage(y: Array, lo: Array, hi: Array) -> float:
    """Share of observations inside [lo, hi], bounds inclusive."""
    y, lo, hi = np.asarray(y, float), np.asarray(lo, float), np.asarray(hi, float)
    return float(np.mean((y >= lo) & (y <= hi)))


# models ----------------------------------------------------------------------------------------
def seasonal_naive(y: Array, h: int, m: int, z: float) -> tuple[Array, Array, Array]:
    """Lag-m naive when the history covers m + h weeks' worth of lags, else lag-1 naive.

    Interval: ± z * the standard deviation of the matching in-sample naive errors
    (lag-1 errors grow with √step).
    """
    y = np.asarray(y, float)
    n = len(y)
    if n >= m + 2 and h <= m:
        f = np.array([y[n - m + k] for k in range(h)])
        sd = float(np.std(y[m:] - y[:-m], ddof=1))
        half = np.full(h, z * sd)
    else:
        f = np.full(h, y[-1])
        sd = float(np.std(np.diff(y), ddof=1)) if n > 2 else 0.0
        half = z * sd * np.sqrt(np.arange(1, h + 1))
    return f, f - half, f + half


def damped_ets(
    y: Array, h: int, z: float | None, sims: int, interval: float, rng: np.random.Generator
) -> tuple[Array, Array, Array]:
    """Additive damped-trend ETS, no seasonal component. Interval from simulated paths."""
    del z  # intervals come from simulation, not a normal approximation
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        res = ExponentialSmoothing(
            np.asarray(y, float),
            trend="add",
            damped_trend=True,
            seasonal=None,
            initialization_method="estimated",
        ).fit()
        f = np.asarray(res.forecast(h), float)
        paths = np.asarray(res.simulate(h, repetitions=sims, error="add", rng=rng), float).reshape(
            h, sims
        )
    a = (1 - interval) / 2
    lo = np.minimum(np.quantile(paths, a, axis=1), f)
    hi = np.maximum(np.quantile(paths, 1 - a, axis=1), f)
    if not (np.all(np.isfinite(f)) and np.all(np.isfinite(lo)) and np.all(np.isfinite(hi))):
        raise FloatingPointError("non-finite ETS forecast")
    return f, lo, hi


# backtest --------------------------------------------------------------------------------------
def fold_origins(n: int, folds: int, h: int) -> list[int]:
    """Training lengths of each rolling origin; test windows tile the last folds * h weeks."""
    first = n - folds * h
    if first < 2 * h:
        raise ValueError(f"series of {n} weeks is too short for {folds} folds of {h} weeks")
    return [first + k * h for k in range(folds)]


def select_model(folds: pd.DataFrame, selection_folds: int) -> str:
    """Lowest mean MASE over the first `selection_folds` folds (ties go to the baseline)."""
    sel = folds[folds["fold"] <= selection_folds]
    means = sel.groupby("model")["mase"].mean()
    ets, sn = float(means.get("damped_ets", np.inf)), float(means.get("seasonal_naive", np.inf))
    return "damped_ets" if ets < sn else "seasonal_naive"


def _rng(unit_id: str, fold: int) -> np.random.Generator:
    return np.random.default_rng(
        get_config().seed + zlib.crc32(f"forecast:{unit_id}:{fold}".encode())
    )


def _run(model: str, y: Array, h: int, unit_id: str, fold: int) -> tuple[Array, Array, Array, bool]:
    ai = get_config().ai
    z = NormalDist().inv_cdf(0.5 + ai.forecast_interval / 2)
    if model == "seasonal_naive":
        return (*seasonal_naive(y, h, ai.seasonal_period_weeks, z), False)
    try:
        return (
            *damped_ets(
                y, h, z, ai.forecast_interval_sims, ai.forecast_interval, _rng(unit_id, fold)
            ),
            False,
        )
    except (ValueError, FloatingPointError, np.linalg.LinAlgError):
        # Recorded as a fit failure; the baseline stands in so the unit still gets a forecast.
        return (*seasonal_naive(y, h, ai.seasonal_period_weeks, z), True)


def backtest_unit(unit_id: str, y: Array, weeks: list[dt.date]) -> tuple[pd.DataFrame, int]:
    ai = get_config().ai
    h = ai.forecast_horizon_weeks
    rows = []
    failures = 0
    for k, origin in enumerate(fold_origins(len(y), ai.backtest_folds, h), start=1):
        train, test = y[:origin], y[origin : origin + h]
        for model in MODELS:
            f, lo, hi, failed = _run(model, train, h, unit_id, k)
            failures += failed
            rows.append(
                {
                    "unit_id": unit_id,
                    "fold": k,
                    "origin_week": weeks[origin],
                    "model": model,
                    "mase": mase(test, f, train),
                    "smape": smape(test, f),
                    "coverage80": interval_coverage(test, lo, hi),
                }
            )
    return pd.DataFrame(rows), failures


# build -----------------------------------------------------------------------------------------
def _medians(df: pd.DataFrame) -> dict[str, float]:
    return {k: round(float(df[k].median()), 4) for k in ("mase", "smape", "coverage80")}


def _summary(bt: pd.DataFrame, chosen: pd.Series, selection_folds: int) -> dict[str, Any]:
    per_unit = bt.groupby(["unit_id", "model"])["mase"].mean().unstack()
    beats = per_unit["damped_ets"] < per_unit["seasonal_naive"]
    held = bt[bt["fold"] > selection_folds]
    held_sel = held[held["model"] == held["unit_id"].map(chosen)]
    held_unit = held.groupby(["unit_id", "model"])["mase"].mean().unstack()
    sel_mase = held_sel.groupby("unit_id")["mase"].mean()
    sel_beats = sel_mase < held_unit["seasonal_naive"].reindex(sel_mase.index)
    return {
        "n_units": len(per_unit),
        "pct_units_beating_baseline": round(100 * float(beats.mean()), 1),
        "median": {
            "seasonal_naive": _medians(bt[bt["model"] == "seasonal_naive"]),
            "damped_ets": _medians(bt[bt["model"] == "damped_ets"]),
            "selected_held_out": _medians(held_sel),
        },
        "selected_counts": {m: int((chosen == m).sum()) for m in MODELS},
        "pct_units_selected_beating_baseline_held_out": round(100 * float(sel_beats.mean()), 1),
    }


def build(
    releases_dir: Path, out_dir: Path, county_names: dict[int, str] | None = None
) -> dict[str, Any]:
    cfg = get_config()
    ai = cfg.ai
    panel = inputs.load_presence_panel(releases_dir)
    weeks = panel.weeks
    wide = panel.frame.pivot(index="week", columns="unit_id", values="value").sort_index()
    if wide.isna().any().any():
        raise ValueError("every unit needs a value in every presence release")
    county_of = (
        panel.frame.drop_duplicates("unit_id").set_index("unit_id")["county_code"].astype(int)
    )
    if county_names is None:
        census = inputs.load_census()
        county_names = dict(
            zip(census["county_code"].astype(int), census["county_name"].astype(str), strict=True)
        )
    names: dict[int, str] = county_names

    h = ai.forecast_horizon_weeks
    future = [weeks[-1] + dt.timedelta(weeks=k) for k in range(1, h + 1)]
    bts, fc_rows = [], []
    chosen: dict[str, str] = {}
    failures = 0
    for unit_id in wide.columns:
        y = wide[unit_id].to_numpy(float)
        bt, fails = backtest_unit(str(unit_id), y, weeks)
        failures += fails
        bts.append(bt)
        model = select_model(bt, ai.forecast_selection_folds)
        f, lo, hi, failed = _run(model, y, h, str(unit_id), 0)
        failures += failed
        chosen[str(unit_id)] = "seasonal_naive" if failed else model
        for k in range(h):
            fc_rows.append(
                (
                    str(unit_id),
                    future[k],
                    float(f[k]),
                    float(lo[k]),
                    float(hi[k]),
                    chosen[str(unit_id)],
                )
            )

    backtests = pd.concat(bts, ignore_index=True)
    forecasts = pd.DataFrame(fc_rows, columns=["unit_id", "week", "yhat", "lo80", "hi80", "model"])
    forecasts[["yhat", "lo80", "hi80"]] = forecasts[["yhat", "lo80", "hi80"]].round(2)
    chosen_s = pd.Series(chosen)

    national = _summary(backtests, chosen_s, ai.forecast_selection_folds)
    national["fit_failures"] = failures
    counties = []
    for key, ids in county_of.groupby(county_of).groups.items():
        code = int(str(key))
        sub = backtests[backtests["unit_id"].isin(ids)]
        s = _summary(sub, chosen_s.reindex(list(ids)), ai.forecast_selection_folds)
        counties.append(
            {
                "county_code": code,
                "county_name": names.get(code, str(code)),
                "n_units": s["n_units"],
                "pct_units_beating_baseline": s["pct_units_beating_baseline"],
                "median": s["median"],
            }
        )
    pct = national["pct_units_beating_baseline"]
    met = pct >= 100 * TARGET_SHARE
    scorecard = {
        "meta": {
            "synthetic": True,
            "dataset": "presence_weekly",
            "release_ids": panel.release_ids,
            "n_weeks": len(weeks),
        },
        "honesty_note": HONESTY_NOTE,
        "settings": {
            "horizon_weeks": h,
            "folds": ai.backtest_folds,
            "selection_folds": ai.forecast_selection_folds,
            "held_out_folds": ai.backtest_folds - ai.forecast_selection_folds,
            "seasonal_period_weeks": ai.seasonal_period_weeks,
            "interval": ai.forecast_interval,
            "interval_paths": ai.forecast_interval_sims,
            "models": list(MODELS),
            "mase_scale": "in-sample lag-1 MAE of each training window",
            "beating_baseline": (
                "damped ETS mean MASE over all backtest folds below seasonal-naive's, per unit"
            ),
            "origins": [
                w.isoformat()
                for w in (weeks[o] for o in fold_origins(len(weeks), ai.backtest_folds, h))
            ],
        },
        "national": national,
        "counties": counties,
        "target": {
            "pct_units_beating_baseline": 100 * TARGET_SHARE,
            "met": bool(met),
            "note": (
                f"{pct}% of units beat the seasonal-naive baseline on backtest MASE (target 60%)."
                if met
                else f"Target missed: only {pct}% of units beat the seasonal-naive baseline "
                "on backtest MASE "
                "(target 60%). Reported as measured; nothing was tuned on the evaluation folds."
            ),
        },
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    forecasts.to_parquet(out_dir / "forecasts.parquet", index=False)
    backtests.round({"mase": 4, "smape": 4, "coverage80": 4}).to_parquet(
        out_dir / "forecast_backtests.parquet", index=False
    )
    (out_dir / "forecast_scorecard.json").write_text(
        json.dumps(scorecard, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return {
        "units": national["n_units"],
        "pct_units_beating_baseline": pct,
        "target_met": bool(met),
        "fit_failures": failures,
        "median_mase": {m: national["median"][m]["mase"] for m in national["median"]},
        "median_coverage80": {m: national["median"][m]["coverage80"] for m in national["median"]},
    }
