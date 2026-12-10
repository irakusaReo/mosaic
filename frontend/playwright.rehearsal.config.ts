import { defineConfig } from "@playwright/test";

// Demo rehearsal (11-DEMO-SCRIPT, P21): times each beat of the seven-minute script against a
// running site and saves a screenshot per beat. Not part of `make e2e`. Usage:
//   BASE_URL=https://mosaic-xi-three.vercel.app ASK_URL=http://localhost:5173 \
//     npx playwright test -c playwright.rehearsal.config.ts
// ASK_URL is the local web app backed by the local API with Ollama (the script's Ask segment).
export default defineConfig({
  testDir: "rehearsal",
  timeout: 600_000,
  workers: 1,
  reporter: [["list"]],
  use: { baseURL: process.env.BASE_URL ?? "http://localhost:5173", channel: "chrome", viewport: { width: 1440, height: 900 }, trace: "off" },
});
