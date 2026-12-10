"""05 §2: Mesa 3.x county twin (AgentSet activation, seeded replications, DataCollector)."""

from __future__ import annotations

import numpy as np
import pytest

from mosaic.twin import calibrate
from mosaic.twin.model import (
    CohortAgent,
    CountyTwin,
    TwinCalibration,
    load_calibration,
    run_replications,
)

TOY = {
    "meta": {
        "county_code": 99,
        "county_name": "Toy",
        "synthetic": True,
        "release_ids": ["MOS-PRS-x"],
    },
    "population": {"P_c": 900.0, "n_agents": 3, "weight": 300.0},
    "units": [
        {"unit_id": "U-A", "unit_name": "A", "baseline_share": 0.5, "drought_share": 0.5},
        {"unit_id": "U-B", "unit_name": "B", "baseline_share": 0.5, "drought_share": 0.5},
    ],
    "kernel": {
        "rows": [[0.8, 0.1], [0.1, 0.8]],
        "out_share": 0.1,
        "dest_codes": [1],
        "dest_probs": [1.0],
    },
    "cohorts": {
        "unit": [0, 0, 1],
        "x": [36.0, 36.1, 37.0],
        "y": [0.0, 0.1, 1.0],
        "weight": [300.0] * 3,
    },
}


def test_agents_are_registered_and_carry_the_cohort_state() -> None:
    m = CountyTwin(TwinCalibration.from_dict(TOY), seed=1)
    assert len(m.agents) == 3
    a = next(iter(m.agents))
    assert isinstance(a, CohortAgent)
    assert a.weight == 300.0 and a.displaced is False and a.unit_id in ("U-A", "U-B")


def test_weight_is_conserved_and_collected_each_step() -> None:
    m = CountyTwin(TwinCalibration.from_dict(TOY), seed=2)
    for _ in range(5):
        m.step()
    df = m.datacollector.get_model_vars_dataframe()
    assert len(df) == 6  # initial state + 5 steps
    for units, away in zip(df["unit_population"], df["away"], strict=True):
        assert sum(units) + away == pytest.approx(900.0)


def test_fixed_seed_is_deterministic_and_seeds_differ() -> None:
    cal = load_calibration(calibrate.OUT_DIR / "23.json")
    a = run_replications(cal, replications=3, horizon=4)
    b = run_replications(cal, replications=3, horizon=4)
    assert a["seeds"] == b["seeds"] and len(set(a["seeds"])) == 3
    np.testing.assert_array_equal(a["p50"], b["p50"])
    np.testing.assert_array_equal(a["p5"], b["p5"])
    assert np.all(a["p5"] <= a["p50"]) and np.all(a["p50"] <= a["p95"])
    assert a["p50"].shape == (5, len(cal.unit_ids))


def test_baseline_run_stays_near_the_calibrated_shares() -> None:
    cal = load_calibration(calibrate.OUT_DIR / "47.json")
    r = run_replications(cal, replications=5, horizon=8)
    end = r["p50"][-1] / r["p50"][-1].sum()
    assert np.abs(end - cal.baseline_share).max() < 0.05
