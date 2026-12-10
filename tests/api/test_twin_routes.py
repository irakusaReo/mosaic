"""06: /twin/counties and /twin/{county_code} serve unit totals only, never cohort coordinates."""

from __future__ import annotations

import hashlib
import json

import pytest
from fastapi.testclient import TestClient

from mosaic.api.settings import Settings
from mosaic.audit import load_signing_key
from mosaic.audit.log import canonical_json


def test_twin_counties_lists_47_with_status(client: TestClient) -> None:
    r = client.get("/api/v1/twin/counties")
    assert r.status_code == 200
    body = r.json()
    assert len(body["counties"]) == 47
    first = body["counties"][0]
    assert first["status"] == "calibrated" and first["n_agents"] >= 300
    assert {c["drought_method"] for c in body["counties"]} <= {
        "observed",
        "transfer_assumption",
        "baseline",
    }
    assert body["meta"]["synthetic"] is True


def test_twin_county_gives_unit_totals_not_cohorts(client: TestClient) -> None:
    r = client.get("/api/v1/twin/23")
    assert r.status_code == 200
    body = r.json()
    text = r.text
    assert "cohorts" not in body and '"x"' not in text and '"y"' not in text
    total = sum(u["population"] or 0 for u in body["units"]) + body["suppressed_population"]
    assert abs(total - body["population"]) / body["population"] < 0.005
    assert body["kernel"]["n_units"] == len(body["units"])
    assert body["meta"]["release_ids"]


def test_twin_county_unknown_is_404(client: TestClient) -> None:
    assert client.get("/api/v1/twin/48").status_code == 404
    assert client.get("/api/v1/twin/0").status_code == 404


# --- scenarios (05 §3-4, 06) -------------------------------------------------------------

FACILITY = {
    "type": "facility_placement",
    "params": {
        "points": [{"lat": 3.1191234, "lon": 35.5971234}],
        "radius_km": 40,
        "condition": "drought",
    },
}


def test_scenario_runs_labels_and_audits_without_coordinates(
    client: TestClient, settings: Settings
) -> None:
    try:
        load_signing_key()
    except FileNotFoundError:
        pytest.skip("no audit signing key on this machine")
    r = client.post("/api/v1/twin/23/scenario", json=FACILITY)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["label"] == "Scenario, not prediction"
    assert body["params"]["points"] == [{"lat": 3.119, "lon": 35.597}]
    assert body["release_ids"] and body["calibrated_at"] and body["assumptions"]
    assert '"cohorts"' not in r.text and '"x"' not in r.text and '"y"' not in r.text
    events = [json.loads(x) for x in settings.runtime_audit_path.read_text().splitlines()]
    ev = events[-1]
    assert ev["event"] == "scenario" and ev["subject"] == "county:23"
    expected = {
        "type": "facility_placement",
        "county": 23,
        "params_sha256": body["params_sha256"],
        "duration_ms": body["duration_ms"],
    }
    digest = hashlib.sha256(canonical_json(expected).encode()).hexdigest()
    assert ev["payload_sha256"] == digest  # the log holds a hash, never the raw pins
    assert "3.1191234" not in json.dumps(events)


@pytest.mark.parametrize(
    "kind", ["law_enforcement", "protest_monitoring", "individual_tracking", "crowd_control"]
)
def test_prohibited_scenarios_are_422_with_the_reason(client: TestClient, kind: str) -> None:
    r = client.post("/api/v1/twin/23/scenario", json={"type": kind, "params": {}})
    assert r.status_code == 422
    assert "prohibited" in r.json()["detail"]


@pytest.mark.parametrize(
    "body",
    [
        {"type": "evacuation", "params": {}},
        {
            "type": "facility_placement",
            "params": {
                "points": [{"lat": -1.286, "lon": 36.817}],
                "radius_km": 5,
                "condition": "normal",
            },
        },
        {"type": "network_capacity", "params": {"growth_pct": 99}},
        {"type": "facility_placement"},
    ],
)
def test_invalid_scenarios_are_422(client: TestClient, body: dict[str, object]) -> None:
    assert client.post("/api/v1/twin/23/scenario", json=body).status_code == 422


def test_scenario_for_unknown_county_is_404(client: TestClient) -> None:
    assert client.post("/api/v1/twin/48/scenario", json=FACILITY).status_code == 404


def test_backtest_report_is_served(client: TestClient) -> None:
    r = client.get("/api/v1/twin/backtest")
    assert r.status_code == 200
    body = r.json()
    assert {"spearman_rho", "coverage", "targets", "calibration_cutoff"} <= set(body)
    assert body["meta"]["synthetic"] is True


def test_twin_county_cannot_be_differenced_to_one_small_unit(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """P19 review: with exactly one unit under the floor, neither the hidden remainder, the county
    total minus the shown units, nor the unit's shares may give its population back (10 A.3)."""
    from mosaic.api import routes
    from mosaic.config import get_config

    units = client.get("/api/v1/twin/23").json()["units"]
    sizes = sorted(u["population"] for u in units)
    floor = int((sizes[0] + sizes[1]) / 2)  # exactly one unit falls below it
    cfg = get_config()
    patched = cfg.model_copy(
        update={"twin": cfg.twin.model_copy(update={"min_population_for_any_output": floor})}
    )
    monkeypatch.setattr(routes, "get_config", lambda: patched)
    body = client.get("/api/v1/twin/23").json()
    hidden = [u for u in body["units"] if u["suppressed"]]
    assert len(hidden) >= 2  # complementary suppression: one hidden unit is never alone
    assert body["suppressed_population"] is None or body["suppressed_population"] >= floor
    assert all(u["baseline_share"] is None and u["drought_share"] is None for u in hidden)
    shown = sum(u["population"] for u in body["units"] if not u["suppressed"])
    assert body["population"] - shown >= floor  # the differencing residue covers 2+ units
