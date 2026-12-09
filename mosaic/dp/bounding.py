"""Contribution bounding (02 §2-3). Pure: no file I/O."""

from __future__ import annotations

import pandas as pd


def bound_contributions(
    df: pd.DataFrame, key: str, max_per_unit: int, order: str = "week"
) -> pd.DataFrame:
    """Keep each privacy unit's first `max_per_unit` rows by `order` (deterministic).

    Ties on `order` are broken by the remaining columns, so the result does not depend on
    the input row order. The result is sorted by `order`, then `key`.
    """
    if max_per_unit < 1:
        raise ValueError("max_per_unit must be >= 1")
    rest = [c for c in df.columns if c not in (order, key)]
    ranked = df.sort_values([order, key, *rest], kind="mergesort")
    kept = ranked[ranked.groupby(key, sort=False).cumcount() < max_per_unit]
    return kept.reset_index(drop=True)
