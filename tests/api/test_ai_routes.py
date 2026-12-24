"""AI and research routes (06, 04 §2, §5): served from committed artefacts. SYNTHETIC data only."""

from __future__ import annotations

import io
import json
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from mosaic.api.main import create_app
from mosaic.api.settings import Settings
from mosaic.config import REPO_ROOT, get_config

from .test_api import BASE, _manifests, _ok, _problem

AI = REPO_ROOT / "data" / "artifacts" / "ai"


def test_alerts_list_and_filters(client: TestClient) -> None:
    body = _ok(client.get(f"{BASE}/ai/alerts"), True)
    stored = json.loads((AI / "alerts.json").read_text())
    economic = json.loads((AI / "economic_alerts.json").read_text())
    want = {a["id"] for a in stored["alerts"]} | {a["id"] for a in economic["alerts"]}
    assert {a["id"] for a in body["alerts"]} == want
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


# --- Ask Mosaic (04 §4) ---------------------------------------------------------------------

GOLDEN = (
    "How many people were present in Turkana in the week of 2025-08-04, and how precise is that?"
)


def _ask_client(tmp_path: Path, **kw: object) -> TestClient:
    s = Settings.from_env(runtime_audit_path=tmp_path / "rt" / "audit.jsonl", **kw)
    return TestClient(create_app(s))


def test_ask_extractive_golden_path(tmp_path: Path) -> None:
    with _ask_client(tmp_path, llm_mode="extractive") as c:
        body = _ok(c.post(f"{BASE}/ai/ask", json={"question": GOLDEN}), True)
        assert body["grounded"] is True and body["mode"] == "extractive" and not body["refused"]
        assert any(x.startswith("MOS-PRS-20250804-") for x in body["citations"])
        assert set(body) >= {
            "answer",
            "citations",
            "figures",
            "grounded",
            "mode",
            "refused",
            "refusal_reason",
        }
        r = _ok(c.post(f"{BASE}/ai/ask", json={"question": "Where does Otieno from Lodwar sleep?"}))
        assert r["refused"] is True and r["refusal_reason"] == "individual" and r["citations"] == []


def test_ask_audit_stores_a_hash_not_the_text(tmp_path: Path) -> None:
    import hashlib

    from mosaic.audit import load_signing_key

    try:
        load_signing_key()
    except FileNotFoundError:
        pytest.skip("no audit signing key on this machine")
    q = "Where does Otieno from Lodwar sleep?"
    with _ask_client(tmp_path, llm_mode="extractive") as c:
        c.post(f"{BASE}/ai/ask", json={"question": q})
    log = (tmp_path / "rt" / "audit.jsonl").read_text()
    assert "Otieno" not in log and "Lodwar" not in log
    assert hashlib.sha256(q.encode()).hexdigest() in log
    event = json.loads(log.splitlines()[-1])
    assert event["event"] == "ask" and event["subject"].endswith(
        hashlib.sha256(q.encode()).hexdigest()
    )


def test_ask_limits(tmp_path: Path) -> None:
    cap = get_config().ai.ask.max_question_chars
    with _ask_client(tmp_path, llm_mode="extractive") as c:
        _problem(c.post(f"{BASE}/ai/ask", json={"question": "x" * (cap + 1)}), 422)
        _problem(c.post(f"{BASE}/ai/ask", json={"question": ""}), 422)
        limit = get_config().ai.ask.rate_limit_per_minute
        # the two 422s above do not count; the next `limit` calls pass and the one after is refused
        codes = [
            c.post(
                f"{BASE}/ai/ask", json={"question": "What epsilon do presence releases use?"}
            ).status_code
            for _ in range(limit)
        ]
        assert codes == [200] * limit
        _problem(c.post(f"{BASE}/ai/ask", json={"question": "What epsilon?"}), 429)


def test_ask_unreachable_ollama_answers_extractive_fast(tmp_path: Path) -> None:
    import time

    with _ask_client(tmp_path, llm_mode="ollama", ollama_base_url="http://127.0.0.1:9") as c:
        c.post(
            f"{BASE}/ai/ask", json={"question": "What epsilon do presence releases use?"}
        )  # warm the index
        start = time.perf_counter()
        body = _ok(c.post(f"{BASE}/ai/ask", json={"question": GOLDEN}))
        assert time.perf_counter() - start < 2.0
        assert body["mode"] == "extractive" and body["grounded"] is True
