import { expect, test, type Page } from "@playwright/test";

// ADR 0012: the Economic signals page, the economic shock scenario and site placement with economic output.
const NOTICE =
  "Demo only, synthetic data. A real launch of M-PESA economic indicators would require consultation with CBK and KNBS, embargo and lag rules, and is market-sensitive.";

function watch(page: Page) {
  const errors: string[] = [];
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
  page.on("pageerror", (e) => errors.push(e.message));
  return errors;
}
const notice = (page: Page) => page.getByRole("note", { name: "M-PESA notice" }).first();
const settled = (page: Page) => expect(page.locator("[aria-busy='true']")).toHaveCount(0, { timeout: 30_000 });

test("economic page: notice, lag, map, comparison, categories, release IDs and downloads", async ({ page }) => {
  const errors = watch(page);
  await page.goto("/economic");
  await expect(notice(page)).toHaveText(NOTICE);
  await expect(page.getByText("a safeguard against market-moving use")).toBeVisible({ timeout: 30_000 });
  await expect(page.locator(".maplibregl-canvas")).toBeVisible({ timeout: 30_000 });

  await page.getByLabel("County", { exact: true }).selectOption({ label: "Turkana" });
  await expect(page).toHaveURL(/county=23/);
  await expect(page.getByRole("heading", { name: "What people use M-PESA for: Turkana" })).toBeVisible();
  await expect(page.locator(".small-multiple")).toHaveCount(5);
  await expect(page.getByRole("list", { name: "Injected events on the chart" })).toContainText("Drought");

  // four places at most, kept in the URL
  const places = page.getByRole("list", { name: "Places shown" });
  for (const label of ["Kisumu", "Nairobi", "Kenya"]) {
    await page.getByLabel("Add a place").selectOption({ label });
    await expect(places).toContainText(label);
  }
  await expect(places.getByRole("listitem")).toHaveCount(4);
  await expect(page.getByLabel("Add a place")).toBeDisabled();
  await page.reload();
  await expect(places.getByRole("listitem")).toHaveCount(4, { timeout: 30_000 });
  await settled(page);

  // every number names its source, and no figure on the page lacks one
  const sources = await page.locator("main [data-figure]").evaluateAll((els) => els.map((e) => e.getAttribute("data-source")));
  expect(sources.length).toBeGreaterThan(50);
  expect(sources.every(Boolean)).toBe(true);
  expect(sources.some((s) => s?.startsWith("MOS-MPX-"))).toBe(true);

  const href = await page.getByRole("link", { name: "CSV" }).first().getAttribute("href");
  const file = await page.request.get(new URL(href ?? "", page.url()).toString());
  expect(file.status()).toBe(200);
  expect(await file.text()).toContain("county_code");
  await expect(notice(page)).toBeVisible();
  await expect(page.getByRole("main").getByRole("alert")).toHaveCount(0);
  expect(errors).toEqual([]);
});

test("map explorer: economic layer with the notice, and nothing inside the publication lag", async ({ page }) => {
  await page.goto("/map?layer=economic");
  await expect(notice(page)).toHaveText(NOTICE);
  await expect(page.getByText("Not published yet")).toBeVisible({ timeout: 30_000 });
  const slider = page.getByRole("slider");
  await slider.focus();
  for (let i = 0; i < 4; i++) {
    const before = (await slider.getAttribute("aria-valuetext")) ?? "";
    await page.keyboard.press("ArrowLeft");
    await expect(slider).not.toHaveAttribute("aria-valuetext", before);
  }
  await expect(page.locator(".map[data-ready]")).toBeVisible({ timeout: 30_000 });
  await expect(page.getByText("Not published yet")).toHaveCount(0);
});

test("economic shock: two counties, eight weeks with bands, and the honest labels", async ({ page }) => {
  const errors = watch(page);
  await page.goto("/twin?county=23&tab=economic");
  await expect(page.getByTestId("scenario-label")).toContainText("Scenario, not prediction");
  await expect(notice(page)).toHaveText(NOTICE);
  await page.getByLabel("Also run for another county").selectOption({ label: "Marsabit" });
  await page.getByRole("button", { name: "Run scenario" }).click();
  const results = page.getByTestId("shock-results");
  await expect(results).toBeVisible({ timeout: 30_000 });
  await expect(results).toContainText("Scenario, not prediction");
  await expect(results).toContainText("Measured from published releases during one injected event");
  await expect(results.locator(".econ-mix li")).toHaveCount(9);
  await results.getByRole("radio", { name: "Marsabit" }).check();
  await expect(results).toContainText("Projected activity index, Marsabit");
  await expect(page.getByRole("main").getByRole("alert")).toHaveCount(0);
  expect(errors).toEqual([]);
});

test("site placement: an agent outlet shows people and M-PESA activity nearby, with ranges", async ({ page }) => {
  const errors = watch(page);
  await page.goto("/twin?county=23&tab=site");
  await page.getByLabel("What are you placing?").selectOption({ label: "Agent outlet" });
  const example = page.getByRole("button", { name: "Example: three sites" });
  await expect(example).toBeEnabled({ timeout: 30_000 });
  await example.click();
  await page.getByRole("button", { name: "Run with normal conditions" }).click();
  await expect(page.getByRole("columnheader", { name: /M-PESA activity nearby/ })).toBeVisible({ timeout: 30_000 });
  const cells = page.getByTestId("activity-index");
  await expect(cells).toHaveCount(3);
  await expect(cells.first()).toContainText(" to ");
  await expect(notice(page)).toHaveText(NOTICE);
  expect(errors).toEqual([]);
});
