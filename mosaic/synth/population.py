"""Synthetic world, stage 1: sites and SIM population (03 §2.1-2.2). SYNTHETIC data only.

Outputs go ONLY to data/raw_synthetic/ (gitignored, never served):
sites.parquet, sims.parquet and SYNTH_MANIFEST.json.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import shapely

from mosaic.config import DEFAULT_CONFIG_PATH, REPO_ROOT, MosaicConfig, get_config
from mosaic.synth.rng import rng_for

GEO_DIR = REPO_ROOT / "data" / "geo"
RAW_DIR = REPO_ROOT / "data" / "raw_synthetic"
EQUAL_AREA_CRS = "EPSG:6933"
CAPACITY_CLASSES = ("small", "medium", "large")
SAMPLE_BATCH = 64


def largest_remainder(weights: np.ndarray, total: int, minimum: int = 0) -> np.ndarray:
    """Integer allocation of `total` proportional to `weights`, each at least `minimum`.

    The minimum is reserved first; the rest is split by largest remainder (ties go to the
    lower index), so the result sums to `total` exactly.
    """
    n = len(weights)
    spare = total - minimum * n
    if spare < 0:
        raise ValueError(f"cannot give {n} items at least {minimum} from a total of {total}")
    quotas = weights / weights.sum() * spare
    base = np.floor(quotas).astype(np.int64)
    left = spare - int(base.sum())
    order = np.lexsort((np.arange(n), -(quotas - base)))
    base[order[:left]] += 1
    return base + minimum


def _sample_in_polygon(poly: Any, k: int, rng: np.random.Generator) -> np.ndarray:
    """k points uniformly inside `poly` (projected CRS) by rejection from its bounding box."""
    minx, miny, maxx, maxy = poly.bounds
    shapely.prepare(poly)
    out: list[np.ndarray] = []
    have = 0
    while have < k:
        xy = np.column_stack(
            [rng.uniform(minx, maxx, SAMPLE_BATCH), rng.uniform(miny, maxy, SAMPLE_BATCH)]
        )
        keep = xy[shapely.contains_xy(poly, xy[:, 0], xy[:, 1])]
        out.append(keep)
        have += len(keep)
    return np.concatenate(out)[:k]


def build_sites(cfg: MosaicConfig, units: pd.DataFrame, adm2: gpd.GeoDataFrame) -> pd.DataFrame:
    s = cfg.synth
    weights = (units["prior_pop"] ** s.site_alloc_pop_exponent) * (
        units["area_km2"] ** s.site_alloc_area_exponent
    )
    per_unit = largest_remainder(weights.to_numpy(), s.sites_total, minimum=1)

    rng_pts = rng_for("site_points")
    polys = adm2.set_index("adm2_id").geometry
    xy = np.concatenate(
        [
            _sample_in_polygon(polys.loc[a], int(k), rng_pts)
            for a, k in zip(units["adm2_id"], per_unit, strict=True)
        ]
    )
    adm2_ids = np.repeat(units["adm2_id"].to_numpy(), per_unit).astype(np.int16)
    urban = np.repeat(units["urban"].to_numpy(), per_unit)

    rng_cap = rng_for("site_capacity")
    probs = {
        True: [getattr(s.site_capacity_probs.urban, c) for c in CAPACITY_CLASSES],
        False: [getattr(s.site_capacity_probs.rural, c) for c in CAPACITY_CLASSES],
    }
    u = rng_cap.random(len(adm2_ids))
    cum_urban, cum_rural = np.cumsum(probs[True]), np.cumsum(probs[False])
    idx = np.where(
        urban,
        np.searchsorted(cum_urban, u, side="right"),
        np.searchsorted(cum_rural, u, side="right"),
    )
    idx = np.minimum(idx, len(CAPACITY_CLASSES) - 1)

    return pd.DataFrame(
        {
            "site_id": np.arange(len(adm2_ids), dtype=np.int32),
            "adm2_id": adm2_ids,
            "county_code": np.repeat(units["county_code"].to_numpy(), per_unit).astype(np.int16),
            "x_m": xy[:, 0],
            "y_m": xy[:, 1],
            "capacity_class": np.asarray(CAPACITY_CLASSES)[idx],
        }
    )


def build_sims(cfg: MosaicConfig, units: pd.DataFrame, sites: pd.DataFrame) -> pd.DataFrame:
    s = cfg.synth
    # ADR 0011 §3.2: expected real lines from the public line model, N real lines per synthetic
    lam = units["expected_lines"].to_numpy() / s.scale_n
    counts = rng_for("sim_counts").poisson(lam)
    n = int(counts.sum())

    home_unit = np.repeat(units["adm2_id"].to_numpy(), counts).astype(np.int16)
    county = np.repeat(units["county_code"].to_numpy(), counts).astype(np.int16)

    # home site: uniform among the sites of the home ADM2 (sites are ordered by adm2_id)
    site_counts = sites.groupby("adm2_id").size().reindex(units["adm2_id"]).to_numpy()
    site_start = np.concatenate([[0], np.cumsum(site_counts)[:-1]])
    first = np.repeat(site_start, counts)
    span = np.repeat(site_counts, counts)
    home_site = (first + np.floor(rng_for("sim_home_site").random(n) * span)).astype(np.int32)

    pastoral_codes = set(units.loc[units["county_name"].isin(s.pastoral_counties), "county_code"])
    eligible_unit = units["county_code"].isin(pastoral_codes) & ~units["urban"]
    eligible = np.repeat(eligible_unit.to_numpy(), counts)
    pastoral = eligible & (rng_for("sim_pastoral").random(n) < s.pastoral_prob_rural_pastoral_adm2)

    # ADR 0011 §3.3 (ASSUMPTION): every line holds one M-PESA customer, plus a second one with
    # probability r - 1, r = M-PESA customers / lines [F-19]; uniform across counties
    second = s.targets.mpesa_customers / s.targets.lines - 1
    if not 0 <= second < 1:
        raise ValueError(f"M-PESA second-customer probability {second:.4f} outside [0, 1)")
    mpesa_customers = 1 + (rng_for("sim_mpesa_second").random(n) < second).astype(np.int8)
    shape = s.mobility_propensity_gamma_shape
    propensity = rng_for("sim_mobility_propensity").gamma(shape, 1.0 / shape, n)

    return pd.DataFrame(
        {
            "sim_idx": np.arange(n, dtype=np.int32),
            "home_unit": home_unit,
            "home_site": home_site,
            "county_code": county,
            "pastoral": pastoral,
            "mpesa_customers": mpesa_customers.astype(np.int8),
            "mobility_propensity": propensity.astype(np.float32),
        }
    )


def _sha256(path: Path) -> str:
    """Streamed: the M-PESA truth file is over 1 GB, too large to hold in memory (03 §4)."""
    with path.open("rb") as fh:
        return hashlib.file_digest(fh, "sha256").hexdigest()


def write_manifest(
    cfg: MosaicConfig, out_dir: Path, geo_dir: Path, names: list[str], stage: str
) -> dict[str, Any]:
    """SYNTH_MANIFEST.json: seed, config and geo hashes, row counts and file SHA-256s."""
    manifest = {
        "stage": stage,
        "synthetic": True,
        "seed": cfg.seed,
        "history_start_monday": cfg.synth.history_start_monday.isoformat(),
        "history_weeks": cfg.synth.history_weeks,
        "config_sha256": _sha256(DEFAULT_CONFIG_PATH),
        "geo_units_sha256": _sha256(geo_dir / "units.parquet"),
        "row_counts": {n: pq.read_metadata(out_dir / n).num_rows for n in names},
        "files": {n: _sha256(out_dir / n) for n in names},
    }
    text = json.dumps(manifest, indent=1)
    (out_dir / "SYNTH_MANIFEST.json").write_text(text, encoding="utf-8")
    return manifest


def build_population(
    cfg: MosaicConfig | None = None, out_dir: Path = RAW_DIR, geo_dir: Path = GEO_DIR
) -> dict[str, Any]:
    cfg = cfg or get_config()
    units = pd.read_parquet(geo_dir / "units.parquet").sort_values("adm2_id")
    units = units.reset_index(drop=True)
    adm2 = gpd.read_file(geo_dir / "adm2.geojson").to_crs(EQUAL_AREA_CRS)
    pastoral_found = set(units["county_name"]) & set(cfg.synth.pastoral_counties)
    if len(pastoral_found) != len(cfg.synth.pastoral_counties):
        missing = sorted(set(cfg.synth.pastoral_counties) - pastoral_found)
        raise ValueError(f"pastoral counties not found in data/geo: {missing}")

    sites = build_sites(cfg, units, adm2)
    sims = build_sims(cfg, units, sites)

    out_dir.mkdir(parents=True, exist_ok=True)
    files = {"sites.parquet": sites, "sims.parquet": sims}
    for name, df in files.items():
        df.to_parquet(out_dir / name, index=False)

    write_manifest(cfg, out_dir, geo_dir, list(files), stage="population")

    expected = units["expected_lines"] / cfg.synth.scale_n
    by_county = sims.groupby("county_code").size()
    names = dict(zip(units["county_code"], units["county_name"], strict=True))
    ranked = by_county.rename(index=names).sort_values(ascending=False)
    return {
        "synthetic": True,
        "sims": len(sims),
        "sims_expected": round(float(expected.sum()), 1),
        "scale_n": cfg.synth.scale_n,
        "lines_x_n": len(sims) * cfg.synth.scale_n,
        "mpesa_customers_x_n": int(sims["mpesa_customers"].sum()) * cfg.synth.scale_n,
        "sites": len(sites),
        "largest_counties_by_sims": ranked.head(5).to_dict(),
        "smallest_counties_by_sims": ranked.tail(5).to_dict(),
        "out_dir": str(out_dir),
    }
