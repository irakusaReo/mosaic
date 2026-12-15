import { expect, test } from "@playwright/test";

// UX-02, UX-03 and D3: Twin Studio opens on Turkana, "Example: three sites" places three sites that the
// real API accepts (inside the county), sites can be added without a mouse, and the result opens with a
// summary sentence built from the response.

test("Twin opens on Turkana; the example sites run under normal and drought conditions with a summary", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/twin");
  await expect(page.getByRole("heading", { level: 2, name: "Choose a county" })).toBeVisible();
  await expect(page.getByRole("tab", { name: "Clinic placement" })).toHaveAttribute("aria-selected", "true");
  await expect(page.locator(".twin-map[data-ready]")).toBeVisible({ timeout: 30_000 });

  const example = page.getByRole("button", { name: "Example: three sites" });
  await expect(example).toBeEnabled({ timeout: 30_000 });
  await example.click();
  await expect(page.locator(".twin-pin")).toHaveCount(3);
  await expect(page.locator(".twin-pin-list li")).toHaveCount(3);
  await expect(page.locator(".twin-pin-list")).not.toContainText("outside the county");

  await page.getByRole("button", { name: "Run with normal conditions" }).click();
  await expect(page.getByRole("columnheader", { name: "Normal conditions" })).toBeVisible({ timeout: 30_000 });
  await page.getByRole("radio", { name: "Drought" }).check();
  await page.getByRole("button", { name: "Run with drought conditions" }).click();
  await expect(page.getByRole("columnheader", { name: "Drought conditions" })).toBeVisible({ timeout: 30_000 });

  const summary = page.locator(".twin-summary");
  await expect(summary).toContainText(/^Site \d \([^)]+\) covers the most people in drought: about [\d,]+/);
  await expect(summary).toContainText("In normal conditions it covers about");
  await expect(page.getByTestId("scenario-label")).toContainText("Scenario, not prediction");
  expect(errors).toEqual([]);
});

test("a site can be added with the keyboard only", async ({ page }) => {
  await page.goto("/twin");
  const area = page.getByLabel("Add a site in");
  await expect(area.locator("option")).not.toHaveCount(0, { timeout: 30_000 });
  await area.focus();
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("button", { name: "Add site" })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.locator(".twin-pin-list li")).toHaveCount(1);
  await expect(page.locator(".twin-pin-list li").first()).not.toContainText("outside the county");
});
