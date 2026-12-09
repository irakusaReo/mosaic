# Architecture decision records (initial set)

Add new ADRs as `docs/adr/NNNN-title.md` using the same format: Context · Decision · Consequences.

## ADR-0001: Synthetic data only
**Context:** a demo, with no access to Safaricom data, and real data would require a DPIA [F-08]. **Decision:** generate a synthetic world calibrated to public census totals [F-05]; label everything. **Consequences:** validation numbers prove the pipeline, not real-world accuracy; the UI and Ask must say so.

## ADR-0002: Publish-once central DP with OpenDP
**Context:** an open query API exhausts any budget; Mosaic's model is "publish once, license many". **Decision:** a fixed catalogue; OpenDP `count_by_categories` + Laplace with a library-checked privacy map; basic composition ledger per dataset and year. **Consequences:** releases are not bit-reproducible (cryptographic RNG); tests are distributional.

## ADR-0003: Signed hash-chain audit log, not blockchain
**Context:** the older docs proposed ERC-1155/IPFS/Chainlink, with crypto-asset exposure, undeletable copies and buyer leakage. **Decision:** an append-only JSONL with SHA-256 chaining and Ed25519 signatures; verify in the UI. **Consequences:** tamper-evident, cheap, private; no public anchoring (optional later).

## ADR-0004: Ollama locally, extractive fallback, grounding validator
**Context:** the free requirement; Render can't run an LLM; hallucination risk. **Decision:** a provider interface {ollama, extractive}; JSON-schema answers; every number validated against retrieved docs; fallback on failure. **Consequences:** the public demo is extractive; the live LLM runs locally.

## ADR-0005: Mesa twin seeded only from DP outputs
**Context:** the twin must not memorise individuals [F-12]. **Decision:** cohort agents built from DP presence/OD plus census; Mesa 3.x; replications for bands; back-test on the injected drought. **Consequences:** coarse realism; honest labelling.

## ADR-0006: Pipeline/runtime split for Render's 512 MB
**Context:** Render free has 512 MB RAM and a fractional CPU. **Decision:** heavy libraries (geopandas, statsmodels, opendp, scikit-learn) are in the `pipeline` extra; the API reads committed Parquet/JSON. **Consequences:** `make all` runs locally before deploy; artefacts are committed (≤ 60 MB).
