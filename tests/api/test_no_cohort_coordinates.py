"""05 §1.4 + leak exemption: cohort coordinates live only in data/artifacts/twin/*.json and
are never served. Crawls every GET route (new ones are picked up automatically), every twin
county, and one download per dataset; and every scenario type."""

from __future__ import annotations

import itertools
import json
import re
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from mosaic.config import REPO_ROOT

TWIN = REPO_ROOT / "data" / "artifacts" / "twin"
FLOAT = re.compile(r"-?\d+\.\d+")
# One POST per scenario type (05 §3); facility placement echoes only the caller's pins.
SCENARIOS: list[tuple[str, dict[str, Any]]] = [
    (
        "/api/v1/twin/23/scenario",
        {
            "type": "facility_placement",
            "params": {
                "points": [{"lat": 3.119, "lon": 35.597}, {"lat": 3.712, "lon": 34.861}],
                "radius_km": 40,
                "condition": "normal",
            },
        },
    ),
    (
        "/api/v1/twin/23/scenario",
        {
            "type": "displacement",
            "params": {"affected_units": ["U-122", "U-123"], "severity": 0.2, "type": "drought"},
        },
    ),
    (
        "/api/v1/twin/47/scenario",
        {"type": "event_surge", "params": {"unit_id": "U-274", "inflow": 5000, "weeks": 2}},
    ),
    (
        "/api/v1/twin/47/scenario",
        {
            "type": "road_change",
            "params": {"unit_a": "U-274", "unit_b": "U-279", "friction_reduction_pct": 40},
        },
    ),
    ("/api/v1/twin/47/scenario", {"type": "network_capacity", "params": {"growth_pct": 25}}),
]


def _cohort_pairs() -> set[tuple[float, float]]:
    pairs: set[tuple[float, float]] = set()
    for p in TWIN.glob("*.json"):
        if p.stem.isdigit():
            c = json.loads(p.read_text(encoding="utf-8"))["cohorts"]
            pairs |= {(round(x, 4), round(y, 4)) for x, y in zip(c["x"], c["y"], strict=True)}
    return pairs


def _public_vertices() -> set[tuple[float, float]]:
    """Boundary vertices published in data/geo: a cohort point rounded to 4 dp can coincide
    with one by chance, and serving a public boundary vertex is not a leak."""
    out: set[tuple[float, float]] = set()

    def walk(c: Any) -> None:
        if isinstance(c, list) and len(c) == 2 and all(isinstance(v, int | float) for v in c):
            out.add((round(c[0], 4), round(c[1], 4)))
        elif isinstance(c, list):
            for v in c:
                walk(v)

    for p in (REPO_ROOT / "data" / "geo").glob("*.geojson"):
        for f in json.loads(p.read_text(encoding="utf-8"))["features"]:
            walk(f["geometry"]["coordinates"])
    return out


PAIRS = _cohort_pairs() - _public_vertices()


def _assert_no_cohorts(text: str, where: str) -> None:
    assert '"cohorts"' not in text, where
    nums = [round(float(n), 4) for n in FLOAT.findall(text)]
    hits = [(a, b) for a, b in itertools.pairwise(nums) if (a, b) in PAIRS]
    assert hits == [], f"{where}: cohort coordinates served: {hits[:3]}"


def _get_urls(client: TestClient) -> list[str]:
    releases = client.get("/api/v1/releases", params={"page_size": 500}).json()["items"]
    first: dict[str, str] = {}
    for r in releases:
        first.setdefault(r["dataset"], r["release_id"])
    spec = client.get("/api/v1/openapi.json").json()
    urls: list[str] = []
    for path, ops in spec["paths"].items():
        if "get" not in ops:
            continue
        if "{county_code}" in path:
            urls += [path.replace("{county_code}", str(c)) for c in range(1, 48)]
        elif "{release_id}" in path:
            for rid in first.values():
                url = path.replace("{release_id}", rid)
                urls += [f"{url}?format=csv", url] if path.endswith("/download") else [url]
        elif "{" not in path:
            urls.append(path)
    return urls


def test_the_check_would_catch_a_leak() -> None:
    assert len(PAIRS) > 10_000
    x, y = next(iter(PAIRS))
    with pytest.raises(AssertionError):
        _assert_no_cohorts(json.dumps({"points": [{"lon": x, "lat": y}]}), "canary")


def test_no_get_route_returns_cohort_coordinates(client: TestClient) -> None:
    urls = _get_urls(client)
    assert any(u.startswith("/api/v1/twin/") for u in urls) and len(urls) > 60
    for url in urls:
        r = client.get(url)
        if r.headers.get("content-type", "").startswith(("application/json", "text/")):
            _assert_no_cohorts(r.text, url)


@pytest.mark.parametrize(
    ("path", "body"),
    list(SCENARIOS)
    or [pytest.param("", {}, marks=pytest.mark.skip(reason="scenarios arrive in P17"))],
)
def test_no_scenario_response_returns_cohort_coordinates(
    client: TestClient, path: str, body: dict[str, Any]
) -> None:
    r = client.post(path, json=body)
    assert r.status_code == 200, r.text
    _assert_no_cohorts(r.text, path)


def test_twin_files_are_the_only_store(tmp_path: Path) -> None:
    del tmp_path
    stray = [
        p
        for p in (REPO_ROOT / "data" / "artifacts").rglob("*.json")
        if p.parent != TWIN and '"cohorts"' in p.read_text(encoding="utf-8")
    ]
    assert stray == []
