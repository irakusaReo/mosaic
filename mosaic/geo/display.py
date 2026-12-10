"""Display-only release units for the web maps (P19).

Coverage simplification keeps shared edges shared, so neighbours never gap or overlap, and
coordinates are quantised to `geo.display_decimals`. The full-detail `release_units.geojson`
stays the source for the twin and for every point-in-polygon check.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import shapely
from shapely.geometry import mapping, shape

from mosaic.config import get_config

DISPLAY_NAME = "release_units.display.geojson"


def _round(coords: Any, dp: int) -> Any:
    if isinstance(coords, (list, tuple)) and coords and isinstance(coords[0], (int, float)):
        return [round(float(c), dp) for c in coords]
    return [_round(c, dp) for c in coords]


def build_display(src: Path, out: Path) -> Path:
    cfg = get_config().geo
    fc = json.loads(src.read_text(encoding="utf-8"))
    geoms = np.array([shape(f["geometry"]) for f in fc["features"]])
    simple = shapely.coverage_simplify(geoms, cfg.display_tolerance_deg)
    simple = shapely.set_precision(simple, 10.0**-cfg.display_decimals)
    features = []
    for f, g in zip(fc["features"], simple, strict=True):
        gj = mapping(g)
        features.append(
            {
                "type": "Feature",
                "properties": f["properties"],
                "geometry": {
                    "type": gj["type"],
                    "coordinates": _round(gj["coordinates"], cfg.display_decimals),
                },
            }
        )
    out.write_text(
        json.dumps({"type": "FeatureCollection", "features": features}, separators=(",", ":")),
        encoding="utf-8",
    )
    return out
