"""Base calibration (04 §3): synthetic-line presence to a people estimate per unit and county.

pop_est = value * scale_n / lines_per_person        (ADR 0011 §3.5)

scale_n comes from config; lines_per_person is the release unit's public line model (geo
build: expected real lines / KNBS 2026 prior population). Presence is the mean of the published
weekly `value` over every presence release, so the estimate is a post-processed DP quantity
(no further privacy cost).
"""

from __future__ import annotations

import numpy as np
import numpy.typing as npt
import pandas as pd

from mosaic.calibration.inputs import Panel
from mosaic.config import get_config


def pop_est(value: npt.ArrayLike, lines_per_person: npt.ArrayLike) -> npt.NDArray[np.float64]:
    v = np.asarray(value, dtype=float)
    return v * get_config().synth.scale_n / np.asarray(lines_per_person, dtype=float)


def bias_note(name: str, n_units: int, n_merged: int, urban_share: float) -> str:
    unit_word = "unit" if n_units == 1 else "units"
    merged = (
        f"{n_merged} of {n_units} release {unit_word} in {name} "
        f"{'is' if n_merged == 1 else 'are'} merged with a neighbour, "
        "so local detail is blurred there"
        if n_merged
        else f"None of the {n_units} release {unit_word} in {name} is merged"
    )
    return (
        f"{merged}. About {urban_share:.0%} of its 2026 population lives in urban units, "
        "where the "
        "model assumes higher phone access; the estimate leans on that assumption more where the "
        "urban share is high or low. Counts are synthetic phone lines scaled to people, not a "
        "headcount."
    )


def calibrate(
    panel: Panel, units: pd.DataFrame, census: pd.DataFrame
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(unit table, county table). Unit table: presence mean and pop_est per release unit.

    `census` is the KNBS 2026 reference (county_code, county_name, pop_2026; ADR 0011 §3.1)."""
    mean = panel.frame.groupby("unit_id", sort=True)["value"].mean().rename("presence_mean")
    u = units.merge(mean, left_on="unit_id", right_index=True, how="inner").sort_values("unit_id")
    if len(u) != len(mean):
        raise ValueError("release units in the panel do not match the geo release units")
    u["pop_est"] = pop_est(u["presence_mean"], u["lines_per_person"])
    u = u[
        [
            "unit_id",
            "unit_name",
            "county_code",
            "urban",
            "merged",
            "area_km2",
            "prior_pop_2026",
            "presence_mean",
            "pop_est",
        ]
    ]
    u = u.reset_index(drop=True)

    rows = []
    names = census.set_index("county_code")["county_name"]
    pops = census.set_index("county_code")["pop_2026"]
    for code, g in u.groupby("county_code", sort=True):
        prior = g["prior_pop_2026"].sum()
        urban_share = float(g.loc[g["urban"], "prior_pop_2026"].sum() / prior) if prior > 0 else 0.0
        n, m = len(g), int(g["merged"].sum())
        name = str(names[code])
        rows.append(
            {
                "county_code": int(str(code)),
                "county_name": name,
                "n_units": n,
                "presence_mean": float(g["presence_mean"].sum()),
                "pop_est": float(g["pop_est"].sum()),
                "knbs_pop_2026": int(pops[code]),
                "area_km2": float(g["area_km2"].sum()),
                "urban_share": urban_share,
                "merged_share": m / n,
                "bias_note": bias_note(name, n, m, urban_share),
            }
        )
    counties = pd.DataFrame(rows)
    counties["ratio_to_knbs_2026"] = counties["pop_est"] / counties["knbs_pop_2026"]
    return u, counties
