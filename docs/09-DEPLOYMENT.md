# 09 — Deployment (free tiers)

## Topology
- **API → Render free web service** (512 MB RAM, fractional CPU, spins down after 15 minutes idle with about a minute to wake, local files lost on restart). It reads committed `data/releases`, `data/artifacts` and `data/geo`. Runtime audit events go to an ephemeral file, which is acceptable and stated in the UI.
- **Web → Vercel** (static Vite build). `VITE_API_BASE_URL` points to the Render URL.
- **Ollama → local only.** The public deploy runs Ask Mosaic in `extractive` mode. For a live LLM demo, run the API locally with Ollama, or point the local frontend at the local API.

Use the skills: `vercel:deploy` / `vercel:deployments-cicd` / `vercel:env` for Vercel; read Render's docs with Firecrawl `read-docs` before writing `render.yaml`.

## Render (`render.yaml`, Blueprint)
```yaml
services:
  - type: web
    name: mosaic-api
    runtime: python
    plan: free
    buildCommand: "pip install uv && uv sync --frozen --no-dev"
    startCommand: "uv run uvicorn mosaic.api.main:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips='*'"  # P19: per-client rate limits need the client IP from Render's proxy
    healthCheckPath: /api/v1/health
    envVars:
      - key: PYTHON_VERSION
        value: "3.12.8"          # verify a supported version in Render docs
      - key: MOSAIC_LLM_PROVIDER
        value: extractive
      - key: MOSAIC_ALLOWED_ORIGINS
        sync: false               # set to https://<your-app>.vercel.app
      - key: MOSAIC_AUDIT_SIGNING_KEY
        sync: false               # base64 Ed25519 private key; never commit
```
Verify every key above against current Render docs before use (they change). Runtime install must **exclude** the `pipeline` extra (geopandas, statsmodels, opendp, scikit-learn).

## Vercel
- Project root: `frontend/`. Framework preset: Vite. Build `npm run build`, output `dist`.
- Env: `VITE_API_BASE_URL=https://mosaic-api.onrender.com/api/v1` (use your actual URL).
- `vercel.json`: SPA rewrite of all routes to `/index.html`.

## Release checklist
1. `make all && make verify` locally → commit artefacts (≤ 60 MB).
2. Push to GitHub → Render auto-deploys; check `/health`.
3. Deploy the frontend to Vercel; set env; redeploy.
4. Run `BASE_URL=<vercel url> npx playwright test e2e/golden.spec.ts`.
5. Demo day: open the site 5 minutes before presenting to wake the API; keep the local Ollama-backed instance ready for the Ask Mosaic live segment.
