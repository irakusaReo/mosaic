import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

// DIRA PRO alignment, Phase 2 (docs/brand/DIRA-PRO-MAPPING.md §5): every route is reachable from the
// sidebar when expanded, collapsed and in the mobile drawer; maps redraw after the sidebar changes width;
// axe finds no serious or critical violations on any route, in both themes, at 1440, 1024 and 390 px.

const NAV: readonly { name: RegExp; path: string; h1: RegExp }[] = [
  { name: /^Map$/, path: "/map", h1: /Map explorer/ },
  { name: /^Flows$/, path: "/flows", h1: /Movement between counties/ },
  { name: /^Economic Signals$/, path: "/economic", h1: /Economic signals/ },
  { name: /^Forecasts$/, path: "/forecasts", h1: /Forecasts and alerts/ },
  { name: /^Ask Mosaic$/, path: "/ask", h1: /Ask Mosaic/ },
  { name: /^Twin Studio$/, path: "/twin", h1: /Twin Studio/ },
  { name: /^Trust & audit$/, path: "/trust", h1: /Trust and audit/ },
  { name: /^Catalogue$/, path: "/catalogue", h1: /Release catalogue/ },
  { name: /^Report$/, path: "/report", h1: /Kenya Mobility and Connectivity Report/ },
  { name: /^About$/, path: "/about", h1: /About Mosaic/ },
];
const ROUTES = ["/", ...NAV.map((n) => n.path), "/twin/backtest"];

async function setup(page: Page, { theme = "light", sidebar }: { theme?: "light" | "dark"; sidebar?: "expanded" | "collapsed" } = {}) {
  await page.addInitScript(
    ([t, s]) => {
      localStorage.setItem("mosaic-theme", t);
      localStorage.setItem("mosaic-tour", "dismissed");
      if (s) localStorage.setItem("mosaic-sidebar", s);
    },
    [theme, sidebar ?? ""] as const,
  );
}

const main = (page: Page) => page.getByRole("navigation", { name: "Main" });

test.describe("navigate every route from the sidebar", () => {
  test("desktop, expanded", async ({ page }) => {
    await setup(page, { sidebar: "expanded" });
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto("/");
    await expect(page.getByRole("button", { name: "Collapse sidebar" })).toHaveAttribute("aria-expanded", "true");
    for (const n of NAV) {
      await main(page).getByRole("link", { name: n.name }).click();
      await expect(page).toHaveURL(new RegExp(`${n.path}(\\?|$)`));
      await expect(page.getByRole("heading", { level: 1 })).toHaveText(n.h1);
      await expect(main(page).getByRole("link", { name: n.name })).toHaveAttribute("aria-current", "page");
    }
    await page.getByRole("link", { name: "Mosaic home" }).click();
    await expect(page).toHaveURL(/\/$/);
  });

  test("desktop, collapsed rail with tooltips, state remembered across reloads", async ({ page }) => {
    await setup(page);
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto("/");
    await expect(page.getByRole("button", { name: "Collapse sidebar" })).toBeVisible();
    await page.keyboard.press("["); // outside the sidebar: ignored (WCAG 2.1.4)
    await expect(page.getByRole("button", { name: "Collapse sidebar" })).toBeVisible();
    await page.getByRole("button", { name: "Collapse sidebar" }).focus();
    await page.keyboard.press("[");
    await expect(page.getByRole("button", { name: "Expand sidebar" })).toHaveAttribute("aria-expanded", "false");
    await page.reload();
    await expect(page.getByRole("button", { name: "Expand sidebar" })).toBeVisible();
    for (const n of NAV) {
      const link = main(page).getByRole("link", { name: n.name });
      await link.hover();
      await expect(page.getByRole("tooltip")).toHaveText(n.name);
      await link.click();
      await expect(page.getByRole("heading", { level: 1 })).toHaveText(n.h1);
    }
    // keyboard focus also shows the tooltip
    await main(page).getByRole("link", { name: /^Flows$/ }).focus();
    await expect(page.getByRole("tooltip")).toHaveText("Flows");
  });

  test("mobile drawer", async ({ page }) => {
    await setup(page);
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto("/");
    await expect(page.getByRole("note", { name: "Data notice" })).toBeVisible();
    for (const n of NAV) {
      const menu = page.getByRole("button", { name: "Menu", exact: true });
      await menu.click();
      await expect(menu).toHaveAttribute("aria-expanded", "true");
      await main(page).getByRole("link", { name: n.name }).click();
      await expect(page.getByRole("heading", { level: 1 })).toHaveText(n.h1);
      await expect(menu).toHaveAttribute("aria-expanded", "false");
      await expect(menu).toBeFocused();
    }
    // Escape closes and returns focus to Menu
    await page.getByRole("button", { name: "Menu", exact: true }).click();
    await page.keyboard.press("Escape");
    await expect(page.getByRole("button", { name: "Menu", exact: true })).toBeFocused();
  });

  test("tablet overlay does not move the content", async ({ page }) => {
    await setup(page);
    await page.setViewportSize({ width: 900, height: 1000 });
    await page.goto("/map");
    const h1 = page.getByRole("heading", { level: 1 });
    const before = await h1.boundingBox();
    await page.getByRole("button", { name: "Expand sidebar" }).click();
    await expect(main(page).getByRole("link", { name: /^Flows$/ })).toBeVisible();
    expect(await h1.boundingBox()).toEqual(before);
    await page.keyboard.press("Escape");
    await expect(page.getByRole("button", { name: "Expand sidebar" })).toBeFocused();
  });
});

/** The MapLibre canvas's drawing buffer matches its box, i.e. map.resize() ran after the width change. */
async function expectMapFitsContainer(page: Page) {
  await expect
    .poll(async () =>
      page.locator(".maplibregl-canvas").first().evaluate((c: HTMLCanvasElement) => {
        const box = c.parentElement?.parentElement?.getBoundingClientRect();
        const dpr = window.devicePixelRatio;
        return box ? Math.abs(c.clientWidth - box.width) <= 2 && Math.abs(c.width - Math.round(c.clientWidth * dpr)) <= 2 : false;
      }),
    { timeout: 10_000 })
    .toBe(true);
}

for (const route of ["/map", "/flows", "/twin"]) {
  test(`map on ${route} redraws to the new width after the sidebar collapses and expands`, async ({ page }) => {
    await setup(page, { sidebar: "expanded" });
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto(route);
    const canvas = page.locator(".maplibregl-canvas").first();
    await expect(canvas).toBeVisible({ timeout: 30_000 });
    const wide = (await canvas.boundingBox())?.width ?? 0;
    await page.getByRole("button", { name: "Collapse sidebar" }).click();
    await expect.poll(async () => (await canvas.boundingBox())?.width ?? 0).toBeGreaterThan(wide); // the sidebar may still be moving
    await expectMapFitsContainer(page);
    await page.locator(".maplibregl-canvas").first().screenshot({ path: `../docs/ux/after-dira/map-resize${route.replaceAll("/", "-")}-collapsed.png` });
    await page.getByRole("button", { name: "Expand sidebar" }).click();
    await expectMapFitsContainer(page);
  });
}

for (const width of [1440, 1024, 390]) {
  for (const theme of ["light", "dark"] as const) {
    test(`axe: no serious or critical violations at ${width}px, ${theme}`, async ({ page }) => {
      test.setTimeout(240_000);
      await setup(page, { theme });
      await page.setViewportSize({ width, height: 900 });
      const found: string[] = [];
      for (const route of ROUTES) {
        await page.goto(route);
        await page.getByRole("heading", { level: 1 }).first().waitFor();
        await expect(page.locator("[aria-busy='true']")).toHaveCount(0, { timeout: 30_000 });
        const r = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
        for (const v of r.violations.filter((x) => x.impact === "serious" || x.impact === "critical")) {
          found.push(`${route} ${v.id} (${v.impact}): ${v.nodes.map((n) => n.target.join(" ")).slice(0, 3).join(", ")}`);
        }
      }
      expect(found).toEqual([]);
    });
  }
}
