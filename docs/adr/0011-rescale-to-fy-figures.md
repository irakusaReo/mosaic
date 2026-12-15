# ADR 0011: Rescale the synthetic world to Safaricom Kenya and KNBS 2026 figures

- **Status:** Accepted (15 Dec 2026, approved by Andre as written: N = 20, HY27 targets).
- **Roles:** data engineer, privacy engineer, statistician.
- **Replaces:** the `share × access / scale` model in 02 §1, 03 §2.2 and `config.synth` (`scale: 250`).

## 1. Why
The demo's synthetic world is sized from the 2019 census [F-05], the CA SIM share [F-03] and two access rates. It produces about 92k synthetic SIMs at 1 SIM = 250 subscriptions, so its national totals (about 22.9M lines) match no published Safaricom figure. Andre wants the world to add up to the verified Kenya figures, with counties following the 2026 population, so that every scaled number on screen is defensible. A finer scale also makes small units less noisy relative to their size.

## 2. Verified inputs (Step 1 result)
| Target | Value | Fact |
|---|---|---|
| One-month active customers, Safaricom **Kenya**, six months to 30 Sep 2026 | **40.61M** | [F-19] |
| One-month active M-PESA customers, Safaricom **Kenya**, same period | **42.31M** | [F-19] |
| (FY26, year to 31 Mar 2026, for reference) | 39.92M and 40.99M | [F-18] |
| Kenya population, mid-2026 | **54,227,015** | [F-20] |
| County 2026 projections | not published; KNBS has 2025 and 2030 columns | [F-21] |
| Safaricom SIM share | 69.8% (Jun 2026), no newer quarter | [F-03] |

**HY27 instead of FY26.** The HY27 booklet labels 40.61M and 42.31M as Safaricom Kenya, both in the Kenya highlights and in the "b. Safaricom Kenya" KPI table. The 44.47M in secondary coverage is the Group figure in the same booklet. Per Andre's rule, HY27 replaces FY26. It also sits closer to the end of the synthetic history (23 Nov 2026).

**Total vs connectivity row.** Both booklets show a total one-month active figure (40.61M) and a lower "connectivity" row (40.20M). The brief named the total (39.92M in FY26), so the target is the total, 40.61M.

## 3. Decisions

### 3.1 County population 2026 (KNBS, published)
> **Amended 15 Dec 2026 (Andre chose "verify first"):** KNBS Vol. XVI, Appendix 5 C publishes single-year county projections for 2026, so the seed now uses those figures as published [F-21] and the interpolation below is retired. Each published county figure is within 2 people of the interpolated one; the 47 sum to 54,226,998, 17 below the national 54,227,015 [F-20] (KNBS rounding), and the line model's k is solved against that county sum. The text below is kept as the original proposal.

`pop_2026(c) = pop_2025(c) + (pop_2030(c) − pop_2025(c)) / 5`, from the KNBS county table [F-21], then largest-remainder rounding so the 47 counties sum exactly to 54,227,015 [F-20].
- Why not "2019 shares scaled to the national total": KNBS's own national 2026 figure is exactly this straight line between its 2025 and 2030 totals, so interpolating the county columns reproduces KNBS's method. The 2019-share fallback would ignore KNBS's county growth differences (Samburu, Narok and Turkana grow fastest).
- The county rows in the KNBS table sum to 14 people below the national total in 2025 and 17 below in 2030 (rounding in the source). The largest-remainder step absorbs that.
- Label everywhere: "ASSUMPTION: KNBS 2025 and 2030 county projections, linearly interpolated to mid-2026 and rounded to the KNBS national total".
- New seed file `data/seed/kenya_counties_2026.csv` (`county_code, county_name, pop_2025, pop_2030, pop_2026`), sources in `data/seed/SOURCES.md`, test asserts the sum. The 2019 census file and its test stay, because F-05 is still the census fact.
- ADM2 prior: the same within-county weights as today (03 §1.6), applied to `pop_2026`. `units.parquet` gains `prior_pop_2026`; the 2019 `prior_pop` stays for the census check.

### 3.2 Phone lines (calibration target 1)
Expected real lines per ADM2: `lines(a) = prior_pop_2026(a) × access(urban|rural) × k`.
- `access_urban : access_rural = 0.90 : 0.65` is kept as today (ASSUMPTION): it preserves the urban/rural phone-access difference.
- `k` is solved so that Σ lines = 40.61M [F-19]. This gives about 0.97 lines per urban person and 0.70 per rural person (0.75 nationally). `k` is computed in code from config and seed data, never typed in.
- Synthetic lines per ADM2 `~ Poisson(lines(a) / N)`. At N = 20 the national Poisson spread is about ±0.07%, well inside the ±1% test.
- `safaricom_sim_share` [F-03] no longer drives the count (the operator total already includes it). It stays in VERIFIED_FACTS and the About page as context, and is removed from `config.synth`.

### 3.3 M-PESA customers (calibration target 2)
M-PESA customers outnumber one-month active lines (42.31M vs 40.61M, ratio r = 1.0419) [F-19], so they cannot be a subset of lines.
- **Model (ASSUMPTION):** each synthetic line carries `mpesa_customers ∈ {1, 2}`: 1 always, plus a second M-PESA customer with probability `r − 1 = 0.0419`. The second customer stands for multi-account use and M-PESA customers who are not counted as one-month active lines (for example cross-network users). r is computed from the two verified totals, uniform across counties (no verified county split exists).
- **Release consistency:** the privacy unit stays "one synthetic SIM (line)". A line's weekly transactions are the sum over its M-PESA customers, then clipped at 20 as today, so L1 sensitivity stays 20 and ε, caps and the MPX index method are unchanged (02 §2).
- This drops the 0.85 `mpesa_user_prob` assumption (03 §2.2): it cannot coexist with a total above lines unless a larger second-customer share is also invented.
- M-PESA customers are not a released statistic (MPX publishes a transaction index), so the "released total" column for this target reads "not released".

### 3.4 Scale N (synthetic line = N real lines)
Measured in this container (4 cores, 15 GB, Python 3.12), `make synth` with the current code:

| Synthetic SIMs | Equivalent N under the new totals | Synth time | Peak RSS |
|---|---|---|---|
| 91,750 (today) | 250 under old totals | 2.5 s | 440 MB |
| 819,759 | ≈ 50 | 22 s | 1,612 MB |
| 1,639,843 | ≈ 25 | 42 s | 2,932 MB |
| 2,087,183 | ≈ 20 | 52 s | 3,626 MB |

RAM, not time, is the limit: about 1.75 KB per SIM, because all 104 weeks of presence rows and M-PESA rows are held in memory before writing. Writing presence and M-PESA week by week (a Parquet row group per week; same rows, same order, same seed) keeps only the int16 presence matrix (208 bytes per SIM). Estimated peak about 0.5 KB per SIM.

`make releases` then becomes the slow step: OpenDP counts presence from one string label per SIM per week, at about 2.7 s per million labels per week (measured: 1M labels 2.7 s; 4M labels 10.8 s and 1.7 GB).

| N | Synthetic lines | Synth (est., after streaming) | Releases, presence part (est.) |
|---|---|---|---|
| 50 | 812k | ~25 s, ~0.4 GB | ~4 min |
| 25 | 1.62M | ~45 s, ~0.8 GB | ~8 min |
| **20 (proposed)** | **2.03M** | **~55 s, ~1.0 GB** | **~10 min** |
| 10 | 4.06M | ~2 min, ~2.0 GB (at the limit) | ~19 min, 1.7 GB per week |

**Proposal: N = 20**, the smallest round factor with a safe RAM margin for both synth and releases. Strictly, N ≈ 12 might still fit synth under 2 GB, but releases would take about 16 minutes and the margin on a laptop would be thin. Final N is confirmed by measurement after the streaming change; if N = 20 misses either limit, step to 25.

`make releases` also reads all presence rows at once today (`pq.read_table(...).to_pandas()`). It will read one week's row group at a time.

### 3.5 Display (post-processing, free under DP [F-12])
- Releases stay as they are: DP counts of synthetic lines. Manifests gain `scale_n` and `scale_note`.
- UI and API add a derived "estimated phone lines" = `value × N` and margin of error `ci95_halfwidth × N`, labelled "scaled estimate". The threshold display becomes "< 20 × N" (for example "<400").
- Unscaled synthetic counts never appear as real-world figures. Where analysts see them (downloads), the column is named for synthetic lines and the header says so.
- "People (model estimate)" = `value × N / (access(urban|rural) × k)`, used by calibration, the twin and Ask.

### 3.6 Merge rule and display threshold (re-checked)
- Both thresholds stay in **synthetic-line** units (`min_expected_sims_per_unit: 100`, `display_threshold: 20`). Reason: the privacy unit and the noise (Laplace scale 4, 95% half-width ≈ 12) are in synthetic lines, so these are noise-to-signal rules and do not depend on N.
- Under the new totals no ADM2 is below 100 expected synthetic lines at any N ≤ 250 (smallest: Wundanyi, about 2,060 at N = 20). So the one merge today (Wundanyi into Voi) disappears: **289 → 290 release units**. This changes `release_units.parquet`, its SHA and the display GeoJSON (see risk R2).

### 3.7 Things that follow from the new totals
- **Network load (ASSUMPTION):** `peak_load = present_lines × N / capacity`. Real lines rise from about 22.9M to 40.61M (×1.77), which would push median load from about 0.45 to about 0.8. Capacities are ASSUMPTION values chosen for a median of about 0.45 (config comment), so they are scaled to keep that median, checked by a test.
- **Twin:** agent counts come from people estimates, which now use 2026 populations (about 14% higher); the clamp [300, 1200] still applies. Twin back-test targets are unchanged.
- **Budget:** ε, caps, cadence and the ledger are unchanged; the ledger stays exactly at the caps.
- **Size:** release rows grow by one unit per presence and network release; values are larger integers. Expected well under 60 MB (today 32 MB).

## 4. Approaches considered
1. **Calibrate to the verified totals (chosen).** Lines and M-PESA customers per county from the 2026 population with a solved constant. Hits both targets exactly by construction and keeps the urban/rural difference.
2. **Keep share × access, only change population and N.** Fewer changes, but lands at about 26M lines (54.2M × 69.8% × access), 36% below 40.61M, because CA subscriptions and one-month active customers measure different things. Fails the ±1% test.
3. **Per-county M-PESA rates fitted to something county-specific.** No verified county split exists, so any variation would be invented. Rejected; the rate is uniform.

## 5. Tests (written first)
- National synthetic lines × N within ±1% of 40.61M; M-PESA customers × N within ±1% of 42.31M (truth, before noise).
- DP-released national presence sum × N within its margin (√(units) × Laplace sd × z, computed, not tuned) of the truth, for every week.
- `kenya_counties_2026.csv` sums to 54,227,015; each county lies between its 2025 and 2030 values.
- MPX sensitivity: a line with two customers still contributes at most 20.
- Synth determinism (same seed, same SHA-256), streamed files identical in content to the in-memory build at a small N.
- Merge rule, display threshold, network median load, leak scan, budget, size, audit chain: existing gates.

## 6. Risks
- **R1 Audit key.** `make rebuild-all` signs the ledger and audit log with the private key behind `data/releases/audit_pubkey.pem`. It is in `.keys/` on Andre's laptop, not in this container. The final rebuild, `make verify` and `make e2e` will run on Andre's laptop through a Remote Control session, which also gives the laptop timing the spec asks for. Development and tests here use a throwaway key that is never committed.
- **R2 Geo overlap.** The "Add county and sub-county picker to map" thread is changing the map, the geo endpoints and possibly the geo build. This change rewrites `units.parquet`, `release_units.*` and the display GeoJSON. Whichever lands second must re-run `make geo` and `make rebuild-all`.
- **R3 Model outputs move.** Forecast scorecard, alert recall and TWIN-BT will change because every noise draw is new and signal-to-noise improves. They are reported as they come out, not tuned.
- **R4 Commit message.** The brief fixes "feat(synth): rescale to Safaricom FY26 and KNBS 2026 figures". With HY27 targets the accurate message is "…to Safaricom HY27 and KNBS 2026 figures".
