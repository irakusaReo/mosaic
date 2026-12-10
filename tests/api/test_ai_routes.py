"""AI and research routes (06, 04 §2, §5): served from committed artefacts. SYNTHETIC data only."""

from __future__ import annotations

import io
import json

import pandas as pd
from fastapi.testclient import TestClient

from mosaic.config import REPO_ROOT, get_config

from .test_api import BASE, _manifests, _ok, _problem

AI = REPO_ROOT / "data" / "artifacts" / "ai"


def test_alerts_list_and_filters(client: TestClient) -> None:
    body = _ok(client.get(f"{BASE}/ai/alerts"), True)
    stored = json.loads((AI / "alerts.json").read_text())
    assert len(body["alerts"]) == len(stored["alerts"])
    a = body["alerts"][0]
    assert {
        "id",
        "type",
        "severity",
        "weeks",
        "units",
        "counties",
        "z",
        "release_ids",
        "explanation",
    } <= set(a)
    outage = _ok(client.get(f"{BASE}/ai/alerts", params={"type": "outage"}))["alerts"]
    assert outage and all(x["type"] == "outage" for x in outage)
    late = _ok(client.get(f"{BASE}/ai/alerts", params={"from": "2026-09-01", "to": "2026-12-31"}))
    assert late["alerts"] and all(x["weeks"][-1] >= "2026-09-01" for x in late["alerts"])
    assert set(late["meta"]["release_ids"]) == {r for x in late["alerts"] for r in x["release_ids"]}
    _problem(client.get(f"{BASE}/ai/alerts", params={"type": "flood"}), 422)


def test_forecast_scorecard(client: TestClient) -> None:
    body = _ok(client.get(f"{BASE}/ai/forecast-scorecard"), True)
    assert set(body) >= {"honesty_note", "settings", "national", "counties", "target", "meta"}
    assert len(body["meta"]["release_ids"]) == 104


def test_calibration_carries_the_honesty_note(client: TestClient) -> None:
    body = _ok(client.get(f"{BASE}/ai/calibration"), True)
    assert body["honesty_note"].startswith("The synthetic world is generated from census totals")
    assert len(body["counties"]) == 47 and "loo_r2" in body["ridge"]


def test_synthetic_trips_are_derived_and_deterministic(client: TestClient) -> None:
    m = _manifests("od_monthly")[-1]
    rid = m["release_id"]
    r = client.get(f"{BASE}/research/synthetic-trips", params={"release_id": rid, "n": 500})
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    assert r.headers["X-Mosaic-Synthetic"] == "true"
    first = r.text.splitlines()[0]
    assert first == f"# Derived from DP release {rid}; not real trips. Synthetic demo data."
    assert r.headers["X-Mosaic-Derived-From"] == rid
    df = pd.read_csv(io.StringIO(r.text), comment="#")
    assert list(df.columns) == ["trip", "origin_code", "origin_name", "dest_code", "dest_name"]
    assert len(df) == 500 and (df["origin_code"] != df["dest_code"]).all()
    od = pd.read_parquet(
        REPO_ROOT / "data/releases/od_monthly" / f"{m['period_start']}__{rid}.parquet"
    )
    positive = {
        (o, d)
        for o, d, v in zip(od.origin_code, od.dest_code, od.noisy_value, strict=True)
        if v > 0
    }
    assert set(zip(df.origin_code, df.dest_code, strict=True)) <= positive
    again = client.get(f"{BASE}/research/synthetic-trips", params={"release_id": rid, "n": 500})
    assert again.text == r.text


def test_synthetic_trips_limits(client: TestClient) -> None:
    rid = _manifests("od_monthly")[-1]["release_id"]
    cap = get_config().api.research_trips_max
    _problem(
        client.get(f"{BASE}/research/synthetic-trips", params={"release_id": rid, "n": cap + 1}),
        422,
    )
    _problem(
        client.get(f"{BASE}/research/synthetic-trips", params={"release_id": rid, "n": 0}), 422
    )
    pres = _manifests("presence_weekly")[0]["release_id"]
    _problem(
        client.get(f"{BASE}/research/synthetic-trips", params={"release_id": pres, "n": 5}), 400
    )
    _problem(
        client.get(f"{BASE}/research/synthetic-trips", params={"release_id": "MOS-ODM-X", "n": 5}),
        404,
    )
