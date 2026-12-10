"""Response models (06). These drive the OpenAPI spec the frontend types are generated from."""

from __future__ import annotations

import datetime as dt
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from mosaic.config import get_config

Dataset = Literal["presence_weekly", "od_monthly", "mpesa_index_weekly", "network_weekly"]


class Meta(BaseModel):
    synthetic: Literal[True] = True
    generated_at: str
    release_ids: list[str] = Field(default_factory=list)


def meta(release_ids: list[str] | None = None) -> Meta:
    now = dt.datetime.now(dt.UTC).replace(microsecond=0).isoformat()
    return Meta(generated_at=now, release_ids=release_ids or [])


class Problem(BaseModel):
    type: str = "about:blank"
    title: str
    status: int
    detail: str
    meta: Meta


class Health(BaseModel):
    status: Literal["ok"]
    version: str
    llm_mode: str
    audit_signing: bool
    meta: Meta


class Fact(BaseModel):
    id: str
    fact: str
    source: str


class Facts(BaseModel):
    last_verified: str | None
    facts: list[Fact]
    meta: Meta


class ReleaseSummary(BaseModel):
    release_id: str
    dataset: Dataset
    period_start: str
    period_end: str
    epsilon: float
    rows: int
    restricted: bool
    file_sha256: str


class ReleasePage(BaseModel):
    items: list[ReleaseSummary]
    page: int
    page_size: int
    total: int
    meta: Meta


class ReleaseDetail(BaseModel):
    manifest: dict[str, Any]
    preview: list[dict[str, Any]]
    meta: Meta


class PresenceRow(BaseModel):
    unit_id: str
    unit_name: str
    county_code: int
    value: int
    display_value: str
    ci95_halfwidth: float
    merged: bool


class Presence(BaseModel):
    release_id: str
    week_start: str
    week_end: str
    rows: list[PresenceRow]
    meta: Meta


class SeriesPoint(BaseModel):
    week: str
    release_id: str
    value: int
    display_value: str
    ci95_halfwidth: float


class ForecastPoint(BaseModel):
    week: str
    yhat: float
    model: str


class IntervalPoint(BaseModel):
    week: str
    lo80: float
    hi80: float


class PresenceSeries(BaseModel):
    unit_id: str
    unit_name: str
    county_code: int
    points: list[SeriesPoint]
    forecast: list[ForecastPoint] | None = None
    interval: list[IntervalPoint] | None = None
    forecast_note: str | None = None
    meta: Meta


AlertType = Literal["displacement", "surge", "outage", "unclassified"]


class Alert(BaseModel):
    id: str
    type: AlertType
    severity: Literal["low", "medium", "high"]
    weeks: list[str]
    units: list[str]
    unit_names: list[str]
    counties: list[str]
    county_codes: list[int]
    n_units: int
    drops: int
    rises: int
    z: float
    peak_unit: str
    peak_unit_name: str
    peak_week: str
    network_alert: bool
    release_ids: list[str]
    explanation: str


class Alerts(BaseModel):
    alerts: list[Alert]
    method: dict[str, Any]
    network_alerts: dict[str, Any]
    meta: Meta


class ForecastScorecard(BaseModel):
    honesty_note: str
    settings: dict[str, Any]
    national: dict[str, Any]
    counties: list[dict[str, Any]]
    target: dict[str, Any]
    meta: Meta


DroughtMethod = Literal["observed", "transfer_assumption", "baseline"]


class TwinCountyRow(BaseModel):
    county_code: int
    county_name: str | None = None
    status: Literal["calibrated", "not built"]
    calibrated_at: str | None = None
    n_agents: int | None = None
    n_units: int | None = None
    population: float | None = None
    drought_method: DroughtMethod | None = None


class TwinScenarioRequest(BaseModel):
    type: str = Field(max_length=64, description="a scenario type from the library (05 §3)")
    params: dict[str, Any]


class TwinScenarioResult(BaseModel):
    model_config = ConfigDict(extra="allow")

    type: str
    county_code: int
    county_name: str
    label: Literal["Scenario, not prediction"]
    params: dict[str, Any]
    params_sha256: str
    replications: int
    horizon_weeks: int
    assumptions: list[str]
    notes: list[str]
    release_ids: list[str]
    calibrated_at: str
    backtest: dict[str, Any]
    duration_ms: int
    meta: Meta


class TwinBacktest(BaseModel):
    model_config = ConfigDict(extra="allow")

    label: str
    calibration_cutoff: str
    spearman_rho: float | None
    coverage: float | None
    targets: dict[str, Any]
    meta: Meta


class TwinCounties(BaseModel):
    label: str
    counties: list[TwinCountyRow]
    meta: Meta


class TwinUnit(BaseModel):
    unit_id: str
    unit_name: str
    urban: bool
    merged: bool
    population: float | None = Field(description="weighted cohort population; null if suppressed")
    suppressed: bool
    baseline_share: float
    drought_share: float


class TwinCounty(BaseModel):
    label: str
    county_code: int
    county_name: str
    calibrated_at: str
    population: float
    n_agents: int
    agent_weight: float
    suppressed_population: float
    min_population_for_any_output: int
    units: list[TwinUnit]
    drought: dict[str, Any]
    kernel: dict[str, Any]
    backtest: dict[str, Any]
    meta: Meta


class Calibration(BaseModel):
    honesty_note: str
    method: dict[str, Any]
    national: dict[str, Any]
    counties: list[dict[str, Any]]
    ridge: dict[str, Any]
    meta: Meta


class Flow(BaseModel):
    origin_code: int
    origin_name: str
    dest_code: int
    dest_name: str
    value: int
    display_value: str
    ci95_halfwidth: float


class Matrix(BaseModel):
    codes: list[int]
    names: list[str]
    values: list[list[int | None]]


class OD(BaseModel):
    release_id: str
    month: str
    top: list[Flow]
    matrix: Matrix
    meta: Meta


class NetworkRow(BaseModel):
    unit_id: str
    unit_name: str
    county_code: int
    availability_pct: float
    avg_throughput_mbps: float
    peak_load_pct: float
    sites: int


class Network(BaseModel):
    release_id: str
    week_start: str
    week_end: str
    rows: list[NetworkRow]
    meta: Meta


class MpesaRow(BaseModel):
    week: str
    release_id: str
    county_code: int
    county_name: str
    index_value: float
    ci95_halfwidth: float


class Mpesa(BaseModel):
    restricted: Literal[True]
    lag_weeks: int
    index_base: Any
    note: str
    rows: list[MpesaRow]
    meta: Meta


class BudgetYear(BaseModel):
    year: int
    spent: float
    releases: int
    remaining: float


class BudgetDataset(BaseModel):
    dataset: Dataset
    annual_cap: float
    years: list[BudgetYear]


class Uncapped(BaseModel):
    dataset: Dataset
    releases: int


class Budget(BaseModel):
    privacy_unit: str
    composition: str
    datasets: list[BudgetDataset]
    uncapped: list[Uncapped]
    meta: Meta


class AuditEntry(BaseModel):
    seq: int
    ts: str
    event: str
    subject: str
    payload_sha256: str
    prev_hash: str
    hash: str
    sig: str


class AuditPage(BaseModel):
    total: int
    items: list[AuditEntry]
    meta: Meta


class AuditVerify(BaseModel):
    ok: bool
    checked: int
    first_bad_seq: int | None
    meta: Meta


class CountyPresence(BaseModel):
    county_code: int
    county_name: str
    presence: int


class NationalPresence(BaseModel):
    release_id: str
    week_start: str
    total: int


class NationalNetwork(BaseModel):
    release_id: str
    week_start: str
    units: int
    mean_availability_pct: float
    mean_throughput_mbps: float


class NationalReport(BaseModel):
    presence: NationalPresence
    counties: list[CountyPresence]
    top_flows: list[Flow]
    od_month: str
    network: NationalNetwork
    budget: list[BudgetDataset]
    meta: Meta


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=get_config().ai.ask.max_question_chars)


class AskFigure(BaseModel):
    value: float
    unit: str
    source_id: str


class AskResponse(BaseModel):
    answer: str
    citations: list[str]
    figures: list[AskFigure]
    grounded: bool
    mode: Literal["ollama", "extractive"]
    refused: bool
    refusal_reason: str | None
    confidence: str
    meta: Meta
