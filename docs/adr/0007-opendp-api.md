# ADR-0007: OpenDP API used by `mosaic.dp`

- Status: accepted (P05, 9 Dec 2026)
- Library: `opendp==0.16.0` (pinned in `pyproject.toml`, `pipeline` extra)
- Sources read: docs.opendp.org/en/stable (build of 6 Dec 2026, v0.16.0) — `opendp.mod`, `opendp.domains`,
  `opendp.metrics`, `opendp.transformations`, `opendp.measurements`, `opendp.accuracy`.

## Exact signatures (Python, v0.16.0)

| Call | Signature | Notes |
|---|---|---|
| `dp.enable_features` | `enable_features(*features)` | `"contrib"` is required by every constructor below |
| `dp.atom_domain` | `atom_domain(bounds=None, nan=None, T=None)` | for `T=float`, `nan` defaults to true, so pass `nan=False` |
| `dp.vector_domain` | `vector_domain(atom_domain, size=None)` | |
| `dp.symmetric_distance` | `symmetric_distance()` | input metric for labelled records |
| `dp.l1_distance` | `l1_distance(T)` | input metric for the M-PESA sum vector |
| `dp.t.make_count_by_categories` | `make_count_by_categories(input_domain, input_metric, categories, null_category=True, MO='L1Distance<int>', TOA='int')` | used as `dp.t.then_count_by_categories(categories=...)` |
| `dp.m.make_laplace` | `make_laplace(input_domain, input_metric, scale, k=None, MO='MaxDivergence')` | vector input needs `l1_distance(T)`; `scale == std / sqrt(2)`; sampling is discrete Laplace internally |
| `Measurement.map` | `map(d_in)` | returns ε for `MaxDivergence` |
| `dp.laplacian_scale_to_accuracy` | `laplacian_scale_to_accuracy(scale, alpha, T=None)` | continuous approximation, labelled "approx." in the UI |

## Behaviour confirmed by a local probe (`uv run python`, opendp 0.16.0)

- `vector_domain(atom_domain(T=str)), symmetric_distance() >> then_count_by_categories(categories=C) >> then_laplace(scale=c/ε)`:
  `map(d_in=1) = 0.25` at ε = 0.25, c = 1; `map(d_in=4) = 0.5` at ε = 0.5, c = 4.
- **Unknown bucket:** with the default `null_category=True` the output has `len(C) + 1` entries; the
  last counts every label not in `C`. Example: `["a", "zzz", "zzz"]` with `C = [a, b, c]` gives
  `[1, 0, 0, 2]`. The carrier type is integer, so noisy counts are integers.
- `make_laplace(vector_domain(atom_domain(T=float, nan=False)), l1_distance(T=float), scale=20/0.25)`:
  `map(d_in=20.0) = 0.25`.
- `laplacian_scale_to_accuracy(4.0, alpha=0.05) = 11.98…` (= 4·ln 20).

## Decisions

1. `mosaic.dp` builds the whole chain inside OpenDP and asserts `meas.map(d_in=contributions) <= ε + 1e-12`
   at construction, so the library checks the privacy map.
2. The unknown bucket is **dropped** from every release. Callers only pass labels from the public key set,
   so its true count is 0. Because the bucket is noisy, its noisy value is not checked; instead the
   pure helper `count_unknown_labels` lets the release step assert the *true* unknown count is 0
   before calling the measurement.
3. OpenDP's RNG is not seedable, so tests check distributions (noise std ≈ √2·scale), never exact values.
