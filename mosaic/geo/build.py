"""`mosaic geo build`: boundaries, census join, ADM2 prior and release units (03 §1, 02 §1).

Pipeline-only (needs the `pipeline` extra: geopandas, shapely, pyproj).
Inputs: the two pinned geoBoundaries URLs in config.geo [F-17] and the census seed [F-05].
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import geopandas as gpd
import httpx
import numpy as np
import pandas as pd
import shapely
from shapely.geometry import mapping

from mosaic.config import REPO_ROOT, MosaicConfig, get_config
from mosaic.geo.bboxes import BBOXES_NAME, build_bboxes
from mosaic.geo.display import DISPLAY_NAME, build_display
from mosaic.geo.lines import add_line_model
from mosaic.geo.names import match_counties, normalise_name
from mosaic.geo.prior import adm2_population_prior
from mosaic.geo.units import adm2_unit_id, build_release_units

GEO_DIR = REPO_ROOT / "data" / "geo"
SOURCE_DIR = GEO_DIR / "source"
EQUAL_AREA_CRS = "EPSG:6933"  # 03 §1.4
GEOGRAPHIC_CRS = "EPSG:4326"
COORD_DP = 5  # 03 §1.8
AREA_RANGE_KM2 = (560_000.0, 600_000.0)  # 03 §1.4
MAX_OUTPUT_BYTES = 8 * 1024 * 1024  # 03 §1.8
ADJACENCY_TOLERANCE_M = 200.0  # simplified boundaries leave slivers between neighbours
OUTPUT_FILES = (
    "adm1.geojson",
    "adm2.geojson",
    "units.parquet",
    "release_units.parquet",
    "release_units.geojson",
    DISPLAY_NAME,
    BBOXES_NAME,
    "county_adjacency.json",
    "SOURCES.json",
)


class GeoBuildError(RuntimeError):
    """A geo build check failed; the message says which and why."""


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def download(url: str, dest: Path) -> bytes:
    """Download one pinned URL. Any non-200 status stops the build (03 §1.1)."""
    response = httpx.get(url, follow_redirects=True, timeout=60.0)
    if response.status_code != 200:
        raise GeoBuildError(f"download failed: HTTP {response.status_code} for {url}")
    data = response.content
    if not data.lstrip().startswith(b"{"):
        raise GeoBuildError(f"download is not GeoJSON (Git LFS pointer?): {url}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return data


def total_output_bytes(geo_dir: Path = GEO_DIR) -> int:
    return sum((geo_dir / name).stat().st_size for name in OUTPUT_FILES)


def _round_coords(obj: Any) -> Any:
    if isinstance(obj, float):
        return round(obj, COORD_DP)
    if isinstance(obj, list | tuple):
        return [_round_coords(o) for o in obj]
    return obj


def write_geojson(gdf: gpd.GeoDataFrame, path: Path, properties: list[str]) -> None:
    """Deterministic GeoJSON in EPSG:4326 with coordinates on a 1e-5 grid."""
    geo = gdf.to_crs(GEOGRAPHIC_CRS)
    features = []
    for row in geo.itertuples(index=False):
        geom = shapely.set_precision(row.geometry, 10.0**-COORD_DP)
        gj = mapping(geom)
        props = {}
        for p in properties:
            v = getattr(row, p)
            props[p] = v.item() if isinstance(v, np.generic) else v
        features.append(
            {
                "type": "Feature",
                "properties": props,
                "geometry": {"type": gj["type"], "coordinates": _round_coords(gj["coordinates"])},
            }
        )
    fc = {"type": "FeatureCollection", "features": features}
    path.write_text(json.dumps(fc, separators=(",", ":")), encoding="utf-8")


def county_adjacency(adm1: gpd.GeoDataFrame) -> dict[str, list[int]]:
    """County codes whose (projected) polygons touch within ADJACENCY_TOLERANCE_M."""
    proj = adm1.to_crs(EQUAL_AREA_CRS)[["county_code", "geometry"]].reset_index(drop=True)
    buffered = proj.assign(geometry=proj.geometry.buffer(ADJACENCY_TOLERANCE_M / 2))
    pairs = gpd.sjoin(buffered, buffered, predicate="intersects")
    adj: dict[int, set[int]] = {int(c): set() for c in proj["county_code"]}
    for a, b in zip(pairs["county_code_left"], pairs["county_code_right"], strict=True):
        if a != b:
            adj[int(a)].add(int(b))
            adj[int(b)].add(int(a))
    return {str(k): sorted(v) for k, v in sorted(adj.items())}


def build(cfg: MosaicConfig | None = None, out_dir: Path = GEO_DIR) -> dict[str, Any]:
    cfg = cfg or get_config()
    gcfg = cfg.geo
    out_dir.mkdir(parents=True, exist_ok=True)
    source_dir = out_dir / "source"

    raw = {
        "adm1": download(gcfg.adm1_url, source_dir / "adm1_source.geojson"),
        "adm2": download(gcfg.adm2_url, source_dir / "adm2_source.geojson"),
    }
    adm1 = gpd.read_file(source_dir / "adm1_source.geojson").to_crs(EQUAL_AREA_CRS)
    adm2 = gpd.read_file(source_dir / "adm2_source.geojson").to_crs(EQUAL_AREA_CRS)

    print(f"ADM1 shapeName values ({len(adm1)}): {sorted(adm1['shapeName'])}")
    print(f"ADM2 shapeName values ({len(adm2)}): {sorted(adm2['shapeName'])}")

    # 1.2 county names -> census seed
    seed = pd.read_csv(REPO_ROOT / gcfg.counties_csv)
    if int(seed["population_2019"].sum()) != gcfg.expected_population_total:
        raise GeoBuildError("seed populations do not sum to expected_population_total")
    matched = match_counties(adm1["shapeName"], seed["county_name"], gcfg.expected_county_count)
    seed_by_name = seed.set_index("county_name")
    adm1["source_name"] = adm1["shapeName"]
    adm1["county_name"] = adm1["shapeName"].map(matched)
    adm1["county_code"] = adm1["county_name"].map(seed_by_name["county_code"]).astype("int16")
    adm1 = adm1.sort_values("county_code").reset_index(drop=True)

    # 1.3 ADM2 -> ADM1 by representative point
    adm2 = adm2.rename(columns={"shapeName": "adm2_name", "shapeID": "shape_id"})
    points = adm2[["adm2_name"]].copy()
    points = gpd.GeoDataFrame(points, geometry=adm2.geometry.representative_point(), crs=adm2.crs)
    hits = gpd.sjoin(points, adm1[["county_code", "geometry"]], predicate="within", how="left")
    counts = hits.groupby(level=0)["county_code"].count()
    bad = counts[counts != 1]
    if len(bad) or len(counts) != len(adm2):
        names = adm2.loc[bad.index, "adm2_name"].tolist()
        raise GeoBuildError(f"ADM2 units without exactly one county: {names}")
    adm2["county_code"] = hits["county_code"].astype("int16").to_numpy()
    adm2["county_name"] = adm2["county_code"].map(seed.set_index("county_code")["county_name"])
    print(f"ADM2 count: {len(adm2)}")

    # 1.4 areas (equal-area CRS)
    adm2["area_km2"] = adm2.geometry.area / 1e6
    national = float(adm2["area_km2"].sum())
    print(f"National area: {national:,.0f} km²")
    if not AREA_RANGE_KM2[0] <= national <= AREA_RANGE_KM2[1]:
        raise GeoBuildError(f"national area {national:,.0f} km² outside {AREA_RANGE_KM2}")

    # deterministic ADM2 ids: county order, then name
    adm2 = adm2.sort_values(["county_code", "adm2_name", "shape_id"]).reset_index(drop=True)
    adm2["adm2_id"] = np.arange(len(adm2), dtype="int16")

    # 1.5 + 1.6 population prior
    county_pop = {
        int(c): float(p) for c, p in zip(seed["county_code"], seed["population_2019"], strict=True)
    }
    adm2 = gpd.GeoDataFrame(
        adm2_population_prior(adm2, county_pop, gcfg.urban_density_per_km2),
        geometry="geometry",
        crs=EQUAL_AREA_CRS,
    )
    total_pop = adm2.groupby("county_code")["county_pop"].first().sum()
    if int(total_pop) != gcfg.expected_population_total:
        raise GeoBuildError(f"county populations sum to {total_pop}")

    # ADR 0011 §3.1-3.2: KNBS mid-2026 county population and the public line model
    seed26 = pd.read_csv(REPO_ROOT / gcfg.population_2026_csv)
    if seed26["county_code"].tolist() != seed["county_code"].tolist():
        raise GeoBuildError("2026 seed county codes differ from the 2019 census seed")
    if int(seed26["pop_2026"].sum()) != gcfg.expected_population_2026_counties:
        raise GeoBuildError("2026 seed populations do not sum to the published county total")
    if abs(gcfg.expected_population_2026_counties - gcfg.expected_population_2026) > len(seed26):
        raise GeoBuildError("2026 county total is further from the national figure than rounding")
    pop26 = {
        int(c): float(p) for c, p in zip(seed26["county_code"], seed26["pop_2026"], strict=True)
    }
    adm2 = gpd.GeoDataFrame(
        add_line_model(adm2, pop26, float(cfg.synth.targets.lines)),
        geometry="geometry",
        crs=EQUAL_AREA_CRS,
    )

    # 1.7 release units (02 §1)
    threshold = cfg.dp.min_expected_sims_per_unit
    unit_of, release = build_release_units(adm2, threshold)
    adm2["release_unit_id"] = unit_of.to_numpy()
    if (release["expected_sims"] < threshold).any():
        raise GeoBuildError("a release unit is below min_expected_sims_per_unit")

    # representative points (projected metres and lon/lat) for later gravity models
    rp = adm2.geometry.representative_point()
    rp_ll = gpd.GeoSeries(rp, crs=EQUAL_AREA_CRS).to_crs(GEOGRAPHIC_CRS)
    adm2["x_m"] = rp.x.round(1)
    adm2["y_m"] = rp.y.round(1)
    adm2["lon"] = rp_ll.x.round(COORD_DP)
    adm2["lat"] = rp_ll.y.round(COORD_DP)

    # 1.8 outputs
    unit_cols = [
        "adm2_id",
        "adm2_name",
        "shape_id",
        "county_code",
        "county_name",
        "area_km2",
        "weight",
        "county_pop",
        "prior_pop",
        "density_prior",
        "urban",
        "county_pop_2026",
        "prior_pop_2026",
        "lines_per_person",
        "expected_lines",
        "release_unit_id",
        "x_m",
        "y_m",
        "lon",
        "lat",
    ]
    pd.DataFrame(adm2[unit_cols]).to_parquet(out_dir / "units.parquet", index=False)
    release.to_parquet(out_dir / "release_units.parquet", index=False)

    write_geojson(adm1, out_dir / "adm1.geojson", ["county_code", "county_name", "source_name"])
    write_geojson(
        adm2, out_dir / "adm2.geojson", ["adm2_id", "adm2_name", "county_code", "release_unit_id"]
    )
    dissolved = adm2[["release_unit_id", "geometry"]].dissolve(by="release_unit_id").reset_index()
    ru = release.merge(dissolved, left_on="unit_id", right_on="release_unit_id")
    ru_gdf = gpd.GeoDataFrame(ru, geometry="geometry", crs=EQUAL_AREA_CRS)
    write_geojson(
        ru_gdf,
        out_dir / "release_units.geojson",
        ["unit_id", "unit_name", "county_code", "merged", "n_adm2"],
    )
    build_display(out_dir / "release_units.geojson", out_dir / DISPLAY_NAME)  # web maps only
    build_bboxes(out_dir, out_dir / BBOXES_NAME)  # place-picker zoom, from full detail

    adjacency = county_adjacency(adm1)
    (out_dir / "county_adjacency.json").write_text(
        json.dumps(
            {
                "method": f"ADM1 polygons intersect after a {ADJACENCY_TOLERANCE_M:.0f} m "
                f"total buffer in {EQUAL_AREA_CRS}",
                "adjacency": adjacency,
            },
            indent=1,
        ),
        encoding="utf-8",
    )

    sources: dict[str, Any] = {
        level: {
            "url": getattr(gcfg, f"{level}_url"),
            "sha256": sha256_bytes(data),
            "bytes": len(data),
            "licence": "CC BY 4.0 (geoBoundaries gbOpen) [F-17]",
        }
        for level, data in raw.items()
    }
    sources["census"] = {
        "path": gcfg.counties_csv,
        "sha256": sha256_bytes((REPO_ROOT / gcfg.counties_csv).read_bytes()),
        "note": "KNBS 2019 census county totals [F-05]; see data/seed/SOURCES.md",
    }
    sources["population_2026"] = {
        "path": gcfg.population_2026_csv,
        "sha256": sha256_bytes((REPO_ROOT / gcfg.population_2026_csv).read_bytes()),
        "note": "KNBS 2026 county projections as published (Vol. XVI, Appendix 5) [F-21]; "
        "see data/seed/SOURCES.md",
    }
    sources["aliases"] = {"tharaka": "tharaka nithi"}
    sources["prior_note"] = (
        "ADM2 population prior is a public model (area**0.35 within county; equal weights for "
        "Nairobi and Mombasa), not census data (03 §1.6)."
    )
    (out_dir / "SOURCES.json").write_text(json.dumps(sources, indent=1), encoding="utf-8")

    size = total_output_bytes(out_dir)
    if size > MAX_OUTPUT_BYTES:
        raise GeoBuildError(f"geo outputs are {size} bytes, over {MAX_OUTPUT_BYTES}")

    own_id = adm2["adm2_id"].map(lambda i: adm2_unit_id(int(i)))
    in_merge = adm2["release_unit_id"] != own_id
    merged_per_county = (
        in_merge.groupby(adm2["county_name"]).sum().astype(int).sort_values(ascending=False)
    )
    summary: dict[str, Any] = {
        "adm2_count": len(adm2),
        "release_units": len(release),
        "merged_release_units": int(release["merged"].sum()),
        "national_area_km2": round(national, 1),
        "adm2_merged_per_county_top10": merged_per_county.head(10).to_dict(),
        "output_bytes": {name: (out_dir / name).stat().st_size for name in OUTPUT_FILES},
        "output_total_bytes": size,
        "county_adjacency_pairs": sum(len(v) for v in adjacency.values()) // 2,
        "normalised_aliases_used": sorted(
            normalise_name(s) for s in matched if normalise_name(s) != normalise_name(matched[s])
        ),
    }
    return summary
