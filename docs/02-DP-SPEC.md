# 02 — Differential privacy and release specification

All numbers come from `config/mosaic.yaml → dp`. **Privacy unit:** one synthetic SIM, including all its records in the release period.
**Model:** central DP, pure ε, basic composition per dataset per calendar year. Demo values are chosen to give visible utility. Real values would be set through the DPIA and the advisory board; say this in the UI.

## 1. Public key sets (decided before seeing the data)
- **Units for presence:** ADM2 units from `data/geo/units.parquet`, after the **public merge rule**: `expected_sims = expected_lines / scale_n`, where `expected_lines = prior_pop_2026 × access(urban|rural) × k` and `k` is solved so that the national sum equals `synth.targets.lines` (40,610,000 [F-19]); `access` is ASSUMPTION (only the urban:rural ratio matters) and `scale_n` is 20 (ADR 0011 §3.2, §3.4). The ADM2 population prior is a public model built from geometry plus the KNBS 2026 county projection [F-20, F-21] (see 03-DATA-SPEC §1), **never** from synthetic truth. A county's ADM2 units with `expected_sims < min_expected_sims_per_unit` are merged into one unit, `M-{county_code}` ("{County}: other areas"). If that merged unit is still below the threshold, merge it into the county's largest ADM2. The resulting unit list is frozen in `data/geo/release_units.parquet` and its SHA-256 is recorded in every manifest. The threshold stays in synthetic-line units (100 synthetic lines = 2,000 estimated real lines); under the 2026 line model Wundanyi no longer merges, giving 290 release units (ADR 0011 §3.6).
- **Units for OD and M-PESA:** the 47 counties (ADM1). OD categories are the 47×46 ordered pairs (no diagonal).

## 2. Datasets
| Dataset (code) | Truth aggregated from raw | Contribution bounding | L1 sensitivity | ε per release | Cadence | Cap / yr |
|---|---|---|---|---|---|---|
| `presence_weekly` (PRS) | each SIM's modal night unit for the week | 1 unit per SIM per week | 1 | 0.25 | weekly | 13.0 |
| `od_monthly` (ODM) | week-to-week county changes per SIM in the month | first 4 moves per SIM per month | 4 | 0.5 | monthly | 6.0 |
| `mpesa_index_weekly` (MPX) | SIM weekly txn count, clipped to 20, summed by home county | clip 20 | 20 | 0.05 | weekly (4-week lag) | 2.6 |
| `mpesa_category_weekly` (MPC) | SIM weekly txn counts in 5 categories, scaled so the SIM's 5 counts sum to ≤ 20, summed by home county × category | joint clip 20 over all categories | 20 | 0.10 | weekly (4-week lag) | 5.2 |
| `mpesa_bands_monthly` (MPV) | SIM monthly txn counts in 5 value bands, scaled so the SIM's 5 counts sum to ≤ 40, summed by home county × band | joint clip 40 over all bands | 40 | 0.10 | monthly (4-week lag) | 1.2 |
| `network_weekly` (NET) | site KPIs averaged by release unit (the same merged unit set as presence) | n/a (non-personal) | n/a | 0 (ledger entry, never counts towards a cap) | weekly | n/a |

**Lag (documented safeguard, shown on the page):** the last 4 history weeks are never released for any M-PESA dataset. There are **100** MPX and **100** MPC releases, ending 4 weeks before the latest presence week, and **23** MPV releases (Dec 2024 to Oct 2026): a month is released only when all its weeks are past the lag. A week belongs to the month of its Monday.

**Joint clip (MPC, MPV).** For a SIM with counts x₁…x₅ and total T, the released input is xᵢ × min(1, C / T). The five values sum to at most C, so adding or removing one SIM changes the whole county × category vector by at most C in L1. The sensitivity is C, not 5C, and each SIM keeps its own mix. Each SIM has one home county per release. Public keys: 47 × 5 = 235 cells, fixed in advance, empty cells included.

Annual totals per SIM (phone line), stated plainly in the UI: presence 13, OD 6, M-PESA 9 (index 2.6 + categories 5.2 + value bands 1.2) → **28 ε per year under basic composition**, down from 32 before ADR 0012. Say "demo setting; production values via DPIA". This is a large ε in absolute terms, and the UI does not call it small. The index's ε was cut fivefold to pay for the new datasets; ADR 0012 §2 has the expected margins and the options considered.

## 3. Mechanisms (OpenDP; verify the current API in the docs first)
Preferred, with an end-to-end OpenDP chain so the privacy map is checked by the library:
```python
import opendp.prelude as dp
dp.enable_features("contrib")
# input: one label per contribution (presence: one per SIM; OD: up to 4 per SIM)
space = dp.vector_domain(dp.atom_domain(T=str)), dp.symmetric_distance()
meas = space >> dp.t.then_count_by_categories(categories=PUBLIC_KEYS) >> dp.m.then_laplace(scale=SENS/EPS)
assert meas.map(d_in=CONTRIBUTIONS) <= EPS + 1e-12
noisy = meas(labels)   # note: count_by_categories appends an "unknown" bucket — drop it after asserting it is ~0
```
If the installed version names these constructors differently, adapt **after reading the docs**, keep the assertion on `meas.map(...)`, and record the API used in an ADR note.
M-PESA sums: compute clipped per-county sums, then apply `make_laplace` over `vector_domain(atom_domain(T=float, nan=False))` with `l1_distance(T=float)`, scale = clip/ε, and assert `map(d_in=clip) <= ε`: MPX 20/0.05 = 400, MPC 20/0.10 = 200 over 235 cells, MPV 40/0.10 = 400 over 235 cells.

> **Pre-verified (9 Dec 2026, OpenDP 0.16.0):** the snippet above returns `map = 0.25` (presence) and `0.5` (OD at d_in=4); the M-PESA vector Laplace returns `0.25` (at the earlier ε of 0.25; the new settings get their own privacy-map tests); `laplacian_scale_to_accuracy(4.0, alpha=0.05) = 11.98` (= 4·ln 20). `count_by_categories` output has **len(categories)+1** entries, with the last being the "unknown" bucket; drop it. Re-verify if your installed version differs.

Seeding: OpenDP uses a cryptographic RNG and is **not seedable**, so releases are not bit-reproducible. Reproducibility is therefore defined as: same truth, same keys, same ε, and the *manifest* records the noise scale. Tests check distributions, not exact values.

## 4. Post-processing (free under DP)
- `noisy_value` (may be negative; kept for analysts) → `value = max(0, round(noisy_value))`.
- `display_value = "<{display_threshold}"` (`"<20"`) if `value < display_threshold`, else `value`.
- **Scaled estimate (ADR 0011 §3.5):** the API and UI show counts as *estimated phone lines* = `value × scale_n` with margin `ci95_halfwidth × scale_n`, labelled "scaled estimate"; a suppressed value shows `"<{display_threshold × scale_n}"` (`"<400"`). Release files keep synthetic-line units, and every DP manifest records `scale_n` and a `scale_note`. Scaling is post-processing [F-12]: no ε is spent. Unscaled counts are never presented as real-world figures.
- `ci95_halfwidth = laplacian_scale_to_accuracy(scale, alpha=0.05)` (OpenDP accuracy module; continuous approximation is acceptable and labelled "approx.").
- The M-PESA index = noisy sum / mean of the first 8 noisy weeks × 100, published with a 4-week lag.
- **Category index** (MPC) = noisy cell / mean of that cell's first 8 noisy weeks × 100. **Category share** = max(0, cell) / Σ max(0, cells) in the county-week. MPX and MPC are separate draws, so the categories do not sum exactly to the index; the UI says so and never adds them up to replace it.
- **Band share** (MPV) = max(0, cell) / Σ max(0, cells) in the county-month, with an approx. margin.
- **National figures** = sums of county values; margin `1.96·sqrt(2n)·b` (normal approximation, labelled "approx."). Year-on-year and vs-baseline changes combine the margins of both periods.
- A category whose margin exceeds 10% of its value is marked "low precision".

## 5. Budget ledger (`data/releases/budget_ledger.json`)
```json
{"version":1,"datasets":{"presence_weekly":{"cap":13.0,"by_year":{"2025":{"spent":13.0,"releases":52}}}},"entries":[{"release_id":"…","dataset":"…","period_start":"…","epsilon":0.25,"year":2025}]}
```
- The year is that of `period_start`. Before each release: `spent + ε ≤ cap + 1e-9`, else raise `BudgetExceeded`. Use `fractions.Fraction` or integer milli-ε to avoid float drift.
- Network releases (no DP) are recorded with `epsilon: 0`; they never count towards a cap but still get a ledger entry and an audit event.
- The ledger is append-only. Re-running `make releases` from scratch rebuilds it; running it twice without `--rebuild` must fail on budget (this is a test).

## 6. Manifest (`{release_id}.manifest.json`)
Fields: `release_id, dataset, period_start, period_end, unit_set_sha256, privacy_unit, mechanism, epsilon, l1_sensitivity, contributions_bound, noise_scale, ci95_halfwidth, display_threshold, rows, file_sha256 (parquet), csv_sha256, code_version (git sha), config_sha256, created_at, coverage_note, bias_note, synthetic: true`; DP releases also carry `scale_n, scale_note` (ADR 0011).

## 7. Release files
`data/releases/{dataset}/{period_start}__{release_id}.parquet` (+ `.csv`), columns:
- presence: `unit_id, unit_name, county_code, value, noisy_value, display_value, ci95_halfwidth, merged:boolean`
- od: `origin_code, dest_code, value, noisy_value, display_value, ci95_halfwidth`
- mpesa index: `county_code, index_value, noisy_sum, ci95_halfwidth, lag_weeks`
- mpesa category: `county_code, category, index_value, share_pct, noisy_sum, ci95_halfwidth, lag_weeks`
- mpesa bands: `county_code, band, share_pct, noisy_sum, ci95_halfwidth, lag_weeks`
- network (release units): `unit_id, availability_pct, avg_throughput_mbps, peak_load_pct, sites`

Implementation notes (P06):
- `make releases` charges the existing ledger (publish-once); `make releases-rebuild` (`--rebuild`) wipes the dataset folders and the ledger first. Every release is charged in a preflight before any raw file is read, so a refused run writes nothing.
- Release IDs use a random 6-hex suffix. Manifests are `{dataset}/{release_id}.manifest.json`. `unit_set_sha256` is the SHA-256 of `release_units.parquet` (presence, network) or of the canonical JSON list of `[county_code, county_name]` pairs (OD, M-PESA).
- OD moves are assigned to the month of their arrival week's Monday.
- M-PESA: the `ci95_halfwidth` column is on the index scale (per county); the manifest value is on the noisy-sum scale. The manifest also carries `lag_weeks`, `index_base` and, for all M-PESA datasets, `demo_notice` (the ADR 0012 notice) and `prohibited_uses`. `restricted` is removed (ADR 0012).
- Network: `peak_load_pct` = mean site `peak_load` × 100 per release unit; the manifest has `epsilon: 0` and `mechanism: none`.

## 8. Audit log (`data/releases/audit.log.jsonl`)
Each line: `{seq, ts, event: release|access|scenario|ask|verify, subject, payload_sha256, prev_hash, hash, sig}`, where `hash = sha256(canonical_json(record without hash,sig) + prev_hash)` and `sig = Ed25519(hash)`.
Keys: a dev key is generated into `.keys/` (gitignored). The public key is committed as `data/releases/audit_pubkey.pem`. The private key is supplied in the env var `MOSAIC_AUDIT_SIGNING_KEY` (base64) on Render. Runtime events (access, scenario, ask) go to `data/runtime/audit_runtime.jsonl`, chained from the head of the committed log; on Render this file is ephemeral, which is acceptable for the demo and stated in the UI.

## 9. Attack simulation (motivated-intruder, documented in `docs/privacy-redteam.md`)
1. **Differencing:** an attacker with all-but-one knowledge compares adjacent releases. Show that the empirical distribution of differences matches Laplace(scale) and that a membership-inference classifier's advantage is ≤ e^ε − 1 bound territory (report the AUC).
2. **Small-cell:** confirm that no published unit has `expected_sims < threshold`.
3. **Linkage:** assert that no SIM IDs, coordinates finer than unit centroids, or timestamps finer than a week appear in releases or artefacts (leak scanner).
4. **Repeated query:** confirm the API has no parameter that triggers new noise draws.
5. **Joint clip:** for MPC and MPV, compare neighbouring datasets that differ by the worst-case SIM (all volume in one cell, and spread over five) and confirm the L1 change is ≤ the clip.
