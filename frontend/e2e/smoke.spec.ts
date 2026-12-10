import { expect, test, type Page } from "@playwright/test";

// One smoke test per V1 route (07): the page renders its h1 inside the shell, finishes loading,
// shows no error state and logs no console errors.
const ROUTES = [
  { path: "/", h1: "Privacy-safe population and network insights", ready: "How privacy works" },
  { path: "/map", h1: "Map explorer", ready: "Unit details", map: true },
  { path: "/flows", h1: "Origin–destination flows", ready: "All county pairs", map: true },
  { path: "/catalogue", h1: "Release catalogue", ready: "Page" },
  { path: "/trust", h1: "Trust and audit", ready: "Red-team summary" },
  { path: "/economic", h1: "Economic signals (restricted)", ready: "Restricted in this demo" },
  { path: "/report", h1: "Kenya Mobility and Connectivity Report (synthetic edition)", ready: "Sources" },
  { path: "/about", h1: "About Mosaic", ready: "Verified facts" },
];

function watchConsole(page: Page) {
  const errors: string[] = [];
  page.on("console", (m) => {
    if (m.type() === "error") errors.push(m.text());
  });
  page.on("pageerror", (e) => errors.push(e.message));
  return errors;
}

async function settled(page: Page) {
  await expect(page.locator("[aria-busy='true']")).toHaveCount(0, { timeout: 30_000 });
}

for (const r of ROUTES) {
  test(`${r.path} renders without console errors`, async ({ page }) => {
    const errors = watchConsole(page);
    await page.goto(r.path);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(r.h1);
    await expect(page.getByRole("note", { name: "Data notice" })).toBeVisible();
    await expect(page.getByText(r.ready, { exact: false }).first()).toBeVisible({ timeout: 30_000 });
    await settled(page);
    if (r.map) await expect(page.locator(".maplibregl-canvas").first()).toBeVisible({ timeout: 30_000 });
    await expect(page.getByRole("main").getByRole("alert")).toHaveCount(0);
    expect(errors).toEqual([]);
  });
}

test("map layers and week slider work from the keyboard", async ({ page }) => {
  const errors = watchConsole(page);
  await page.goto("/map");
  const slider = page.getByRole("slider");
  await expect(slider).toBeVisible({ timeout: 30_000 });
  const before = await slider.getAttribute("aria-valuetext");
  await slider.focus();
  await page.keyboard.press("ArrowLeft");
  await expect(slider).not.toHaveAttribute("aria-valuetext", before ?? "");
  await expect(page).toHaveURL(/week=/);

  await page.getByRole("radio", { name: "Presence" }).focus();
  await page.keyboard.press("ArrowRight");
  await expect(page.getByRole("radio", { name: "Change vs last week" })).toBeChecked();
  await expect(page).toHaveURL(/layer=change/);

  await page.getByLabel("Unit details").selectOption({ index: 1 });
  await expect(page.locator(".map-side .unit-detail")).toContainText("Release");
  await settled(page);
  expect(errors).toEqual([]);
});

test("catalogue drawer opens, shows the error bound and closes with Escape", async ({ page }) => {
  await page.goto("/catalogue");
  await page.locator(".link-button").first().click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Error bound" })).toBeVisible({ timeout: 30_000 });
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toBeHidden();
});

test("audit chain verifies", async ({ page }) => {
  await page.goto("/trust");
  await page.getByRole("button", { name: "Verify chain" }).click();
  await expect(page.getByText(/Chain verified/)).toBeVisible({ timeout: 30_000 });
});
