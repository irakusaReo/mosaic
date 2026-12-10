# 05 — Population digital twin (V3) specification

**Principle:** the twin models *populations, not people*. Its inputs are DP releases (presence, OD), the public census and geo data, and AI calibration artefacts only. No agent corresponds to a real or synthetic SIM.

## 1. County twin calibration (`make twin`, pipeline-time, all 47 counties)
For each county `c`:
1. **Baseline distribution:** the mean of `value` over the last 12 presence releases per release unit in `c` → shares `s_u`.
2. **Drought distribution:** the mean over presence releases inside the injected drought window if `c` was affected. Otherwise, derive it from the alerts/forecast residuals: for pastoral counties, apply the observed pattern from the affected counties scaled by the **pastoral share**, defined as the share of the county's prior population living in rural release units (public, from `data/geo`). This is a **transfer assumption**: document it and flag it in the county's calibration JSON. For non-pastoral counties, drought = baseline.
3. **Population:** `P_c` = the calibrated county population estimate (04 §3).
4. **Agents:** `N_c = clamp(round(P_c / 2000), agents_per_county_min, agents_per_county_max)`. Each agent represents a cohort of weight `P_c / N_c`. Agent home unit ~ Multinomial(s_u). Agent coordinates are uniform within the unit polygon (seeded). Store **only** the cohort table: `unit_id, x, y, weight`.
5. **Mobility kernel:** an intra-county unit-to-unit transition matrix from a gravity model on unit centroids (decay from config), rescaled so the outflow share matches the county's DP OD outflow rate (sum of outflows / P_c); inter-county destinations ∝ that county's row in the latest OD release.
6. Write `data/artifacts/twin/{county_code}.json` (≤ 120 KB each): cohorts, units, kernels, release_ids, calibration timestamp, back-test reference, and the drought-distribution method (`observed`, `transfer_assumption` with its pastoral share, or `baseline`).

**Implementation notes (P16):**
- **Drought window (P16 follow-up):** primary source is the drought detection in `data/artifacts/ai/alerts.json`: the alert(s) P13's evaluation linked to the drought event, whose weeks and counties set the window. The configured window is a cross-check only (the two must overlap; the difference in weeks and the configured counties the alert missed are recorded); with no matching alert the build falls back to config. Each calibration records `drought_window_source` (`alerts` or `config_fallback`) and `pastoral_classification` ("public ASAL classification (assumption), list from config"). With the current alerts the window is 1 week (2025-07-28) in Wajir, so Wajir is `observed` and the other 9 pastoral counties are `transfer_assumption`. Drought VALUES come only from DP presence releases; a test traces every file the calibration opens and checks none is under `data/raw_synthetic`.
- Transfer pattern: in each drought county, the drought/baseline ratio of the hub (highest baseline unit) and of the other units; averaged over the 4 counties. A pastoral county's drought shares are baseline × (1 + pastoral_share × (ratio − 1)), renormalised.
- Outflow share is computed in SIM units, consistently: weekly OD outflow of the latest month (sum / weeks in month) divided by the county's mean presence over the last 12 weeks, rather than divided by P_c (people), which is on another scale.
- Kernel row for home unit h: stay 1 − m, within-county moves m × 0.70 by gravity, away `out_share`, where m = out_share / (1 − `twin.within_county_move_share`). Agents draw from their home row each week (as in 03 §2.3); displaced agents (P17) draw from their current unit.
- Cohort coordinates are uniform in lon/lat within the unit polygon by rejection sampling (seed `seed + twin.seed_offset + county_code`). At runtime a moving cohort takes the position of a random calibrated cohort of its destination unit, so the model needs no polygons or shapely.
- The leak scanner exempts only `x`/`y` in `data/artifacts/twin/{code}.json`; `tests/twin` rebuilds them from the seed and checks they match exactly.

## 2. Model (`mosaic.twin.model`, Mesa 3.x; read the docs before coding)
- `CohortAgent(mesa.Agent)`: attributes `unit_id, x, y, weight, displaced:boolean`; `step()` samples its next unit from the kernel row under the current scenario modifiers (vectorised helpers are allowed; keep Mesa agents as the unit of state).
- `CountyTwin(mesa.Model)`: builds agents from the calibration JSON; `step()` = `self.agents.shuffle_do("step")`; a `DataCollector` gathers per-unit weighted population each step.
- Replications: `replications` runs with seeds `base_seed + r`. Report the median and 5th/95th percentiles.
- Horizon: `horizon_weeks` steps (1 step = 1 week).

## 3. Scenario library (`mosaic.twin.scenarios`)
| Type | Inputs | Mechanics | Output |
|---|---|---|---|
| `facility_placement` | county, ≤3 points (lat/lon inside county), radius_km (1–50), condition normal or drought | uses the cohort positions for the condition (drought = cohorts re-sampled with drought shares); haversine distance | population within radius per site (median, p5, p95), marginal gain if sites are combined, best site |
| `displacement` | county, affected units, severity 0.05–0.5, type drought or flood | at t0, `severity` of cohort weight in affected units becomes `displaced`; displaced cohorts move via the kernel with affected destinations blocked; run horizon | outflows by destination unit or county per week, with bands |
| `event_surge` | county, unit, inflow (people, ≤ 20% of unit pop), weeks 1–2 | adds temporary cohorts from adjacent counties ∝ OD | peak population per unit, with bands |
| `road_change` | county, unit A, unit B, friction reduction 10–60% | multiplies the gravity kernel between A and B; re-normalises | change in flows A↔B and in unit populations after 8 weeks |
| `network_capacity` | county, growth % (0–50) | combines twin unit populations with the network release (peak_load) to project load | units where projected peak_load > 0.85, ranked |

## 4. Guardrails (enforced in code, tested)
- A request type in `prohibited_scenario_types`, or anything not in the library → `422` with the reason.
- A unit- or site-level output with a weighted population < `min_population_for_any_output` → suppressed ("below minimum population").
- Inputs are validated: points must lie inside the county, numeric ranges as above, and coordinates rounded to 3 dp in logs.
- Every run → audit event `scenario` with its parameters' hash, county, type and duration.
- Every response includes `label: "Scenario, not prediction"`, `release_ids`, `calibrated_at`, and `assumptions[]`.

## 5. Back-test (`mosaic.twin.backtest`)
For the drought counties, calibrate using only releases **before** `2025-07-21`. Run the `displacement` scenario (type drought, severity 0.12, affected = all rural units) over the drought window. Compare the simulated unit shares with the DP releases observed during the window: report the Spearman ρ of unit changes and the % of units whose observed value lies inside the p5–p95 band. Write `backtest.json`. **Target: ρ ≥ 0.6 and coverage ≥ 70%.** If missed, report it honestly; do not tune on the test window.

## 6. Performance
A single scenario takes ≤ `max_scenario_seconds_local` (3 s) on a laptop and ≤ 15 s on Render free, with memory under 150 MB. Cache calibration JSON in an LRU (≤ 10 counties). Measure and record the timings in `docs/perf.md`.

**Implementation notes (P17):**
- **Scenarios** run at request time with numpy and Mesa only (`mosaic/twin/scenarios.py`; no shapely). Points are checked inside the county by even-odd ray casting on `data/geo/adm1.geojson` (`mosaic/twin/geometry.py`) and echoed at 3 dp; facility placement reports populations and distances only, never cohort positions. Ranges, the 85% load threshold (the network release holds `peak_load_pct`, so 0.85 is stored as 85), the surge cohort count (20, ASSUMPTION) and the per-IP limit (20 per minute) are in `config.twin.scenario`.
- **Mechanics as built.** Displacement: at week 0 each cohort homed in an affected unit is displaced with probability `severity`; displaced cohorts use the kernel with affected columns zeroed (rows re-normalised), and those that leave the county pick a destination county ∝ the OD row and stay away. Event surge: temporary cohorts in the unit for `weeks`, origins = adjacent counties ∝ this county's OD row (ASSUMPTION: OD symmetric). Road change: gravity A↔B × 1 / (1 − r), the within-county share of each row kept; flows are people who spend at least one week in the other unit, baseline and scenario on the same seeds. Network capacity: latest network `peak_load_pct` × (1 + growth) × the twin's change in unit population over the horizon.
- **Guardrails.** Input types and ranges are checked by Pydantic models (`mosaic/twin/params.py`: strict types, no unknown keys, ranges from `config.twin.scenario`); county-specific rules (point inside the county, a unit of the county, inflow ≤ 20% of the unit) are checked by the runner. Prohibited or unknown types and invalid inputs → `ScenarioError` → `422` with the reason (`field: message`). In displacement, the sum of hidden destinations is shown only when it is itself ≥ 5,000 (privacy review, docs/evidence/P17-privacy-review.md). Site, unit and destination bands with p50 below 5,000 are suppressed and the response notes "below minimum population". The audit event `scenario` stores type, county, `params_sha256` of the cleaned parameters and `duration_ms`; the signed log keeps only the payload's SHA-256.
- **Back-test (§5).** Cutoff = the alert-detected drought start (2025-07-28), as the project owner directed on 10 Dec 2026, not the configured 2025-07-21: the calibration uses presence weeks and an OD month that end strictly before it (`build(before=…, only=…)`, no drought distribution). Scored on the configured window (10 weeks from 2025-07-21) and counties, the public truth the P13 evaluation uses; changes are relative to each unit's mean over the 12 weeks before the cutoff, so the score is scale-free. All 22 units of the four counties are classed rural, so "all rural units" also blocks each county's hub unit. **Result: ρ = 0.08, coverage 45%; both targets missed, reported as a shortfall in `backtest.json` without tuning.** **Hypothesis** (in `backtest.json`, with a per-county diagnostic): in every drought county the hub unit (highest pre-event share) gains 17–33% in the observed releases while the other units lose 9–11%, but the scenario displaces the hub too and sends everyone out of the county. The p5–p95 bands also hold seed noise only. Testing a variant that leaves the hub open needs a different event, not this window.
