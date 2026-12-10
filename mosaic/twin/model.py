"""County twin model (05 §2), Mesa 3.x as recorded in ADR-0008.

Runtime-safe: numpy and mesa only (no geospatial stack), so the API can run scenarios (P17).
Each agent is a cohort of `weight` people; it never stands for a real or synthetic SIM.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import mesa
import numpy as np

from mosaic.config import get_config

AWAY = -1  # unit index of a cohort that is outside the county this week


@dataclass(frozen=True)
class TwinCalibration:
    county_code: int
    county_name: str
    unit_ids: list[str]
    baseline_share: np.ndarray
    drought_share: np.ndarray
    rows: np.ndarray  # within-county kernel, shape (units, units); row sum = 1 - out_share
    out_share: float
    dest_codes: list[int]
    dest_probs: np.ndarray
    cohort_unit: np.ndarray
    cohort_x: np.ndarray
    cohort_y: np.ndarray
    cohort_weight: np.ndarray
    release_ids: list[str]

    @property
    def n_agents(self) -> int:
        return len(self.cohort_unit)

    @classmethod
    def from_dict(cls, doc: dict[str, Any]) -> TwinCalibration:
        k, c, units = doc["kernel"], doc["cohorts"], doc["units"]
        return cls(
            county_code=int(doc["meta"]["county_code"]),
            county_name=str(doc["meta"]["county_name"]),
            unit_ids=[u["unit_id"] for u in units],
            baseline_share=np.array([u["baseline_share"] for u in units], dtype=float),
            drought_share=np.array([u["drought_share"] for u in units], dtype=float),
            rows=np.array(k["rows"], dtype=float),
            out_share=float(k["out_share"]),
            dest_codes=[int(x) for x in k["dest_codes"]],
            dest_probs=np.array(k["dest_probs"], dtype=float),
            cohort_unit=np.array(c["unit"], dtype=int),
            cohort_x=np.array(c["x"], dtype=float),
            cohort_y=np.array(c["y"], dtype=float),
            cohort_weight=np.array(c["weight"], dtype=float),
            release_ids=list(doc["meta"]["release_ids"]),
        )

    def cumulative_kernel(self) -> np.ndarray:
        """Rows of [within-county units..., away], cumulative, for one uniform draw per step."""
        full = np.hstack([self.rows, np.full((len(self.unit_ids), 1), self.out_share)])
        cum: np.ndarray = np.cumsum(full, axis=1)
        cum[:, -1] = 1.0
        return cum


def load_calibration(path: Path) -> TwinCalibration:
    return TwinCalibration.from_dict(json.loads(path.read_text(encoding="utf-8")))


class CohortAgent(mesa.Agent):
    """A cohort of `weight` people with a home unit; `unit` is where it spends the week."""

    def __init__(self, model: CountyTwin, home: int, x: float, y: float, weight: float) -> None:
        super().__init__(model)
        self.home = home
        self.unit = home
        self.x: float | None = x
        self.y: float | None = y
        self.weight = weight
        self.displaced = False

    @property
    def unit_id(self) -> str | None:
        return None if self.unit == AWAY else self.model.cal.unit_ids[self.unit]

    def step(self) -> None:
        m: CountyTwin = self.model
        origin = self.unit if (self.displaced and self.unit != AWAY) else self.home
        j = int(np.searchsorted(m.kernel[origin], m.rng.random(), side="right"))
        if j >= len(m.cal.unit_ids):
            self.unit, self.x, self.y = AWAY, None, None
        else:
            self.unit = j
            self.x, self.y = m.position_in(j)


class CountyTwin(mesa.Model):
    """Agents built from a calibration; `step()` = `self.agents.shuffle_do("step")` (05 §2)."""

    def __init__(self, cal: TwinCalibration, seed: int, kernel: np.ndarray | None = None) -> None:
        super().__init__(rng=seed)
        self.cal = cal
        self.kernel = cal.cumulative_kernel() if kernel is None else kernel
        self._pool = [np.flatnonzero(cal.cohort_unit == i) for i in range(len(cal.unit_ids))]
        for i in range(cal.n_agents):
            CohortAgent(
                self,
                int(cal.cohort_unit[i]),
                float(cal.cohort_x[i]),
                float(cal.cohort_y[i]),
                float(cal.cohort_weight[i]),
            )
        self.datacollector = mesa.DataCollector(
            model_reporters={
                "unit_population": lambda m: m.unit_population().tolist(),
                "away": lambda m: m.away_population(),
            }
        )
        self.datacollector.collect(self)

    def position_in(self, unit: int) -> tuple[float, float]:
        """Coordinates of a calibrated cohort homed in `unit` (no polygons needed at runtime)."""
        pool = self._pool[unit]
        if len(pool) == 0:
            return float("nan"), float("nan")
        k = int(pool[int(self.rng.integers(len(pool)))])
        return float(self.cal.cohort_x[k]), float(self.cal.cohort_y[k])

    def _state(self) -> tuple[np.ndarray, np.ndarray]:
        units = np.fromiter((a.unit for a in self.agents), dtype=int, count=len(self.agents))
        weights = np.fromiter((a.weight for a in self.agents), dtype=float, count=len(self.agents))
        return units, weights

    def unit_population(self) -> np.ndarray:
        units, weights = self._state()
        here = units != AWAY
        out: np.ndarray = np.bincount(
            units[here], weights=weights[here], minlength=len(self.cal.unit_ids)
        )
        return out

    def away_population(self) -> float:
        units, weights = self._state()
        return float(weights[units == AWAY].sum())

    def step(self) -> None:
        self.agents.shuffle_do("step")
        self.datacollector.collect(self)


def run_replications(
    cal: TwinCalibration,
    replications: int | None = None,
    horizon: int | None = None,
    kernel: np.ndarray | None = None,
) -> dict[str, Any]:
    """Seeds `base_seed + r`; per week and unit, the median and 5th/95th percentiles (05 §2)."""
    cfg = get_config()
    reps = cfg.twin.replications if replications is None else replications
    weeks = cfg.twin.horizon_weeks if horizon is None else horizon
    base = cfg.seed + cfg.twin.seed_offset
    seeds = [base + r for r in range(reps)]
    runs = []
    for seed in seeds:
        m = CountyTwin(cal, seed=seed, kernel=kernel)
        for _ in range(weeks):
            m.step()
        runs.append(
            np.array(m.datacollector.get_model_vars_dataframe()["unit_population"].tolist())
        )
    arr = np.stack(runs)  # (replications, weeks + 1, units)
    return {
        "seeds": seeds,
        "unit_ids": cal.unit_ids,
        "p5": np.percentile(arr, 5, axis=0),
        "p50": np.median(arr, axis=0),
        "p95": np.percentile(arr, 95, axis=0),
    }
