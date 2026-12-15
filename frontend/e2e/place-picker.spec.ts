import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

// County and sub-county picker (Map explorer, Flows, Twin Studio): zoom to the precomputed
// bounding box, outline, two-way sync with the map, URL state with Back, keyboard only, axe.
// The basemap host is stubbed with a non-style response, so the app uses its blank-style fallback:
// the tests check the unit layers and the camera, not the basemap.

type BBoxes = { national: number[]; counties: { county_code: number; county_name: string; bbox: number[] }[]; units: { unit_id: string; county_code: number; bbox: number[] }[] };

const TURKANA = 23;
const NAIROBI = 47;
const EPS = 1e-3;

function watchConsole(page: Page) {
  const errors: string[] = [];
  page.on("console", (m) => {
    if (m.type() === "error") errors.push(m.text());
  });
  page.on("pageerror", (e) => errors.push(e.message));
  return errors;
}

/** Open a route and capture the bounding boxes the app downloads. */
async function open(page: Page, path: string): Promise<BBoxes> {
  await stubBasemap(page);
  const boxes = page.waitForResponse((r) => r.url().includes("/api/v1/geo/bboxes") && r.ok());
  await page.goto(path);
  return (await (await boxes).json()) as BBoxes;
}

const stubBasemap = (page: Page) => page.route("**/tiles.openfreemap.org/**", (r) => r.fulfill({ status: 200, contentType: "text/plain", body: "basemap stubbed in tests" }));

const countyBox = (b: BBoxes, code: number) => b.counties.find((c) => c.county_code === code)?.bbox ?? [];
const unitBox = (b: BBoxes, id: string) => b.units.find((u) => u.unit_id === id)?.bbox ?? [];

async function viewOf(page: Page, focus: string, selector = ".map-layout .map") {
  const map = page.locator(`${selector}[data-focus='${focus}']`);
  await expect(map).toBeVisible({ timeout: 30_000 });
  const raw = (await map.getAttribute("data-bounds")) ?? "";
  return raw.split(",").map(Number);
}

function expectContains(view: number[], box: number[]) {
  const [vw = 0, vs = 0, ve = 0, vn = 0] = view;
  const [bw = 0, bs = 0, be = 0, bn = 0] = box;
  expect(box).toHaveLength(4);
  expect(vw).toBeLessThanOrEqual(bw + EPS);
  expect(vs).toBeLessThanOrEqual(bs + EPS);
  expect(ve).toBeGreaterThanOrEqual(be - EPS);
  expect(vn).toBeGreaterThanOrEqual(bn - EPS);
}

const countyBoxOf = (page: Page) => page.getByRole("combobox", { name: "County", exact: true });
const areaBoxOf = (page: Page) => page.getByRole("combobox", { name: "Sub-county / area" });

async function choose(page: Page, box: ReturnType<typeof countyBoxOf>, text: string, option: string | RegExp) {
  await box.fill(text);
  await page.getByRole("listbox").getByRole("option", { name: option }).first().click();
}

test("choose Turkana: the map fits Turkana's box, outlines it and opens its details", async ({ page }) => {
  const errors = watchConsole(page);
  const boxes = await open(page, "/map");
  await expect(areaBoxOf(page)).toBeDisabled();
  await choose(page, countyBoxOf(page), "Turk", "Turkana");
  await expect(page).toHaveURL(/county=23(&|$)/);
  expectContains(await viewOf(page, `county:${String(TURKANA)}`), countyBox(boxes, TURKANA));
  await expect(page.locator(".map-layout .map")).toHaveAttribute("data-outlined", `county:${String(TURKANA)}`);
  const detail = page.getByRole("region", { name: "County details" });
  await expect(detail).toContainText("Turkana");
  await expect(detail).toContainText(/MOS-PRS-\d{8}-[0-9a-f]{6}/);
  await expect(detail).toContainText("approx. ±");
  await expect(detail).toContainText("Residents");
  await expect(page.getByRole("heading", { name: "Biggest changes in Turkana" })).toBeVisible();
  await expect(areaBoxOf(page)).toBeEnabled();
  await expect(areaBoxOf(page)).toHaveValue("Whole county");

  // All Kenya resets to the national view
  await page.getByRole("button", { name: "Clear County" }).click();
  await expect(page).not.toHaveURL(/county=/);
  expectContains(await viewOf(page, "kenya"), boxes.national);
  await expect(areaBoxOf(page)).toBeDisabled();
  expect(errors).toEqual([]);
});

test("choose a Nairobi sub-county: zoomed in and outlined; the week slider keeps it", async ({ page }) => {
  const errors = watchConsole(page);
  const boxes = await open(page, "/map");
  await choose(page, countyBoxOf(page), "nairobi", "Nairobi");
  await viewOf(page, `county:${String(NAIROBI)}`);
  await choose(page, areaBoxOf(page), "Westl", "Westlands");
  await expect(page).toHaveURL(/unit=U-\d+/);
  const unit = new URL(page.url()).searchParams.get("unit") ?? "";
  const view = await viewOf(page, `unit:${unit}`);
  expectContains(view, unitBox(boxes, unit));
  const nairobi = countyBox(boxes, NAIROBI);
  expect((view[2] ?? 0) - (view[0] ?? 0)).toBeLessThan((nairobi[2] ?? 0) - (nairobi[0] ?? 0)); // closer than the county
  await expect(page.locator(".map-layout .map")).toHaveAttribute("data-outlined", `unit:${unit}`);
  const detail = page.getByRole("region", { name: "Area details" });
  await expect(detail).toContainText("Westlands");
  await expect(detail).toContainText("±");

  // changing the week keeps the place
  const slider = page.getByRole("slider");
  await slider.focus();
  await page.keyboard.press("ArrowLeft");
  await expect(page).toHaveURL(/week=/);
  await expect(page).toHaveURL(new RegExp(`unit=${unit}`));
  await expect(areaBoxOf(page)).toHaveValue("Westlands");
  await expect(page.getByRole("region", { name: "Area details" })).toContainText("Westlands");
  expect(errors).toEqual([]);
});

test("clicking the map updates both boxes, and Back restores the previous place", async ({ page }) => {
  const errors = watchConsole(page);
  await open(page, "/map");
  await choose(page, countyBoxOf(page), "Turkana", "Turkana");
  await viewOf(page, `county:${String(TURKANA)}`);
  const canvas = page.locator(".map-layout .maplibregl-canvas");
  const box = await canvas.boundingBox();
  if (!box) throw new Error("map canvas has no box");
  // the middle of the fitted county is inside one of its areas
  for (const [fx, fy] of [[0.5, 0.5], [0.45, 0.4], [0.55, 0.6], [0.5, 0.3]] as const) {
    await page.mouse.move(box.x + box.width * fx, box.y + box.height * fy, { steps: 4 });
    await page.mouse.click(box.x + box.width * fx, box.y + box.height * fy);
    await page.waitForTimeout(300);
    if (new URL(page.url()).searchParams.get("unit")) break;
  }
  await expect(page).toHaveURL(/unit=U-\d+/);
  await expect(countyBoxOf(page)).toHaveValue("Turkana");
  await expect(areaBoxOf(page)).not.toHaveValue("Whole county");
  const clicked = await areaBoxOf(page).inputValue();
  await expect(page.getByRole("region", { name: "Area details" })).toContainText(clicked);

  await page.goBack();
  await expect(page).not.toHaveURL(/unit=/);
  await expect(countyBoxOf(page)).toHaveValue("Turkana");
  await expect(areaBoxOf(page)).toHaveValue("Whole county");
  await page.goBack();
  await expect(page).not.toHaveURL(/county=/);
  await expect(countyBoxOf(page)).toHaveValue("All Kenya");
  await page.goForward();
  await expect(countyBoxOf(page)).toHaveValue("Turkana");
  expect(errors).toEqual([]);
});

test("a shared link restores the place on load", async ({ page }) => {
  const boxes = await open(page, "/map?county=47&week=2025-08-04");
  await expect(countyBoxOf(page)).toHaveValue("Nairobi");
  expectContains(await viewOf(page, `county:${String(NAIROBI)}`), countyBox(boxes, NAIROBI));
  await expect(page.getByRole("slider")).toHaveAttribute("aria-valuetext", "Week of 4 Aug 2025");
});

test("keyboard only: type, arrow, Enter, Tab to the area box, Escape", async ({ page }) => {
  await open(page, "/map");
  const county = countyBoxOf(page);
  await county.focus();
  await page.keyboard.type("nai");
  await expect(county).toHaveAttribute("aria-expanded", "true");
  await page.keyboard.press("ArrowDown");
  const active = await county.getAttribute("aria-activedescendant");
  expect(active).toBeTruthy();
  await expect(page.locator(`#${active ?? ""}`)).toHaveText("Nairobi");
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/county=47/);
  await expect(county).toBeFocused();
  const area = areaBoxOf(page);
  await expect(area).toBeEnabled();
  await page.keyboard.press("Tab"); // the clear button
  await expect(page.getByRole("button", { name: "Clear County" })).toBeFocused();
  await page.keyboard.press("Tab"); // the area box (the list toggle is not a tab stop, as in the APG example)
  await expect(area).toBeFocused();
  await page.keyboard.type("westl");
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/unit=U-\d+/);
  await expect(area).toHaveValue("Westlands");
  // Escape with a half-typed name restores the chosen one and changes nothing
  await page.keyboard.type("xyz");
  await expect(page.getByText("No matches")).toBeVisible();
  await page.keyboard.press("Escape");
  await page.keyboard.press("Escape");
  await expect(area).toHaveValue("Westlands");
  await expect(page).toHaveURL(/unit=U-\d+/);
});

test("axe: map with a place chosen and the list open has no serious or critical violations", async ({ page }) => {
  await open(page, "/map?county=47");
  await viewOf(page, `county:${String(NAIROBI)}`);
  await areaBoxOf(page).focus();
  await page.keyboard.press("ArrowDown");
  await expect(page.getByRole("listbox")).toBeVisible();
  const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
  const bad = results.violations
    .filter((v) => v.impact === "serious" || v.impact === "critical")
    .map((v) => ({ id: v.id, help: v.help, targets: v.nodes.slice(0, 5).map((n) => n.target.join(" ")) }));
  expect(bad).toEqual([]);
});

test("Flows uses the same picker: Turkana outlines and fits the map, flows filtered", async ({ page }) => {
  const errors = watchConsole(page);
  const boxes = await open(page, "/flows");
  await choose(page, countyBoxOf(page), "Turkana", "Turkana");
  await expect(page).toHaveURL(/county=23/);
  await expect(page.getByRole("heading", { name: "Busiest flows to and from Turkana" })).toBeVisible();
  expectContains(await viewOf(page, `county:${String(TURKANA)}`, ".map-layout .map"), countyBox(boxes, TURKANA));
  await expect(page.locator(".map-layout .map")).toHaveAttribute("data-outlined", `county:${String(TURKANA)}`);
  await page.getByText("Show the busiest flows as a table").click();
  const rows = page.locator(".table-toggle tbody tr");
  expect(await rows.count()).toBeGreaterThan(0);
  for (const r of await rows.allInnerTexts()) expect(r).toContain("Turkana");
  await page.goBack();
  await expect(countyBoxOf(page)).toHaveValue("All Kenya");
  await expect(page.getByRole("heading", { name: "Busiest flows", exact: true })).toBeVisible();
  expect(errors).toEqual([]);
});

test("Twin Studio uses the same picker, without All Kenya", async ({ page }) => {
  await stubBasemap(page);
  await page.goto("/twin");
  const county = countyBoxOf(page);
  await expect(county).toHaveValue("Turkana", { timeout: 30_000 });
  await county.focus();
  await page.keyboard.press("ArrowDown");
  const list = page.getByRole("listbox", { name: "County" });
  await expect(list.getByRole("option")).toHaveCount(47);
  await expect(list.getByRole("option", { name: "All Kenya" })).toHaveCount(0);
  await page.keyboard.press("Escape");
  await choose(page, county, "Garis", "Garissa");
  await expect(page).toHaveURL(/county=7(&|$)/);
});
