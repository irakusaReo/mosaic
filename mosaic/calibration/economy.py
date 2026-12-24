"""Reader for the published M-PESA releases as county arrays (02 §4, ADR 0012).

Shared by the AI layer, the twin and the API, so an index, a change or a margin is computed in
one place. Everything here is post-processing of published DP values. Runtime-safe: pandas only.
"""

from __future__ import annotations

import datetime as dt
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
import pandas as pd

from mosaic.calibration.inputs import RELEASES_DIR, _sha256
from mosaic.config import get_config

Array = npt.NDArray[np.float64]
INDEX, CATEGORY, BANDS = "mpesa_index_weekly", "mpesa_category_weekly", "mpesa_bands_monthly"
NATIONAL = 0  # county_code used for the national series; real codes are 1 to 47


@dataclass(frozen=True)
class CountySeries:
    """Noisy sums of one dataset: (periods, counties, keys)."""

    dataset: str
    periods: list[dt.date]
    release_ids: list[str]
    codes: list[int]
    keys: list[str]
    sums: Array
    scale: float  # Laplace scale b of every cell

    @property
    def base(self) -> Array:
        """Mean of the first `index_base_weeks` noisy sums, (counties, keys): index 100."""
        out: Array = self.sums[: get_config().economic.index_base_weeks].mean(axis=0)
        return out

    def half(self, n_cells: int = 1) -> float:
        """95% bound of a sum of n cells: exact Laplace for one cell, else normal approximation."""
        if n_cells == 1:
            return self.scale * math.log(1 / get_config().dp.ci_alpha)
        return 1.96 * math.sqrt(2 * n_cells) * self.scale

    def select(self, code: int) -> tuple[Array, Array, float]:
        """(sums by period and key, base by key, 95% bound per cell) for a county or NATIONAL."""
        if code == NATIONAL:
            return self.sums.sum(axis=1), self.base.sum(axis=0), self.half(len(self.codes))
        i = self.codes.index(code)
        return self.sums[:, i, :], self.base[i], self.half()

    def index(self, code: int) -> tuple[Array, Array]:
        """(index, 95% half-width) by period and key; 100 = the base weeks."""
        sums, base, half = self.select(code)
        return sums / base * 100, np.broadcast_to(half / np.abs(base) * 100, sums.shape).copy()


def shares(sums: Array) -> Array:
    """Share of each key in its row, percent; negative noisy cells count as 0 (02 §4)."""
    v = np.maximum(sums, 0.0)
    total = v.sum(axis=-1, keepdims=True)
    out: Array = v / np.where(total > 0, total, 1.0) * 100
    return out


def change_pct(series: Array, lag: int) -> Array:
    """Percent change on the value `lag` rows earlier; NaN where there is none."""
    out = np.full(series.shape, np.nan)
    if len(series) > lag:
        out[lag:] = (series[lag:] / series[:-lag] - 1) * 100
    return out


def change_half(now: Array, then: Array, half: float) -> Array:
    """Approx. 95% bound, in points, of 100 * (now / then - 1), both noisy with bound `half`."""
    ratio = now / then
    out: Array = 100 * half / np.abs(then) * np.sqrt(1 + ratio**2)
    return out


def load_series(
    dataset: str, releases_dir: Path = RELEASES_DIR, before: dt.date | None = None
) -> CountySeries:
    """Every published release of an M-PESA dataset, hash-checked, as one array.

    before: only releases whose period ends before this date (used by back-tests).
    """
    eco = get_config().economic
    key_col, keys = {
        INDEX: (None, ["total"]),
        CATEGORY: ("category", eco.categories),
        BANDS: ("band", eco.bands),
    }[dataset]
    folder = releases_dir / dataset
    manifests: list[dict[str, Any]] = sorted(
        (json.loads(p.read_text(encoding="utf-8")) for p in folder.glob("*.manifest.json")),
        key=lambda m: str(m["period_start"]),
    )
    if before is not None:
        manifests = [m for m in manifests if dt.date.fromisoformat(m["period_end"]) < before]
    if not manifests:
        raise FileNotFoundError(f"no {dataset} releases in {folder}")
    rows, codes = [], None
    for m in manifests:
        path = folder / f"{m['period_start']}__{m['release_id']}.parquet"
        if _sha256(path) != m["file_sha256"]:
            raise ValueError(f"SHA-256 of {path.name} does not match its manifest")
        cols = ["county_code", "noisy_sum", *([key_col] if key_col else [])]
        df = pd.read_parquet(path, columns=cols)
        if key_col is None:
            wide = df.assign(key="total").pivot(
                index="county_code", columns="key", values="noisy_sum"
            )
        else:
            wide = df.pivot(index="county_code", columns=key_col, values="noisy_sum")
        wide = wide.sort_index()[keys]
        here = [int(c) for c in wide.index]
        if codes is not None and here != codes:
            raise ValueError(f"{path.name} covers different counties from the other releases")
        codes = here
        rows.append(wide.to_numpy(float))
    assert codes is not None
    return CountySeries(
        dataset=dataset,
        periods=[dt.date.fromisoformat(m["period_start"]) for m in manifests],
        release_ids=[str(m["release_id"]) for m in manifests],
        codes=codes,
        keys=list(keys),
        sums=np.stack(rows),
        scale=float(manifests[0]["noise_scale"]),
    )
