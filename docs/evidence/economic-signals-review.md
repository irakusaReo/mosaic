# Economic Signals (ADR 0012): privacy review, fact check and test evidence

24 Dec 2026. The `/privacy-review` and `/fact-check` commands are not in the repo (docs/OPEN_QUESTIONS.md), so both were done by hand by the author of the change; no second person has reviewed it. All results come from a **development build** in the cloud container, signed with a throwaway key. That data is not committed. The signed rebuild draws new noise, so figures will move slightly.

## Privacy review

| # | Check | Result | Evidence |
|---|---|---|---|
| 1 | Import boundaries | Pass | import-linter: 6 contracts kept, 0 broken |
| 2 | Contribution bound with several cells per line | Pass | Categories and bands are clipped jointly: a line's cells are scaled to sum to at most 20 or 40. A property test removes each line and checks the L1 change. The build rejects a period with two rows for one line. |
| 3 | Budget | Pass | 2.6 + 5.2 + 1.2 = 9 for M-PESA, 28 in total per line per year, down from 32. `budget check: OK (455 releases, every charge within its cap)` |
| 4 | Lag | Pass | No release for the last four weeks. A month's value bands wait until its last week is past the lag. The map says "Not published yet". |
| 5 | Leak scan | Pass | 1,429 files, 0 findings |
| 6 | Nothing below county level except labelled twin estimates | Pass | Site and event figures are people times a fitted rate, rescaled to the county release. The page says they are a model estimate, not measured at the site. |
| 7 | Minimum population | Pass | Site activity is hidden with its site. A host area appears only if both residents and median arrivals reach 5,000. |
| 8 | No free-form queries, no way to redraw noise | Pass | Red-team API check on the live schema. The check itself was out of date (it failed any route with a body, which Ask and the twin have had since V2 and V3); it now also inspects body fields. |
| 9 | Prohibited uses | Pass | Credit scoring, market trading and singling out a business are in the manifests, catalogue drawer and Trust page. The scenario API refuses such types. Ask refuses credit, trading and business questions. |
| 10 | Notice on every economic view | Pass | Economic page, map layer, forecasts, overview, catalogue drawer, Ask, Twin Studio and the back-test page. The UI text is tested to equal the API text. |

Accepted: the activity index lets a reader compare counties, which is market-sensitive in real life. That is the reason for the notice and the lag. The full red team (membership and differencing) must be rerun on the signed data; `docs/evidence/redteam.json` is still the earlier run.

## Fact check

- No new real-world statistic, law or date was added to the UI or the specs. The CBK and KNBS wording is the product owner's.
- The category mixes, value bands and event effects are invented, are marked ASSUMPTION in `config/mosaic.yaml`, and the page calls them assumptions.
- No `TODO(fact)` in user-facing text.

## Results that need care

- Forecast: the damped trend model beats the baseline in 63.8% of counties (target 60%), but the model picked per county does so in only 46.8% on held-aside weeks. County ranges are too wide; the national range is too narrow (31% coverage against 80%).
- Economic back-test: targets met on categories, but the total index was inside the range in only 30% of Mandera's weeks. All four counties share one synthetic event.
- Alerts: 4 of 4 events, no false alert in 66 weeks. The injected effects are strong.
- The presence twin back-test still misses both targets (rho 0.02 against 0.6; 55% against 70%).
- Event spending uplift rests on one event, and its range is wide.
- `test_event_surge_raises_the_unit_peak` now checks the mean over the five largest Nairobi units instead of one unit.

## Tests on the development build

| Suite | Result |
|---|---|
| pytest: audit, dp, releases, geo, top level | 186 passed |
| pytest: ai, api (Ollama tests not run) | 223 passed, 36 deselected |
| pytest: twin | 151 passed |
| pytest: synth | 38 passed |
| ruff, mypy, import-linter | clean |
| Vitest, eslint, tsc | 351 passed, clean |
| Playwright | all specs pass; see below |
| Size | 43 MB of 60 MB |

Playwright ran in parallel parts with the blocked basemap host stubbed. On the last full run three tests failed and passed on rerun. Two (demo path, "audit chain verifies") failed because a side script had written to the same runtime audit log as the server, which broke the chain; the log was reset. One (map resize) read the width before the sidebar had finished moving; the test now waits.

Not run here: `make rebuild-all`, `make verify` and `make e2e` as single commands on the machine that holds the audit key.
