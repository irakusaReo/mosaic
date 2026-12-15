import path from "node:path";

import { expect, test, type Page } from "@playwright/test";

// 07 golden path step 5: Twin → Turkana → Clinic placement → drop 3 pins → compare normal vs
// drought → best site with bands. Screenshots of the end state go to docs/screens (P18).
const SCREENS = path.resolve(import.meta.dirname, "../../docs/screens");
const PREFIX = process.env.SCREENS_PREFIX ?? "p18";

/** Click points down the middle of the map until `n` pins exist (clicks outside the county do nothing). */
async function dropPins(page: Page, n: number) {
  const canvas = page.locator(".twin-map .maplibregl-canvas");
  const box = await canvas.boundingBox();
  if (!box) throw new Error("map canvas has no box");
  const pins = page.locator(".twin-pin");
  for (const [fx, fy] of [[0.5, 0.3], [0.48, 0.5], [0.55, 0.72], [0.45, 0.4], [0.52, 0.6], [0.5, 0.82], [0.42, 0.2]] as const) {
    if ((await pins.count()) >= n) break;
    const before = await pins.count();
    await page.mouse.click(box.x + box.width * fx, box.y + box.height * fy);
    await expect.poll(() => pins.count(), { timeout: 2_000 }).toBeGreaterThanOrEqual(before);
  }
  await expect(pins).toHaveCount(n);
}

test("golden path: Turkana, three clinic sites, normal vs drought, best site with bands", async ({ page }) => {
  const errors: string[] = [];
  page.on("console", (m) => {
    if (m.type() === "error") errors.push(m.text());
  });
  page.on("pageerror", (e) => errors.push(e.message));

  await page.goto("/twin");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Twin Studio");
  await expect(page.getByTestId("scenario-label")).toContainText("Scenario, not prediction");

  // all 47 counties are offered in the searchable selector
  const county = page.getByRole("combobox", { name: "County", exact: true });
  await expect(county).toHaveValue("Turkana", { timeout: 30_000 }); // D3: opens on Turkana
  await county.fill("Tu");
  await expect(page.getByRole("listbox", { name: "County" }).getByRole("option", { name: "Turkana" })).toBeVisible();
  await county.fill("");
  await expect(page.getByRole("listbox", { name: "County" }).getByRole("option")).toHaveCount(47);
  await county.fill("Turkana");
  await page.keyboard.press("Enter");
  await expect(county).toHaveValue("Turkana");
  await expect(page.getByRole("tab", { name: "Clinic placement" })).toHaveAttribute("aria-selected", "true");
  await expect(page.locator(".twin-map[data-ready]")).toBeVisible({ timeout: 30_000 });

  await dropPins(page, 3);
  // a fourth click is ignored (at most three sites)
  const box = await page.locator(".twin-map .maplibregl-canvas").boundingBox();
  if (box) await page.mouse.click(box.x + box.width * 0.5, box.y + box.height * 0.45);
  await expect(page.locator(".twin-pin")).toHaveCount(3);

  await page.getByRole("button", { name: "Run with normal conditions" }).click();
  await expect(page.getByRole("columnheader", { name: "Normal conditions" })).toBeVisible({ timeout: 30_000 });

  await page.getByRole("radio", { name: "Drought" }).check();
  await page.getByRole("button", { name: "Run with drought conditions" }).click();
  await expect(page.getByRole("columnheader", { name: "Drought conditions" })).toBeVisible({ timeout: 30_000 });
  await expect(page.getByRole("columnheader", { name: "Normal conditions" })).toBeVisible();

  // best site: one highlighted row and one highlighted pin, with p50 and the p5–p95 band
  const best = page.locator(".twin-table__best");
  await expect(best).toHaveCount(1);
  await expect(best.getByText("Best site")).toBeVisible();
  await expect(best.locator(".band-bar").first()).toBeVisible();
  await expect(best.locator(".band-figures").first()).toContainText(" to ");
  await expect(page.locator(".twin-pin--best")).toHaveCount(1);

  // assumptions accordion now lists this run's assumptions
  await page.getByText("Assumptions", { exact: true }).click();
  await expect(page.locator(".twin-assumptions li").first()).toBeVisible();
  await expect(page.locator("[aria-busy='true']")).toHaveCount(0);
  await expect(page.getByRole("main").getByRole("alert")).toHaveCount(0);
  expect(errors).toEqual([]);

  // the end state in both themes (the map is rebuilt on a theme change; pins and results stay)
  for (const theme of ["light", "dark"] as const) {
    if ((await page.evaluate(() => document.documentElement.dataset.theme)) !== theme) {
      await page.getByRole("button", { name: `Switch to ${theme} theme` }).click();
    }
    await expect(page.locator(".twin-map[data-ready]")).toBeVisible({ timeout: 30_000 });
    await expect(page.locator(".twin-pin")).toHaveCount(3);
    await page.waitForTimeout(1_500); // basemap tiles
    await page.screenshot({ path: path.join(SCREENS, `${PREFIX}-twin-golden-${theme}.png`), fullPage: true });
  }
});

test("a guardrail refusal is shown as a friendly message", async ({ page }) => {
  await page.goto("/twin?county=23&tab=surge");
  await expect(page.locator(".twin-map[data-ready]")).toBeVisible({ timeout: 30_000 });
  const box = await page.locator(".twin-map .maplibregl-canvas").boundingBox();
  if (!box) throw new Error("map canvas has no box");
  await page.mouse.click(box.x + box.width * 0.5, box.y + box.height * 0.5);
  await expect(page.getByText(/^Event unit: (?!not chosen)/)).toBeVisible();
  await page.getByLabel("Visitors (people)").fill("10000000");
  await page.getByRole("button", { name: "Run scenario" }).click();
  const refusal = page.getByRole("alert");
  await expect(refusal).toContainText("This scenario was not run", { timeout: 30_000 });
  await expect(refusal).toContainText("20%");
});

test("the back-test page shows the result and its shortfall", async ({ page }) => {
  await page.goto("/twin");
  await page.getByRole("link", { name: "See the full back-test" }).click();
  await expect(page).toHaveURL(/\/twin\/backtest$/);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Twin back-test");
  await expect(page.getByText("Rank agreement (Spearman rho)")).toBeVisible({ timeout: 30_000 });
  await expect(page.getByRole("heading", { name: "Hypothesis" })).toBeVisible();
});
