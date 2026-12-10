"""05 §5: drought back-test, calibrated strictly before the alert-detected drought start."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

import pytest

from mosaic.config import REPO_ROOT, get_config
from mosaic.twin import backtest
from mosaic.twin.calibrate import drought_window

PATH = REPO_ROOT / "data" / "artifacts" / "twin" / "backtest.json"
RELEASES = REPO_ROOT / "data" / "releases"


@pytest.fixture(scope="module")
def report() -> dict[str, Any]:
    doc: dict[str, Any] = json.loads(PATH.read_text(encoding="utf-8"))
    return doc


def _period_end(release_id: str) -> dt.date:
    for m in RELEASES.glob(f"*/{release_id}.manifest.json"):
        return dt.date.fromisoformat(json.loads(m.read_text())["period_end"])
    raise AssertionError(f"no manifest for {release_id}")


def test_cutoff_is_the_alert_detected_start_not_the_config_start(report: dict[str, Any]) -> None:
    window = drought_window()
    expected = window["start"] if window["source"] == "alerts" else window["config"]["start"]
    assert report["calibration_cutoff"] == str(expected)
    assert report["drought_window_source"] == window["source"]


def test_calibration_uses_only_releases_ending_before_the_cutoff(report: dict[str, Any]) -> None:
    cutoff = dt.date.fromisoformat(report["calibration_cutoff"])
    ids = report["calibration_release_ids"]
    assert ids and any(i.startswith("MOS-ODM-") for i in ids)
    assert all(_period_end(i) < cutoff for i in ids)


def test_scenario_and_scoring_window_follow_the_spec(report: dict[str, Any]) -> None:
    b = get_config().twin.backtest
    sc = report["scenario"]
    assert sc["type"] == "displacement" and sc["drought_type"] == "drought"
    assert sc["severity"] == b.severity and sc["affected"] == "all rural units"
    event = next(e for e in get_config().synth.events if e.type == "drought")
    assert report["scored_window"]["start_week"] == str(event.start_week)
    assert report["scored_window"]["weeks"] == event.weeks
    assert {u["county_name"] for u in report["units"]} == set(event.counties)


def test_scores_are_reported_honestly_against_the_targets(report: dict[str, Any]) -> None:
    b = get_config().twin.backtest
    t = report["targets"]
    assert t == {"spearman_rho": b.target_spearman, "coverage": b.target_coverage}
    units = report["units"]
    inside = sum(u["inside_band"] for u in units)
    assert report["coverage"] == pytest.approx(inside / len(units), abs=1e-4)
    met = report["spearman_rho"] >= b.target_spearman and report["coverage"] >= b.target_coverage
    assert report["met"] is met
    if not met:
        assert report["shortfall"]
    for u in units:
        s = u["simulated_change"]
        assert s["p5"] <= s["p50"] <= s["p95"]


def test_report_has_no_cohorts_or_coordinates() -> None:
    text = PATH.read_text(encoding="utf-8")
    for key in ('"cohorts"', '"x"', '"y"', '"lat"', '"lon"'):
        assert key not in text


def test_backtest_is_deterministic(tmp_path: Path, report: dict[str, Any]) -> None:
    again = backtest.run(out_path=tmp_path / "bt.json")
    assert again["spearman_rho"] == report["spearman_rho"]
    assert again["coverage"] == report["coverage"]
