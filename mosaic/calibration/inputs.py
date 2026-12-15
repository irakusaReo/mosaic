"""Readers for the only inputs the AI layer may use: published releases, seed and geo (04).

Every release file is checked against the SHA-256 in its manifest before it is used, so an
artefact can only be built from the exact files the catalogue published.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from mosaic.config import REPO_ROOT, get_config

DATA = REPO_ROOT / "data"
RELEASES_DIR = DATA / "releases"
GEO_DIR = DATA / "geo"
SEED_DIR = DATA / "seed"
INPUT_DIRS = (RELEASES_DIR, GEO_DIR, SEED_DIR)
ARTIFACTS_DIR = DATA / "artifacts" / "ai"

PANEL_COLUMNS = ["week", "release_id", "unit_id", "unit_name", "county_code", "merged", "value"]


@dataclass(frozen=True)
class Panel:
    """Weekly presence `value` per release unit, long format, sorted by week then unit."""

    frame: pd.DataFrame
    release_ids: list[str]

    @property
    def weeks(self) -> list[dt.date]:
        return sorted(set(self.frame["week"]))


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_releases(
    dataset: str, columns: list[str], releases_dir: Path = RELEASES_DIR
) -> tuple[pd.DataFrame, list[str]]:
    """Every published release of `dataset`, hash-checked; long frame with week and release_id."""
    folder = releases_dir / dataset
    manifests = sorted(folder.glob("*.manifest.json"))
    if not manifests:
        raise FileNotFoundError(f"no {dataset} releases in {folder}")
    frames = []
    for mpath in manifests:
        m = json.loads(mpath.read_text(encoding="utf-8"))
        path = folder / f"{m['period_start']}__{m['release_id']}.parquet"
        if _sha256(path) != m["file_sha256"]:
            raise ValueError(f"SHA-256 of {path.name} does not match its manifest")
        df = pd.read_parquet(path, columns=columns)
        df.insert(0, "release_id", m["release_id"])
        df.insert(0, "week", dt.date.fromisoformat(m["period_start"]))
        frames.append(df)
    frame = pd.concat(frames, ignore_index=True).sort_values(["week", "unit_id"], kind="stable")
    frame = frame.reset_index(drop=True)
    ids = frame.drop_duplicates("release_id")["release_id"].tolist()
    return frame, ids


def load_presence_panel(releases_dir: Path = RELEASES_DIR) -> Panel:
    cols = ["unit_id", "unit_name", "county_code", "merged", "value"]
    frame, ids = load_releases("presence_weekly", cols, releases_dir)
    frame["county_code"] = frame["county_code"].astype("int64")
    frame["value"] = frame["value"].astype("float64")
    return Panel(frame=frame[PANEL_COLUMNS], release_ids=ids)


def load_network_panel(releases_dir: Path = RELEASES_DIR) -> Panel:
    """Weekly network availability per release unit (non-personal releases, no DP)."""
    frame, ids = load_releases("network_weekly", ["unit_id", "availability_pct"], releases_dir)
    return Panel(frame=frame, release_ids=ids)


def load_adjacency(geo_dir: Path = GEO_DIR) -> dict[int, set[int]]:
    """County adjacency from the public geo build (03 §1)."""
    raw = json.loads((geo_dir / "county_adjacency.json").read_text(encoding="utf-8"))
    return {int(k): {int(v) for v in vs} for k, vs in raw["adjacency"].items()}


def load_release_units(geo_dir: Path = GEO_DIR) -> pd.DataFrame:
    """Release units from the public geo build (03 §1, ADR 0011): area, urban, merged, the
    2026 prior population and the public lines-per-person model."""
    df = pd.read_parquet(geo_dir / "release_units.parquet")
    df["county_code"] = df["county_code"].astype("int64")
    cols = ["unit_id", "unit_name", "county_code", "merged", "urban", "area_km2", "prior_pop"]
    return df[[*cols, "prior_pop_2026", "lines_per_person"]]


def load_population_2026() -> pd.DataFrame:
    """KNBS mid-2026 county population (seed; [F-20], [F-21]; ADR 0011 §3.1 ASSUMPTION)."""
    df = pd.read_csv(REPO_ROOT / get_config().geo.population_2026_csv)
    df["county_code"] = df["county_code"].astype("int64")
    return df[["county_code", "county_name", "pop_2026"]]


def load_census() -> pd.DataFrame:
    """County census totals 2019 (seed, [F-05])."""
    df = pd.read_csv(REPO_ROOT / get_config().geo.counties_csv)
    df["county_code"] = df["county_code"].astype("int64")
    return df[["county_code", "county_name", "population_2019"]]
