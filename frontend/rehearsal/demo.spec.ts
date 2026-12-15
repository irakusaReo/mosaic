import { writeFileSync } from "node:fs";
import path from "node:path";

import { expect, test, type Page } from "@playwright/test";

// Walks docs/11-DEMO-SCRIPT.md beat by beat and records how long the app itself takes for each beat
// (load, click, answer), against the beat's time box in the script. Speaking time is not included,
// so a beat whose system time uses more than half its box is flagged as at risk.

const SCREENS = path.resolve(import.meta.dirname, "../../docs/screens");
const OUT = path.resolve(import.meta.dirname, "../../docs/evidence/P21-rehearsal.json");
const ASK_URL = process.env.ASK_URL; // local web app on the Ollama-backed API, if given
const ASK_PRESENCE = "How many people were present in Turkana in the week of 2025-08-04, and how precise is that?";
const ASK_INDIVIDUAL = "Where does Otieno from Lodwar sleep?";
const settled = (page: Page) => expect(page.locator("[aria-busy='true']")).toHaveCount(0, { timeout: 60_000 });
const nav = (page: Page, name: string) => page.getByRole("navigation", { name: "Main" }).getByRole("link", { name }).click();

type Beat = { beat: string; at: string; box_s: number; system_s: number; status: string; note?: string };
const beats: Beat[] = [];

async function beat(page: Page, name: string, at: string, box_s: number, shot: string, run: () => Promise<string | undefined>) {
  const t0 = Date.now();
  const note = await run();
  const system_s = Number(((Date.now() - t0) / 1000).toFixed(1));
  await page.screenshot({ path: path.join(SCREENS, `p21-demo-${shot}.png`) });
  const status = system_s > box_s ? "over" : system_s > box_s / 2 ? "at risk" : "ok";
  beats.push({ beat: name, at, box_s, system_s, status, ...(note ? { note } : {}) });
  console.log(`${at} ${name}: ${system_s}s of ${box_s}s (${status})${note ? ` ${note}` : ""}`);
}

test("rehearse the seven-minute demo", async ({ page, request, baseURL }) => {
  // The script says to open the site before presenting; this is the wake-up the presenter waits for.
  const apiHealth = process.env.API_HEALTH;
  let warm_s: number | undefined;
  if (apiHealth) {
    const t0 = Date.now();
    const r = await request.get(apiHealth, { timeout: 180_000 });
    expect(r.ok()).toBeTruthy();
    warm_s = Number(((Date.now() - t0) / 1000).toFixed(1));
    console.log(`API wake-up before the demo: ${warm_s}s`);
  }

  await beat(page, "Hook (Overview)", "0:00", 45, "1-overview", async () => {
    await page.goto("/");
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible({ timeout: 60_000 });
    await settled(page);
    return undefined;
  });

  await beat(page, "How privacy works", "0:45", 60, "2-privacy", async () => {
    const privacy = page.getByRole("heading", { name: "How privacy works" });
    await privacy.scrollIntoViewIfNeeded();
    await expect(page.locator(".privacy-step").first()).toBeVisible();
    return undefined;
  });

  await beat(page, "Map: August 2025, Change, Turkana", "1:45", 45, "3-map", async () => {
    await page.goto("/map?week=2025-08-04&layer=change");
    await expect(page.locator(".map .maplibregl-canvas")).toBeVisible({ timeout: 60_000 });
    await settled(page);
    await page.getByRole("combobox", { name: "County", exact: true }).fill("Turkana");
    await page.getByRole("listbox").getByRole("option", { name: "Turkana" }).click();
    const area = page.getByRole("combobox", { name: "Sub-county / area" });
    await expect(area).toBeEnabled();
    await area.focus();
    await page.keyboard.press("ArrowDown");
    await page.keyboard.press("ArrowDown");
    await page.keyboard.press("Enter");
    await expect(page.locator(".map-side .unit-detail")).toContainText("±");
    // the unit layer is drawn once hovering a unit shows its tooltip (as in e2e/golden.spec.ts)
    const box = await page.locator(".map .maplibregl-canvas").boundingBox();
    if (!box) throw new Error("map canvas has no box");
    const deadline = Date.now() + 60_000;
    while (!(await page.locator(".unit-detail--tip").isVisible())) {
      if (Date.now() > deadline) throw new Error("the unit layer never appeared");
      await page.mouse.move(box.x + box.width * 0.45, box.y + box.height * 0.3, { steps: 4 });
      await page.waitForTimeout(250);
      await page.mouse.move(box.x + box.width * 0.5, box.y + box.height * 0.45, { steps: 4 });
      await page.waitForTimeout(250);
    }
    return undefined;
  });

  await beat(page, "Alerts and forecasts", "2:30", 45, "4-alerts", async () => {
    await nav(page, "Forecasts");
    const item = page.locator(".alert-item", { hasText: "Wajir" }).first();
    await expect(item).toBeVisible({ timeout: 60_000 });
    await item.locator(".alert-item__button").click();
    await expect(page.locator(".mini-map .map-note")).toContainText("Wajir");
    return undefined;
  });

  const askPage = ASK_URL ? await page.context().newPage() : page;
  await beat(askPage, "Ask Mosaic: grounded answer, then refusal", "3:15", 60, "5-ask", async () => {
    await askPage.goto(ASK_URL ? `${ASK_URL}/ask` : "/ask");
    const input = askPage.getByLabel("Your question");
    await expect(input).toBeVisible({ timeout: 60_000 });
    const t0 = Date.now();
    await input.fill(ASK_PRESENCE);
    await askPage.getByRole("button", { name: "Ask", exact: true }).click();
    const answer = askPage.getByRole("article", { name: /^Answer to: How many people were present in Turkana/ });
    await expect(answer).toBeVisible({ timeout: 180_000 });
    await expect(answer.getByRole("link", { name: /^MOS-PRS-20250804-/ })).toBeVisible();
    const grounded = Number(((Date.now() - t0) / 1000).toFixed(1));
    const mode = (await answer.textContent())?.match(/Ollama|Extractive|LLM|extractive/i)?.[0] ?? "unknown";
    const t1 = Date.now();
    await input.fill(ASK_INDIVIDUAL);
    await askPage.getByRole("button", { name: "Ask", exact: true }).click();
    await expect(askPage.getByRole("article", { name: `Refused answer to: ${ASK_INDIVIDUAL}` })).toBeVisible({ timeout: 60_000 });
    const refusal = Number(((Date.now() - t1) / 1000).toFixed(1));
    return `grounded answer ${grounded}s (mode badge: ${mode}), refusal ${refusal}s, on ${ASK_URL ?? baseURL}`;
  });
  if (ASK_URL) await askPage.close();

  await beat(page, "Twin Studio: Turkana, 3 pins, normal vs drought", "4:15", 75, "6-twin", async () => {
    await nav(page, "Twin");
    const county = page.getByRole("combobox", { name: "County", exact: true });
    await expect(county).toHaveValue("Turkana", { timeout: 60_000 });
    await county.fill("Turkana");
    await page.keyboard.press("Enter");
    await expect(page.locator(".twin-map[data-ready]")).toBeVisible({ timeout: 60_000 });
    const box = await page.locator(".twin-map .maplibregl-canvas").boundingBox();
    if (!box) throw new Error("twin map has no box");
    const pins = page.locator(".twin-pin");
    for (const [fx, fy] of [[0.5, 0.3], [0.48, 0.5], [0.55, 0.72], [0.45, 0.4], [0.52, 0.6], [0.5, 0.82]] as const) {
      if ((await pins.count()) >= 3) break;
      await page.mouse.click(box.x + box.width * fx, box.y + box.height * fy);
    }
    await expect(pins).toHaveCount(3);
    await page.getByRole("button", { name: "Run with normal conditions" }).click();
    await expect(page.getByRole("columnheader", { name: "Normal conditions" })).toBeVisible({ timeout: 60_000 });
    await page.getByRole("radio", { name: "Drought" }).check();
    await page.getByRole("button", { name: "Run with drought conditions" }).click();
    await expect(page.getByRole("columnheader", { name: "Drought conditions" })).toBeVisible({ timeout: 60_000 });
    await expect(page.locator(".twin-table__best").getByText("Best site")).toBeVisible();
    return undefined;
  });

  await beat(page, "Trust: budget gauges, Verify chain", "5:30", 45, "7-trust", async () => {
    await nav(page, "Trust");
    await expect(page.locator(".gauge").first()).toBeVisible({ timeout: 60_000 });
    await page.getByRole("button", { name: "Verify chain" }).click();
    await expect(page.getByText(/Chain verified/)).toBeVisible({ timeout: 60_000 });
    return undefined;
  });

  await beat(page, "Close: public report", "6:15", 45, "8-report", async () => {
    await nav(page, "Report");
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible({ timeout: 60_000 });
    await settled(page);
    return undefined;
  });

  const total = Number(beats.reduce((s, b) => s + b.system_s, 0).toFixed(1));
  writeFileSync(OUT, JSON.stringify({ site: baseURL, ask_site: ASK_URL ?? baseURL, api_wake_up_s: warm_s, total_system_s: total, beats }, null, 1) + "\n");
  expect(beats.filter((b) => b.status === "over")).toEqual([]);
});
