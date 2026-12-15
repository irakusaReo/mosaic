"""Public line model (ADR 0011 §3.2-3.3). A model built from public inputs only.

Expected real one-month active lines per ADM2:
    lines(a) = prior_pop_2026(a) * access(urban|rural) * k
with access_urban : access_rural from config (ASSUMPTION, keeps the urban/rural phone-access
difference) and k solved so the national total equals config.synth.targets.lines [F-19].
prior_pop_2026 keeps each ADM2's within-county share of the 2019-based prior (03 §1.6) and
applies it to the KNBS mid-2026 county population (ADR 0011 §3.1).
"""

from __future__ import annotations

from collections.abc import Mapping

import numpy as np
import pandas as pd

from mosaic.config import get_config


def add_line_model(
    adm2: pd.DataFrame, county_pop_2026: Mapping[int, float], target_lines: float
) -> pd.DataFrame:
    """Add county_pop_2026, prior_pop_2026, lines_per_person and expected_lines.

    `adm2` needs county_code, county_pop, prior_pop and urban.
    """
    s = get_config().synth
    out = adm2.copy()
    out["county_pop_2026"] = out["county_code"].map(county_pop_2026).astype(float)
    out["prior_pop_2026"] = out["prior_pop"] / out["county_pop"] * out["county_pop_2026"]
    access = np.where(out["urban"].to_numpy(dtype=bool), s.phone_access_urban, s.phone_access_rural)
    k = target_lines / float((out["prior_pop_2026"] * access).sum())
    out["lines_per_person"] = access * k
    out["expected_lines"] = out["prior_pop_2026"] * out["lines_per_person"]
    return out
