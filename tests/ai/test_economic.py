"""Economic series, nowcast, forecast and alerts (04 §1b, §2b, ADR 0012)."""

from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from mosaic.ai import alerts as al
from mosaic.ai import economic as ec
from mosaic.calibration import economy as eco
from mosaic.config import get_config

NAMES = {c: f"County{c}" for c in range(1, 7)}
ADJ = {1: {2}, 2: {1, 3}, 3: {2}, 4: {5}, 5: {4}, 6: set[int]()}


def test_series_index_base_and_national(toy_economic: Path) -> None:
    s = eco.load_series(eco.INDEX, toy_economic)
    assert s.sums.shape == (100, 6, 1) and s.codes == list(range(1, 7))
    idx, half = s.index(3)
    assert idx[: get_config().economic.index_base_weeks].mean() == pytest.approx(100)
    assert half[0, 0] == pytest.approx(100 * np.log(20) / s.base[2, 0] * 100)
    nat, nat_half = s.index(eco.NATIONAL)
    assert nat[5, 0] == pytest.approx(s.sums[5].sum() / s.base.sum() * 100)
    # noise of six cells adds in quadrature, so the national margin is relatively smaller
    assert nat_half[0, 0] < half[0, 0]


def test_series_before_excludes_later_releases_and_checks_hashes(toy_economic: Path) -> None:
    s = eco.load_series(eco.INDEX, toy_economic, before=dt.date(2025, 7, 21))
    assert max(s.periods) + dt.timedelta(days=6) < dt.date(2025, 7, 21)
    victim = next((toy_economic / eco.INDEX).glob("*.parquet"))
    pd.read_parquet(victim).assign(noisy_sum=1.0).to_parquet(victim, index=False)
    with pytest.raises(ValueError, match="SHA-256"):
        eco.load_series(eco.INDEX, toy_economic)


def test_shares_and_changes() -> None:
    assert eco.shares(np.array([[30.0, -5.0, 70.0]])).tolist() == [[30.0, 0.0, 70.0]]
    ch = eco.change_pct(np.array([100.0, 110.0, 121.0]), 1)
    assert np.isnan(ch[0]) and ch[1:] == pytest.approx([10, 10])
    assert eco.change_half(np.array([100.0]), np.array([100.0]), 1.0) == pytest.approx(2**0.5)


def test_relative_log_removes_a_rise_shared_by_every_county() -> None:
    base = np.full((20, 5), 1000.0)
    base[10:14] *= 1.4
    assert np.allclose(ec.relative_log(base), 0)
    base[12, 0] *= 0.7
    assert ec.relative_log(base)[12, 0] == pytest.approx(np.log(0.7))


def test_forecast_artefacts(tmp_path: Path, toy_economic: Path) -> None:
    ec.build_forecast(toy_economic, tmp_path, NAMES)
    f = pd.read_parquet(tmp_path / "economic_forecasts.parquet")
    assert list(f.columns) == ec.FORECAST_COLUMNS
    assert len(f) == 7 * 8 and set(f["county_code"]) == set(range(7))
    one = f[f["county_code"] == 1]
    assert one["kind"].tolist() == ["nowcast"] * 4 + ["forecast"] * 4
    assert str(one["week"].iloc[0])[:10] == "2026-11-02"
    assert ((f["lo80"] <= f["yhat"]) & (f["yhat"] <= f["hi80"])).all()
    card = json.loads((tmp_path / "economic_scorecard.json").read_text())
    assert card["notice"] == get_config().economic.notice
    assert "December" in card["honesty_note"]
    assert len(card["counties"]) == 6 and card["national_index"]["county_name"] == "Kenya"
    assert len(card["meta"]["release_ids"]) == 100
    share = 100 * np.mean([c["beats_baseline"] for c in card["counties"]])
    assert card["across_counties"]["pct_counties_beating_baseline"] == pytest.approx(share, abs=0.1)


def _alerts(root: Path, out: Path, small: int | None = None) -> dict[str, object]:
    pop = {c: 1e6 for c in NAMES} | ({small: 10.0} if small else {})
    ec.build_alerts(root, out, NAMES, ADJ, pop)
    return dict(json.loads((out / "economic_alerts.json").read_text()))


def test_alerts_find_the_drop_and_the_cash_out_spike(tmp_path: Path, toy_economic: Path) -> None:
    doc = _alerts(toy_economic, tmp_path)
    alerts = doc["alerts"]
    assert isinstance(alerts, list)
    start = (dt.date(2024, 12, 2) + dt.timedelta(weeks=60)).isoformat()
    hit = {a["type"] for a in alerts if start in a["weeks"] and a["county_codes"] == [1]}
    assert hit == {"econ_drop", "cash_out_spike"}
    for a in alerts:
        assert re.fullmatch(r"ALR-\d{8}-[0-9a-f]{8}", a["id"])
        assert a["units"] == [] and a["release_ids"]
        assert "shillings" in a["explanation"]
    # the December rise is shared by all counties: it must not alert everywhere
    assert not [a for a in alerts if len(a["county_codes"]) > 2]
    ev = json.loads((tmp_path / "economic_alerts_eval.json").read_text())
    assert ev["targets"]["false_alerts_per_10_weeks"] == 3
    assert {e["type"] for e in ev["events"]} == {"drought", "flood", "surge", "price_shock"}


def test_alerts_respect_the_minimum_population(tmp_path: Path, toy_economic: Path) -> None:
    alerts = _alerts(toy_economic, tmp_path, small=1)["alerts"]
    assert isinstance(alerts, list) and not [a for a in alerts if 1 in a["county_codes"]]


def test_presence_evaluation_leaves_out_the_price_shock() -> None:
    assert "price_shock" not in al.EXPECTED_TYPE
    assert any(e.type == "price_shock" for e in get_config().synth.events)
