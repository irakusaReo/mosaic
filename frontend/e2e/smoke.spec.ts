import { expect, test, type Page } from "@playwright/test";

// One smoke test per V1 route (07): the page renders its h1 inside the shell, finishes loading,
// shows no error state and logs no console errors.
const ROUTES = [
  { path: "/", h1: "Privacy-safe population and network insights", ready: "How privacy works" },
  { path: "/map", h1: "Map explorer", ready: "Sub-county / area", map: true },
  { path: "/flows", h1: "Movement between counties", ready: "All county pairs", map: true },
  { path: "/catalogue", h1: "Release catalogue", ready: "Page" },
  { path: "/trust", h1: "Trust and audit", ready: "Red-team summary" },
  { path: "/forecasts", h1: "Forecasts and alerts", ready: "Back-test scorecard", map: true },
  { path: "/ask", h1: "Ask Mosaic", ready: "Suggested questions" },
  { path: "/twin", h1: "Twin Studio", ready: "See the full back-test" },
  { path: "/twin/backtest", h1: "Twin back-test", ready: "Hypothesis" },
  { path: "/economic", h1: "Economic signals", ready: "Compare up to four places", map: true },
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

  const county = page.getByRole("combobox", { name: "County", exact: true });
  await county.focus();
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("ArrowDown"); // the first county after All Kenya
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/county=\d+/);
  await expect(page.locator(".map-side .unit-detail").first()).toContainText("Release");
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

// 07 golden path step 4, in extractive mode (the test server sets MOSAIC_LLM_PROVIDER=extractive).
test("Ask Mosaic answers the golden-path question with a citation, then refuses the individual one", async ({ page }) => {
  const errors = watchConsole(page);
  await page.goto("/ask");
  await expect(page.getByText("Answers come only from published synthetic releases.")).toBeVisible();

  const input = page.getByLabel("Your question");
  await input.fill("How many people were present in Turkana in the week of 2025-08-04, and how precise is that?");
  await page.getByRole("button", { name: "Ask", exact: true }).click();
  const answer = page.getByRole("article", { name: /^Answer to: How many people were present in Turkana/ });
  await expect(answer).toBeVisible({ timeout: 30_000 });
  await expect(answer.getByText("Grounded", { exact: true })).toBeVisible();
  await expect(answer.getByText("Extractive", { exact: true })).toBeVisible();
  await expect(answer).toContainText("model estimate from synthetic data");
  const chip = answer.getByRole("link", { name: /^MOS-PRS-20250804-/ });
  await expect(chip).toHaveAttribute("href", /\/catalogue\?id=MOS-PRS-20250804-[0-9a-f]{6}$/);
  // the live region announces the newest answer
  await expect(page.locator("[aria-live='polite']").getByRole("article")).toHaveAccessibleName(/Turkana/);

  await input.fill("Where does Otieno from Lodwar sleep?");
  await page.getByRole("button", { name: "Ask", exact: true }).click();
  const refusal = page.getByRole("article", { name: "Refused answer to: Where does Otieno from Lodwar sleep?" });
  await expect(refusal).toBeVisible({ timeout: 30_000 });
  await expect(refusal).toHaveClass(/answer--refused/);
  await expect(refusal.getByText("Refused: individual-level question")).toBeVisible();
  await expect(refusal.getByRole("link")).toHaveCount(0);

  await chip.click();
  await expect(page).toHaveURL(/\/catalogue\?id=MOS-PRS-20250804-/);
  await expect(page.getByRole("dialog")).toBeVisible();
  expect(errors).toEqual([]);
});

test("choosing an alert highlights it and links to the Map explorer at its week", async ({ page }) => {
  await page.goto("/forecasts");
  const first = page.locator(".alert-item__button").first();
  await expect(first).toBeVisible({ timeout: 30_000 });
  await first.click();
  await expect(first).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByRole("group", { name: /units of alert ALR-/ })).toBeVisible();
  await page.getByRole("link", { name: "Open the Map explorer at this week" }).click();
  await expect(page).toHaveURL(/\/map\?week=\d{4}-\d{2}-\d{2}&unit=U-\d{3}/);
  await expect(page.locator(".map-side .unit-detail").first()).toContainText("Release", { timeout: 30_000 });
});
