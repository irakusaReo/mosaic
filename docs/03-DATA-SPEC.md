# 03 — Geo and synthetic-world specification

Everything here is **synthetic** except the inputs marked [F-xx]. All numbers come from `config/mosaic.yaml`.

## 1. Geo build (`mosaic.geo`, `make geo`)
1. Download `geo.adm1_url` and `geo.adm2_url` (pinned geoBoundaries commit, CC BY 4.0) into `data/geo/source/`. Record their SHA-256 in `data/geo/SOURCES.json`. If a URL fails, **stop and report**; do not substitute another source silently.
2. **Name reconciliation with `data/seed/kenya_counties_2019.csv`:** normalise names (casefold; strip; unify `–`/`-`/space; drop `'`; drop the suffix "county"). Apply an explicit alias map in `mosaic/geo/aliases.py`, for example `{"taita taveta":"taita-taveta","elgeyo marakwet":"elgeyo-marakwet","tharaka nithi":"tharaka-nithi","muranga":"murang'a","trans nzoia":"trans-nzoia","homabay":"homa bay","nairobi city":"nairobi"}`. Inspect the actual names first and add only aliases you actually observe. **Assert exactly 47 matched counties**; on failure print the unmatched names on both sides.
3. Assign each ADM2 to its ADM1 by representative point-in-polygon. Assert every ADM2 has exactly one county, and print the ADM2 count; do not assume it.
4. Compute areas in an equal-area CRS (EPSG:6933). Print the national total and assert it lies in **[560,000, 600,000] km²** (an engineering sanity bound on the boundary file, not a published fact).
5. Assert that the county populations sum to `expected_population_total` (47,564,296) [F-05].
5a. **County population 2026 (ADR 0011 §3.1):** `data/seed/kenya_counties_2026.csv` holds the published KNBS 2026 county projections (`pop_2026`, Vol. XVI Appendix 5) plus the 2025 and 2030 columns for reference [F-21]. Assert 47 counties, that the sum equals `geo.expected_population_2026_counties` (54,226,998), and that it is within rounding (one person per county) of the national 54,227,015 [F-20].
6. **ADM2 population prior (public model, ASSUMPTION):** within each county, `w = area_km2 ** 0.35`; for Nairobi and Mombasa use `w = 1`; `prior_pop = county_pop × w / Σw`. Then `density_prior = prior_pop / area` and `urban = density_prior ≥ urban_density_per_km2`. Document in the UI that this is a model, not census data. `prior_pop_2026 = prior_pop / county_pop × county_pop_2026` (same within-county shares). **Public line model (ADR 0011 §3.2):** `expected_lines = prior_pop_2026 × access(urban|rural) × k`, with `k` solved so that Σ `expected_lines` = `synth.targets.lines` (40,610,000 one-month active Kenya customers, HY27 [F-19]); `lines_per_person = expected_lines / prior_pop_2026`.
7. Build `release_units` with the merge rule from 02-DP-SPEC §1.
8. Outputs: `data/geo/adm1.geojson`, `adm2.geojson` (simplified, coordinates rounded to 5 dp), `units.parquet` (adm2 attributes), `release_units.parquet`, `release_units.geojson`, `county_adjacency.json` (touching polygons), `SOURCES.json`. Size: ≤ 8 MB total.

## 2. Synthetic world (`mosaic.synth`, `make synth`) — deterministic, seeded
All randomness: `rng = np.random.default_rng(cfg.seed + OFFSET[step])` with fixed offsets per step.
### 2.1 Sites
- Allocate `sites_total` across ADM2 ∝ `prior_pop**0.7 × area**0.3`, minimum 1 per ADM2 (largest-remainder rounding, total exact).
- Place each site uniformly at random inside its ADM2 polygon (rejection sampling in projected CRS). Capacity class is drawn from {small, medium, large} with probabilities by urban flag.
Allocation exponents and capacity-class probabilities: `config.synth.site_alloc_*`, `config.synth.site_capacity_probs` (ASSUMPTION).
### 2.2 SIMs
- `n_sims(adm2) ~ Poisson(expected_lines / scale_n)` with `scale_n = 20` (ADR 0011 §3.4: the smallest N that keeps `make synth` under 5 minutes and 2 GB, measured). That gives about 2.03M synthetic lines; × 20 ≈ 40.6M, within ±1% of the target [F-19] (test).
- Attributes: `sim_idx` (int32, internal only), `home_unit` (ADM2), `home_site` (uniform among the home ADM2's sites), `county_code`, `pastoral` (Bernoulli 0.5 if a rural ADM2 in a pastoral county), `mpesa_customers` (int8, 1 or 2), `mobility_propensity` (Gamma, mean 1).
- **M-PESA (ADR 0011 §3.3, ASSUMPTION):** M-PESA is *not* modelled as a subset of lines, because Safaricom reports more M-PESA customers (42.31M) than one-month active lines (40.61M) [F-19]. Every line carries one M-PESA customer, plus a second with probability `r − 1`, where `r = targets.mpesa_customers / targets.lines` (≈ 1.042). Σ `mpesa_customers × scale_n` is within ±1% of 42.31M (test). The privacy unit stays the line, with the MPX clip of 20 per line.
Attribute probabilities and the propensity Gamma shape: `config.synth.pastoral_prob_rural_pastoral_adm2`, `mobility_propensity_gamma_shape` (ASSUMPTION; mean fixed at 1).
### 2.3 Weekly location (104 weeks from `history_start_monday`)
For each week, compute each SIM's **modal night unit** (vectorised):
- **Baseline:** home, except with probability `inter_county_weekly_move_prob × mobility_propensity`, in which case the SIM is away at a destination drawn from a gravity model over ADM2 centroids (mass = prior_pop; decay exponent = `gravity_distance_decay`; 70% within county).
- **Pastoral seasonality (ASSUMPTION):** in dry seasons (weeks starting in Jan–Mar and Jul–Oct), `pastoral_seasonal_amplitude` of pastoral SIMs shift to the nearest other ADM2 in the same or an adjacent county.
- **Events** (from config):
  - *drought*: `displaced_share` of rural SIMs in the listed counties move over a 3-week ramp; 60% go to the county's highest-prior ADM2 and 40% to the top-prior ADM2 of adjacent counties. They return over 4 weeks after the event.
  - *flood*: `displaced_share` move to the nearest non-affected ADM2 within 50 km (or the nearest available).
  - *surge*: `inflow_share` of SIMs from counties adjacent to Nairobi are present in Nairobi's highest-prior ADM2 that week.
  - *outage*: in the listed county that week, 20% of SIMs are **unobserved** (dropped from presence), and site availability falls by `availability_drop`.
Implementation notes (P04; constants in `config.synth.dynamics`):
- Event draws are fixed per SIM, so the same SIMs stay displaced across weeks. Drought intensity in event week k is `min((k+1)/3, 1)`, then `1 − (j+1)/4` in return week j. "Rural SIMs" = SIMs whose home ADM2 is not urban. The adjacent-county destination is the top-prior ADM2 of one adjacent county, picked uniformly per SIM.
- Pastoral seasonal movers are a fixed `pastoral_seasonal_amplitude` share of pastoral SIMs; "nearest" is by centroid distance in EPSG:6933.
- Flood destination: the nearest ADM2 outside the flooded counties. This is within 50 km where one exists, otherwise the nearest available.
- Order of overrides within a week: baseline → pastoral → drought → flood → surge → outage (unobserved).
- Away SIMs are placed at a uniformly chosen site of their destination ADM2, for network load. Unobserved SIMs still count towards load.
- `weekly_moves_truth`: `week:int16, sim_idx:int32, from_county:int16, to_county:int16`, one row per week-to-week county change between observed weeks.
- `mpesa_weekly_truth`: `week:int16, sim_idx:int32, county_code:int16 (home), txn:int32` plus one count column per category (unclipped; `txn` is their sum; the release clips).
- `mpesa_bands_monthly_truth`: `month:int16, sim_idx:int32, county_code:int16 (home)` plus one count column per value band, one row group per month. The bands sum to the line's `txn` over the month's weeks (test).
- `network_sites_weekly`: `week, site_id, adm2_id, county_code, capacity_class, present_sims, availability_pct, peak_load, throughput_mbps`. Capacities and base throughputs are ASSUMPTION values in `config.synth.network`.
### 2.4 M-PESA weekly (synthetic)
`txn ~ round(LogNormal(mean_log, sigma_log))` per M-PESA customer on the line (a line with two customers sums two draws); December ×1.25. Each line's transactions are split by a multinomial over five categories (`p2p, merchant, bill, cash_in, cash_out`). The mix is urban or rural by home unit, with a seeded county variation. Events multiply each category's volume (drought, flood, surge and one new price shock), scaled per county by a seeded factor of 0.75 to 1.25; this replaces the single drought ×0.85. Monthly value-band counts are drawn from category-dependent band probabilities. All values: ADR 0012 §3 (ASSUMPTION). Truth is attributed to the SIM's home county.
### 2.5 Network weekly (synthetic, non-personal)
Per site: `availability ~ Beta(400, 2)` scaled to %, `peak_load = present_sims × scale_n / capacity` (capacities ×1.8 in ADR 0011 §3.7 so the median peak load stays about 0.45), `throughput = base[capacity] × (1 − 0.5 × min(peak_load, 1))`; outage events apply. The network release aggregates site KPIs to **release units** (02 §1), so the map, the network layers and the twin's `network_capacity` scenario share one unit set.

## 3. Outputs (`data/raw_synthetic/`, gitignored)
`sites.parquet`, `sims.parquet`, `weekly_presence_truth.parquet (week:int16, sim_idx:int32, unit_id:int16 or null if unobserved)`, `weekly_moves_truth.parquet`, `mpesa_weekly_truth.parquet`, `network_sites_weekly.parquet`, `SYNTH_MANIFEST.json` (seed, config sha, row counts, file sha256).

## 4. Acceptance
- Two runs with the same seed give identical file SHA-256s (test).
- Generation takes under 5 minutes on a laptop; peak RAM is under 2 GB. Presence and M-PESA truth are streamed with one Parquet row group per week, so readers load one week at a time.
- County line totals × scale_n / lines_per_person correlate with the KNBS 2026 county projection at r > 0.99 by construction. Report it, but label it "construction check, not validation".
