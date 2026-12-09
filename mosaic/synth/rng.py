"""Deterministic random streams for the synthetic world (03 §2, CLAUDE.md §7).

Every draw comes from numpy.random.default_rng(cfg.seed + OFFSET[step]). Offsets are fixed:
never renumber an existing step (that would change every file downstream); append new ones.
"""

from __future__ import annotations

import numpy as np

from mosaic.config import get_config

OFFSET: dict[str, int] = {
    # stage: population (03 §2.1-2.2)
    "site_points": 101,
    "site_capacity": 102,
    "sim_counts": 201,
    "sim_home_site": 202,
    "sim_pastoral": 203,
    "sim_mpesa_user": 204,
    "sim_mobility_propensity": 205,
}


def rng_for(step: str) -> np.random.Generator:
    """The generator for one named step. Unknown steps raise KeyError."""
    return np.random.default_rng(get_config().seed + OFFSET[step])
