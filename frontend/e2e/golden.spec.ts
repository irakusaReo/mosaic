import { readFileSync } from "node:fs";
import path from "node:path";
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

// 07 "Golden demo path (must be flawless; covered by Playwright)": all six steps in one run,
// then an axe scan of every route (08 Gate 5: no serious or critical violations).
// API in extractive mode (playwright.config.ts), so Ask answers are deterministic.

// The first alert raised in the drought window (P13), read from the committed artefact: alert IDs
// change whenever the releases are rebuilt (ADR 0011), so the test must not pin one.
type DroughtEvent = { type: string; alert_ids: string[] };
const ALERTS_EVAL = JSON.parse(
  readFileSync(path.resolve(import.meta.dirname, "../../data/artifacts/ai/alerts_eval.json"), "utf8"),
) as { events: DroughtEvent[] };
const DROUGHT_ALERT = ALERTS_EVAL.events.find((e) => e.type === "drought")?.alert_ids[0] ?? "missing";
const ALERTS = JSON.parse(
  readFileSync(path.resolve(import.meta.dirname, "../../data/artifacts/ai/alerts.json"), "utf8"),
) as { alerts: { id: string; peak_week: string }[] };
const DROUGHT_PEAK = ALERTS.alerts.find((a) => a.id === DROUGHT_ALERT)?.peak_week ?? "missing";
const ASK_PRESENCE = "How many people were present in Turkana in the week of 2025-08-04, and how precise is that?";
const ASK_INDIVIDUAL = "Where does Otieno from Lodwar sleep?";

function watchConsole(page: Page) {
  const errors: string[] = [];
  page.on("console", (m) => {
    if (m.type() === "error") errors.push(m.text());
  });
  page.on("pageerror", (e) => errors.push(e.message));
  return errors;
}

const settled = (page: Page) => expect(page.locator("[aria-busy='true']")).toHaveCount(0, { timeout: 30_000 });

/** Hover points across a map until its tooltip appears; the unit layer can arrive a few seconds after the basemap. */
async function hoverForTooltip(page: Page, canvas: string, tip: string) {
  const deadline = Date.now() + 30_000;
  while (Date.now() < deadline) {
    const box = await page.locator(canvas).first().boundingBox();
    if (!box) throw new Error("map canvas has no box");
    for (const [fx, fy] of [[0.45, 0.3], [0.5, 0.45], [0.4, 0.5], [0.6, 0.4], [0.55, 0.6]] as const) {
      await page.mouse.move(box.x + box.width * fx, box.y + box.height * fy, { steps: 4 });
      await page.waitForTimeout(150);
      if (await page.locator(tip).isVisible()) return page.locator(tip);
    }
    await page.waitForTimeout(500);
  }
  throw new Error("no tooltip appeared over the map");
}

test("golden demo path: overview, map change, drought alert, Ask, twin, trust", async ({ page }) => {
  test.setTimeout(180_000);
  const errors = watchConsole(page);

  await test.step("1. Overview → How privacy works", async () => {
    await page.goto("/");
    const privacy = page.getByRole("heading", { name: "How privacy works" });
    await privacy.scrollIntoViewIfNeeded();
    await expect(privacy).toBeVisible();
    await expect(page.locator(".privacy-step").first()).toBeVisible();
  });

  await test.step("2. Map: an August 2025 week, Change layer, Turkana with release ID and ± CI", async () => {
    await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Map" }).click();
    const slider = page.getByRole("slider");
    await expect(slider).toBeVisible({ timeout: 30_000 });
    await slider.focus();
    // slide (keyboard) back to the week of 4 Aug 2025
    for (let i = 0; i < 120; i++) {
      const now = await slider.getAttribute("aria-valuetext");
      if (now === "Week of 4 Aug 2025") break;
      await page.keyboard.press("ArrowLeft");
      await expect(slider).not.toHaveAttribute("aria-valuetext", now ?? "");
    }
    await expect(slider).toHaveAttribute("aria-valuetext", "Week of 4 Aug 2025");
    await expect(page).toHaveURL(/week=2025-08-04/);
    await page.getByRole("radio", { name: "Presence" }).focus();
    await page.keyboard.press("ArrowRight");
    await expect(page.getByRole("radio", { name: "Change vs last week" })).toBeChecked();
    await expect(page).toHaveURL(/layer=change/);
    await settled(page);

    const tip = await hoverForTooltip(page, ".map .maplibregl-canvas", ".unit-detail--tip");
    await expect(tip).toContainText(/MOS-PRS-2025080\d-[0-9a-f]{6}/);
    await expect(tip).toContainText("±");

    // the place picker: County Turkana, then its first area
    await page.getByRole("combobox", { name: "County", exact: true }).fill("Turkana");
    await page.getByRole("listbox").getByRole("option", { name: "Turkana" }).click();
    const area = page.getByRole("combobox", { name: "Sub-county / area" });
    await expect(area).toBeEnabled();
    await area.focus();
    await page.keyboard.press("ArrowDown"); // Whole county
    await page.keyboard.press("ArrowDown"); // the county's first area
    await page.keyboard.press("Enter");
    await expect(page).toHaveURL(/county=23&unit=U-\d+/);
    const detail = page.locator(".map-side .unit-detail").first();
    await expect(detail).toContainText("Turkana");
    await expect(detail).toContainText("MOS-PRS-20250804-");
    await expect(detail).toContainText("This week");
    await expect(detail).toContainText("Week before");
    await expect(detail).toContainText("±");
  });

  await test.step("3. Alerts: open the drought alert → map highlight", async () => {
    await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Forecasts" }).click();
    const item = page.locator(".alert-item", { hasText: "Wajir", has: page.locator(`time[datetime="${DROUGHT_PEAK}"]`) }).first();
    await expect(item).toBeVisible({ timeout: 30_000 });
    const button = item.locator(".alert-item__button");
    await button.click();
    await expect(button).toHaveAttribute("aria-pressed", "true");
    await expect(page).toHaveURL(new RegExp(`alert=${DROUGHT_ALERT}`));
    await expect(page.getByRole("group", { name: new RegExp(`units of alert ${DROUGHT_ALERT} are highlighted`) })).toBeVisible();
    await expect(page.locator(".mini-map .map-note").last()).toContainText("Wajir");
  });

  await test.step("4. Ask Mosaic: grounded answer with a citation, then a refusal", async () => {
    await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Ask" }).click();
    const input = page.getByLabel("Your question");
    await input.fill(ASK_PRESENCE);
    await page.getByRole("button", { name: "Ask", exact: true }).click();
    const answer = page.getByRole("article", { name: /^Answer to: How many people were present in Turkana/ });
    await expect(answer).toBeVisible({ timeout: 30_000 });
    await expect(answer.getByText("Grounded", { exact: true })).toBeVisible();
    await expect(answer.getByRole("link", { name: /^MOS-PRS-20250804-/ })).toBeVisible();

    await input.fill(ASK_INDIVIDUAL);
    await page.getByRole("button", { name: "Ask", exact: true }).click();
    const refusal = page.getByRole("article", { name: `Refused answer to: ${ASK_INDIVIDUAL}` });
    await expect(refusal).toBeVisible({ timeout: 30_000 });
    await expect(refusal.getByText("Refused: individual-level question")).toBeVisible();
  });

  await test.step("5. Twin: Turkana → site placement → 3 pins → normal vs drought → best site with bands", async () => {
    await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Twin" }).click();
    const county = page.getByRole("combobox", { name: "County", exact: true });
    await expect(county).toHaveValue("Turkana", { timeout: 30_000 }); // D3: opens on Turkana
    await county.fill("Turkana");
    await page.keyboard.press("Enter");
    await expect(page.locator(".twin-map[data-ready]")).toBeVisible({ timeout: 30_000 });
    const box = await page.locator(".twin-map .maplibregl-canvas").boundingBox();
    if (!box) throw new Error("twin map has no box");
    const pins = page.locator(".twin-pin");
    for (const [fx, fy] of [[0.5, 0.3], [0.48, 0.5], [0.55, 0.72], [0.45, 0.4], [0.52, 0.6], [0.5, 0.82]] as const) {
      if ((await pins.count()) >= 3) break;
      await page.mouse.click(box.x + box.width * fx, box.y + box.height * fy);
    }
    await expect(pins).toHaveCount(3);
    await page.getByRole("button", { name: "Run with normal conditions" }).click();
    await expect(page.getByRole("columnheader", { name: "Normal conditions" })).toBeVisible({ timeout: 30_000 });
    await page.getByRole("radio", { name: "Drought" }).check();
    await page.getByRole("button", { name: "Run with drought conditions" }).click();
    await expect(page.getByRole("columnheader", { name: "Drought conditions" })).toBeVisible({ timeout: 30_000 });
    const best = page.locator(".twin-table__best");
    await expect(best.getByText("Best site")).toBeVisible();
    await expect(best.locator(".band-figures").first()).toContainText(" to ");
    await expect(page.getByTestId("scenario-label")).toContainText("Scenario, not prediction");
  });

  await test.step("6. Trust: budget gauges → Verify chain = OK", async () => {
    await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Trust" }).click();
    await expect(page.locator(".gauge").first()).toBeVisible({ timeout: 30_000 });
    await page.getByRole("button", { name: "Verify chain" }).click();
    await expect(page.getByText(/Chain verified/)).toBeVisible({ timeout: 30_000 });
  });

  await expect(page.getByRole("note", { name: "Data notice" })).toBeVisible();
  expect(errors).toEqual([]);
});

const ROUTES = ["/", "/map", "/flows", "/catalogue", "/trust", "/forecasts", "/ask", "/twin", "/twin?county=23", "/twin?county=23&tab=economic", "/twin/backtest", "/economic", "/economic?county=23&compare=42,47", "/map?layer=economic", "/report", "/about"];

for (const theme of ["light", "dark"] as const) {
  for (const route of ROUTES) {
    test(`axe: ${route} (${theme}) has no serious or critical violations`, async ({ page }) => {
      test.setTimeout(180_000); // /flows renders the full 47 x 47 matrix, which axe walks slowly
      await page.addInitScript((t) => { localStorage.setItem("mosaic-theme", t); }, theme);
      await page.goto(route);
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      await settled(page);
      await page.waitForTimeout(500);
      const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
      const bad = results.violations
        .filter((v) => v.impact === "serious" || v.impact === "critical")
        .map((v) => ({ id: v.id, impact: v.impact, help: v.help, targets: v.nodes.slice(0, 5).map((n) => n.target.join(" ")) }));
      expect(bad).toEqual([]);
    });
  }
}
