"""Response models (06). These drive the OpenAPI spec the frontend types are generated from."""

from __future__ import annotations

import datetime as dt
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field

from mosaic.config import get_config
from mosaic.twin.params import SiteType

Dataset = Literal[
    "presence_weekly",
    "od_monthly",
    "mpesa_index_weekly",
    "mpesa_category_weekly",
    "mpesa_bands_monthly",
    "network_weekly",
]


def scale_note(n: int) -> str:
    """ADR 0011 §3.5: counts are served as estimated phone lines (scaled estimate)."""
    return (
        f"Counts are estimated phone lines (scaled estimate): the DP release value x {n}, and "
        f"the margin x {n}. One synthetic line stands for {n} real lines, calibrated to "
        "Safaricom's published Kenya total [F-19]. Scaling is post-processing, so it costs no "
        "privacy budget [F-12]. Synthetic demo data, not real counts."
    )


class Meta(BaseModel):
    synthetic: Literal[True] = True
    generated_at: str
    release_ids: list[str] = Field(default_factory=list)
    scale_n: int
    scale_note: str


def meta(release_ids: list[str] | None = None) -> Meta:
    now = dt.datetime.now(dt.UTC).replace(microsecond=0).isoformat()
    n = get_config().synth.scale_n
    return Meta(
        generated_at=now, release_ids=release_ids or [], scale_n=n, scale_note=scale_note(n)
    )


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


class CountyBBox(BaseModel):
    county_code: int
    county_name: str
    bbox: list[float] = Field(description="[west, south, east, north], degrees")


class UnitBBox(BaseModel):
    unit_id: str
    county_code: int
    bbox: list[float] = Field(description="[west, south, east, north], degrees")


class GeoBBoxes(BaseModel):
    """Bounding boxes from the full-detail geometry, for zooming the maps (no release values)."""

    source: str
    national: list[float]
    counties: list[CountyBBox]
    units: list[UnitBBox]
    meta: Meta


class ReleaseSummary(BaseModel):
    release_id: str
    dataset: Dataset
    period_start: str
    period_end: str
    epsilon: float
    rows: int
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
    value: int  # estimated phone lines (scaled estimate) = synthetic_value x meta.scale_n
    display_value: str
    ci95_halfwidth: float  # scaled with value
    synthetic_value: int  # the DP release value, in synthetic lines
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
    value: int  # scaled estimate
    display_value: str
    ci95_halfwidth: float
    synthetic_value: int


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


AlertType = Literal[
    "displacement",
    "surge",
    "outage",
    "unclassified",
    "econ_drop",
    "econ_rise",
    "cash_out_spike",
]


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
    economic_notice: str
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


class Band(BaseModel):
    """5th, 50th and 95th percentiles over seeded replications; all null when suppressed."""

    p5: float | None
    p50: float | None
    p95: float | None


class _ScenarioBase(BaseModel):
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


class LatLon(BaseModel):
    lat: float
    lon: float


class EconomicBlock(BaseModel):
    """Economic output of a movement scenario (05 §3): notice, lag and the releases it uses."""

    notice: str
    lag_weeks: int
    release_ids: list[str]


class FacilityEconomy(EconomicBlock):
    categories: list[str]
    index_base: str


class FacilitySite(BaseModel):
    site: int
    point: LatLon = Field(description="the caller's pin, rounded to 3 dp")
    population: Band
    suppressed: bool
    marginal_gain: Band
    activity_index: Band = Field(description="100 = an average sub-county of the county")


class FacilityResult(_ScenarioBase):
    type: Literal["facility_placement"]
    site_type: SiteType
    condition: Literal["normal", "drought"]
    radius_km: float
    sites: list[FacilitySite]
    combined: Band
    best_site: int | None
    economic: FacilityEconomy


class Destination(Band):
    destination: str
    kind: Literal["unit", "county"]
    name: str


class DisplacementWeek(BaseModel):
    week: int
    destinations: list[Destination]
    suppressed_p50: float | None
    suppressed_destinations: int


class OriginLoss(BaseModel):
    unit_id: str
    unit_name: str
    activity_lost_pct: Band
    suppressed: bool


class HostPressure(BaseModel):
    destination: str
    kind: Literal["unit", "county"]
    name: str
    arrivals_pct: Band
    added_activity_pct: Band


class DisplacementEconomy(EconomicBlock):
    week: int
    origins: list[OriginLoss]
    hosts: list[HostPressure]


class DisplacementResult(_ScenarioBase):
    type: Literal["displacement"]
    displacement_type: Literal["drought", "flood"]
    weeks: list[DisplacementWeek]
    economic: DisplacementEconomy


class SurgeUnit(BaseModel):
    unit_id: str
    unit_name: str
    peak: Band
    baseline_peak: Band
    suppressed: bool


class SurgeOrigin(BaseModel):
    county_code: int
    county_name: str
    share: float


class SurgeEconomy(EconomicBlock):
    merchant_uplift_pct: Band
    total_uplift_pct: Band
    weeks: int
    severity: float
    based_on_one_event: bool


class SurgeResult(_ScenarioBase):
    type: Literal["event_surge"]
    units: list[SurgeUnit]
    origins: list[SurgeOrigin]
    economic: SurgeEconomy


class FlowPair(BaseModel):
    baseline: Band
    scenario: Band


class RoadFlows(BaseModel):
    a_to_b: FlowPair
    b_to_a: FlowPair
    unit: str


class RoadUnit(BaseModel):
    unit_id: str
    unit_name: str
    suppressed: bool
    change: Band


class RoadResult(_ScenarioBase):
    type: Literal["road_change"]
    flows: RoadFlows
    units: list[RoadUnit]


class LoadUnit(BaseModel):
    unit_id: str
    unit_name: str
    current_peak_load_pct: float
    projected_peak_load_pct: float
    band: Band


class NetworkResult(_ScenarioBase):
    type: Literal["network_capacity"]
    threshold_pct: float
    units_over_threshold: list[LoadUnit]


class ShockWeek(BaseModel):
    week: int
    shock_active: bool
    total: Band
    categories: dict[str, Band]
    mix: dict[str, Band]


class ShockCounty(BaseModel):
    county_code: int
    county_name: str
    suppressed: bool
    baseline_index: float | None = Field(description="published index the 100 stands for")
    baseline_mix: dict[str, float] = Field(default_factory=dict)
    weeks: list[ShockWeek]


class EconomicShockResult(_ScenarioBase):
    type: Literal["economic_shock"]
    notice: str
    lag_weeks: int
    shock: Literal["drought", "flood", "price_supply", "event"]
    index_base: str
    counties: list[ShockCounty]
    elasticity: dict[str, Any]
    beyond_history: bool


TwinScenarioResult = Annotated[
    FacilityResult
    | DisplacementResult
    | SurgeResult
    | RoadResult
    | NetworkResult
    | EconomicShockResult,
    Field(discriminator="type"),
]


class BacktestUnit(BaseModel):
    unit_id: str
    unit_name: str
    county_code: int
    county_name: str
    urban: bool
    affected: bool
    observed_change: float
    simulated_change: Band
    inside_band: bool


class BacktestHub(BaseModel):
    county_name: str
    hub_unit: str
    hub_observed_change: float
    hub_simulated_p50: float
    other_units_observed_mean: float
    other_units_simulated_p50_mean: float


class TwinBacktest(BaseModel):
    label: str
    drought_window_source: str
    calibration_cutoff: str
    calibration_release_ids: list[str]
    observed_release_ids: list[str]
    baseline_weeks: list[str]
    scored_window: dict[str, Any]
    scenario: dict[str, Any]
    method: str
    targets: dict[str, float]
    spearman_rho: float
    coverage: float
    n_units: int
    met: bool
    shortfall: list[str]
    hypothesis: str | None
    diagnostic: list[BacktestHub]
    units: list[BacktestUnit]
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
    baseline_share: float | None = Field(description="null if suppressed")
    drought_share: float | None = Field(description="null if suppressed")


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
    value: int  # scaled estimate
    display_value: str
    ci95_halfwidth: float
    synthetic_value: int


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


class EconomicBase(BaseModel):
    """Every economic response carries the notice and the publication lag (ADR 0012)."""

    notice: str
    lag_weeks: int
    county_code: int = Field(description="0 = Kenya")
    county_name: str


class MpesaPeriod(BaseModel):
    start: str
    release_id: str


class MpesaSeries(BaseModel):
    """One index series; every list runs over `periods`."""

    county_code: int = Field(description="0 = Kenya, the sum of the 47 noisy county sums")
    county_name: str
    index_value: list[float]
    ci95_halfwidth: float = Field(description="index points, the same every week")
    yoy_pct: list[float | None] = Field(description="change on the week a year earlier")
    yoy_ci95: list[float | None] = Field(description="approx. 95% margin, percentage points")


class Mpesa(BaseModel):
    notice: str
    lag_weeks: int
    index_base: str
    note: str
    periods: list[MpesaPeriod]
    national: MpesaSeries
    counties: list[MpesaSeries]
    meta: Meta


class MpesaCategory(BaseModel):
    category: str
    index_value: list[float]
    ci95_halfwidth: float
    share_pct: list[float]
    yoy_pct: list[float | None]
    low_precision: bool = Field(description="95% margin above 10% of the latest value (02 §4)")


class MpesaCategories(EconomicBase):
    index_base: str
    periods: list[MpesaPeriod]
    categories: list[MpesaCategory]
    meta: Meta


class MpesaBand(BaseModel):
    band: str
    share_pct: list[float]
    ci95_halfwidth: list[float]


class MpesaBands(EconomicBase):
    periods: list[MpesaPeriod]
    bands: list[MpesaBand]
    meta: Meta


class MpesaEvent(BaseModel):
    type: Literal["drought", "flood", "surge", "price_shock"]
    counties: list[str]
    county_codes: list[int]
    start_week: str
    end_week: str = Field(description="Monday of the last week of the event")


class MpesaEvents(BaseModel):
    notice: str
    source: str
    events: list[MpesaEvent]
    meta: Meta


class MpesaForecastPoint(BaseModel):
    week: str
    step: int
    kind: Literal["nowcast", "forecast"]
    yhat: float
    lo80: float
    hi80: float
    model: str


class MpesaForecast(EconomicBase):
    honesty_note: str
    settings: dict[str, Any]
    scorecard: dict[str, Any]
    across_counties: dict[str, Any]
    target: dict[str, Any]
    points: list[MpesaForecastPoint]
    meta: Meta


class TwinEconomic(BaseModel):
    label: str
    notice: str
    lag_weeks: int
    method: dict[str, str]
    events: dict[str, dict[str, Any]]
    backtest: dict[str, Any]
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
    total: int  # estimated phone lines (scaled estimate)
    total_ci95_halfwidth: float  # sqrt(sum of unit ci95^2) x N; Laplace noise is independent
    synthetic_total: int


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
