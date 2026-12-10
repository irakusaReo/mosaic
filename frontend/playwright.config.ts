import { defineConfig } from "@playwright/test";

// Smoke tests against the local API (:8000) and Vite (:5173). Uses the system Chrome, so no
// browser download. `make e2e` runs this; existing servers are reused when already running.
// BASE_URL=<deployed site> runs the specs against a deployment instead (09 release checklist, P20):
// no local servers are started.
const BASE_URL = process.env.BASE_URL;

export default defineConfig({
  testDir: "e2e",
  timeout: 60_000,
  fullyParallel: false,
  workers: 1,
  reporter: [["list"]],
  use: { baseURL: BASE_URL ?? "http://localhost:5173", channel: "chrome", viewport: { width: 1440, height: 900 }, trace: "off" },
  webServer: BASE_URL ? undefined : [
    // Ask runs in extractive mode here (no LLM), so answers are deterministic.
    { command: "uv run uvicorn mosaic.api.main:app --port 8000", cwd: "..", env: { MOSAIC_LLM_PROVIDER: "extractive" }, url: "http://localhost:8000/api/v1/health", reuseExistingServer: true, timeout: 60_000 },
    { command: "npm run dev -- --port 5173 --strictPort", url: "http://localhost:5173", reuseExistingServer: true, timeout: 60_000 },
  ],
});
