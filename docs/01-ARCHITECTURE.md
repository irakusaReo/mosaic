# 01 — Architecture

## Data flow (one direction only)
```
                     PUBLIC INPUTS                         SYNTHETIC "RAW" (gitignored)
 data/seed/kenya_counties_2019.csv ─┐            ┌──────────────────────────────────────┐
 geoBoundaries ADM1/ADM2 ──► mosaic.geo ──► data/geo ──► mosaic.synth ──► data/raw_synthetic/
                                    │                     │  sims.parquet (home unit, attrs)
                                    │                     │  weekly_presence_truth.parquet
                                    │                     │  weekly_moves_truth.parquet
                                    │                     │  mpesa_weekly_truth.parquet
                                    │                     │  network_sites_weekly.parquet
                                    │                     └──────────────┬───────────────────────┘
                                    │                                    │  (ONLY reader)
                                    ▼                                    ▼
                          public expectations ──► mosaic.releases ──uses──► mosaic.dp (OpenDP, ledger)
                                                         │
                                                         ▼
                         data/releases/  (DP tables + manifests + budget_ledger.json + audit.log.jsonl)
                                                         │
                     ┌───────────────────────────────────┼────────────────────────────────┐
                     ▼                                   ▼                                ▼
             mosaic.calibration                    mosaic.ai (V2)                   mosaic.twin (V3)
             (census + releases)          forecasts · alerts · Ask index       county calibrations · scenarios
                     └──────────────► data/artifacts/ ◄──────────────────────────────────┘
                                                         │
                                                         ▼
                                     mosaic.api (FastAPI, read-only + scenario runs)
                                                         │  JSON / files
                                                         ▼
                                          frontend (React, Vercel)  ◄── Ollama (local only)
```

## Module responsibilities
| Module | Responsibility | May read | May NOT read |
|---|---|---|---|
| `mosaic.config` | Load and validate `config/mosaic.yaml` (Pydantic) | config | n/a |
| `mosaic.geo` | Download boundaries, normalise names, join the census, assign ADM2→ADM1, compute areas and density, define merged units | seed, geo | raw_synthetic |
| `mosaic.synth` | Generate the synthetic world deterministically | geo, seed, config | releases, artifacts |
| `mosaic.dp` | Mechanisms, contribution bounding, sensitivity, budget ledger, error bounds | (pure functions) | files |
| `mosaic.releases` | Build the release catalogue: aggregate truth → bound → DP → post-process → write files and manifests | raw_synthetic, geo | n/a |
| `mosaic.audit` | Hash-chained, Ed25519-signed JSONL log; verify | releases/audit | raw_synthetic |
| `mosaic.calibration` | SIM count → population estimates, bias notes, census validation | releases, seed, geo | raw_synthetic |
| `mosaic.ai` | Forecasts, backtests, anomalies, ML calibration, Ask index and answerer, DP-synthetic trips | releases, artifacts, docs | raw_synthetic |
| `mosaic.twin` | Agent generation from releases, Mesa model, scenarios, back-test | releases, artifacts, geo | raw_synthetic |
| `mosaic.api` | FastAPI routes; serve files; run scenarios; Ask endpoint; audit access | releases, artifacts, geo | raw_synthetic |

`mosaic.geo`, `mosaic.audit` and `mosaic.releases` are also forbidden from importing `mosaic.synth`; `mosaic.releases` reads the raw files, never the module. Enforcement lives in `.importlinter` (forbidden-import contracts) and `tests/test_boundaries.py`, which uses static grep for the string `raw_synthetic` outside the allowed modules.

## Runtime footprint (Render free: 512 MB RAM, fractional CPU)
- The API loads only metadata at startup and memory-maps Parquet on demand (LRU cache, ≤ 150 MB).
- Runtime dependencies: fastapi, uvicorn, pydantic, pandas, pyarrow, numpy, mesa, rank-bm25, httpx, cryptography, pyyaml. **Not** geopandas, statsmodels or opendp; these are pipeline-only extras (`uv sync --extra pipeline`).
- Twin scenarios: ≤ 1,200 agents per county, 10 replications, 8 weekly steps, vectorised inside agents. Budget: ≤ 3 s locally, ≤ 15 s on Render.

## Key decisions (see docs/adr/)
ADR-001 synthetic data only · ADR-002 publish-once DP with OpenDP · ADR-003 signed hash-chain log instead of blockchain · ADR-004 Ollama plus extractive fallback · ADR-005 Mesa twin seeded only from DP outputs · ADR-006 pipeline/runtime split for Render's 512 MB
