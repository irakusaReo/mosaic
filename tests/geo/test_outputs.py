"""Built geo outputs in data/geo (03 §1, 02 §1). Run `make geo` first."""

import json
import re
from pathlib import Path

import pandas as pd
import pytest

from mosaic.config import get_config
from mosaic.geo.build import GEO_DIR, OUTPUT_FILES, total_output_bytes
from mosaic.geo.names import COUNTY_ALIASES, normalise_name

MAX_BYTES = 8 * 1024 * 1024


@pytest.fixture(scope="module")
def units() -> pd.DataFrame:
    return pd.read_parquet(GEO_DIR / "units.parquet")


@pytest.fixture(scope="module")
def release_units() -> pd.DataFrame:
    return pd.read_parquet(GEO_DIR / "release_units.parquet")


@pytest.fixture(scope="module")
def adm1() -> dict:
    return json.loads((GEO_DIR / "adm1.geojson").read_text(encoding="utf-8"))


def test_all_outputs_exist() -> None:
    for name in OUTPUT_FILES:
        assert (GEO_DIR / name).is_file(), f"missing {name}; run `make geo`"


def test_47_counties_matched(adm1: dict) -> None:
    codes = sorted(f["properties"]["county_code"] for f in adm1["features"])
    assert codes == list(range(1, get_config().geo.expected_county_count + 1))


def test_aliases_are_only_for_observed_names(adm1: dict) -> None:
    observed = {normalise_name(f["properties"]["source_name"]) for f in adm1["features"]}
    assert set(COUNTY_ALIASES) <= observed


def test_population_total(units: pd.DataFrame) -> None:
    total = units.groupby("county_code")["county_pop"].first().sum()
    assert total == get_config().geo.expected_population_total
    assert units["prior_pop"].sum() == pytest.approx(total)


def test_national_area_in_range(units: pd.DataFrame) -> None:
    assert 560_000 <= units["area_km2"].sum() <= 600_000


def test_every_adm2_has_exactly_one_county(units: pd.DataFrame) -> None:
    assert units["adm2_id"].is_unique
    assert units["county_code"].between(1, 47).all()
    assert units["release_unit_id"].notna().all()


def test_no_release_unit_below_threshold(release_units: pd.DataFrame) -> None:
    threshold = get_config().dp.min_expected_sims_per_unit
    assert (release_units["expected_sims"] >= threshold).all()


def test_merged_unit_naming(release_units: pd.DataFrame) -> None:
    for row in release_units.to_dict("records"):
        unit_id, name, code = str(row["unit_id"]), str(row["unit_name"]), int(row["county_code"])
        if unit_id.startswith("M-"):
            assert unit_id == f"M-{code:02d}"
            assert name.endswith(": other areas")
            assert bool(row["merged"])
        else:
            assert re.fullmatch(r"U-\d{3}", unit_id)


def test_units_map_to_release_units(units: pd.DataFrame, release_units: pd.DataFrame) -> None:
    assert set(units["release_unit_id"]) == set(release_units["unit_id"])
    pops = units.groupby("release_unit_id")["prior_pop"].sum()
    assert pops.reindex(release_units["unit_id"]).to_numpy() == pytest.approx(
        release_units["prior_pop"].to_numpy()
    )


def test_coordinates_rounded_to_5dp() -> None:
    text = (GEO_DIR / "adm2.geojson").read_text(encoding="utf-8")
    assert not re.search(r"\d+\.\d{6,}", text)


def test_county_adjacency_is_symmetric() -> None:
    adj = json.loads((GEO_DIR / "county_adjacency.json").read_text(encoding="utf-8"))
    pairs = {(int(a), b) for a, bs in adj["adjacency"].items() for b in bs}
    assert pairs
    assert all((b, a) in pairs for a, b in pairs)
    assert 22 in adj["adjacency"]["47"]  # Nairobi touches Kiambu


def test_sources_record_sha256() -> None:
    src = json.loads((GEO_DIR / "SOURCES.json").read_text(encoding="utf-8"))
    for level in ("adm1", "adm2"):
        assert re.fullmatch(r"[0-9a-f]{64}", src[level]["sha256"])
        assert src[level]["url"] == getattr(get_config().geo, f"{level}_url")


def test_output_size_within_budget() -> None:
    assert total_output_bytes(Path(GEO_DIR)) <= MAX_BYTES
