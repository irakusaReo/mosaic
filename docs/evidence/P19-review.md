# P19 review: code review, privacy review and fact check (10 Dec 2026)

**How the reviews were done:**
- The code review used `superpowers:requesting-code-review` on the whole repository (root `d3c39b4` to the working tree) against CLAUDE.md, `docs/10-GUARDRAILS.md` and `docs/08-TEST-PLAN.md`.
- `/privacy-review` and `/fact-check` are not in the repo (`.claude/commands/` is missing; see OPEN_QUESTIONS). Both were done by hand to the same brief.
- Every finding was triaged with `superpowers:receiving-code-review`. Each one is either fixed, with a test where the behaviour changed, or justified in `docs/OPEN_QUESTIONS.md` under "P19 review triage".

No reviewer found a **Critical** issue.

## Code review

| # | Sev. | Finding | Outcome |
|---|---|---|---|
| R1 | Important | The 16 KB body cap was checked only on `Content-Length`, so a chunked body bypassed it | **Fixed.** `BodyCap` ASGI middleware counts the bytes. Test: `test_body_cap_holds_without_content_length` |
| R2 | Important | `/twin/{c}`: with exactly one unit under 5,000, `suppressed_population`, `P_c − shown` and the unit's shares give it back | **Fixed.** Complementary suppression (the hidden set always sums to ≥ floor); shares are null when hidden. Test: `test_twin_county_cannot_be_differenced_to_one_small_unit` |
| R3 | Important | Per-IP limits become one global bucket behind Render's proxy; `_ASK_HITS` never pruned | **Fixed.** The 09 start command adds `--proxy-headers --forwarded-allow-ips='*'`; idle keys are pruned |
| R4 | Important | Downloads were not rate-limited, and each audit append re-read the whole log | **Fixed.** `api.access_rate_limit_per_minute` (60) on downloads and synthetic trips; the writer is opened once. Tests: `test_access_routes_are_rate_limited`, `test_runtime_audit_reads_the_log_once`. Paging `/privacy/audit` is left open |
| R5 | Important | `make all` stops at `releases` on the committed (full) ledger | **Open, decision needed** (see OPEN_QUESTIONS). From a clean clone it runs green (see `P19.txt`) |
| R6 | Minor | Hard-coded tunables | **Fixed:** the Ask 429 message reads config; report top flows comes from `api.report_top_flows`. **Open:** the M-PESA bias text in committed manifests; front-end mirrors |
| R7 | Minor | API loads a committed pickle | **Open** (P20 proposal) |
| R8 | Minor | `/mpesa` and `/report/national` raised 500 with no releases; 429 and 503 had no titles | **Fixed** (503 with a reason; titles added) |
| R9 | Minor | A missing calibration file gave 422 instead of 404 | **Fixed** (404 before running) |
| R10 | Minor | 08 Gate 5 still said "AI routes pending" | **Fixed** in 08 |
| R11 | Minor | `lighthouse.mjs` relied on an undeclared `chrome-launcher` and hard-coded the version | **Fixed** (pinned devDependency; version read from the result) |

## Privacy review

| # | Sev. | Finding | Outcome |
|---|---|---|---|
| A1 | Important | Catalogue preview printed `value` and `noisy_value` (for example 12) next to "<20" for suppressed OD rows | **Fixed.** `lib/suppress.ts` `previewValue` shows them as "<20". Tests in `suppress.test.ts` |
| A2 | Important (latent) | The ±CI tooltip on a suppressed presence value gave the hidden value back; the forecast chart plotted suppressed weeks | **Fixed.** `Figure` never shows a CI when suppressed; `PresenceFigure` passes none; `SeriesChart` leaves a gap. Test in `Figure.test.tsx` |
| A3 | Important | Ask answered "Where is my husband…", "movements of customer 12345", "whereabouts of…", "exact count without noise" | **Fixed.** Wider `individual` and `raw_data` rules; 6 refusal cases and 2 allowed aggregate cases added to `test_ask_units.py` |
| A4 | Minor | The leak scanner skips `ask_index.pkl` | **Open** (with R7) |
| A5 | Minor | The boundary test did not cover `frontend/scripts` or `mosaic.synth` imports in `scripts/` | **Fixed.** Two new tests in `tests/test_boundaries.py` |
| A6 | Minor | `mosaic audit keygen` prints the private key (by design, per BUILD-PROMPTS) | **Open, decision needed** before P20 |
| A7 | Minor | Hard-coded "20 per minute" message | **Fixed** (same as R6) |

Checks that passed:
- import-linter: 6 contracts kept.
- Budget check: 332 releases, all within caps.
- Leak scan: 1,054 files, 0 problems.
- No free-form query endpoints. M-PESA is gated and left out of Ask.
- GZip and CORS expose nothing.
- No `.env`, `.keys/` or `data/raw_synthetic` file has ever been committed.

## Fact check

`TODO(fact)` appears only in rule text, never in user-facing copy. The P11 citations (F-08, F-09, F-10, F-12, F-17) still hold.

| # | Sev. | Finding | Outcome |
|---|---|---|---|
| B1 | Minor | Ask calibration docs stated census figures without `[F-05]` | **Fixed** in `corpus.py`; Ask index rebuilt |
| B2 | Minor | The demo script said "have worked on mobile data … since 2019", more than F-06 supports | **Fixed** to F-06's wording |
| B3 | Minor | The area bound in 03 (indexed by Ask) read like a fact | **Fixed**: now labelled as an engineering sanity bound |
