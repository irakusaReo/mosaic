"""Bounding boxes for the map's place picker (county and release-unit zoom).

Computed from the full-detail geometry (`adm1.geojson`, `release_units.geojson`), never from the
display-simplified copy, and rounded outwards to `geo.display_decimals` so the geometry always lies
inside its box. A county's box also covers every one of its release units. Geometry metadata
only: no release values.
"""

from __future__ import annotations

import json
import math
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from mosaic.config import get_config

BBOXES_NAME = "bboxes.json"
BBox = tuple[float, float, float, float]  # west, south, east, north


def _points(coords: Any) -> Iterator[tuple[float, float]]:
    if isinstance(coords, (list, tuple)) and coords and isinstance(coords[0], (int, float)):
        yield float(coords[0]), float(coords[1])
        return
    for c in coords:
        yield from _points(c)


def bbox_of(geometry: dict[str, Any]) -> BBox:
    pts = list(_points(geometry.get("coordinates", [])))
    if not pts:
        raise ValueError("empty geometry has no bounding box")
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def _union(a: BBox, b: BBox) -> BBox:
    return min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])


def _outwards(b: BBox, dp: int) -> list[float]:
    k = 10.0**dp
    w, s, e, n = b
    return [
        round(math.floor(w * k) / k, dp),
        round(math.floor(s * k) / k, dp),
        round(math.ceil(e * k) / k, dp),
        round(math.ceil(n * k) / k, dp),
    ]


def _features(path: Path) -> list[dict[str, Any]]:
    features: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))["features"]
    return features


def build_bboxes(geo_dir: Path, out: Path) -> Path:
    dp = get_config().geo.display_decimals
    units: list[dict[str, Any]] = []
    raw_unit: dict[int, BBox] = {}
    for f in _features(geo_dir / "release_units.geojson"):
        p = f["properties"]
        b = bbox_of(f["geometry"])
        code = int(p["county_code"])
        raw_unit[code] = _union(raw_unit[code], b) if code in raw_unit else b
        units.append({"unit_id": p["unit_id"], "county_code": code, "bbox": _outwards(b, dp)})
    counties: list[dict[str, Any]] = []
    national: BBox | None = None
    for f in _features(geo_dir / "adm1.geojson"):
        p = f["properties"]
        code = int(p["county_code"])
        b = bbox_of(f["geometry"])
        if code in raw_unit:
            b = _union(b, raw_unit[code])
        national = b if national is None else _union(national, b)
        counties.append(
            {"county_code": code, "county_name": p["county_name"], "bbox": _outwards(b, dp)}
        )
    if national is None:
        raise ValueError("no counties in adm1.geojson")
    body = {
        "source": "adm1.geojson and release_units.geojson (full detail), rounded outwards",
        "national": _outwards(national, dp),
        "counties": sorted(counties, key=lambda c: c["county_code"]),
        "units": sorted(units, key=lambda u: u["unit_id"]),
    }
    out.write_text(json.dumps(body, separators=(",", ":")) + "\n", encoding="utf-8")
    return out
