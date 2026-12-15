"""P19 decision 1: a display-only copy of the release units for the maps. The full-detail file
stays the source for the twin and every point-in-polygon check."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import numpy as np
import shapely
from shapely.geometry import shape

import pandas as pd

from mosaic.config import REPO_ROOT, get_config
from mosaic.geo.display import DISPLAY_NAME, build_display

GEO = REPO_ROOT / "data" / "geo"
FULL = GEO / "release_units.geojson"
DISPLAY = GEO / DISPLAY_NAME


def _features(path: Path) -> list[dict[str, Any]]:
    features: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))["features"]
    return features


def test_display_has_the_same_units_and_properties() -> None:
    full, disp = _features(FULL), _features(DISPLAY)
    assert [f["properties"] for f in disp] == [f["properties"] for f in full]
    release_units = pd.read_parquet(GEO / "release_units.parquet")
    assert len({f["properties"]["unit_id"] for f in disp}) == len(release_units) == 290


def test_display_is_small_and_quantised() -> None:
    cfg = get_config().geo
    assert DISPLAY.stat().st_size <= cfg.display_max_bytes
    assert DISPLAY.stat().st_size < FULL.stat().st_size / 2
    text = DISPLAY.read_text(encoding="utf-8")
    decimals = {len(m) for m in re.findall(r"\.(\d+)", text)}
    assert max(decimals) <= cfg.display_decimals


def test_display_is_a_valid_coverage_with_no_lost_units() -> None:
    geoms = np.array([shape(f["geometry"]) for f in _features(DISPLAY)])
    assert shapely.is_valid(geoms).all()
    assert not shapely.is_empty(geoms).any()
    assert shapely.coverage_is_valid(geoms)  # neighbours still share edges: no gaps or overlaps


def test_display_is_a_deterministic_rebuild(tmp_path: Path) -> None:
    out = tmp_path / DISPLAY_NAME
    build_display(FULL, out)
    assert out.read_bytes() == DISPLAY.read_bytes()


def test_twin_and_pip_code_never_read_the_display_file() -> None:
    for pkg in ("twin", "ai", "releases", "synth", "calibration"):
        for p in (REPO_ROOT / "mosaic" / pkg).rglob("*.py"):
            assert DISPLAY_NAME not in p.read_text(encoding="utf-8"), p
