# 10 — Guardrails (privacy, use, and anti-hallucination)

## A. Product guardrails (shown in UI `/trust` and enforced in code)
1. Synthetic data only; the banner is always visible.
2. Publish-once releases; no open query API; no endpoint that re-draws noise.
3. Minimum populations: merge before noise, suppress display below 20, alerts ≥ 5,000 people, twin outputs ≥ 5,000 people.
4. Prohibited uses (licence text and enforced checks): law enforcement, protest or crowd monitoring, crowd control, individual tracking or singling out, re-identification attempts, onward sale of releases, **credit scoring or lending decisions about individuals, and market-trading use** (ADR 0012).
5. M-PESA Economic Signals are open in this demo (ADR 0012) with safeguards: DP, publish-once and budgeted; lagged 4 weeks; county level at the finest; no merchant, agent or individual output; Ask refuses questions about specific businesses or people. Every economic view shows: "Demo only, synthetic data. A real launch of M-PESA economic indicators would require consultation with CBK and KNBS, embargo and lag rules, and is market-sensitive."
6. Every release, access, Ask question (hashed) and scenario run is audit-logged; the chain is verifiable in the UI.
7. AI and twin consume DP outputs only (import-linter). The twin models cohorts, never individuals.
8. Every twin output is labelled "Scenario, not prediction" with uncertainty bands and a link to the back-test.

## B. Language guardrails (UI copy and Ask Mosaic)
- Never say "anonymous", "impossible to re-identify" or "100% private". Say "differentially private with a documented privacy budget; risk is bounded, not zero."
- Never say or imply that real Safaricom or M-PESA data is used.
- Never say "Mosaic sells your data" or "marketplace"; say "insight releases".
- Economic figures are "transactions" or "index points", never shillings, sales, income or GDP. Never call the index a real M-PESA statistic.
- Facts only from VERIFIED_FACTS with their IDs.
- No claims about hosting timings or limits (Render) or third-party pricing (OpenFreeMap) in UI copy; those stay as engineering constraints in docs.

## C. Engineering anti-hallucination protocol (for Claude Code)
1. **Docs-first for every external API.** Before first use of a library, read its current docs (Firecrawl `read-docs`), pin the version, and write a 5-line smoke test of the exact call.
2. **No invented files, paths, env vars, CLI flags or endpoints.** Use those named in `docs/` or ask.
3. **Spec traceability.** Each PR or commit message references the spec section it implements (for example `02§5`).
4. **Show evidence.** Command output, test counts, screenshots (Playwright) for UI claims.
5. **Unknowns:** write `TODO(question): …` in `docs/OPEN_QUESTIONS.md` and stop to ask if the item blocks you.
6. **Numbers:** from config, a release, or VERIFIED_FACTS; never typed from memory.
7. **Self-review** with `superpowers:requesting-code-review` at each milestone; fix findings before moving on.
