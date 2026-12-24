"""Toy published-release trees for the AI layer tests (synthetic, tiny, built in tmp dirs)."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

UNITS = pd.DataFrame(
    {
        "unit_id": ["U-000", "U-001", "U-002", "U-003"],
        "unit_name": ["Alpha", "Beta", "Gamma", "Delta"],
        "county_code": [1, 1, 2, 2],
        "merged": [False, True, False, False],
        "urban": [True, False, False, True],
        "area_km2": [20.0, 400.0, 900.0, 30.0],
        "prior_pop": [200_000.0, 100_000.0, 150_000.0, 250_000.0],
        "prior_pop_2026": [220_000.0, 110_000.0, 165_000.0, 275_000.0],
        "lines_per_person": [0.95, 0.7, 0.7, 0.95],
    }
)


def write_presence_tree(root: Path, weeks: int = 104, seed: int = 3) -> Path:
    """data/releases/presence_weekly with `weeks` toy releases: manifest + parquet each."""
    rng = np.random.default_rng(seed)
    folder = root / "presence_weekly"
    folder.mkdir(parents=True)
    start = dt.date(2024, 12, 2)
    base = np.array([500.0, 300.0, 400.0, 700.0])
    t = np.arange(weeks)
    season = 25 * np.sin(2 * np.pi * t / 52)
    for w in range(weeks):
        ps = start + dt.timedelta(weeks=w)
        rid = f"MOS-PRS-{ps:%Y%m%d}-{w:06x}"
        vals = np.round(base + season[w] + rng.normal(0, 6, 4)).astype("int64")
        df = UNITS[["unit_id", "unit_name", "county_code", "merged"]].assign(
            value=vals, noisy_value=vals, display_value=[str(v) for v in vals], ci95_halfwidth=11.98
        )
        path = folder / f"{ps.isoformat()}__{rid}.parquet"
        df.to_parquet(path, index=False)
        manifest = {
            "release_id": rid,
            "dataset": "presence_weekly",
            "period_start": ps.isoformat(),
            "period_end": (ps + dt.timedelta(days=6)).isoformat(),
            "file_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "synthetic": True,
        }
        (folder / f"{rid}.manifest.json").write_text(json.dumps(manifest))
    return root


def write_network_tree(
    root: Path, weeks: int = 104, seed: int = 5, outage_week: int | None = None
) -> Path:
    """data/releases/network_weekly toy releases (availability per unit)."""
    rng = np.random.default_rng(seed)
    folder = root / "network_weekly"
    folder.mkdir(parents=True)
    start = dt.date(2024, 12, 2)
    for w in range(weeks):
        ps = start + dt.timedelta(weeks=w)
        rid = f"MOS-NET-{ps:%Y%m%d}-{w:06x}"
        avail = np.round(99.5 + rng.normal(0, 0.05, 4), 2)
        if outage_week is not None and w == outage_week:
            avail[3] = 65.0
        df = pd.DataFrame(
            {
                "unit_id": UNITS["unit_id"],
                "availability_pct": avail,
                "avg_throughput_mbps": 50.0,
                "peak_load_pct": 40.0,
                "sites": 5,
            }
        )
        path = folder / f"{ps.isoformat()}__{rid}.parquet"
        df.to_parquet(path, index=False)
        manifest = {
            "release_id": rid,
            "dataset": "network_weekly",
            "period_start": ps.isoformat(),
            "period_end": (ps + dt.timedelta(days=6)).isoformat(),
            "file_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "synthetic": True,
        }
        (folder / f"{rid}.manifest.json").write_text(json.dumps(manifest))
    return root


@pytest.fixture
def toy_releases(tmp_path: Path) -> Path:
    return write_presence_tree(tmp_path / "releases")


@pytest.fixture
def toy_releases_with_network(tmp_path: Path) -> Path:
    root = write_presence_tree(tmp_path / "releases")
    return write_network_tree(root, outage_week=80)


@pytest.fixture
def toy_units() -> pd.DataFrame:
    return UNITS.copy()


@pytest.fixture
def toy_census() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "county_code": [1, 2],
            "county_name": ["One", "Two"],
            "pop_2026": [990_000, 1_430_000],
        }
    )


def write_economic_tree(root: Path, weeks: int = 100, seed: int = 7, shock_week: int = 60) -> Path:
    """Toy MPX and MPC releases for 6 counties; county 1 falls 30% for 4 weeks from shock_week."""
    from mosaic.config import get_config

    cats = get_config().economic.categories
    mix = np.array([0.34, 0.2, 0.1, 0.16, 0.2])
    rng = np.random.default_rng(seed)
    start = dt.date(2024, 12, 2)
    codes = np.arange(1, 7)
    level = np.array([5e4, 8e4, 6e4, 9e4, 7e4, 4e4])
    for w in range(weeks):
        ps = start + dt.timedelta(weeks=w)
        season = 1.3 if ps.month == 12 else 1.0  # shared by every county
        cells = level[:, None] * mix[None, :] * season
        if shock_week <= w < shock_week + 4:
            cells[0] *= np.array([0.7, 0.4, 0.7, 0.6, 1.4])
        cells = cells * (1 + rng.normal(0, 0.002, cells.shape)) + rng.laplace(0, 50, cells.shape)
        tot = cells.sum(axis=1)
        frames = {
            "mpesa_index_weekly": (
                "MPX",
                100.0,
                pd.DataFrame({"county_code": codes, "noisy_sum": tot.round(2)}),
            ),
            "mpesa_category_weekly": (
                "MPC",
                50.0,
                pd.DataFrame(
                    {
                        "county_code": np.repeat(codes, len(cats)),
                        "category": cats * len(codes),
                        "noisy_sum": cells.round(2).ravel(),
                    }
                ),
            ),
        }
        for name, (short, scale, df) in frames.items():
            folder = root / name
            folder.mkdir(parents=True, exist_ok=True)
            rid = f"MOS-{short}-{ps:%Y%m%d}-{w:06x}"
            path = folder / f"{ps.isoformat()}__{rid}.parquet"
            df.to_parquet(path, index=False)
            manifest = {
                "release_id": rid,
                "dataset": name,
                "period_start": ps.isoformat(),
                "period_end": (ps + dt.timedelta(days=6)).isoformat(),
                "noise_scale": scale,
                "file_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "synthetic": True,
            }
            (folder / f"{rid}.manifest.json").write_text(json.dumps(manifest))
    return root


@pytest.fixture
def toy_economic(tmp_path: Path) -> Path:
    return write_economic_tree(tmp_path / "releases")
