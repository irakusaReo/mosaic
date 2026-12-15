"""Public line model (ADR 0011 §3.2): expected real lines per ADM2 from KNBS 2026 [F-19, F-20]."""

import pandas as pd
import pytest

from mosaic.config import REPO_ROOT, get_config
from mosaic.geo.lines import add_line_model
from mosaic.geo.projection import interpolate_2026

GEO_DIR = REPO_ROOT / "data" / "geo"


def _adm2() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "adm2_id": [0, 1, 2],
            "county_code": [1, 1, 2],
            "county_pop": [100.0, 100.0, 300.0],
            "prior_pop": [40.0, 60.0, 300.0],
            "urban": [True, False, False],
        }
    )


def test_prior_2026_keeps_within_county_shares() -> None:
    out = add_line_model(_adm2(), {1: 200.0, 2: 330.0}, target_lines=1000.0)
    assert out["county_pop_2026"].tolist() == [200.0, 200.0, 330.0]
    assert out["prior_pop_2026"].tolist() == pytest.approx([80.0, 120.0, 330.0])


def test_expected_lines_sum_to_target_and_keep_access_ratio() -> None:
    s = get_config().synth
    out = add_line_model(_adm2(), {1: 200.0, 2: 330.0}, target_lines=1000.0)
    assert out["expected_lines"].sum() == pytest.approx(1000.0)
    lpp = out["lines_per_person"].tolist()
    assert lpp[0] / lpp[1] == pytest.approx(s.phone_access_urban / s.phone_access_rural)
    assert lpp[1] == pytest.approx(lpp[2])
    assert (out["expected_lines"] == out["prior_pop_2026"] * out["lines_per_person"]).all()


def test_interpolation_rounds_to_the_national_total() -> None:
    out = interpolate_2026([10, 20, 31], [15, 26, 40], national_total=63)
    # straight line: 11.0, 21.2, 32.8 -> sum 65.0; rounded to 63 with no county outside its range
    assert out.sum() == 63


def test_geo_units_carry_the_line_model() -> None:
    cfg = get_config()
    units = pd.read_parquet(GEO_DIR / "units.parquet")
    assert units["prior_pop_2026"].sum() == pytest.approx(cfg.geo.expected_population_2026)
    assert units["expected_lines"].sum() == pytest.approx(cfg.synth.targets.lines)
    release = pd.read_parquet(GEO_DIR / "release_units.parquet")
    assert release["expected_lines"].sum() == pytest.approx(cfg.synth.targets.lines)
    assert release["expected_sims"].tolist() == pytest.approx(
        (release["expected_lines"] / cfg.synth.scale_n).tolist()
    )
    assert release["lines_per_person"].tolist() == pytest.approx(
        (release["expected_lines"] / release["prior_pop_2026"]).tolist()
    )
