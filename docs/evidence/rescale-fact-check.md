# ADR 0011 rescale fact-check: new and changed copy (manual)

The `/fact-check` command is still not in the repo (`.claude/commands/` does not exist), so this check was done by hand, as in `P11-fact-check.md`.
Each real-world claim added or changed by the rescale (UI, API notes, Ask corpus, release notes, demo script, specs) was checked against `docs/VERIFIED_FACTS.md`.
Status: VERIFIED (backed by a fact ID or a repo spec), FIXED (wording changed in this row) or UNVERIFIED (none left).

| # | Where | Claim | Status | Basis |
|---|---|---|---|---|
| 1 | About, method; demo script 0:00 | The synthetic world is sized to Safaricom's reported Kenya one-month active customers (40.61M) and M-PESA customers | VERIFIED | F-19 (HY27, Kenya table; 44.47M is Group and is not used) |
| 2 | About, method; demo script 0:00; 03 §1 step 5a | Counties follow the KNBS 2026 county population projections | FIXED | First written as "interpolated, no 2026 column"; KNBS Vol. XVI Appendix 5 publishes 2026 county figures, now used as published (F-21); national 54,227,015 is F-20 |
| 3 | About, demo script 1:45, glossary, API `meta.scale_note`, release `scale_note` | Multiplying a DP count and its margin by N after the noise costs no privacy budget | VERIFIED | F-12 (post-processing) |
| 4 | Demo script 1:45 | "Each synthetic line stands for 20 real lines" | VERIFIED | `config/mosaic.yaml` `synth.scale_n: 20` (ADR 0011 §3.4, approved) |
| 5 | Glossary "Phone lines (scaled estimate)" | "Each synthetic line stands for a fixed number of real lines" | FIXED | The old text said the counts were "far smaller than real ones"; that is no longer true once the UI scales them |
| 6 | About, limitations | Counts are estimated phone lines built from synthetic data, not real counts and not people | VERIFIED | ADR 0011 §3.5; 10-GUARDRAILS (D1: a line is not a person) |
| 7 | Ask corpus, calibration docs | National and county people estimates are compared with the KNBS 2026 county projections (national = their sum) | FIXED | Cited F-21 for the county sum instead of F-20, since the two differ by 17 people |
| 8 | 03 §2.2 | M-PESA customers exceed one-month active lines, so M-PESA is not a subset of lines | VERIFIED | F-19 (42.31M > 40.61M); the two-customer model itself is marked ASSUMPTION |
| 9 | 02 §1 | Merge threshold stays at 100 synthetic lines; Wundanyi un-merges, giving 290 units | VERIFIED | `data/geo/release_units.parquet` (290 rows), ADR 0011 §3.6 |

No UNVERIFIED items remain. `grep -rn "TODO(fact)" frontend/src mosaic docs/11-DEMO-SCRIPT.md` finds nothing.
