"""06: /twin/counties and /twin/{county_code} serve unit totals only, never cohort coordinates."""

from __future__ import annotations

from fastapi.testclient import TestClient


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
