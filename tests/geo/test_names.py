"""County name normalisation and reconciliation (03 §1.2)."""

import pytest

from mosaic.geo.names import COUNTY_ALIASES, CountyMatchError, match_counties, normalise_name


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Murang'a", "muranga"),
        ("Murang\u2019a", "muranga"),  # curly apostrophe
        ("Taita\u2013Taveta", "taita taveta"),  # en dash
        ("Taita-Taveta", "taita taveta"),
        ("  Taita   Taveta ", "taita taveta"),
        ("Elgeyo\u2014Marakwet", "elgeyo marakwet"),  # em dash
        ("Nairobi County", "nairobi"),
        ("HOMA BAY", "homa bay"),
    ],
)
def test_normalise_name(raw: str, expected: str) -> None:
    assert normalise_name(raw) == expected


def test_match_counties_uses_aliases() -> None:
    source = ["Tharaka", "Taita Taveta", "Murang'a"]
    seed = ["Tharaka-Nithi", "Taita-Taveta", "Murang'a"]
    assert match_counties(source, seed, expected=3) == {
        "Tharaka": "Tharaka-Nithi",
        "Taita Taveta": "Taita-Taveta",
        "Murang'a": "Murang'a",
    }


def test_match_counties_reports_unmatched_on_both_sides() -> None:
    with pytest.raises(CountyMatchError) as exc:
        match_counties(["Nairobi", "Atlantis"], ["Nairobi", "Lemuria"], expected=2)
    message = str(exc.value)
    assert "Atlantis" in message
    assert "Lemuria" in message


def test_match_counties_requires_expected_count() -> None:
    with pytest.raises(CountyMatchError):
        match_counties(["Nairobi"], ["Nairobi"], expected=47)


def test_alias_keys_are_normalised_and_targets_differ() -> None:
    for key, target in COUNTY_ALIASES.items():
        assert normalise_name(key) == key
        assert normalise_name(target) == target
        assert key != target
