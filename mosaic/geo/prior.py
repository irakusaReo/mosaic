"""ADM2 population prior: a PUBLIC model, not census data (03 §1.6, ASSUMPTION).

Within each county, w = area_km2 ** 0.35 (w = 1 for Nairobi and Mombasa), and
prior_pop = county_pop * w / sum(w). Then density_prior = prior_pop / area_km2 and
urban = density_prior >= urban_density_per_km2.
"""

from __future__ import annotations

from collections.abc import Mapping

import pandas as pd

from mosaic.geo.names import normalise_name

AREA_EXPONENT = 0.35  # 03 §1.6
EQUAL_WEIGHT_COUNTIES = frozenset({"nairobi", "mombasa"})  # 03 §1.6


def adm2_population_prior(
    adm2: pd.DataFrame, county_pop: Mapping[int, float], urban_density_per_km2: float
) -> pd.DataFrame:
    """Add weight, county_pop, prior_pop, density_prior and urban columns.

    `adm2` needs county_code, county_name and area_km2.
    """
    out = adm2.copy()
    city = out["county_name"].map(normalise_name).isin(EQUAL_WEIGHT_COUNTIES)
    out["weight"] = out["area_km2"] ** AREA_EXPONENT
    out.loc[city, "weight"] = 1.0
    out["county_pop"] = out["county_code"].map(county_pop)
    share = out["weight"] / out.groupby("county_code")["weight"].transform("sum")
    out["prior_pop"] = out["county_pop"] * share
    out["density_prior"] = out["prior_pop"] / out["area_km2"]
    out["urban"] = out["density_prior"] >= urban_density_per_km2
    return out
