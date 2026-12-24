# Mosaic

Mosaic is a demonstration of privacy-safe population and network insights, built for Safaricom's internal Hack World Cup. It covers all 47 Kenyan counties in three layers:

- **V1, releases.** Differentially private presence, movement (OD) and network releases, published once, plus **Economic Signals**: three M-PESA datasets (activity index, categories, value bands), open in the demo, published 4 weeks late and always shown with a notice (ADR 0012). Each comes with a catalogue, a privacy budget, a signed audit log and a map.
- **V2, AI layer.** Forecasts with back-tests, anomaly alerts (people, network and M-PESA), calibration to census population, and **Ask Mosaic**, a retrieval-only Q&A that cites a release for every number.
- **V3, digital twin.** A Mesa agent-based twin for each county, with a scenario library (including an economic shock) and uncertainty bands.

The idea is Safaricom's own "Describe → Predict → Simulate → Act" roadmap [F-07], delivered on a privacy budget.

> **Synthetic data only.** Every Mosaic number in this repository and in the demo comes from a synthetic world: presence counts, flows, network KPIs, M-PESA indices, forecasts, alerts and twin outputs. None of it uses real Safaricom, CDR, M-PESA or customer data, and none of it describes what is happening in Kenya. The app shows a "Synthetic demo data" banner on every page.

**Live demo**
- Web: https://mosaic-xi-three.vercel.app
- API: https://mosaic-api-o2r5.onrender.com/api/v1/health

The API runs on Render's free plan. After 15 minutes idle it takes about 45 s to wake (43.6 s measured, `docs/perf.md`), so open the site a minute before you need it. The public API answers Ask Mosaic in extractive mode, with no LLM.

## Architecture

Data flows one way, from public inputs and a synthetic "raw" world, through differential privacy, to published releases. Everything downstream reads only those releases (`docs/01-ARCHITECTURE.md`).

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

Privacy boundaries are enforced in code, not left to convention:
- `mosaic.ai`, `mosaic.twin`, `mosaic.api` and `mosaic.calibration` may not import `mosaic.synth` or read `data/raw_synthetic/`. This is enforced by `.importlinter` and `tests/test_boundaries.py`.
- No endpoint accepts free-form queries over data.
- Every release is charged to the budget ledger.
- A leak scanner checks that no synthetic SIM ID ever reaches `data/releases` or `data/artifacts`.

**Stack:**
- Python 3.12 with uv.
- FastAPI and Pydantic v2.
- OpenDP and Mesa 3, both pipeline-only.
- React, Vite and TypeScript, with MapLibre GL JS.
- Deployment: Render (API) and Vercel (web).

Design decisions are recorded in `docs/adr/`. The specifications are in `docs/00`–`11`.

## Quickstart

You need Python 3.12, [uv](https://docs.astral.sh/uv/), Node 24 and npm.

```bash
make setup        # uv sync --extra pipeline, npm ci in frontend/, pre-commit install
```

The repository ships with built releases, AI artefacts and twin calibrations, so you can run the app straight away:

```bash
make api          # FastAPI on http://localhost:8000 (MOSAIC_LLM_PROVIDER=extractive for no LLM)
make web          # Vite on http://localhost:5173
```

To build everything from scratch, generate your own audit signing key first. The private key goes to `.keys/` (gitignored, mode 600), and the command prints only the public key path:

```bash
uv run mosaic audit keygen
```

Then pick one of these two routes:
- **`make all`** runs geo → synth → releases → ai → twin. Releases are publish-once, so `make all` works only on a tree with no releases. On a spent ledger it stops with `BudgetExceeded`.
- **`make geo synth && make rebuild-all`** regenerates everything. `rebuild-all` wipes `data/releases` and `data/artifacts`, then runs releases `--rebuild` → ai → twin. A rebuild re-draws the DP noise, so commit releases, AI artefacts and twin calibrations together.

The full pipeline takes about 17 minutes on a laptop. Checks:

```bash
make verify       # ruff, mypy, import-linter, pytest, Vitest, leak scan, budget check, audit-chain verify, size check
make e2e          # Playwright against the local API and web app
```

## Ollama (optional, local only)

Ask Mosaic can phrase its answers with a local LLM through [Ollama](https://ollama.com). Every number is still checked against a published release before it is shown.

1. Install Ollama, then pull the configured model (`config/mosaic.yaml`, `ai.ask.ollama_chat_model`):
   ```bash
   ollama pull llama3.2:3b
   ```
2. Start the API in Ollama mode. `MOSAIC_OLLAMA_BASE_URL` defaults to `http://localhost:11434`.
   ```bash
   MOSAIC_LLM_PROVIDER=ollama make api
   ```

If Ollama is not reachable within 2 s, Ask falls back to **extractive** mode. That mode gives the same grounded, cited answer without an LLM.

On the demo laptop (CPU only), llama3.2:3b took 114 to 165 s per answer (`docs/evidence/P21-rehearsal.json`). The live demo therefore uses extractive mode.

## Deployment

`render.yaml` is the Render Blueprint for the API: free plan, Frankfurt, runtime install without the pipeline extra (ADR-0010). `frontend/vercel.json` configures the Vercel build and the SPA rewrite. Two secrets are set in the Render dashboard and never committed:
- `MOSAIC_AUDIT_SIGNING_KEY`, from `uv run mosaic audit export-key --base64`;
- `MOSAIC_ALLOWED_ORIGINS`.

The full steps are in `docs/09-DEPLOYMENT.md`. To run the golden path against a deployment:

```bash
cd frontend && BASE_URL=https://mosaic-xi-three.vercel.app npx playwright test e2e/golden.spec.ts
```

## Verified facts

These are the only real-world facts Mosaic states, each cited by its ID. They were last verified on 9 Dec 2026, and the source links are in `docs/01-FACT-CHECK.md`. Anything else is synthetic.

| ID | Fact | Source |
|---|---|---|
| F-01 | Safaricom Kenya had 40.99M one-month-active M-PESA customers in FY26 (year to 31 Mar 2026), +14.5% YoY. | Safaricom FY26 results booklet |
| F-02 | Safaricom Kenya had 24,479 base stations at FY26 year-end: 7,540 2G, 7,536 3G, 7,524 4G (≈7,500 physical sites). | Business Daily, FY26 |
| F-03 | Safaricom's share of Kenyan mobile (SIM) subscriptions: 66.8% (Dec 2025), 68.9% (Mar 2026), 69.8% (Jun 2026). | CA via Business Daily, 21 Sep 2026 |
| F-04 | M-PESA held 89.1% of active mobile-money subscriptions (CA, Mar 2026). | paybillke.com citing CA |
| F-05 | Kenya's 2019 census population was 47,564,296; county figures are in `data/seed/kenya_counties_2019.csv` (Turkana = 926,976). | KNBS 2019 census (Turkana checked against citypopulation.de) |
| F-06 | Safaricom and KNBS started a mobile-data pilot for official statistics in 2019 and signed a strategic partnership on 4 May 2026 (Global Data Festival, Nairobi). | Safaricom ITU deck; data4sdgs.org |
| F-07 | Safaricom T4D presented "Mobile Big Data for Shared Value" at ITU WTIS-26 (7–8 Sep 2026), with the roadmap "Describe → Predict → Simulate → Act" (Now: integrated data; Next: predictive models; Then: digital twins). | ITU WTIS-26 deck |
| F-08 | Kenya DPA s.31 requires a DPIA for high-risk processing. Data Protection (General) Regulations 2021, Reg. 51–52: DPIA reports are submitted 60 days before processing, and processing may begin if the Commissioner does not respond within 60 days. | kenyalaw.org L.N. 263/2021 |
| F-09 | ODPC published a Guidance Note on Privacy-Enhancing Technologies (Nov 2026), covering differential privacy among other PETs. | odpc.go.ke |
| F-10 | ODPC released a Guidance Note on Artificial Intelligence on 24 Nov 2026. | digitalpolicyalert.org |
| F-11 | Vodacom completed the purchase of an additional 20% of Safaricom on 30 Jun 2026, taking its holding to 55%. | Vodacom / Vodafone releases |
| F-12 | Post-processing a differentially private output cannot weaken its DP guarantee. | DP theory |
| F-13 | de Montjoye et al. (Sci. Reports, 2013): 4 spatio-temporal points uniquely identify 95% of individuals in a 1.5M-person mobility dataset. | nature.com/articles/srep01376 |
| F-14 | Google COVID-19 Community Mobility Reports stopped updating on 15 Oct 2022. | google.com/covid19/mobility |
| F-15 | Meta's High Resolution Population Density Maps are built from satellite imagery and census data (with CIESIN) at 30 m, and are free on HDX. | ai.meta.com |
| F-16 | Kenya's Draft Final National Data Governance Policy (25 May 2026) proposes a marketplace with ≥1,000 datasets over five years, costing ~KSh 396M (~$3.07M). | ict.go.ke; CIO Africa |
| F-17 | County and sub-county boundaries: geoBoundaries gbOpen KEN ADM1/ADM2 (CC BY 4.0), listed on HDX. | data.humdata.org |

## Limitations

- **The data is synthetic.** All numbers are synthetic and show how the method behaves, not what is happening in Kenya. Presence counts synthetic SIMs, not people.
- **Differential privacy limits risk; it does not remove it** [F-12, F-13]. Risk grows with each release, which is why budgets are capped. The privacy settings are demo values; real ones would be set through a DPIA [F-08] and an advisory board.
- **Network KPIs are not differentially private.** They carry an ε = 0 ledger entry and no privacy guarantee of their own.
- **Alerts:** recall is 3 of 4 injected events. The flood sits below the noise. The false-alert rate is 0.71 per 10 weeks (`docs/evidence/P13.txt`).
- **Twin back-test:** it misses its targets, with rank agreement 0.08 against a target of 0.6 and coverage 45% against 70%. The app states this shortfall, and twin outputs are labelled "Scenario, not prediction" (`docs/evidence/P17.txt`).
- **Performance:** `/map` scores about 70 on Lighthouse mobile, which Andre accepted on 10 Dec 2026. MapLibre's WebGL first render is the cost. It scores 98 on desktop (`docs/perf.md`).
- **Hosting:** the API sleeps on Render's free plan and takes about 45 s to wake.
- **Local LLM:** answers take minutes on CPU; see above.

## Licences and attributions

- **Boundaries:** county and sub-county boundaries from geoBoundaries gbOpen KEN ADM1/ADM2, licensed CC BY 4.0, listed on HDX [F-17].
- **Basemap:** [OpenFreeMap](https://openfreemap.org/), © [OpenMapTiles](https://www.openmaptiles.org/), data from [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors. The map shows this attribution in place.
- **Libraries:** map rendering by MapLibre GL JS; differential privacy by OpenDP; agent-based modelling by Mesa. Each is used under its own licence.
- **Census:** 2019 census populations from KNBS [F-05], in `data/seed/kenya_counties_2019.csv`.
- **This code:** the repository has no licence file yet.
