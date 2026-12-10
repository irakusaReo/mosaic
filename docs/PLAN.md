# Mosaic demo: implementation plan

> **For agentic workers:** this is the roadmap. Rows, titles and scope come from `docs/BUILD-PROMPTS.md` (the prompt for each row is the task brief). Before a row starts, write its detailed, test-first task plan in `docs/superpowers/plans/YYYY-MM-DD-pNN-<topic>.md` (superpowers:writing-plans), then execute it.

**Goal:** a working, deployed, end-to-end Mosaic demo on synthetic data for all 47 counties: DP releases (V1), an AI layer (V2) and a county digital twin (V3), as specified in `docs/`.

**Architecture:** one-directional pipeline `geo → synth → releases (via dp, ledger, audit) → calibration / ai / twin → committed artefacts`, served read-only by FastAPI (plus scenario runs and Ask) to a React app. See `docs/01-ARCHITECTURE.md`.

**Tech stack:** as fixed in `CLAUDE.md` §2. No changes without an ADR.

**Spec:** `CLAUDE.md`, `docs/00`–`11`, `docs/MOSAIC_BRIEF.md`, `docs/VERIFIED_FACTS.md`, `config/mosaic.yaml`, `docs/BUILD-PROMPTS.md`. Decisions: `docs/OPEN_QUESTIONS.md` (resolved 9 Dec 2026).

## Global constraints

- Synthetic data only; the "Synthetic demo data" banner is always visible (`CLAUDE.md` §1, 07).
- Real-world facts only from `docs/VERIFIED_FACTS.md`, cited `[F-xx]`; otherwise `TODO(fact)` and ask. No Render timing or OpenFreeMap pricing claims in UI copy.
- Every tunable number is read from `config/mosaic.yaml`; none hard-coded.
- Every external library: read current docs, pin the version, smoke-test the exact call first (10 §C1).
- `ai`, `twin`, `api`, `calibration`, `geo`, `audit`, `releases` never import `mosaic.synth`; only `releases` reads `data/raw_synthetic` (as files).
- Determinism: `numpy.random.default_rng(seed + stable_offset)` everywhere except OpenDP noise (not seedable; tests are distributional).
- Release ID `MOS-{CODE}-{YYYYMMDD}-{6hex}` with `YYYYMMDD` = `period_start`; files at `data/releases/{dataset}/{period_start}__{release_id}.parquet`.
- mypy strict on `mosaic/dp`, `mosaic/audit`, `mosaic/ai/ask`.
- `data/releases` + `data/artifacts` + `data/geo` < 60 MB.
- UI copy in UK English; no Swahili labels; never "anonymous", "impossible to re-identify", "100% private", "marketplace" (10 §B).
- Definition of done per row: tests first, `make verify` green with output pasted, docs updated, 08 boxes ticked.

## Milestones and branches

Commit after each row. One branch per milestone, with a PR into `main` when the milestone is green.

| Milestone | Rows | Scope | Branch |
|---|---|---|---|
| M1 | P01–P08 | Data and privacy | `claude/project-thread-dbepad` |
| M2 | P09–P11 | API and V1 UI | new branch from `main` after M1 merges |
| M3 | P12–P15 | AI layer | new branch from `main` after M2 merges |
| M4 | P16–P18 | Twin | new branch from `main` after M3 merges |
| M5 | P19–P21 | Ship | new branch from `main` after M4 merges |

## Progress table

Status values: `todo`, `in progress`, `blocked`, `done`. Evidence is a commit SHA plus the pasted command output (or a link to it).

| Row | Title | Spec sections | Verification gate (from 08, plus the BUILD-PROMPTS acceptance) | Status | Evidence |
|---|---|---|---|---|---|
| P00 | Orient, confirm understanding, and plan | all docs | PLAN.md and OPEN_QUESTIONS.md exist; questions answered | done | 56f0ce8. Evidence: this file and `docs/OPEN_QUESTIONS.md` (questions with Andre's answers under "Resolved") |
| P01 | scaffold | CLAUDE.md §2, §3, §6; 01; ADR-0006 | Gate 0 (Python): ruff, mypy strict scope, import-linter contracts, `test_boundaries.py`; `test_seed.py` (47 rows, codes 1..47, sum 47,564,296 [F-05]); `uv sync --extra pipeline`; `make test` green | done | `chore: scaffold, config and guard tests (CLAUDE§2-6)`; `uv sync --extra pipeline` exit 0; `make test`: ruff OK, mypy OK, import-linter 3 kept / 0 broken, pytest 16 passed; `make verify` OK. Full output: `docs/evidence/P01.txt` |
| P02 | geo | 03 §1; 02 §1 | Gate 1: 47 counties matched; populations sum to 47,564,296; area in [560k, 600k] km²; every ADM2 assigned; no release unit below `min_expected_sims_per_unit`; outputs ≤ 8 MB | done | `feat(geo): boundaries, census join, release units (03§1, 02§1)`; both URLs HTTP 200; 290 ADM2, 289 release units (1 ADM2 folded, 0 `M-` units), 591,565 km²; outputs 2.3 MB; two runs byte-identical; `make test` 49 passed. Full output: `docs/evidence/P02.txt` |
| P03 | synth population | 03 §2.1–2.2 | Gate 1: determinism (equal SHA-256s); SIM total printed and within ±5% of expectation; site total exact; sites inside ADM2 | done | `feat(synth): sites and SIM population (03§2.1-2.2)`; 7,540 sites exact; 91,750 SIMs vs 91,872.9 expected (−0.13%); determinism test equal SHA-256s; build 0.26 s; `make test` 65 passed. Full output: `docs/evidence/P03.txt` |
| P04 | synth dynamics | 03 §2.3–2.5, §3–4 | Gate 1: determinism; all 4 events present in truth; < 5 min, < 2 GB RAM | done | `feat(synth): weekly dynamics, events, mpesa, network (03§2.3-4)`; SYNTHETIC event effects from truth: drought Turkana rural −13.5%, flood Tana River −6.6%, surge Nairobi +4.7%, outage Nakuru availability 0.65× baseline; build 3.8 s, peak RSS 427 MiB; determinism test equal SHA-256s; `make test` 78 passed. Full output: `docs/evidence/P04.txt` |
| P05 | DP core | 02 §2–5; ADR-0002; new ADR-0007 (OpenDP API) | Gate 2: `map(d_in=contributions) ≤ ε` for every dataset; empirical std ≈ √2·scale within 5% over 2,000 draws; ledger boundary and no float drift | done | `feat(dp): OpenDP mechanisms, bounding, ledger (02§3-5)`; ADR-0007 written from docs.opendp.org v0.16.0 and a local probe; privacy maps asserted at construction; `make test` 101 passed; manual privacy review `docs/evidence/P05-privacy-review.md` (2 fixed, 1 open for P06). Full output: `docs/evidence/P05.txt` |
| P06 | release engine | 02 §1, §2, §4, §6, §7 | Gate 2: 2025 rebuild spends exactly the caps (PRS 13.0, ODM 6.0, MPX 13.0); second run without `--rebuild` raises `BudgetExceeded`; manifest SHA-256 = file SHA-256; counts PRS 104, ODM 24, MPX 100, NET 104 (NET ledger ε = 0); `data/releases` ≤ 30 MB | done | `feat(releases): DP catalogue and manifests (02§1,2,4,6,7)` + catalogue rebuilt at that SHA; 104/24/100/104 releases; 2025 ledger 13.0/6.0/13.0; second run refused with nothing written; 9.3 MB; `make verify` green (121 passed, budget check wired). Full output: `docs/evidence/P06.txt` |
| P07 | audit log | 02 §8; ADR-0003 | Gate 2: chain verifies; tampering with any byte fails at that seq; reordering and wrong key detected; runtime chaining continues from committed head | done | `feat(audit): signed hash-chained log (02§8)` + catalogue regenerated with 332 signed release events; `mosaic audit verify` ok, checked 332; `make verify` green (134 passed). Full output: `docs/evidence/P07.txt` |
| P08 | red-team/leak scan | 02 §9; 10 §A | Gate 2: leak scanner clean on releases and artefacts; red-team report with membership-inference AUC; `make verify` wired (leak scan, audit verify, budget check) | done | `test(privacy): red-team report and leak scanner (02§9)`; leak scan 998 files / 0 findings; single-release MIA AUC 0.562 (95% CI 0.554 to 0.569, bound 0.562); 1-year composed AUC 0.83; small cells pass; API checklist pending P09; privacy review F1/F2 fixed; `make verify` green (155 passed). Evidence: `docs/evidence/P08.txt`, `docs/privacy-redteam.md` |
| P09 | API V1 | 06 (V1 routes) | Gate 5 (API part): contract test per V1 route; OpenAPI snapshot; mpesa 403 without preview; RSS < 300 MB recorded in `docs/perf.md` | done | `feat(api): V1 read-only endpoints (06)`; 16 V1 routes, 28 API tests (contract per route, mpesa 403, download sha = manifest, audit verify, OpenAPI snapshot); peak RSS 212 MB of 300 (`docs/perf.md`); red-team API check pass; `make verify` green (182 passed). Evidence: `docs/evidence/P09.txt` |
| P10 | frontend foundation | 07 design direction, IA (stubs), data and state | Gate 0 (frontend): ESLint, tsc strict, Vitest; palettes validated with the dataviz validator | done | `feat(web): foundation, tokens, api client (07)`; tokens light/dark with validated sequential + diverging palettes (47 PASS, 0 FAIL); typed openapi-fetch client + TanStack hooks; shell (banner, nav, theme, waking state, error boundary, `<Figure>`); MapLibre county map (OpenFreeMap positron/dark, blank fallback); `mosaic/no-raw-numbers` ESLint rule + DOM scan; 55 Vitest tests; `make verify` green. ASSUMPTION: dark basemap in dark mode. Evidence: `docs/evidence/P10.txt`, `docs/screens/p10-*.png` |
| P11 | frontend V1 | 07 IA (Overview, Map, Flows, Catalogue, Trust, Economic, Report, About); PRD R1–R6 | Gate 0 (frontend) + Vitest component tests; Playwright smoke per route with no console errors; `/fact-check` on copy | done | `feat(web): V1 screens (07)`; 8 screens wired to the API with loading/empty/error states; Vitest 78 (Figure, BudgetGauge, matrix "<20", fixture-driven route scan for unlabelled numbers); Playwright 11/11 with no console errors (`make e2e`); 20 screenshots `docs/screens/p11-*`; manual fact-check 15 claims, 3 fixed, 0 unverified (`docs/evidence/P11-fact-check.md`); `make verify` green. Full output: `docs/evidence/P11.txt` |
| P12 | calibration+forecasts | 04 §1, §3; PRD A1, A3 | Gate 3: ≥ 60% of units beat seasonal-naive on MASE or reported honestly; LOO R² with the honesty note | done | `feat(ai): calibration and forecasts with backtests (04§1,3)`; 91.7% of 289 units: damped ETS beats seasonal-naive on backtest MASE (median MASE 0.73 vs 0.98); chosen model on held-out folds 5–6 beats the baseline in 81.3% of units; ridge LOO R² 0.995 (47 counties) with the honesty note; `data/artifacts/ai` 180 KB; reproducible byte for byte; new import contract (ai/calibration ↛ synth, dp, releases, api, twin). Full output: `docs/evidence/P12.txt` |
| P13 | alerts | 04 §2, §5; PRD A2, A5 | Gate 3: recall 4/4 on injected events; ≤ 3 false alerts per 10 weeks | done (target partly missed) | `feat(ai): alerts, eval, research tier (04§2,5)`; recall 3/4 (drought, surge, outage; the Tana River flood is below a single unit-week's noise), 0.71 false alerts per 10 weeks (target ≤ 3 met). Diagnosis on backtest folds 1–4: the residuals have Laplace-like DP tails, so z now uses the Laplace tail (22.4 → 0.71 per 10 weeks). API: /ai/alerts, /ai/forecast-scorecard, /ai/calibration, /research/synthetic-trips, forecasts in /presence/series. Full output: `docs/evidence/P13.txt` |
| P14 | Ask Mosaic | 04 §4; PRD A4; ADR-0004 | Gate 3: eval ≥ 27/30 extractive and ≥ 27/30 Ollama (`llama3.2:3b`); validator rejects a fabricated number, a wrong citation, and a citation outside the retrieved docs | done | `feat(ai): Ask Mosaic, grounded retrieval-only (04§4)`; eval: extractive 30/30, Ollama (`llama3.2:3b`, CPU) 28/30. The two Ollama misses are grounded but wrong: the model quoted a different number from the same retrieved docs. 11,281-doc BM25 corpus (19 MB); 4 docs go to the LLM, because 8 timed out at 120 s on CPU. `/ai/ask` has a rate limit of 20/min per IP and a 500-character cap; the audit event stores only the SHA-256 of the question. The review-focus item 2 test passes: fake IDs and phone numbers are never echoed. Full output: `docs/evidence/P14.txt` |
| P15 | frontend V2 | 07 `/forecasts`, `/ask` | Gate 0 (frontend) + Vitest; Playwright test of both golden-path Ask questions in extractive mode | done | `feat(web): forecasts, alerts, Ask Mosaic (07)`. Forecasts shows a unit picker, a series chart (observed, dashed forecast, 80% band, shaded alert weeks), the scorecard in plain language, and an alert feed with a mini map zoomed to the alert's counties and a link to /map at the alert week. Ask shows suggested questions (both golden-path questions), citation chips linking to /catalogue?id=, grounded and mode badges, a dashed refusal style naming the reason, the disclaimer, and a polite live region. Overview lists the latest alerts. Vitest 82, Playwright 15/15. ASSUMPTION: the shaded "event weeks" are published alert weeks, because the injected-event truth is not served by the API. Screens: `docs/screens/p15-*`. Evidence: `docs/evidence/P15.txt` |
| P16 | twin calibration+model | 05 §1–2; ADR-0005; new ADR-0008 (Mesa API) | Gate 4: all 47 calibrations exist and load, ≤ 120 KB each; weights sum to county estimate within 0.5%; determinism by seed | done | `feat(twin): county calibrations and Mesa model (05§1-2)`. ADR-0008 records the Mesa 3.5.4 API (no schedulers, automatic agent registration). 47 calibrations (largest 40 KiB, 860 KiB in total). Drought: observed for the 4 drought counties, transfer_assumption (flagged) for the other 6 pastoral counties, baseline elsewhere. /twin/counties and /twin/{code} serve unit totals only. 10 replications × 8 weeks take 0.9 s for Nairobi (1,200 agents). Leak scanner: narrow, tested exemption for the seeded cohort x/y in the twin files. Evidence: `docs/evidence/P16.txt` |
| P17 | twin scenarios/backtest | 05 §3–6; PRD T2–T6 | Gate 4: per-scenario validation, prohibited → 422, small population suppressed; back-test (ρ ≥ 0.6, coverage ≥ 70%, or shortfall stated); ≤ 3 s and ≤ 150 MB per scenario | done | `feat(twin): scenarios, back-test and guardrails (05§3-6)`. Five library scenarios at request time (numpy + Mesa, no shapely); POST /twin/{code}/scenario (prohibited or invalid → 422, outputs below 5,000 suppressed, audit event with a parameter hash, 20 per minute per IP) and GET /twin/backtest. No response holds cohort coordinates (crawl test over every GET route and all 5 scenario types). Inputs validated by Pydantic models (ranges from config). pytest-benchmark on Turkana and Nairobi: slowest 1.93 s cold, peak 6 MB; the one optimisation is backed by a cProfile (docs/perf.md). Manual privacy review: one fix (docs/evidence/P17-privacy-review.md). Back-test hypothesis: hub units are blocked by "all rural units". Back-test calibrated before the alert-detected start 2025-07-28: ρ 0.08 and coverage 45%, **targets missed, shortfall stated, no tuning** (all 22 units are rural, so the hub units are blocked too). Ask re-indexed with the back-test summary. Evidence: `docs/evidence/P17.txt` |
| P18 | Twin Studio | 07 `/twin`; PRD T1–T6 | Playwright golden-path twin flow (Turkana, 3 pins, compare conditions) | done | `feat(web): Twin Studio (07, 05)`. /twin: searchable selector over all 47 counties, county map of release units, five scenario tabs (clinic placement with up to 3 draggable pins, radius rings, a radius slider, a Normal/Drought toggle, a table comparing both conditions with p5–p95 bars and the best site highlighted on the table and the map; displacement by units chosen on the map with a week scrubber and ranked bars; event surge; road change with A and B picked on the map; network capacity ranked over 85%), a permanent "Scenario, not prediction" label, an assumptions accordion, a back-test card and a /twin/backtest page. Guardrail refusals (422) and rate limits (429) read in plain words with the server's reason; a loading state while a run is in flight. API: scenario and back-test responses are now typed in OpenAPI; displacement's drought/flood moved to `displacement_type` (it overwrote `type`). ASSUMPTION: default radius 25 km (10 km suppresses most Turkana sites). Vitest 90, Playwright 20/20. Screens: `docs/screens/p18-*`. Evidence: `docs/evidence/P18.txt` |
| P19 | E2E/QA | 07 golden path; 08 Gates 0–5 | Gate 5: golden path in Chromium; no serious axe violations; Lighthouse mobile Perf ≥ 80, A11y ≥ 95; clean-clone `make all`; every 08 box ticked or explained | done (one target missed) | `test: e2e golden path, a11y, review fixes`. Changes:<br>• `e2e/golden.spec.ts` runs all 6 golden-path steps, plus axe (WCAG 2.1 A/AA) on 13 routes in light and dark.<br>• A11y fixes: maps are labelled groups rather than images; /flows cells are named by their visible value; dark-mode ink on mid-blue cells.<br>• Lighthouse mobile: Accessibility 100 on all three routes; Performance `/` 90, `/twin` 86, `/map` 70 (**below 80**, see docs/perf.md and OPEN_QUESTIONS).<br>• Performance fixes: route code-splitting, lazy MapLibre, API gzip (`api.gzip_min_bytes`).<br>• Clean-clone `make all` is green: the raw world is byte-identical and releases differ only by fresh OpenDP noise.<br>• Whole-repo code review, privacy review and fact check: 18 findings, 0 critical, 13 fixed test-first, 5 open (docs/evidence/P19-review.md).<br>Evidence: `docs/evidence/P19.txt` |
| P20 | deploy | 09 | Gate 6: Render `/api/v1/health` 200 with `llm_mode: extractive`; cold start measured; golden path on production URLs; no secrets in git | done | `chore(deploy): render + vercel`. API: https://mosaic-api-o2r5.onrender.com (Render free, Frankfurt, Blueprint `render.yaml` checked against Render's docs and JSON schema, ADR-0010; runtime install without the pipeline extra or the dev group; Andre entered the signing key and allowed origin himself). Web: https://mosaic-xi-three.vercel.app (root `frontend/`, `frontend/vercel.json` pins Vite and `dist` and adds the SPA rewrite; `VITE_API_BASE_URL` set). Health returns `llm_mode: extractive` and `audit_signing: true`; CORS allows only the Vercel origin. Cold start 43.6 s, warm 0.36 s; twin scenario 0.3–0.4 s on Render; local runtime boot peaks at 300 MB. Golden path against production: 27 passed. `playwright.config.ts` honours `BASE_URL` (no local servers). Evidence: `docs/evidence/P20.txt` |
| P21 | polish/handover | 11; README | Final `make verify && make e2e`; every row done with evidence; tag `v1.0.0-demo` | done | `docs: README, demo rehearsal, handover`; tag `v1.0.0-demo`. The README covers what Mosaic is, the synthetic-data disclaimer, the 01 diagram, quickstart, Ollama, deploy URLs, all 17 facts with F-IDs, limitations, licences and attributions. The demo was rehearsed against the deployed app (`frontend/rehearsal/demo.spec.ts`): every beat used less than half of its time box. The Ask beat moved from local Ollama (114 to 165 s per answer, box 60 s) to extractive on the deployed app (2.3 s). Screens: `docs/screens/p21-demo-*`. Also fixed a doubled ± in the map's unit detail. Final `make verify` OK and `make e2e` 47 passed. Evidence: `docs/evidence/P21.txt`, `docs/evidence/P21-rehearsal.json` |

## Dependency order

Rows run in numeric order (BUILD-PROMPTS: one at a time). The hard dependencies are:

| Row | Needs |
|---|---|
| P01 | P00 |
| P02 | P01 |
| P03 | P02 |
| P04 | P03 |
| P05 | P01 |
| P06 | P04, P05 |
| P07 | P06 (release events are appended by the engine) |
| P08 | P06, P07 |
| P09 | P06, P07 |
| P10 | P09 (OpenAPI) |
| P11 | P10 |
| P12 | P06 |
| P13 | P12 |
| P14 | P12, P13 (and re-index after P17 for the twin back-test summary, 04 §4.1) |
| P15 | P11, P14 |
| P16 | P12 (calibration), P13 (drought transfer) |
| P17 | P16 |
| P18 | P15, P17 |
| P19 | P18 |
| P20 | P19 |
| P21 | P20 |

## Risks

| # | Risk | Effect | Mitigation |
|---|---|---|---|
| R1 | OpenDP API differs from the 0.16.0 snippet in 02 §3 | P05 blocked or wrong privacy map | Docs-first ADR-0007; keep the `map ≤ ε` assertion |
| R2 | Pinned geoBoundaries URLs use a short commit SHA, and the files may be Git LFS pointers rather than GeoJSON | `make geo` fails | P02 checks content and SHA-256 after download; on failure, stop and report the HTTP status (03 §1.1) |
| R3 | Alert recall 4/4 with ≤ 3 false alerts per 10 weeks may conflict: Laplace scale 4 is large for small units, and the Nairobi surge lasts one week | Gate 3 missed | Tune only on backtest folds and public config; report honestly |
| R4 | Twin back-test targets are not guaranteed | Gate 4 shortfall | Report the shortfall with a hypothesis (05 §5) |
| R5 | Render free memory (512 MB) with pandas, pyarrow, mesa and FastAPI | API crashes on scenario runs | Metadata-only start-up, LRU caches, RSS measured in P09 and P17 |
| R6 | This laptop has 11 GB RAM with about 3 GB free while other apps run | Synth (≤ 2 GB) and Ollama together may swap | Run them separately; close other apps for P04 and P14 |
| R7 | `llama3.2:3b` may not follow the JSON schema or grounding rules reliably | Ollama eval < 27/30 | Validator, retry once, extractive fallback; model is a config value |
| R8 | DP releases are not bit-reproducible | Flaky Ask eval and golden path | Release-relative expectations (Q10); golden path asserts release ID and CI shown, not exact values |
| R9 | Real-world claims creep into UI copy | Breaks the facts rule | `/fact-check` in P11, P15, P18 and U3 audits |
| R10 | Size budget with CSV duplicates of every release | Gate 6 fails | Size checks in `make verify` from P06 |
| R11 | Slash commands `/verify`, `/privacy-review`, `/fact-check`, `/resume` are named in BUILD-PROMPTS but `.claude/commands/` is not in the repo | Those steps can't run as written | Add the folder from the pack before P05 (first use) |

## Review focus (failure modes no gate names)

1. A week or month outside the 104-week window passed to `/presence`, `/od`, `/network` → 404 problem+json, never a 500 (P09).
2. An Ask question with embedded numbers or IDs (a phone-number-like string, a fake release ID) → policy refusal or ungrounded rejection, never echoed as a figure (P14).
3. A twin request with a point on a county border or outside the county → 422 with the reason (P17).
4. Re-running a `make` target after a partial failure → a clean error or an idempotent rebuild, never a half-written ledger or audit chain (P06, P07).
5. API reachable but artefacts missing for one county → `/twin/{code}` says "not calibrated", and the UI does not crash (P16, P18).
