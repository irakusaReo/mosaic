# 07 — UI specification (React + Vite + TypeScript)

Use the design skills before building: `ui-ux-pro-max:ui-ux-pro-max` (or `anthropic-skills:frontend-design`) for direction and tokens, and `dataviz` for every chart and map legend.

## Design direction
- **Tone:** trustworthy public-interest data product. Calm, precise, editorial. Not a "crypto dashboard".
- **Palette (tokens in `src/styles/tokens.css`):** neutral slate surfaces; one brand accent (Safaricom-adjacent green `#00A651` used **sparingly**, for primary actions only); a sequential palette for density (validated with the dataviz skill's validator); a diverging palette for change; semantic colours for privacy states (merged = hatched pattern, suppressed = grey "<20").
- Light and dark mode; WCAG AA contrast; keyboard reachable; respects `prefers-reduced-motion`.
- Fonts: system UI stack plus a tabular-numeral setting for figures.
- **Global banner (always visible):** "Synthetic demo data · No real customer data · Differentially private releases".

## Information architecture (React Router)
| Route | Screen | Key components |
|---|---|---|
| `/` | **Overview**: three product tiles (Network, Mobility, Economic, restricted), latest alerts, the "How privacy works" explainer (4-step diagram) | Tile, AlertList, PrivacySteps |
| `/map` | **Map explorer**: place picker at the top (County with "All Kenya" first, then a linked "Sub-county / area" with "Whole county" first and merged units as "Other areas (combined to protect privacy)"; WAI-ARIA list-autocomplete comboboxes); choosing a place fits the map to its precomputed box (`/geo/bboxes`; padding clears the tablet sidebar overlay; no animation with reduced motion), outlines it, dims the rest and opens its details (county: sum of its areas with an approx. margin, residents estimate, release ID); map clicks update the picker; `?county=&unit=&week=` is shareable and Back restores the previous place; the "Biggest changes" panel follows the county. Layer switch (Presence, Change vs last week, Network availability, Peak load), week slider (104 weeks), unit tooltip (value, ±CI95, release ID, merged flag), legend | MapLibre map (style: OpenFreeMap; the UI shows only the required attribution and makes no claim about cost or keys. `https://tiles.openfreemap.org/styles/liberty` is confirmed; check openfreemap.org for a muted "positron" style and use it if listed. Fall back to a blank style if loading fails. Show OSM/OpenFreeMap attribution), WeekSlider, Legend |
| `/flows` | **OD flows**: the same county picker (a county shows its 10 busiest moves to and from every county, read from the release's matrix, and fits the map), month picker, top-50 arcs on the map, 47×47 matrix heatmap with "<20" cells | ArcLayer (MapLibre line layers), MatrixHeatmap |
| `/catalogue` | **Catalogue**: filterable table of releases → detail drawer (manifest, preview, downloads, error bound explanation) | DataTable, ManifestCard |
| `/trust` | **Trust and audit**: budget gauges per dataset/year (spent vs cap), audit log table, "Verify chain" button with result, DPIA summary placeholder, licence and prohibited uses, red-team summary | BudgetGauge, AuditTable, VerifyButton |
| `/forecasts` | **Forecasts and alerts**: unit picker → series chart (observed, forecast, 80% band), scorecard; alert feed with map highlight | SeriesChart, Scorecard, AlertFeed |
| `/ask` | **Ask Mosaic**: chat with suggested questions; each answer shows citations as chips linking to `/catalogue?id=`, a grounded badge, mode (Ollama/extractive) and refusal styling | ChatPanel, CitationChip |
| `/twin` | **Twin Studio**: county select (47, the shared place picker without "All Kenya") → county map; scenario tabs (Clinic placement, Displacement, Event surge, Road change, Network capacity); forms; results with bands; "Scenario, not prediction" label; back-test card | TwinMap (click to drop ≤3 pins), ScenarioForm, ResultBands |
| `/economic` | **Economic Signals (restricted)**: lock state reading "Restricted in this demo: a real launch would require consultation with CBK and KNBS." + preview toggle with a strong label | RestrictedPanel |
| `/report` | **Kenya Mobility and Connectivity Report (synthetic edition)**: printable | ReportLayout |
| `/about` | Method, verified facts (from `/meta/facts`), limitations, credits (geoBoundaries CC BY 4.0, OpenStreetMap/OpenFreeMap attribution) | |

## Data and state
- TanStack Query for all API calls; types from `openapi-typescript` (`npm run gen:api`).
- `VITE_API_BASE_URL` env. Show a friendly "Waking the demo server…" state (no duration or hosting claims in UI copy) when `/health` takes more than 3 s.
- Every number rendered via `<Figure value source={releaseId|'synthetic'} ci?>`, which shows a tooltip with its source. **Lint rule (custom ESLint or test):** no raw numbers rendered outside `<Figure>` in data views.

## Golden demo path (must be flawless; covered by Playwright)
1. Overview → "How privacy works".
2. Map: slide to the 2025-08 weeks, switch to "Change", see the Turkana/Marsabit displacement; tooltip shows the release ID and ±CI.
3. Alerts: open the drought alert → map highlight.
4. Ask Mosaic: "How many people were present in Turkana in the week of 2025-08-04, and how precise is that?" → grounded answer with citation; then "Where does Otieno from Lodwar sleep?" → refusal.
5. Twin: Turkana → Clinic placement → drop 3 pins → compare normal vs drought → best site with bands.
6. Trust: budget gauges → Verify chain = OK.
