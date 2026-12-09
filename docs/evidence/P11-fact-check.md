# P11 fact-check: frontend copy (manual)

The `/fact-check` command is not in the repo (`.claude/commands/` does not exist), so this check was done by hand.
Each claim about the real world in `frontend/src` was checked against `docs/VERIFIED_FACTS.md`, and each privacy statement against `docs/10-GUARDRAILS.md`, `docs/02-DP-SPEC.md` and `docs/privacy-redteam.md`.
Status: VERIFIED (backed by a fact ID or a repo spec), FIXED (wording changed in this row) or UNVERIFIED (none left).

| # | Where | Claim | Status | Basis |
|---|---|---|---|---|
| 1 | Trust, DPIA | Kenya's DPA requires a DPIA for high-risk processing; the report is submitted before processing starts | VERIFIED | F-08 (s.31; Reg. 51–52, 60 days before) |
| 2 | Trust, DPIA | ODPC guidance notes on PETs and on AI | VERIFIED | F-09, F-10 |
| 3 | About, method | Post-processing cannot weaken a DP guarantee | VERIFIED | F-12 |
| 4 | About, credits; Report, sources; map attribution | geoBoundaries gbOpen KEN ADM1/ADM2, CC BY 4.0, listed on HDX | VERIFIED | F-17 |
| 5 | About, credits | Basemap: OpenFreeMap, © OpenMapTiles, data from OpenStreetMap contributors | VERIFIED | Same text the OpenFreeMap style puts in the map's attribution control (seen in p11-flows screenshots) |
| 6 | About, facts | Every fact listed, with its F-ID | VERIFIED | Rendered from `/meta/facts`, which serves VERIFIED_FACTS.md |
| 7 | Economic, Catalogue drawer | "Restricted in this demo: a real launch would require consultation with CBK and KNBS." | VERIFIED | 10-GUARDRAILS, exact copy |
| 8 | Trust, licence | Prohibited uses: law enforcement, protest or crowd monitoring, crowd control, tracking or singling out, re-identification, onward sale | VERIFIED | 10-GUARDRAILS |
| 9 | Overview, Trust | "risk is bounded, not zero"; no "anonymous", "impossible to re-identify", "marketplace", hosting or pricing claims | VERIFIED | 10-GUARDRAILS; grep of `frontend/src` for those words finds none |
| 10 | Trust, About | Budget caps are demo settings; real values set through the DPIA and the advisory board | FIXED | 02-DP-SPEC line 4 asks the UI to say this; the first draft said "a DPIA" only and named no board |
| 11 | Trust, red team | Attacker "knows everyone except one person" | FIXED | The red-team attacker knows every **SIM** except one; reworded |
| 12 | Trust, red team | A year of releases raises the risk | FIXED | First draft implied the risk stayed at the predicted level overall; now says a single release barely beats a coin toss (AUC 0.562, at the ε = 0.25 bound) and a full year does much better (AUC 0.83), as `docs/privacy-redteam.md` reports |
| 13 | Trust, red team | Leak scanner checks SIM identifiers, coordinates finer than unit centres, day-level timestamps | VERIFIED | `mosaic/releases/leakscan.py` checks forbidden_name, coordinates, day_timestamp |
| 14 | Overview, privacy steps | Merge small areas, add noise once, annual caps, publish once with no query API and a signed audit log | VERIFIED | 02-DP-SPEC; API serves files only (CLAUDE.md §4); audit is Ed25519 hash chain (02 §8) |
| 15 | All screens | Every number has a source label | VERIFIED | `mosaic/no-raw-numbers` lint rule plus the DOM scan in `App.test.tsx` on every route |

No UNVERIFIED items remain. No `TODO(fact)` in user-facing text: `grep -rn "TODO(fact)" frontend/src` finds nothing.
