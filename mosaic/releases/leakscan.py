"""Leak scanner (02 §9.3, 08 Gate 2). Run: `python -m mosaic.releases.leakscan`.

Scans every Parquet, CSV, JSON and JSONL file under data/releases and data/artifacts for:
- forbidden_name: a column or key that names a SIM-level identifier (sim, msisdn, imsi, imei);
- coordinates: a coordinate-like column (lat/lon/x/y) whose values are not published unit
  centroids, i.e. anything finer than the release unit;
- day_timestamp: a date/timestamp column, or a day-level date string outside the allowed
  metadata keys (period_start on a Monday or the 1st, period_end on a Sunday or month end,
  created_at/ts recording when a release was made; week-start keys such as `week`, holding
  only Mondays, which name a published week and nothing finer);
- sim_id_overlap: an integer column sharing at least dp.redteam.leakscan_min_sim_overlap
  distinct values with the synthetic sim_idx set (only when the caller passes sim_ids;
  sim_idx is 0..N-1, so small counts always overlap a little; only a large overlap matters).

One narrow exemption: the cohort `x`/`y` in data/artifacts/twin/{county_code}.json (05 §1.4).
They are seeded uniform draws inside each release-unit polygon, so they hold nothing finer
than the unit counts; tests/twin rebuilds them from the seed and polygons and checks that
they match exactly.
"""

from __future__ import annotations

import calendar
import datetime as dt
import json
import re
import sys
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from mosaic.config import REPO_ROOT, get_config

SCAN_ROOTS = ("data/releases", "data/artifacts")
SUFFIXES = {".parquet", ".csv", ".json", ".jsonl"}
FORBIDDEN_NAME = re.compile(r"(^|[^a-z])sims?([^a-z]|$)|sim_?idx|msisdn|imsi|imei", re.I)
COORD_NAME = re.compile(
    r"^(lat|lon|lng|latitude|longitude|x|y|x_m|y_m|easting|northing|geometry"
    r"|centroid|centroids|coord|coords|coordinates|point|points|position|location)$",
    re.I,
)
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
METADATA_TIME_KEYS = {"created_at", "ts", "calibrated_at"}
# The ONE coordinate exemption (05 §1.4, approved by the project owner on 10 Dec 2026; see
# docs/privacy-redteam.md "Twin cohort coordinates"). Twin cohorts are seeded uniform draws
# inside each release-unit polygon, so they hold nothing finer than the per-unit cohort counts;
# tests/twin rebuilds every point from the seed and the public unit geometry, and checks each
# lies in its own unit. Scope: files data/artifacts/twin/{county_code}.json, and only the
# top-level paths cohorts.x and cohorts.y. Any other x/y, lat/lon or coordinate field, in
# these files or anywhere else, is still a finding.
SEEDED_COORD_FILE = re.compile(r"(^|/)data/artifacts/twin/\d+\.json$")
SEEDED_COORD_PATHS = {("cohorts", "x"), ("cohorts", "y")}
# Keys and columns that hold the Monday a published week starts on (AI artefacts, 04).
WEEK_START_KEYS = {
    "week",
    "week_start",
    "origin_week",
    "origins",
    "weeks",
    "peak_week",
    "start_week",
    "window_end",
    "first_week_scored",
    "calibration_cutoff",  # twin back-test (05 §5): the Monday the detected drought starts
    "last_published_week",  # economic scorecard (04 §1b): the last released index week
    "baseline_weeks",  # twin back-test: first and last Monday of the pre-event baseline
}
# Free-text keys whose embedded ISO dates must all be week starts (alert explanations, 04 §2).
WEEK_TEXT_KEYS = {"explanation"}
# Ask Mosaic corpus text (04 §4.1): embedded ISO dates must all be release period boundaries
# (a week's Monday or Sunday, a month's first or last day), never an arbitrary day.
PERIOD_TEXT_KEYS = {"text"}


def _all_period_bounds(values: Iterable[str]) -> bool:
    seen = False
    for v in values:
        try:
            d = dt.date.fromisoformat(v)
        except ValueError:
            return False
        month_end = calendar.monthrange(d.year, d.month)[1]
        if d.weekday() not in (0, 6) and d.day not in (1, month_end):
            return False
        seen = True
    return seen


def _all_mondays(values: Iterable[Any]) -> bool:
    seen = False
    for v in values:
        try:
            d = v if isinstance(v, dt.date) else dt.date.fromisoformat(str(v))
        except ValueError:
            return False
        if isinstance(d, dt.datetime) or d.weekday() != 0:
            return False
        seen = True
    return seen


def _centroids() -> set[float]:
    units = pd.read_parquet(REPO_ROOT / "data" / "geo" / "units.parquet")
    return set(units["lon"].round(5)) | set(units["lat"].round(5))


def _period_ok(key: str, value: str) -> bool:
    try:
        d = dt.date.fromisoformat(value)
    except ValueError:
        return False
    if key == "period_start":
        return d.weekday() == 0 or d.day == 1
    if key in WEEK_START_KEYS:
        return d.weekday() == 0
    if key == "period_end":
        return d.weekday() == 6 or d.day == calendar.monthrange(d.year, d.month)[1]
    return False


def _walk(obj: Any, path: tuple[str, ...] = ()) -> Iterator[tuple[tuple[str, ...], Any]]:
    """(key path, value) for every node; list items keep their parent's path."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield (*path, str(k)), v
            yield from _walk(v, (*path, str(k)))
    elif isinstance(obj, list):
        for v in obj:
            yield from _walk(v, path)
    else:
        yield path, obj


class _Scan:
    def __init__(self, sim_ids: np.ndarray[Any, Any] | None) -> None:
        self.findings: list[dict[str, str]] = []
        self.sim_ids = None
        self._lookup: np.ndarray[Any, Any] = np.zeros(0, dtype=bool)
        if sim_ids is not None:
            self.sim_ids = np.asarray(sim_ids, dtype=np.int64)
            ids = self.sim_ids[self.sim_ids >= 0]
            self._lookup = np.zeros(int(ids.max()) + 1 if len(ids) else 0, dtype=bool)
            self._lookup[ids] = True
        self.int_columns_checked = 0
        self._centroids: set[float] | None = None

    def add(self, path: Path, kind: str, where: str, detail: str) -> None:
        self.findings.append({"file": str(path), "kind": kind, "where": where, "detail": detail})

    def centroids(self) -> set[float]:
        if self._centroids is None:
            self._centroids = _centroids()
        return self._centroids

    def frame(self, path: Path, df: pd.DataFrame, types: dict[str, str]) -> None:
        for col in df.columns:
            name, s = str(col), df[col]
            if FORBIDDEN_NAME.search(name):
                self.add(path, "forbidden_name", name, "SIM-level identifier name")
            if COORD_NAME.match(name):
                vals = pd.to_numeric(s, errors="coerce").dropna().round(5)
                if len(vals) and not set(vals) <= self.centroids():
                    self.add(path, "coordinates", name, "values finer than unit centroids")
            t = types.get(name, str(s.dtype))
            if name in WEEK_START_KEYS and _all_mondays(s.dropna()):
                pass
            elif t.startswith(("timestamp", "date", "datetime64")):
                self.add(path, "day_timestamp", name, f"column type {t}")
            elif s.dtype == object or pd.api.types.is_string_dtype(s):
                hits = s.astype(str).str.contains(DATE_RE, na=False)
                if hits.any():
                    self.add(path, "day_timestamp", name, f"date string {s[hits].iloc[0]!r}")
            if self.sim_ids is not None and pd.api.types.is_integer_dtype(s):
                self.int_columns_checked += 1
                ints = np.unique(s.dropna().to_numpy(dtype=np.int64))
                ints = ints[(ints >= 0) & (ints < len(self._lookup))]
                shared = int(self._lookup[ints].sum())
                if shared >= get_config().dp.redteam.leakscan_min_sim_overlap:
                    self.add(path, "sim_id_overlap", name, f"{shared} shared sim_idx values")

    def document(self, path: Path, doc: Any, where: str) -> None:
        seeded_file = bool(SEEDED_COORD_FILE.search(path.as_posix()))
        for key_path, value in _walk(doc):
            key = key_path[-1] if key_path else ""
            if key and FORBIDDEN_NAME.search(key):
                self.add(path, "forbidden_name", f"{where}{key}", "SIM-level identifier key")
            if isinstance(value, str) and DATE_RE.search(value):
                if key in METADATA_TIME_KEYS or _period_ok(key, value):
                    continue
                if key in WEEK_TEXT_KEYS and _all_mondays(DATE_RE.findall(value)):
                    continue
                if key in PERIOD_TEXT_KEYS and _all_period_bounds(DATE_RE.findall(value)):
                    continue
                self.add(path, "day_timestamp", f"{where}{key}", f"date string {value!r}")
            if (
                key
                and COORD_NAME.match(key)
                and not (seeded_file and key_path in SEEDED_COORD_PATHS)
                and isinstance(value, int | float)
                and round(float(value), 5) not in self.centroids()
            ):
                self.add(path, "coordinates", f"{where}{key}", "finer than unit centroids")

    def file(self, path: Path) -> None:
        if path.suffix == ".parquet":
            schema = pq.read_schema(path)
            self.frame(path, pd.read_parquet(path), {f.name: str(f.type) for f in schema})
        elif path.suffix == ".csv":
            self.frame(path, pd.read_csv(path), {})
        elif path.suffix == ".json":
            self.document(path, json.loads(path.read_text(encoding="utf-8")), "")
        else:
            for i, line in enumerate(path.read_text(encoding="utf-8").splitlines()):
                if line.strip():
                    self.document(path, json.loads(line), f"line {i + 1}: ")


def scan(roots: Iterable[Path], sim_ids: np.ndarray[Any, Any] | None = None) -> dict[str, Any]:
    s = _Scan(sim_ids)
    files = sorted(p for r in roots if r.exists() for p in r.rglob("*") if p.suffix in SUFFIXES)
    for path in files:
        s.file(path)
    by_kind: dict[str, int] = {}
    for f in s.findings:
        by_kind[f["kind"]] = by_kind.get(f["kind"], 0) + 1
    return {
        "files_scanned": len(files),
        "by_suffix": {x: sum(1 for p in files if p.suffix == x) for x in sorted(SUFFIXES)},
        "sim_id_check": s.sim_ids is not None,
        "int_columns_checked": s.int_columns_checked,
        "findings_by_kind": by_kind,
        "findings": s.findings,
    }


def main() -> int:
    from mosaic.releases.testing import load_sim_idx

    sim_ids = load_sim_idx()
    report = scan([REPO_ROOT / r for r in SCAN_ROOTS], sim_ids=sim_ids)
    summary = {k: v for k, v in report.items() if k != "findings"}
    summary["findings"] = len(report["findings"])
    print("leak scan:", json.dumps(summary))
    for f in report["findings"][:20]:
        print("  ", f)
    return 1 if report["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
