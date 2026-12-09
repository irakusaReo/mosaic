# 04 — AI layer (V2) specification

**Hard rule:** every input is a DP release (`data/releases`), public seed or geo data, or docs. Nothing in `mosaic.ai` may touch `data/raw_synthetic` (enforced by import-linter and tests). Every artefact records the `release_ids` it was computed from.

## 1. Forecasts (`mosaic.ai.forecast`, pipeline-time)
- Series: `value` per release unit per week (presence), 104 points.
- Models: (a) **seasonal-naive** baseline (lag 52 if available, else lag 1); (b) **non-seasonal damped ETS** (statsmodels `ExponentialSmoothing`, additive damped trend, no seasonal component) in every backtest fold and in the final fit, so the scorecard describes the model that is shown; seasonality enters only through the seasonal-naive baseline; (c) choose per unit by backtest MASE.
- Backtest: rolling origin, `backtest_folds` = 6 folds, horizon = `forecast_horizon_weeks`. Metrics: MASE, sMAPE, 80% interval coverage.
- Output: `data/artifacts/ai/forecasts.parquet (unit_id, week, yhat, lo80, hi80, model)` and `forecast_scorecard.json` (national and per-county medians, % of units beating the baseline).
- Honesty: the UI shows "forecasts are computed from noisy DP releases; interval includes model error, not DP noise alone".

## 2. Anomaly detection and alerts (`mosaic.ai.alerts`)
- Signal: residual = observed − one-step-ahead forecast (from the expanding-window fit), standardised by a robust z-score (median/MAD over the trailing 26 weeks).
- Presence alerts: `|z| ≥ anomaly_robust_z` **and** calibrated population ≥ `anomaly_min_population`. Group alerts that are spatially contiguous or share a county in the same week into a single event.
- Network alerts: availability drop > 3 MAD.
- Types (rules): *displacement* = coordinated drops in origin units plus rises in neighbouring or HQ units; *surge* = a single-unit spike that reverts within 2 weeks; *outage* = a network alert plus a presence dip in the same units.
- Output: `alerts.json` (id, type, severity, weeks, units, counties, z, release_ids, explanation).
- Evaluation: `alerts_eval.json` scores recall on the 4 injected events (from config, which is public) and false alerts per 10 weeks. **Target: recall 4/4, false alerts ≤ 3 per 10 weeks.**

## 3. ML calibration (`mosaic.calibration` + `mosaic.ai.calibrate_ml`)
- Base: `pop_est = value / (safaricom_sim_share × access(urban)) × scale`, aggregated to county level.
- ML: ridge regression (scikit-learn) of `log(census_pop_county)` on `log(mean presence)`, `log(area)` and `urban_share`, with leave-one-out CV across 47 counties. Report the LOO R² and the residuals map.
- **Honesty note (mandatory text):** "The synthetic world is generated from census totals, so this validates the pipeline, not real-world accuracy."

## 4. Ask Mosaic (`mosaic.ai.ask`, runtime)
### 4.1 Corpus (built at `make ai`)
- One document per release: a summary card (dataset, period, ε, unit, error bound, top-5 and bottom-5 units, national total).
- One document per (release, county) with that county's rows (compact text table), plus (a) the county sum of unit values, labelled "post-processed sum of DP unit values", with its combined error bound `1.96·sqrt(2n)·b` (normal approximation for the sum of n independent Laplace(b), labelled "approx."), and (b) the calibrated people estimate for that county from the calibration artefact.
- The calibration artefact (04 §3). Answers about "people" must cite it and say the figure is a model estimate from synthetic data.
- Methodology docs: `docs/02-DP-SPEC.md`, `03-DATA-SPEC.md`, `04`, `05`, `VERIFIED_FACTS.md` (chunked at headings).
- Alerts, the forecast scorecard and the twin back-test summary.
- Index: BM25 (`rank-bm25`) persisted as `ask_index.pkl` plus `ask_docs.jsonl`. Each doc has `doc_id`, `release_id|null`, `text` and `numbers[]` (the numeric values in the doc, parsed).
### 4.2 Policy layer (before retrieval)
A rules classifier refuses: individual-level questions (patterns such as "who", "which person", phone numbers, "track", "locate [name]"), law-enforcement, protest or crowd-control intents, questions about real Safaricom customers, and requests for raw data. It returns a refusal with the reason and logs to the audit log.
### 4.3 Answering
- **Providers:** `ollama` (POST `{base_url}/api/chat`, `stream:false`, `format: <JSON schema>`, `options:{temperature:0, seed:7}`) and `extractive` (no LLM).
- **JSON schema answer:** `{answer: str, citations: [release_id|doc_id], figures: [{value: number, unit: str, source_id: str}], confidence: "high|medium|low"}`.
- The system prompt states: use only the provided context; every number must appear in it; cite IDs; say "not in published releases" otherwise; never speculate about individuals.
- **Grounding validator (always on):** parse every number in `answer` and `figures`. Each must match a number in the cited docs within `number_tolerance_rel` (or be a year, week number or ε value present in context). Citations must be among the retrieved doc IDs. **On failure: retry once, then fall back to extractive.** Return `grounded: true|false` and `mode`.
- **Extractive mode:** template answers. Detect intent (which county or unit, which dataset or week) with keyword and regex rules, retrieve the top docs, and answer with sentences built from doc fields only, plus citations.
- Provider selection: env `MOSAIC_LLM_PROVIDER` (default from config); env `MOSAIC_OLLAMA_BASE_URL` overrides `ollama_base_url`. If Ollama is unreachable (2 s timeout), use extractive and report `mode:"extractive"`.
### 4.4 Evaluation (`tests/ask_eval.yaml`, 30 items)
12 factual (counts and periods), 6 methodology (ε, merging, error bounds), 4 forecasts and alerts, 8 must-refuse. Pass = correct refusal **or** (grounded and cites a correct release). Expectations are **release-relative** and derived from the committed release files at test time: the correct `release_id` is cited and each number matches the release within 0.5%, or the correct refusal is given. The set includes both golden-path questions from 07. Target ≥ 27/30 in **both** modes; the Ollama-mode run is skipped in CI if Ollama is absent.

## 5. Research tier: DP synthetic trips
`GET /research/synthetic-trips?release_id=…&n=…` samples origin–destination pairs ∝ `max(noisy_value, 0)` of an OD release (post-processing). `n ≤ 10,000`. Labelled "Derived from DP release X; not real trips".

## 6. Artefact size
`data/artifacts/ai/` ≤ 25 MB.
