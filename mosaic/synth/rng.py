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
    # 204 retired (sim_mpesa_user, replaced by sim_mpesa_second in ADR 0011)
    "sim_mobility_propensity": 205,
    "sim_mpesa_second": 206,
    # stage: dynamics (03 §2.3-2.5)
    "pastoral_seasonal": 301,
    "event_drought": 311,
    "event_flood": 312,
    "event_surge": 313,
    "week_away": 321,
    "week_destination": 322,
    "week_present_site": 323,
    "week_outage": 324,
    "mpesa_txn": 401,
    "mpesa_txn_second": 402,
    "mpesa_county_mix": 403,
    "mpesa_event_response": 404,
    "mpesa_category": 405,
    "mpesa_band": 406,
    "site_availability": 501,
}


def rng_for(step: str) -> np.random.Generator:
    """The generator for one named step. Unknown steps raise KeyError."""
    return np.random.default_rng(get_config().seed + OFFSET[step])
