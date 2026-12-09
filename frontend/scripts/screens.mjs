/* global document */
// Screenshots of the shell in both themes (P10 acceptance). Uses the system Chrome through
// Playwright (channel "chrome"), so no browser download is needed.
// Usage: npm run screens  (expects `make web` on :5173 and `make api` on :8000)
import { mkdir } from "node:fs/promises";
import path from "node:path";

import { chromium } from "@playwright/test";

const BASE = process.env.WEB_URL ?? "http://localhost:5173";
const OUT = path.resolve(import.meta.dirname, "../../docs/screens");
const PAGES = [
  { route: "/", name: "shell" },
  { route: "/map", name: "map" },
];

await mkdir(OUT, { recursive: true });
const browser = await chromium.launch({ channel: "chrome" });
try {
  for (const theme of ["light", "dark"]) {
    const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2, colorScheme: theme });
    await ctx.addInitScript((t) => localStorage.setItem("mosaic-theme", t), theme);
    const page = await ctx.newPage();
    for (const { route, name } of PAGES) {
      await page.goto(BASE + route, { waitUntil: "networkidle" });
      await page.getByRole("heading", { level: 1 }).waitFor();
      if (route === "/map") {
        await page.locator(".maplibregl-canvas").waitFor({ timeout: 20_000 });
        await page.waitForFunction(() => !document.querySelector(".map--loading"));
        await page.waitForTimeout(2500); // let basemap tiles settle
      }
      const actual = await page.evaluate(() => document.documentElement.dataset.theme);
      if (actual !== theme) throw new Error(`expected theme ${theme}, got ${String(actual)}`);
      const file = path.join(OUT, `p10-${name}-${theme}.png`);
      await page.screenshot({ path: file });
      console.log("saved", path.relative(process.cwd(), file));
    }
    await ctx.close();
  }
} finally {
  await browser.close();
}
