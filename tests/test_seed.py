"""Seed data checks (data/seed/SOURCES.md, [F-05])."""

import csv
from pathlib import Path

from mosaic.config import get_config

ROOT = Path(__file__).resolve().parents[1]


def _rows() -> list[dict[str, str]]:
    cfg = get_config()
    with (ROOT / cfg.geo.counties_csv).open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def test_seed_has_expected_county_count() -> None:
    assert len(_rows()) == get_config().geo.expected_county_count == 47


def test_seed_county_codes_are_unique_1_to_47() -> None:
    codes = [int(r["county_code"]) for r in _rows()]
    assert sorted(codes) == list(range(1, 48))


def test_seed_population_sums_to_census_total() -> None:
    total = sum(int(r["population_2019"]) for r in _rows())
    assert total == get_config().geo.expected_population_total == 47_564_296


# --- KNBS 2026 county projection (ADR 0011 §3.1, [F-20], [F-21]) ------------------------


def _rows_2026() -> list[dict[str, str]]:
    cfg = get_config()
    with (ROOT / cfg.geo.population_2026_csv).open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def test_2026_seed_matches_2019_county_codes_and_names() -> None:
    rows19 = {int(r["county_code"]): r["county_name"] for r in _rows()}
    rows26 = {int(r["county_code"]): r["county_name"] for r in _rows_2026()}
    assert rows26 == rows19


def test_2026_counties_sum_to_knbs_mid_2026_total() -> None:
    total = sum(int(r["pop_2026"]) for r in _rows_2026())
    assert total == get_config().geo.expected_population_2026 == 54_227_015


def test_2026_counties_lie_between_knbs_2025_and_2030() -> None:
    for r in _rows_2026():
        assert int(r["pop_2025"]) <= int(r["pop_2026"]) <= int(r["pop_2030"]), r["county_name"]


def test_2026_column_is_the_rounded_linear_interpolation() -> None:
    import numpy as np

    from mosaic.geo.projection import interpolate_2026

    rows = _rows_2026()
    p25 = np.array([int(r["pop_2025"]) for r in rows])
    p30 = np.array([int(r["pop_2030"]) for r in rows])
    out = interpolate_2026(p25, p30, national_total=54_227_015)
    assert out.tolist() == [int(r["pop_2026"]) for r in rows]
    # rounding plus the 14-17 person KNBS residual moves no county by more than two people
    assert np.abs(out - (p25 + (p30 - p25) / 5)).max() <= 2
