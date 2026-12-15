"""County population for mid-2026 (ADR 0011 §3.1). ASSUMPTION grounded in KNBS.

KNBS publishes county projections for 2025 and 2030 but no 2026 column [F-21]. Its national
mid-2026 figure (54,227,015 [F-20]) is exactly the straight line between its 2025 and 2030
totals, so each county is interpolated the same way, then rounded (largest remainder) so the
47 counties sum to the KNBS national total. The KNBS county rows sum 14 (2025) and 17 (2030)
people below the national rows (rounding in the source); the rounding step absorbs that.
"""

from __future__ import annotations

import numpy as np
import numpy.typing as npt


def interpolate_2026(
    pop_2025: npt.ArrayLike, pop_2030: npt.ArrayLike, national_total: int
) -> npt.NDArray[np.int64]:
    """Integer mid-2026 county populations summing exactly to `national_total`."""
    p25 = np.asarray(pop_2025, dtype=float)
    p30 = np.asarray(pop_2030, dtype=float)
    straight = p25 + (p30 - p25) / 5
    quotas = straight / straight.sum() * national_total
    base = np.floor(quotas).astype(np.int64)
    left = national_total - int(base.sum())
    order = np.lexsort((np.arange(len(quotas)), -(quotas - base)))  # ties: lower index first
    base[order[:left]] += 1
    return base
