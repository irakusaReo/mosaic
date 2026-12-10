"""Small runtime geometry helpers (no shapely: the API runs scenarios on Render free)."""

from __future__ import annotations

from typing import Any

import numpy as np

EARTH_KM = 6371.0088


def haversine_km(lon1: Any, lat1: Any, lon2: Any, lat2: Any) -> np.ndarray:
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dp, dl = p2 - p1, np.radians(np.asarray(lon2) - np.asarray(lon1))
    a = np.sin(dp / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    out: np.ndarray = 2 * EARTH_KM * np.arcsin(np.sqrt(a))
    return out


def _in_ring(ring: np.ndarray, x: float, y: float) -> bool:
    """Even-odd ray casting for one closed ring of (lon, lat) vertices."""
    xs, ys = ring[:, 0], ring[:, 1]
    xj, yj = np.roll(xs, 1), np.roll(ys, 1)
    crosses = ((ys > y) != (yj > y)) & (
        x < (xj - xs) * (y - ys) / np.where(yj == ys, 1e-12, yj - ys) + xs
    )
    return bool(np.count_nonzero(crosses) % 2)


def polygons_of(geometry: dict[str, Any]) -> list[list[np.ndarray]]:
    """GeoJSON Polygon or MultiPolygon as a list of polygons, each [exterior, *holes]."""
    coords = geometry["coordinates"]
    polys = [coords] if geometry["type"] == "Polygon" else coords
    return [[np.asarray(r, dtype=float) for r in poly] for poly in polys]


def contains(polygons: list[list[np.ndarray]], lon: float, lat: float) -> bool:
    for poly in polygons:
        if _in_ring(poly[0], lon, lat) and not any(_in_ring(h, lon, lat) for h in poly[1:]):
            return True
    return False
