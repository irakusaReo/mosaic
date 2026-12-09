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
