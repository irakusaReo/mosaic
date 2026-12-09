# P05 privacy review: `mosaic/dp` diff

Reviewer: Claude (privacy engineer role), 9 Dec 2026. `/privacy-review` is not in the repo
(`.claude/commands/` missing, PLAN R11), so this is a manual review of the diff
against 02 §3-5, CLAUDE.md §4 and docs/10-GUARDRAILS.md.

| # | Check | Result |
|---|---|---|
| 1 | Privacy map is checked by OpenDP and asserted at construction (`map(d_in) <= ε + 1e-12`) for presence, OD and M-PESA with config values | Pass (tests) |
| 2 | Noise scale = contributions/ε (counts) and clip/ε (sums); empirical std ≈ √2·scale | Pass (10,000 and 8,000 draws, within 5%) |
| 3 | Unknown bucket: dropped from output; labels outside the public key set raise before any noise is drawn | Pass |
| 4 | Module purity: no file I/O; imports only `mosaic.config` and OpenDP | Pass (grep + import-linter "DP core depends only on config KEPT") |
| 5 | Ledger arithmetic exact (integer milli-ε); exact cap passes, +0.001 fails; refused charge leaves no entry | Pass |
| 6 | Ledger append-only: entries are read-only views; duplicate release IDs refused | Pass |
| 7 | Uncapped datasets (network) accept only ε = 0 | Pass |
| 8 | **Found:** M-PESA sum sensitivity relied on callers clipping | Fixed: `clip_and_sum` helper (one row per SIM-week, clipped to [0, clip]) |
| 9 | **Found:** a ledger file could carry a raised cap | Fixed: `from_json(..., expected_caps=config)` refuses mismatched caps; replay refuses an overspent file |
| 10 | Count release assumes the caller bounded contributions (`d_in = contributions`) | Open for P06: the release step must call `bound_contributions` and a P06 test must prove it |
| 11 | CI half-width uses the continuous approximation while OpenDP samples discrete Laplace | Accepted: labelled "approx." (02 §4) |
| 12 | Noise is not seedable (cryptographic RNG) | Accepted by spec (02 §3); tests check distributions only |
