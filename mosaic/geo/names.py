"""County name normalisation and reconciliation with the census seed (03 §1.2)."""

from __future__ import annotations

import re
from collections.abc import Iterable

from mosaic.geo.aliases import COUNTY_ALIASES

__all__ = ["COUNTY_ALIASES", "CountyMatchError", "match_counties", "normalise_name"]

_APOSTROPHES = re.compile("['\u2019\u2018`\u00b4]")  # straight, curly, grave, acute
_DASHES = re.compile("[-\u2010\u2011\u2012\u2013\u2014\u2015]")  # hyphens, en/em dashes
_SPACES = re.compile(r"\s+")
_COUNTY_SUFFIX = re.compile(r"\s+county$")


class CountyMatchError(ValueError):
    """Raised when boundary and seed county names do not reconcile one-to-one."""


def normalise_name(name: str) -> str:
    """Casefold, strip, unify dashes and spaces, drop apostrophes and a trailing "county"."""
    s = name.casefold()
    s = _APOSTROPHES.sub("", s)
    s = _DASHES.sub(" ", s)
    s = _SPACES.sub(" ", s).strip()
    return _COUNTY_SUFFIX.sub("", s)


def _key(name: str) -> str:
    n = normalise_name(name)
    return COUNTY_ALIASES.get(n, n)


def match_counties(
    source_names: Iterable[str], seed_names: Iterable[str], expected: int
) -> dict[str, str]:
    """Map each boundary-file county name to its seed name. Exactly `expected` must match."""
    source = list(source_names)
    seed = list(seed_names)
    seed_by_key = {_key(n): n for n in seed}
    matched = {s: seed_by_key[_key(s)] for s in source if _key(s) in seed_by_key}
    if len(matched) != expected or len(set(matched.values())) != expected:
        unmatched_source = sorted(s for s in source if s not in matched)
        unmatched_seed = sorted(set(seed) - set(matched.values()))
        raise CountyMatchError(
            f"matched {len(matched)} counties, expected {expected}. "
            f"Unmatched in boundaries: {unmatched_source}. Unmatched in seed: {unmatched_seed}."
        )
    return matched
