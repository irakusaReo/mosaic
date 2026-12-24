"""Contract tests for the V1 read-only API (06). SYNTHETIC data only."""

import hashlib
import json
import os
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from mosaic.api.main import create_app
from mosaic.api.settings import Settings
from mosaic.audit import load_signing_key
from mosaic.config import REPO_ROOT, get_config

BASE = "/api/v1"
SNAPSHOT = REPO_ROOT / "tests" / "snapshots" / "openapi.json"
RELEASES = REPO_ROOT / "data" / "releases"
PEAK = "2025-08-04"
N_UNITS = len(pd.read_parquet(REPO_ROOT / "data" / "geo" / "release_units.parquet"))  # 290
N_RELEASES = 104 + 24 + 100 + 100 + 23 + 104  # PRS, ODM, MPX, MPC, MPV, NET
SCALE_N = get_config().synth.scale_n  # ADR 0011: 1 synthetic line = N real lines


def _manifests(dataset: str) -> list[dict[str, Any]]:
    return sorted(
        (json.loads(p.read_text()) for p in (RELEASES / dataset).glob("*.manifest.json")),
        key=lambda m: m["period_start"],
    )


def _ok(r: Any, release_ids: bool = False) -> dict[str, Any]:
    assert r.status_code == 200, r.text
    assert r.headers["X-Mosaic-Synthetic"] == "true"
    body = r.json()
    meta = body["meta"]
    assert meta["synthetic"] is True
    assert meta["generated_at"].endswith("+00:00")
    assert meta["scale_n"] == SCALE_N and "scaled estimate" in meta["scale_note"]
    if release_ids:
        assert meta["release_ids"], "data responses name their releases"
    return dict(body)


def _problem(r: Any, status: int) -> dict[str, Any]:
    assert r.status_code == status, r.text
    assert r.headers["content-type"].startswith("application/problem+json")
    assert r.headers["X-Mosaic-Synthetic"] == "true"
    body = r.json()
    assert {"type", "title", "status", "detail"} <= set(body) and body["status"] == status
    return dict(body)


# --- per-route contract -------------------------------------------------------------------


def test_health(client: TestClient) -> None:
    body = _ok(client.get(f"{BASE}/health"))
    assert body["status"] == "ok" and body["version"]
    assert body["llm_mode"] in {"ollama", "extractive"}


def test_meta_facts(client: TestClient) -> None:
    body = _ok(client.get(f"{BASE}/meta/facts"))
    ids = [f["id"] for f in body["facts"]]
    assert ids[0] == "F-01" and len(ids) == len(set(ids)) >= 17
    assert all(f["fact"] and f["source"] for f in body["facts"])


@pytest.mark.parametrize(("path", "n"), [("geo/counties", 47), ("geo/units", N_UNITS)])
def test_geo(client: TestClient, path: str, n: int) -> None:
    r = client.get(f"{BASE}/{path}")
    body = _ok(r)
    assert body["type"] == "FeatureCollection" and len(body["features"]) == n
    assert "max-age=86400" in r.headers["cache-control"]
    if path == "geo/units":
        assert {"unit_id", "merged"} <= set(body["features"][0]["properties"])


def test_geo_bboxes(client: TestClient) -> None:
    r = client.get(f"{BASE}/geo/bboxes")
    body = _ok(r)
    assert "max-age=86400" in r.headers["cache-control"]
    assert len(body["counties"]) == 47 and len(body["units"]) == N_UNITS
    turkana = next(c for c in body["counties"] if c["county_code"] == 23)
    assert turkana["county_name"] == "Turkana"
    w, s, e, n = turkana["bbox"]
    assert w < e and s < n
    nw, ns, ne, nn = body["national"]
    assert nw <= w and ns <= s and ne >= e and nn >= n
    assert {"unit_id", "county_code", "bbox"} <= set(body["units"][0])


def test_releases_catalogue(client: TestClient) -> None:
    body = _ok(client.get(f"{BASE}/releases"))
    assert body["total"] == N_RELEASES and len(body["items"]) == get_config().api.page_size
    item = body["items"][0]
    assert {"release_id", "dataset", "period_start", "period_end", "epsilon", "rows"} <= set(item)
    body = _ok(
        client.get(
            f"{BASE}/releases",
            params={"dataset": "od_monthly", "from": "2025-01-01", "to": "2025-12-31"},
        )
    )
    assert body["total"] == 12 and all(i["dataset"] == "od_monthly" for i in body["items"])
    body = _ok(client.get(f"{BASE}/releases", params={"page": 7}))
    assert len(body["items"]) == 50
    _problem(client.get(f"{BASE}/releases", params={"dataset": "sims"}), 422)


def test_release_detail_and_404(client: TestClient) -> None:
    m = _manifests("presence_weekly")[0]
    body = _ok(client.get(f"{BASE}/releases/{m['release_id']}"), release_ids=True)
    assert body["manifest"]["file_sha256"] == m["file_sha256"]
    assert 0 < len(body["preview"]) <= 200
    _problem(client.get(f"{BASE}/releases/MOS-PRS-20990101-000000"), 404)


@pytest.mark.parametrize("fmt", ["csv", "parquet"])
def test_download_matches_manifest(client: TestClient, fmt: str) -> None:
    m = _manifests("od_monthly")[3]
    r = client.get(f"{BASE}/releases/{m['release_id']}/download", params={"format": fmt})
    assert r.status_code == 200 and r.headers["X-Mosaic-Synthetic"] == "true"
    want = m["csv_sha256"] if fmt == "csv" else m["file_sha256"]
    assert hashlib.sha256(r.content).hexdigest() == want == r.headers["X-Content-SHA256"]
    assert f"{m['release_id']}.{fmt}" in r.headers["content-disposition"]


def test_download_writes_access_audit_event(client: TestClient, settings: Settings) -> None:
    try:
        load_signing_key()
    except FileNotFoundError:
        pytest.skip("no audit signing key on this machine")
    m = _manifests("presence_weekly")[0]
    client.get(f"{BASE}/releases/{m['release_id']}/download", params={"format": "csv"})
    lines = settings.runtime_audit_path.read_text().splitlines()
    event = json.loads(lines[-1])
    assert event["event"] == "access" and event["subject"] == m["release_id"]
    body = _ok(client.post(f"{BASE}/privacy/audit/verify"))
    assert body["ok"] is True and body["first_bad_seq"] is None
    assert body["checked"] == N_RELEASES + 1  # the verify event is written after checking


@pytest.mark.parametrize(
    "dataset", ["mpesa_index_weekly", "mpesa_category_weekly", "mpesa_bands_monthly"]
)
def test_mpesa_releases_are_open_and_carry_the_notice(client: TestClient, dataset: str) -> None:
    m = _manifests(dataset)[0]  # ADR 0012: no gate and no preview flag
    body = _ok(client.get(f"{BASE}/releases/{m['release_id']}"), True)
    assert body["manifest"]["demo_notice"] == get_config().economic.notice
    assert "Market-trading use" in body["manifest"]["prohibited_uses"]
    r = client.get(f"{BASE}/releases/{m['release_id']}/download")
    assert r.status_code == 200
    assert hashlib.sha256(r.content).hexdigest() == m["csv_sha256"]


def test_presence_week(client: TestClient) -> None:
    body = _ok(client.get(f"{BASE}/presence", params={"week": PEAK}), release_ids=True)
    assert body["week_start"] == PEAK and body["release_id"].startswith("MOS-PRS-20250804-")
    assert len(body["rows"]) == N_UNITS
    row = body["rows"][0]
    assert {
        "unit_id",
        "unit_name",
        "county_code",
        "value",
        "display_value",
        "ci95_halfwidth",
    } <= set(row)
    mid = _ok(client.get(f"{BASE}/presence", params={"week": "2025-08-07"}))
    assert mid["release_id"] == body["release_id"]  # any day resolves to its week
    _problem(client.get(f"{BASE}/presence", params={"week": "2019-01-07"}), 404)
    _problem(client.get(f"{BASE}/presence", params={"week": "last week"}), 422)


def test_presence_series(client: TestClient) -> None:
    body = _ok(client.get(f"{BASE}/presence/series", params={"unit_id": "U-125"}), True)
    assert len(body["points"]) == 104 and body["unit_id"] == "U-125"
    fc, iv = body["forecast"], body["interval"]
    assert len(fc) == len(iv) == get_config().ai.forecast_horizon_weeks
    assert fc[0]["week"] > weeks_last(body) and {"week", "yhat", "model"} <= set(fc[0])
    assert all(i["lo80"] <= f["yhat"] <= i["hi80"] for f, i in zip(fc, iv, strict=True))
    weeks = [p["week"] for p in body["points"]]
    assert weeks == sorted(weeks)
    _problem(client.get(f"{BASE}/presence/series", params={"unit_id": "U-999"}), 404)


def weeks_last(body: dict[str, Any]) -> str:
    return str(body["points"][-1]["week"])


def test_od(client: TestClient) -> None:
    body = _ok(client.get(f"{BASE}/od", params={"month": "2025-08", "top": 10}), True)
    assert len(body["top"]) == 10
    values = [f["value"] for f in body["top"]]
    assert values == sorted(values, reverse=True)
    assert len(body["matrix"]["codes"]) == 47 and len(body["matrix"]["values"]) == 47
    assert all(body["matrix"]["values"][i][i] is None for i in range(47))
    _problem(client.get(f"{BASE}/od", params={"month": "2025-08", "top": 100000}), 422)
    _problem(client.get(f"{BASE}/od", params={"month": "2031-01"}), 404)


def test_network(client: TestClient) -> None:
    body = _ok(client.get(f"{BASE}/network", params={"week": PEAK}), True)
    assert len(body["rows"]) == N_UNITS
    assert {"unit_id", "availability_pct", "avg_throughput_mbps", "peak_load_pct", "sites"} <= set(
        body["rows"][0]
    )


def test_privacy_budget(client: TestClient) -> None:
    body = _ok(client.get(f"{BASE}/privacy/budget"))
    spent = {(d["dataset"], y["year"]): y["spent"] for d in body["datasets"] for y in d["years"]}
    assert spent[("presence_weekly", 2025)] == 13.0
    assert spent[("od_monthly", 2025)] == 6.0
    assert spent[("mpesa_index_weekly", 2025)] == 2.6
    assert spent[("mpesa_category_weekly", 2025)] == 5.2
    assert spent[("mpesa_bands_monthly", 2025)] == 1.2
    assert sum(v for (_, y), v in spent.items() if y == 2025) == pytest.approx(28.0)
    assert body["uncapped"] == [{"dataset": "network_weekly", "releases": 104}]


def test_privacy_audit_pages(client: TestClient) -> None:
    body = _ok(client.get(f"{BASE}/privacy/audit", params={"limit": 5, "offset": 10}))
    assert body["total"] == N_RELEASES and [e["seq"] for e in body["items"]] == list(range(10, 15))
    _problem(client.get(f"{BASE}/privacy/audit", params={"limit": 100000}), 422)


def test_report_national(client: TestClient) -> None:
    body = _ok(client.get(f"{BASE}/report/national"), True)
    assert len(body["counties"]) == 47
    assert body["presence"]["total"] == sum(c["presence"] for c in body["counties"])
    assert body["budget"] and body["network"]["units"] == N_UNITS


# --- ADR 0011: counts are served as scaled estimates (value x N, post-processing) ----------


def _release_table(dataset: str, release_id: str) -> pd.DataFrame:
    m = next(m for m in _manifests(dataset) if m["release_id"] == release_id)
    return pd.read_parquet(RELEASES / dataset / f"{m['period_start']}__{release_id}.parquet")


def test_presence_is_scaled_from_the_release(client: TestClient) -> None:
    body = _ok(client.get(f"{BASE}/presence", params={"week": PEAK}), True)
    rel = _release_table("presence_weekly", body["release_id"]).set_index("unit_id")
    threshold = get_config().dp.display_threshold
    for row in body["rows"]:
        r = rel.loc[row["unit_id"]]
        assert row["synthetic_value"] == int(r["value"])
        assert row["value"] == int(r["value"]) * SCALE_N
        assert row["ci95_halfwidth"] == pytest.approx(float(r["ci95_halfwidth"]) * SCALE_N)
        if int(r["value"]) < threshold:
            assert row["display_value"] == f"<{threshold * SCALE_N}"
        else:
            assert row["display_value"] == str(int(r["value"]) * SCALE_N)


def test_series_and_forecast_are_scaled(client: TestClient) -> None:
    body = _ok(client.get(f"{BASE}/presence/series", params={"unit_id": "U-125"}), True)
    p = body["points"][0]
    assert p["value"] == p["synthetic_value"] * SCALE_N
    fc = pd.read_parquet(REPO_ROOT / "data" / "artifacts" / "ai" / "forecasts.parquet")
    first = fc[fc["unit_id"] == "U-125"].sort_values("week").iloc[0]
    assert body["forecast"][0]["yhat"] == pytest.approx(float(first["yhat"]) * SCALE_N)
    assert body["interval"][0]["hi80"] == pytest.approx(float(first["hi80"]) * SCALE_N)


def test_od_is_scaled(client: TestClient) -> None:
    body = _ok(client.get(f"{BASE}/od", params={"month": "2025-08", "top": 3}), True)
    for f in body["top"]:
        assert f["value"] == f["synthetic_value"] * SCALE_N
    i, j = 0, 1
    rel = _release_table("od_monthly", body["release_id"])
    o, d = body["matrix"]["codes"][i], body["matrix"]["codes"][j]
    v = rel[(rel["origin_code"] == o) & (rel["dest_code"] == d)]["value"]
    assert body["matrix"]["values"][i][j] == int(v.iloc[0]) * SCALE_N


def test_report_national_total_carries_a_scaled_margin(client: TestClient) -> None:
    body = _ok(client.get(f"{BASE}/report/national"), True)
    pres = body["presence"]
    rel = _release_table("presence_weekly", pres["release_id"])
    assert pres["synthetic_total"] == int(rel["value"].sum())
    assert pres["total"] == pres["synthetic_total"] * SCALE_N
    margin = float((rel["ci95_halfwidth"] ** 2).sum() ** 0.5) * SCALE_N
    assert pres["total_ci95_halfwidth"] == pytest.approx(margin, rel=1e-6)


# --- cross-cutting -------------------------------------------------------------------------


def test_errors_are_problem_json(client: TestClient) -> None:
    _problem(client.get(f"{BASE}/nowhere"), 404)
    _problem(client.post(f"{BASE}/health"), 405)


def test_body_cap(client: TestClient) -> None:
    r = client.post(
        f"{BASE}/privacy/audit/verify",
        content=b"x" * (get_config().api.max_body_bytes + 1),
        headers={"Content-Type": "application/json"},
    )
    _problem(r, 413)


def test_cors(client: TestClient) -> None:
    r = client.options(
        f"{BASE}/health",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"},
    )
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"
    r = client.get(f"{BASE}/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in r.headers


def test_allowed_origins_from_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MOSAIC_ALLOWED_ORIGINS", "https://mosaic-demo.vercel.app, https://b.test")
    s = Settings.from_env(runtime_audit_path=tmp_path / "r.jsonl")
    assert s.allowed_origins == (
        "http://localhost:5173",
        "https://mosaic-demo.vercel.app",
        "https://b.test",
    )
    with TestClient(create_app(s)) as c:
        r = c.get(f"{BASE}/health", headers={"Origin": "https://b.test"})
        assert r.headers["access-control-allow-origin"] == "https://b.test"


def test_no_route_takes_noise_or_free_queries(client: TestClient) -> None:
    spec = client.get(f"{BASE}/openapi.json").json()
    forbidden = {"epsilon", "eps", "seed", "noise", "scale", "refresh", "rerun", "query", "sql"}
    for ops in spec["paths"].values():
        for op in ops.values():
            names = {p["name"].lower() for p in op.get("parameters", [])}
            assert not names & forbidden


def test_same_request_same_values(client: TestClient) -> None:
    a = client.get(f"{BASE}/presence", params={"week": PEAK}).json()
    b = client.get(f"{BASE}/presence", params={"week": PEAK}).json()
    assert a["rows"] == b["rows"]


def test_openapi_snapshot(client: TestClient) -> None:
    spec = client.get(f"{BASE}/openapi.json").json()
    text = json.dumps(spec, indent=1, sort_keys=True) + "\n"
    if os.environ.get("UPDATE_SNAPSHOTS") == "1" or not SNAPSHOT.exists():
        SNAPSHOT.write_text(text, encoding="utf-8")
    assert text == SNAPSHOT.read_text(encoding="utf-8"), (
        "OpenAPI changed: review, then run UPDATE_SNAPSHOTS=1 pytest tests/api"
    )


def test_memory_after_warm_up_is_bounded() -> None:
    """Typical calls in a fresh process; peak RSS must stay below config.api.rss_limit_mb."""
    code = (REPO_ROOT / "scripts" / "api_rss.py").read_text()
    out = subprocess.run(
        [sys.executable, "-c", code], cwd=REPO_ROOT, capture_output=True, text=True, check=True
    ).stdout
    rss = json.loads(out.splitlines()[-1])
    assert rss["peak_rss_mb"] < get_config().api.rss_limit_mb, rss


def test_large_responses_are_gzipped(client: TestClient) -> None:
    """P19 Lighthouse: the unit GeoJSON (about 0.9 MB) dominated mobile load time uncompressed."""
    r = client.get("/api/v1/geo/units", headers={"Accept-Encoding": "gzip"})
    assert r.status_code == 200
    assert r.headers.get("content-encoding") == "gzip"
    assert r.json()["type"] == "FeatureCollection"  # the client decodes it transparently
    small = client.get("/api/v1/health", headers={"Accept-Encoding": "gzip"})
    assert "content-encoding" not in small.headers  # below config.api.gzip_min_bytes


def test_body_cap_holds_without_content_length(client: TestClient) -> None:
    """P19 review: a chunked body (no Content-Length) is counted as it arrives and refused."""
    cap = get_config().api.max_body_bytes

    def chunks() -> Iterator[bytes]:
        for _ in range(4):
            yield b"x" * cap

    r = client.post(
        f"{BASE}/ai/ask", content=chunks(), headers={"Content-Type": "application/json"}
    )
    _problem(r, 413)


def test_access_routes_are_rate_limited(client: TestClient) -> None:
    """P19 review: downloads append signed audit events, so they share a per-client limit."""
    rid = client.get(f"{BASE}/releases", params={"dataset": "presence_weekly"}).json()["items"][0][
        "release_id"
    ]
    limit = get_config().api.access_rate_limit_per_minute
    codes = [client.get(f"{BASE}/releases/{rid}/download").status_code for _ in range(limit + 1)]
    assert codes[:limit] == [200] * limit
    assert codes[-1] == 429


def test_runtime_audit_reads_the_log_once(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """P19 review: appending must not re-read the whole runtime log on every event."""
    from mosaic.api import events

    calls = {"n": 0}
    real = events.runtime_log

    def counted(*a: Any, **k: Any) -> Any:
        calls["n"] += 1
        return real(*a, **k)

    monkeypatch.setattr(events, "runtime_log", counted)
    audit = client.app.state.audit  # type: ignore[attr-defined]
    for _ in range(3):
        audit.record("access", "TEST", {"route": "test"})
    assert calls["n"] <= 1


def test_geo_units_is_the_display_file_gzipped_and_cached(client: TestClient) -> None:
    """P19 decision 1: the map gets the small display geometry, compressed and cacheable."""
    r = client.get(f"{BASE}/geo/units", headers={"Accept-Encoding": "gzip"})
    assert r.headers.get("content-encoding") == "gzip"
    assert f"max-age={get_config().api.geo_cache_seconds}" in r.headers["cache-control"]
    assert len(r.content) <= get_config().geo.display_max_bytes  # decoded body
    assert len(r.json()["features"]) == N_UNITS
