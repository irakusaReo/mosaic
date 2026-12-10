"""05 §1: county twin calibrations, from DP releases, AI calibration artefacts and geo only."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from mosaic.config import get_config
from mosaic.twin import calibrate
from mosaic.twin.model import load_calibration

TWIN = calibrate.OUT_DIR
CAL = json.loads((calibrate.AI_DIR / "calibration.json").read_text(encoding="utf-8"))
POP = {c["county_code"]: c["pop_est"] for c in CAL["counties"]}


def _files() -> list[Path]:
    return sorted((p for p in TWIN.glob("*.json") if p.stem.isdigit()), key=lambda p: int(p.stem))


def test_n_agents_follows_the_spec_formula() -> None:
    t = get_config().twin
    assert calibrate.n_agents(100_000) == t.agents_per_county_min
    assert calibrate.n_agents(10_000_000) == t.agents_per_county_max
    assert calibrate.n_agents(1_000_000) == 500


def test_all_47_county_files_exist_and_load() -> None:
    files = _files()
    assert [int(p.stem) for p in files] == list(range(1, 48))
    for p in files:
        cal = load_calibration(p)
        assert cal.county_code == int(p.stem)
        assert len(cal.cohort_unit) == cal.n_agents


@pytest.mark.parametrize("code", range(1, 48))
def test_agent_weights_sum_to_the_county_estimate(code: int) -> None:
    doc = json.loads((TWIN / f"{code}.json").read_text(encoding="utf-8"))
    total = sum(doc["cohorts"]["weight"])
    assert abs(total - POP[code]) / POP[code] <= 0.005
    assert doc["population"]["n_agents"] == calibrate.n_agents(POP[code])


def test_size_limit_per_file() -> None:
    limit = get_config().twin.max_calibration_kib * 1024
    sizes = {p.name: p.stat().st_size for p in _files()}
    assert max(sizes.values()) <= limit, sizes


def test_drought_method_is_recorded_and_flagged() -> None:
    cfg = get_config()
    window = calibrate.drought_window()
    methods: dict[str, str] = {}
    for p in _files():
        doc = json.loads(p.read_text(encoding="utf-8"))
        d = doc["drought"]
        methods[doc["meta"]["county_name"]] = d["method"]
        assert d["method"] in ("observed", "transfer_assumption", "baseline")
        assert d["drought_window_source"] in ("alerts", "config_fallback")
        assert d["drought_window_source"] == window["source"]
        assert d["pastoral_classification"] == (
            "public ASAL classification (assumption), list from config"
        )
        if d["method"] == "transfer_assumption":
            assert d["flag"] == "ASSUMPTION"
            assert 0.0 <= d["pastoral_share"] <= 1.0
        shares = [u["drought_share"] for u in doc["units"]]
        assert abs(sum(shares) - 1) < 1e-6
    assert {n for n, m in methods.items() if m == "observed"} == set(window["counties"])
    pastoral = set(cfg.synth.pastoral_counties) - set(window["counties"])
    assert {n for n, m in methods.items() if m == "transfer_assumption"} == pastoral


def test_drought_window_comes_from_the_p13_alert_and_overlaps_config() -> None:
    w = calibrate.drought_window()
    assert w["source"] == "alerts" and w["alert_ids"]
    alerts = json.loads((calibrate.AI_DIR / "alerts.json").read_text(encoding="utf-8"))["alerts"]
    weeks = sorted(wk for a in alerts if a["id"] in w["alert_ids"] for wk in a["weeks"])
    assert w["start"].isoformat() == weeks[0]
    c = w["config"]
    assert w["start"].isoformat() <= c["window_end"] and c["start_week"] < w["end"].isoformat()
    assert set(w["difference"]) >= {"start_weeks_after_config", "end_weeks_after_config"}


def test_drought_window_falls_back_to_config_without_a_matching_alert(tmp_path: Path) -> None:
    alerts = json.loads((calibrate.AI_DIR / "alerts.json").read_text(encoding="utf-8"))
    evaluation = json.loads((calibrate.AI_DIR / "alerts_eval.json").read_text(encoding="utf-8"))
    for e in evaluation["events"]:
        e["alert_ids"] = []
    (tmp_path / "alerts.json").write_text(json.dumps(alerts), encoding="utf-8")
    (tmp_path / "alerts_eval.json").write_text(json.dumps(evaluation), encoding="utf-8")
    w = calibrate.drought_window(tmp_path)
    ev = next(e for e in get_config().synth.events if e.type == "drought")
    assert w["source"] == "config_fallback"
    assert w["counties"] == list(ev.counties)
    assert w["start"].isoformat() == str(ev.start_week)


def test_calibration_never_reads_raw_synthetic(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Beyond import-linter: trace every file the calibration opens (Python and pyarrow)."""
    import sys

    import pandas as pd

    opened: list[str] = []

    def hook(event: str, args: tuple[object, ...]) -> None:
        if event == "open" and args and isinstance(args[0], str | Path):
            opened.append(str(args[0]))

    real = pd.read_parquet

    def traced(path: Any, *a: Any, **k: Any) -> pd.DataFrame:
        opened.append(str(path))
        return real(path, *a, **k)

    monkeypatch.setattr(pd, "read_parquet", traced)
    sys.addaudithook(hook)  # cannot be removed; it only appends to a local list
    calibrate.build(out_dir=tmp_path)
    data_reads = {p for p in opened if "/data/" in p}
    assert data_reads, "the trace saw no data reads"
    assert not [p for p in data_reads if "raw_synthetic" in p]
    allowed = ("/data/releases/", "/data/geo/", "/data/seed/", "/data/artifacts/ai/")
    stray = [p for p in data_reads if not any(a in p for a in allowed) and str(tmp_path) not in p]
    assert stray == []


def test_kernel_rows_are_distributions_and_cite_releases() -> None:
    for p in _files():
        doc = json.loads(p.read_text(encoding="utf-8"))
        k = doc["kernel"]
        for row in k["rows"]:
            assert abs(sum(row) + k["out_share"] - 1) < 1e-6
            assert min(row) >= 0
        assert abs(sum(k["dest_probs"]) - 1) < 1e-6
        assert doc["meta"]["county_code"] not in k["dest_codes"]
        ids = doc["meta"]["release_ids"]
        assert any(i.startswith("MOS-PRS-") for i in ids)
        assert any(i.startswith("MOS-ODM-") for i in ids)
        assert doc["meta"]["synthetic"] is True


def test_cohort_coordinates_lie_in_kenya_and_reference_known_units() -> None:
    for p in _files():
        doc = json.loads(p.read_text(encoding="utf-8"))
        c = doc["cohorts"]
        assert set(c) == {"unit", "x", "y", "weight"}
        assert max(c["unit"]) < len(doc["units"])
        assert all(33.5 < x < 42.5 for x in c["x"])
        assert all(-5.0 < y < 5.5 for y in c["y"])


def test_cohort_coordinates_are_seeded_draws_rebuilt_exactly(tmp_path: Path) -> None:
    """The leak-scan exemption rests on this: x/y follow from seed, polygons and unit counts."""
    calibrate.build(out_dir=tmp_path)
    for code in (1, 23, 47):
        fresh = json.loads((tmp_path / f"{code}.json").read_text(encoding="utf-8"))
        kept = json.loads((TWIN / f"{code}.json").read_text(encoding="utf-8"))
        assert fresh["cohorts"] == kept["cohorts"]
        assert fresh["kernel"] == kept["kernel"]


def test_every_cohort_point_lies_in_its_own_release_unit() -> None:
    shapely = pytest.importorskip("shapely")
    from shapely.geometry import shape

    geo = calibrate.inputs.GEO_DIR / "release_units.geojson"
    feats = json.loads(geo.read_text(encoding="utf-8"))["features"]
    geoms = {f["properties"]["unit_id"]: shape(f["geometry"]) for f in feats}
    tol = 10 ** -get_config().twin.coord_decimals  # coordinates are rounded to 4 dp
    for p in _files():
        doc = json.loads(p.read_text(encoding="utf-8"))
        ids = [doc["units"][i]["unit_id"] for i in doc["cohorts"]["unit"]]
        for uid, x, y in zip(ids, doc["cohorts"]["x"], doc["cohorts"]["y"], strict=True):
            assert geoms[uid].distance(shapely.Point(x, y)) <= tol, (p.name, uid, x, y)
