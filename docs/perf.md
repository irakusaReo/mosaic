# Performance notes

## API memory (P09)

The target is Render free: 512 MB, and the API must stay below `config.api.rss_limit_mb` = 300 MB after warm-up. `tests/api/test_api.py::test_memory_after_warm_up_is_bounded` enforces this on every `make test`.

**How it was measured.** `uv run python scripts/api_rss.py` starts the app in a fresh process (on the laptop, Python 3.12, FastAPI 0.166). It then makes the typical demo calls twice:
- health
- both geo layers
- a catalogue page
- the presence week and series
- OD
- network
- M-PESA preview
- budget
- audit page
- national report

On each pass it also requests all 104 presence weeks, which fills the release-table LRU (`config.api.table_cache_size` = 64).

| Point | RSS |
|---|---|
| Interpreter, pandas, pyarrow and FastAPI imported | 143 MB |
| App created (catalogue not yet loaded) | 150 MB |
| After 2 × 116 calls (warm) | 210 MB |
| **Peak during the run (`VmHWM`)** | **212 MB** |

Most of the memory comes from the imports. The caches add about 60 MB: 332 manifests, the presence series frame (30,056 rows), up to 64 parsed tables, and the GeoJSON layers (about 1.3 MB on disk).

**Limits of this measurement.**
- Peak is the process's own high-water mark (`VmHWM`). `ru_maxrss` is not used: on Linux it keeps the parent's peak across fork/exec, so a run started from pytest reported pytest's 316 MB instead.
- It uses one process, as on Render free.
- uvicorn with `--workers N` would multiply the figure.
- `--reload` (used by `make api` for development) adds a watcher process that does not run on Render.

## Twin scenarios (P17, 05 §6)

Turkana (459 cohorts) and Nairobi (the largest county, 1,200 cohorts), 10 replications, 8-week horizon, laptop, Python 3.12, Mesa 3.5.4. "Cold" rebuilds the county context (calibration JSON, polygons, cached baseline runs); "warm" reuses the LRU entry (≤ 10 counties). Memory is the tracemalloc peak of a cold run. Limits: 3 s locally and 150 MB.

| County | Scenario | Cold (s) | Warm, best of 3 (s) | Peak memory, cold (MB) |
|---|---|---|---|---|
| Nairobi | displacement | 1.40 | 0.82 | 3.7 |
| Nairobi | event_surge | 1.53 | 0.69 | 6.0 |
| Nairobi | facility_placement | 0.06 | 0.01 | 3.3 |
| Nairobi | network_capacity | 0.84 | 0.01 | 3.7 |
| Nairobi | road_change | 1.93 | 1.42 | 5.8 |
| Turkana | displacement | 0.38 | 0.42 | 3.2 |
| Turkana | event_surge | 0.56 | 0.28 | 4.0 |
| Turkana | facility_placement | 0.06 | 0.01 | 3.2 |
| Turkana | network_capacity | 0.49 | 0.00 | 3.2 |
| Turkana | road_change | 0.66 | 0.60 | 4.6 |

`tests/twin/test_scenarios.py` checks both limits for every row on each `make test` (`test_each_scenario_is_fast_and_small`: cold timing and tracemalloc peak), and `test_scenario_benchmark` records pytest-benchmark statistics (3 warm rounds, max ≤ 3 s). On Render free (P20) a facility_placement run takes 0.34 to 0.40 s, well under the 15 s limit; see "Deployment" below.

**The one optimisation, with its profile.** cProfile of the agent step loop (Nairobi, 10 replications × 8 weeks, baseline kernel), before and after the change in `mosaic/twin/model.py`:

| Version | Time under cProfile | Top cost (tottime) |
|---|---|---|
| Before (631a91b) | 3.65 s | `position_in` 1.05 s (one `rng.integers` call per move), `step` 0.76 s, `ndarray.searchsorted` 0.40 s (one call per agent-step) |
| After | 1.72 s | `position_in` 0.29 s, `step` 0.23 s, `uniform` 0.15 s (block draws) |

The change draws uniforms in blocks of 4,096 from the model's own seeded generator and uses `bisect` on list kernels, so per-agent numpy calls go away. Results stay deterministic per seed (the determinism tests pass); the random stream differs from the P16 build. Nothing else was optimised.

## Lighthouse, mobile (P19)

Gate 5 targets (08): Performance ≥ 80 and Accessibility ≥ 95 on `/`, `/map` and `/twin`.

**How measured:** Lighthouse 13.8.0, default mobile form factor (simulated slow 4G, 4× CPU slowdown), headless Chrome.
- Target: a production build (`npm run build`, then `vite preview` on :4173) against the local API (`MOSAIC_LLM_PROVIDER=extractive`).
- Each score is the median of 3 runs.
- Script: `frontend/scripts/lighthouse.mjs`. Raw summary: `docs/perf/lighthouse.json`.
- Date: 2026-12-10.

Final runs after the P19 follow-up (software WebGL / hardware GPU):

| Route | Performance (runs) | Accessibility | LCP | TBT | CLS | Gate 5 |
|---|---|---|---|---|---|---|
| `/` | **87** (81, 87, 93) / **90** (89, 90, 91) | **100** | 0.77 s | 0.53 / 0.40 s | 0.002 | met |
| `/map` | **69** (68, 69, 70) / **71** (70, 71, 71) | **100** | 0.77 s | 12.7 / 2.4 s | 0.037 | Performance **accepted at about 70** (decision below) |
| `/twin` | **85** (82, 85, 86) / **89** (85, 89, 91) | **100** | 2.3 / 2.5 s | 0.54 / 0.37 s | 0 | met |

### Before the P19 fixes
- `/` scored 75, `/map` 70 and `/twin` 81, with a single 1.9 MB script bundle.
- Accessibility was already 100 on all three.

### What changed
1. **Route splitting.** Every screen except the overview loads on demand (`React.lazy` in `App.tsx`). A fallback shows the page heading and summary at once. The first-screen script went from 1.9 MB to 326 kB.
2. **Lazy maps.** MapLibre (about 1 MB) loads after the page text and controls, on both `/map` and `/twin`.
3. **API gzip.** Responses of at least `config.api.gzip_min_bytes` (1,024 bytes) are gzipped. `geo/units` went from 928 kB to 244 kB over the wire. Test: `tests/api/test_api.py::test_large_responses_are_gzipped`.

### Why `/map` is still below 80
- `/map` loses its score on Total Blocking Time (about 3.2 s). Its LCP is already 0.77 s.
- **The basemap is not the cause.** A run with OpenFreeMap requests blocked was no better (TBT 6.1 s, score 69).
- **Where the time goes.** A CPU profile at 4× slowdown puts about 3.7 s in native "(program)" time during MapLibre's first renders of the 289 unit polygons. That is WebGL drawing, which headless Chrome runs in software (SwiftShader). A real phone draws with its GPU.
- **Tried and dropped.** Turning off the label fade (`fadeDuration: 0`) made no difference, so it was reverted.
- **Options left**, each a product change, so they are logged in `docs/OPEN_QUESTIONS.md` for a decision:
  - simplify the unit geometry further;
  - draw the map only after the first tap;
  - accept 70 for the map route.

### P19 follow-up: Andre's decision (10 Dec 2026)
**The decision:** no tap gate; build display-only geometry; keep gzip and caching. The target is ≥ 80, and ≥ 75 is accepted with the reason recorded.

**What was done:**
- `data/geo/release_units.display.geojson` (`mosaic geo display`, also built by `make geo`) uses `shapely.coverage_simplify`, which keeps shared edges shared, at `geo.display_tolerance_deg` = 0.01°. Coordinates are quantised to 4 dp.
- The file went from 928 kB to 263 kB on disk and from 244 kB to 61 kB gzipped. It has the same 289 units and properties and is still a valid coverage. Tests: `tests/geo/test_display.py`, plus `tests/api/test_api.py::test_geo_units_is_the_display_file_gzipped_and_cached`.
- `/geo/units` serves the display file, gzipped, with `Cache-Control: public, max-age=86400`. The twin and every point-in-polygon check still read the full file, and a test enforces this.
- MapLibre and the map route were already loaded on demand (`React.lazy`).

**Result:** `/map` stays at 69 to 71, below even the 75 floor, so **Gate 5 is not met for `/map`**.

**Why the smaller geometry did not move the score:**
- A Chrome trace shows the long tasks are not data handling.
- In headless Chrome, WebGL runs in software (SwiftShader), and each MapLibre frame is read back to the CPU (`GLES2::ReadPixels` inside `Commit`). That costs 0.4 to 1.3 s per frame at 4× slowdown.
- With the laptop's GPU (`LH_GPU=1`: ANGLE with Vulkan on Intel HD 520), TBT drops from about 3 to 13 s to about 2 to 2.5 s. The score is still about 71.
- What remains is MapLibre's first render and shader compilation (`_render`, `getProgram`: about 1.3 s at 4×) plus React's first render of the page (about 0.7 s at 4×).

**Tried and reverted, because they made no difference:**
- `pixelRatio: 1`: 71.
- A thinned basemap (water, boundaries and place names only): 69 to 71.
- No label fade.

### Decision: accept about 70 for `/map` on mobile (Andre, 10 Dec 2026)
**What was decided:**
- `/map` on Lighthouse mobile is **accepted at about 70**. No static mobile fallback will be built.
- Every other route keeps the original targets: mobile Performance ≥ 80 and Accessibility ≥ 95.
- Desktop must reach Performance ≥ 90.

**Mobile scores per run (Lighthouse 13.8.0, median of 3):**

| WebGL | Run 1 | Run 2 | Run 3 | Median |
|---|---|---|---|---|
| Software (SwiftShader) | 68 | 69 | 70 | **69** |
| Laptop GPU (`LH_GPU=1`) | 70 | 71 | 71 | **71** |

**Why the score is lower:** MapLibre draws the map with WebGL. Lighthouse's mobile mode simulates a mid-range phone, with 4× CPU slowdown and a throttled slow-4G network. On that simulated phone, MapLibre's first render and shader compilation block the main thread for about 2 to 2.5 s even with a real GPU. Total Blocking Time is the only metric that fails; LCP is 0.77 s.

**Optimisations already applied:**
- Display-only simplified geometry: 289 units, 263 kB on disk, 61 kB gzipped, coordinates to 4 dp. The full file stays for the twin and point-in-polygon checks.
- The map route and MapLibre are lazy-loaded.
- Gzip and cache headers on `/geo/units` (`Cache-Control: public, max-age=86400`).
- Route code-splitting, which cut the first-screen script from 1.9 MB to 326 kB.

## Lighthouse, desktop (P20 follow-up, 10 Dec 2026)
**How measured:**
- Lighthouse 13.8.0 with its own desktop config (`LH_DESKTOP=1`: desktop screen and desktop throttling).
- Same production build and local API as the mobile runs.
- Each score is the median of 3 runs.
- Raw summaries: `docs/perf/lighthouse-desktop-gpu.json` and `docs/perf/lighthouse-desktop.json`.

| Route | Performance, laptop GPU (runs) | Performance, software WebGL (runs) | Accessibility | LCP | TBT, GPU / software | CLS | Desktop ≥ 90 |
|---|---|---|---|---|---|---|---|
| `/` | **100** (99, 100, 100) | 100 (100, 100, 100) | **100** | 0.21 s | 0.00 / 0.06 s | 0.003 | met |
| `/map` | **98** (97, 98, 98) | 68 (65, 68, 70) | **100** | 0.22 s | 0.08 / 2.5 s | 0.054 | met with the GPU |
| `/twin` | **100** (99, 100, 100) | 100 (100, 100, 100) | **100** | 0.72 s | 0.02 / 0.02 s | 0 | met |

The GPU column is the one that counts, because desktop browsers draw WebGL on the GPU.

The software column is a limitation of headless Chrome, not of the page. Without a GPU it draws WebGL in SwiftShader and copies every map frame back to the CPU, which costs about 2.5 s of blocking time on `/map`. The other two routes draw no WebGL until later, which is why they score the same either way.

`docs/perf/lighthouse.json` holds the mobile software-WebGL runs and `docs/perf/lighthouse-gpu.json` the mobile GPU runs.

## Lighthouse after the DIRA PRO restyle and sidebar (15 Dec 2026)

Lighthouse 13.8.0, production builds of main (6772e17) and the branch served side by side on the same cloud sandbox,
software WebGL, median of 3. The sandbox is faster than the laptop above, so compare the two columns with each other,
not with the P19 tables. Full table and explanation: `docs/ux/compare-dira.html`.

| Route | Mobile, main / branch | Desktop, main / branch | Mobile LCP, main / branch |
|---|---|---|---|
| `/` | 100 / 99 | 100 / 100 | 0.75 / 0.76 s |
| `/map` | 100 / 97 | 100 / 100 | 0.75 / 2.4 s |
| `/twin` | 97 / 96 | 83 / 100 | 2.1 / 2.6 s |
| `/flows` | 99 / 99 | 100 / 99 | 0.76 / 0.76 s |

Accessibility 100 everywhere. The mobile LCP rise comes from the Figtree web font files in Lighthouse's simulated slow-4G
critical path (main loads no web font); a throttled real-browser trace of `/map` paints the same paragraph at 0.30 s
against 0.24 s. Self-hosting fewer weights, or `font-display: optional`, would recover it if it matters.

## Deployment (P20, 10 Dec 2026)

API on Render free (Frankfurt, 0.1 CPU, 512 MB) at https://mosaic-api-o2r5.onrender.com; web on Vercel at https://mosaic-xi-three.vercel.app.

| Measure | Result |
|---|---|
| Cold start: first `/api/v1/health` after more than 15 minutes idle (18:56 UTC) | **43.6 s** to first byte (HTTP 200) |
| `/health` once warm | 0.36 s |
| Twin `facility_placement`, Turkana (2 sites) and Nairobi (1 site) | 0.34–0.40 s each, against the 15 s Render limit (05) |
| API memory, runtime-only install booted locally with the production flags | 300 MB peak after health, scenario, Ask, report and audit verify (512 MB limit) |
| Boot to first healthy response, local runtime-only install | 10 s |

The UI shows "Waking the demo server…" once `/health` takes more than 3 s (07). On demo day, open the site at least a minute before presenting (09).

## Rescale to N = 20 (ADR 0011, 15 Dec 2026)

Measured in the cloud dev container (4 vCPU, 16 GB), dev audit key, so the data was not committed.

| Step | Wall time | Peak RSS | Notes |
|---|---|---|---|
| `make synth` | 46.9 s (48.9 s rerun) | 1,374 MiB (1,345 MiB rerun) | 2,029,627 synthetic lines; presence and M-PESA truth streamed, one row group per week; 1.6 GB on disk (gitignored) |
| `mosaic releases build --rebuild` | 672 s | about 1,250 MB | presence about 6 s per week (104 weeks), then OD, M-PESA, network |
| `make ai twin` | 76 s | not measured | forecasts, alerts, calibration, Ask index, 47 twin calibrations and the back-test |
| `make verify` | about 4 min | not measured | 486 pytest, 276 Vitest; artefacts 33 MB of the 60 MB budget |

Both limits in ADR 0011 §3.4 (5 minutes and 2 GB for `make synth`) hold at N = 20, so N stays at 20.

## Economic Signals (ADR 0012, 24 Dec 2026)

Measured in the cloud dev container (4 vCPU, 16 GB), dev audit key, so the data was not committed.

| Step | Wall time | Peak RSS | Notes |
|---|---|---|---|
| `make synth` | 80.6 s | 1,091 MiB | now with five categories and five value bands |
| `mosaic releases build --rebuild` | 478 s | not measured | 455 releases, up from 332 |
| `scripts/api_rss.py` (120 calls per pass, no Ask or twin) | 5 s | 228.5 MB | limit 300 MB |
| Economic shock, four counties, warm | 0.04 s | not measured | limit 3 s |
| Event surge with economic output, Nairobi | 0.32 s | not measured | limit 3 s |

**Memory with Ask and the twin.** Ask loads its index on the first question. In one process, resident memory goes from 201 MB (all pages) to 340 MB after one question and 354 MB after 12 counties and 100 weeks of presence. The server used for the full browser suite peaked at 443 MB (`VmHWM`). Render free has 512 MB, so the margin is thin. The Ask corpus grew from 13.4 MB to 18.1 MB with the economic documents; shrinking it is the first thing to try if Render restarts.

Sizes: `data/releases` 14 MB, `data/artifacts` 29 MB, `data/geo` 3 MB, against the 60 MB budget.
