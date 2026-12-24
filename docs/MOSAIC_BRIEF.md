# Mosaic: canonical product brief (demo edition)

> This brief supersedes both earlier .docx versions. Source of truth: the revised JSX (EXT-W3-09, 9 Dec 2026), with the corrections from `docs/01-FACT-CHECK.md` applied.

## One-liner
Mosaic is a privacy-safe population and network insights product. It turns network-derived signals into **differentially private, publish-once releases**, then adds an **AI layer (V2)** that forecasts, alerts and answers questions, and a **population digital twin (V3)** that tests scenarios. Neither layer ever touches raw customer records.

## What this demo is (and is not)
- **Is:** a fully working, end-to-end demonstration of the Mosaic architecture on **synthetic data** for all 47 Kenyan counties. Its population totals are calibrated to the public 2019 census [F-05], and its boundaries come from geoBoundaries [F-17].
- **Is not:** a system that uses real Safaricom, CDR or M-PESA data. No real customer data exists anywhere in the repo. Every screen carries a "Synthetic demo data" banner.

## Three products (launched in order of regulatory risk)
1. **Network Intelligence:** coverage, capacity and quality by area. Not personal data, so no DP is needed, but it is aggregated by sub-county.
2. **Mobility Insights:** weekly presence by sub-county (merged upward where populations are small) and monthly county-to-county origin–destination (OD) flows, all with DP.
3. **Economic Activity Signals:** a weekly county M-PESA activity index, also by category, plus monthly value bands. Open in the demo (ADR 0012), lagged 4 weeks, with a persistent notice: "Demo only, synthetic data. A real launch of M-PESA economic indicators would require consultation with CBK and KNBS, embargo and lag rules, and is market-sensitive."

## Privacy model: "publish once, license many"
- A fixed catalogue of tables. Each release is computed **once** with central DP under a documented per-dataset budget, then the identical output is served to every user [F-12].
- **No open-ended query API.** The API serves only pre-computed release files.
- Spatial adaptivity: units whose *public* census-based expected count falls below a threshold are merged upward **before** noise is added. Values below a display threshold are shown as "<k" **after** noise is added (post-processing, so this is safe).
- Every release ships with a manifest: ε, sensitivity, mechanism, noise scale, 95% error bound, coverage and bias note, SHA-256, and code version.
- Audit trail: an append-only, hash-chained, Ed25519-signed log of every release and access, verifiable in the UI. No blockchain.

## V2: AI layer (consumes DP releases only)
- Forecasts (sub-county presence, 8 weeks ahead) with published backtest accuracy against a seasonal-naive baseline.
- Anomaly detection and early-warning alerts (displacement, surges, network outages) with minimum-population thresholds.
- ML calibration: corrects SIM counts toward population using public covariates (census, area, urban flag).
- **Ask Mosaic:** a retrieval-only assistant that answers only from published releases. Every number cites a release ID and is checked against the retrieved rows; ungrounded answers are rejected. It refuses individual-level, law-enforcement and out-of-catalogue questions. LLM: local **Ollama**; with no LLM available it falls back to a deterministic **extractive** mode (used on the public deploy).
- Research tier: DP synthetic trips sampled from the noisy OD matrix (post-processing).

## V3: Population digital twin (all 47 counties)
- An agent-based model (Mesa 3.x) per county. Synthetic agents are generated only from DP presence and OD releases plus census totals; no agent corresponds to a real person.
- Scenarios: facility placement (population within X km, under normal and drought conditions), flood or drought displacement, event surge, road or bypass change, and network capacity by sub-county.
- Outputs carry 5th–95th percentile bands from replications, are labelled **"Scenario, not prediction"**, and are back-tested against a synthetic historical drought.
- Use restrictions: no law-enforcement, protest or crowd-monitoring use, and no individual tracking. Minimum-population thresholds apply. Every scenario run is audited.

## Users of the demo
County planners (e.g. Turkana clinic placement), humanitarian responders, logistics and tower companies, KNBS analysts, and the internal privacy advisory board.

## Success criteria for the demo
1. One command builds the synthetic world, the DP releases, the AI artefacts and the twin calibrations reproducibly (fixed seeds).
2. All five product surfaces work: Map, Catalogue/Trust, Forecasts and Alerts, Ask Mosaic, Twin Studio.
3. The privacy tests pass: no raw data in `data/releases`, budget ledger enforced, import boundaries enforced, attack simulation documented.
4. It is deployed: frontend on Vercel, API on Render free tier (512 MB), and runs locally with Ollama.
