"""ADM2 population prior (03 §1.6) and the public merge rule (02 §1)."""

import pandas as pd
import pytest

from mosaic.config import get_config
from mosaic.geo.prior import adm2_population_prior
from mosaic.geo.units import build_release_units, expected_sims


def _adm2(rows: list[tuple[int, str, str, int, float]]) -> pd.DataFrame:
    return pd.DataFrame(
        rows, columns=["adm2_id", "adm2_name", "county_name", "county_code", "area_km2"]
    )


def test_prior_rural_county_uses_area_power() -> None:
    df = _adm2([(0, "A", "Turkana", 23, 100.0), (1, "B", "Turkana", 23, 1600.0)])
    out = adm2_population_prior(df, {23: 1000.0}, urban_density_per_km2=1000.0)
    w = [100.0**0.35, 1600.0**0.35]
    assert out["prior_pop"].tolist() == pytest.approx([1000 * w[0] / sum(w), 1000 * w[1] / sum(w)])
    assert out["prior_pop"].sum() == pytest.approx(1000.0)


@pytest.mark.parametrize(("county", "code"), [("Nairobi", 47), ("Mombasa", 1)])
def test_prior_city_counties_use_equal_weights(county: str, code: int) -> None:
    df = _adm2([(0, "A", county, code, 10.0), (1, "B", county, code, 90.0)])
    out = adm2_population_prior(df, {code: 1000.0}, urban_density_per_km2=1000.0)
    assert out["prior_pop"].tolist() == pytest.approx([500.0, 500.0])


def test_urban_flag_uses_density_threshold() -> None:
    df = _adm2([(0, "A", "Nairobi", 47, 1.0), (1, "B", "Nairobi", 47, 1000.0)])
    out = adm2_population_prior(df, {47: 2000.0}, urban_density_per_km2=1000.0)
    # densities: 1000/1 = 1000 (urban, >=), 1000/1000 = 1 (rural)
    assert out["urban"].tolist() == [True, False]


def test_expected_sims_formula_matches_02_section1() -> None:
    s = get_config().synth
    assert expected_sims(100_000.0, urban=True) == pytest.approx(
        100_000 * s.safaricom_sim_share * s.phone_access_urban / s.scale
    )
    assert expected_sims(100_000.0, urban=False) == pytest.approx(
        100_000 * s.safaricom_sim_share * s.phone_access_rural / s.scale
    )


def _units(rows: list[tuple[int, str, int, float, bool, float]]) -> pd.DataFrame:
    return pd.DataFrame(
        rows, columns=["adm2_id", "adm2_name", "county_code", "prior_pop", "urban", "area_km2"]
    ).assign(county_name="Testland")


THRESHOLD = 100


def _pop_for(sims: float) -> float:
    """Rural prior population that gives `sims` expected SIMs."""
    s = get_config().synth
    return sims * s.scale / (s.safaricom_sim_share * s.phone_access_rural)


def test_units_above_threshold_stay_separate() -> None:
    df = _units([(0, "A", 9, _pop_for(150), False, 10.0), (1, "B", 9, _pop_for(300), False, 10.0)])
    mapping, units = build_release_units(df, THRESHOLD)
    assert set(units["unit_id"]) == {"U-000", "U-001"}
    assert not units["merged"].any()
    assert mapping.tolist() == ["U-000", "U-001"]


def test_small_units_merge_into_county_other_areas() -> None:
    df = _units(
        [
            (0, "Big", 9, _pop_for(500), False, 10.0),
            (1, "Small1", 9, _pop_for(60), False, 10.0),
            (2, "Small2", 9, _pop_for(70), False, 10.0),
        ]
    )
    mapping, units = build_release_units(df, THRESHOLD)
    merged = units.set_index("unit_id").loc["M-09"]
    assert merged["unit_name"] == "Testland: other areas"
    assert bool(merged["merged"]) is True
    assert merged["n_adm2"] == 2
    assert mapping.tolist() == ["U-000", "M-09", "M-09"]
    assert (units["expected_sims"] >= THRESHOLD).all()


def test_merged_unit_still_small_folds_into_largest_adm2() -> None:
    df = _units(
        [
            (0, "Big", 9, _pop_for(500), False, 10.0),
            (1, "Mid", 9, _pop_for(200), False, 10.0),
            (2, "Tiny", 9, _pop_for(40), False, 10.0),
        ]
    )
    mapping, units = build_release_units(df, THRESHOLD)
    assert mapping.tolist() == ["U-000", "U-001", "U-000"]
    big = units.set_index("unit_id").loc["U-000"]
    assert bool(big["merged"]) is True
    assert big["n_adm2"] == 2
    assert "M-09" not in set(units["unit_id"])
    assert (units["expected_sims"] >= THRESHOLD).all()
