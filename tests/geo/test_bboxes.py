"""Precomputed bounding boxes for the map picker (bboxes.json): from full-detail geometry."""

import json
from pathlib import Path

import pytest

from mosaic.config import REPO_ROOT
from mosaic.geo.bboxes import BBOXES_NAME, bbox_of, build_bboxes

GEO = REPO_ROOT / "data" / "geo"


def test_bbox_of_polygon_and_multipolygon() -> None:
    poly = {"type": "Polygon", "coordinates": [[[1, 2], [3, 2], [3, 5], [1, 5], [1, 2]]]}
    multi = {
        "type": "MultiPolygon",
        "coordinates": [
            [[[1, 2], [3, 2], [3, 5], [1, 2]]],
            [[[-1, 0], [0, 0], [0, 1], [-1, 0]]],
        ],
    }
    assert bbox_of(poly) == (1, 2, 3, 5)
    assert bbox_of(multi) == (-1, 0, 3, 5)


def test_bbox_of_rejects_empty() -> None:
    with pytest.raises(ValueError):
        bbox_of({"type": "Polygon", "coordinates": []})


def test_build_from_full_detail_geometry(tmp_path: Path) -> None:
    out = build_bboxes(GEO, tmp_path / BBOXES_NAME)
    body = json.loads(out.read_text(encoding="utf-8"))
    counties = {c["county_code"]: c for c in body["counties"]}
    units = {u["unit_id"]: u for u in body["units"]}
    full = json.loads((GEO / "release_units.geojson").read_text(encoding="utf-8"))
    assert len(counties) == 47 and len(units) == len(full["features"])  # 290 (ADR 0011)

    for f in full["features"]:
        w, s, e, n = bbox_of(f["geometry"])
        u = units[f["properties"]["unit_id"]]
        uw, us, ue, un = u["bbox"]
        # rounded outwards, so the full-detail geometry is always inside
        assert uw <= w and us <= s and ue >= e and un >= n
        assert max(w - uw, s - us, ue - e, un - n) <= 1e-4  # by at most one 4-dp step
        assert u["county_code"] == f["properties"]["county_code"]
        cw, cs, ce, cn = counties[u["county_code"]]["bbox"]
        assert cw <= uw and cs <= us and ce >= ue and cn >= un  # county contains its units

    w, s, e, n = body["national"]
    assert all(w <= c["bbox"][0] and e >= c["bbox"][2] for c in body["counties"])
    assert 33 < w < 35 and 41 < e < 42.5 and -5 < s < -4 and 4.5 < n < 5.5  # Kenya
    assert counties[23]["county_name"] == "Turkana"


def test_committed_file_is_current(tmp_path: Path) -> None:
    fresh = build_bboxes(GEO, tmp_path / BBOXES_NAME).read_text(encoding="utf-8")
    assert (GEO / BBOXES_NAME).read_text(encoding="utf-8") == fresh
