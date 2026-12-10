# ADR-0010: Render Blueprint as checked against Render's docs (P20)

**Context:** `docs/09-DEPLOYMENT.md` carried a draft `render.yaml` marked "verify every key". P20 checked it on 10 Dec 2026 against render.com/docs/blueprint-spec, /docs/python-version and /docs/uv-version, and validated the final file against https://render.com/schema/render.yaml.json (0 errors; a misspelt `runtime` as a negative control gave 2).

**Decision:** keep a web service of `runtime: python`, `plan: free`, `healthCheckPath: /api/v1/health`, and secrets as `sync: false`. These changes from the draft:
1. **Python version:** drop `PYTHON_VERSION=3.12.8`. Render reads the committed `.python-version` (`3.12`) and uses the latest 3.12 patch. The env var must be fully qualified and would pin an arbitrary patch. `pyproject.toml` allows only 3.12, and Render's default for new services is 3.14, so the version must be set somewhere.
2. **uv:** drop `pip install uv`. Render adds uv itself when `uv.lock` is at the repo root. The build is `uv sync --frozen --no-dev`, which installs neither the `pipeline` extra nor the dev group.
3. **Start command:** `uv run --no-sync …`. Plain `uv run` syncs the default groups, so it would install the dev group at every start.
4. **Region:** `frankfurt`. Of Render's five regions (oregon, ohio, virginia, frankfurt, singapore) it is our pick for Kenya, and the region cannot change after the service is created.
5. **Deploys:** `branch: main`, `autoDeployTrigger: commit` (replaces the deprecated `autoDeploy`), and a `buildFilter` that ignores `frontend/**`, `docs/**` and `tests/**`, so front-end or doc commits do not redeploy the API.

**Evidence:**
- The runtime-only install (`uv sync --frozen --no-dev`) contains no geopandas, opendp, statsmodels, scikit-learn, shapely or pytest.
- Booted under uvicorn with the production flags, the API answered `/health` with `llm_mode=extractive` and `audit_signing=true`.
- A twin scenario, Ask, the national report and audit verify all ran. Peak memory was 300 MB, against the 512 MB limit (`docs/evidence/P20.txt`).

**Consequences:**
- Moving to Python 3.13 needs only a `.python-version` change.
- The region is fixed once the service exists.
- `sync: false` values are asked for once, when the Blueprint is created, and are ignored on later Blueprint syncs. They must be changed in the dashboard.
