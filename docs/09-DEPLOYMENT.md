# 09 — Deployment (free tiers)

## Topology
- **API → Render free web service** (512 MB RAM, fractional CPU, spins down after 15 minutes idle with about a minute to wake, local files lost on restart). It reads committed `data/releases`, `data/artifacts` and `data/geo`. Runtime audit events go to an ephemeral file, which is acceptable and stated in the UI.
- **Web → Vercel** (static Vite build). `VITE_API_BASE_URL` points to the Render URL.
- **Ollama → local only.** The public deploy runs Ask Mosaic in `extractive` mode. For a live LLM demo, run the API locally with Ollama, or point the local frontend at the local API.

Use the skills: `vercel:deploy` / `vercel:deployments-cicd` / `vercel:env` for Vercel; read Render's docs with Firecrawl `read-docs` before writing `render.yaml`.

## Render (`render.yaml`, Blueprint)
The Blueprint is the committed [`render.yaml`](../render.yaml). Its keys were checked against Render's docs on 10 Dec 2026 and the file validates against Render's JSON schema (ADR-0010). How it differs from the earlier draft:
- **Python:** comes from `.python-version` (`3.12`, latest patch), not `PYTHON_VERSION`.
- **uv:** Render installs it because `uv.lock` exists. Build: `uv sync --frozen --no-dev`, so no `pipeline` extra and no dev group.
- **Start:** `uv run --no-sync uvicorn mosaic.api.main:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips='*'`.
- **Service settings:** `region: frankfurt` (fixed after creation), `branch: main`, `autoDeployTrigger: commit`, and a `buildFilter` that ignores `frontend/**`, `docs/**` and `tests/**`.
- **Secrets, entered in the Render dashboard when the Blueprint is created (`sync: false`):**
  - `MOSAIC_ALLOWED_ORIGINS`: the Vercel URL.
  - `MOSAIC_AUDIT_SIGNING_KEY`: run `uv run mosaic audit export-key --base64` locally and paste the output yourself. Never commit it or put it in a log.

## Vercel
- Project root: `frontend/`. Framework preset: Vite. Build `npm run build`, output `dist`.
- Env: `VITE_API_BASE_URL=https://mosaic-api.onrender.com/api/v1` (use your actual URL).
- `frontend/vercel.json`: SPA rewrite of all routes to `/index.html` (as in Vercel's Vite guide, checked 10 Dec 2026).

## Release checklist
1. `make all && make verify` locally → commit artefacts (≤ 60 MB).
2. Push to GitHub → Render auto-deploys; check `/health`.
3. Deploy the frontend to Vercel; set env; redeploy.
4. Run `BASE_URL=<vercel url> npx playwright test e2e/golden.spec.ts`.
5. Demo day: open the site 5 minutes before presenting to wake the API; keep the local Ollama-backed instance ready for the Ask Mosaic live segment.
