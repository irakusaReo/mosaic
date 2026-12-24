# 11 — Seven-minute demo script (Hack World Cup)

**0:00 Hook (Overview).** "Safaricom and KNBS started a mobile-data pilot for official statistics in 2019 and signed a strategic partnership on 4 May 2026 [F-06]. Mosaic is the product layer: insight releases that are useful *and* provably privacy-bounded. Everything you'll see runs on synthetic data for all 47 counties, sized to Safaricom's reported 40.61 million one-month active Kenya customers [F-19] and the KNBS 2026 county projections [F-20, F-21]."

**0:45 How privacy works (Overview → explainer).** Publish once, license many; noise added once; budget documented; merge small areas; no query API. Line: "Risk is bounded, not zero, and we show the bound."

**1:45 Map (V1).** Slide to August 2025 and switch to "Change". Turkana and Marsabit light up. Hover: estimated phone lines, ±95% error, release ID. Line: "Each synthetic line stands for 20 real lines, so the count and its margin are multiplied by 20 after the noise: a scaled estimate, free under DP [F-12]."

**2:30 Alerts and forecasts (V2).** The drought alert was detected from DP releases alone. Show the forecast with its interval and the scorecard against the baseline.

**Economic signals (inside the alerts beat, about 20 s).** Economic Signals → Turkana: the index and merchant payments drop in the 2025 drought while cash-out rises. Read the notice aloud: "Demo only, synthetic data. A real launch would require consultation with CBK and KNBS, embargo and lag rules, and is market-sensitive." Point at "Published 4 weeks late on purpose". *Not rehearsed yet.*

**3:15 Ask Mosaic (V2, extractive on the deployed app).** Ask about Turkana presence in the week of 4 Aug 2025: a grounded answer with a citation chip. Then ask where a named person sleeps: a refusal. Line: "Every number is checked against a published release before it is shown." The "Extractive" badge is expected: the public demo runs with no LLM.

**4:15 Twin Studio (V3).** Turkana → Site placement (clinic) → drop 3 pins → normal vs drought → the best site, with bands. Then the Economic shock tab: drought, four weeks, Run. Merchant payments shrink and cash-out grows. Show the "Scenario, not prediction" label and the back-test card.

**5:30 Trust (governance).** Budget gauges, then Verify chain → OK. Prohibited uses. The DPIA 60-day rule [F-08]; the ODPC PET and AI guidance notes [F-09, F-10].

**6:15 Close.** "Describe → Predict → Simulate → Act is Safaricom's own T4D roadmap [F-07]. Mosaic delivers it on a privacy budget. Ask: Phase 1 pilot with T4D and KNBS." Show the free public report.

**Before presenting:** open the site at least a minute ahead. After 15 minutes idle the API takes about 45 s to wake (43.6 s measured, docs/perf.md), and the UI shows "Waking the demo server…" meanwhile.

**Backup:** if the public API is down, use the local instance (`make api` and `make web`). Ask on local Ollama (llama3.2:3b) took 114 to 165 s per answer on the demo laptop, which is too slow for the 60 s Ask beat. Show it only in the Q&A after the demo, if at all. Extractive mode gives the same grounded, cited answer in about 2 s.

## Rehearsal (P21, 10 Dec 2026)
Rehearsed against https://mosaic-xi-three.vercel.app with `frontend/rehearsal/demo.spec.ts`:

```
BASE_URL=<site> API_HEALTH=<api>/api/v1/health npx playwright test -c playwright.rehearsal.config.ts
```

The times below are the app's own time per beat (loading, clicking, answering). Speaking time is not included. Raw numbers are in `docs/evidence/P21-rehearsal.json`.

| Beat | Box | App time | Screenshot |
|---|---|---|---|
| 0:00 Hook (Overview) | 45 s | 3.8 s | `docs/screens/p21-demo-1-overview.png` |
| 0:45 How privacy works | 60 s | 0.3 s | `docs/screens/p21-demo-2-privacy.png` |
| 1:45 Map, Aug 2025, Change, Turkana (until the unit layer is drawn) | 45 s | 12.1 s | `docs/screens/p21-demo-3-map.png` |
| 2:30 Alerts and forecasts | 45 s | 4.8 s | `docs/screens/p21-demo-4-alerts.png` |
| 3:15 Ask Mosaic (answer 2.3 s, refusal 0.9 s) | 60 s | 4.9 s | `docs/screens/p21-demo-5-ask.png` |
| 4:15 Twin Studio, 3 pins, normal vs drought | 75 s | 11.3 s | `docs/screens/p21-demo-6-twin.png` |
| 5:30 Trust, Verify chain | 45 s | 2.1 s | `docs/screens/p21-demo-7-trust.png` |
| 6:15 Close, public report | 45 s | 0.2 s | `docs/screens/p21-demo-8-report.png` |

The API was already awake (0.9 s). Every beat used less than half of its box.

**What was fixed:**
- The map's unit detail showed the ± sign twice ("220 ± ± 12"); the screenshot was taken before this fix was deployed.
- The Ask beat originally ran on local Ollama. Its 114 to 165 s answers broke the 60 s box, so the beat now runs extractive on the deployed app.
