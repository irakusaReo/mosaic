/* global document, localStorage */
// UX audit screenshots and axe scan of every route: desktop (1440×900) and mobile (390×844), light and dark.
// Usage: UX_OUT=before npm run ux:screens   (expects the web app on :5173 and the API on :8000)
// Writes docs/ux/<UX_OUT>/<route>-<viewport>-<theme>.png and docs/ux/<UX_OUT>/axe.json.
import { mkdir, writeFile } from "node:fs/promises";
import path from "node:path";

import AxeBuilder from "@axe-core/playwright";
import { chromium } from "@playwright/test";

const BASE = process.env.WEB_URL ?? "http://localhost:5173";
const OUT = path.resolve(import.meta.dirname, "../../docs/ux", process.env.UX_OUT ?? "before");
const ROUTES = [
  ["/", "overview"],
  ["/map", "map"],
  ["/flows", "flows"],
  ["/catalogue", "catalogue"],
  ["/trust", "trust"],
  ["/forecasts", "forecasts"],
  ["/ask", "ask"],
  ["/twin", "twin"],
  ["/twin/backtest", "twin-backtest"],
  ["/economic", "economic"],
  ["/report", "report"],
  ["/about", "about"],
];
const VIEWPORTS = [
  ["desktop", { width: 1440, height: 900 }],
  ["mobile", { width: 390, height: 844 }],
];

await mkdir(OUT, { recursive: true });
const browser = await chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {});
const axe = {};
try {
  for (const [vp, viewport] of VIEWPORTS) {
    for (const theme of ["light", "dark"]) {
      const ctx = await browser.newContext({ viewport, deviceScaleFactor: 1, colorScheme: theme });
      await ctx.addInitScript((t) => {
        try {
          localStorage.setItem("mosaic-theme", t);
          localStorage.setItem("mosaic-tour", "dismissed");
        } catch {
          /* storage blocked */
        }
      }, theme);
      const page = await ctx.newPage();
      for (const [route, name] of ROUTES) {
        await page.goto(BASE + route, { waitUntil: "domcontentloaded" });
        await page.getByRole("heading", { level: 1 }).first().waitFor();
        await page.waitForFunction(() => !document.querySelector("[aria-busy='true']"), null, { timeout: 30_000 }).catch(() => {});
        await page.waitForTimeout(1500);
        const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
        await page.screenshot({ path: path.join(OUT, `${name}-${vp}-${theme}.png`), fullPage: true });
        const res = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
        axe[`${name}-${vp}-${theme}`] = {
          horizontalOverflowPx: overflow,
          violations: res.violations.map((v) => ({ id: v.id, impact: v.impact, help: v.help, nodes: v.nodes.length, targets: v.nodes.slice(0, 3).map((n) => n.target.join(" ")) })),
        };
        console.log(`${name}-${vp}-${theme}: ${String(res.violations.length)} axe rules, overflow ${String(overflow)}px`);
      }
      await ctx.close();
    }
  }
} finally {
  await browser.close();
}
await writeFile(path.join(OUT, "axe.json"), JSON.stringify(axe, null, 2) + "\n");
