"""ML calibration (04 §3): ridge of log(census) on log(mean presence), log(area), urban share.

Leave-one-out across counties gives the reported R² and residuals. The ridge penalty comes
from config and is fixed before fitting; nothing is tuned on the LOO folds.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.model_selection import LeaveOneOut, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from mosaic.calibration import base, inputs
from mosaic.config import get_config

HONESTY_NOTE = (
    "The synthetic world is generated from census totals, so this validates the pipeline, "
    "not real-world accuracy."
)
FEATURES = ["log_presence_mean", "log_area_km2", "urban_share"]
COUNTY_FIELDS = [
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
]


def design(df: pd.DataFrame) -> tuple[npt.NDArray[np.float64], npt.NDArray[np.float64]]:
    X = np.column_stack(
        [np.log(df["presence_mean"]), np.log(df["area_km2"]), df["urban_share"]]
    ).astype(float)
    y = np.log(df["census_pop"].to_numpy(dtype=float))
    return X, y


def _model(alpha: float) -> Any:
    return make_pipeline(StandardScaler(), Ridge(alpha=alpha))


def ridge_loo(df: pd.DataFrame, alpha: float) -> dict[str, Any]:
    X, y = design(df)
    pred = cross_val_predict(_model(alpha), X, y, cv=LeaveOneOut())
    loo_r2 = 1.0 - float(((y - pred) ** 2).sum() / ((y - y.mean()) ** 2).sum())
    full = _model(alpha).fit(X, y)
    ridge = full.named_steps["ridge"]
    return {
        "alpha": alpha,
        "features": FEATURES,
        "target": "log_census_pop_2019",
        "standardised": True,
        "coef": [round(float(c), 6) for c in ridge.coef_],
        "intercept": round(float(ridge.intercept_), 6),
        "loo_r2": loo_r2,
        "n": len(y),
        "loo_pred_log": pred.tolist(),
        "residuals": (y - pred).tolist(),
    }


def build(
    releases_dir: Path,
    units: pd.DataFrame,
    census: pd.DataFrame,
    out_dir: Path,
    alpha: float | None = None,
) -> dict[str, Any]:
    """Write calibration.json and calibration_units.parquet; return a short summary."""
    alpha = get_config().ai.calibration_ridge_alpha if alpha is None else alpha
    panel = inputs.load_presence_panel(releases_dir)
    unit_tab, counties = base.calibrate(panel, units, census)
    ridge = ridge_loo(counties.rename(columns={"census_pop_2019": "census_pop"}), alpha)
    counties["ridge_loo_pred"] = np.exp(ridge.pop("loo_pred_log"))
    counties["ridge_residual_log"] = ridge.pop("residuals")
    ridge["loo_r2"] = round(ridge["loo_r2"], 4)
    ridge["residuals_note"] = (
        "log(census) minus the leave-one-out prediction, per county (residuals map)"
    )

    county_rows = [
        _round({str(k): v for k, v in r.items()})
        for r in counties[COUNTY_FIELDS].to_dict(orient="records")
    ]
    ridge["residuals"] = {str(c["county_code"]): c["ridge_residual_log"] for c in county_rows}
    s = get_config().synth
    doc: dict[str, Any] = {
        "meta": {
            "synthetic": True,
            "dataset": "presence_weekly",
            "release_ids": panel.release_ids,
            "inputs": [
                "data/releases/presence_weekly",
                "data/geo/release_units.parquet",
                get_config().geo.counties_csv,
            ],
        },
        "honesty_note": HONESTY_NOTE,
        "method": {
            "pop_est": (
                "mean weekly presence value / (safaricom_share * phone_access(urban)) * scale"
            ),
            "safaricom_share": s.safaricom_sim_share,
            "phone_access_urban": s.phone_access_urban,
            "phone_access_rural": s.phone_access_rural,
            "scale": s.scale,
            "urban_share": (
                "share of the county's census prior population living in urban release units"
            ),
            "note": "Model estimate from synthetic data; not a headcount.",
        },
        "national": {
            "pop_est": round(float(counties["pop_est"].sum())),
            "census_pop_2019": int(counties["census_pop_2019"].sum()),
        },
        "counties": county_rows,
        "ridge": ridge,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "calibration.json").write_text(
        json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    unit_tab.assign(
        presence_mean=unit_tab["presence_mean"].round(3), pop_est=unit_tab["pop_est"].round(1)
    ).drop(columns=["prior_pop"]).to_parquet(out_dir / "calibration_units.parquet", index=False)
    return {
        "counties": len(counties),
        "units": len(unit_tab),
        "loo_r2": ridge["loo_r2"],
        "national": doc["national"],
    }


def _round(row: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in row.items():
        if isinstance(v, (float, np.floating)):
            out[k] = round(
                float(v), 1 if k in ("pop_est", "ridge_loo_pred", "presence_mean") else 4
            )
        elif isinstance(v, np.integer):
            out[k] = int(v)
        else:
            out[k] = v
    return out
