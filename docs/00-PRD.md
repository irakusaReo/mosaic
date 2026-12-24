# 00 — Product requirements (demo)

## Goal
In a 7-minute Hack World Cup demo, show that Mosaic can turn network-derived signals into useful, trustworthy insight **without exposing individuals**, and that AI (V2) and a digital twin (V3) can sit on top of differentially private outputs alone.

## Personas
| Persona | Job to be done | Surface |
|---|---|---|
| **Amina**, Turkana County health planner | Choose where to put a mobile clinic before and during drought | Map → Twin Studio |
| **Otieno**, logistics and tower analyst | See where population and network load are growing | Map, Forecasts, Network |
| **Wanjiru**, KNBS statistician | Check accuracy, bias and methods | Catalogue, Release detail, Report |
| **Privacy Advisory Board member** | Audit what was released, the budget spent and who accessed it | Trust and Audit |
| **Hack judge** | Understand the value and the safety in minutes | Home, Ask Mosaic, demo script |

## User stories and acceptance criteria
### V1: Releases
- **R1** As Wanjiru, I can browse a catalogue of releases (dataset, period, ε, unit, error bound) and download each as CSV or Parquet.
  *AC:* `/releases` lists ≥104 presence releases, ≥24 OD releases and ≥104 network releases. Each has a manifest; downloads match the SHA-256 in the manifest.
- **R2** As Otieno, I can view weekly presence by sub-county on a map, with a week slider, and see the 95% error bound for each area.
  *AC:* merged units are visibly labelled; values below the display threshold show "<20"; the tooltip cites the release ID.
- **R3** As Otieno, I can view monthly county-to-county flows (top flows as arcs, plus a matrix view).
- **R4** As a board member, I can see each dataset's budget spent against its cap per year, and verify the audit hash-chain and signatures in one click.
  *AC:* "Verify chain" returns OK; tampering with one line in a test copy makes verification fail (covered by a test).
- **R5** As a county economist, I can explore M-PESA **Economic Signals** without a gate: the national index, a county map, up to 4 counties compared, a breakdown by category, value bands, year-on-year change and event overlays (ADR 0012).
  *AC:* every economic view shows the notice "Demo only, synthetic data. A real launch of M-PESA economic indicators would require consultation with CBK and KNBS, embargo and lag rules, and is market-sensitive."; the 4-week publication lag is stated on the page as a safeguard; every figure has a release ID and a margin of error; every release downloads; no output is an amount in shillings or below county level, except twin estimates labelled as such.
- **R6** A public "Kenya Mobility and Connectivity Report" page (synthetic edition) summarises national trends and is printable.

### V2: AI layer
- **A1** Forecast the next 8 weeks of presence per sub-county with an 80% interval. A scorecard shows MASE against the seasonal-naive baseline from rolling-origin backtests.
- **A2** Alerts feed: anomalies (displacement, surge, outage) with severity, affected units, the release IDs used, and a minimum-population filter. *AC:* the injected 2025 drought, the 2026 Tana River flood, the Nairobi surge and the Nakuru outage are all detected (recall 4/4 on injected events), with ≤ 3 false alerts per 10 weeks nationally.
- **A3** Calibrated population estimates per county, with a bias note. *AC:* the county-level correlation with the 2019 census is reported, together with the honesty note "Synthetic world is calibrated to census; this validates the pipeline, not real-world accuracy."
- **A4** **Ask Mosaic**: plain-language Q&A over published releases and methodology docs only. *AC:* every numeric claim cites a release ID and matches a retrieved row within 0.5%; it refuses individual-level, law-enforcement and out-of-catalogue questions; it passes ≥ 90% of the 30-question eval set in `tests/ask_eval.yaml`; it works with Ollama, and in extractive mode with no LLM.
- **A5** Research tier: download a DP synthetic trip sample generated from a chosen OD release (labelled post-processing).

### V3: Digital twin
- **T1** Twin Studio for **any of the 47 counties**: pick a county, see its agent population summary (built from DP releases plus census).
- **T2** Facility placement: drop up to 3 candidate sites on the map, set a radius, and compare the population covered under **normal** and **drought** conditions, with 5–95% bands.
- **T3** Displacement scenario: choose affected sub-counties and severity; see the outflows by destination over 8 weeks.
- **T4** Event surge, road change (reduced friction between two units) and network-capacity scenarios.
- **T5** Every result is labelled "Scenario, not prediction", shows uncertainty, and links to the back-test scorecard (the twin replays the 2025 drought from pre-event data and is compared with later DP releases).
- **T6** Guardrails: prohibited scenario types are rejected; outputs are refused for populations below the minimum; every run is written to the audit log.

### Economic Signals across V2 and V3 (ADR 0012)
- **E1** Nowcast and forecast of each county's index, with a scorecard from the same back-test method as A1, reported as it comes out.
- **E2** Economic-shock alerts: sharp falls, sharp rises and cash-out spikes. *AC:* recall on the injected economic events and false alerts per 10 weeks are reported against targets fixed in advance (4/4 and ≤ 3).
- **E3** Ask Mosaic answers questions about the economic releases with citations, and refuses questions about specific businesses or people, credit scoring and trading. *AC:* 6 extra eval items, ≥ 90% of the 36 pass.
- **E4** Twin Studio has an **Economic shock** scenario, and Displacement, Site placement and Event surge gain economic outputs. *AC:* results carry bands and "Scenario, not prediction"; elasticities come only from DP releases; the drought back-test is shown.

## Non-goals
Real data, authentication or billing, an open query API, blockchain or tokens, mobile apps, multi-language UI.

## Demo-day constraints
The Render free API sleeps after 15 minutes idle and takes about a minute to wake, so open the site 5 minutes before presenting. Ask Mosaic on the public URL runs in extractive mode; the live LLM demo runs locally with Ollama.
