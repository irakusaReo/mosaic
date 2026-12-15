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


def test_2026_counties_are_the_published_knbs_figures() -> None:
    # KNBS Vol. XVI, Appendix 5 C, 2026 "All Ages" totals [F-21]; spot values from the PDF
    by_name = {r["county_name"]: int(r["pop_2026"]) for r in _rows_2026()}
    assert by_name["Nairobi"] == 4_978_028 and by_name["Turkana"] == 1_102_157
    assert by_name["Mombasa"] == 1_395_077 and by_name["Nyamira"] == 668_907
    total = sum(by_name.values())
    geo = get_config().geo
    assert total == geo.expected_population_2026_counties == 54_226_998
    # KNBS rounds each table separately: the counties fall 17 short of the national figure [F-20]
    assert geo.expected_population_2026 - total == 17


def test_2026_counties_lie_between_knbs_2025_and_2030() -> None:
    for r in _rows_2026():
        assert int(r["pop_2025"]) <= int(r["pop_2026"]) <= int(r["pop_2030"]), r["county_name"]


def test_published_2026_is_close_to_the_straight_line_between_2025_and_2030() -> None:
    # KNBS's own single-year tables are linear between its five-year projections
    for r in _rows_2026():
        line = int(r["pop_2025"]) + (int(r["pop_2030"]) - int(r["pop_2025"])) / 5
        assert abs(int(r["pop_2026"]) - line) <= 2, r["county_name"]
