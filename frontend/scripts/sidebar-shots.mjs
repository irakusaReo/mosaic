// Screenshots of the sidebar modes for docs/ux/compare-dira.html (expects web on :5173 and API on :8000).
// Usage: CHROME_PATH=/opt/pw-browsers/chromium node scripts/sidebar-shots.mjs
import path from "node:path";

import { chromium } from "@playwright/test";

const BASE = process.env.WEB_URL ?? "http://localhost:5173";
const OUT = path.resolve(import.meta.dirname, "../../docs/ux/after-dira");
const browser = await chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {});
const shot = async (name, viewport, theme, act) => {
  const ctx = await browser.newContext({ viewport, deviceScaleFactor: 1, colorScheme: theme });
  const page = await ctx.newPage();
  await page.goto(`${BASE}/map`);
  await page.locator("[aria-busy='true']").first().waitFor({ state: "detached", timeout: 30_000 }).catch(() => {});
  await page.locator(".maplibregl-canvas").waitFor({ timeout: 30_000 });
  await page.waitForTimeout(2500);
  await act(page);
  await page.waitForTimeout(1000);
  await page.screenshot({ path: path.join(OUT, `sidebar-${name}-${theme}.png`) });
  await ctx.close();
};
for (const theme of ["light", "dark"]) {
  await shot("desktop-expanded", { width: 1440, height: 900 }, theme, async () => {});
  await shot("desktop-rail-tooltip", { width: 1440, height: 900 }, theme, async (p) => {
    await p.getByRole("button", { name: "Collapse sidebar" }).click();
    await p.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Forecasts" }).focus();
  });
  await shot("tablet-overlay", { width: 900, height: 900 }, theme, async (p) => {
    await p.getByRole("button", { name: "Expand sidebar" }).click();
  });
  await shot("mobile-drawer", { width: 390, height: 844 }, theme, async (p) => {
    await p.getByRole("button", { name: "Menu", exact: true }).click();
  });
}
await browser.close();
console.log("sidebar shots written to", OUT);
