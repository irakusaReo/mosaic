# CLAUDE.md: Mosaic (privacy-safe population and network insights demo)

Read this file at the start of every session. It is the operating manual for this repo.
Specs live in `docs/`. Tunable numbers live in `config/mosaic.yaml`. Real-world facts live in `docs/VERIFIED_FACTS.md`.

## 1. What we are building
A **demo** of Mosaic for Safaricom's Hack World Cup. It runs on **synthetic data only** for all 47 Kenyan counties:
- **V1**: differentially private, publish-once releases (presence, OD flows, network KPIs, and lagged M-PESA indicators, ADR 0012), a catalogue, a trust and audit ledger, and a map.
- **V2 (AI layer)**: forecasts with backtests, anomaly alerts, ML calibration, and **Ask Mosaic** (retrieval-only Q&A with citations).
- **V3 (digital twin)**: a Mesa agent-based twin for each county, with a scenario library and uncertainty bands.
Full brief: `docs/MOSAIC_BRIEF.md`.

## 2. Stack (do not change without an ADR in docs/adr/)
- Python 3.12, managed with **uv**. Backend: **FastAPI** plus Pydantic v2. Data: pandas plus pyarrow (Parquet); geopandas and shapely are **pipeline-only**.
- DP: **OpenDP** (read the current docs before use). ABM: **Mesa 3.x** (no schedulers; use AgentSet). Forecasting: statsmodels (pipeline-only).
- Retrieval: `rank-bm25`. LLM: **Ollama** locally (`config.ai.ask`); **extractive** fallback with no LLM. Signing: `cryptography` (Ed25519).
- Frontend: **React + Vite + TypeScript**, MapLibre GL JS, Recharts, TanStack Query, React Router; types generated from OpenAPI (`openapi-typescript`).
- Tests: pytest (+ hypothesis), import-linter, ruff, mypy (strict on `mosaic/dp`, `mosaic/audit` and `mosaic/ai/ask`), Vitest, Playwright.
- Deploy: API on **Render free** (512 MB, spins down after 15 minutes idle), web on **Vercel**. Releases and artefacts are committed, so the API reads files only.

## 3. Repo layout
```
config/mosaic.yaml          # all numbers
data/seed/                  # verified public seed data (committed)
data/geo/                   # built boundary files (committed, simplified)
data/raw_synthetic/         # SYNTHETIC "raw" world, gitignored, never served
data/releases/              # DP outputs + manifests + budget ledger + audit log (committed)
data/artifacts/             # AI + twin artefacts derived ONLY from releases (committed)
mosaic/                     # python package
  config.py  geo/  synth/  dp/  releases/  calibration/  audit/  ai/  twin/  api/  cli.py
tests/                      # pytest
frontend/                   # React app
docs/                       # specs, ADRs, demo script
```

## 4. Privacy boundaries (enforced, never relaxed)
- `mosaic.synth` is the only code that may write `data/raw_synthetic/`. Only `mosaic.releases` may read it, and only through `mosaic.dp`.
- `mosaic.ai`, `mosaic.twin`, `mosaic.api`, `mosaic.calibration` **must not import `mosaic.synth`** or open `data/raw_synthetic`. `mosaic.geo`, `mosaic.audit` and `mosaic.releases` must not import `mosaic.synth` either (`mosaic.releases` reads the raw *files*, never the module). Enforced by `.importlinter` and `tests/test_boundaries.py`.
- No endpoint accepts free-form queries over data. The API serves pre-computed releases and artefacts, and runs twin scenarios on DP-derived inputs.
- Every release goes through the budget ledger. A release that would exceed `annual_cap` must fail loudly. Non-DP network releases get a ledger entry with ε = 0 that never counts towards a cap.
- No synthetic SIM IDs may ever appear in `data/releases` or `data/artifacts` (the leak scanner test enforces this).

## 5. Anti-hallucination rules
1. **Facts:** only those in `docs/VERIFIED_FACTS.md`, cited by ID. Otherwise write `TODO(fact)` and ask.
2. **APIs:** before using OpenDP, Mesa, MapLibre, Ollama or any API you are unsure of, read the official docs (Firecrawl `read-docs` skill) and pin the version in `pyproject.toml` / `package.json`. Write a tiny test of the exact call first.
3. **Numbers:** never hard-code tunables; read them from `config/mosaic.yaml`.
4. **Never claim success without evidence.** Run the command and paste the output (skill: `superpowers:verification-before-completion`).
5. If a spec is ambiguous or contradicts itself, stop and ask. Do not guess.
6. Every UI number has a source label: a release ID, or "Synthetic demo data".

## 6. Commands (Makefile)
| Command | Does |
|---|---|
| `make setup` | `uv sync`, `npm ci` in `frontend/`, pre-commit install |
| `make geo` | download and normalise boundaries → `data/geo/` |
| `make synth` | build the synthetic world → `data/raw_synthetic/` (deterministic) |
| `make releases` | DP releases + manifests + ledger + audit → `data/releases/` |
| `make ai` | forecasts, backtests, alerts, calibration, Ask index → `data/artifacts/ai/` |
| `make twin` | per-county twin calibrations + back-test → `data/artifacts/twin/` |
| `make all` | geo → synth → releases → ai → twin. Runs from a clean tree; on a spent ledger it stops with `BudgetExceeded` |
| `make rebuild-all` | regenerates everything: wipes `data/releases` and `data/artifacts`, then releases `--rebuild` → ai → twin. A rebuild re-draws DP noise, so all releases, AI artefacts and twin calibrations must be committed together |
| `make api` | `uvicorn mosaic.api.main:app --reload` |
| `make web` | Vite dev server |
| `make test` | ruff, mypy, import-linter, pytest, vitest |
| `make e2e` | Playwright against local api + web |
| `make verify` | `make test` + leak scan + budget check + audit-chain verify + artefact-size check |

## 7. Conventions
- Small commits, conventional messages (`feat(dp): …`). TDD for `dp`, `releases`, `audit`, `ai/ask`, `twin/scenarios`.
- Deterministic: every random draw uses `numpy.random.default_rng(seed + stable_offset)`.
- Files: Parquet for tables, GeoJSON for geometry, JSON for manifests. Release files: `data/releases/{dataset}/{period_start}__{release_id}.parquet` (02 §7).
- Release ID format: `MOS-{DATASET_CODE}-{YYYYMMDD}-{6hex}`, e.g. `MOS-PRS-20261123-a1b2c3`; `YYYYMMDD` is the release's `period_start`.
- UI copy is in UK English. The "Synthetic demo data" banner is always visible.
- Size budget: `data/releases` + `data/artifacts` + `data/geo` < 60 MB in total (Render and git friendly).

## 8. Definition of done (for every task)
- Tests are written first, then pass; `make verify` is green, with its output pasted.
- Docs updated if behaviour changed. No `TODO(fact)` left in user-facing text.
- The relevant checklist in `docs/08-TEST-PLAN.md` is ticked.
