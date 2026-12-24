# ADR 0012: Unlock Economic Signals and join them to the twin

**Status:** PROPOSED, 24 Dec 2026. Nothing is coded until Andre approves this and the matching edits in 00, 02, 03, 04, 05, 06, 07, 08 and 10. Every value marked ASSUMPTION is a synthetic-world choice, not a fact. Values move to `config/mosaic.yaml` in the first coding step.

## 1. Decision
Economic Signals is open in the demo and central to the pitch. The 403 gate and the preview toggle go. The data stays differentially private (DP), published once, charged to the ledger and lagged by 4 weeks. Every economic view carries this notice, word for word:

> Demo only, synthetic data. A real launch of M-PESA economic indicators would require consultation with CBK and KNBS, embargo and lag rules, and is market-sensitive.

## 2. Privacy budget
Measured on the committed releases, the index is far more precise than it needs to be: at ε 0.25 the 95% margin is 0.34% of the weekly sum in Lamu (the smallest county) and 0.06% in the median county. So the index gives up budget to pay for the new datasets.

| Dataset | ε per release | Releases a year | ε per line per year, today | Proposed |
|---|---|---|---|---|
| Presence, weekly | 0.25 | 52 | 13.0 | 13.0 |
| OD flows, monthly | 0.50 | 12 | 6.0 | 6.0 |
| (a) M-PESA index, weekly | 0.25 → **0.05** | 52 | 13.0 | **2.6** |
| (b) M-PESA index by category, weekly | **0.10** | 52 | – | **5.2** |
| (c) M-PESA value bands, monthly | **0.10** | 12 | – | **1.2** |
| **Total** | | | **32.0** | **28.0** |

M-PESA alone falls from 13.0 to 9.0. Caps equal the yearly spend, so a full year still lands exactly on its cap. All values are whole milli-ε.

**Expected 95% margins** (Laplace, computed from the committed sums; category shares are the ASSUMPTION mix in §3):

| | Lamu (smallest) | Marsabit | Median county |
|---|---|---|---|
| (a) index | ±1.7% | ±0.6% | ±0.3% |
| (b) category with a 25% share | ±3.4% | ±1.2% | ±0.6% |
| (b) category with a 7% share | ±12% | ±4.1% | ±2.2% |

A ±12% margin on Lamu's bill payments is the weakest cell. The UI marks any category whose margin exceeds 10% of its value as "low precision".

**Options considered.** (1) *The table above; recommended.* (2) Keep the total near 32: index 0.10, categories 0.10, bands 0.20, total 31.8. Finer margins that no feature needs. (3) One joint draw per week for categories, with the index as their sum: saves the separate index charge, but the index would then change method and carry the noise of five cells. (4) No value bands: total 26.8, but the page loses its only view of transaction size.

## 3. Synthetic world (ASSUMPTION throughout)
- **Categories:** person-to-person (`p2p`), merchant payments, Lipa na M-PESA (`merchant`), bill payments (`bill`), agent cash-in (`cash_in`), agent cash-out (`cash_out`).
- **Mix:** urban 30 / 30 / 12 / 13 / 15%, rural 35 / 15 / 7 / 18 / 25% in that order, with a seeded county variation (Dirichlet, concentration 200).
- **Event response**, multipliers on each category's volume:

| Event | p2p | merchant | bill | cash_in | cash_out |
|---|---|---|---|---|---|
| Drought (existing) | 0.85 | 0.55 | 0.75 | 0.65 | 1.15 |
| Flood (existing) | 0.90 | 0.60 | 0.70 | 0.60 | 1.10 |
| Nairobi surge (existing) | 1.05 | 1.25 | 1.00 | 1.10 | 1.20 |
| **Price shock (new)** | 1.00 | 0.75 | 0.90 | 0.85 | 1.10 |

  With the rural mix the drought row lowers the total to about 0.84, in line with today's single multiplier of 0.85, which it replaces. Drought follows the existing 3-week ramp and 4-week return. Each county's response is scaled by a seeded factor between 0.75 and 1.25, so counties differ and the back-test is a real test.
- **New injected event.** The history has no price or supply shock, so its elasticity could not be estimated "only from DP releases during injected events". Proposal: inject one, 6 weeks from 2026-02-02 in Kisumu, Kakamega, Kisii and Machakos. It changes M-PESA only, not presence, so the presence alert targets are unaffected.
- **Value bands (KES per transaction):** under 100; 100 to 499; 500 to 2,499; 2,500 to 9,999; 10,000 and over. Probabilities depend on the category; droughts shift 10% of each band down one band.

## 4. Known limits, stated in the UI
- **The clip hides part of a shock.** Each line-week is clipped to 20 transactions, and about 18% of line-weeks hit that. A 15% fall in true volume shows as about 10% in the index (0.90 in the four drought counties today). Elasticities describe the *published* index, not true volume.
- **Counts, not shillings.** The index measures transactions. No output is a KES amount. "Spending uplift" is reported as the change in merchant payments.
- **Home county.** Transactions belong to the line's home county, so the releases do not show spending moving with displaced people. The twin adds that as an assumption.
- **County level only.** No M-PESA dataset exists below county level, so any sub-county or catchment figure is a model estimate.
- **One flood, one surge.** Their elasticities come from a single county. Their bands use the between-county spread of the drought and are labelled "based on one event".

## 5. Back-test without marking our own homework
Elasticities must come from the injected events, and the drought is also the back-test. Using all four drought counties for both would test the model on its own training data. So the back-test leaves one county out: for each drought county, estimate from the other three, calibrate the baseline on releases before 2025-07-21, predict, and compare with that county's releases. It is still the same event in the same synthetic world, and the report says so.

Targets, fixed now and never tuned: band coverage ≥ 70% of county-category-weeks; mean absolute error lower than assuming no shock. A miss is reported as a miss.

## 6. Delivery
- Everything goes on one branch and one PR. **The PR must not merge until the signed data is on it.** The audit private key is only on Andre's laptop, so the final `make synth && make rebuild-all`, `make verify` and `make e2e` run there. In the container the same steps run with a throwaway key, and that data is not committed.
- Every noise draw changes, so presence, forecasts, alerts and the twin back-test move as well. They are reported as they come out.
- Size: `data/artifacts/ai` is 21 MB of its 25 MB budget. Ask documents for the economy are grouped by county and month to stay small, and that budget rises to 30 MB. The 60 MB total and the 300 MB API memory limit do not change.
