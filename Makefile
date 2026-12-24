# Mosaic demo: command reference in CLAUDE.md §6.
# Targets for rows not built yet print "not implemented (Pxx)" and exit 1.

.DEFAULT_GOAL := help
SHELL := /bin/bash
UV := uv run
SIZE_BUDGET_MB := 60

.PHONY: help setup geo synth releases ai twin all rebuild-all api web test e2e verify size-check releases-rebuild budget-check

help:
	@echo "make setup | geo | synth | releases | ai | twin | all | rebuild-all | api | web | test | e2e | verify"

setup:
	uv sync --extra pipeline
	@if [ -f frontend/package.json ]; then cd frontend && npm ci; else echo "frontend/ not created yet (P10): skipping npm ci"; fi
	$(UV) pre-commit install

geo:
	$(UV) mosaic geo build

synth:
	$(UV) mosaic synth build --stage all

# Publish-once: charges the existing ledger, so a second run fails on budget (02 §5).
releases:
	$(UV) mosaic releases build

# Explicit redraw: wipes data/releases/<dataset>/ and the ledger first.
releases-rebuild:
	$(UV) mosaic releases build --rebuild

# AI layer (04): reads data/releases, data/seed, data/geo and docs only.
ai:
	$(UV) mosaic ai build --stage calibrate
	$(UV) mosaic ai build --stage forecast
	$(UV) mosaic ai build --stage alerts
	$(UV) mosaic ai build --stage economic
	$(UV) mosaic ai build --stage ask

twin:
	$(UV) mosaic twin build --stage all
	$(UV) mosaic ai build --stage ask   # re-index Ask with the twin back-test (04 §4.1)

all: geo synth releases ai twin

# Full regeneration (P19): wipes releases and artefacts, redraws DP noise, rebuilds AI and twin.
# A rebuild changes every release ID, so commit releases, AI artefacts and twin calibrations together.
rebuild-all:
	find data/releases -mindepth 1 -maxdepth 1 ! -name audit_pubkey.pem -exec rm -rf {} +  # keep the public key
	rm -rf data/artifacts
	$(UV) mosaic releases build --rebuild
	$(MAKE) ai twin

api:
	$(UV) uvicorn mosaic.api.main:app --reload --port 8000

web:
	cd frontend && npm run dev

e2e:
	cd frontend && npm run e2e

test:
	$(UV) ruff check .
	$(UV) ruff format --check .
	$(UV) mypy
	$(UV) lint-imports --no-cache .importlinter
	$(UV) pytest -m "not ollama"
	cd frontend && npm run lint && npm run typecheck && npm run test

# Committed-artefact size budget (CLAUDE.md §7): data/releases + data/artifacts + data/geo < 60 MB.
size-check:
	@total=0; for d in data/releases data/artifacts data/geo; do \
	  if [ -d $$d ]; then kb=$$(du -sk --exclude=source $$d | cut -f1); total=$$((total + kb)); fi; done; \
	  echo "artefact size: $$((total / 1024)) MB of $(SIZE_BUDGET_MB) MB"; \
	  [ $$total -lt $$(( $(SIZE_BUDGET_MB) * 1024 )) ]

# Leak scan, budget check and audit-chain verify join here in P06-P08.
# Ledger loads (replaying every charge against the config caps) and matches the release files.
budget-check:
	$(UV) python -m mosaic.releases.check

verify: test size-check budget-check
	$(UV) mosaic audit verify
	$(UV) python -m mosaic.releases.leakscan
	@echo "verify: OK"
