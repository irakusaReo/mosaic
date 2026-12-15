# UX audit: Mosaic demo (Phase 1)

**Roles:** senior UX designer and usability researcher (audit), with a senior React engineer (feasibility and effort).
**Date:** 14 Dec 2026. **Build:** `main` at 4d3ff51 (brand identity merged), local API in extractive mode, Vite dev server.
**Scope:** frontend only. Nothing here changes the API, the data, DP logic, the guardrails or the meaning of any number.

## 1. Method

| Step | What was done | Evidence |
|---|---|---|
| Screenshots | 12 routes × desktop (1440×900) and mobile (390×844) × light and dark = 48 full-page shots | `docs/ux/before/<route>-<viewport>-<theme>.png`, script `frontend/scripts/ux-screens.mjs` |
| Automated accessibility | axe-core (WCAG 2.0/2.1/2.2 A and AA tags) on all 48 states, plus horizontal-overflow check | `docs/ux/before/axe.json` |
| Persona walkthroughs | Scripted shortest path a first-time user can find for each task, counting interactions (clicks, selections, typed entries) | `docs/ux/before/walkthrough.json`, `walk-*.png`, script `frontend/scripts/ux-walkthrough.mjs` |
| Heuristic review | Nielsen's 10, plus jargon load, hierarchy, navigation, states, feedback, consistency and accessibility | Sections 3 and 4 |
| Keyboard and jargon counts | Tab stops per route; jargon terms in `<main>` text per route | Section 3 |

**Sandbox limit:** the basemap host (tiles.openfreemap.org) is blocked here, so maps show boundaries only ("Basemap unavailable"). This is the same on `main` and is not a finding.

## 2. What already works (keep it)

- **axe: 0 violations in all 48 states** (both themes, both viewports).
- Skip-to-content link, a visible focus ring (`:focus-visible`), `prefers-reduced-motion` handling, and native keyboard-operable week slider with previous/next buttons.
- Shared loading, empty and error states (`components/data/States.tsx`) and a "Waking the demo server…" notice (`ServerStatus.tsx`).
- Every number goes through `<Figure>` with a source label; the Synthetic demo data banner is on every page.
- Honest copy: "risk is bounded, not zero" and the twin's back-test warning are already in place.

The problems are therefore mostly **comprehension and wayfinding** for non-technical people, not compliance.

## 3. Persona walkthroughs (before)

| Persona and task | Path found | Interactions | Completed? | Confusion and dead ends |
|---|---|---|---|---|
| **Judge**: "What does this do and why is it safe?" in 30 s | Land on Overview | 0 | Partly | The first sentence leads with "differentially private releases". Nothing says who it is for or what you can do. "Why it is safe" starts at the fold on desktop (y ≈ 750 of 900) and after four screens on mobile. No call to action (`walk-judge-landing.png`). |
| **Amina**: clinic site in Turkana during drought | Twin → type county → click map 3× → Run normal → Drought → Run drought | 8 | Yes, with a mouse | Nav label "Twin" does not say "plan a clinic". First view is an empty county box (`walk-amina-1-twin-empty.png`). Pins can only be placed by clicking the map (no keyboard path). Results are a table of sites named by coordinates, with no sentence saying which site is best and why (`walk-amina-3-results.png`). A red "Targets not met" card sits beside the results with no plain explanation. |
| **Otieno**: fastest-growing Nairobi sub-counties, and how sure | Map → "Change vs last week" → pick sub-counties one at a time from a 289-item list | 3 per sub-county; 17 Nairobi units → about 35 | **No (dead end)** | There is no ranking or county filter, and "change" is one week against the previous one, not a trend. Forecasts show one unit at a time. The unit list does not show the county. |
| **Wanjiru**: accuracy of this week's release, and how it was made private | Catalogue → Next ×6 → open the newest release | 8 | Yes, slowly | The catalogue lists oldest first; this week's release is on page 7 of 7. Link text is the release ID. The newest row is a network release, whose drawer says noise is "within ± 0.0 … so treat small differences with care", which contradicts itself, and the "ε (privacy loss)" label renders as "Ε" because of upper-casing (`walk-wanjiru-2-drawer.png`). |
| **Board member**: budget used this year; is the log intact? | Trust → read three cards → Verify chain | 2 | Yes, with effort | "This year" must be assembled from three cards of ε figures. The 2025 "Cap reached" warnings (by design) look like failures. "Verify chain" answers well ("Chain verified: 332 entries checked…"). Ed25519, composition and hash are in the main text. |
| **Ask** (judge, golden path) | Ask → two suggested questions | 3 | Yes | Answers are good. Chips show raw IDs under "Sources:"; "Grounded" and "Extractive" badges are unexplained; the refusal says what is refused but not what you can ask instead. Two suggestions use jargon ("epsilon", "seasonal-naive baseline"). |

**Jargon in `<main>` text (count per route):** Trust ε ×15, release IDs ×20, Ed25519/hash/composition ×4; Catalogue release IDs ×50; Forecasts "DP" ×5, "unit" ×6, MASE/back-test ×4; Flows "SIMs" ×12; About "differentially private" ×6.
**Tab stops per route:** Catalogue 167 (100 of them numbers), Flows 83 (67 numbers), Trust 47 (32 numbers). Every number is its own tab stop.
**Horizontal scroll at 390 px:** Catalogue (+204 px, table not in a scroll box), Report (+144 px) and Forecasts (+56 px), both caused by hidden number tooltips.

## 4. Findings

Severity: **blocker** stops a persona or the demo; **major** causes confusion or a long detour; **minor** is friction. Effort: S < half a day, M ≈ 1 day, L > 1 day. Ranked by severity × demo impact.

| ID | Screen | Persona | Problem (screenshot) | Severity | Proposed fix | Effort |
|---|---|---|---|---|---|---|
| UX-01 | Overview | Judge, all | No plain value statement, audience or next action; leads with "differentially private releases"; safety story below the fold (`overview-desktop-light.png`, `walk-judge-landing.png`) | Blocker | One-sentence value statement in plain words; three "Start here" cards (Explore the map, Ask a question, Plan a clinic); a three-line "Why it is safe" strip above the fold; optional 60-second guided tour along the golden path (dismissible, remembered in localStorage inside try/catch) | M |
| UX-02 | Twin | Amina, judge | Empty first view, five equal tabs, results as a coordinate table with no conclusion (`twin-desktop-light.png`, `walk-amina-3-results.png`) | Blocker | Guided flow: 1 county (Turkana suggested) → 2 scenario → 3 inputs with defaults → 4 results with a summary sentence ("Site 1 covers the most people in drought: about 37,000 (32,000 to 43,000)"). Keep "Scenario, not prediction" visible | L |
| UX-03 | Twin | Amina, keyboard users | Pins can only be dropped by clicking or dragging on the map (WCAG 2.1.1 Keyboard, 2.5.7 Dragging) | Blocker | "Add a site at…" control: pick a sub-county (or a place from search) and place the pin at its centre; pins also editable from the list | M |
| UX-04 | All (mobile) | All on phones | Ten nav items in a sideways strip; at 390 px Ask, Twin, Economic, Report and About are off-screen with no cue (`overview-mobile-light.png`) | Blocker | Menu button with a full-screen list on small screens; group nav as Explore (Map, Flows, Forecasts), Ask, Plan (Twin), Trust, More (Catalogue, Economic, Report, About); clear active state | M |
| UX-05 | Map | Otieno | Dead end: no way to rank sub-counties in a county by growth; change is week-on-week only; unit list lacks county (`walk-otieno-1-map-change.png`) | Major | "Fastest-growing" panel: choose a county, list its sub-counties ranked by change, each with its margin of error and a "within the margin of error" flag. Computed in the browser from the two published releases already loaded (same arithmetic as the current Change layer). Unit list shows "Westlands (Nairobi)" | M |
| UX-06 | Catalogue | Wanjiru | Oldest first; this week's release on page 7; ID-only link text; 167 tab stops (`catalogue-desktop-light.png`) | Major | Newest first by default; a "Latest releases" strip (one card per dataset: period, plain accuracy line, "View details"); link text "View details" with the ID as secondary text; numbers in the table not separate tab stops | M |
| UX-07 | Release drawer | Wanjiru | Non-DP network release says noise is "within ± 0.0 … treat small differences with care"; "ε (privacy loss)" shows as "Ε" (`walk-wanjiru-2-drawer.png`) | Major | Dataset-aware copy: "No noise added: site performance figures are not about people (privacy budget used: 0)". Drop upper-casing on labels that contain ε. Add "How this release was made private" in three plain steps | S |
| UX-08 | All | All | Jargon in primary UI: ε, DP, unit, merged unit, CI, MASE, z, OD, Ed25519, composition, cohort, seeded runs | Major | `src/content/glossary.ts` as the single source, a `<Term>` tooltip/"Learn more" component, and plain primary labels ("privacy budget used", "margin of error (95% confidence)", "movement between counties", "area (small areas combined to protect privacy)"). Technical term stays in the tooltip. **See decision D1 on "people" vs "SIMs".** | M |
| UX-09 | Trust | Board, judge | No "this year" headline; 2025 "Cap reached" warnings look like failures; crypto terms up front (`trust-desktop-light.png`) | Major | Three summary cards: what's protected, how it's checked (Verify chain here, as the primary action), what's not allowed. Then "This year (2026): X of Y privacy budget used across datasets". Cap reached shown neutrally: "Cap reached: publishing paused for the rest of 2025, as designed". Detailed tables below | M |
| UX-10 | Ask | Judge, all | Suggestions ungrouped and partly jargon; "Sources:" chips are raw IDs; "Grounded"/"Extractive" unexplained; refusal offers no alternative (`walk-ask-1-answers.png`) | Major | Suggestions grouped by persona (Planner, Analyst, Statistician, Privacy board) in plain words; chip label "Source: published release (week of 4 Aug 2025)" with the ID in its tooltip; badges with tooltips ("Every number checked against a release"); refusal copy: "Mosaic can't answer questions about individual people. You can ask about areas instead, for example: …" with two clickable alternatives | M |
| UX-11 | All | All | Subtitles describe widgets ("with a week slider and legend"), not purpose; no "next step" links; one-off headers per view | Major | One `<PageHeader>` (title, "what you are looking at", "why it matters", next-step link) used on every route; text from a single `routes.ts` | M |
| UX-12 | Twin | Amina, judge | Back-test card shows "Rank agreement 0.08 (target 0.6) … Targets not met" in red beside results, unexplained | Major | Keep the figures and the warning; add one plain sentence built only from the back-test figures, e.g. "When we replayed a past drought, the twin's order of which areas changed most matched the published data poorly, so use it to compare options, not to forecast exact numbers." Final wording checked against the back-test artefact and fact-checked | S |
| UX-13 | Catalogue, Report, Forecasts (mobile) | All on phones | Page scrolls sideways at 390 px: table without scroll box; hidden number tooltips extend the page | Major | Wrap the catalogue table in `.table-scroll`; keep tooltips inside the viewport (position and `contain`) | S |
| UX-14 | Forecasts | Otieno, judge | Opens on an unexplained unit (Dujis, from an "unclassified" alert); alert cards show "z 4.54"; "Observed (DP release)" | Major | Default to a named, recognisable unit or the selected alert with a sentence ("Showing Dujis, Garissa, because of the latest alert"); "how unusual: 4.5× normal variation" with z in the tooltip; plain legend ("Published weekly count") | S |
| UX-15 | Catalogue, Flows, Trust | Keyboard users | Every number is a tab stop (167 on Catalogue, 83 on Flows) | Major | In tables and the matrix, numbers are not tab stops; the row (or the matrix's existing arrow-key grid) carries the tooltip | S |
| UX-16 | Map | Otieno, judge | Title "Map explorer"; no plain statement of what presence means; no highlighted insight; legend lacks "what the colours mean" sentence | Minor | Title "Where people are, week by week"; one-line insight ("Biggest rise this week: …"); legend title with unit and source | S |
| UX-17 | Flows | Otieno | "Origin–destination flows"; map and matrix use different colour breaks for the same unit; "<20" explained only in tooltip | Minor | "Movement between counties"; explain "<20: fewer than 20, hidden to protect privacy" in the legend | S |
| UX-18 | Overview | Judge | Alert badges "unclassified", "outage", "surge" in lower-case jargon with no explanation | Minor | Plain labels ("Unusual change", "Network outage", "Crowd surge") with a one-line "what is an alert" | S |
| UX-19 | All (mobile) | All on phones | Banner wraps to two lines (≈ 58 px) on every page | Minor | Compact banner: "Synthetic demo data · no real customer data", with the full text in a "Learn more" link; still always visible | S |
| UX-20 | Twin | Amina | "Added by this site (drought)" column and "Radius (km)" without explanation | Minor | "Extra people reached by adding this site"; radius help "How far people travel to the clinic" | S |
| UX-21 | All | All | No breadcrumbs on sub-pages (Twin back-test) | Minor | Breadcrumb in `<PageHeader>` for nested routes | S |

## 5. Decisions needed before Phase 2

- **D1. "People" or "SIMs".** The brief's example says "accurate to within ±12 people". The presence numbers are counts of synthetic SIMs seen at night, not people (the people estimate is a separate calibrated figure, for example Turkana 888,252 people against 1,612 SIMs in the week of 4 Aug 2025). Calling them "people" would change their meaning. Proposal: "phone lines (SIMs)" in plain text, with the glossary explaining the link to people.
- **D2. Otieno's ranking (UX-05).** It shows numbers derived in the browser (week-on-week % change, as the Change layer already does) in a new list. No new data or API call. Proposal: build it.
- **D3. Twin default.** To avoid an empty first view, open on Turkana with Clinic placement selected and an "Example: three sites" button that places three default pins. The golden-path test still types Turkana and clicks the map, so it keeps passing.

## 6. Before metrics (for Phase 3)

| Task | Interactions before | Completed before |
|---|---|---|
| Judge: state purpose from the Overview | 0 (partial) | Partly |
| Amina: clinic site in drought | 8 (mouse only) | Yes |
| Otieno: fastest-growing Nairobi sub-counties | ≈ 35 | No |
| Wanjiru: this week's accuracy and method | 8 | Yes |
| Board: budget this year, log intact | 2 (plus reading 3 cards) | Yes |
| axe serious or critical violations | 0 | — |
| Routes with horizontal scroll at 390 px | 3 | — |


## 7. Phase 3: validation results (14 Dec 2026)

Branch `claude/project-thread-jz49y2`. After-screenshots: `docs/ux/after/` (same 48 states as before, plus `walk-*`). Side by side: [`compare.html`](compare.html). Raw data: `after/axe.json`, `after/walkthrough.json`. Scripts unchanged in method: `frontend/scripts/ux-screens.mjs` and `ux-walkthrough.mjs` (with `UX_OUT=after`, the walkthrough takes the improved UI's shortest path for each task).

### Before and after

| Metric | Before | After |
|---|---|---|
| Judge: state the purpose from the Overview, no interaction | Partly (no value statement above the fold) | **Yes.** Above the fold: "Mosaic helps county planners, analysts and statisticians see how busy each area is, how phone lines move between counties and how the mobile network is doing…", then Start here (Map, Ask, Plan a clinic) and Why it is safe |
| Amina: clinic site in drought | 8 interactions, mouse only | **5**, keyboard possible (Plan a clinic → Example: three sites → run normal → Drought → run drought); result in one sentence |
| Otieno: biggest changes in Nairobi sub-counties | ≈ 35, not completable | **1** (Map). "Biggest changes in Nairobi" ranks every area, 4 weeks against 4, with an approx. margin and noise-level changes listed last |
| Wanjiru: this week's accuracy and method | 8 (6 pager clicks) | **2** (Catalogue → View details on the latest card); newest first, no paging |
| Board: budget this year, log intact | 2, plus reading 3 cards | **2** (Trust → Verify chain); "This year (2026): 28.00 of 32.00 privacy budget used, as a total per phone line across all datasets" is the first line of the budget |
| Ask: answer plus refusal | 3 | 3; the refusal now offers two questions about areas |
| axe (WCAG 2.2 AA tags), violations on 48 route × viewport × theme states | 0 | **0** |
| Routes with horizontal scroll at 390 px | 3 (Catalogue +204, Report +144, Forecasts +56 px) | **0** (wide tables scroll inside their own box) |
| Tab stops, desktop: Catalogue / Flows / Trust | 167 / 83 / 47 | **74 / 18 / 54** (Trust rises: 3 glossary terms, the summary cards and their links) |

### Golden path and tests

- `golden.spec.ts` and `twin.spec.ts` are unchanged. `smoke.spec.ts` has one change: the Flows h1 is now "Movement between counties" (UX-17). New: `twin-guided.spec.ts` (Example: three sites; keyboard-only Add site), both pass.
- In this sandbox, 7 Playwright tests fail on their last line only, `expect(errors).toEqual([])`, because the basemap host `tiles.openfreemap.org` is blocked here (`ERR_TUNNEL_CONNECTION_FAILED`). `main` fails the same 7 the same way. Every golden step before that line passes, including all axe checks.
- `make verify`: green (ruff, mypy, import-linter 6 kept, pytest 462 passed, Vitest 165 passed, artefact size 31 of 60 MB, budget check, audit chain 332 entries, leak scan 0 findings).

### Lighthouse (mobile, median of 3, production build, this sandbox)

`main` and this branch measured on the same machine, the same day (Lighthouse 13.8.0, software WebGL). Absolute scores differ from the laptop figures in `docs/perf.md`, so the comparison is between the two columns, not against that file.

| Route | Performance main → branch | Accessibility | CLS main → branch |
|---|---|---|---|
| `/` | 100 → 100 | 100 → 100 | 0 → 0 |
| `/map` | 100 → 100 | 100 → 100 | 0 → 0 |
| `/twin` | 99 → 97 | 100 → 100 | 0.022 → 0.091 |
| `/catalogue` | 100 → 100 | 100 → 100 | 0 → 0.002 |
| `/trust` | 97 → 97 | 100 → 100 | 0.091 → 0.091 |

No route falls below the targets in `docs/perf.md` (mobile ≥ 80, accessibility ≥ 95). `/twin` CLS rose to 0.091, still under the 0.1 "good" limit: the guided setup row and summary card load after the county data. Follow-up: reserve their height.

### Review and fact-check

- **Code review** (superpowers:requesting-code-review, independent reviewer on the whole diff): no critical issues. The statistics in `lib/changes.ts` and `lib/budget.ts`, the API-sourced alert threshold and the summary formatter were confirmed correct. Fixed: `<Term>` tip now always closes with Escape (WCAG 1.4.13); Figure tooltips say "margin of error (95%)" so "likely range" means only the forecast band; "not ranked" says why (hidden or missing); catalogue fetches once and filters in the browser; one cap total on Trust; "≈ N people (model estimate)"; Escape returns focus to the Menu button.
- **Fact-check of new copy** (the `/fact-check` command is not installed in this environment, so it was done by hand against `02-DP-SPEC`, `10-GUARDRAILS` and `CLAUDE.md`): network figures describe network sites (not "masts") and the "exact" claim was dropped; merged areas are combined with others in their county (02 §1), not "with a neighbour"; the phone-lines glossary now says each synthetic line stands for many real subscriptions. No guardrail words in `src` (glossary test enforces it). No new external facts were introduced, so no fact IDs were needed.

### Status of every finding

| ID | Status |
|---|---|
| UX-01 | Fixed (value sentence, Start here, Why it is safe). Guided tour **deferred**: the Start-here cards already take the judge to the three demo beats in one click, and Andre ranked the tour last |
| UX-02, UX-03, UX-12, UX-20 | Fixed (guided Twin, keyboard Add site, Example: three sites, summary sentences from API figures, honest back-test sentence). TWIN-BT logged in `docs/OPEN_QUESTIONS.md` |
| UX-04, UX-13, UX-15, UX-19 | Fixed (grouped Menu, no sideways scroll, numbers in tables not tab stops, compact banner) |
| UX-05 / D2 | Fixed ("Biggest changes in [county]", 4 v 4 or week on week, approx. margin, unit-tested) |
| UX-06, UX-07, UX-09 | Fixed (newest first and Latest releases; dataset-aware drawer; Trust cards and "This year") |
| UX-08, UX-10, UX-11, UX-14, UX-16, UX-17, UX-18, UX-21 | Fixed. UX-16: the h1 stays "Map explorer" because the golden path depends on it; the plain lede and the ranking carry the insight |

### Known follow-ups (not blockers)

- `/twin` CLS 0.091 (see above).
- Biggest changes loads 8 presence weeks per slider step; debounce or load on scroll if Render is slow.
- Defaults `NAIROBI = 47` and `DEFAULT_COUNTY = 23` are view constants; could move to config.
