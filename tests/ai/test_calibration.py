"""04 §3: pop_est per unit and county, bias notes, ridge LOO R² and the honesty note."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from mosaic.ai import calibrate_ml
from mosaic.calibration import base, inputs
from mosaic.config import get_config

HONESTY = (
    "The synthetic world is generated from census totals, so this validates the pipeline, "
    "not real-world accuracy."
)


def test_honesty_note_is_verbatim() -> None:
    assert calibrate_ml.HONESTY_NOTE == HONESTY


def test_pop_est_formula_uses_share_access_and_scale() -> None:
    s = get_config().synth
    got = base.pop_est(np.array([100.0, 100.0]), np.array([True, False]))
    want = [
        100 / (s.safaricom_sim_share * s.phone_access_urban) * s.scale,
        100 / (s.safaricom_sim_share * s.phone_access_rural) * s.scale,
    ]
    assert got == pytest.approx(want)


def test_panel_reads_every_release_and_checks_hashes(toy_releases: Path) -> None:
    panel = inputs.load_presence_panel(toy_releases)
    assert len(panel.release_ids) == 104
    assert panel.frame.shape[0] == 104 * 4
    assert list(panel.frame.columns) == [
        "week",
        "release_id",
        "unit_id",
        "unit_name",
        "county_code",
        "merged",
        "value",
    ]
    # a tampered file must be refused
    victim = sorted((toy_releases / "presence_weekly").glob("*.parquet"))[0]
    victim.write_bytes(victim.read_bytes() + b"x")
    with pytest.raises(ValueError, match="SHA-256"):
        inputs.load_presence_panel(toy_releases)


def test_county_table_aggregates_units_and_writes_bias_notes(
    toy_releases: Path, toy_units: pd.DataFrame, toy_census: pd.DataFrame
) -> None:
    panel = inputs.load_presence_panel(toy_releases)
    units, counties = base.calibrate(panel, toy_units, toy_census)
    assert set(units.columns) >= {
        "unit_id",
        "county_code",
        "presence_mean",
        "pop_est",
        "urban",
        "merged",
    }
    one = counties.set_index("county_code").loc[1]
    assert one["pop_est"] == pytest.approx(units.loc[units.county_code == 1, "pop_est"].sum())
    assert one["merged_share"] == pytest.approx(0.5)
    # population-weighted urban share: 200k urban of 300k
    assert one["urban_share"] == pytest.approx(2 / 3)
    assert "1 of 2 release units" in one["bias_note"] and "67%" in one["bias_note"]


def test_loo_r2_matches_a_manual_leave_one_out() -> None:
    rng = np.random.default_rng(0)
    n = 20
    df = pd.DataFrame(
        {
            "county_code": range(1, n + 1),
            "presence_mean": rng.uniform(1e3, 1e4, n),
            "area_km2": rng.uniform(100, 5e4, n),
            "urban_share": rng.uniform(0, 1, n),
        }
    )
    df["census_pop"] = np.exp(np.log(df.presence_mean) + 5 + rng.normal(0, 0.1, n))
    res = calibrate_ml.ridge_loo(df, alpha=1.0)
    X, y = calibrate_ml.design(df)
    preds = []
    from sklearn.linear_model import Ridge
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    for i in range(n):
        keep = np.arange(n) != i
        m = make_pipeline(StandardScaler(), Ridge(alpha=1.0)).fit(X[keep], y[keep])
        preds.append(m.predict(X[i : i + 1])[0])
    p = np.array(preds)
    manual = 1 - ((y - p) ** 2).sum() / ((y - y.mean()) ** 2).sum()
    assert res["loo_r2"] == pytest.approx(manual)
    assert res["loo_r2"] > 0.9
    assert len(res["residuals"]) == n
    assert set(res) >= {"alpha", "features", "coef", "intercept", "loo_r2", "n", "residuals"}


def test_calibration_artefact_schema_and_reproducibility(
    tmp_path: Path, toy_releases: Path, toy_units: pd.DataFrame, toy_census: pd.DataFrame
) -> None:
    outs = []
    for k in range(2):
        out = tmp_path / f"out{k}"
        calibrate_ml.build(toy_releases, toy_units, toy_census, out, alpha=1.0)
        outs.append(out)
    a = json.loads((outs[0] / "calibration.json").read_text())
    b = json.loads((outs[1] / "calibration.json").read_text())
    assert a == b
    assert (outs[0] / "calibration_units.parquet").read_bytes() == (
        outs[1] / "calibration_units.parquet"
    ).read_bytes()
    assert a["honesty_note"] == HONESTY
    assert a["meta"]["synthetic"] is True
    assert len(a["meta"]["release_ids"]) == 104
    assert set(a) == {"meta", "honesty_note", "method", "national", "counties", "ridge"}
    assert set(a["counties"][0]) == {
        "county_code",
        "county_name",
        "n_units",
        "presence_mean",
        "pop_est",
        "census_pop_2019",
        "ratio_to_census",
        "urban_share",
        "merged_share",
        "bias_note",
        "ridge_loo_pred",
        "ridge_residual_log",
    }
