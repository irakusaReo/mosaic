# Open questions

Status: **waiting for Andre's answers before P01.** Raised 9 Dec 2026 after reading `CLAUDE.md`, every file in `docs/`, `config/mosaic.yaml`, `data/seed/SOURCES.md` and the uploaded project files.
Each item says where the conflict or gap is, what it would change, and what I propose. Nothing here has been resolved by guessing; the proposals are only applied once you confirm.

## Part A: my understanding (for you to correct)

**What Mosaic is.** A demo, for the Hack World Cup, of a product that turns network-derived signals into privacy-safe insight releases. It runs entirely on a synthetic world for all 47 counties, whose totals are calibrated to the 2019 census [F-05] and whose boundaries come from geoBoundaries [F-17]. No real Safaricom, CDR or M-PESA data exists anywhere in it, and every screen says so.

**V1, releases.** A fixed catalogue of tables (weekly sub-county presence, monthly county-to-county flows, a gated weekly M-PESA index, and non-personal weekly network KPIs). Each table is computed once with central differential privacy (OpenDP, Laplace, pure ε, a per-dataset annual cap tracked in a budget ledger), post-processed (rounding, "<20" display, 95% error bounds), written with a signed manifest, and served identically to everyone [F-12]. Small areas are merged before noise using only public census-based expectations. A hash-chained, Ed25519-signed audit log records releases and runtime events, and the UI can verify it.

**V2, AI layer.** Built only from the releases plus public data and docs: 8-week forecasts with rolling-origin backtests against seasonal-naive, anomaly alerts scored against the four injected events, a census calibration with a mandatory honesty note, and Ask Mosaic, a retrieval-only assistant (BM25) whose every number is checked against the cited documents, with Ollama locally and a deterministic extractive mode everywhere else.

**V3, digital twin.** One Mesa 3.x cohort model per county, seeded only from DP presence and OD releases plus census and calibration artefacts. Five scenario types with 5–95% bands from 10 replications, labelled "Scenario, not prediction", guarded against prohibited uses and small populations, audit-logged, and back-tested on the injected 2025 drought.

**Privacy boundaries.** `mosaic.synth` alone writes `data/raw_synthetic/`; `mosaic.releases` alone reads it, and only via `mosaic.dp`. `ai`, `twin`, `api` and `calibration` never import `synth` or open raw files (import-linter plus a grep test). No endpoint takes free-form queries or draws new noise. Every release passes the ledger and fails loudly over the cap. A leak scanner keeps SIM IDs, fine coordinates and day-level timestamps out of `data/releases` and `data/artifacts`.

**What "done" means.** `make all` builds everything reproducibly from fixed seeds; the five surfaces (Map, Catalogue/Trust, Forecasts and Alerts, Ask, Twin Studio) work; `make verify` is green with Gates 0–5 of `docs/08-TEST-PLAN.md` ticked; the Playwright golden path passes; the API runs on Render free and the web on Vercel (Gate 6); and the 7-minute demo script runs, with Ollama locally.

## Part B: questions that need your answer

1. **P01–P21 have no source.** No doc defines rows P01–P21, and `PROJECT_INSTRUCTIONS.md` (mentioned to me) is not in the repo or the project files. I have proposed a breakdown in `docs/PLAN.md`. Do you have your own list I should use instead?
2. **`.importlinter` does not exist** (nor do `Makefile`, `pyproject.toml`, `.gitignore`, `tests/` or `frontend/`). I propose P01 creates them. For the contracts: 08 Gate 0 forbids `ai|twin|api|calibration → synth` and limits `dp` to `mosaic.config`. Should I also forbid `geo`, `audit` and `releases` from importing `synth` code (releases reads the raw *files*, it does not need the module)?
3. **mypy strict scope differs.** `CLAUDE.md` §2 says strict on `mosaic/dp` and `mosaic/audit`; 08 Gate 0 adds `mosaic/ai/ask`. I propose the union (all three).
4. **Release file naming differs.** `CLAUDE.md` §7: `{dataset}__{period}__{release_id}.parquet`. 02 §7: `data/releases/{dataset}/{period_start}__{release_id}.parquet`. Which wins? And is the `YYYYMMDD` inside the release ID the period start (the example `MOS-PRS-20261123-…` matches the last history week, so I think yes)?
5. **Network releases and the budget ledger.** `CLAUDE.md` §4 says every release goes through the ledger, but `network_weekly` has no ε (02 §2). I propose a ledger entry with ε = 0 that never counts towards a cap, plus the usual audit event. Also, 02 §2 aggregates network KPIs "by ADM2", while the map layers and the twin's `network_capacity` scenario work on *release units* (merged). Should network releases use release units?
6. **Ask Mosaic: "people" vs SIM counts.** The golden-path question asks how many *people* were present in Turkana in the week of 2025-08-04. Releases hold synthetic *SIM counts per release unit*; no corpus document (04 §4.1) contains a Turkana county total or a people estimate, so the grounding validator would reject any such number. I propose adding to each per-county document the county sum of unit values (labelled as a post-processed sum, with its combined error bound) and the calibrated people estimate from the calibration artefact (and adding that artefact to the corpus). OK?
7. **Forecast seasonality is inconsistent between backtest and final fit.** 104 weeks is exactly 2 cycles, so the final ETS fit would be seasonal (04 §1), but every backtest fold has fewer than 2 cycles and would not be. The scorecard would then describe a different model from the one shown. Options: (a) non-seasonal damped ETS everywhere, with seasonality carried only by the seasonal-naive baseline; (b) seasonal in the final fit only, disclosed on the scorecard. I recommend (a).
8. **Twin drought distribution for unaffected pastoral counties** (05 §1.2) says "scaled by the pastoral share", which is not defined, and the real pastoral flag lives only in the synthetic world (which the twin may not read). I propose: share of the county's rural release units' prior population (public, from `data/geo`). OK, or another definition?
9. **M-PESA 4-week lag in a static build.** Does the lag mean the last 4 history weeks are never released (100 MPX releases), with the preview showing data up to 4 weeks before the latest presence week? I propose yes.
10. **Ask evaluation set.** `tests/ask_eval.yaml` does not exist, and DP releases are not bit-reproducible, so expected answers cannot be fixed numbers. I propose to write the 30 items (12/6/4/8 split per 04 §4.4) with expectations that are release-relative: the right `release_id` cited, the number matching the committed release within 0.5%, or the right refusal. OK?
11. **Real-world statements in specs that are not in VERIFIED_FACTS** and would reach UI copy: Render free tier behaviour ("about a minute" to wake, 512 MB, 15 minutes idle) in 07/09/PRD; "pending CBK/KNBS review"; OpenFreeMap being free with no key. Should I (a) add verified entries to `VERIFIED_FACTS.md` after checking sources, or (b) reword UI copy to avoid the claims (e.g. "Waking the demo server…" without a duration)? I recommend (b) for the UI, keeping the Render limits as engineering constraints in docs only.
12. **Fact-check file location.** `VERIFIED_FACTS.md` says source links are in `01-FACT-CHECK.md`, and `config/mosaic.yaml` points to `project-knowledge/VERIFIED_FACTS.md`; neither path exists in the repo. Shall I commit the uploaded `01-FACT-CHECK.md` as `docs/01-FACT-CHECK.md` and fix the config comment? (The uploaded `MOSAIC_BRIEF.md` and `VERIFIED_FACTS.md` are byte-identical to the ones in `docs/`.)
13. **Ollama has no models installed.** `ollama list` is empty, and config names `llama3.2:3b`. May I run `ollama pull llama3.2:3b` (a couple of GB of download) when we reach P15, or would you rather pull it yourself or pick another model?
14. **Git workflow.** I'm working on branch `claude/project-thread-dbepad`. Do you want one pull request per P-row into `main`, or one long-lived branch with a PR at milestones?
15. **Swahili labels.** The project instructions allow Swahili "only in specified labels", but no doc specifies any. Confirm there are none for now?
16. **Deployment accounts.** For P21: do you already have Render and Vercel accounts linked to `irakusaReo/mosaic`? (The Vercel connector here needs authorising via `/mcp` before I can use it.)

## Part C: calls I'll make unless you object

- **C1 Ledger IO.** 01 says `mosaic.dp` reads no files, but 02 §5 puts the ledger in a file. `mosaic.dp.ledger` holds pure logic (in integer milli-ε); `mosaic.releases` loads and saves the JSON.
- **C2 OD month assignment.** A week-to-week county change belongs to the month containing the *later* week's Monday; at most the first 4 such moves per SIM per month (02 §2).
- **C3 Synthetic trips** are sampled with a seed derived from `(release_id, n)`, so repeated calls return the identical sample and no endpoint produces new randomness (02 §9.4).
- **C4 Membership-inference report** gives the empirical AUC alongside the theoretical ε-DP bound on attacker advantage, without claiming more than it shows.
- **C5 Dependencies** named only in some docs (scikit-learn, hypothesis, pytest-benchmark, httpx) go into the `pipeline` or `dev` extras per ADR-0006; each version is pinned after reading its docs.
- **C6 Frontend design skill.** 07 names `anthropic-skills:frontend-design`, which is not installed; I'll use `ui-ux-pro-max` plus `dataviz`.
- **C7 Ticking 08.** Gate checkboxes in `docs/08-TEST-PLAN.md` are ticked in the same commit that pastes the evidence into `docs/PLAN.md`.

## Resolved
_None yet._
