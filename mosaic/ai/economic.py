"""Economic nowcast, forecast and shock alerts (04 §1b, §2b, ADR 0012), from published M-PESA
releases only.

Forecasts reuse the presence models, folds, selection rule and metrics unchanged. The index is
published 4 weeks late, so the first `lag` steps after the last published week are a nowcast.

Alerts use the presence one-step residual and robust z on log(index) and log(cash-out index),
each minus the national median log change of the week, so a rise shared by every county (such as
December) does not alert everywhere. They are evaluated apart from the presence alerts.
"""

from __future__ import annotations

import datetime as dt
import json
import zlib
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from mosaic.ai import alerts as al
from mosaic.ai import forecast as fc
from mosaic.calibration import inputs
from mosaic.calibration.economy import CATEGORY, INDEX, NATIONAL, CountySeries, load_series
from mosaic.config import get_config

TYPES = ("econ_drop", "econ_rise", "cash_out_spike")
EXPECTED_TYPE = {
    "drought": "econ_drop",
    "flood": "econ_drop",
    "surge": "econ_rise",
    "price_shock": "econ_drop",
}
SEASON_NOTE = (
    "Damped ETS has no seasonal term, so it misses the December rise; the seasonal-naive model "
    "follows last year only once a full year of history exists."
)
FORECAST_COLUMNS = ["county_code", "week", "step", "kind", "yhat", "lo80", "hi80", "model"]


def _write(path: Path, doc: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


# forecast --------------------------------------------------------------------------------------
def build_forecast(releases_dir: Path, out_dir: Path, names: dict[int, str]) -> dict[str, Any]:
    cfg = get_config()
    ai = cfg.ai
    series = load_series(INDEX, releases_dir)
    weeks, h = series.periods, ai.forecast_horizon_weeks
    lag = int(cfg.dp.datasets[INDEX].lag_weeks or 0)
    bts, rows = [], []
    chosen: dict[str, str] = {}
    failures = 0
    for code in [NATIONAL, *series.codes]:
        key = str(code)
        y = series.index(code)[0][:, 0]
        bt, failed_folds = fc.backtest_unit(key, y, weeks)
        failures += failed_folds
        model = fc.select_model(bt, ai.forecast_selection_folds)
        f, lo, hi, failed = fc._run(model, y, h, key, 0)
        failures += failed
        chosen[key] = "seasonal_naive" if failed else model
        bts.append(bt)
        for k in range(h):
            week = weeks[-1] + dt.timedelta(weeks=k + 1)
            kind = "nowcast" if k < lag else "forecast"
            rows.append((code, week, k + 1, kind, f[k], lo[k], hi[k], chosen[key]))
    frame = pd.DataFrame(rows, columns=FORECAST_COLUMNS)
    frame[["yhat", "lo80", "hi80"]] = frame[["yhat", "lo80", "hi80"]].astype(float).round(2)
    backtests = pd.concat(bts, ignore_index=True)
    chosen_s = pd.Series(chosen)
    sel = ai.forecast_selection_folds

    def summary(keys: list[str]) -> dict[str, Any]:
        return fc._summary(backtests[backtests["unit_id"].isin(keys)], chosen_s.loc[keys], sel)

    across = summary([str(c) for c in series.codes])
    across["n_counties"] = across.pop("n_units")
    for old in [k for k in across if "pct_units" in k]:
        across[old.replace("pct_units", "pct_counties")] = across.pop(old)
    across["fit_failures"] = failures

    def one(code: int) -> dict[str, Any]:
        s = summary([str(code)])
        return {
            "county_code": code,
            "county_name": "Kenya" if code == NATIONAL else names.get(code, str(code)),
            "model": chosen[str(code)],
            "beats_baseline": s["pct_units_beating_baseline"] == 100.0,
            "median": s["median"],
        }

    pct = across["pct_counties_beating_baseline"]
    target = 100 * fc.TARGET_SHARE
    met = bool(pct >= target)
    card = {
        "meta": {"synthetic": True, "dataset": INDEX, "release_ids": series.release_ids},
        "notice": cfg.economic.notice,
        "honesty_note": f"{fc.HONESTY_NOTE}. {SEASON_NOTE}",
        "settings": {
            "horizon_weeks": h,
            "nowcast_weeks": lag,
            "folds": ai.backtest_folds,
            "selection_folds": sel,
            "seasonal_period_weeks": ai.seasonal_period_weeks,
            "interval": ai.forecast_interval,
            "models": list(fc.MODELS),
            "last_published_week": weeks[-1].isoformat(),
        },
        "across_counties": across,
        "national_index": one(NATIONAL),
        "counties": [one(c) for c in series.codes],
        "target": {
            "pct_counties_beating_baseline": target,
            "met": met,
            "note": f"{pct}% of counties beat the seasonal-naive baseline on backtest MASE "
            f"(target {target:g}%){'' if met else ': target missed'}. Reported as measured; "
            "nothing was tuned on the evaluation folds.",
        },
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(out_dir / "economic_forecasts.parquet", index=False)
    _write(out_dir / "economic_scorecard.json", card)
    return {"across_counties": across, "target_met": met}


# alerts ----------------------------------------------------------------------------------------
def relative_log(sums: al.Array) -> al.Array:
    """Log level of each county (weeks, counties) without the median county's weekly change."""
    d = np.diff(np.log(np.maximum(sums, 1.0)), axis=0)
    rel = d - np.median(d, axis=1, keepdims=True)
    return np.vstack([np.zeros((1, sums.shape[1])), np.cumsum(rel, axis=0)])


def signal(sums: al.Array) -> al.Array:
    """Robust z of the one-step forecast errors (04 §2), on relative log levels."""
    ac = get_config().ai.alerts
    y = relative_log(sums)
    resid = y - al.one_step_forecasts(y, ac.ets_grid, ac.min_fit_weeks)
    return al.robust_z(resid, ac.trailing_weeks, ac.robust_scale, ac.residual_tail)


def explain(a: dict[str, Any]) -> str:
    what = {
        "econ_drop": "Sharp fall in M-PESA activity",
        "econ_rise": "Sharp rise in M-PESA activity",
        "cash_out_spike": "Spike in agent cash-out",
    }[a["type"]]
    return (
        f"{what} in {al._join(a['counties'])} in {al._span(a['weeks'])}, compared with the change "
        f"in the median county. The largest gap from the one-step forecast was "
        f"z = {abs(a['z']):.2f} in {a['peak_unit_name']}. Transactions, not shillings. Computed "
        "from noisy DP releases of synthetic data; a single flag can be noise."
    )


def _alerts_of(
    kind: str,
    z: al.Array,
    flag: al.BoolArray,
    series: CountySeries,
    names: dict[int, str],
    adjacency: dict[int, set[int]],
) -> list[dict[str, Any]]:
    points = [(int(t), int(c), float(z[t, c])) for t, c in zip(*np.nonzero(flag), strict=True)]
    out = []
    for ev in al.group_events(points, series.codes, adjacency):
        t_peak, c_peak, z_peak = max(ev, key=lambda p: (abs(p[2]), -p[0], -p[1]))
        ts = sorted({t for t, _, _ in ev})
        codes = sorted({series.codes[c] for _, c, _ in ev})
        weeks = [series.periods[t].isoformat() for t in ts]
        key = f"{kind}|{weeks}|{codes}".encode()
        a: dict[str, Any] = {
            "id": f"ALR-{series.periods[ts[0]]:%Y%m%d}-{zlib.crc32(key):08x}",
            "type": kind,
            "severity": al._severity(z_peak),
            "weeks": weeks,
            "units": [],  # county level only: no M-PESA release exists below it
            "unit_names": [],
            "counties": [names[c] for c in codes],
            "county_codes": codes,
            "n_units": 0,
            "drops": len(codes) if kind == "econ_drop" else 0,
            "rises": 0 if kind == "econ_drop" else len(codes),
            "z": round(z_peak, 2),
            "peak_unit": f"C-{series.codes[c_peak]}",
            "peak_unit_name": names[series.codes[c_peak]],
            "peak_week": series.periods[t_peak].isoformat(),
            "network_alert": False,
            "release_ids": [series.release_ids[t] for t in ts],
        }
        a["explanation"] = explain(a)
        out.append(a)
    return out


def build_alerts(
    releases_dir: Path,
    out_dir: Path,
    names: dict[int, str],
    adjacency: dict[int, set[int]],
    population: dict[int, float],
) -> dict[str, Any]:
    cfg = get_config()
    ai, eco = cfg.ai, cfg.economic
    total, cats = load_series(INDEX, releases_dir), load_series(CATEGORY, releases_dir)
    big = np.array([population.get(c, 0.0) >= ai.anomaly_min_population for c in total.codes])
    k = ai.anomaly_robust_z
    z_total = signal(total.sums[:, :, 0])
    z_cash = signal(cats.sums[:, :, cats.keys.index("cash_out")])
    zt, zc = np.nan_to_num(z_total), np.nan_to_num(z_cash)
    found = [
        *_alerts_of("econ_drop", z_total, (zt <= -k) & big, total, names, adjacency),
        *_alerts_of("econ_rise", z_total, (zt >= k) & big, total, names, adjacency),
        *_alerts_of("cash_out_spike", z_cash, (zc >= k) & big, cats, names, adjacency),
    ]
    found.sort(key=lambda a: (a["weeks"][0], a["type"], a["id"]))
    scored = [w for w, row in zip(total.periods, z_total, strict=True) if np.isfinite(row).any()]
    evaluation = al.evaluate(
        found,
        [e for e in cfg.synth.events if e.type in EXPECTED_TYPE],
        {n: c for c, n in names.items()},
        adjacency,
        scored,
        eco.alerts.match_return_weeks,
        expected_type=EXPECTED_TYPE,
        target_false=eco.alerts.target_false_per_10_weeks,
    )
    meta = {
        "synthetic": True,
        "datasets": [INDEX, CATEGORY],
        "release_ids": total.release_ids + cats.release_ids,
    }
    method = {
        "signal": "log index, and log cash-out index, minus the median county's weekly log "
        "change; one-step damped-trend ETS forecast error",
        "z_threshold": k,
        "min_population": ai.anomaly_min_population,
        "grouping": "one type at a time: same week and same or adjacent county, or consecutive "
        "weeks in the same county",
        "types": {
            "econ_drop": "the index falls sharply against the median county",
            "econ_rise": "the index rises sharply against the median county",
            "cash_out_spike": "agent cash-out rises sharply against the median county",
        },
        "first_week_scored": scored[0].isoformat() if scored else None,
    }
    _write(
        out_dir / "economic_alerts.json",
        {"meta": meta, "notice": eco.notice, "method": method, "alerts": found},
    )
    _write(
        out_dir / "economic_alerts_eval.json",
        {
            "meta": {
                **meta,
                "truth_source": al.TRUTH_SOURCE,
                "alerts_file": "economic_alerts.json",
            },
            "notice": eco.notice,
            **evaluation,
        },
    )
    return {
        "alerts": len(found),
        "by_type": {t: sum(a["type"] == t for a in found) for t in TYPES},
        "recall": evaluation["recall"],
        "false_alerts": evaluation["false_alerts"],
        "targets_met": evaluation["targets"]["met"],
    }


def county_names() -> dict[int, str]:
    census = inputs.load_census()
    return {
        int(c): str(n) for c, n in zip(census["county_code"], census["county_name"], strict=True)
    }


def build(releases_dir: Path, out_dir: Path) -> dict[str, Any]:
    """Needs calibration.json in out_dir (stage calibrate) for the minimum-population rule."""
    cal = json.loads((out_dir / "calibration.json").read_text(encoding="utf-8"))
    population = {int(c["county_code"]): float(c["pop_est"]) for c in cal["counties"]}
    names = county_names()
    return {
        "forecast": build_forecast(releases_dir, out_dir, names),
        "alerts": build_alerts(releases_dir, out_dir, names, inputs.load_adjacency(), population),
    }
