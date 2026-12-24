"""Load and validate config/mosaic.yaml (the single source of tunable numbers).

Every model forbids unknown keys, so a typo in the YAML fails loudly instead of
silently falling back to a default.
"""

from __future__ import annotations

import datetime as dt
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG_PATH = REPO_ROOT / "config" / "mosaic.yaml"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class GeoConfig(_Strict):
    adm1_url: str
    adm2_url: str
    counties_csv: str
    expected_county_count: int
    expected_population_total: int
    population_2026_csv: str
    expected_population_2026: int
    expected_population_2026_counties: int
    urban_density_per_km2: float
    display_tolerance_deg: float = Field(gt=0)
    display_decimals: int = Field(ge=1, le=6)
    display_max_bytes: int = Field(ge=1)


class SynthEvent(_Strict):
    type: Literal["drought", "flood", "surge", "outage", "price_shock"]
    counties: list[str]
    start_week: dt.date
    weeks: int
    displaced_share: float | None = None
    inflow_share: float | None = None
    availability_drop: float | None = None


class LogNormalParams(_Strict):
    mean_log: float
    sigma_log: float


class CapacityProbs(_Strict):
    small: float
    medium: float
    large: float

    @model_validator(mode="after")
    def _sums_to_one(self) -> CapacityProbs:
        if abs(self.small + self.medium + self.large - 1.0) > 1e-9:
            raise ValueError("site capacity probabilities must sum to 1")
        return self


class SiteCapacityProbs(_Strict):
    urban: CapacityProbs
    rural: CapacityProbs


class DynamicsConfig(_Strict):
    gravity_within_county_share: float
    dry_season_months: list[int]
    drought_ramp_weeks: int
    drought_return_weeks: int
    drought_hub_share: float
    flood_radius_km: float
    outage_unobserved_share: float


class MpesaSimConfig(_Strict):
    december_multiplier: float
    category_mix: dict[Literal["urban", "rural"], dict[str, float]]
    county_mix_concentration: float = Field(gt=0)
    event_multipliers: dict[str, dict[str, float]]
    event_response_range: tuple[float, float]
    band_probs: dict[str, list[float]]
    drought_band_shift: float = Field(ge=0, le=1)

    @model_validator(mode="after")
    def _shares_sum_to_one(self) -> MpesaSimConfig:
        rows = [list(m.values()) for m in self.category_mix.values()]
        for row in [*rows, *self.band_probs.values()]:
            if abs(sum(row) - 1.0) > 1e-9:
                raise ValueError(f"M-PESA shares must sum to 1, got {row}")
        return self


class BetaParams(_Strict):
    a: float
    b: float


class ByCapacity(_Strict):
    small: float
    medium: float
    large: float


class NetworkSimConfig(_Strict):
    availability_beta: BetaParams
    load_throughput_penalty: float
    capacity_subscribers: ByCapacity
    base_throughput_mbps: ByCapacity


class SynthTargets(_Strict):
    lines: int = Field(gt=0)
    mpesa_customers: int = Field(gt=0)


class SynthConfig(_Strict):
    scale_n: int = Field(ge=1)
    targets: SynthTargets
    phone_access_urban: float
    phone_access_rural: float
    sites_total: int
    history_start_monday: dt.date
    history_weeks: int
    inter_county_weekly_move_prob: float
    gravity_distance_decay: float
    pastoral_counties: list[str]
    pastoral_seasonal_amplitude: float
    site_alloc_pop_exponent: float
    site_alloc_area_exponent: float
    site_capacity_probs: SiteCapacityProbs
    pastoral_prob_rural_pastoral_adm2: float
    mobility_propensity_gamma_shape: float
    events: list[SynthEvent]
    mpesa_weekly_txn_lognormal: LogNormalParams
    dynamics: DynamicsConfig
    mpesa: MpesaSimConfig
    network: NetworkSimConfig


class DPDataset(_Strict):
    epsilon: float
    contributions: int
    annual_cap: float
    unit: Literal["adm2_merged", "adm1"]
    cadence: Literal["weekly", "monthly"]
    lag_weeks: int = 0


class RedTeamConfig(_Strict):
    leakscan_min_sim_overlap: int = Field(ge=1)
    differencing_trials: int = Field(ge=100)
    bootstrap_resamples: int = Field(ge=100)
    composed_weeks: int = Field(ge=1)


class DPConfig(_Strict):
    library: str
    privacy_unit: str
    composition: Literal["basic"]
    datasets: dict[str, DPDataset]
    min_expected_sims_per_unit: int
    display_threshold: int
    ci_alpha: float
    redteam: RedTeamConfig


class APIConfig(_Strict):
    page_size: int = Field(ge=1)
    preview_rows: int = Field(ge=1, le=200)
    od_top_default: int = Field(ge=1)
    od_top_max: int = Field(ge=1)
    audit_page_max: int = Field(ge=1)
    table_cache_size: int = Field(ge=1)
    max_body_bytes: int = Field(ge=1)
    geo_cache_seconds: int = Field(ge=0)
    gzip_min_bytes: int = Field(ge=0)
    access_rate_limit_per_minute: int = Field(ge=1)
    report_top_flows: int = Field(ge=1)
    rss_limit_mb: int = Field(ge=1)
    default_origins: list[str]
    research_trips_max: int = Field(ge=1)


class EconomicAlertsConfig(_Strict):
    target_false_per_10_weeks: float = Field(gt=0)
    match_return_weeks: dict[str, int]


class EconomicTwinConfig(_Strict):
    draws: int = Field(ge=100)
    seed_offset: int
    recovery_weeks: dict[str, int]
    severity: tuple[float, float]
    duration_weeks: tuple[int, int]
    max_extra_counties: int = Field(ge=0)
    target_coverage: float = Field(gt=0, le=1)


class EconomicConfig(_Strict):
    notice: str
    categories: list[str] = Field(min_length=2)
    bands: list[str] = Field(min_length=2)
    index_base_weeks: int = Field(ge=1)
    low_precision_share: float = Field(gt=0)
    year_weeks: int = Field(ge=1)
    prohibited_uses: list[str]
    alerts: EconomicAlertsConfig
    twin: EconomicTwinConfig


class NetworkConfig(_Strict):
    kpis: list[str]


class AskConfig(_Strict):
    provider_default: Literal["ollama", "extractive"]
    ollama_base_url: str
    ollama_chat_model: str
    top_k: int = Field(ge=1)
    number_tolerance_rel: float = Field(gt=0)
    reachability_timeout_s: float = Field(gt=0)
    chat_timeout_s: float = Field(gt=0)
    temperature: float = Field(ge=0)
    llm_seed: int
    rate_limit_per_minute: int = Field(ge=1)
    max_question_chars: int = Field(ge=1)
    context_docs: int = Field(ge=1)


class ETSGrid(_Strict):
    alpha: list[float] = Field(min_length=1)
    beta: list[float] = Field(min_length=1)
    phi: list[float] = Field(min_length=1)


class AlertsConfig(_Strict):
    trailing_weeks: int = Field(gt=2)
    min_fit_weeks: int = Field(ge=2)
    robust_scale: float = Field(gt=0)
    residual_tail: Literal["normal", "laplace"]
    network_mad_k: float = Field(gt=0)
    surge_revert_weeks: int = Field(ge=1)
    severity_z: dict[Literal["medium", "high"], float]
    ets_grid: ETSGrid
    match_return_weeks: dict[str, int]


class AIConfig(_Strict):
    forecast_horizon_weeks: int = Field(gt=0)
    backtest_folds: int = Field(gt=0)
    anomaly_robust_z: float
    anomaly_min_population: int
    seasonal_period_weeks: int = Field(gt=1)
    forecast_interval: float = Field(gt=0, lt=1)
    forecast_interval_sims: int = Field(gt=0)
    forecast_selection_folds: int = Field(gt=0)
    calibration_ridge_alpha: float = Field(gt=0)
    alerts: AlertsConfig
    ask: AskConfig

    @model_validator(mode="after")
    def _selection_leaves_held_out_folds(self) -> AIConfig:
        if self.forecast_selection_folds >= self.backtest_folds:
            raise ValueError("forecast_selection_folds must leave at least one held-out fold")
        return self


class TwinScenarioConfig(_Strict):
    max_sites: int
    radius_km: tuple[float, float]
    severity: tuple[float, float]
    surge_max_inflow_share: float
    surge_weeks: tuple[int, int]
    friction_reduction_pct: tuple[float, float]
    growth_pct: tuple[float, float]
    network_load_threshold_pct: float
    pin_decimals: int
    surge_cohorts: int
    rate_limit_per_minute: int


class TwinBacktestConfig(_Strict):
    severity: float
    target_spearman: float
    target_coverage: float


class TwinConfig(_Strict):
    agents_per_county_min: int
    agents_per_county_max: int
    replications: int
    horizon_weeks: int
    max_scenario_seconds_local: float
    max_scenario_seconds_render: float
    facility_radius_km_default: float
    min_population_for_any_output: int
    prohibited_scenario_types: list[str]
    people_per_agent: int
    baseline_weeks: int
    gravity_distance_decay: float
    within_county_move_share: float
    coord_decimals: int
    max_calibration_kib: int
    seed_offset: int
    scenario: TwinScenarioConfig
    backtest: TwinBacktestConfig


class MosaicConfig(_Strict):
    seed: int
    geo: GeoConfig
    synth: SynthConfig
    dp: DPConfig
    api: APIConfig
    economic: EconomicConfig
    network: NetworkConfig
    ai: AIConfig
    twin: TwinConfig


def load_config(path: Path) -> MosaicConfig:
    """Parse and validate a config file. Raises pydantic.ValidationError on any mismatch."""
    with path.open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    return MosaicConfig.model_validate(data)


@lru_cache(maxsize=1)
def get_config() -> MosaicConfig:
    """The repo's config/mosaic.yaml, loaded once."""
    return load_config(DEFAULT_CONFIG_PATH)
