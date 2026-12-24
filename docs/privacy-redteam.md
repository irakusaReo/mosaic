# Privacy red-team report (02 §9)

**All data here is SYNTHETIC.** Nothing in this report touches real subscriber data. The privacy unit is one synthetic SIM.

- Reproduce the report with `uv run python scripts/redteam.py`. The script needs the raw synthetic world, so run `make synth` first.
- Raw numbers are in [`docs/evidence/redteam.json`](evidence/redteam.json).
- The leak scanner runs inside `make verify`.
- OpenDP noise cannot be seeded, so each run gives slightly different figures (in the second or third decimal place). The figures below come from the committed run.

## What we tested

We played a *motivated intruder*. This attacker is far stronger than anyone realistic: they know where **every SIM except one** was in a given week, and they want to learn whether that one target SIM was there. The script reads the raw synthetic world to give the attacker this "oracle" knowledge. It sits in `scripts/`, outside the package, and nothing in `mosaic/` imports it.

| # | Test | Question it answers |
|---|---|---|
| 1 | Differencing | If you compare a release with the target against one without, does the difference look like the Laplace noise we promise? |
| 2 | Membership inference | How well can the attacker tell "target in" from "target out"? Measured as AUC (0.5 = coin toss, 1.0 = certain). |
| 3 | Small cells | Does any published area have fewer expected SIMs than the merge rule allows? |
| 4 | Linkage (leak scanner) | Do any published files carry SIM IDs, fine coordinates or day-level dates? |
| 5 | Repeated query (API) | Can anyone make the API draw fresh noise? |

## 1. Differencing

**Set-up.** The test uses the presence release for Turkana in the drought peak week (week 35, 2025-08-04). There are 6 release units and 1,585 SIMs, each bounded to 1 contribution. Dataset D holds every SIM; D′ is D minus one target SIM in unit U-125. We ran the production OpenDP mechanism (`make_count_release`, ε = 0.25, noise scale 4) **10,000 times on each dataset**. Each time the attacker subtracts the count they already know (everyone but the target) from the released count.

![Differences between released and known counts, target in vs out, with the theoretical discrete Laplace curves](img/redteam-differencing.svg)

**Results**

| Measure | Observed | Theory |
|---|---|---|
| Noise spread (std), 120,000 pooled draws | 5.635 | 5.642 |
| Noise spread (std), target's unit only | 5.705 | 5.642 |
| Distance from the theoretical curve (total variation), pooled | 0.007 | 0 |
| Mean difference, target out / in | −0.10 / 0.92 | 0 / 1 |
| Largest log-ratio between "in" and "out" in any well-filled bar | 0.32 | at most 0.25 |
| Largest gap from theory in that ratio, in standard errors | 1.7 | — |

**What it means.** The released differences follow the discrete Laplace curve we promise. The only effect of adding the target is to shift the whole curve by one. The 0.32 log-ratio is sampling noise, not a leak: each bar holds only a few hundred trials, and the gap from theory is 1.7 standard errors.

## 2. Membership inference

The attacker scores each trial by "released count minus known count" and guesses "in" for high scores. That is the best possible test for this mechanism.

| Attack | AUC (95% CI) | Best advantage (TPR − FPR) | Most any ε-DP mechanism allows |
|---|---|---|---|
| **One weekly release**, target's unit, 10,000 per class | **0.562 (0.554 to 0.569)** | 0.123 | AUC 0.562, advantage 0.124 (ε = 0.25) |
| One weekly release, pooled noise, 60,000 per class | 0.565 (0.561 to 0.567) | 0.126 | same |
| **A whole year of weekly releases combined** (52 weeks) | **0.832 (0.815 to 0.848)** | 0.516 | AUC 1.0 (ε = 13) |

Notes on the table:
- The exact AUC of the optimal attack on this mechanism is 0.5622. That equals the bound: discrete Laplace is the tightest mechanism for its ε.
- The bounds come from the standard ε-DP limit on any test: TPR ≤ e^ε · FPR, and the same with roles swapped. The advantage bound is (e^ε − 1)/(e^ε + 1), which is tighter than the e^ε − 1 named in 02 §9 (0.284).
- The 1-year line simulates an attacker who knows everyone else in all 52 weeks and adds up 52 independent noisy differences.

**What it means.**
- **For a single weekly release**, even this all-knowing attacker barely beats a coin toss. An AUC of 0.56 sits right on the theoretical ceiling for ε = 0.25, and the pooled interval contains it.
- **Over a year**, the guarantees add up. With all 52 weekly releases, the same attacker reaches an AUC of about 0.83. That is expected: the annual cap of 13.0 (02 §2) is a weak worst-case promise for a SIM that is present every week. It is the main limit of this design, described below.

## 3. Small cells

| Check | Result |
|---|---|
| Merge rule (`min_expected_sims_per_unit`) | 100 |
| Release units in published presence releases | 289 (all known units) |
| Smallest expected SIM count | 105.5 |
| Units below the rule | **none** |
| Presence cells published (104 weeks × 289 units) | 30,056 |
| Cells shown as "<20" | 0 |

Areas are merged on **public** census-based expectations before any noise is added, so the merge decision itself leaks nothing.

## 4. Linkage: leak scanner

The leak scanner is `python -m mosaic.releases.leakscan`, which `make verify` runs. It reads every Parquet, CSV, JSON and JSONL file under `data/releases` and `data/artifacts`, and looks for four kinds of leak:

| Leak | Rule |
|---|---|
| SIM-level names | Column or key names such as `sim`, `sim_idx`, `msisdn`, `imsi` or `imei` |
| Fine coordinates | Coordinate columns whose values are not published unit centroids |
| Day-level dates | Date or timestamp columns, and dates inside strings. Allowed exceptions: week or month `period_start`/`period_end`, and the `created_at`/`ts` audit times |
| SIM IDs | Integer columns sharing ≥ 1,000 distinct values with the synthetic `sim_idx` set. That set is loaded only in the test fixture `mosaic.releases.testing` |

**Result:** 998 files scanned (332 Parquet, 332 CSV, 333 JSON, 1 JSONL), 1,528 integer columns checked, **0 findings**. A test file plants each kind of leak once, so we know the scanner can see it.

### Twin cohort coordinates: the one scanner exemption (P16, approved 10 Dec 2026)

05 §1.4 stores each county twin as a cohort table (`unit`, `x`, `y`, `weight`). The leak
scanner normally rejects any coordinate finer than a unit centroid, so it has **one** exemption:

- **Scope:** files matching `data/artifacts/twin/<county_code>.json` only, and in them only the
  top-level paths `cohorts.x` and `cohorts.y`. Any other `x`/`y`, `lat`/`lon`, `centroid`,
  `coordinates`, `point` or `position` field, in these files or in any other file, is still a
  finding. `tests/test_leakscan.py` plants coordinates outside `cohorts`, nested deeper, as
  lat/lon inside `cohorts`, in other files in the twin folder and in a non-twin artefact, and
  checks that every one is rejected.
- **Why it is safe:** the points are not derived from any SIM. Each county's cohorts are a
  multinomial draw of unit counts from the DP baseline shares, then uniform points inside the
  public release-unit polygon, all from the seed `seed + twin.seed_offset + county_code`. They
  carry nothing finer than the per-unit cohort counts. `tests/twin` rebuilds every point from
  the seed and the public geometry and checks it matches exactly, and checks that each point
  lies inside its own release unit (to the 4 dp rounding).
- **Never served:** `tests/api/test_no_cohort_coordinates.py` crawls every GET route, all 47
  `/twin/{county}` responses and one CSV download per dataset, and fails if any cohort (x, y)
  pair appears. Scenario responses (P17) are added to the same test; facility placement
  reports populations and distances only, with input points rounded to 3 dp (05 §4).

## 5. Repeated query: API surface (re-run after P09)

`uv run python scripts/redteam.py --api-only` reads the generated OpenAPI spec and calls the API in-process. It refreshes only the `api_surface` section of `redteam.json`.

| Check | Result (P09, 16 V1 routes) |
|---|---|
| No endpoint accepts `epsilon`, `seed`, `noise`, `scale`, `refresh`, `rerun` or a free-form query; only Ask (a question) and twin scenarios take a request body, and neither body has such a field | **pass**. Parameters are only `week`, `month`, `top`, `unit_id`, `dataset`, `from`, `to`, `page`, `limit`, `offset`, `format`, `county_code`, `type`, `n` and `release_id` |
| Every data endpoint reads a committed file; nothing in `mosaic/api` imports `mosaic.dp` or `mosaic.releases` | **pass**. This is also enforced by the import-linter contract `api-serves-files-only` |
| The same request returns identical values (no fresh noise per call) | **pass** |
| Every M-PESA response carries the ADR 0012 notice and lag, at county level and nothing finer | **pass** (24 Dec 2026; the 403 gate of the first review was removed by ADR 0012) |
| Twin scenarios read DP-derived artefacts only | pending: the twin endpoints arrive with V3 |

## Limits (read these before quoting the numbers)

1. **The yearly budget is the real protection, and it is generous.** Each weekly release is strongly protected (ε = 0.25). A year of them, for a SIM seen every week, is only protected at ε = 13, and the combined attack above reaches an AUC of about 0.83. This is a property of the configured caps (02 §2), not a bug. Tightening it means a smaller ε per week (more noise), fewer releases, or a lower annual cap. That decision belongs to the product owner.
2. **Only one composition is tested.** We tested presence alone. A SIM also appears in OD flows (ε 6 a year) and three M-PESA datasets (ε 2.6, 5.2 and 1.2 a year, ADR 0012). The ledger caps each dataset separately, so the combined worst case is their sum: ε 28 a year.
3. **The attacker is idealised.** Real attackers never know where every other SIM was. The numbers above are an upper bound on what anyone could learn, not a forecast.
4. **Only presence is attacked directly.** OD and M-PESA use the same OpenDP building blocks, and their privacy maps are unit-tested (Gate 2). The two datasets with several cells per line (M-PESA categories and value bands) rely on a joint clip: a line's cells are scaled down together so they sum to at most 20 or 40 transactions. A property test removes each line in turn and checks that the whole output moves by no more than that bound. We did not run separate trials on them.
5. **The noise cannot be seeded.** Re-runs give slightly different figures. Every run so far has landed within sampling error of the theoretical values.
6. **Network KPIs carry no noise.** They describe sites, not people (02 §1), and are recorded in the ledger at ε = 0.
7. **Synthetic only.** These results describe the mechanism on a synthetic world. They say nothing about real Safaricom data, which this demo never uses.
