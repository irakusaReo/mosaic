"""Synthetic world, stage 1: sites and SIM population (03 §2.1-2.2). SYNTHETIC data only."""

import hashlib
import json
import subprocess
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import pytest
import shapely

from mosaic.config import REPO_ROOT, get_config
from mosaic.synth.population import build_population, largest_remainder
from mosaic.synth.rng import OFFSET, rng_for

GEO_DIR = REPO_ROOT / "data" / "geo"


@pytest.fixture(scope="module")
def out_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("raw_a")
    build_population(out_dir=path)
    return path


@pytest.fixture(scope="module")
def sites(out_dir: Path) -> pd.DataFrame:
    return pd.read_parquet(out_dir / "sites.parquet")


@pytest.fixture(scope="module")
def sims(out_dir: Path) -> pd.DataFrame:
    return pd.read_parquet(out_dir / "sims.parquet")


@pytest.fixture(scope="module")
def units() -> pd.DataFrame:
    return pd.read_parquet(GEO_DIR / "units.parquet")


# --- pure helpers ---------------------------------------------------------------


def test_largest_remainder_is_exact_with_minimum() -> None:
    out = largest_remainder(np.array([0.001, 1.0, 2.0, 7.0]), total=20, minimum=1)
    assert out.sum() == 20
    assert out.min() >= 1
    assert out.tolist() == [1, 3, 4, 12]  # min 1 each, then 16 split by quota


def test_largest_remainder_rejects_impossible_minimum() -> None:
    with pytest.raises(ValueError):
        largest_remainder(np.ones(5), total=3, minimum=1)


def test_rng_offsets_are_fixed_and_distinct() -> None:
    assert len(set(OFFSET.values())) == len(OFFSET)
    seed = get_config().seed
    a = rng_for("sim_counts").integers(0, 10**9, 3)
    b = np.random.default_rng(seed + OFFSET["sim_counts"]).integers(0, 10**9, 3)
    assert a.tolist() == b.tolist()


# --- sites ------------------------------------------------------------------------


def test_site_total_is_exact(sites: pd.DataFrame) -> None:
    assert len(sites) == get_config().synth.sites_total


def test_every_adm2_has_a_site(sites: pd.DataFrame, units: pd.DataFrame) -> None:
    assert set(sites["adm2_id"]) == set(units["adm2_id"])


def test_every_site_lies_inside_its_adm2(sites: pd.DataFrame) -> None:
    adm2 = gpd.read_file(GEO_DIR / "adm2.geojson").to_crs("EPSG:6933").set_index("adm2_id")
    polys = adm2.geometry.reindex(sites["adm2_id"]).to_numpy()
    inside = shapely.contains_xy(polys, sites["x_m"].to_numpy(), sites["y_m"].to_numpy())
    assert inside.all(), sites.loc[~inside, ["site_id", "adm2_id"]]


def test_capacity_classes(sites: pd.DataFrame) -> None:
    assert set(sites["capacity_class"]) <= {"small", "medium", "large"}


# --- SIMs -------------------------------------------------------------------------


def test_national_lines_within_1pct_of_verified_target(sims: pd.DataFrame) -> None:
    """ADR 0011 §5: synthetic lines x N within ±1% of 40.61M one-month active lines [F-19]."""
    s = get_config().synth
    total = len(sims) * s.scale_n
    print(f"SYNTHETIC lines {len(sims):,} x {s.scale_n} = {total:,} vs target {s.targets.lines:,}")
    assert abs(total - s.targets.lines) <= 0.01 * s.targets.lines


def test_national_mpesa_customers_within_1pct_of_verified_target(sims: pd.DataFrame) -> None:
    """ADR 0011 §3.3: M-PESA customers x N within ±1% of 42.31M [F-19]."""
    s = get_config().synth
    total = int(sims["mpesa_customers"].sum()) * s.scale_n
    print(f"SYNTHETIC M-PESA customers x N = {total:,} vs target {s.targets.mpesa_customers:,}")
    assert abs(total - s.targets.mpesa_customers) <= 0.01 * s.targets.mpesa_customers


def test_lines_per_adm2_follow_the_public_line_model(
    sims: pd.DataFrame, units: pd.DataFrame
) -> None:
    n = get_config().synth.scale_n
    got = np.bincount(sims["home_unit"], minlength=len(units))[units["adm2_id"]]
    expected = units["expected_lines"].to_numpy() / n
    assert np.corrcoef(got, expected)[0, 1] > 0.999


def test_sim_schema(sims: pd.DataFrame) -> None:
    assert sims["sim_idx"].dtype == np.int32
    assert sims["sim_idx"].tolist() == list(range(len(sims)))
    assert sims["home_unit"].dtype == np.int16
    assert sims["county_code"].dtype == np.int16
    assert sims["home_site"].dtype == np.int32
    assert sims["pastoral"].dtype == bool
    assert sims["mpesa_customers"].dtype == np.int8
    assert set(sims["mpesa_customers"].unique()) <= {1, 2}


def test_home_site_is_in_home_unit(sims: pd.DataFrame, sites: pd.DataFrame) -> None:
    site_unit = sites.set_index("site_id")["adm2_id"]
    assert (site_unit.reindex(sims["home_site"]).to_numpy() == sims["home_unit"].to_numpy()).all()


def test_pastoral_only_in_rural_adm2_of_pastoral_counties(
    sims: pd.DataFrame, units: pd.DataFrame
) -> None:
    cfg = get_config().synth
    pastoral_counties = set(
        units.loc[units["county_name"].isin(cfg.pastoral_counties), "county_code"]
    )
    assert len(pastoral_counties) == len(cfg.pastoral_counties)
    eligible_units = set(
        units.loc[units["county_code"].isin(pastoral_counties) & ~units["urban"], "adm2_id"]
    )
    eligible = sims["home_unit"].isin(eligible_units)
    assert not sims.loc[~eligible, "pastoral"].any()
    rate = sims.loc[eligible, "pastoral"].mean()
    assert rate == pytest.approx(cfg.pastoral_prob_rural_pastoral_adm2, abs=0.03)


def test_attribute_rates(sims: pd.DataFrame) -> None:
    cfg = get_config().synth
    second = cfg.targets.mpesa_customers / cfg.targets.lines - 1  # ADR 0011 §3.3
    assert (sims["mpesa_customers"] == 2).mean() == pytest.approx(second, abs=0.002)
    assert sims["mobility_propensity"].mean() == pytest.approx(1.0, abs=0.03)
    assert (sims["mobility_propensity"] > 0).all()


# --- manifest, determinism, containment --------------------------------------------


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_manifest_matches_files(out_dir: Path, sims: pd.DataFrame, sites: pd.DataFrame) -> None:
    m = json.loads((out_dir / "SYNTH_MANIFEST.json").read_text(encoding="utf-8"))
    assert m["seed"] == get_config().seed
    assert len(m["config_sha256"]) == 64
    assert m["row_counts"] == {"sites.parquet": len(sites), "sims.parquet": len(sims)}
    for name, digest in m["files"].items():
        assert _sha(out_dir / name) == digest
    assert m["synthetic"] is True


def test_deterministic_across_runs(out_dir: Path, tmp_path: Path) -> None:
    build_population(out_dir=tmp_path)
    for name in ("sites.parquet", "sims.parquet", "SYNTH_MANIFEST.json"):
        assert _sha(tmp_path / name) == _sha(out_dir / name), name


def test_build_writes_only_into_out_dir(out_dir: Path) -> None:
    assert sorted(p.name for p in out_dir.iterdir()) == [
        "SYNTH_MANIFEST.json",
        "sims.parquet",
        "sites.parquet",
    ]


def test_no_sim_data_tracked_by_git() -> None:
    tracked = subprocess.run(
        ["git", "ls-files", "data"], cwd=REPO_ROOT, capture_output=True, text=True, check=True
    ).stdout.split()
    assert not [p for p in tracked if p.startswith("data/raw_synthetic/")]
    for path in tracked:
        if path.endswith(".parquet") and (REPO_ROOT / path).exists():  # skip staged deletions
            cols = pq.read_schema(REPO_ROOT / path).names
            assert "sim_idx" not in cols, path
