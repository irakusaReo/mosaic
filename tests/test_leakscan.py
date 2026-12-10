"""Leak scanner (02 §9.3, 08 Gate 2): releases and artefacts carry no SIM-level data."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from mosaic.config import REPO_ROOT
from mosaic.releases.leakscan import SCAN_ROOTS, scan


def _kinds(report: dict[str, object]) -> set[str]:
    findings = report["findings"]
    assert isinstance(findings, list)
    return {f["kind"] for f in findings}


def test_committed_outputs_are_clean() -> None:
    report = scan([REPO_ROOT / r for r in SCAN_ROOTS])
    print(json.dumps({k: v for k, v in report.items() if k != "findings"}, indent=1))
    assert report["files_scanned"] > 0
    assert report["findings"] == []


def test_committed_outputs_share_no_sim_ids(sim_idx_values: np.ndarray) -> None:
    report = scan([REPO_ROOT / r for r in SCAN_ROOTS], sim_ids=sim_idx_values)
    assert report["findings"] == []
    assert report["int_columns_checked"] > 0


# --- canaries: each kind of leak must be caught --------------------------------------------


@pytest.mark.parametrize("column", ["sim_idx", "SIM", "home_sims", "msisdn", "imsi", "imei"])
def test_forbidden_column_names(tmp_path: Path, column: str) -> None:
    pd.DataFrame({column: [1.0, 2.0]}).to_parquet(tmp_path / "a.parquet")
    assert "forbidden_name" in _kinds(scan([tmp_path]))


def test_allowed_names_pass(tmp_path: Path) -> None:
    pd.DataFrame(
        {"synthetic": [True], "noisy_sum": [1.0], "unit_id": ["U-001"], "sites": [3]}
    ).to_parquet(tmp_path / "a.parquet")
    assert scan([tmp_path])["findings"] == []


def test_forbidden_key_in_json_and_csv(tmp_path: Path) -> None:
    (tmp_path / "m.json").write_text(json.dumps({"rows": 3, "extra": {"msisdn": "x"}}))
    (tmp_path / "e.jsonl").write_text('{"ok": 1}\n{"imsi": 2}\n')
    pd.DataFrame({"Sim": [1.0]}).to_csv(tmp_path / "c.csv", index=False)
    report = scan([tmp_path])
    assert {f["file"].rsplit("/", 1)[-1] for f in report["findings"]} == {
        "m.json",
        "e.jsonl",
        "c.csv",
    }


def test_day_level_timestamps(tmp_path: Path) -> None:
    pd.DataFrame({"when": pd.to_datetime(["2025-01-07"])}).to_parquet(tmp_path / "a.parquet")
    pd.DataFrame({"note": ["seen 2025-01-08"]}).to_parquet(tmp_path / "b.parquet")
    (tmp_path / "m.json").write_text(json.dumps({"period_start": "2025-01-07"}))  # a Tuesday
    report = scan([tmp_path])
    assert {f["file"].rsplit("/", 1)[-1] for f in report["findings"]} == {
        "a.parquet",
        "b.parquet",
        "m.json",
    }
    assert _kinds(report) == {"day_timestamp"}


def test_week_and_month_periods_pass(tmp_path: Path) -> None:
    (tmp_path / "m.json").write_text(
        json.dumps(
            {
                "period_start": "2025-01-06",
                "period_end": "2025-01-12",
                "created_at": "2026-12-09T20:05:52+00:00",
                "month": {"period_start": "2025-02-01", "period_end": "2025-02-28"},
            }
        )
    )
    assert scan([tmp_path])["findings"] == []


def test_week_start_columns_pass_only_on_mondays(tmp_path: Path) -> None:
    import datetime as dt

    mondays = [dt.date(2026, 11, 30), dt.date(2026, 12, 7)]
    pd.DataFrame({"week": mondays}).to_parquet(tmp_path / "ok.parquet")
    pd.DataFrame({"origin_week": ["2026-11-30"]}).to_parquet(tmp_path / "ok2.parquet")
    (tmp_path / "ok.json").write_text(json.dumps({"origins": ["2025-12-29", "2026-01-05"]}))
    pd.DataFrame({"week": [dt.date(2026, 12, 1)]}).to_parquet(tmp_path / "bad.parquet")  # Tuesday
    (tmp_path / "bad.json").write_text(json.dumps({"week": "2026-12-02"}))  # Wednesday
    (tmp_path / "ok3.json").write_text(
        json.dumps({"weeks": ["2026-11-30"], "explanation": "in the week of 2026-11-30."})
    )
    (tmp_path / "bad3.json").write_text(json.dumps({"explanation": "on 2026-12-01"}))  # Tuesday
    pd.DataFrame({"when": mondays}).to_parquet(tmp_path / "bad2.parquet")  # not a week key
    report = scan([tmp_path])
    assert {f["file"].rsplit("/", 1)[-1] for f in report["findings"]} == {
        "bad.parquet",
        "bad.json",
        "bad2.parquet",
        "bad3.json",
    }


@pytest.mark.parametrize("column", ["lat", "longitude", "lng", "x_m", "y_m"])
def test_sub_unit_coordinates(tmp_path: Path, column: str) -> None:
    pd.DataFrame({column: [36.81234, -1.28765]}).to_parquet(tmp_path / "a.parquet")
    assert _kinds(scan([tmp_path])) == {"coordinates"}


def test_unit_centroid_coordinates_pass(tmp_path: Path) -> None:
    units = pd.read_parquet(REPO_ROOT / "data" / "geo" / "units.parquet")
    pd.DataFrame({"lon": units["lon"].round(5), "lat": units["lat"].round(5)}).to_parquet(
        tmp_path / "a.parquet"
    )
    assert scan([tmp_path])["findings"] == []


def test_sim_id_overlap(tmp_path: Path) -> None:
    ids = np.arange(50_000)
    pd.DataFrame({"row_ref": np.arange(10_000, 12_000)}).to_parquet(tmp_path / "a.parquet")
    pd.DataFrame({"value": np.arange(0, 300)}).to_parquet(tmp_path / "b.parquet")  # small counts
    report = scan([tmp_path], sim_ids=ids)
    assert [f["file"].rsplit("/", 1)[-1] for f in report["findings"]] == ["a.parquet"]
    assert _kinds(report) == {"sim_id_overlap"}


def test_corpus_text_dates_must_be_period_bounds(tmp_path: Path) -> None:
    ok = {"text": "week 2025-08-04 to 2025-08-10; month 2025-08-01 to 2025-08-31"}
    bad = {"text": "seen on Wednesday 2025-08-06"}
    (tmp_path / "ok.jsonl").write_text(json.dumps(ok) + "\n")
    assert scan([tmp_path])["findings"] == []
    (tmp_path / "bad.jsonl").write_text(json.dumps(bad) + "\n")
    kinds = {f["kind"] for f in scan([tmp_path])["findings"]}
    assert kinds == {"day_timestamp"}


def _twin_file(root: Path, doc: object, name: str = "23.json") -> Path:
    twin = root / "data" / "artifacts" / "twin"
    twin.mkdir(parents=True, exist_ok=True)
    (twin / name).write_text(json.dumps(doc), encoding="utf-8")
    return twin


def test_cohort_x_y_in_a_twin_calibration_is_the_only_exemption(tmp_path: Path) -> None:
    doc = {"cohorts": {"unit": [0], "x": [36.123456], "y": [0.654321], "weight": [2000.0]}}
    assert scan([_twin_file(tmp_path, doc)])["findings"] == []


@pytest.mark.parametrize(
    "doc",
    [
        {"units": [{"unit_id": "U-1", "x": 36.123456, "y": 0.654321}]},  # x/y outside cohorts
        {"x": 36.123456},  # top-level x
        {"cohorts": {"lat": [0.654321], "lon": [36.123456]}},  # lat/lon inside cohorts
        {"units": [{"centroid": [36.123456, 0.654321]}]},  # a centroid field
        {"meta": {"cohorts": {"x": [36.123456]}}},  # cohorts.x nested deeper
        {"kernel": {"coordinates": [36.123456, 0.654321]}},
    ],
)
def test_coordinates_elsewhere_in_a_twin_file_are_rejected(tmp_path: Path, doc: object) -> None:
    assert "coordinates" in _kinds(scan([_twin_file(tmp_path, doc)]))


@pytest.mark.parametrize("name", ["backtest.json", "23.jsonl", "23a.json"])
def test_other_twin_folder_files_get_no_exemption(tmp_path: Path, name: str) -> None:
    doc = {"cohorts": {"x": [36.123456], "y": [0.654321]}}
    text = json.dumps(doc)
    twin = _twin_file(tmp_path, {}, "placeholder.json")
    (twin / "placeholder.json").unlink()
    (twin / name).write_text(text, encoding="utf-8")
    assert "coordinates" in _kinds(scan([twin]))


def test_cohort_coordinates_in_a_non_twin_artefact_are_rejected(tmp_path: Path) -> None:
    other = tmp_path / "data" / "artifacts" / "ai"
    other.mkdir(parents=True)
    doc = {"cohorts": {"x": [36.123456], "y": [0.654321]}}
    (other / "23.json").write_text(json.dumps(doc), encoding="utf-8")
    assert "coordinates" in _kinds(scan([other]))


def test_backtest_week_keys_pass_only_on_mondays(tmp_path: Path) -> None:
    ok = {"calibration_cutoff": "2025-07-28", "baseline_weeks": ["2025-05-05", "2025-07-21"]}
    (tmp_path / "ok.json").write_text(json.dumps(ok))
    (tmp_path / "bad.json").write_text(json.dumps({"calibration_cutoff": "2025-07-29"}))
    (tmp_path / "bad2.json").write_text(json.dumps({"baseline_weeks": ["2025-05-06"]}))
    report = scan([tmp_path])
    assert {f["file"].rsplit("/", 1)[-1] for f in report["findings"]} == {"bad.json", "bad2.json"}
