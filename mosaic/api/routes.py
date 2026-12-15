"""V1 read-only endpoints (06). Every handler reads committed files; none draws noise."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import threading
import time
import zlib
from collections import deque
from typing import Annotated, Any, Literal

import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import TypeAdapter

from mosaic.ai.ask.engine import Asker, ModelMissingError
from mosaic.api import schemas as s
from mosaic.api.events import RuntimeAudit
from mosaic.api.repository import Repository
from mosaic.audit import verify
from mosaic.config import get_config
from mosaic.twin.scenarios import ScenarioError, context_for, run_scenario

router = APIRouter(prefix="/api/v1")
RESTRICTED = {"mpesa_index_weekly"}
MEDIA = {"csv": "text/csv", "parquet": "application/vnd.apache.parquet"}


def _repo(request: Request) -> Repository:
    repo: Repository = request.app.state.repo
    return repo


def _audit(request: Request) -> RuntimeAudit:
    audit: RuntimeAudit = request.app.state.audit
    return audit


def _records(df: pd.DataFrame) -> list[dict[str, Any]]:
    return [{str(k): v for k, v in r.items()} for r in df.to_dict("records")]


def _scaled(df: pd.DataFrame) -> pd.DataFrame:
    """ADR 0011 §3.5: serve counts as estimated phone lines (value x N, margin x N).

    Post-processing of published DP values [F-12]; `synthetic_value` keeps the release value.
    """
    cfg = get_config()
    n, threshold = cfg.synth.scale_n, cfg.dp.display_threshold
    out = df.copy()
    out["synthetic_value"] = out["value"].astype(int)
    out["value"] = out["synthetic_value"] * n
    out["ci95_halfwidth"] = out["ci95_halfwidth"].astype(float) * n
    out["display_value"] = [
        f"<{threshold * n}" if v < threshold else str(v * n) for v in out["synthetic_value"]
    ]
    return out


def _gate(manifest: dict[str, Any], preview: bool) -> None:
    if manifest["dataset"] in RESTRICTED and not preview:
        raise HTTPException(403, "Restricted release: add preview=true to view this demo index.")


# --- meta -------------------------------------------------------------------------------


@router.get("/health", response_model=s.Health)
def health(request: Request) -> s.Health:
    st = request.app.state.settings
    return s.Health(
        status="ok",
        version=st.version,
        llm_mode=st.llm_mode,
        audit_signing=_audit(request).enabled,
        meta=s.meta(),
    )


@router.get("/meta/facts", response_model=s.Facts)
def facts(request: Request) -> s.Facts:
    repo = _repo(request)
    return s.Facts(
        last_verified=repo.facts_last_verified,
        facts=[s.Fact(**f) for f in repo.facts],
        meta=s.meta(),
    )


def _geo(request: Request, name: str) -> JSONResponse:
    body = dict(_repo(request).geojson(name))
    body["meta"] = s.meta().model_dump()
    seconds = get_config().api.geo_cache_seconds
    return JSONResponse(body, headers={"Cache-Control": f"public, max-age={seconds}"})


@router.get("/geo/counties", response_class=JSONResponse)
def geo_counties(request: Request) -> JSONResponse:
    """ADM1 boundaries (GeoJSON, simplified), with a `meta` foreign member."""
    return _geo(request, "adm1.geojson")


@router.get("/geo/units", response_class=JSONResponse)
def geo_units(request: Request) -> JSONResponse:
    """Release units (GeoJSON, display-simplified to 4 dp); `merged` flags merged units.

    Display only: the twin and every point-in-polygon check use the full-detail file.
    """
    return _geo(request, "release_units.display.geojson")


@router.get("/geo/bboxes", response_model=s.GeoBBoxes)
def geo_bboxes(request: Request, response: Response) -> s.GeoBBoxes:
    """County and release-unit bounding boxes, computed from the full-detail geometry at build
    time (`mosaic geo bboxes`), so the map can zoom without measuring the simplified shapes."""
    body = _repo(request).geojson("bboxes.json")
    response.headers["Cache-Control"] = f"public, max-age={get_config().api.geo_cache_seconds}"
    return s.GeoBBoxes(**body, meta=s.meta())


# --- catalogue ----------------------------------------------------------------------------


def _summary(m: dict[str, Any]) -> s.ReleaseSummary:
    return s.ReleaseSummary(
        release_id=m["release_id"],
        dataset=m["dataset"],
        period_start=m["period_start"],
        period_end=m["period_end"],
        epsilon=float(m["epsilon"]),
        rows=int(m["rows"]),
        restricted=bool(m.get("restricted", False)),
        file_sha256=m["file_sha256"],
    )


@router.get("/releases", response_model=s.ReleasePage)
def releases(
    request: Request,
    dataset: s.Dataset | None = None,
    start: Annotated[dt.date | None, Query(alias="from")] = None,
    end: Annotated[dt.date | None, Query(alias="to")] = None,
    page: Annotated[int, Query(ge=1)] = 1,
) -> s.ReleasePage:
    items = _repo(request).manifests
    if dataset:
        items = [m for m in items if m["dataset"] == dataset]
    if start:
        items = [m for m in items if m["period_start"] >= start.isoformat()]
    if end:
        items = [m for m in items if m["period_start"] <= end.isoformat()]
    size = get_config().api.page_size
    chunk = items[(page - 1) * size : page * size]
    return s.ReleasePage(
        items=[_summary(m) for m in chunk],
        page=page,
        page_size=size,
        total=len(items),
        meta=s.meta(),
    )


def _manifest(request: Request, release_id: str) -> dict[str, Any]:
    m = _repo(request).by_id.get(release_id)
    if m is None:
        raise HTTPException(404, f"No release {release_id}.")
    return m


@router.get("/releases/{release_id}", response_model=s.ReleaseDetail)
def release(request: Request, release_id: str, preview: bool = False) -> s.ReleaseDetail:
    m = _manifest(request, release_id)
    _gate(m, preview)
    rows = _repo(request).table(release_id).head(get_config().api.preview_rows)
    return s.ReleaseDetail(manifest=m, preview=_records(rows), meta=s.meta([release_id]))


@router.get("/releases/{release_id}/download", response_class=FileResponse)
def download(
    request: Request,
    release_id: str,
    format: Literal["csv", "parquet"] = "csv",
    preview: bool = False,
) -> FileResponse:
    """The committed file, byte for byte; `X-Content-SHA256` equals the manifest hash."""
    _limit_access(request)
    m = _manifest(request, release_id)
    _gate(m, preview)
    sha = m["csv_sha256"] if format == "csv" else m["file_sha256"]
    _audit(request).record(
        "access", release_id, {"route": "download", "format": format, "sha256": sha}
    )
    return FileResponse(
        _repo(request).path(release_id, format),
        media_type=MEDIA[format],
        filename=f"{release_id}.{format}",
        headers={"X-Content-SHA256": sha},
    )


# --- data views ---------------------------------------------------------------------------


def _week(request: Request, dataset: str, week: dt.date) -> dict[str, Any]:
    m = _repo(request).find(dataset, week)
    if m is None:
        raise HTTPException(404, f"No {dataset} release covers {week.isoformat()}.")
    return m


@router.get("/presence", response_model=s.Presence)
def presence(request: Request, week: dt.date) -> s.Presence:
    """The presence release whose week contains `week` (any day of the week resolves)."""
    m = _week(request, "presence_weekly", week)
    df = _scaled(_repo(request).table(m["release_id"]))
    cols = list(s.PresenceRow.model_fields)
    return s.Presence(
        release_id=m["release_id"],
        week_start=m["period_start"],
        week_end=m["period_end"],
        rows=[s.PresenceRow(**r) for r in _records(df[cols])],
        meta=s.meta([m["release_id"]]),
    )


@router.get("/presence/series", response_model=s.PresenceSeries)
def presence_series(request: Request, unit_id: str) -> s.PresenceSeries:
    """Weekly series for one release unit, with the 8-week forecast and 80% interval (04 §1)
    when the AI artefacts exist."""
    repo = _repo(request)
    unit = repo.units[repo.units["unit_id"] == unit_id]
    if unit.empty:
        raise HTTPException(404, f"No release unit {unit_id}.")
    pts = _scaled(repo.presence_all[repo.presence_all["unit_id"] == unit_id].sort_values("week"))
    cols = list(s.SeriesPoint.model_fields)
    forecast = interval = note = None
    if repo.forecasts is not None:
        fc = repo.forecasts[repo.forecasts["unit_id"] == unit_id].sort_values("week").copy()
        n = get_config().synth.scale_n
        fc[["yhat", "lo80", "hi80"]] = fc[["yhat", "lo80", "hi80"]].astype(float) * n
        forecast = [s.ForecastPoint(**r) for r in _records(fc[["week", "yhat", "model"]])]
        interval = [s.IntervalPoint(**r) for r in _records(fc[["week", "lo80", "hi80"]])]
        card = repo.artifact("forecast_scorecard.json")
        note = str(card["honesty_note"]) if card else None
    return s.PresenceSeries(
        unit_id=unit_id,
        unit_name=str(unit["unit_name"].iloc[0]),
        county_code=int(unit["county_code"].iloc[0]),
        points=[s.SeriesPoint(**r) for r in _records(pts[cols])],
        forecast=forecast,
        interval=interval,
        forecast_note=note,
        meta=s.meta(pts["release_id"].tolist()),
    )


def _flows(repo: Repository, df: pd.DataFrame) -> list[s.Flow]:
    names = repo.counties
    return [
        s.Flow(
            origin_code=int(r["origin_code"]),
            origin_name=names[int(r["origin_code"])],
            dest_code=int(r["dest_code"]),
            dest_name=names[int(r["dest_code"])],
            value=int(r["value"]),
            display_value=str(r["display_value"]),
            ci95_halfwidth=float(r["ci95_halfwidth"]),
            synthetic_value=int(r["synthetic_value"]),
        )
        for r in _records(_scaled(df))
    ]


def _top(df: pd.DataFrame, n: int) -> pd.DataFrame:
    return df.sort_values(
        ["value", "origin_code", "dest_code"], ascending=[False, True, True]
    ).head(n)


@router.get("/od", response_model=s.OD)
def od(
    request: Request,
    month: Annotated[str, Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")],
    top: Annotated[int | None, Query(ge=1, le=get_config().api.od_top_max)] = None,
) -> s.OD:
    """Top county-to-county flows for the month, plus the full 47 x 47 matrix (diagonal null)."""
    repo = _repo(request)
    m = _week(request, "od_monthly", dt.date.fromisoformat(f"{month}-01"))
    df = repo.table(m["release_id"])
    codes = sorted(repo.counties)
    pos = {c: i for i, c in enumerate(codes)}
    grid: list[list[int | None]] = [[None] * len(codes) for _ in codes]
    for o, d_, v in zip(df["origin_code"], df["dest_code"], df["value"], strict=True):
        grid[pos[int(o)]][pos[int(d_)]] = int(v) * get_config().synth.scale_n
    n = top or get_config().api.od_top_default
    return s.OD(
        release_id=m["release_id"],
        month=month,
        top=_flows(repo, _top(df, n)),
        matrix=s.Matrix(codes=codes, names=[repo.counties[c] for c in codes], values=grid),
        meta=s.meta([m["release_id"]]),
    )


@router.get("/network", response_model=s.Network)
def network(request: Request, week: dt.date) -> s.Network:
    """Network KPIs by release unit (non-personal, no DP noise; epsilon 0 in the ledger)."""
    repo = _repo(request)
    m = _week(request, "network_weekly", week)
    df = repo.table(m["release_id"]).merge(
        repo.units[["unit_id", "unit_name", "county_code"]], on="unit_id"
    )
    cols = list(s.NetworkRow.model_fields)
    return s.Network(
        release_id=m["release_id"],
        week_start=m["period_start"],
        week_end=m["period_end"],
        rows=[s.NetworkRow(**r) for r in _records(df[cols])],
        meta=s.meta([m["release_id"]]),
    )


@router.get("/mpesa", response_model=s.Mpesa, responses={403: {"model": s.Problem}})
def mpesa(request: Request, preview: bool = False) -> s.Mpesa:
    """403 unless preview=true; then the lagged SYNTHETIC M-PESA activity index (restricted)."""
    if not preview:
        raise HTTPException(403, "The M-PESA index is restricted: add preview=true to view it.")
    repo = _repo(request)
    items = repo.of("mpesa_index_weekly")
    if not items:
        raise HTTPException(503, "No M-PESA index releases are published yet (make releases).")
    rows: list[s.MpesaRow] = []
    for m in items:
        for r in _records(repo.table(m["release_id"])):
            code = int(r["county_code"])
            rows.append(
                s.MpesaRow(
                    week=m["period_start"],
                    release_id=m["release_id"],
                    county_code=code,
                    county_name=repo.counties[code],
                    index_value=float(r["index_value"]),
                    ci95_halfwidth=float(r["ci95_halfwidth"]),
                )
            )
    first = items[0]
    return s.Mpesa(
        restricted=True,
        lag_weeks=int(first["lag_weeks"]),
        index_base=first.get("index_base"),
        note="Synthetic demo index. Restricted: not for operational use.",
        rows=rows,
        meta=s.meta([m["release_id"] for m in items]),
    )


# --- AI layer (04): pre-computed artefacts --------------------------------------------------


def _ai(request: Request, name: str) -> dict[str, Any]:
    doc = _repo(request).artifact(name)
    if doc is None:
        raise HTTPException(503, f"AI artefact {name} is not built yet (make ai).")
    return doc


@router.get("/ai/alerts", response_model=s.Alerts)
def ai_alerts(
    request: Request,
    start: Annotated[dt.date | None, Query(alias="from")] = None,
    end: Annotated[dt.date | None, Query(alias="to")] = None,
    type: s.AlertType | None = None,
) -> s.Alerts:
    """Anomaly alerts from presence and network releases (04 §2); filter by week range and type."""
    doc = _ai(request, "alerts.json")
    items = doc["alerts"]
    if type:
        items = [a for a in items if a["type"] == type]
    if start:
        items = [a for a in items if a["weeks"][-1] >= start.isoformat()]
    if end:
        items = [a for a in items if a["weeks"][0] <= end.isoformat()]
    ids = list(dict.fromkeys(r for a in items for r in a["release_ids"]))
    return s.Alerts(
        alerts=[s.Alert(**a) for a in items],
        method=doc["method"],
        network_alerts=doc["network_alerts"],
        meta=s.meta(ids),
    )


@router.get("/ai/forecast-scorecard", response_model=s.ForecastScorecard)
def ai_forecast_scorecard(request: Request) -> s.ForecastScorecard:
    """Backtest metrics for the presence forecasts (04 §1)."""
    doc = _ai(request, "forecast_scorecard.json")
    body = {k: v for k, v in doc.items() if k != "meta"}
    return s.ForecastScorecard(**body, meta=s.meta(doc["meta"]["release_ids"]))


@router.get("/ai/calibration", response_model=s.Calibration)
def ai_calibration(request: Request) -> s.Calibration:
    """County population estimates, ridge leave-one-out validation and the honesty note (04 §3)."""
    doc = _ai(request, "calibration.json")
    body = {k: v for k, v in doc.items() if k != "meta"}
    return s.Calibration(**body, meta=s.meta(doc["meta"]["release_ids"]))


_ASK_HITS: dict[str, deque[float]] = {}
_ASK_LOCK = threading.Lock()


def _rate_limited(request: Request, bucket: str = "ask", limit: int | None = None) -> bool:
    """In-memory sliding window per client IP (06: /ai/ask and /twin/*/scenario)."""
    limit = get_config().ai.ask.rate_limit_per_minute if limit is None else limit
    ip = request.client.host if request.client else "unknown"
    key = f"{id(request.app)}:{bucket}:{ip}"
    now = time.monotonic()
    with _ASK_LOCK:
        for k in [k for k, h in _ASK_HITS.items() if not h or now - h[-1] > 60]:
            del _ASK_HITS[k]  # idle clients are forgotten, so the table stays small
        hits = _ASK_HITS.setdefault(key, deque())
        while hits and now - hits[0] > 60:
            hits.popleft()
        if len(hits) >= limit:
            return True
        hits.append(now)
    return False


def _limit_access(request: Request) -> None:
    """Downloads append signed audit events, so they share one per-client limit (P19 review)."""
    limit = get_config().api.access_rate_limit_per_minute
    if _rate_limited(request, "access", limit):
        raise HTTPException(429, f"Too many downloads: the limit is {limit} per minute per client.")


def _asker(request: Request) -> Asker:
    asker: Asker | None = getattr(request.app.state, "asker", None)
    if asker is None:
        st = request.app.state.settings
        asker = Asker(
            provider=st.llm_mode,
            ollama_base_url=st.ollama_base_url or None,
            ai_dir=st.artifacts_dir / "ai",
        )
        request.app.state.asker = asker
    return asker


@router.post("/ai/ask", response_model=s.AskResponse, responses={429: {"model": s.Problem}})
def ai_ask(request: Request, body: s.AskRequest) -> s.AskResponse:
    """Retrieval-only answers grounded in published releases and artefacts (04 §4).

    The audit log records a SHA-256 of the question, never its text.
    """
    if _rate_limited(request):
        limit = get_config().ai.ask.rate_limit_per_minute
        raise HTTPException(429, f"Too many questions: the limit is {limit} per minute per client.")
    try:
        res = _asker(request).ask(body.question)
    except ModelMissingError as exc:
        raise HTTPException(503, str(exc)) from exc
    digest = hashlib.sha256(body.question.encode("utf-8")).hexdigest()
    _audit(request).record(
        "ask",
        f"question_sha256:{digest}",
        {
            "question_sha256": digest,
            "mode": res.mode,
            "refused": res.refused,
            "refusal_reason": res.refusal_reason,
            "grounded": res.grounded,
            "citations": res.citations,
        },
    )
    rids = [c for c in res.citations if c.startswith("MOS-")]
    return s.AskResponse(
        answer=res.answer,
        citations=res.citations,
        figures=[s.AskFigure(**f) for f in res.figures],
        grounded=res.grounded,
        mode="ollama" if res.mode == "ollama" else "extractive",
        refused=res.refused,
        refusal_reason=res.refusal_reason,
        confidence=res.confidence,
        meta=s.meta(rids),
    )


# --- research tier (04 §5) -------------------------------------------------------------------


@router.get("/research/synthetic-trips", response_class=Response)
def synthetic_trips(
    request: Request,
    release_id: str,
    n: Annotated[int, Query(ge=1, le=get_config().api.research_trips_max)],
) -> Response:
    """CSV of n synthetic trips sampled in proportion to max(noisy_value, 0) of one OD release.

    Post-processing of a published DP release: no new privacy cost. Labelled as a derived
    product; the same request always returns the same file.
    """
    _limit_access(request)
    repo = _repo(request)
    m = _manifest(request, release_id)
    if m["dataset"] != "od_monthly":
        raise HTTPException(400, "Synthetic trips are sampled from an od_monthly release only.")
    df = repo.table(release_id)
    weights = np.clip(df["noisy_value"].to_numpy(dtype=float), 0, None)
    if weights.sum() <= 0:
        raise HTTPException(400, "This release has no positive flows to sample from.")
    seed = get_config().seed + zlib.crc32(f"synthetic-trips:{release_id}:{n}".encode())
    pick = np.random.default_rng(seed).choice(len(df), size=n, p=weights / weights.sum())
    o = df["origin_code"].to_numpy()[pick].astype(int)
    d = df["dest_code"].to_numpy()[pick].astype(int)
    trips = pd.DataFrame(
        {
            "trip": np.arange(1, n + 1),
            "origin_code": o,
            "origin_name": [repo.counties[int(c)] for c in o],
            "dest_code": d,
            "dest_name": [repo.counties[int(c)] for c in d],
        }
    )
    label = f"# Derived from DP release {release_id}; not real trips. Synthetic demo data.\n"
    _audit(request).record("access", release_id, {"route": "research/synthetic-trips", "n": n})
    return Response(
        label + trips.to_csv(index=False),
        media_type="text/csv",
        headers={
            "X-Mosaic-Derived-From": release_id,
            "Content-Disposition": f'attachment; filename="{release_id}-synthetic-trips.csv"',
        },
    )


# --- privacy ------------------------------------------------------------------------------


def _budget(repo: Repository) -> list[s.BudgetDataset]:
    out = []
    for name, d in repo.ledger["datasets"].items():
        cap = float(d["cap"])
        years = [
            s.BudgetYear(
                year=int(y),
                spent=float(v["spent"]),
                releases=int(v["releases"]),
                remaining=round(cap - float(v["spent"]), 6),
            )
            for y, v in sorted(d["by_year"].items())
        ]
        out.append(s.BudgetDataset(dataset=name, annual_cap=cap, years=years))
    return out


@router.get("/privacy/budget", response_model=s.Budget)
def budget(request: Request) -> s.Budget:
    repo = _repo(request)
    capped = set(repo.ledger["datasets"])
    counts: dict[str, int] = {}
    for e in repo.ledger["entries"]:
        if e["dataset"] not in capped:
            counts[e["dataset"]] = counts.get(e["dataset"], 0) + 1
    dp = get_config().dp
    return s.Budget(
        privacy_unit=dp.privacy_unit,
        composition=dp.composition,
        datasets=_budget(repo),
        uncapped=[s.Uncapped(dataset=k, releases=v) for k, v in sorted(counts.items())],
        meta=s.meta(),
    )


@router.get("/privacy/audit", response_model=s.AuditPage)
def audit(
    request: Request,
    limit: Annotated[int, Query(ge=1, le=get_config().api.audit_page_max)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> s.AuditPage:
    """Audit entries in chain order: the committed log, then this server's runtime log."""
    entries = _repo(request).audit_entries()
    return s.AuditPage(
        total=len(entries),
        items=[s.AuditEntry(**e) for e in entries[offset : offset + limit]],
        meta=s.meta(),
    )


@router.post("/privacy/audit/verify", response_model=s.AuditVerify)
def audit_verify(request: Request) -> s.AuditVerify:
    """Verify the hash chain and signatures (committed then runtime), then log the check."""
    from mosaic.audit import load_public_key

    repo = _repo(request)
    paths = [repo.committed_audit]
    if repo.s.runtime_audit_path.exists():
        paths.append(repo.s.runtime_audit_path)
    result = verify(paths, load_public_key(repo.public_key_path))
    _audit(request).record("verify", "audit_chain", result)
    return s.AuditVerify(**result, meta=s.meta())


# --- report -------------------------------------------------------------------------------


@router.get("/report/national", response_model=s.NationalReport)
def report_national(request: Request) -> s.NationalReport:
    """Data for the public report page: the latest week and month of each public dataset."""
    repo = _repo(request)
    if not repo.of("presence_weekly") or not repo.of("od_monthly"):
        raise HTTPException(503, "No releases are published yet (make releases).")
    p = repo.of("presence_weekly")[-1]
    ptab = repo.table(p["release_id"])
    scale = get_config().synth.scale_n
    pres = ptab.groupby("county_code")["value"].sum() * scale
    counties = [
        s.CountyPresence(county_code=c, county_name=n, presence=int(pres.get(c, 0)))
        for c, n in repo.counties.items()
    ]
    o = repo.of("od_monthly")[-1]
    n = repo.of("network_weekly")[-1]
    net = repo.table(n["release_id"])
    return s.NationalReport(
        presence=s.NationalPresence(
            release_id=p["release_id"],
            week_start=p["period_start"],
            total=sum(c.presence for c in counties),
            total_ci95_halfwidth=float((ptab["ci95_halfwidth"].astype(float) ** 2).sum() ** 0.5)
            * scale,
            synthetic_total=int(ptab["value"].sum()),
        ),
        counties=counties,
        top_flows=_flows(
            repo, _top(repo.table(o["release_id"]), get_config().api.report_top_flows)
        ),
        od_month=o["period_start"][:7],
        network=s.NationalNetwork(
            release_id=n["release_id"],
            week_start=n["period_start"],
            units=len(net),
            mean_availability_pct=round(float(net["availability_pct"].mean()), 2),
            mean_throughput_mbps=round(float(net["avg_throughput_mbps"].mean()), 2),
        ),
        budget=_budget(repo),
        meta=s.meta([p["release_id"], o["release_id"], n["release_id"]]),
    )


# --- twin (05 §1-2): calibration summaries; unit totals only, never cohort coordinates ------

TWIN_LABEL = "Scenario, not prediction. Synthetic, derived from DP releases."


@router.get("/twin/counties", response_model=s.TwinCounties)
def twin_counties(request: Request) -> s.TwinCounties:
    """The 47 county twins with their calibration status (05 §1)."""
    rows = _repo(request).twin_index
    ids = list(dict.fromkeys(r for row in rows for r in row.get("release_ids", [])))
    return s.TwinCounties(
        label=TWIN_LABEL,
        counties=[
            s.TwinCountyRow(**{k: v for k, v in r.items() if k != "release_ids"}) for r in rows
        ],
        meta=s.meta(ids),
    )


@router.get("/twin/backtest", response_model=s.TwinBacktest, responses={503: {"model": s.Problem}})
def twin_backtest(request: Request) -> s.TwinBacktest:
    """Drought back-test of the twin (05 §5): calibrated before the detected drought start."""
    path = _repo(request).s.artifacts_dir / "twin" / "backtest.json"
    if not path.exists():
        raise HTTPException(503, "The twin back-test is not built yet (make twin).")
    doc = json.loads(path.read_text(encoding="utf-8"))
    body = {k: v for k, v in doc.items() if k != "meta"}
    return s.TwinBacktest(**body, meta=s.meta(doc["meta"]["release_ids"]))


_SCENARIO: TypeAdapter[Any] = TypeAdapter(s.TwinScenarioResult)


@router.post(
    "/twin/{county_code}/scenario",
    response_model=s.TwinScenarioResult,
    responses={404: {"model": s.Problem}, 422: {"model": s.Problem}, 429: {"model": s.Problem}},
)
def twin_scenario(request: Request, county_code: int, body: s.TwinScenarioRequest) -> Any:
    """Run one library scenario on a county twin (05 §3); 422 for prohibited or invalid input.

    The audit event records the type, county, a SHA-256 of the cleaned parameters (pins at
    3 dp) and the duration, never the parameters themselves.
    """
    if not 1 <= county_code <= 47 or _repo(request).twin(county_code) is None:
        raise HTTPException(404, f"No twin calibration for county {county_code}.")
    if _rate_limited(request, "twin", get_config().twin.scenario.rate_limit_per_minute):
        raise HTTPException(429, "Too many scenario runs: please wait a minute.")
    data_dir = _repo(request).s.artifacts_dir.parent
    try:
        result = run_scenario(context_for(county_code, data_dir), body.type, body.params)
    except ScenarioError as exc:
        raise HTTPException(422, str(exc)) from exc
    _audit(request).record(
        "scenario",
        f"county:{county_code}",
        {
            "type": result["type"],
            "county": county_code,
            "params_sha256": result["params_sha256"],
            "duration_ms": result["duration_ms"],
        },
    )
    return _SCENARIO.validate_python({**result, "meta": s.meta(result["release_ids"])})


@router.get(
    "/twin/{county_code}", response_model=s.TwinCounty, responses={404: {"model": s.Problem}}
)
def twin_county(request: Request, county_code: int) -> s.TwinCounty:
    """Cohort summary for one county: weighted unit totals (small ones suppressed), kernel meta."""
    repo = _repo(request)
    doc = repo.twin(county_code) if 1 <= county_code <= 47 else None
    if doc is None:
        raise HTTPException(404, f"No twin calibration for county {county_code}.")
    floor = get_config().twin.min_population_for_any_output
    cohorts = doc["cohorts"]
    totals = np.bincount(cohorts["unit"], weights=cohorts["weight"], minlength=len(doc["units"]))
    hidden = {i for i, t in enumerate(totals) if t < floor}
    # complementary suppression (10 A.3): while the hidden units sum to less than the floor, also
    # hide the smallest shown unit, so neither the remainder nor P_c minus the shown units gives
    # one small unit back
    for i in sorted(range(len(totals)), key=lambda j: float(totals[j])):
        if not hidden or sum(float(totals[j]) for j in hidden) >= floor:
            break
        hidden.add(i)
    units = []
    suppressed = 0.0
    for i, (u, total) in enumerate(zip(doc["units"], totals, strict=True)):
        hide = i in hidden
        suppressed += float(total) if hide else 0.0
        units.append(
            s.TwinUnit(
                unit_id=u["unit_id"],
                unit_name=u["unit_name"],
                urban=u["urban"],
                merged=u["merged"],
                population=None if hide else round(float(total), 1),
                suppressed=hide,
                baseline_share=None if hide else u["baseline_share"],
                drought_share=None if hide else u["drought_share"],
            )
        )
    k = doc["kernel"]
    names = {r["county_code"]: r.get("county_name") for r in repo.twin_index}
    top = sorted(zip(k["dest_codes"], k["dest_probs"], strict=True), key=lambda d: -d[1])[:5]
    kernel = {
        "n_units": len(doc["units"]),
        "method": k["method"],
        "gravity_distance_decay": k["gravity_distance_decay"],
        "within_county_move_share": k["within_county_move_share"],
        "out_share_weekly": k["out_share"],
        "top_destinations": [
            {"county_code": c, "county_name": names.get(c), "share": p} for c, p in top
        ],
    }
    return s.TwinCounty(
        label=TWIN_LABEL,
        county_code=county_code,
        county_name=doc["meta"]["county_name"],
        calibrated_at=doc["meta"]["calibrated_at"],
        population=doc["population"]["P_c"],
        n_agents=doc["population"]["n_agents"],
        agent_weight=doc["population"]["weight"],
        suppressed_population=round(suppressed, 1),
        min_population_for_any_output=floor,
        units=units,
        drought=doc["drought"],
        kernel=kernel,
        backtest=doc["meta"]["backtest"],
        meta=s.meta(doc["meta"]["release_ids"]),
    )
