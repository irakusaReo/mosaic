"""Economic Signals endpoints (06, ADR 0012): published M-PESA releases and artefacts, read only.

Indices, changes and margins are post-processing of published DP values. County level is the
finest there is, and every response carries the notice and the publication lag.
"""

from __future__ import annotations

import datetime as dt
import json
from typing import Annotated, Any

import numpy as np
from fastapi import APIRouter, HTTPException, Query, Request

from mosaic.api import schemas as s
from mosaic.api.repository import Repository
from mosaic.api.routes import TWIN_LABEL, _ai, _records, _repo
from mosaic.calibration.economy import (
    BANDS,
    CATEGORY,
    INDEX,
    NATIONAL,
    CountySeries,
    change_half,
    change_pct,
    shares,
)
from mosaic.config import get_config
from mosaic.twin.economic import BACKTEST, ELASTICITIES, mpesa_events

router = APIRouter(prefix="/api/v1")
County = Annotated[int, Query(ge=0, le=47, description="0 = Kenya")]
UNAVAILABLE: dict[int | str, dict[str, Any]] = {503: {"model": s.Problem}}


def _lag() -> int:
    return int(get_config().dp.datasets[INDEX].lag_weeks or 0)


def _series(repo: Repository, dataset: str) -> CountySeries:
    if not repo.of(dataset):
        raise HTTPException(503, f"No {dataset} releases are published yet (make releases).")
    return repo.economy(dataset)


def _name(repo: Repository, code: int) -> str:
    return "Kenya" if code == NATIONAL else repo.counties[code]


def _periods(x: CountySeries) -> list[s.MpesaPeriod]:
    return [
        s.MpesaPeriod(start=p.isoformat(), release_id=r)
        for p, r in zip(x.periods, x.release_ids, strict=True)
    ]


def _list(a: np.ndarray, digits: int = 2) -> list[Any]:
    return [None if np.isnan(v) else round(float(v), digits) for v in a]


def _base() -> str:
    n = get_config().economic.index_base_weeks
    return f"100 = the mean of the first {n} published weeks"


@router.get("/mpesa", response_model=s.Mpesa, responses=UNAVAILABLE)
def mpesa(request: Request) -> s.Mpesa:
    """Weekly M-PESA activity index by county and for Kenya, with year-on-year change."""
    repo, eco = _repo(request), get_config().economic
    x = _series(repo, INDEX)

    def one(code: int) -> s.MpesaSeries:
        sums, _, half = x.select(code)
        v = sums[:, 0]
        index, ci = x.index(code)
        margin = np.full(len(v), np.nan)
        n = eco.year_weeks
        if len(v) > n:
            margin[n:] = change_half(v[n:], v[:-n], half)
        return s.MpesaSeries(
            county_code=code,
            county_name=_name(repo, code),
            index_value=_list(index[:, 0]),
            ci95_halfwidth=round(float(ci[0, 0]), 2),
            yoy_pct=_list(change_pct(v, n)),
            yoy_ci95=_list(margin),
        )

    return s.Mpesa(
        notice=eco.notice,
        lag_weeks=_lag(),
        index_base=_base(),
        note="Transactions, not shillings. Each line counts at most "
        f"{get_config().dp.datasets[INDEX].contributions} transactions a week, so changes look "
        "smaller than they are.",
        periods=_periods(x),
        national=one(NATIONAL),
        counties=[one(c) for c in x.codes],
        meta=s.meta(x.release_ids),
    )


@router.get("/mpesa/categories", response_model=s.MpesaCategories, responses=UNAVAILABLE)
def mpesa_categories(request: Request, county_code: County = NATIONAL) -> s.MpesaCategories:
    """Weekly index and share of each transaction category, for one county or Kenya."""
    repo, eco = _repo(request), get_config().economic
    x = _series(repo, CATEGORY)
    sums, _, half = x.select(county_code)
    index, ci = x.index(county_code)
    share = shares(sums)
    return s.MpesaCategories(
        notice=eco.notice,
        lag_weeks=_lag(),
        county_code=county_code,
        county_name=_name(repo, county_code),
        index_base=_base() + ", per category",
        periods=_periods(x),
        categories=[
            s.MpesaCategory(
                category=k,
                index_value=_list(index[:, j]),
                ci95_halfwidth=round(float(ci[0, j]), 2),
                share_pct=_list(share[:, j]),
                yoy_pct=_list(change_pct(sums[:, j], eco.year_weeks)),
                low_precision=bool(half > eco.low_precision_share * abs(float(sums[-1, j]))),
            )
            for j, k in enumerate(x.keys)
        ],
        meta=s.meta(x.release_ids),
    )


@router.get("/mpesa/value-bands", response_model=s.MpesaBands, responses=UNAVAILABLE)
def mpesa_value_bands(request: Request, county_code: County = NATIONAL) -> s.MpesaBands:
    """Monthly share of transactions by size, for one county or Kenya."""
    repo = _repo(request)
    x = _series(repo, BANDS)
    sums, _, half = x.select(county_code)
    share = shares(sums)
    margin = half / np.maximum(np.maximum(sums, 0).sum(axis=1), 1.0) * 100
    return s.MpesaBands(
        notice=get_config().economic.notice,
        lag_weeks=_lag(),
        county_code=county_code,
        county_name=_name(repo, county_code),
        periods=_periods(x),
        bands=[
            s.MpesaBand(band=k, share_pct=_list(share[:, j]), ci95_halfwidth=_list(margin))
            for j, k in enumerate(x.keys)
        ],
        meta=s.meta(x.release_ids),
    )


@router.get("/mpesa/events", response_model=s.MpesaEvents)
def mpesa_events_list(request: Request) -> s.MpesaEvents:
    """Injected synthetic events with an M-PESA effect, for chart overlays (public config)."""
    codes = {n: c for c, n in _repo(request).counties.items()}
    return s.MpesaEvents(
        notice=get_config().economic.notice,
        source="Injected synthetic events, config/mosaic.yaml synth.events (public)",
        events=[
            s.MpesaEvent(
                type=e.type,
                counties=list(e.counties),
                county_codes=[codes[c] for c in e.counties],
                start_week=e.start_week.isoformat(),
                end_week=(e.start_week + dt.timedelta(weeks=e.weeks - 1)).isoformat(),
            )
            for e in sorted(mpesa_events().values(), key=lambda e: e.start_week)
        ],
        meta=s.meta(),
    )


@router.get("/mpesa/forecast", response_model=s.MpesaForecast, responses=UNAVAILABLE)
def mpesa_forecast(request: Request, county_code: County = NATIONAL) -> s.MpesaForecast:
    """Nowcast and forecast of the index with its back-test scores (04 §1b). Model output."""
    repo = _repo(request)
    card, frame = _ai(request, "economic_scorecard.json"), repo.economic_forecasts
    if frame is None:
        raise HTTPException(503, "The economic forecast is not built yet (make ai).")
    row = (
        card["national_index"]
        if county_code == NATIONAL
        else next(c for c in card["counties"] if c["county_code"] == county_code)
    )
    mine = frame[frame["county_code"] == county_code].sort_values("step")
    return s.MpesaForecast(
        notice=card["notice"],
        lag_weeks=_lag(),
        county_code=county_code,
        county_name=_name(repo, county_code),
        honesty_note=card["honesty_note"],
        settings=card["settings"],
        scorecard=row,
        across_counties=card["across_counties"],
        target=card["target"],
        points=[
            s.MpesaForecastPoint(**{k: v for k, v in r.items() if k != "county_code"})
            for r in _records(mine)
        ],
        meta=s.meta(card["meta"]["release_ids"]),
    )


@router.get("/twin/economic", response_model=s.TwinEconomic, responses=UNAVAILABLE)
def twin_economic(request: Request) -> s.TwinEconomic:
    """Elasticities with their uncertainty, and the economic back-test (05 §1b, §5)."""
    folder = _repo(request).s.artifacts_dir / "twin"
    if not (folder / ELASTICITIES).exists() or not (folder / BACKTEST).exists():
        raise HTTPException(503, "The economic elasticities are not built yet (make twin).")
    doc = json.loads((folder / ELASTICITIES).read_text(encoding="utf-8"))
    bt = json.loads((folder / BACKTEST).read_text(encoding="utf-8"))
    return s.TwinEconomic(
        label=TWIN_LABEL,
        notice=doc["notice"],
        lag_weeks=_lag(),
        method=doc["method"],
        events=doc["events"],
        backtest={k: v for k, v in bt.items() if k != "meta"},
        meta=s.meta(doc["meta"]["release_ids"]),
    )
