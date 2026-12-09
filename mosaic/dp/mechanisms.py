"""OpenDP mechanisms for Mosaic releases (02 §3-4). Pure: no file I/O.

API verified against opendp 0.16.0; see docs/adr/0007-opendp-api.md.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
import opendp.prelude as dp

from mosaic.config import get_config

dp.enable_features("contrib")

MAP_TOLERANCE = 1e-12


class PrivacyMapError(AssertionError):
    """The OpenDP privacy map exceeds the epsilon the release was built for."""


def _count_scale(contributions: int, epsilon: float) -> float:
    return contributions / epsilon  # L1 sensitivity of a count = contributions per unit


def _check_map(meas: Any, d_in: float, epsilon: float) -> None:
    spent = float(meas.map(d_in=d_in))
    if spent > epsilon + MAP_TOLERANCE:
        raise PrivacyMapError(f"privacy map {spent} > epsilon {epsilon} at d_in={d_in}")


def count_unknown_labels(labels: Sequence[str], categories: Sequence[str]) -> int:
    """True number of labels outside the public key set (must be 0 before release)."""
    allowed = set(categories)
    return sum(1 for label in labels if label not in allowed)


@dataclass(frozen=True)
class CountRelease:
    """Noisy counts per public category; the OpenDP 'unknown' bucket is dropped."""

    categories: tuple[str, ...]
    contributions: int
    epsilon: float
    scale: float
    measurement: Any

    def release(self, labels: Sequence[str]) -> np.ndarray[Any, np.dtype[np.int64]]:
        unknown = count_unknown_labels(labels, self.categories)
        if unknown:
            raise ValueError(f"{unknown} labels outside the public key set")
        noisy = self.measurement(list(labels))
        if len(noisy) != len(self.categories) + 1:
            raise RuntimeError("count_by_categories did not append exactly one unknown bucket")
        return np.asarray(noisy[:-1], dtype=np.int64)


@dataclass(frozen=True)
class SumRelease:
    """Vector Laplace over clipped per-category sums (L1 sensitivity = clip)."""

    n_categories: int
    clip: float
    epsilon: float
    scale: float
    measurement: Any

    def release(self, sums: Sequence[float]) -> np.ndarray[Any, np.dtype[np.float64]]:
        if len(sums) != self.n_categories:
            raise ValueError(f"expected {self.n_categories} sums, got {len(sums)}")
        return np.asarray(self.measurement([float(s) for s in sums]), dtype=np.float64)


def clip_and_sum(
    values: Sequence[float], category_idx: Sequence[int], n_categories: int, clip: float
) -> np.ndarray[Any, np.dtype[np.float64]]:
    """Per-category sums of values clipped to [0, clip]: the only input SumRelease should get.

    One row per privacy unit (e.g. one SIM-week), so each unit moves one sum by at most `clip`.
    """
    v = np.clip(np.asarray(values, dtype=np.float64), 0.0, clip)
    idx = np.asarray(category_idx, dtype=np.int64)
    if len(v) != len(idx):
        raise ValueError("values and category_idx differ in length")
    if len(idx) and (idx.min() < 0 or idx.max() >= n_categories):
        raise ValueError("category index out of range")
    return np.bincount(idx, weights=v, minlength=n_categories).astype(np.float64)


def make_count_release(
    categories: Sequence[str], contributions: int, epsilon: float
) -> CountRelease:
    if contributions < 1 or epsilon <= 0:
        raise ValueError("contributions must be >= 1 and epsilon > 0")
    scale = _count_scale(contributions, epsilon)
    space = dp.vector_domain(dp.atom_domain(T=str)), dp.symmetric_distance()
    meas = (
        space
        >> dp.t.then_count_by_categories(categories=list(categories))
        >> dp.m.then_laplace(scale=scale)
    )
    _check_map(meas, contributions, epsilon)
    return CountRelease(tuple(categories), contributions, epsilon, scale, meas)


def make_sum_release(n_categories: int, clip: float, epsilon: float) -> SumRelease:
    if n_categories < 1 or clip <= 0 or epsilon <= 0:
        raise ValueError("n_categories >= 1, clip > 0 and epsilon > 0 are required")
    scale = clip / epsilon
    meas = dp.m.make_laplace(
        dp.vector_domain(dp.atom_domain(T=float, nan=False)),
        dp.l1_distance(T=float),
        scale=scale,
    )
    _check_map(meas, float(clip), epsilon)
    return SumRelease(n_categories, float(clip), epsilon, scale, meas)


def ci95(scale: float) -> float:
    """95% half-width (approx., continuous Laplace) via OpenDP's accuracy helper."""
    alpha = get_config().dp.ci_alpha
    return float(dp.laplacian_scale_to_accuracy(scale, alpha=alpha))
