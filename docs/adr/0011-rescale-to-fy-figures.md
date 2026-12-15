# ADR-0011: Rescale the synthetic world to Safaricom Kenya and KNBS 2026 figures

**Status:** proposed (15 Dec 2026), awaiting Andre's approval before any code changes.
**Roles:** data engineer, privacy engineer, statistician.

## Context

The synthetic world was sized as `n_sims(adm2) ~ Poisson(prior_pop_2019 × 0.698 [F-03] × access(urban) / 250)`. That gives 91,750 synthetic SIMs, or 22.9M "real" subscriptions at 1:250. That is about 56% of Safaricom Kenya's one-month active base, and it uses the 2019 census population. The brief asks for:
- national totals that match verified Safaricom Kenya figures;
- the 2026 county population;
- a finer scale than 1:250, chosen by measurement;
- released counts displayed as scaled estimates.

Verified inputs (all 15 Dec 2026, primary sources; links in 01-FACT-CHECK §E):

| ID | Figure |
|---|---|
| F-19 | Safaricom **Kenya** HY27 (to 30 Sep 2026): one-month active customers **40.61M\*** (headline KPI); 40.20M in the "Connectivity KPIs" block; mobile data 35.43M; one-month active M-PESA customers **42.31M**. The Group M-PESA figure is 44.47M, which is not Kenya. |
| F-18, F-01 | FY26 (to 31 Mar 2026): 39.92M customers, 40.99M M-PESA, 34.13M mobile data. |
| F-20 | KNBS mid-2026 Kenya: **54,227,015**. |
| F-21 | KNBS county 2026 projections (Vol. XVI, App. 5), in `data/seed/kenya_counties_2026_knbs.csv`. They sum to 54,226,998 (KNBS rounding). |
| F-03 | CA SIM share 69.8% (Jun 2026) is still the latest quarter. |

## Decision (proposed)

### 1. Calibration targets
Use **HY27**, not FY26. The brief allows it when the source clearly says Kenya, and section b of the HY27 booklet is headed "Safaricom Kenya". HY27 (30 Sep 2026) is also closer to the end of the synthetic history (week of 23 Nov 2026).
- `L` (one-month active Safaricom lines) = **40.61M** [F-19]. This is the headline Kenya KPI, the like-for-like successor of the FY26 39.92M the brief named. *Alternative:* 40.20M, the "Connectivity KPIs" row. The booklet does not say what separates the two rows, so I do not claim either one is "mobile only". The difference is 1.0%.
- `M` (one-month active M-PESA customers) = **42.31M** [F-19].
- The history is calibrated to one level, with no growth from Dec 2024 to Nov 2026. ASSUMPTION: the demo models movement, not subscriber growth.

### 2. Population
- County totals `P_c`: KNBS 2026 [F-21], used verbatim. `geo.expected_population_total` becomes 54,226,998. A test asserts that the sum equals that value and is within 47 (one person of rounding per county) of 54,227,015 [F-20].
- The ADM2 prior keeps the public rule: `w = area^0.35`, with `w = 1` for Nairobi and Mombasa. Only the county input changes. The urban flag (density ≥ 1,000/km²) is recomputed from the 2026 prior. The prior is still a public model, never derived from synthetic truth.

### 3. Phone lines per ADM2 (replaces `pop × share × access / scale`)
```
λ_u = prior_pop_u × access(urban_u) × k / N
k   = L / Σ_u prior_pop_u × access(urban_u)      # derived in code, never hard-coded
n_u ~ Multinomial(round(L / N), λ / Σλ)           # national total exact by construction
```
- `access(urban) = 0.90`, `access(rural) = 0.65` are kept (ASSUMPTION). They preserve the urban/rural difference: an urban resident is 0.90/0.65 = 1.38× as likely to hold a line.
- `k` comes out at **1.083 active Safaricom lines per resident with phone access** (0.749 per resident). This is a derived calibration constant, not a fact. It is above 1 because people hold several SIMs. The UI must not present it as a statistic.
- `safaricom_sim_share` [F-03] leaves the formula, because the national total is now pinned directly. Keeping it as well would double-count. F-03 stays on the About page as context.
- I use a multinomial in place of Poisson so the national truth equals `round(L/N)` exactly; county totals still vary by sampling. Both are deterministic from the seed.

### 4. M-PESA customers (not a subset of lines)
M = 42.31M is larger than L = 40.61M, so customers cannot be a subset of lines. Proposal (ASSUMPTION):
- Each synthetic line carries `mpesa_accounts = 1 + Bernoulli(r − 1)`, with `r = M / L = 1.0419` and the same rate in every county. VERIFIED_FACTS has no county M-PESA data, so a uniform rate adds no invented geography. The second account stands for multi-account or cross-network use attached to that line's holder.
- `mpesa_user_prob` (0.85) is retired. Every synthetic line now has at least one M-PESA account. The only reason to keep lines without M-PESA would be a non-user share, and we have no verified figure to calibrate it.
- **Release definition is unchanged:** the MPX privacy unit is still one synthetic line. Weekly `txn` is the sum over the line's accounts (each account ~ the existing LogNormal), clipped to 20 per line. L1 sensitivity stays at 20 and ε stays at 0.25. Truth gains `mpesa_accounts`. A test checks Σ mpesa_accounts × N = M within ±1%.
- MPX publishes an index, not a customer count. So the target-vs-released table can show only truth for M; the released column for M reads "not released (index)".

### 5. Scale N: measured
I measured `make synth` (full `build_all`, the current dynamics code, a scratch output folder) on the laptop: Python 3.12, 11 GB RAM, about 3 GB free. Lines = 40.61M / N.

| N (real lines per synthetic line) | Synthetic lines | Wall time | Peak RSS (`/usr/bin/time`) | Raw size |
|---|---|---|---|---|
| 250 (current) | 162,204 | 12 s | 0.54 GB | n/a |
| **50** | 811,675 | 39 s | **1.60 GB** | 570 MB |
| 40 | 1,014,662 | 34 s | 1.95 GB | 711 MB |
| 25 | 1,623,667 | 62 s | 2.97 GB ❌ | 1.2 GB |

RAM is the binding limit, not time. N=40 measures 1.95 GB, which leaves no headroom once M-PESA rows grow by about 22% (1.04 accounts against 0.85 users per line). **Proposal: N = 50.** That is 5× finer than today, and it is the smallest N that keeps a margin under 2 GB. After the change I re-measure. If the peak goes above 2 GB, I step to N = 60 and report it; I do not optimise code to squeeze N lower without asking. `synth.scale` stays an int in config [ASSUMPTION, measured].

### 6. Display: scaled estimates (post-processing, F-12)
- Release files stay in DP synthetic-line counts. The manifest gains `scale_factor: N`, and `bias_note` says "1 synthetic line = N phone lines".
- The UI shows **"estimated phone lines" = value × N, ± ci95 × N**, labelled "scaled estimate (synthetic)". The weekly presence CI at ε = 0.25 is ±11.98 synthetic lines, which displays as **±599 lines** (it was ±2,995 at 1:250). Unscaled synthetic counts are never shown as real-world figures.
- People: `pop_est = value × N / (k × access(urban))`. This sums back to the KNBS 2026 county totals by construction (a construction check, not validation). It is labelled "people (model estimate)".

### 7. Merge rule and display threshold, rechecked
- `min_expected_sims_per_unit = 100` stays in **synthetic lines**: units whose expected count is below 8× the CI half-width get merged. With N = 50, the smallest ADM2 expects about 800 lines, so **no unit merges** and there are 290 release units (today: 289, with one merged). Expressing the rule in real lines at today's level (25,000 real = 500 synthetic) would also merge none, so the choice does not change the output. I keep the synthetic-line form because it is the one tied to the noise. The red-team small-cell check (02 §9.2) still applies.
- `display_threshold = 20` synthetic lines stays, which displays as "<1,000 estimated phone lines". It is tied to the noise scale (about 1.7 × ci95), not to the population.
- ε, caps and contribution bounds are unchanged, so the ledger still ends exactly at the caps.

### 8. Files and sizes
- Unit count: 289 → 290. Weekly releases keep the same row counts, so `data/releases` + `data/artifacts` + `data/geo` should stay near today's size, well under 60 MB. `make verify` checks this.
- `data/raw_synthetic` grows to about 0.6–0.7 GB. It is gitignored and never served.

## Consequences
- The pipeline is `make geo` (2026 prior, release units) → `make synth` → `make rebuild-all`. All DP noise, AI artefacts and twin calibrations are re-drawn and committed together.
- Every presence count is about 8.9× larger (5× from the scale, 1.77× from calibration), so relative DP noise falls by the same factor. Forecast errors, alert recall (P13: flood missed below noise) and the twin back-test (TWIN-BT: ρ 0.08, coverage 45%) will change. I report the new figures honestly and do not tune them.
- The twin uses `people_per_agent = 2000` on 2026 county populations. Nairobi stays at the 1,200-agent cap.
- Specs to update: 02 §1/§4/§6, 03 §1.5–1.6 and §2.2/§2.4, 04 §3, `config/mosaic.yaml` (every value tagged [F-xx] or ASSUMPTION), the UI glossary/About/Map copy, and the demo script.

## Questions for Andre (checkpoint)
1. Line target: **40.61M** (headline, recommended) or 40.20M ("Connectivity KPIs" row)?
2. M-PESA: is a uniform `1 + Bernoulli(0.0419)` accounts per line acceptable? It means retiring the 15% non-user share.
3. Scale N = 50, with N = 60 as the measured fallback?
