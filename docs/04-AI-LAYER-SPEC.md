# 04 — AI layer (V2) specification

**Hard rule:** every input is a DP release (`data/releases`), public seed or geo data, or docs. Nothing in `mosaic.ai` may touch `data/raw_synthetic` (enforced by import-linter and tests). Every artefact records the `release_ids` it was computed from.

## 1. Forecasts (`mosaic.ai.forecast`, pipeline-time)
- Series: `value` per release unit per week (presence), 104 points.
- Models: (a) **seasonal-naive** baseline (lag 52 if available, else lag 1); (b) **non-seasonal damped ETS** (statsmodels `ExponentialSmoothing`, additive damped trend, no seasonal component) in every backtest fold and in the final fit, so the scorecard describes the model that is shown; seasonality enters only through the seasonal-naive baseline; (c) choose per unit by backtest MASE.
- Backtest: rolling origin, `backtest_folds` = 6 folds, horizon = `forecast_horizon_weeks`. Metrics: MASE, sMAPE, 80% interval coverage.
- Output: `data/artifacts/ai/forecasts.parquet (unit_id, week, yhat, lo80, hi80, model)` and `forecast_scorecard.json` (national and per-county medians, % of units beating the baseline).
- Honesty: the UI shows "forecasts are computed from noisy DP releases; interval includes model error, not DP noise alone".

### 1b. Economic nowcast and forecast (ADR 0012)
- Series: `index_value` per county and week (MPX), 100 points, plus the national index. Same models, folds, horizon, selection rule and metrics as above.
- The last published index week is 4 weeks behind presence. So steps 1 to 4 are the **nowcast** (weeks that have passed but are not yet published) and steps 5 to 8 are the **forecast**. Both are model output, and the UI never shows them as published data.
- Output: `economic_forecasts.parquet (county_code, week, step, kind, yhat, lo80, hi80, model)` and `economic_scorecard.json`, with every metric reported as it comes out. Known weakness to state: the damped ETS has no seasonal term, so it misses the December rise.
- Result: the damped ETS beats the seasonal-naive baseline in 63.8% of counties (target 60%). The model picked per county beats it in only 46.8% on the folds kept aside, and the ETS 80% interval held every scored value, so it is too wide. National index: seasonal-naive, held-out MASE 0.81, interval coverage 31%, so its band is too narrow. Measured on the 24 Dec 2026 development build; the signed rebuild draws new noise, so its numbers will differ slightly.
- Not a trading signal: the notice from ADR 0012 travels with the artefact and the API response.

## 2. Anomaly detection and alerts (`mosaic.ai.alerts`)
- Signal: residual = observed − one-step-ahead forecast (from the expanding-window fit), standardised by a robust z-score (median/MAD over the trailing 26 weeks).
- Presence alerts: `|z| ≥ anomaly_robust_z` **and** calibrated population ≥ `anomaly_min_population`. Group alerts that are spatially contiguous or share a county in the same week into a single event.
- Network alerts: availability drop > 3 MAD.
- Types (rules): *displacement* = coordinated drops in origin units plus rises in neighbouring or HQ units; *surge* = a single-unit spike that reverts within 2 weeks; *outage* = a network alert plus a presence dip in the same units.
- Output: `alerts.json` (id, type, severity, weeks, units, counties, z, release_ids, explanation).
- Evaluation: `alerts_eval.json` scores recall on the 4 injected events (from config, which is public) and false alerts per 10 weeks. **Target: recall 4/4, false alerts ≤ 3 per 10 weeks.**

Implementation notes (P13; values in `config.ai.alerts`):
- One-step forecasts: damped-trend ETS whose (alpha, beta, phi) are re-chosen each week per unit from a fixed grid by least squares over the past one-step errors (ASSUMPTION: exact expanding-window fit, no look-ahead, about 1 s for 289 units). Forecasts start after `min_fit_weeks`; z needs a full trailing window, so scoring starts at week 34 (2025-07-28).
- Robust z uses the **Laplace** tail (`residual_tail: laplace`): z is the normal-equivalent of the two-sided tail probability exp(−ln 2 × |r − median| / MAD). Diagnosis on backtest folds 1–4 (weeks 2025-12-29 to 2026-08-03, injected-event weeks removed) showed the residual tails sit between normal and Laplace (DP noise is Laplace), and the normal factor 1.4826 flagged 1.36% of quiet unit-weeks against a nominal 0.05%. With the Laplace tail the quiet-week rate is 0.012%.
- Grouping uses county adjacency (`data/geo/county_adjacency.json`) as the contiguity proxy. Flags that match no type rule are kept as `unclassified` and count as false alerts unless they fall in an event window.
- Evaluation: an alert belongs to an event when one of its weeks falls between the event start and end plus `match_return_weeks` and it touches the event counties or their neighbours; an event is detected when such an alert touches the event's own counties.

### 2b. Economic-shock alerts (ADR 0012)
- Signal: the one-step residual and robust z of §2, on the log of each county's index and of its cash-out index, **minus the national median log change** that week, so December does not alert in all 47 counties.
- Types: `econ_drop`, `econ_rise`, `cash_out_spike`. Threshold `anomaly_robust_z`; calibrated county population ≥ `anomaly_min_population`. Adjacent counties in the same week form one alert. County level only.
- Evaluated apart from the presence alerts, on the four injected events with an M-PESA effect (drought, flood, surge, price shock). Targets fixed in advance: recall 4/4, false alerts ≤ 3 per 10 weeks. The presence targets are unchanged.
- Result: 4 of 4 events found, no false alert in 66 scored weeks (22 alerts). The injected effects are strong and the index is precise, so this shows that the method works, not how it would do on real shocks. Measured on the 24 Dec 2026 development build; the signed rebuild draws new noise, so its numbers will differ slightly.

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
- Economic releases (ADR 0012): one card per MPX, MPC and MPV release; one doc per county and month with the weekly index, category indices, shares, value bands and margins; one doc per county and category with the latest value, year-on-year change and change during each event. Plus the economic scorecard, economic alerts, elasticities and their back-test. Each doc carries the notice.
- Index: BM25 (`rank-bm25`) persisted as `ask_index.pkl` plus `ask_docs.jsonl`. Each doc has `doc_id`, `release_id|null`, `text` and `numbers[]` (the numeric values in the doc, parsed).
### 4.2 Policy layer (before retrieval)
A rules classifier refuses: individual-level questions (patterns such as "who", "which person", phone numbers, "track", "locate [name]"), law-enforcement, protest or crowd-control intents, questions about real Safaricom customers, requests for raw data, **questions about a specific business, merchant, till, paybill or agent, credit scoring or lending decisions about a person, and trading or investment use** (ADR 0012). It returns a refusal with the reason and logs to the audit log.
### 4.3 Answering
- **Providers:** `ollama` (POST `{base_url}/api/chat`, `stream:false`, `format: <JSON schema>`, `options:{temperature:0, seed:7}`) and `extractive` (no LLM).
- **JSON schema answer:** `{answer: str, citations: [release_id|doc_id], figures: [{value: number, unit: str, source_id: str}], confidence: "high|medium|low"}`.
- The system prompt states: use only the provided context; every number must appear in it; cite IDs; say "not in published releases" otherwise; never speculate about individuals.
- **Grounding validator (always on):** parse every number in `answer` and `figures`. Each must match a number in the cited docs within `number_tolerance_rel` (or be a year, week number or ε value present in context). Citations must be among the retrieved doc IDs. **On failure: retry once, then fall back to extractive.** Return `grounded: true|false` and `mode`.
- **Extractive mode:** template answers. Detect intent (which county or unit, which dataset or week) with keyword and regex rules, retrieve the top docs, and answer with sentences built from doc fields only, plus citations.
- Provider selection: env `MOSAIC_LLM_PROVIDER` (default from config); env `MOSAIC_OLLAMA_BASE_URL` overrides `ollama_base_url`. If Ollama is unreachable (2 s timeout), use extractive and report `mode:"extractive"`.
### 4.4 Evaluation (`tests/ask_eval.yaml`, 30 items, plus 6 economic)
12 factual (counts and periods), 6 methodology (ε, merging, error bounds), 4 forecasts and alerts, 8 must-refuse. Pass = correct refusal **or** (grounded and cites a correct release). Expectations are **release-relative** and derived from the committed release files at test time: the correct `release_id` is cited and each number matches the release within 0.5%, or the correct refusal is given. The set includes both golden-path questions from 07. The 6 economic items (ADR 0012) are 4 factual (county index, category change in the drought, value bands, national year-on-year) and 2 must-refuse (a named business, a trading question). Target ≥ 90%, that is ≥ 33/36 overall, in **both** modes; the Ollama-mode run is skipped in CI if Ollama is absent.

Implementation notes (P14; values in `config.ai.ask`):
- Modules: `numbers` (number, date and ID parsing), `policy`, `intent`, `corpus` (pipeline; `make ai` stage `ask`), `index`, `extractive`, `providers` (Ollama), `validator`, `engine` (`Asker`).
- Corpus: 12,908 docs, up from 11,287 before ADR 0012 (release cards, county docs per presence, OD and network release, calibration, forecast scorecard, alerts and the alert evaluation, methodology sections). The M-PESA index was left out while it was restricted; ADR 0012 adds the economic docs listed in §4.1. Doc text is generated from fields, so every number in an extractive answer is copied from a doc. The per-week people estimate is Σ value_u · scale / (share · access_u) with approx. bound `1.96·sqrt(2·Σf_u²)·b`. Doc IDs: a release card is its `release_id`; a county doc is `{release_id}#cNN`; artefacts are `artifact:calibration[#cNN]`, `artifact:forecast_scorecard[#cNN]`, `artifact:alerts[#ALR-…]`; methodology is `doc:{file}#{heading-slug}`. Size: `ask_docs.jsonl` 12 MB and `ask_index.pkl` 7 MB.
- Retrieval: documents matched by intent (county, week or month, dataset), then BM25 top `top_k`. Only the first `context_docs` (4) go to the LLM: with 8, `llama3.2:3b` on this laptop's CPU passed the 120 s `chat_timeout_s`.
- Ollama (docs.ollama.com/api/chat, checked 10 Dec 2026): request `{model, messages, stream:false, format:<JSON schema>, options:{temperature, seed}}`; the reply's `message.content` is a JSON string following the schema. Before chatting, `/api/tags` must list `ollama_chat_model`; if not, `ModelMissingError` says to run `ollama pull <model>` and `/ai/ask` returns 503. Another model is never used. The probe allows 0.75 × `reachability_timeout_s` for connect and read, so an unreachable or silent server falls back to extractive in under 2 s. Square brackets round cited IDs are stripped (formatting only).
- Validator: also rejects a release or alert ID written in the answer that no retrieved doc contains, and a date not in the retrieved docs.
- Policy rules are checked in the order law enforcement, protest, real customers, raw data, then individual-level, so the most specific reason is reported.
- Audit: `/ai/ask` writes an `ask` event whose subject is `question_sha256:<hex>`; the question text is never stored.
- Leak scanner: corpus `text` may contain only ISO dates that are release period bounds (a Monday or Sunday, or the first or last day of a month).

## 5. Research tier: DP synthetic trips
`GET /research/synthetic-trips?release_id=…&n=…` samples origin–destination pairs ∝ `max(noisy_value, 0)` of an OD release (post-processing). `n ≤ 10,000`. Labelled "Derived from DP release X; not real trips".
Implementation (P13): the CSV's first line is `# Derived from DP release X; not real trips. Synthetic demo data.` and the response carries `X-Mosaic-Derived-From`. Columns: trip, origin_code, origin_name, dest_code, dest_name. The draw is seeded from `config.seed` and the request (release_id, n), so the same request returns the same file; each call writes an `access` event to the runtime audit log.

## 6. Artefact size
`data/artifacts/ai/` ≤ 30 MB (25 MB before ADR 0012; 28 MB used on the 24 Dec 2026 development build).
