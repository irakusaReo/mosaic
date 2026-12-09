# Mosaic demo: implementation plan

> **For agentic workers:** this is the roadmap. Before a row starts, write its detailed, test-first task plan in `docs/superpowers/plans/YYYY-MM-DD-pNN-<topic>.md` (superpowers:writing-plans), then execute it with superpowers:executing-plans or superpowers:subagent-driven-development. Steps use checkbox syntax there, not here.

**Goal:** a working, deployed, end-to-end Mosaic demo on synthetic data for all 47 counties: DP releases (V1), an AI layer (V2) and a county digital twin (V3), as specified in `docs/`.

**Architecture:** one-directional pipeline `geo → synth → releases (via dp, ledger, audit) → calibration / ai / twin → committed artefacts`, served read-only by FastAPI (plus scenario runs and Ask) to a React app. See `docs/01-ARCHITECTURE.md`.

**Tech stack:** as fixed in `CLAUDE.md` §2 (Python 3.12 + uv, FastAPI, OpenDP, Mesa 3.x, statsmodels, rank-bm25, Ollama, React + Vite + TS, MapLibre). No changes without an ADR.

**Spec:** `CLAUDE.md`, `docs/00`–`11`, `docs/MOSAIC_BRIEF.md`, `docs/VERIFIED_FACTS.md`, `config/mosaic.yaml`. Open items: `docs/OPEN_QUESTIONS.md`.

**Status:** draft, waiting for answers to `docs/OPEN_QUESTIONS.md`. Rows that an open question affects are marked with its number (Q#).

## Global constraints

- Synthetic data only; the "Synthetic demo data" banner is always visible (`CLAUDE.md` §1, 07).
- Real-world facts only from `docs/VERIFIED_FACTS.md`, cited `[F-xx]`; otherwise `TODO(fact)` and ask.
- Every tunable number is read from `config/mosaic.yaml`; none hard-coded.
- Every external library: read current docs, pin the version, smoke-test the exact call first (10 §C1).
- `ai`, `twin`, `api`, `calibration` never import `mosaic.synth` or open `data/raw_synthetic`.
- Determinism: `numpy.random.default_rng(seed + stable_offset)` everywhere except OpenDP noise (not seedable; tests are distributional).
- Release ID `MOS-{CODE}-{YYYYMMDD}-{6hex}`; Parquet for tables, GeoJSON for geometry, JSON for manifests.
- `data/releases` + `data/artifacts` + `data/geo` < 60 MB.
- UI copy in UK English; never "anonymous", "impossible to re-identify", "100% private", "marketplace" (10 §B).
- Definition of done per row: tests first, `make verify` green with output pasted, docs updated, 08 boxes ticked.

## Progress table

Status values: `todo`, `in progress`, `blocked (Q#)`, `done`. Evidence is a commit SHA plus the pasted command output (or a link to it).

| Row | Title | Spec sections | Verification gate (from 08) | Status | Evidence |
|---|---|---|---|---|---|
| P01 | Repo scaffold: `pyproject.toml` (uv; `pipeline`, `dev` extras), `Makefile` targets, `.gitignore`, `.importlinter`, ruff/mypy config, pre-commit, `mosaic/config.py` (Pydantic), seed test, boundary test | CLAUDE.md §2–4, §6; 01 (modules, runtime footprint); ADR-0006; SOURCES.md | Gate 0: ruff, mypy strict scope, import-linter contracts, `test_boundaries.py`; `tests/test_seed.py` sums to 47,564,296 [F-05] | blocked (Q1, Q2, Q3) | |
| P02 | Library verification: read docs, pin versions, smoke tests for OpenDP, Mesa 3.x, statsmodels ETS, rank-bm25, cryptography Ed25519, Ollama `/api/chat`; ADR note on any API drift | 10 §C1; 02 §3; 05 §2; 04 §4.3; ADR-0002 | Gate 2 (first box): OpenDP `map(d_in) ≤ ε` for each dataset at the installed version | todo | |
| P03 | Geo build (`make geo`): download pinned geoBoundaries, name reconciliation, ADM2→ADM1, areas, population prior, merge rule, `release_units` | 03 §1; 02 §1; config `geo`, `dp.min_expected_sims_per_unit` | Gate 1: 47 counties matched; populations sum to 47,564,296; area in [560k, 600k] km²; every ADM2 assigned; no release unit below threshold; geo ≤ 8 MB | todo | |
| P04 | Synthetic world (`make synth`): sites, SIMs, 104 weeks of location, events, M-PESA, network | 03 §2–4; config `synth` | Gate 1: two runs give equal SHA-256s; SIM total printed; all 4 events present in truth; < 5 min and < 2 GB RAM | todo | |
| P05 | DP core (`mosaic.dp`): OpenDP chains for counts and sums, post-processing, error bounds, pure budget ledger (milli-ε) | 02 §2–5; ADR-0002 | Gate 2: map ≤ ε per dataset; empirical std ≈ √2·scale within 5% over 2,000 draws; `BudgetExceeded` at cap | todo | |
| P06 | Audit log (`mosaic.audit`): canonical JSON, SHA-256 chain, Ed25519 signing, verify, dev key handling | 02 §8; ADR-0003 | Gate 2: chain verifies; tampering with any byte fails at that seq | todo | |
| P07 | Release builder (`make releases`): PRS, ODM, MPX, NET; manifests; Parquet + CSV; ledger; audit events; `--rebuild` | 02 §2, §4–7; PRD R1, R5 | Gate 2: full rebuild spends exactly the 2025 caps; second run without `--rebuild` raises `BudgetExceeded`; every file SHA-256 matches its manifest; R1 counts (≥104 PRS, ≥24 ODM, ≥104 NET) | blocked (Q4, Q5, Q9) | |
| P08 | Privacy verification: leak scanner, small-cell check, attack simulation, `docs/privacy-redteam.md`, `make verify` skeleton | 02 §9; 10 §A | Gate 2: leak scanner clean on releases and artefacts; red-team report with membership-inference AUC | todo | |
| P09 | Calibration (`mosaic.calibration`, `mosaic.ai.calibrate_ml`): SIM → population, ridge LOO across 47 counties, honesty note | 04 §3; PRD A3 | Gate 3: LOO R² reported with the honesty note | todo | |
| P10 | Forecasts and backtests (`mosaic.ai.forecast`): seasonal-naive, damped ETS, per-unit selection, scorecard | 04 §1; PRD A1 | Gate 3: ≥ 60% of units beat seasonal-naive on MASE, or the result is reported honestly | blocked (Q7) | |
| P11 | Alerts and evaluation (`mosaic.ai.alerts`): robust z, grouping, typing rules, `alerts_eval.json` | 04 §2; PRD A2 | Gate 3: recall 4/4 on injected events; ≤ 3 false alerts per 10 weeks | todo | |
| P12 | Twin calibration (`make twin`): 47 county JSONs (cohorts, units, kernels, release_ids) | 05 §1; ADR-0005 | Gate 4: all 47 calibrations exist and load; each ≤ 120 KB | blocked (Q8) | |
| P13 | Twin model, scenarios, guardrails, back-test, performance (`mosaic.twin`) | 05 §2–6; PRD T1–T6 | Gate 4: per-scenario validation, prohibited → 422, small population suppressed, determinism by seed; back-test written (ρ ≥ 0.6, coverage ≥ 70%, or shortfall stated); ≤ 3 s and ≤ 150 MB per scenario; `docs/perf.md` | todo | |
| P14 | Ask Mosaic core: corpus and BM25 index, policy layer, extractive answerer, grounding validator, 30-item eval set | 04 §4.1–4.4 (extractive); PRD A4 | Gate 3: eval ≥ 27/30 extractive; validator rejects a hallucinated number and a wrong citation | blocked (Q6, Q10) | |
| P15 | Ask Mosaic Ollama provider: JSON-schema chat, retry then fallback, 2 s reachability check | 04 §4.3; ADR-0004 | Gate 3: eval ≥ 27/30 in Ollama mode (local, `-m ollama`) | blocked (Q13) | |
| P16 | API (`mosaic.api`): every route in 06, `meta` + header, problem+json, CORS, rate limits, 16 KB cap, access audit, synthetic trips | 06; 04 §5; PRD A5; 02 §9.4 | Gate 5: contract test per route; OpenAPI snapshot test | todo | |
| P17 | Frontend foundation: Vite + TS strict, tokens, banner, router, `<Figure>` + lint rule, generated API types, waking state, Overview, About | 07 (design, IA rows `/`, `/about`, data and state) | Gate 0: ESLint, tsc strict, Vitest | blocked (Q11) | |
| P18 | Frontend V1 screens: Map, Flows, Catalogue, Trust, Economic, Report | 07 IA; PRD R1–R6 | Gate 0 (frontend) plus Vitest for each screen's data mapping | todo | |
| P19 | Frontend V2/V3 screens: Forecasts and alerts, Ask Mosaic, Twin Studio | 07 IA; PRD A1–A5, T1–T6 | Gate 0 (frontend) plus Vitest | todo | |
| P20 | End-to-end and quality: Playwright golden path, axe, Lighthouse, full `make verify`, size check | 07 golden path; 08 Gates 0–5 | Gate 5: golden path passes in Chromium; no serious axe violations; Lighthouse mobile Perf ≥ 80, A11y ≥ 95; artefacts < 60 MB | todo | |
| P21 | Deployment and demo readiness: `render.yaml`, `vercel.json`, deploy, production golden path, secrets check, demo rehearsal | 09; 11; PRD demo-day constraints | Gate 6: Render `/api/v1/health` 200 with `llm_mode: extractive`, cold start measured; golden path on production URLs; repo ≤ 60 MB; no secrets in git | blocked (Q16) | |

## Dependency order

| Row | Needs |
|---|---|
| P01 | none |
| P02 | P01 |
| P03 | P02 |
| P04 | P03 |
| P05 | P02 |
| P06 | P01 |
| P07 | P04, P05, P06 |
| P08 | P07 |
| P09 | P07 |
| P10 | P07 |
| P11 | P09, P10 |
| P12 | P09, P11 |
| P13 | P12 |
| P14 | P10, P11, P13 |
| P15 | P14 |
| P16 | P07 (V1 routes); P09–P15 (AI and twin routes) |
| P17 | P16 (OpenAPI with V1 routes) |
| P18 | P17 |
| P19 | P18, P16 complete |
| P20 | P19 |
| P21 | P20 |

- Critical path: P01 → P02 → P03 → P04 → P07 → P10 → P11 → P12 → P13 → P14 → P16 → P17 → P19 → P20 → P21.
- P05 and P06 can run alongside P03–P04. P08 and P09 can run alongside P10.
- P11 needs P09 (alerts use the calibrated population threshold). P12 needs P09 (population) and P11 (drought transfer, Q8).
- P14 is built after P13 because the Ask corpus includes the twin back-test summary (04 §4.1).
- P16 can start on the V1 routes as soon as P07 lands; its AI and twin routes follow P09–P15.
- P17 can start against the P16 OpenAPI file once the V1 routes exist.

## Risks

| # | Risk | Effect | Mitigation |
|---|---|---|---|
| R1 | OpenDP API differs from the 0.16.0 snippet in 02 §3 | P05 blocked or wrong privacy map | P02 re-verifies at the installed version; keep the `map ≤ ε` assertion; ADR note |
| R2 | Pinned geoBoundaries URLs use a short commit SHA and the files may be Git LFS pointers rather than GeoJSON | `make geo` fails | P03 checks content type and SHA-256 after download; on failure, stop and report (03 §1.1), do not substitute |
| R3 | Alert recall 4/4 with ≤ 3 false alerts per 10 weeks may conflict: Laplace scale 4 is large for small units, and the Nairobi surge is one week | Gate 3 missed | Tune only on config-public thresholds, never on truth; report honestly if missed |
| R4 | Twin back-test targets (ρ ≥ 0.6, coverage ≥ 70%) are not guaranteed | Gate 4 shortfall | Report the shortfall (05 §5); no tuning on the test window |
| R5 | Render free memory (512 MB) with pandas + pyarrow + mesa + FastAPI | API crashes on scenario runs | Metadata-only start-up, LRU caches (≤ 150 MB), measure with tracemalloc in P13/P16 |
| R6 | This laptop has 11 GB RAM with about 3 GB free while other apps run | Synth (≤ 2 GB) and Ollama together may swap | Run synth and Ollama separately; close other apps for P04 and P15 |
| R7 | `llama3.2:3b` may not follow the JSON schema or the grounding rules reliably | Ollama eval < 27/30 | Validator, retry once, extractive fallback; model is a config value (Q13) |
| R8 | DP releases are not bit-reproducible, so the Ask eval and the golden path cannot assert exact numbers | Flaky tests | Release-relative assertions (Q10); seed-independent golden-path checks (release ID shown, CI shown) |
| R9 | Real-world claims creep into UI copy (Render timings, regulators) | Breaks the facts rule | Q11; copy review against VERIFIED_FACTS in P17–P19 |
| R10 | Size budget (< 60 MB) with CSV duplicates of every release | Gate 6 fails | Size check in `make verify` from P07 onwards |
| R11 | Demo-day cold start of the Render API (PRD) | Slow first screen | Waking state in P17; open the site early per 09 |

## Review focus (failure modes no gate names)

1. A week or month outside the 104-week window passed to `/presence`, `/od`, `/network` → 404 problem+json, never a 500 (P16).
2. An Ask question with numbers or IDs embedded (e.g. a phone-number-like string, a fake release ID) → policy refusal or ungrounded rejection, never echoed as a figure (P14).
3. A twin request with a point on a county border or outside the county → 422 with the reason (P13).
4. Re-running any `make` target after a partial failure → clean error or idempotent rebuild, never a half-written ledger or audit chain (P07, P06).
5. API reachable but artefacts missing for one county → `/twin/{code}` says "not calibrated", the UI does not crash (P16, P19).
