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

Largest county (Nairobi, 1,200 cohorts, 10 replications, 8-week horizon), laptop, Python 3.12, Mesa 3.5.4. "Cold" rebuilds the county context (calibration JSON, polygons, cached baseline runs); "warm" reuses the LRU entry (≤ 10 counties). Memory is the tracemalloc peak of a cold run.

| Scenario | Cold (s) | Warm (s) | Peak memory (MB) |
|---|---|---|---|
| facility_placement | 0.16 | 0.02 | 3.3 |
| displacement | 1.14 | 1.03 | 3.7 |
| event_surge | 1.95 | 0.70 | 5.9 |
| road_change | 1.98 | 1.88 | 5.8 |
| network_capacity | 1.13 | 0.02 | 3.6 |

The limit is 3 s locally and 150 MB. `tests/twin/test_scenarios.py` checks both on every `make test` (cold timing, tracemalloc peak), and `test_scenario_benchmark` records pytest-benchmark statistics (3 warm rounds, max ≤ 3 s). The step loop draws uniforms in blocks of 4,096 from the model's seeded generator and uses `bisect` on list kernels; this cut road change from 4.0 s to 1.7 s with the same seeds. The 15 s limit on Render free is not measured yet; that happens at deployment (P20).
