"""Contract tests for the Economic Signals endpoints (06, ADR 0012). SYNTHETIC data only."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from mosaic.config import get_config
from tests.api.test_api import BASE, RELEASES, _manifests, _ok, _problem

ECO = get_config().economic
PATHS = [
    "mpesa",
    "mpesa/categories",
    "mpesa/value-bands",
    "mpesa/events",
    "mpesa/forecast",
    "twin/economic",
]


def _table(m: dict[str, Any]) -> pd.DataFrame:
    name = f"{m['period_start']}__{m['release_id']}.parquet"
    return pd.read_parquet(RELEASES / m["dataset"] / name)


@pytest.mark.parametrize("path", PATHS)
def test_every_economic_response_carries_the_notice(client: TestClient, path: str) -> None:
    body = _ok(client.get(f"{BASE}/{path}"), release_ids=path != "mpesa/events")
    assert body["notice"] == ECO.notice
    if path != "mpesa/events":
        assert body["lag_weeks"] == 4


def test_index_matches_the_releases(client: TestClient) -> None:
    body = _ok(client.get(f"{BASE}/mpesa"), True)
    ms = _manifests("mpesa_index_weekly")
    assert [p["release_id"] for p in body["periods"]] == [m["release_id"] for m in ms]
    assert len(body["counties"]) == 47 and len(ms) == 100
    last = _table(ms[-1]).set_index("county_code")
    for c in body["counties"]:
        want = last.loc[c["county_code"]]
        assert c["index_value"][-1] == pytest.approx(want["index_value"], abs=0.011)
        assert c["ci95_halfwidth"] == pytest.approx(want["ci95_halfwidth"], abs=0.011)
    a, b = (_table(ms[k])["noisy_sum"].sum() for k in (-1, -53))
    nat = body["national"]
    assert nat["yoy_pct"][-1] == pytest.approx((a / b - 1) * 100, abs=0.01)
    assert nat["yoy_pct"][:52] == [None] * 52 and nat["yoy_ci95"][-1] > 0


def test_categories_and_bands(client: TestClient) -> None:
    body = _ok(client.get(f"{BASE}/mpesa/categories", params={"county_code": 23}), True)
    assert body["county_name"] == "Turkana"
    assert [c["category"] for c in body["categories"]] == ECO.categories
    total = np.sum([c["share_pct"] for c in body["categories"]], axis=0)
    assert np.allclose(total, 100, atol=0.05)
    df = _table(_manifests("mpesa_category_weekly")[-1])
    row = df[(df["county_code"] == 23) & (df["category"] == "merchant")].iloc[0]
    merchant = body["categories"][1]
    assert merchant["index_value"][-1] == pytest.approx(row["index_value"], abs=0.011)
    assert merchant["share_pct"][-1] == pytest.approx(row["share_pct"], abs=0.011)

    bands = _ok(client.get(f"{BASE}/mpesa/value-bands", params={"county_code": 23}), True)
    assert [b["band"] for b in bands["bands"]] == ECO.bands and len(bands["periods"]) == 23
    v = _table(_manifests("mpesa_bands_monthly")[-1])
    want = v[(v["county_code"] == 23) & (v["band"] == ECO.bands[0])].iloc[0]
    assert bands["bands"][0]["share_pct"][-1] == pytest.approx(want["share_pct"], abs=0.011)
    assert bands["bands"][0]["ci95_halfwidth"][-1] == pytest.approx(
        want["ci95_halfwidth"], abs=0.011
    )
    _problem(client.get(f"{BASE}/mpesa/categories", params={"county_code": 48}), 422)


def test_events_and_forecast(client: TestClient) -> None:
    ev = _ok(client.get(f"{BASE}/mpesa/events"))["events"]
    assert [e["type"] for e in ev] == ["drought", "price_shock", "flood", "surge"]
    assert ev[0]["start_week"] == "2025-07-21" and ev[0]["end_week"] == "2025-09-22"
    fc = _ok(client.get(f"{BASE}/mpesa/forecast", params={"county_code": 47}), True)
    assert [p["kind"] for p in fc["points"]] == ["nowcast"] * 4 + ["forecast"] * 4
    assert fc["points"][0]["week"] == "2026-11-02"
    assert fc["scorecard"]["county_name"] == "Nairobi" and "December" in fc["honesty_note"]


def test_alerts_include_the_economic_types_with_the_notice(client: TestClient) -> None:
    body = _ok(client.get(f"{BASE}/ai/alerts", params={"type": "econ_drop"}), True)
    assert body["economic_notice"] == ECO.notice and body["alerts"]
    assert {a["type"] for a in body["alerts"]} == {"econ_drop"}
    assert all(a["units"] == [] for a in body["alerts"])


def test_elasticities_and_backtest(client: TestClient) -> None:
    body = _ok(client.get(f"{BASE}/twin/economic"), True)
    assert set(body["events"]) == {"drought", "flood", "price_supply", "event"}
    assert body["events"]["flood"]["based_on_one_event"] is True
    assert body["events"]["drought"]["n_counties"] == 4
    assert {"categories", "total", "met", "shortfall", "caveat"} <= set(body["backtest"])


@pytest.mark.parametrize(
    ("kind", "params"),
    [
        (
            "economic_shock",
            {"shock": "drought", "severity": 1.0, "duration_weeks": 6, "extra_counties": [47]},
        ),
        (
            "facility_placement",
            {"points": [{"lat": 3.119, "lon": 35.597}], "site_type": "retail_outlet"},
        ),
    ],
)
def test_scenarios_with_economic_output(
    client: TestClient, kind: str, params: dict[str, Any]
) -> None:
    r = client.post(f"{BASE}/twin/23/scenario", json={"type": kind, "params": params})
    body = _ok(r, True)
    block = body if kind == "economic_shock" else body["economic"]
    assert body["label"] == "Scenario, not prediction"
    assert block["notice"] == ECO.notice and block["lag_weeks"] == 4
    assert any(i.startswith("MOS-MPX-") for i in body["release_ids"])


@pytest.mark.parametrize("kind", ["credit_scoring", "market_trading", "merchant_targeting"])
def test_prohibited_economic_scenarios_are_refused(client: TestClient, kind: str) -> None:
    r = client.post(f"{BASE}/twin/23/scenario", json={"type": kind, "params": {}})
    assert "prohibited" in _problem(r, 422)["detail"]
