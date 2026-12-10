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
