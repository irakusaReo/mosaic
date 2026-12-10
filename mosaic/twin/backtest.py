"""Drought back-test of the county twin (05 §5), pipeline-time: `make twin` (stage backtest).

The drought counties are re-calibrated on releases that end strictly before the drought start
detected by the P13 alerts (or the configured start, if no alert matched). The `displacement`
scenario (drought, configured severity, all rural units) then runs over the configured drought
window and is scored against the DP presence releases observed in that window: Spearman rho of
unit changes and the share of units whose observed change lies inside the p5-p95 band. Changes
are relative to each unit's pre-event level, so the score does not depend on the population
scale. Nothing here is tuned on the test window; a missed target is reported as a shortfall.
"""

from __future__ import annotations

import datetime as dt
import json
import tempfile
from pathlib import Path
from typing import Any

import numpy as np

from mosaic.calibration import inputs
from mosaic.config import get_config
from mosaic.twin.calibrate import AI_DIR, OUT_DIR, build, drought_window
from mosaic.twin.model import CountyTwin, TwinCalibration
from mosaic.twin.scenarios import blocked_kernel

LABEL = "Twin back-test (synthetic, DP-derived). Scenario skill check, not a forecast."


def _spearman(a: np.ndarray, b: np.ndarray) -> float:
    ra = np.argsort(np.argsort(a, kind="stable"), kind="stable").astype(float)
    rb = np.argsort(np.argsort(b, kind="stable"), kind="stable").astype(float)
    return float(np.corrcoef(ra, rb)[0, 1])


def _simulate(cal: TwinCalibration, affected: set[int], severity: float, weeks: int) -> np.ndarray:
    """Relative change of each unit, mean over the window vs week 0: (replications, units)."""
    cfg = get_config()
    kernel = blocked_kernel(cal, affected)
    out = []
    for r in range(cfg.twin.replications):
        m = CountyTwin(cal, seed=cfg.seed + cfg.twin.seed_offset + r, displaced_kernel=kernel)
        for a in m.agents:
            if a.home in affected and m.rng.random() < severity:
                a.displaced = True
        start = m.unit_population()
        pops = []
        for _ in range(weeks):
            m.step()
            pops.append(m.unit_population())
        out.append(np.mean(pops, axis=0) / np.maximum(start, 1e-9) - 1)
    return np.array(out)


def run(
    releases_dir: Path = inputs.RELEASES_DIR,
    geo_dir: Path = inputs.GEO_DIR,
    ai_dir: Path = AI_DIR,
    out_path: Path = OUT_DIR / "backtest.json",
) -> dict[str, Any]:
    cfg = get_config()
    t = cfg.twin
    event = next(e for e in cfg.synth.events if e.type == "drought")
    window = drought_window(ai_dir)
    cutoff: dt.date = window["start"] if window["source"] == "alerts" else event.start_week
    census = inputs.load_census()
    codes = {
        str(n): int(c) for c, n in zip(census["county_code"], census["county_name"], strict=True)
    }
    counties = sorted(codes[n] for n in event.counties)

    with tempfile.TemporaryDirectory() as tmp:
        build(releases_dir, geo_dir, ai_dir, Path(tmp), before=cutoff, only=set(counties))
        docs = {c: json.loads((Path(tmp) / f"{c}.json").read_text()) for c in counties}

    panel = inputs.load_presence_panel(releases_dir)
    frame = panel.frame
    pre_weeks = [w for w in panel.weeks if w < cutoff][-t.baseline_weeks :]
    w_start = event.start_week
    w_end = w_start + dt.timedelta(weeks=event.weeks)
    base = frame[frame["week"].isin(pre_weeks)].groupby("unit_id")["value"].mean()
    in_window = (frame["week"] >= w_start) & (frame["week"] < w_end)
    obs = frame[in_window].groupby("unit_id")["value"].mean()
    window_ids = frame[in_window].drop_duplicates("release_id")["release_id"].tolist()

    rows: list[dict[str, Any]] = []
    sims, observed = [], []
    calib_ids: list[str] = []
    for code in counties:
        doc = docs[code]
        cal = TwinCalibration.from_dict(doc)
        calib_ids += doc["meta"]["release_ids"]
        affected = {i for i, u in enumerate(doc["units"]) if not u["urban"]}
        sim = _simulate(cal, affected, t.backtest.severity, event.weeks)
        for i, u in enumerate(doc["units"]):
            uid = u["unit_id"]
            pre = float(base.get(uid, 0.0))
            if pre <= 0:
                continue  # no pre-event level to compare against
            o = float(obs.get(uid, 0.0)) / pre - 1
            p5, p50, p95 = (float(np.percentile(sim[:, i], q)) for q in (5, 50, 95))
            rows.append(
                {
                    "unit_id": uid,
                    "unit_name": u["unit_name"],
                    "county_code": code,
                    "county_name": doc["meta"]["county_name"],
                    "urban": u["urban"],
                    "affected": i in affected,
                    "observed_change": round(o, 4),
                    "simulated_change": {
                        "p5": round(p5, 4),
                        "p50": round(p50, 4),
                        "p95": round(p95, 4),
                    },
                    "inside_band": bool(p5 <= o <= p95),
                }
            )
            sims.append(p50)
            observed.append(o)

    rho = round(_spearman(np.array(observed), np.array(sims)), 4)
    coverage = round(sum(r["inside_band"] for r in rows) / len(rows), 4)
    b = t.backtest
    met = rho >= b.target_spearman and coverage >= b.target_coverage
    shortfall = []
    if rho < b.target_spearman:
        shortfall.append(f"Spearman rho {rho:.2f} is below the target {b.target_spearman:.2f}.")
    if coverage < b.target_coverage:
        shortfall.append(
            f"Coverage {coverage:.0%} is below the target {b.target_coverage:.0%}: the p5-p95 "
            "bands show seed noise only, not model or DP error."
        )
    report: dict[str, Any] = {
        "meta": {
            "synthetic": True,
            "release_ids": list(dict.fromkeys(calib_ids + window_ids)),
        },
        "label": LABEL,
        "drought_window_source": window["source"],
        "calibration_cutoff": str(cutoff),
        "calibration_release_ids": list(dict.fromkeys(calib_ids)),
        "observed_release_ids": window_ids,
        "baseline_weeks": [str(pre_weeks[0]), str(pre_weeks[-1])],
        "scored_window": {
            "start_week": str(w_start),
            "weeks": event.weeks,
            "counties": list(event.counties),
            "note": "Scored on the configured drought window and counties, the same public "
            "truth the P13 alert evaluation uses; the alert-detected window is a single week "
            "in one county and too thin to score.",
        },
        "scenario": {
            "type": "displacement",
            "drought_type": "drought",
            "severity": b.severity,
            "affected": "all rural units",
            "replications": t.replications,
        },
        "method": "Unit change = mean presence over the window / mean presence over the "
        f"{t.baseline_weeks} weeks before the cutoff - 1 (observed); mean simulated population "
        "over the window / week-0 population - 1 (simulated, per replication).",
        "targets": {"spearman_rho": b.target_spearman, "coverage": b.target_coverage},
        "spearman_rho": rho,
        "coverage": coverage,
        "n_units": len(rows),
        "met": met,
        "shortfall": shortfall,
        "units": rows,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report
