"""Synthetic M-PESA transactions by category and value band (03 §2.4, ADR 0012 §3).

SYNTHETIC data only. Every share, multiplier and probability is an ASSUMPTION from config.
Lines are grouped by (home county, urban or rural): all lines of a group share one category mix,
so a week needs one probability row per group and one multinomial split per line.
"""

from __future__ import annotations

import datetime as dt
import itertools
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import numpy as np
import pyarrow as pa

from mosaic.config import MosaicConfig, SynthEvent
from mosaic.synth.rng import rng_for

CodesOf = Callable[[list[str]], list[int]]
Intensity = Callable[[SynthEvent, int], float]


def split_counts(
    n: np.ndarray, group_probs: np.ndarray, group: np.ndarray, rng: np.random.Generator
) -> np.ndarray:
    """Multinomial split of each n[i] over the columns of group_probs[group[i]], as int16.

    Sequential binomials: each column is drawn from what is left, the last takes the rest.
    """
    k = group_probs.shape[1]
    left = n.astype(np.int32)
    remaining = np.cumsum(group_probs[:, ::-1], axis=1)[:, ::-1]  # share of this column onwards
    cond = np.clip(group_probs / np.maximum(remaining, 1e-12), 0.0, 1.0)
    out = np.empty((len(n), k), dtype=np.int16)
    for j in range(k - 1):
        out[:, j] = rng.binomial(left, cond[group, j])
        left -= out[:, j]
    out[:, -1] = left
    return out


N_CHUNKS = 8  # fixed, so the draws never depend on how many CPUs the machine has


class LineSplitter:
    """split_counts over all lines, in fixed chunks that each own a child random stream.

    NumPy releases the GIL while drawing, so the chunks run in threads. The chunk count is
    constant, which keeps the output identical on any machine.
    """

    def __init__(self, step: str, n: int) -> None:
        self.pool = ThreadPoolExecutor()  # one pool for the whole build
        self.rngs = rng_for(step).spawn(N_CHUNKS)
        edges = np.linspace(0, n, N_CHUNKS + 1).astype(int)
        self.parts = [slice(a, b) for a, b in itertools.pairwise(edges)]

    def split(self, n: np.ndarray, group_probs: np.ndarray, group: np.ndarray) -> np.ndarray:
        out = np.empty((len(n), group_probs.shape[1]), dtype=np.int16)

        def run(i: int) -> None:
            p = self.parts[i]
            out[p] = split_counts(n[p], group_probs, group[p], self.rngs[i])

        list(self.pool.map(run, range(N_CHUNKS)))
        return out


@dataclass(frozen=True)
class MpesaWorld:
    cfg: MosaicConfig
    counties: np.ndarray  # county codes, sorted
    group: np.ndarray  # (N,) group index per line = 2 * county position + urban
    mix: np.ndarray  # (G, C) category mix per group with no event
    log_response: dict[int, np.ndarray]  # event index -> (G, C) log multiplier at full intensity
    events: list[SynthEvent]
    intensity: Intensity

    @classmethod
    def build(
        cls,
        cfg: MosaicConfig,
        home_county: np.ndarray,
        home_urban: np.ndarray,
        codes_of: CodesOf,
        intensity: Intensity,
    ) -> MpesaWorld:
        m, cats = cfg.synth.mpesa, cfg.economic.categories
        counties = np.unique(home_county)
        pos = np.searchsorted(counties, home_county)
        group = (pos * 2 + home_urban).astype(np.int16)
        rng = rng_for("mpesa_county_mix")
        base = np.array([[m.category_mix[u][c] for c in cats] for u in ("rural", "urban")])
        mix = np.concatenate(
            [
                np.stack([rng.dirichlet(row * m.county_mix_concentration) for row in base])
                for _ in counties
            ]
        )
        # one response factor per county and event, so counties react more or less strongly
        rng = rng_for("mpesa_event_response")
        lo, hi = m.event_response_range
        events = [e for e in cfg.synth.events if e.type in m.event_multipliers]
        log_response = {}
        for i, e in enumerate(events):
            factor = rng.uniform(lo, hi, len(counties))
            hit = np.isin(counties, codes_of(e.counties))
            log_m = np.log([m.event_multipliers[e.type][c] for c in cats])
            log_response[i] = np.repeat(np.where(hit, factor, 0.0), 2)[:, None] * log_m[None, :]
        return cls(cfg, counties, group, mix, log_response, events, intensity)

    def week(self, w: int) -> tuple[np.ndarray, np.ndarray]:
        """(volume multiplier per group, category mix per group) in week w."""
        log_m = np.zeros_like(self.mix)
        for i, e in enumerate(self.events):
            f = self.intensity(e, w)
            if f > 0:
                log_m = log_m + f * self.log_response[i]
        weighted = self.mix * np.exp(log_m)
        volume = weighted.sum(axis=1)
        return volume, weighted / volume[:, None]

    def band_probs(self, category_totals: np.ndarray, weeks: list[int]) -> np.ndarray:
        """Value-band probabilities per group for a month: the group's realised category mix
        times each category's bands, shifted down a band while a drought lasts."""
        m = self.cfg.synth.mpesa
        bands = np.array([m.band_probs[c] for c in self.cfg.economic.categories])
        total = np.maximum(category_totals.sum(axis=1, keepdims=True), 1)
        p = (category_totals / total) @ bands
        shift = np.zeros(len(p))
        for i, e in enumerate(self.events):
            if e.type == "drought":
                hit = (self.log_response[i] != 0).any(axis=1)
                mean = float(np.mean([self.intensity(e, w) for w in weeks]))
                shift += np.where(hit, m.drought_band_shift * mean, 0.0)
        moved = p[:, 1:] * shift[:, None]
        p[:, 1:] -= moved
        p[:, :-1] += moved
        empty = category_totals.sum(axis=1) == 0
        p[empty] = bands.mean(axis=0)
        out: np.ndarray = p / p.sum(axis=1, keepdims=True)
        return out


def month_weeks(start: dt.date, n_weeks: int) -> list[list[int]]:
    """Week indices per calendar month of the week's Monday, in order (02 §2)."""
    months: dict[tuple[int, int], list[int]] = {}
    for w in range(n_weeks):
        d = start + dt.timedelta(weeks=w)
        months.setdefault((d.year, d.month), []).append(w)
    return list(months.values())


def weekly_schema(cfg: MosaicConfig) -> pa.Schema:
    return pa.schema(
        [
            ("week", pa.int16()),
            ("sim_idx", pa.int32()),
            ("county_code", pa.int16()),
            ("txn", pa.int32()),
            *[(c, pa.int16()) for c in cfg.economic.categories],
        ]
    )


def bands_schema(cfg: MosaicConfig) -> pa.Schema:
    return pa.schema(
        [
            ("month", pa.int16()),
            ("sim_idx", pa.int32()),
            ("county_code", pa.int16()),
            *[(b, pa.int16()) for b in cfg.economic.bands],
        ]
    )
