// Lighthouse on the 08 Gate 5 routes against a production build: mobile (the default form factor),
// or desktop with LH_DESKTOP=1 (Lighthouse's own desktop config: desktop screen and throttling).
// Usage: npm run build && npx vite preview --port 4173 (with the API on :8000), then
//   node scripts/lighthouse.mjs   → prints scores and writes docs/perf/lighthouse-*.json summaries
import { mkdir, writeFile } from "node:fs/promises";
import path from "node:path";

import * as chromeLauncher from "chrome-launcher";
import lighthouse from "lighthouse";
import desktopConfig from "lighthouse/core/config/desktop-config.js";

const BASE = process.env.WEB_URL ?? "http://localhost:4173";
const ROUTES = (process.env.LH_ROUTES ?? "/,/map,/twin").split(",");
const OUT = path.resolve(import.meta.dirname, "../../docs/perf");
const RUNS = Number(process.env.LH_RUNS ?? 3); // median of 3, as Lighthouse recommends for variance
// Headless Chrome draws WebGL in software (SwiftShader) and reads every map frame back to the CPU,
// which no phone does. LH_GPU=1 uses the machine's GPU through ANGLE/Vulkan instead (P19, docs/perf.md).
const DESKTOP = process.env.LH_DESKTOP === "1";
const GPU_FLAGS = process.env.LH_GPU === "1" ? ["--ignore-gpu-blocklist", "--use-angle=vulkan", "--enable-features=Vulkan", "--enable-gpu"] : [];

await mkdir(OUT, { recursive: true });
const chrome = await chromeLauncher.launch({ chromePath: process.env.CHROME_PATH ?? "/usr/bin/google-chrome", chromeFlags: ["--headless=new", ...GPU_FLAGS] });
const rows = [];
let lhrVersion = "";
try {
  for (const route of ROUTES) {
    const runs = [];
    for (let i = 0; i < RUNS; i++) {
      const r = await lighthouse(BASE + route, { port: chrome.port, output: "json", logLevel: "error", onlyCategories: ["performance", "accessibility"] }, DESKTOP ? desktopConfig : undefined);
      const lhr = r.lhr;
      lhrVersion = lhr.lighthouseVersion;
      runs.push({
        performance: Math.round(lhr.categories.performance.score * 100),
        accessibility: Math.round(lhr.categories.accessibility.score * 100),
        lcp_ms: Math.round(lhr.audits["largest-contentful-paint"].numericValue),
        tbt_ms: Math.round(lhr.audits["total-blocking-time"].numericValue),
        cls: Number(lhr.audits["cumulative-layout-shift"].numericValue.toFixed(3)),
        failing_a11y: Object.values(lhr.audits).filter((a) => a.score === 0 && lhr.categories.accessibility.auditRefs.some((x) => x.id === a.id)).map((a) => a.id),
        opportunities: Object.values(lhr.audits).filter((a) => a.details?.type === "opportunity" && (a.numericValue ?? 0) > 150).map((a) => `${a.id} ${Math.round(a.numericValue)}ms`),
      });
    }
    runs.sort((a, b) => a.performance - b.performance);
    const med = runs[Math.floor(runs.length / 2)];
    rows.push({ route, formFactor: DESKTOP ? "desktop" : "mobile", lighthouse: lhrVersion, webgl: GPU_FLAGS.length ? "hardware GPU" : "software (SwiftShader)", runs: runs.map((r) => r.performance), ...med });
    console.log(JSON.stringify(rows.at(-1)));
  }
} finally {
  chrome.kill();
}
const name = `lighthouse${DESKTOP ? "-desktop" : ""}${GPU_FLAGS.length ? "-gpu" : ""}.json`;
await writeFile(path.join(OUT, name), JSON.stringify(rows, null, 1) + "\n");
