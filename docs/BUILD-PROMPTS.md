# Mosaic: engineered build prompts for Claude Code

Paste these **one at a time, in order**, into Claude Code opened in your local Mosaic folder (the `repo/` contents from this pack). Each prompt is self-contained, names the skills to use, points at the spec section it implements, and ends with a verification gate. **Do not paste the next prompt until the current one reports `make verify` (or the stated check) green with evidence.**

## How the prompts are built (Lyra summary)
- **Role:** each prompt assigns the specialist roles it needs.
- **Context layering:** CLAUDE.md, then the spec section, then config, then VERIFIED_FACTS. No prompt relies on chat memory.
- **Task decomposition:** 22 build prompts plus 4 utility prompts, each small enough to verify.
- **Constraints:** privacy boundaries, docs-first APIs, config-only numbers, and a stop-and-ask rule.
- **Verification:** TDD, explicit acceptance commands, and an evidence requirement before "done".
- **Platform:** Claude (Claude Code) handles long context and reasoning frameworks well, so the prompts reference files rather than inlining them.

## Skills these prompts call (use whichever are installed)
`superpowers:brainstorming` · `superpowers:writing-plans` · `superpowers:executing-plans` · `superpowers:test-driven-development` · `superpowers:systematic-debugging` · `superpowers:verification-before-completion` · `superpowers:requesting-code-review` · `superpowers:receiving-code-review` · `superpowers:subagent-driven-development` · `superpowers:dispatching-parallel-agents` · `superpowers:finishing-a-development-branch` · `Firecrawl:read-docs` · `Firecrawl:firecrawl` · `ui-ux-pro-max:ui-ux-pro-max` · `ui-ux-pro-max:design-system` · `anthropic-skills:frontend-design` · `dataviz` · `vercel:react-best-practices` · `vercel:deploy` · `vercel:env` · `vercel:deployments-cicd` · `vercel:vercel-cli` · `vercel:verification`
Slash commands shipped in the pack: `/verify`, `/privacy-review`, `/fact-check`, `/resume`.

---

## Setup (do this once, by hand)
1. Copy everything inside `repo/` into your local Mosaic folder (keep the hidden `.claude/`, `.importlinter`, `.gitignore`, `.env.example`). `docs/` already contains copies of `VERIFIED_FACTS.md` and `MOSAIC_BRIEF.md`.
2. Upload `project-knowledge/*` and `01-FACT-CHECK.md` to the Claude project's knowledge, and paste `PROJECT_INSTRUCTIONS.md` into the custom instructions.
3. Install: Python 3.12, `uv`, Node 20+ (or 22), Git, and Ollama. Then run `ollama pull llama3.2:3b` (or change `config/mosaic.yaml → ai.ask.ollama_chat_model` to a model you have).
4. Open Claude Code in the folder.

---

## P00 · Orient, confirm understanding, and plan
**Roles:** tech lead, product manager · **Skills:** superpowers:brainstorming, superpowers:writing-plans
```
Read CLAUDE.md, then every file in docs/ (including MOSAIC_BRIEF.md and VERIFIED_FACTS.md), config/mosaic.yaml, data/seed/SOURCES.md and .importlinter. Do not write any code yet.

1) Use superpowers:brainstorming to restate in your own words: what Mosaic is, the three layers (V1 releases, V2 AI, V3 twin), the privacy boundaries, and what "done" means for this demo. List anything ambiguous or contradictory across the docs as numbered questions. Do not resolve them by guessing.
2) Check the environment and report versions: python3 --version (need 3.12), uv --version, node --version (≥20), npm --version, git --version, ollama --version, and `ollama list`. Report anything missing with the install command, but do not install system packages without asking me.
3) Use superpowers:writing-plans to write docs/PLAN.md. It must contain: a progress table with rows P01–P21 (title, spec sections, status, evidence), the dependency order, risks, and the verification gate for each row taken from docs/08-TEST-PLAN.md. Also create docs/OPEN_QUESTIONS.md with your numbered questions.
4) Stop and show me the questions. Wait for my answers before P01.
```
**Done when:** PLAN.md and OPEN_QUESTIONS.md exist and you have answered the questions.

---

## P01 · Repository scaffold, config, tooling and guard tests
**Roles:** backend engineer, DevOps engineer · **Skills:** superpowers:test-driven-development, Firecrawl:read-docs, superpowers:verification-before-completion
```
Implement the scaffold described in CLAUDE.md §2, §3 and §6. Follow TDD.

Docs-first: before writing pyproject.toml, use Firecrawl:read-docs to confirm current uv syntax for optional dependency groups or extras, and the dependency-groups/dev workflow. Then pin versions you actually resolved (no guessed version numbers).

Deliver:
- pyproject.toml (package `mosaic`, Python 3.12). Runtime deps: fastapi, uvicorn[standard], pydantic>=2, pandas, pyarrow, numpy, mesa (3.x), rank-bm25, httpx, cryptography, pyyaml. Extra `pipeline`: geopandas, shapely, pyproj, statsmodels, scikit-learn, opendp. Dev: pytest, hypothesis, pytest-benchmark, ruff, mypy, import-linter, pre-commit.
- mosaic/ package skeleton with empty subpackages: config, geo, synth, dp, releases, calibration, audit, ai, twin, api, plus cli.py (Typer or argparse; pick one and record it in an ADR).
- mosaic/config.py: load config/mosaic.yaml into strict Pydantic models (extra=forbid) and expose `get_config()`. Tests: loads OK; an unknown key fails; the dp datasets have the 4 fields from 02 §2.
- Makefile with every target in CLAUDE.md §6. Targets not yet implemented must print "not implemented (Pxx)" and exit 1, except `test` and `verify`, which must work now.
- tests/test_seed.py: asserts 47 rows, unique codes 1..47, and a population sum of exactly 47,564,296 (config value).
- tests/test_boundaries.py: fails if the string "raw_synthetic" appears in mosaic/ outside mosaic/synth, mosaic/releases and mosaic/config.py; and runs `lint-imports` (import-linter) with .importlinter.
- ruff and mypy configuration (mypy strict for mosaic/dp, mosaic/audit, mosaic/ai/ask), plus .pre-commit-config.yaml.
- git init (if needed) and a first commit.

Acceptance: `uv sync --extra pipeline` succeeds; `make test` is green; show the full output. Update docs/PLAN.md row P01 with the evidence. Commit "chore: scaffold, config and guard tests (CLAUDE§2-6)".
```

---

## P02 · Geo build: boundaries, census join, units, merge rule
**Roles:** data engineer (geospatial) · **Skills:** superpowers:test-driven-development, Firecrawl:read-docs, superpowers:systematic-debugging (if downloads or joins fail)
```
Implement docs/03-DATA-SPEC.md §1 exactly, plus the public merge rule from docs/02-DP-SPEC.md §1. Run as `make geo` → `mosaic geo build`.

Rules:
- Download only the two pinned URLs in config.geo. If a download fails, stop and report the HTTP status. Do not switch sources.
- Print the actual ADM1 and ADM2 shapeName values before writing aliases. Add aliases only for names you actually observe, then assert exactly 47 matches. On failure, print the unmatched names on both sides.
- Areas in EPSG:6933. Print the national km² and assert it lies in [560000, 600000]. Print the ADM2 count; do not assume a number.
- The ADM2 population prior and urban flag follow §1.6 exactly. Merged units follow 02 §1, using PUBLIC expectations only.
- Outputs exactly as §1.8, with coordinates rounded to 5 dp and the total size ≤ 8 MB (assert).

Tests first: name normalisation (incl. the curly dash and apostrophe), alias completeness, the 47-match assertion, population total, area range, every ADM2 having one county, the merge rule (no release unit below threshold; merged unit naming `M-{county_code}`), and output size.

Acceptance: `make geo` then `make test` are green. Paste: the ADM2 count, number of release units, number of merged units per county (top 10), national area, and output sizes. Update PLAN.md P02 and commit "feat(geo): boundaries, census join, release units (03§1, 02§1)".
```

---

## P03 · Synthetic world 1: sites and SIM population
**Roles:** data engineer, simulation modeller · **Skills:** superpowers:test-driven-development
```
Implement docs/03-DATA-SPEC.md §2.1–2.2 in mosaic/synth. Every number comes from config.synth; every random draw comes from numpy default_rng(cfg.seed + OFFSET[step]), with OFFSET a fixed dict in mosaic/synth/rng.py.

- Sites: exact total = config.synth.sites_total via largest-remainder; min 1 per ADM2; rejection-sampled points inside polygons; capacity class by urban flag.
- SIMs: Poisson per ADM2 with the attributes listed; sim_idx int32. These files go ONLY to data/raw_synthetic/.
- Write SYNTH_MANIFEST.json (seed, config sha256, row counts, file sha256).

Tests first: the site total is exact; every site lies inside its ADM2; determinism (run twice into tmp dirs → identical sha256); the national SIM count lies within ±5% of the analytic expectation (print both); no SIM data outside data/raw_synthetic.

Acceptance: `mosaic synth build --stage population` and `make test` are green. Paste the national SIM count, its expectation, the 5 largest and 5 smallest counties by SIMs, and the runtime. Commit "feat(synth): sites and SIM population (03§2.1-2.2)".
```

---

## P04 · Synthetic world 2: weekly mobility, events, M-PESA, network
**Roles:** simulation modeller, data engineer · **Skills:** superpowers:test-driven-development, superpowers:systematic-debugging
```
Implement docs/03-DATA-SPEC.md §2.3–2.5 and §3–4. 104 weeks from config.synth.history_start_monday. Vectorise per week (no per-SIM Python loops over weeks).

- Baseline gravity moves, pastoral seasonality, and the 4 config events with the exact mechanics in §2.3 (ramp and return for drought; the outage marks 20% of SIMs as unobserved and lowers site availability).
- M-PESA weekly and network weekly per §2.4–2.5.
- Write the parquet files listed in §3 with the specified dtypes, and update SYNTH_MANIFEST.json.

Tests first: determinism (sha256 equality); each injected event is visible in truth (e.g. the Turkana rural share falls by ≥ 8% at the drought peak against the 4 weeks before; the Nairobi surge week rises; Nakuru outage week has availability ≤ 0.7×baseline); no weekly unit is null except for outage-unobserved SIMs; runtime < 5 min and peak RAM < 2 GB (measure with resource or tracemalloc, and print).

Acceptance: `make synth` and `make test` are green. Paste the event-effect numbers from truth (these are synthetic and must be labelled as such), runtime and RAM. Commit "feat(synth): weekly dynamics, events, mpesa, network (03§2.3-4)".
```

---

## P05 · DP core: mechanisms, bounding, ledger (OpenDP)
**Roles:** privacy engineer (differential privacy) · **Skills:** Firecrawl:read-docs (OpenDP), superpowers:test-driven-development, superpowers:verification-before-completion
```
Implement mosaic/dp per docs/02-DP-SPEC.md §3–5. This module is pure: no file I/O, and no imports from the project except mosaic.config (import-linter enforces this).

Docs-first (mandatory): use Firecrawl:read-docs on docs.opendp.org (stable) to confirm, for the installed opendp version: enable_features("contrib"); vector_domain/atom_domain; symmetric_distance; the count_by_categories transformation (and its null/unknown category behaviour); then_laplace / make_laplace on vector domains with l1_distance; Measurement.map; and laplacian_scale_to_accuracy. Save a short note of the exact signatures in docs/adr/0007-opendp-api.md before coding.

Build:
- bound_contributions(df, key, max_per_unit) (deterministic truncation: first N by week order).
- make_count_release(categories, contributions, epsilon) → a measurement whose `map(d_in=contributions) <= epsilon + 1e-12` is ASSERTED at construction.
- make_sum_release(n_categories, clip, epsilon) for the M-PESA sums (vector Laplace, l1 sensitivity = clip).
- ci95(scale) via the OpenDP accuracy helper (label it approx).
- BudgetLedger using integer milli-epsilon (or Fraction): charge(dataset, year, eps, release_id) raises BudgetExceeded when spent + eps > cap; it is append-only and serialises to the JSON shape in 02 §5.

Tests first: the privacy-map assertion for all three datasets using config values; empirical noise std ≈ √2·scale within 5% over 2,000 draws (hypothesis or fixed loops); the unknown bucket from count_by_categories is handled; the ledger boundaries (exactly hitting the cap passes, one more fails); no float drift over 52 charges of 0.25.

Acceptance: `make test` green; paste the test summary and the ADR-0007 note. Run /privacy-review on this commit's diff. Commit "feat(dp): OpenDP mechanisms, bounding, ledger (02§3-5)".
```

---

## P06 · Release engine: catalogue, post-processing, manifests, files
**Roles:** privacy engineer, data engineer · **Skills:** superpowers:test-driven-development, superpowers:verification-before-completion
```
Implement mosaic/releases per docs/02-DP-SPEC.md §1, §2, §4, §6, §7. CLI: `mosaic releases build [--rebuild]`; Make target `make releases`.

- mosaic.releases is the ONLY module allowed to read data/raw_synthetic. It aggregates truth into labels, calls mosaic.dp, post-processes, and writes Parquet + CSV + manifest per release.
- Datasets: presence_weekly (104), od_monthly (24: Dec 2024 to Nov 2026), mpesa_index_weekly (restricted flag, lag 4), network_weekly (no DP).
- Release IDs per CLAUDE.md §7. Manifests include every field in 02 §6 (code_version = git sha, config_sha256, unit_set_sha256).
- `--rebuild` wipes data/releases and the ledger first; without it, an existing ledger is loaded and charged (so a second full run must fail on budget, as designed).

Tests first: counts of releases per dataset; ledger totals per year equal 02 §2 (2025 presence = 13.0, od = 6.0, mpesa = 13.0); manifest sha256 equals the file sha256; display_value "<20" logic; values ≥ 0; no forbidden columns (sim, msisdn, imsi, lat, lon, date-level timestamps); total size of data/releases ≤ 30 MB.

Acceptance: `make releases` then `make test` are green. Paste: release counts, ledger summary, an example manifest, sizes, and a comparison table for the drought peak week of Turkana (truth vs released value vs CI95), labelled SYNTHETIC. Commit "feat(releases): DP catalogue and manifests (02§1,2,4,6,7)".
```

---

## P07 · Audit log: hash chain, Ed25519 signatures, verify
**Roles:** security engineer · **Skills:** Firecrawl:read-docs (cryptography Ed25519), superpowers:test-driven-development
```
Implement mosaic/audit per docs/02-DP-SPEC.md §8.

- `mosaic audit keygen` writes .keys/audit_ed25519 (gitignored) and data/releases/audit_pubkey.pem, and prints only the public key path (P19 decision: the private key is printed only by an explicit `mosaic audit export-key --base64`, for MOSAIC_AUDIT_SIGNING_KEY).
- append(event, subject, payload) with canonical JSON (sorted keys, no spaces), prev_hash chaining, and an Ed25519 signature over the hash. verify(path_or_paths) → {ok, checked, first_bad_seq}.
- The release engine (P06) must append one `release` event per release; regenerate releases so the committed log is complete.
- Runtime events go to data/runtime/audit_runtime.jsonl, chained from the head of the committed log.

Tests first: the chain verifies; flipping one byte in any line → first_bad_seq is that line; reordering is detected; a wrong key fails; runtime chaining continues from the committed head.

Acceptance: `make releases && make test` green; paste `mosaic audit verify` output. Commit "feat(audit): signed hash-chained log (02§8)".
```

---

## P08 · Privacy red-team and leak scanner
**Roles:** independent privacy auditor (adversarial) · **Skills:** superpowers:test-driven-development, superpowers:requesting-code-review
```
Implement docs/02-DP-SPEC.md §9 and Gate 2 of docs/08-TEST-PLAN.md.

- mosaic/releases/leakscan.py + tests/test_leakscan.py: scan every file under data/releases and data/artifacts (Parquet/CSV/JSON/JSONL) for forbidden column names, sub-unit coordinates, day-level timestamps and any int column whose values intersect sim_idx (load sims.parquet ONLY inside this test, via a fixture in the releases package).
- scripts/redteam.py (allowed to read raw, as the attacker's "oracle"): (1) a differencing experiment on adjacent presence releases with one SIM added or removed in a toy re-run of the mechanism → plot the empirical vs theoretical Laplace; (2) a membership-inference test → report AUC with a CI; (3) small-cell check; (4) an API surface check list (to be re-run after P09).
- Write docs/privacy-redteam.md with the results, written plainly: what was tested, results, limits.

Acceptance: `make verify` green (wire leakscan + audit verify + budget check into it). Paste the AUC and the leak-scan summary. Then run /privacy-review for the whole repo and fix findings (superpowers:receiving-code-review). Commit "test(privacy): red-team report and leak scanner (02§9)".
```

---

## P09 · FastAPI V1: releases, geo, privacy endpoints
**Roles:** backend engineer · **Skills:** Firecrawl:read-docs (FastAPI current), superpowers:test-driven-development
```
Implement the V1 subset of docs/06-API-CONTRACT.md: /health, /meta/facts, /geo/*, /releases*, /presence, /presence/series (series only for now; forecast fields null), /od, /network, /mpesa, /privacy/*, /report/national.

- App factory in mosaic/api/main.py; settings from env (MOSAIC_*); CORS per the contract; RFC 7807 errors; header X-Mosaic-Synthetic; meta block in every JSON response.
- Read-only file access via a small repository layer with an LRU cache; no imports from mosaic.synth (import-linter).
- An access audit event for downloads.
- Memory: measure RSS after warm-up for typical calls and assert < 300 MB (record it in docs/perf.md).

Tests first: a contract test per route (status, schema, meta, header); mpesa 403 without preview; downloads match the manifest sha256; audit/verify ok; an OpenAPI snapshot test (tests/snapshots/openapi.json).

Acceptance: `make api` runs; `make test` green; paste a curl of /health and /presence?week=2025-08-04 (trimmed). Re-run scripts/redteam.py's API surface check. Commit "feat(api): V1 read-only endpoints (06)".
```

---

## P10 · Frontend foundation and design system
**Roles:** product designer, frontend engineer · **Skills:** ui-ux-pro-max:ui-ux-pro-max (or anthropic-skills:frontend-design), ui-ux-pro-max:design-system, dataviz, vercel:react-best-practices, Firecrawl:read-docs (MapLibre GL JS, TanStack Query, openapi-typescript)
```
Create frontend/ per docs/07-UI-SPEC.md "Design direction", "Information architecture" (routes as stubs) and "Data and state".

1) Use the design skill to produce a brief design direction (2–3 sentences), then tokens in src/styles/tokens.css (light and dark): colour, type scale, spacing, radius, elevation, and a privacy-state palette. Use the dataviz skill to choose and validate sequential and diverging palettes (run its validator, then paste the result).
2) Scaffold Vite + React + TS (strict), React Router, TanStack Query, Recharts and MapLibre GL JS. Read the current docs before wiring MapLibre (map init, GeoJSON source, fill/line layers, hover state, attribution).
3) `npm run gen:api` generates types from http://localhost:8000/api/v1/openapi.json. Write an api client wrapper with typed hooks.
4) App shell: header with nav, the permanent synthetic banner, a theme toggle, the "waking server" state for slow /health, an error boundary, and a <Figure> component (value, source label, optional ±CI tooltip).
5) ESLint rule or Vitest check: data views must not render raw numbers outside <Figure>.

Acceptance: `npm run lint && npm run typecheck && npm run test` green; `make web` shows the shell with all routes as stubs. Take a Playwright screenshot of the shell in both themes and save it to docs/screens/. Commit "feat(web): foundation, tokens, api client (07)".
```

---

## P11 · Frontend V1 screens
**Roles:** frontend engineer, data-viz designer · **Skills:** dataviz, ui-ux-pro-max:ui-ux-pro-max, superpowers:subagent-driven-development (optional: one subagent per screen, with you reviewing each)
```
Build these screens per docs/07-UI-SPEC.md: Overview (with the 4-step "How privacy works" explainer), Map explorer (presence, change, network availability, peak load; week slider; legend; tooltip with value ±CI95, release ID, merged flag; hatched merged units; "<20" grey), Flows (top-50 arcs plus a 47×47 matrix heatmap), Catalogue (table + manifest drawer + downloads), Trust (budget gauges, audit table, Verify chain), Economic (restricted lock + labelled preview), Report (printable synthetic edition) and About (facts from /meta/facts with their F-IDs; geoBoundaries CC BY 4.0 and OSM/OpenFreeMap attribution).

Rules: every number goes through <Figure>; every chart follows the dataviz skill (axis labels, units, colour-blind-safe palettes, accessible legends); empty, loading and error states for each view; keyboard navigation for the slider and map layers.

Acceptance: Vitest component tests for Figure, BudgetGauge and the matrix "<20" cells; Playwright smoke tests for each route (no console errors); screenshots of each screen in docs/screens/. Run /fact-check on frontend copy and fix any UNVERIFIED items. Commit "feat(web): V1 screens (07)".
```

---

## P12 · AI layer 1: calibration and forecasts with backtests
**Roles:** ML engineer, statistician · **Skills:** Firecrawl:read-docs (statsmodels ExponentialSmoothing, scikit-learn Ridge/LOO), superpowers:test-driven-development
```
Implement docs/04-AI-LAYER-SPEC.md §1 and §3 (mosaic.calibration + mosaic.ai.forecast + mosaic.ai.calibrate_ml). Inputs: DP releases + seed + geo ONLY (import-linter enforces this). Make target `make ai` (stage: calibrate, forecast).

- Calibration: pop_est per unit and county; a bias note per county (merged-share, urban share); ridge LOO R² and residuals; the mandatory honesty note text verbatim from 04 §3.
- Forecasts: seasonal-naive vs damped ETS per unit, rolling-origin backtests (6 folds, horizon 8), with model selection by MASE on backtest only; outputs and scorecard as specified. Every artefact records its source release_ids.
- Do not tune hyperparameters on the final evaluation folds. If fewer than 60% of units beat the baseline, report the figure honestly; do not hide it.

Tests first: no imports of mosaic.synth; output schemas; the scorecard keys; reproducibility (same inputs → same outputs); 80% interval coverage is computed correctly on a toy series.

Acceptance: `make ai` and `make verify` green. Paste the scorecard summary, LOO R² and artefact sizes. Commit "feat(ai): calibration and forecasts with backtests (04§1,3)".
```

---

## P13 · AI layer 2: anomaly alerts, evaluation, research tier
**Roles:** ML engineer · **Skills:** superpowers:test-driven-development, superpowers:systematic-debugging
```
Implement docs/04-AI-LAYER-SPEC.md §2 and §5.

- Robust-z anomalies on one-step-ahead residuals; min-population filter from config; grouping into events; type rules (displacement, surge, outage); alerts.json with release_ids and a plain-language explanation built only from the numbers in the artefact.
- alerts_eval.json: recall on the 4 injected events from config (event config is public; do NOT read raw truth) and false alerts per 10 weeks.
- Research tier: sample synthetic trips ∝ max(noisy_value, 0) from a chosen OD release; label the output as a derived product.
- API: /ai/alerts, /ai/forecast-scorecard, /ai/calibration, /research/synthetic-trips; fill the forecast fields in /presence/series.

Targets: recall 4/4, ≤ 3 false alerts per 10 weeks. If you miss them, use superpowers:systematic-debugging to diagnose using backtest folds only, and report what you changed and why. Never tune against the evaluation result directly.

Acceptance: `make ai && make verify` green; paste alerts_eval.json. Commit "feat(ai): alerts, eval, research tier (04§2,5)".
```

---

## P14 · AI layer 3: Ask Mosaic (retrieval-only, grounded, refuses safely)
**Roles:** LLM engineer, safety engineer · **Skills:** Firecrawl:read-docs (Ollama /api/chat format and JSON schema, /api/tags; rank-bm25), superpowers:test-driven-development, superpowers:verification-before-completion
```
Implement docs/04-AI-LAYER-SPEC.md §4 in full: corpus builder, BM25 index, policy layer, provider interface {ollama, extractive}, JSON-schema answers, the grounding validator, fallback logic, the /ai/ask endpoint with rate limiting, and audit events (store a hash of the question, not the text).

Docs-first: confirm the current Ollama chat request and response shape and the `format` (JSON schema) field. Confirm the configured model exists via /api/tags; if it doesn't, fail with a clear message telling me to run `ollama pull <model>`. Never silently switch models.

Write tests/ask_eval.yaml (30 items: 12 factual, 6 methodology, 4 forecasts and alerts, 8 must-refuse). Expected answers must be derived programmatically from the release files at test time, not typed by hand. Include the two golden-path questions from docs/07-UI-SPEC.md.

Tests first: the validator rejects a fabricated number, a correct number with the wrong citation, and a citation not among the retrieved docs; the policy refuses individual-level, law-enforcement, protest and raw-data requests; with Ollama unreachable, mode=extractive within 2 s; extractive answers contain only numbers from the docs.

Acceptance: `pytest -m "ask and not ollama"` ≥ 27/30 (paste it); with Ollama running, `pytest -m ollama` ≥ 27/30 (paste it, or state it was skipped and why). `make verify` green. Commit "feat(ai): Ask Mosaic, grounded retrieval-only (04§4)".
```

---

## P15 · Frontend V2: forecasts, alerts, Ask Mosaic
**Roles:** frontend engineer, conversation designer · **Skills:** dataviz, ui-ux-pro-max:ui-ux-pro-max
```
Build /forecasts and /ask per docs/07-UI-SPEC.md.

- Forecasts: unit picker (search by county or sub-county); series chart with observed (solid), forecast (dashed), 80% band, and the event weeks shaded; the scorecard card with plain-language interpretation; the alert feed, where clicking an alert highlights its units on a mini map and links to the Map explorer at that week.
- Ask Mosaic: suggested questions (including the golden-path pair); answer bubble with citation chips → /catalogue?id=…; a "grounded" badge; a mode badge (Local LLM / Extractive); a distinct refusal style that states the reason; a disclaimer line: "Answers come only from published synthetic releases."
- Every number goes through <Figure>; accessible live region for new answers.

Acceptance: Vitest tests for the citation chips and refusal rendering; a Playwright test for both golden-path Ask questions in extractive mode; screenshots in docs/screens/. Commit "feat(web): forecasts, alerts, Ask Mosaic (07)".
```

---

## P16 · Digital twin 1: county calibrations (×47) and the Mesa model
**Roles:** simulation modeller · **Skills:** Firecrawl:read-docs (Mesa 3.x: Model, Agent, AgentSet.shuffle_do, DataCollector, migration guide), superpowers:test-driven-development
```
Implement docs/05-TWIN-SPEC.md §1–2. Inputs: DP releases + calibration artefacts + geo ONLY.

Docs-first: read the Mesa stable docs and migration guide; confirm that schedulers are gone in 3.x and that agents are registered automatically; record the exact API in docs/adr/0008-mesa-api.md. Pin the Mesa version.

- `make twin` (stage: calibrate) writes data/artifacts/twin/{county_code}.json for all 47 counties (≤120 KB each), with the cohorts, kernels, release_ids and the drought-distribution method used (observed vs transfer assumption, flagged).
- mosaic.twin.model: CohortAgent and CountyTwin as specified; replications with seeded RNG; a DataCollector of weighted unit populations.
- /twin/counties and /twin/{county_code} endpoints (unit totals only, never cohort coordinates).

Tests first: 47 files exist and load; agent weights sum to the county estimate within 0.5%; determinism for a fixed seed; no import of mosaic.synth; size limits.

Acceptance: `make twin && make verify` green; paste a table of 5 counties (N agents, weight, drought method). Commit "feat(twin): county calibrations and Mesa model (05§1-2)".
```

---

## P17 · Digital twin 2: scenarios, guardrails, back-test, performance
**Roles:** simulation modeller, safety engineer, performance engineer · **Skills:** superpowers:test-driven-development, superpowers:systematic-debugging
```
Implement docs/05-TWIN-SPEC.md §3–6 and POST /twin/{county_code}/scenario plus GET /twin/backtest.

- The five scenario types exactly as tabled, with the input ranges validated by Pydantic. The response includes label, release_ids, calibrated_at, assumptions[] and bands (p5, p50, p95).
- Guardrails: prohibited types → 422 with the reason; outputs suppressed below min population; points outside the county → 422; an audit event per run.
- Back-test on the drought counties, calibrated only on pre-event releases; write backtest.json with Spearman ρ and band coverage. Do not tune on the test window. If the targets (ρ ≥ 0.6, coverage ≥ 70%) are missed, report it honestly with a hypothesis.
- Performance: pytest-benchmark each scenario on Turkana and Nairobi; assert ≤ 3 s and ≤ 150 MB locally; record the numbers in docs/perf.md. Optimise only with profiling evidence.

Acceptance: `make verify` green; paste the backtest.json summary and perf table. Run /privacy-review on the twin package. Commit "feat(twin): scenarios, guardrails, back-test (05§3-6)".
```

---

## P18 · Frontend V3: Twin Studio
**Roles:** product designer, frontend engineer · **Skills:** ui-ux-pro-max:ui-ux-pro-max, dataviz, vercel:react-best-practices
```
Build /twin per docs/07-UI-SPEC.md.

- County selector (all 47, searchable), then a county map with release units.
- Scenario tabs: Clinic placement (click to drop ≤3 pins, draggable; radius slider; Normal vs Drought toggle; a results table with p5–p95 bars; best-site highlight); Displacement (choose units on the map, severity, type; outflow Sankey or ranked bars with bands; week scrubber); Event surge; Road change (pick A and B on the map); Network capacity (ranked units over the 0.85 load).
- A permanent "Scenario, not prediction" label, an assumptions accordion, and a back-test card linking to /twin/backtest.
- A friendly 422 display for guardrail refusals; a loading state while a scenario runs.

Acceptance: a Playwright test of the golden-path twin flow (Turkana, 3 pins, compare conditions) passes; screenshots in docs/screens/. Commit "feat(web): Twin Studio (07, 05)".
```

---

## P19 · End-to-end QA, accessibility, review and hardening
**Roles:** QA engineer, independent reviewer · **Skills:** superpowers:requesting-code-review, superpowers:receiving-code-review, superpowers:systematic-debugging, vercel:verification, superpowers:verification-before-completion
```
1) Write e2e/golden.spec.ts covering the full golden demo path in docs/07-UI-SPEC.md (all 6 steps), plus axe accessibility scans on every route. `make e2e` starts the api and web and runs Playwright headless.
2) Run Lighthouse (mobile) on /, /map and /twin, and record the scores in docs/perf.md. Fix to the Gate 5 targets.
3) Run superpowers:requesting-code-review for the whole repo against CLAUDE.md, docs/10-GUARDRAILS.md and docs/08-TEST-PLAN.md. Then run /privacy-review and /fact-check. Triage every finding with superpowers:receiving-code-review (fix, or justify not fixing in docs/OPEN_QUESTIONS.md).
4) Run `make all` from a clean clone (rm -rf data/raw_synthetic data/releases data/artifacts; then make all) to prove reproducibility end to end.

Acceptance: `make verify && make e2e` green; paste the summary and the final checklist from docs/08-TEST-PLAN.md with every box either ticked or explained. Commit "test: e2e golden path, a11y, review fixes".
```

---

## P20 · Deploy: Render (API) and Vercel (web)
**Roles:** DevOps engineer · **Skills:** Firecrawl:read-docs (Render Blueprint render.yaml, Python version, free tier), vercel:deploy, vercel:env, vercel:deployments-cicd, vercel:vercel-cli
```
Follow docs/09-DEPLOYMENT.md.

1) Docs-first: verify every render.yaml key and the supported PYTHON_VERSION against current Render docs; correct the template in 09 where the docs differ, and note the change in an ADR.
2) Make sure the runtime install excludes the pipeline extra and that the API boots within 512 MB (simulate locally with `docker run --memory=512m` if Docker is available, or measure RSS).
3) Push to GitHub (ask me for the remote URL; never create one without asking). Create the Render service from the Blueprint. Have me paste MOSAIC_AUDIT_SIGNING_KEY into the Render dashboard myself; never print it in logs or commit it.
4) Deploy frontend/ to Vercel with the vercel skills; set VITE_API_BASE_URL; add an SPA rewrite in vercel.json; set MOSAIC_ALLOWED_ORIGINS on Render to the Vercel URL.
5) Smoke test: curl /api/v1/health (expect llm_mode=extractive), then `BASE_URL=<vercel url> npx playwright test e2e/golden.spec.ts` (allowing the cold start). Record the cold-start time in docs/perf.md.

Acceptance: both URLs work; paste the health output and the Playwright summary. Commit "chore(deploy): render + vercel".
```

---

## P21 · Final polish, README and handover
**Roles:** tech lead, technical writer · **Skills:** superpowers:finishing-a-development-branch, superpowers:verification-before-completion
```
1) Write README.md: what Mosaic is (one paragraph), "synthetic data only" disclaimer, architecture diagram (copy from docs/01), quickstart (make setup → make all → make api/make web), Ollama setup, deploy URLs, verified facts with their F-IDs, limitations, licences and attributions (geoBoundaries CC BY 4.0, OSM/OpenFreeMap).
2) Rehearse docs/11-DEMO-SCRIPT.md against the deployed app and the local Ollama instance; fix any step that takes more than its time box; add screenshots.
3) Final `make verify && make e2e`; update docs/PLAN.md so every row is done with evidence.
4) Use superpowers:finishing-a-development-branch to tag v1.0.0-demo.

Acceptance: paste the final verification output and the tag. Summarise what is real (architecture, code, verified facts) versus synthetic (all data and outputs).
```

---

## Utility prompts (use whenever needed)

### U1 · Debug anything
```
Use superpowers:systematic-debugging. Symptom: <paste error/output>. Reproduce it first with the smallest command, form one hypothesis at a time, and verify each hypothesis with evidence before changing code. Do not change the spec or config to make a test pass without asking me. Show the root cause, the fix, and `make verify` output.
```

### U2 · Resume after a break or a new session
```
/resume
```

### U3 · Hallucination audit (run after P11, P15, P18 and before deploy)
```
Audit the repo for hallucination risks: (1) run /fact-check; (2) list every external API call and confirm it is covered by a docs-first ADR note and a smoke test; (3) list every hard-coded number in mosaic/ and frontend/src that is not from config/mosaic.yaml, a release file or VERIFIED_FACTS; (4) list any file, env var, endpoint or CLI flag referenced in code or docs that does not exist. Output a table with a fix for each item, then fix them after I say "go".
```

### U4 · Scope change request
```
I want to change: <describe>. Before coding, use superpowers:brainstorming to assess the impact on the privacy boundaries (CLAUDE.md §4), the DP budget (02), the specs, the tests and the deploy size. Propose spec edits as a diff to docs/ and an ADR. Wait for my approval.
```
