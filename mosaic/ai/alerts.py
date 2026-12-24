"""Anomaly detection and alerts (04 §2), from published presence and network releases only.

Signal: residual = observed presence - one-step-ahead forecast. The forecast is a damped-trend
ETS whose smoothing parameters are re-chosen every week, per unit, by least squares over the
one-step errors seen so far (an expanding-window fit; ASSUMPTION: a fixed grid from config
stands in for a numerical optimiser so the fit is exact, fast and never looks ahead). Residuals
are standardised by a robust z-score over the trailing weeks (median and MAD).

Alerts: |z| >= anomaly_robust_z and calibrated population >= anomaly_min_population. Alerts in
the same week that share a county or sit in adjacent counties, and alerts in consecutive weeks
in the same county, form one event (ASSUMPTION: county adjacency stands in for unit
contiguity). Types follow the rules in 04 §2. The evaluation scores recall on the injected
events listed in config (public) and never opens the synthetic raw world.
"""

from __future__ import annotations

import datetime as dt
import json
import zlib
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
import pandas as pd
from scipy.stats import norm

from mosaic.calibration import base, inputs
from mosaic.config import ETSGrid, SynthEvent, get_config

Array = npt.NDArray[np.float64]
BoolArray = npt.NDArray[np.bool_]
Point = tuple[int, int, float]  # (week index, unit index, z)

TYPES = ("displacement", "surge", "outage", "unclassified")
EXPECTED_TYPE = {
    "drought": "displacement",
    "flood": "displacement",
    "surge": "surge",
    "outage": "outage",
}
TARGET_FALSE_PER_10_WEEKS = 3.0  # 04 §2 target
TRUTH_SOURCE = "config/mosaic.yaml synth.events (public)"


# signal ----------------------------------------------------------------------------------------
def one_step_forecasts(y: Array, grid: ETSGrid, min_fit: int) -> Array:
    """(T, U) one-step-ahead forecasts; row t uses only rows before t (NaN before min_fit)."""
    y = np.asarray(y, float)
    combos = np.array(
        [(a, b, p) for a in grid.alpha for b in grid.beta for p in grid.phi], dtype=float
    )
    a, b, p = (combos[:, k : k + 1] for k in range(3))
    n_t, n_u = y.shape
    level = np.repeat(y[:1], len(combos), axis=0)
    trend = np.zeros_like(level)
    sse = np.zeros_like(level)
    out = np.full((n_t, n_u), np.nan)
    cols = np.arange(n_u)
    for t in range(1, n_t):
        f = level + p * trend
        if t >= min_fit:
            out[t] = f[np.argmin(sse, axis=0), cols]
        err = y[t] - f
        sse += err**2
        new_level = a * y[t] + (1 - a) * f
        trend = b * (new_level - level) + (1 - b) * p * trend
        level = new_level
    return out


def robust_z(r: Array, window: int, scale: float, tail: str = "normal") -> Array:
    """Robust z of r_t against r[t-window:t] (median, MAD); NaN until a full window exists.

    tail="normal": (r_t - median) / (scale * MAD).
    tail="laplace": the normal-equivalent z of the two-sided Laplace tail probability
    exp(-ln2 * |r_t - median| / MAD), so a threshold keeps its nominal false-flag rate when the
    residuals carry Laplace (DP) noise.
    """
    r = np.asarray(r, float)
    z = np.full(r.shape, np.nan)
    for t in range(window, r.shape[0]):
        win = r[t - window : t]
        ok = np.isfinite(win).all(axis=0)
        med = np.median(win, axis=0)
        mad = np.median(np.abs(win - med), axis=0)
        good = ok & (mad > 0) & np.isfinite(r[t])
        d = r[t, good] - med[good]
        if tail == "laplace":
            p = np.exp(-np.log(2) * np.abs(d) / mad[good])
            z[t, good] = np.sign(d) * norm.isf(0.5 * p)
        else:
            z[t, good] = d / (scale * mad[good])
    return z


def network_drops(avail: Array, window: int, k: float, floor: float = 0.01) -> BoolArray:
    """Availability below the trailing median by more than k MAD (MAD floored at the 0.01
    precision of the published values)."""
    a = np.asarray(avail, float)
    out = np.zeros(a.shape, dtype=bool)
    for t in range(window, a.shape[0]):
        win = a[t - window : t]
        med = np.median(win, axis=0)
        mad = np.maximum(np.median(np.abs(win - med), axis=0), floor)
        out[t] = np.isfinite(a[t]) & np.isfinite(win).all(axis=0) & (med - a[t] > k * mad)
    return out


# events ----------------------------------------------------------------------------------------
def group_events(
    points: Sequence[Point], county_of: Sequence[int], adjacency: dict[int, set[int]]
) -> list[list[Point]]:
    pts = sorted(points, key=lambda x: (x[0], x[1]))
    parent = list(range(len(pts)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, (ti, ui, _) in enumerate(pts):
        ci = county_of[ui]
        for j in range(i + 1, len(pts)):
            tj, uj, _ = pts[j]
            if tj > ti + 1:
                break
            cj = county_of[uj]
            same_week = tj == ti and (ci == cj or cj in adjacency.get(ci, set()))
            if same_week or (tj == ti + 1 and ci == cj):
                parent[find(j)] = find(i)
    groups: dict[int, list[Point]] = {}
    for i, pt in enumerate(pts):
        groups.setdefault(find(i), []).append(pt)
    return sorted(groups.values(), key=lambda g: (g[0][0], g[0][1]))


def classify(event: Sequence[Point], net: BoolArray, revert_weeks: int) -> str:
    drops = [(t, u) for t, u, z in event if z < 0]
    rises = [(t, u) for t, u, z in event if z > 0]
    if any(net[t, u] for t, u in drops):
        return "outage"
    if rises:
        first, last = min(t for t, _ in rises), max(t for t, _ in rises)
        rose = {u for _, u in rises}
        reverts = all(t > last and u in rose for t, u in drops)
        if last - first + 1 <= revert_weeks and reverts:
            return "surge"
    if drops and rises and {u for _, u in rises} - {u for _, u in drops}:
        return "displacement"
    return "unclassified"


def _join(names: Sequence[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _span(weeks: Sequence[str]) -> str:
    return (
        f"the week of {weeks[0]}" if len(weeks) == 1 else f"the weeks of {weeks[0]} to {weeks[-1]}"
    )


def _units(n: int) -> str:
    return f"{n} release unit{'' if n == 1 else 's'}"


def explain(a: dict[str, Any]) -> str:
    """Plain-language explanation built only from the alert's own fields."""
    where = _join(list(a["counties"]))
    when = _span(list(a["weeks"]))
    lead = {
        "displacement": (
            f"Possible displacement: presence fell in {_units(a['drops'])} and rose in "
            f"{_units(a['rises'])} across {where} in {when}."
        ),
        "surge": (
            f"Possible surge: presence rose in {_units(a['rises'])} in {where} in {when}, "
            "then fell back."
        ),
        "outage": (
            f"Possible network outage: availability dropped and presence dipped in {where} "
            f"in {when} ({_units(a['n_units'])} flagged)."
        ),
        "unclassified": (
            f"Unusual presence change in {_units(a['n_units'])} in {where} in {when}; "
            "it matches none of the displacement, surge or outage rules."
        ),
    }[a["type"]]
    return (
        f"{lead} The largest gap from the one-step forecast was z = {abs(a['z']):.2f} "
        f"({'below' if a['z'] < 0 else 'above'} forecast) in {a['peak_unit_name']}. "
        "Computed from noisy DP releases of synthetic data; a single flag can be noise."
    )


def _severity(z: float) -> str:
    bands = get_config().ai.alerts.severity_z
    return "high" if abs(z) >= bands["high"] else "medium" if abs(z) >= bands["medium"] else "low"


# evaluation ------------------------------------------------------------------------------------
def evaluate(
    alerts: Sequence[dict[str, Any]],
    events: Sequence[SynthEvent],
    county_codes: dict[str, int],
    adjacency: dict[int, set[int]],
    weeks_evaluated: Sequence[dt.date],
    return_weeks: dict[str, int],
    expected_type: dict[str, str] = EXPECTED_TYPE,
    target_false: float = TARGET_FALSE_PER_10_WEEKS,
) -> dict[str, Any]:
    """Recall on the public event list and false alerts per 10 evaluated weeks.

    An alert belongs to an event when one of its weeks falls in the event window (start to
    end plus the event's return weeks) and it touches the event's counties or their neighbours.
    An event is detected when an alert in its window touches the event's own counties.
    """
    attributed: set[str] = set()
    rows: list[dict[str, Any]] = []
    for ev in events:
        core = {county_codes[c] for c in ev.counties if c in county_codes}
        zone = core | {n for c in core for n in adjacency.get(c, set())}
        end = ev.start_week + dt.timedelta(weeks=ev.weeks + return_weeks.get(ev.type, 0))
        hits, detecting = [], []
        for a in alerts:
            in_window = any(ev.start_week <= dt.date.fromisoformat(w) < end for w in a["weeks"])
            codes = set(a["county_codes"])
            if in_window and codes & zone:
                hits.append(a)
                if codes & core:
                    detecting.append(a)
        attributed.update(a["id"] for a in hits)
        rows.append(
            {
                "type": ev.type,
                "counties": list(ev.counties),
                "start_week": ev.start_week.isoformat(),
                "window_end": end.isoformat(),
                "expected_alert_type": expected_type[ev.type],
                "detected": bool(detecting),
                "type_matched": any(a["type"] == expected_type[ev.type] for a in detecting),
                "alert_ids": [a["id"] for a in hits],
            }
        )
    detected = sum(bool(r["detected"]) for r in rows)
    false = [a["id"] for a in alerts if a["id"] not in attributed]
    n_weeks = len(weeks_evaluated)
    per10 = round(10 * len(false) / n_weeks, 2) if n_weeks else 0.0
    return {
        "recall": {
            "detected": detected,
            "events": len(rows),
            "share": round(detected / len(rows), 4) if rows else 0.0,
        },
        "false_alerts": {"count": len(false), "weeks_evaluated": n_weeks, "per_10_weeks": per10},
        "false_alert_ids": false,
        "type_matched": sum(bool(r["type_matched"]) for r in rows),
        "events": rows,
        "targets": {
            "recall": f"{len(rows)}/{len(rows)}",
            "false_alerts_per_10_weeks": target_false,
            "met": detected == len(rows) and per10 <= target_false,
        },
    }


# build -----------------------------------------------------------------------------------------
def build(
    releases_dir: Path,
    units: pd.DataFrame,
    census: pd.DataFrame,
    adjacency: dict[int, set[int]],
    out_dir: Path,
    county_codes: dict[str, int] | None = None,
) -> dict[str, Any]:
    cfg = get_config()
    ai, ac = cfg.ai, cfg.ai.alerts
    presence = inputs.load_presence_panel(releases_dir)
    network = inputs.load_network_panel(releases_dir)
    weeks = presence.weeks
    y = presence.frame.pivot(index="week", columns="unit_id", values="value").sort_index()
    unit_ids = [str(u) for u in y.columns]
    avail = (
        network.frame.pivot(index="week", columns="unit_id", values="availability_pct")
        .reindex(index=y.index, columns=y.columns)
        .to_numpy(float)
    )
    unit_tab, _ = base.calibrate(presence, units, census)
    info = unit_tab.set_index("unit_id").loc[unit_ids]
    pop = info["pop_est"].to_numpy(float)
    county_of = [int(c) for c in info["county_code"]]
    names = census.set_index("county_code")["county_name"].astype(str).to_dict()
    pres_ids = presence.frame.drop_duplicates("week").set_index("week")["release_id"].to_dict()
    net_ids = network.frame.drop_duplicates("week").set_index("week")["release_id"].to_dict()

    yv = y.to_numpy(float)
    resid = yv - one_step_forecasts(yv, ac.ets_grid, ac.min_fit_weeks)
    z = robust_z(resid, ac.trailing_weeks, ac.robust_scale, ac.residual_tail)
    net = network_drops(avail, ac.trailing_weeks, ac.network_mad_k)
    flag = np.isfinite(z) & (np.abs(np.nan_to_num(z)) >= ai.anomaly_robust_z)
    flag &= (pop >= ai.anomaly_min_population)[None, :]
    points = [(int(t), int(u), float(z[t, u])) for t, u in zip(*np.nonzero(flag), strict=True)]

    alerts = []
    for ev in group_events(points, county_of, adjacency):
        t_peak, u_peak, z_peak = max(ev, key=lambda p: (abs(p[2]), -p[0], -p[1]))
        ws = sorted({weeks[t] for t, _, _ in ev})
        us = sorted({u for _, u, _ in ev})
        codes = sorted({county_of[u] for u in us})
        kind = classify(ev, net, ac.surge_revert_weeks)
        has_net = any(net[t, u] for t, u, _ in ev)
        a: dict[str, Any] = {
            "id": "",
            "type": kind,
            "severity": _severity(z_peak),
            "weeks": [w.isoformat() for w in ws],
            "units": [unit_ids[u] for u in us],
            "unit_names": [str(info["unit_name"].iloc[u]) for u in us],
            "counties": [names[c] for c in codes],
            "county_codes": codes,
            "n_units": len(us),
            "drops": len({u for _, u, zz in ev if zz < 0}),
            "rises": len({u for _, u, zz in ev if zz > 0}),
            "z": round(z_peak, 2),
            "peak_unit": unit_ids[u_peak],
            "peak_unit_name": str(info["unit_name"].iloc[u_peak]),
            "peak_week": weeks[t_peak].isoformat(),
            "network_alert": bool(has_net),
            "release_ids": [pres_ids[w] for w in ws]
            + ([net_ids[w] for w in ws if w in net_ids] if has_net else []),
        }
        key = f"{a['weeks']}|{a['units']}".encode()
        a["id"] = f"ALR-{ws[0]:%Y%m%d}-{zlib.crc32(key):08x}"[:21]
        a["explanation"] = explain(a)
        alerts.append(a)

    z_weeks = [weeks[t] for t in range(len(weeks)) if np.isfinite(z[t]).any()]
    if county_codes is None:
        county_codes = {str(n): int(str(c)) for c, n in names.items()}
    # the price shock changes M-PESA only, never presence: economic.py scores it (04 §2b)
    events = [e for e in cfg.synth.events if e.type in EXPECTED_TYPE]
    evaluation = evaluate(alerts, events, county_codes, adjacency, z_weeks, ac.match_return_weeks)
    doc: dict[str, Any] = {
        "meta": {
            "synthetic": True,
            "datasets": ["presence_weekly", "network_weekly"],
            "release_ids": presence.release_ids + network.release_ids,
        },
        "method": {
            "signal": (
                "observed presence minus the one-step-ahead damped-trend ETS forecast "
                "(expanding window)"
            ),
            "robust_z": (
                f"median and MAD of the residuals over the trailing {ac.trailing_weeks} weeks; "
                f"{ac.residual_tail} tail model"
            ),
            "z_threshold": ai.anomaly_robust_z,
            "min_population": ai.anomaly_min_population,
            "population": "calibrated pop_est of the release unit (model estimate, 04 §3)",
            "network_rule": (
                f"availability below the trailing median by more than {ac.network_mad_k:g} MAD"
            ),
            "grouping": (
                "same week and same or adjacent county, or consecutive weeks in the same county"
            ),
            "types": {
                "displacement": (
                    "drops in some units with rises in other units of the same or adjacent counties"
                ),
                "surge": (
                    f"rises only, lasting at most {ac.surge_revert_weeks} weeks; "
                    "any drops after them are the reversion"
                ),
                "outage": "a presence drop in a unit-week that also has a network alert",
                "unclassified": "flags that match none of the rules",
            },
            "first_week_scored": z_weeks[0].isoformat() if z_weeks else None,
        },
        "alerts": alerts,
        "network_alerts": {
            "unit_weeks": int(net.sum()),
            "note": "network alerts become outage alerts only together with a presence drop",
        },
    }
    ev_doc = {
        "meta": {
            "synthetic": True,
            "truth_source": TRUTH_SOURCE,
            "alerts_file": "alerts.json",
            "release_ids": doc["meta"]["release_ids"],
        },
        **evaluation,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "alerts.json").write_text(
        json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (out_dir / "alerts_eval.json").write_text(
        json.dumps(ev_doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return {
        "alerts": len(alerts),
        "by_type": {k: sum(a["type"] == k for a in alerts) for k in TYPES},
        "recall": evaluation["recall"],
        "false_alerts": evaluation["false_alerts"],
        "targets_met": evaluation["targets"]["met"],
    }
