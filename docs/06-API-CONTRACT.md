# 06 — API contract (FastAPI, `mosaic.api`)

Base path `/api/v1`. JSON responses unless a file is requested. The OpenAPI spec is generated at `/api/v1/openapi.json` and is the source for the frontend types. **No endpoint accepts arbitrary queries over data.**

Every JSON response includes the header `X-Mosaic-Synthetic: true` and the body field `meta: {synthetic: true, generated_at, release_ids?: []}`.

| Method & path | Purpose | Notes |
|---|---|---|
| GET `/health` | liveness | `{status, version, llm_mode}` |
| GET `/meta/facts` | VERIFIED_FACTS as JSON | used for the About page |
| GET `/geo/counties` | ADM1 GeoJSON (simplified) | cache 1 day |
| GET `/geo/units` | release units GeoJSON | merged units flagged |
| GET `/geo/bboxes` | county and release-unit bounding boxes `[west, south, east, north]` plus `national` | built by `mosaic geo bboxes` (also in `make geo`) from the full-detail geometry, rounded outwards; geometry metadata only, no release values; cache 1 day |
| GET `/releases?dataset=&from=&to=&page=` | catalogue list | manifest summaries |
| GET `/releases/{release_id}` | manifest + preview rows (≤ 200) | 404 if unknown |
| GET `/releases/{release_id}/download?format=csv\|parquet` | file download | `Content-Disposition`; SHA-256 header |
| GET `/presence?week=YYYY-MM-DD` | the release for that week as unit rows | resolves to its release_id |
| GET `/presence/series?unit_id=` | weekly series + forecast + interval | AI artefact join |
| GET `/od?month=YYYY-MM&top=50` | top flows + matrix | |
| GET `/network?week=` | network KPIs by unit | |
| GET `/mpesa` | weekly index by county plus the national index, with year-on-year and vs-baseline change, margins and release IDs | no gate (ADR 0012); `notice` and `lag_weeks` in the body |
| GET `/mpesa/categories?county_code=` | weekly index and share by category for one county, or national when omitted | same `notice` |
| GET `/mpesa/value-bands?county_code=` | monthly share of transactions by value band | same `notice` |
| GET `/mpesa/events` | injected events for the chart overlays (type, counties, weeks) | from public config, labelled synthetic |
| GET `/mpesa/forecast?county_code=` | nowcast (steps 1–4) and forecast (5–8) with 80% interval, plus the scorecard row | 04 §1b |
| GET `/twin/economic` | elasticities with uncertainty, and the economic back-test | 05 §1b, §5 |
| GET `/privacy/budget` | ledger summary by dataset and year | |
| GET `/privacy/audit?limit=&offset=` | audit entries (committed + runtime) | |
| POST `/privacy/audit/verify` | verify the hash chain and signatures | `{ok, checked, first_bad_seq?}` |
| GET `/ai/forecast-scorecard` | backtest metrics | |
| GET `/ai/alerts?from=&to=&type=` | alerts list | types include `econ_drop`, `econ_rise`, `cash_out_spike` (04 §2b) |
| GET `/ai/calibration` | county estimates + validation + honesty note | |
| POST `/ai/ask` | `{question}` → `{answer, citations, figures, grounded, mode, refused, refusal_reason}` | rate limit 20/min/IP; question ≤ 500 chars |
| GET `/research/synthetic-trips?release_id=&n=` | CSV | n ≤ 10,000 |
| GET `/twin/counties` | list of 47 with calibration status | |
| GET `/twin/{county_code}` | cohort summary (unit totals, not cohorts), kernels meta | |
| POST `/twin/{county_code}/scenario` | `{type, params}` → result per 05 §3, typed in OpenAPI as a union discriminated by `type` (`FacilityResult`, `DisplacementResult`, `SurgeResult`, `RoadResult`, `NetworkResult`, `EconomicShockResult`; the first three gain an `economic` block); displacement's drought or flood is `displacement_type` | 422 on prohibited or invalid input; timeout 20 s |
| GET `/twin/backtest` | back-test report | |
| GET `/report/national` | data for the public report page | |

Errors: RFC 7807 problem+json (`type, title, status, detail`).
CORS: allow `http://localhost:5173` and `MOSAIC_ALLOWED_ORIGINS` (comma-separated, set to the Vercel URL).
Security: no auth (demo). Simple in-memory per-IP rate limit on `/ai/ask` and `/twin/*/scenario`. Request bodies are capped at 16 KB.

## Implementation notes (P09, V1 subset)
- App factory: `mosaic.api.main.create_app(settings)`; `app` is built at import for `uvicorn mosaic.api.main:app`. Settings come from `MOSAIC_ALLOWED_ORIGINS`, `MOSAIC_LLM_PROVIDER`, `MOSAIC_DATA_DIR`, `MOSAIC_RUNTIME_AUDIT_PATH` and `MOSAIC_AUDIT_SIGNING_KEY`. Tunables are under `config.api`.
- The API may import `mosaic.audit`, `mosaic.config` and (from P14) `mosaic.ai.ask` for retrieval over committed artefacts; the import-linter contract `api-serves-files-only` forbids `mosaic.dp` and `mosaic.releases`.
- Meta: problem+json errors and GeoJSON responses also carry `meta` (GeoJSON as a foreign member). The `X-Mosaic-Synthetic: true` header is on every response, including files and errors.
- `/health` also reports `audit_signing` (whether runtime audit events can be signed).
- `/releases/{id}` and `/download` serve M-PESA releases like any other (ADR 0012 removed the 403 and the `preview` parameter). Downloads send `X-Content-SHA256` (the manifest hash) and write a signed `access` event to the runtime log; `POST /privacy/audit/verify` writes a `verify` event after checking.
- `/presence?week=` and `/network?week=` accept any day; it resolves to the release whose week contains it. `/od?month=YYYY-MM&top=` takes `top` from 1 to `config.api.od_top_max` (default `od_top_default`); the matrix diagonal is null.
- `/mpesa` is columnar: `periods` (week start and release ID, 100 of them), then `national` and one entry per county in `counties`, each with lists `index_value`, `yoy_pct` and `yoy_ci95` aligned with `periods`, and one `ci95_halfwidth`. About 92 KB before gzip. The categories, value bands and forecast endpoints take `county_code` (0 or omitted = Kenya) and use the same `periods`.
- `/presence/series`: `forecast` (week, yhat, model) and `interval` (week, lo80, hi80) come from `data/artifacts/ai/forecasts.parquet`, with `forecast_note` (the 04 §1 honesty text); they are null only if the AI artefacts are missing.
- `/ai/alerts`, `/ai/forecast-scorecard` and `/ai/calibration` serve the committed artefacts (503 if not built). `/ai/alerts` filters by `from`/`to` (week overlap) and `type`; `meta.release_ids` lists the releases behind the alerts returned.
- `POST /ai/ask` (P14): the body is `{question}` with 1 to `config.ai.ask.max_question_chars` characters (422 otherwise). In-memory sliding window of `rate_limit_per_minute` per client IP (429). The response adds `confidence` and `meta` (release IDs cited). 503 if the configured Ollama model is not installed. `MOSAIC_OLLAMA_BASE_URL` overrides the base URL. The audit event stores only the SHA-256 of the question.
- `/research/synthetic-trips?release_id=&n=` (P13): CSV, od_monthly releases only (400 otherwise), `1 ≤ n ≤ config.api.research_trips_max`.
- `/report/national` (ASSUMPTION; the contract only says "data for the public report page"): latest presence week totals by county, the top 10 OD flows of the latest month, national network means for the latest week, and the budget by dataset and year.
- The OpenAPI snapshot is in `tests/snapshots/openapi.json`; regenerate it with `UPDATE_SNAPSHOTS=1 uv run pytest tests/api`.
