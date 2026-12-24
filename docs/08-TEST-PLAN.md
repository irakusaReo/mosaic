# 08 — Test plan and quality gates

`make verify` must be green before any task is reported done. Paste its output.

## Gate 0: static
- [x] ruff (lint + format check), mypy (strict on `mosaic/dp`, `mosaic/audit`, `mosaic/ai/ask`)
- [x] import-linter contracts: `mosaic.ai|twin|api|calibration|geo|audit|releases` ↛ `mosaic.synth`; `mosaic.dp` imports nothing from the project except `mosaic.config`
- [x] `tests/test_boundaries.py`: the string `raw_synthetic` appears only in `mosaic/synth`, `mosaic/releases`, `mosaic/config.py`, tests and docs
- [x] ESLint + tsc (strict) + Vitest in `frontend/` (P10: also the `mosaic/no-raw-numbers` rule and a DOM scan that no number renders outside `<Figure>`; P11: the scan runs on every V1 route with synthetic API fixtures, plus component tests for Figure, BudgetGauge and the matrix "<20" cells)

## Gate 1: data correctness
- [x] geo: 47 counties matched; populations sum to 47,564,296; area in [560k, 600k] km²; every ADM2 assigned
- [x] synth: deterministic (two runs with the same seed give equal SHA-256s); expected SIM total printed; events present in truth
- [x] release units: no unit below `min_expected_sims_per_unit` (public expectation)
- [x] rescale (ADR 0011): KNBS 2026 county populations sum to 54,227,015 [F-20]; synthetic lines × N and M-PESA customers × N within ±1% of the HY27 targets [F-19] before noise; the released national presence sum lies within its 95% margin of the truth in ≥ 85% of weeks; DP manifests carry `scale_n`; the API serves value × N and margin × N (`tests/synth/test_population.py`, `tests/releases/test_releases.py`, `tests/api/test_api.py`). Dev rebuild 15 Dec 2026: 40,592,540 lines, 42,289,900 M-PESA customers, released national total within ±4,720 (scaled) of the truth in every week, inside the margin in 98% of weeks

## Gate 2: privacy
- [x] OpenDP chain `map(d_in=contributions) ≤ ε` for every dataset (unit test)
- [x] noise distribution: over 2,000 draws on a fixed histogram, the empirical std ≈ √2·scale within 5% (property test)
- [x] budget: the full rebuild spends exactly the caps listed in 02 §2 for 2025; a second run without `--rebuild` raises `BudgetExceeded`
- [x] leak scanner: no column named or resembling `sim`, `msisdn`, `imsi`, `lat`/`lon` finer than the unit centroid, or day-level timestamps in `data/releases` and `data/artifacts`
- [x] manifests: every release file's SHA-256 matches its manifest
- [x] audit: the chain verifies; tampering with any byte in a test copy causes verification to fail at that seq
- [x] red-team report generated (`docs/privacy-redteam.md`) with the membership-inference AUC

## Gate 3: AI
- [x] forecasts: ≥ 60% of units beat seasonal-naive on MASE, **or** the result is reported honestly in the scorecard (no tuning on test folds) (P12: 91.7%; model choice on folds 1–4, chosen model scored on held-out folds 5–6; ADR 0011 dev rebuild: 86.2%, held-out 74.8%)
- [ ] alerts: recall 4/4 on injected events; false alerts ≤ 3 per 10 weeks (P13: false alerts 0.71 per 10 weeks met; recall 3/4, flood below detection; reported honestly in alerts_eval.json; ADR 0011 dev rebuild, 15 Dec 2026: recall 4/4 and 0.57 false alerts per 10 weeks, so the gate is met; tick after the final rebuild on the release machine confirms it)
- [x] calibration: LOO R² reported with the honesty note (P12: 0.995 over 47 counties; ADR 0011: 0.9986 against the KNBS 2026 projection)
- [x] Ask: eval ≥ 27/30 in extractive mode (CI) and in Ollama mode (local, `-m ollama`); grounding validator unit tests (hallucinated number → rejected; wrong citation → rejected) (P14: extractive 30/30, Ollama llama3.2:3b 28/30)

## Gate 4: twin
- [x] all 47 county calibrations exist and load (P16: 47 files, largest 40 KiB; weights within 0.5% of the 04 §3 estimate; seeded replications deterministic; cohort coordinates rebuilt exactly from the seed)
- [x] each scenario type has unit tests for its validation, guardrails (prohibited → 422; small population suppressed) and determinism given a seed (P17: tests/twin/test_scenarios.py, tests/api/test_twin_routes.py)
- [x] back-test written; targets reported (ρ ≥ 0.6, coverage ≥ 70%) or the shortfall stated (P17: ρ 0.08, coverage 45%, shortfall stated in backtest.json; ADR 0011 dev rebuild: ρ 0.05, coverage 55%, still short, same stated cause)
- [x] performance: each scenario ≤ 3 s locally (pytest-benchmark); memory ≤ 150 MB (tracemalloc) (P17: Nairobi, slowest cold 2.0 s, peak 6 MB; docs/perf.md)

## Gate 5: API and UI
- [x] API contract tests (httpx TestClient) for every route in 06; OpenAPI snapshot test (V1 routes in P09; AI routes in P12–P15, `tests/api/test_ai_routes.py`; twin routes and typed scenario responses in P17–P18; P19: chunked body cap, download rate limit, twin complementary suppression)
- [x] Playwright golden path (07) passes in Chromium; axe accessibility scan has no serious violations (P19: `e2e/golden.spec.ts` runs all 6 steps in one test, and axe (WCAG 2.1 A/AA) finds no serious or critical violation on 13 routes in light and dark; P11: smoke test per V1 route with no console errors passes in Chrome; golden path and axe pending, P19; P15: Ask golden-path step 4 and the alert-to-map step pass in extractive mode; P18: golden-path step 5, Twin Studio with Turkana, 3 pins and normal vs drought, passes, plus the friendly 422 and the back-test link)
- [x] Lighthouse: mobile ≥ 80 on all routes except /map (accepted ~70, documented in perf.md); desktop ≥ 90 (Accessibility ≥ 95 everywhere). Mobile: `/` 87 (90 with the GPU), `/twin` 85 (89), `/map` 69–71, accepted by Andre on 10 Dec 2026. Desktop with the GPU: `/` 100, `/map` 98, `/twin` 100. Accessibility 100 on all three in both modes. Runs and reasons are in docs/perf.md

- [x] Brand (docs/brand/BRAND.md): `src/brand.test.tsx` checks every brand SVG (valid, < 4 KB, viewBox only, `<title>`, no raster/font/external refs), the PNG sizes, the manifest and the favicon/theme-color/OG tags; the header still passes axe (26/26) and Lighthouse on `/` (Accessibility 100, mobile and desktop; docs/evidence/brand-lighthouse.txt)

- [x] DIRA PRO alignment and sidebar (docs/brand/DIRA-PRO-MAPPING.md): `src/styles/styling.test.ts` bans colour, size, spacing and radius literals outside `tokens.css`; Layout/Sidebar/ds unit tests; `e2e/sidebar.spec.ts` covers expanded, rail, tablet-overlay and mobile-drawer navigation, map resize on /map, /flows and /twin, and axe at 1440/1024/390 px in both themes (0 serious or critical); Lighthouse against main in docs/perf.md; screenshots in docs/ux/compare-dira.html

- [x] Place picker (07 /map, /flows, /twin): `tests/geo/test_bboxes.py` (boxes from full-detail geometry contain every unit and county; committed file current) and `test_geo_bboxes` API test; Vitest for filtering, county → unit dependency, URL parsing, overlay padding, county sums (`lib/places.test.ts`, `lib/aggregate.test.ts`, `lib/countyFlows.test.ts`, `components/place/PlacePicker.test.tsx`); `e2e/place-picker.spec.ts`: Turkana → map bounds contain its box; Nairobi sub-county zoomed and outlined; map click updates both boxes; Back/Forward; shared link; keyboard only; axe with the list open (0 serious or critical); Flows and Twin. Screenshots `docs/ux/after/place-*.png` (basemap stubbed in the sandbox)

## Gate 6: deployment
- [x] Render: `/api/v1/health` returns 200 and `llm_mode: extractive`; cold start measured (P20: 43.6 s after more than 15 minutes idle, 0.36 s warm; docs/perf.md)
- [x] Vercel: the golden path runs against production URLs (Playwright with `BASE_URL`) (P20: `BASE_URL=https://mosaic-xi-three.vercel.app npx playwright test e2e/golden.spec.ts`, 27 passed)
- [x] repo artefact size ≤ 60 MB; no secrets in git (`gitleaks` or `git grep` checks) (P20: 31 of 60 MB; `tests/audit/test_key_handling.py::test_no_private_key_in_tracked_files` plus a `git grep` for private-key headers: no hits)

## Gate 7: Economic Signals (ADR 0012)
- [ ] DP: privacy map ≤ ε for MPX, MPC and MPV; the joint clip bounds the worst-case line to 20 and 40 in L1 (property test); the 2025 ledger spends exactly 2.6, 5.2 and 1.2, 28.0 in total; a second run raises `BudgetExceeded`
- [ ] synth: categories sum to `txn` and bands to the month's `txn`; event effects present; deterministic; under 5 minutes and 2 GB
- [ ] leak scan covers the new datasets and artefacts; no output below county level except labelled twin estimates
- [ ] API contract: no 403 on M-PESA; notice and lag in every economic response; OpenAPI snapshot updated
- [ ] AI: economic scorecard and alert evaluation written, targets met or the miss stated; Ask ≥ 33/36
- [ ] twin: `economic_shock` validation, guardrails, determinism and ≤ 3 s; economic blocks hidden below the minimum population; `econ_backtest.json` written, targets met or the miss stated
- [ ] Playwright: economic page, economic-shock scenario, site placement with economic output; axe on the new views
- [ ] `make rebuild-all`, `make verify` and `make e2e` on the machine that holds the audit key; privacy review and fact check clean
