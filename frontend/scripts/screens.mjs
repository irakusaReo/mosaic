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
const PAGES = [
  { route: "/", name: "overview" },
  { route: "/map", name: "map", map: true },
  { route: "/map?layer=change", name: "map-change", map: true },
  { route: "/flows", name: "flows", map: true, full: true },
  { route: "/catalogue", name: "catalogue" },
  { route: "/catalogue?dataset=od_monthly", name: "catalogue-drawer", drawer: true },
  { route: "/trust", name: "trust", full: true },
  { route: "/economic", name: "economic", preview: true },
  { route: "/report", name: "report", full: true },
  { route: "/about", name: "about", full: true },
];

await mkdir(OUT, { recursive: true });
const browser = await chromium.launch({ channel: "chrome" });
try {
  for (const theme of ["light", "dark"]) {
    const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2, colorScheme: theme });
    await ctx.addInitScript((t) => localStorage.setItem("mosaic-theme", t), theme);
    const page = await ctx.newPage();
    for (const { route, name, map, full, drawer, preview } of PAGES) {
      await page.goto(BASE + route, { waitUntil: "networkidle" });
      await page.getByRole("heading", { level: 1 }).waitFor();
      await page.waitForFunction(() => !document.querySelector("[aria-busy='true']"), null, { timeout: 30_000 });
      if (map) {
        await page.locator(".maplibregl-canvas").first().waitFor({ timeout: 20_000 });
        await page.waitForTimeout(2500); // let basemap tiles settle
      }
      if (drawer) {
        await page.locator(".link-button").first().click();
        await page.getByRole("heading", { name: "Error bound" }).waitFor({ timeout: 20_000 });
      }
      if (preview) {
        await page.getByRole("checkbox", { name: /Show the restricted preview/ }).check();
        await page.locator(".recharts-surface").waitFor({ timeout: 20_000 });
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
