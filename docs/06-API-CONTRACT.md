# 06 — API contract (FastAPI, `mosaic.api`)

Base path `/api/v1`. JSON responses unless a file is requested. The OpenAPI spec is generated at `/api/v1/openapi.json` and is the source for the frontend types. **No endpoint accepts arbitrary queries over data.**

Every JSON response includes the header `X-Mosaic-Synthetic: true` and the body field `meta: {synthetic: true, generated_at, release_ids?: []}`.

| Method & path | Purpose | Notes |
|---|---|---|
| GET `/health` | liveness | `{status, version, llm_mode}` |
| GET `/meta/facts` | VERIFIED_FACTS as JSON | used for the About page |
| GET `/geo/counties` | ADM1 GeoJSON (simplified) | cache 1 day |
| GET `/geo/units` | release units GeoJSON | merged units flagged |
| GET `/releases?dataset=&from=&to=&page=` | catalogue list | manifest summaries |
| GET `/releases/{release_id}` | manifest + preview rows (≤ 200) | 404 if unknown |
| GET `/releases/{release_id}/download?format=csv\|parquet` | file download | `Content-Disposition`; SHA-256 header |
| GET `/presence?week=YYYY-MM-DD` | the release for that week as unit rows | resolves to its release_id |
| GET `/presence/series?unit_id=` | weekly series + forecast + interval | AI artefact join |
| GET `/od?month=YYYY-MM&top=50` | top flows + matrix | |
| GET `/network?week=` | network KPIs by unit | |
| GET `/mpesa?preview=true` | 403 unless `preview=true`; then the lagged synthetic index with a `restricted` flag | |
| GET `/privacy/budget` | ledger summary by dataset and year | |
| GET `/privacy/audit?limit=&offset=` | audit entries (committed + runtime) | |
| POST `/privacy/audit/verify` | verify the hash chain and signatures | `{ok, checked, first_bad_seq?}` |
| GET `/ai/forecast-scorecard` | backtest metrics | |
| GET `/ai/alerts?from=&to=&type=` | alerts list | |
| GET `/ai/calibration` | county estimates + validation + honesty note | |
| POST `/ai/ask` | `{question}` → `{answer, citations, figures, grounded, mode, refused, refusal_reason}` | rate limit 20/min/IP; question ≤ 500 chars |
| GET `/research/synthetic-trips?release_id=&n=` | CSV | n ≤ 10,000 |
| GET `/twin/counties` | list of 47 with calibration status | |
| GET `/twin/{county_code}` | cohort summary (unit totals, not cohorts), kernels meta | |
| POST `/twin/{county_code}/scenario` | `{type, params}` → result per 05 §3 | 422 on prohibited or invalid input; timeout 20 s |
| GET `/twin/backtest` | back-test report | |
| GET `/report/national` | data for the public report page | |

Errors: RFC 7807 problem+json (`type, title, status, detail`).
CORS: allow `http://localhost:5173` and `MOSAIC_ALLOWED_ORIGINS` (comma-separated, set to the Vercel URL).
Security: no auth (demo). Simple in-memory per-IP rate limit on `/ai/ask` and `/twin/*/scenario`. Request bodies are capped at 16 KB.
