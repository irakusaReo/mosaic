# P08 whole-repo privacy review

The `/privacy-review` command is not in this repo (`.claude/commands/` does not exist), so this review was done by hand on 2026-12-10. Each finding was checked against the code before acting on it.

## Checks run

- Tracked files that mention `raw_synthetic`: only `.gitignore`, the pre-commit guard, `CLAUDE.md`, `mosaic/synth`, `mosaic/releases/build.py` and tests. `mosaic/config.py` builds the path itself.
- Files tracked under `.keys/`, `data/raw_synthetic/` or `data/runtime/`: **0**.
- Private-key material in the tree: none. The only match is the empty `MOSAIC_AUDIT_SIGNING_KEY=` line in `.env.example`.
- Raw path read outside `mosaic/synth` and `mosaic/releases`: none.
- Leak scan of `data/releases`: 998 files, 0 findings (see `docs/privacy-redteam.md` §4).
- import-linter: 4 contracts kept.

## Findings

| # | Finding | Decision |
|---|---|---|
| F1 | Nothing stopped `mosaic.api` importing `mosaic.dp` or `mosaic.releases`. If it did, it could draw fresh noise per request (02 §9.4). | **Fixed.** New import-linter contract `api-serves-files-only`. A probe file in `mosaic/api` breaks it; with the probe removed, all 4 contracts are kept. |
| F2 | The raw-path boundary test only covered `mosaic/`. `scripts/` was not checked. | **Fixed.** `tests/test_boundaries.py` now lets only `scripts/redteam.py` mention the raw path, and checks that the package never imports the script. A probe script makes the test fail. |
| F3 | `mosaic releases build` prints a truth table for Turkana's drought peak week, which also appears in `docs/evidence/P06.txt`. | **Kept.** The P06 acceptance asked for it. The data is synthetic and labelled SYNTHETIC, and no SIM identifiers appear. Remove it before anything ever runs on non-synthetic data. |
| F4 | Composition over a year: ε = 13 a year per dataset lets an all-knowing attacker reach an AUC of about 0.83 over 52 weeks. | **Documented** in `docs/privacy-redteam.md` (Limits 1 and 2). This is a policy choice set by the 02 §2 caps, so it is for the product owner, not a code change. |
| F5 | Restricted M-PESA releases are committed to the repo like every other release. | **Deferred to P09.** The restriction must be enforced at the API; it is on the API checklist in the red-team report. |
| F6 | The sim_idx overlap check is skipped when the raw world is not built (for example in CI). | **Kept.** The skip is visible: the leak scan prints `"sim_id_check": false` and pytest reports the test as skipped. The name, coordinate and date checks still run. |
