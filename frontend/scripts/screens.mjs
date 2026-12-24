/* global document */
// Screenshots of each V1 screen in both themes (P10/P11 acceptance). Uses the system Chrome through
// Playwright (channel "chrome"), so no browser download is needed.
// Usage: npm run screens  (expects `make web` on :5173 and `make api` on :8000)
import { mkdir } from "node:fs/promises";
import path from "node:path";

import { chromium } from "@playwright/test";

const BASE = process.env.WEB_URL ?? "http://localhost:5173";
const OUT = path.resolve(import.meta.dirname, "../../docs/screens");
const PREFIX = process.env.SCREENS_PREFIX ?? "p11";
const ALL_PAGES = [
  { route: "/", name: "overview" },
  { route: "/map", name: "map", map: true },
  { route: "/map?layer=change", name: "map-change", map: true },
  { route: "/flows", name: "flows", map: true, full: true },
  { route: "/catalogue", name: "catalogue" },
  { route: "/catalogue?dataset=od_monthly", name: "catalogue-drawer", drawer: true },
  { route: "/trust", name: "trust", full: true },
  { route: "/economic?county=23&compare=42,47", name: "economic", map: true, full: true },
  { route: "/map?layer=economic", name: "map-economic", map: true },
  { route: "/twin?county=23&tab=economic", name: "twin-economic", run: true, full: true },
  { route: "/report", name: "report", full: true },
  { route: "/about", name: "about", full: true },
  { route: "/forecasts", name: "forecasts", map: true, full: true },
  { route: "/forecasts?alert=ALR-20261026-0e798880&unit=U-173", name: "forecasts-alert", map: true, full: true },
  { route: "/ask", name: "ask", ask: true, full: true },
  { route: "/twin/backtest", name: "twin-backtest", full: true },
];
// SCREENS_ONLY=forecasts,ask limits the run to pages whose name starts with one of the values.
const ONLY = (process.env.SCREENS_ONLY ?? "").split(",").filter(Boolean);
const PAGES = ONLY.length ? ALL_PAGES.filter((p) => ONLY.some((o) => p.name.startsWith(o))) : ALL_PAGES;

await mkdir(OUT, { recursive: true });
const browser = await chromium.launch({ channel: "chrome" });
try {
  for (const theme of ["light", "dark"]) {
    const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2, colorScheme: theme });
    await ctx.addInitScript((t) => localStorage.setItem("mosaic-theme", t), theme);
    const page = await ctx.newPage();
    for (const { route, name, map, full, drawer, run, ask } of PAGES) {
      await page.goto(BASE + route, { waitUntil: "networkidle" });
      await page.getByRole("heading", { level: 1 }).waitFor();
      await page.waitForFunction(() => !document.querySelector("[aria-busy='true']"), null, { timeout: 30_000 });
      if (map) {
        await page.locator(".maplibregl-canvas").first().waitFor({ timeout: 20_000 });
        await page.waitForTimeout(2500); // let basemap tiles settle
      }
      if (ask) {
        // 07 golden path step 4: the grounded answer, then the refusal (extractive API)
        for (const q of ["How many people were present in Turkana", "Where does Otieno from Lodwar sleep?"]) {
          await page.getByRole("button", { name: new RegExp(q) }).click();
          await page.getByRole("article", { name: new RegExp(q) }).waitFor({ timeout: 30_000 });
        }
      }
      if (drawer) {
        await page.locator(".link-button").first().click();
        await page.getByRole("heading", { name: "Error bound" }).waitFor({ timeout: 20_000 });
      }
      if (run) {
        await page.getByRole("button", { name: "Run scenario" }).click();
        await page.getByTestId("shock-results").waitFor({ timeout: 30_000 });
        await page.waitForTimeout(500);
      }
      const actual = await page.evaluate(() => document.documentElement.dataset.theme);
      if (actual !== theme) throw new Error(`expected theme ${theme}, got ${String(actual)}`);
      const file = path.join(OUT, `${PREFIX}-${name}-${theme}.png`);
      await page.screenshot({ path: file, fullPage: Boolean(full) });
      console.log("saved", path.relative(process.cwd(), file));
    }
    await ctx.close();
  }
} finally {
  await browser.close();
}
