"""Build the whole synthetic world (03 §2-4): population, then weekly dynamics.

SYNTHETIC data only; everything is written to the gitignored raw folder.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from mosaic.config import MosaicConfig, get_config
from mosaic.synth.dynamics import WEEKLY_FILES, build_dynamics
from mosaic.synth.population import GEO_DIR, RAW_DIR, build_population, write_manifest

POPULATION_FILES = ("sites.parquet", "sims.parquet")


def construction_check(cfg: MosaicConfig, out_dir: Path, geo_dir: Path) -> float:
    """r between KNBS 2026 county totals and synthetic lines scaled back up to people.

    A construction check, not validation: the lines were drawn from these totals.
    """
    units = pd.read_parquet(geo_dir / "units.parquet")
    sims = pd.read_parquet(out_dir / "sims.parquet", columns=["home_unit"])
    # people represented per synthetic line (ADR 0011 §3.5)
    per_sim = cfg.synth.scale_n / units["lines_per_person"].to_numpy()
    sims_per_unit = np.bincount(sims["home_unit"], minlength=len(units))
    est = (
        pd.Series(sims_per_unit[units["adm2_id"]] * per_sim)
        .groupby(units["county_code"].to_numpy())
        .sum()
    )
    census = units.groupby("county_code")["county_pop_2026"].first()
    return float(np.corrcoef(est.reindex(census.index), census)[0, 1])


def build_all(
    cfg: MosaicConfig | None = None, out_dir: Path = RAW_DIR, geo_dir: Path = GEO_DIR
) -> dict[str, Any]:
    cfg = cfg or get_config()
    t0 = time.perf_counter()
    summary = build_population(cfg, out_dir=out_dir, geo_dir=geo_dir)
    t1 = time.perf_counter()
    summary["event_effects_from_truth"] = build_dynamics(cfg, out_dir, geo_dir)
    t2 = time.perf_counter()
    manifest = write_manifest(
        cfg, out_dir, geo_dir, [*POPULATION_FILES, *WEEKLY_FILES], stage="all"
    )
    summary["row_counts"] = manifest["row_counts"]
    summary["construction_check_r"] = {
        "value": round(construction_check(cfg, out_dir, geo_dir), 5),
        "label": "construction check, not validation",
    }
    summary["stage_seconds"] = {"population": round(t1 - t0, 2), "dynamics": round(t2 - t1, 2)}
    return summary
