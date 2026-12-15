"""Public merge rule for presence release units (02 §1).

Uses PUBLIC expectations only (the ADM2 population prior), never synthetic truth:
expected_sims = expected_lines / scale_n, where expected_lines is the public line model
(mosaic.geo.lines, ADR 0011 §3.2) and scale_n real lines make one synthetic line.
In each county, ADM2 units below `min_expected_sims_per_unit` merge into one unit
`M-{county_code}` ("{County}: other areas"). If that unit is still below the threshold,
it is folded into the county's largest ADM2 (largest prior population, then largest area).
"""

from __future__ import annotations

import pandas as pd

from mosaic.config import get_config


def adm2_unit_id(adm2_id: int) -> str:
    return f"U-{adm2_id:03d}"


def merged_unit_id(county_code: int) -> str:
    return f"M-{county_code:02d}"


def expected_sims(expected_lines: float) -> float:
    """Expected synthetic lines for `expected_lines` real lines (ADR 0011 §3.6)."""
    return expected_lines / get_config().synth.scale_n


def build_release_units(adm2: pd.DataFrame, threshold: float) -> tuple[pd.Series, pd.DataFrame]:
    """Return (release unit id per ADM2 row, release unit table).

    `adm2` needs adm2_id, adm2_name, county_code, county_name, prior_pop, prior_pop_2026,
    expected_lines, urban and area_km2.
    """
    df = adm2.copy()
    df["expected_sims"] = [expected_sims(float(v)) for v in df["expected_lines"]]
    df["release_unit_id"] = [adm2_unit_id(int(i)) for i in df["adm2_id"]]
    df["release_unit_name"] = df["adm2_name"]

    for _, county in df.groupby("county_code", sort=True):
        is_small = county["expected_sims"] < threshold
        small = county.index[is_small]
        if len(small) == 0:
            continue
        code = int(county["county_code"].iloc[0])
        if float(county["expected_sims"][is_small].sum()) >= threshold:
            df.loc[small, "release_unit_id"] = merged_unit_id(code)
            df.loc[small, "release_unit_name"] = f"{county['county_name'].iloc[0]}: other areas"
        else:
            ranked = county.sort_values(["prior_pop", "area_km2"], ascending=False)
            largest = ranked.index[0]
            df.loc[small, "release_unit_id"] = df.loc[largest, "release_unit_id"]
            df.loc[small, "release_unit_name"] = df.loc[largest, "release_unit_name"]

    grouped = df.groupby("release_unit_id", sort=True)
    units = pd.DataFrame(
        {
            "unit_id": list(grouped.groups),
            "unit_name": grouped["release_unit_name"].first().to_numpy(),
            "county_code": grouped["county_code"].first().astype("int16").to_numpy(),
            "n_adm2": grouped.size().astype("int16").to_numpy(),
            "prior_pop": grouped["prior_pop"].sum().to_numpy(),
            "prior_pop_2026": grouped["prior_pop_2026"].sum().to_numpy(),
            "area_km2": grouped["area_km2"].sum().to_numpy(),
            "expected_lines": grouped["expected_lines"].sum().to_numpy(),
            "expected_sims": grouped["expected_sims"].sum().to_numpy(),
        }
    )
    units["lines_per_person"] = units["expected_lines"] / units["prior_pop_2026"]
    units["merged"] = units["n_adm2"] > 1
    units.loc[units["unit_id"].str.startswith("M-"), "merged"] = True
    units["density_prior"] = units["prior_pop"] / units["area_km2"]
    units["urban"] = units["density_prior"] >= get_config().geo.urban_density_per_km2
    return df["release_unit_id"].reset_index(drop=True), units
