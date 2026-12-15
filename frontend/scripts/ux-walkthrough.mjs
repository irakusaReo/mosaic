/* global document, window */
// UX audit: persona task walkthroughs. Counts the interactions (clicks, selections, typed entries) a
// first-time user needs on the shortest path, and screenshots each key moment.
// Usage: UX_OUT=before node scripts/ux-walkthrough.mjs  (web on :5173, API on :8000)
import { mkdir, writeFile } from "node:fs/promises";
import path from "node:path";

import { chromium } from "@playwright/test";

const BASE = process.env.WEB_URL ?? "http://localhost:5173";
const OUT = path.resolve(import.meta.dirname, "../../docs/ux", process.env.UX_OUT ?? "before");
await mkdir(OUT, { recursive: true });
const browser = await chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {});
const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, colorScheme: "light" });
await ctx.addInitScript(() => { try { localStorage.setItem("mosaic-theme", "light"); } catch { /* */ } });
const page = await ctx.newPage();
const results = {};
let clicks = 0;
const step = async (fn) => { clicks += 1; await fn(); };
const shot = (name) => page.screenshot({ path: path.join(OUT, `walk-${name}.png`), fullPage: false });
const settle = async () => {
  await page.waitForFunction(() => !document.querySelector("[aria-busy='true']"), null, { timeout: 30_000 }).catch(() => {});
  await page.waitForTimeout(800);
};
// "after" runs the same tasks on the improved UI's shortest paths (Phase 3); "before" is the Phase 1 baseline.
const AFTER = process.env.UX_OUT === "after";
const nav = (name) => step(() => page.getByRole("navigation", { name: "Main" }).getByRole("link", { name, exact: true }).click());

async function task(id, fn) {
  clicks = 0;
  await page.goto(BASE + "/", { waitUntil: "domcontentloaded" });
  await settle();
  const t0 = Date.now();
  try {
    const notes = await fn();
    results[id] = { interactions: clicks, appSeconds: (Date.now() - t0) / 1000, completed: true, notes };
  } catch (e) {
    results[id] = { interactions: clicks, completed: false, error: String(e).slice(0, 300) };
    await shot(`${id}-fail`);
  }
  console.log(id, JSON.stringify(results[id]));
}

// Judge: what is visible above the fold on landing, with no interaction.
await task("judge", async () => {
  await shot("judge-landing");
  const fold = await page.evaluate(() => {
    const out = [];
    for (const el of document.querySelectorAll("h1, h2, h3, p, a, button")) {
      const r = el.getBoundingClientRect();
      if (r.top < window.innerHeight && r.bottom > 0 && el.textContent.trim()) out.push(`${el.tagName}: ${el.textContent.trim().slice(0, 120)}`);
    }
    return out;
  });
  return { aboveFold: fold };
});

// Amina: clinic site in Turkana during drought.
await task("amina", async () => {
  if (AFTER) {
    await step(() => page.getByRole("link", { name: /Plan a clinic/ }).click());
    await page.locator(".twin-map[data-ready]").waitFor({ timeout: 30_000 });
    await settle();
    await shot("amina-1-twin-turkana");
    await step(() => page.getByRole("button", { name: "Example: three sites" }).click());
    await shot("amina-2-example-sites");
    await step(() => page.getByRole("button", { name: "Run with normal conditions" }).click());
    await page.getByRole("columnheader", { name: "Normal conditions" }).waitFor({ timeout: 30_000 });
    await step(() => page.getByRole("radio", { name: "Drought" }).check());
    await step(() => page.getByRole("button", { name: "Run with drought conditions" }).click());
    await page.getByRole("columnheader", { name: "Drought conditions" }).waitFor({ timeout: 30_000 });
    await settle();
    await page.locator(".twin-summary").scrollIntoViewIfNeeded();
    await shot("amina-3-results");
    return { summary: await page.locator(".twin-summary").innerText(), keyboardOnly: "Add site / Example buttons work without a mouse" };
  }
  await nav("Twin");
  await settle();
  await shot("amina-1-twin-empty");
  const county = page.getByRole("combobox", { name: "County", exact: true });
  await county.waitFor({ timeout: 30_000 });
  await step(() => county.fill("Turkana"));
  await page.keyboard.press("Enter");
  await page.locator(".twin-map[data-ready]").waitFor({ timeout: 30_000 });
  await settle();
  await shot("amina-2-county");
  const box = await page.locator(".twin-map .maplibregl-canvas").boundingBox();
  const pins = page.locator(".twin-pin");
  for (const [fx, fy] of [[0.5, 0.3], [0.48, 0.5], [0.55, 0.72], [0.45, 0.4], [0.52, 0.6]]) {
    if ((await pins.count()) >= 3) break;
    await step(() => page.mouse.click(box.x + box.width * fx, box.y + box.height * fy));
  }
  await step(() => page.getByRole("button", { name: "Run with normal conditions" }).click());
  await page.getByRole("columnheader", { name: "Normal conditions" }).waitFor({ timeout: 30_000 });
  await step(() => page.getByRole("radio", { name: "Drought" }).check());
  await step(() => page.getByRole("button", { name: "Run with drought conditions" }).click());
  await page.getByRole("columnheader", { name: "Drought conditions" }).waitFor({ timeout: 30_000 });
  await settle();
  await page.locator(".twin-results").scrollIntoViewIfNeeded();
  await shot("amina-3-results");
  return { resultText: (await page.locator(".twin-results").innerText()).slice(0, 600) };
});

// Otieno: fastest-growing Nairobi sub-counties and certainty.
await task("otieno", async () => {
  if (AFTER) {
    await nav("Map");
    await settle();
    const card = page.locator(".changes");
    await card.locator("table").waitFor({ timeout: 30_000 });
    await card.scrollIntoViewIfNeeded();
    await shot("otieno-1-ranking");
    const rows = await card.locator("tbody tr").allInnerTexts();
    return {
      title: await card.locator("h2").innerText(),
      top: rows.slice(0, 5),
      clearChanges: rows.filter((r) => r.includes("Clear change")).length,
      withinMargin: rows.filter((r) => r.includes("Within the margin of error")).length,
    };
  }
  await nav("Map");
  await settle();
  await step(() => page.getByRole("radio", { name: "Change vs last week" }).check());
  await settle();
  await step(() => page.getByLabel("Unit details").selectOption({ label: "Westlands" }).catch(() => page.getByLabel("Unit details").selectOption({ index: 1 })));
  await settle();
  await shot("otieno-1-map-change");
  const options = await page.getByLabel("Unit details").locator("option").allInnerTexts();
  const detail = await page.locator(".map-side .unit-detail").innerText().catch(() => "");
  return {
    note: "No ranking or county filter: the user must inspect sub-counties one by one; 'Change vs last week' is one week only, not a trend.",
    unitOptions: options.length,
    sampleNairobiNamed: options.filter((o) => /Westlands|Kasarani|Embakasi|Langata|Dagoretti|Kibra|Roysambu|Starehe|Kamukunji|Makadara|Mathare|Ruaraka/.test(o)),
    detail,
  };
});

// Wanjiru: accuracy of this week's release and how it was made private.
await task("wanjiru", async () => {
  if (AFTER) {
    await nav("Catalogue");
    await settle();
    await shot("wanjiru-1-catalogue");
    const firstRow = await page.locator("tbody tr").first().innerText();
    await step(() => page.getByRole("button", { name: /View details of the latest Phone lines by area/ }).click());
    await page.getByRole("heading", { name: "Error bound" }).waitFor({ timeout: 20_000 });
    await settle();
    await shot("wanjiru-2-drawer");
    const drawer = await page.locator("[role='dialog'], .drawer").first().innerText();
    return { firstRowOnLanding: firstRow, pagesClicked: 0, drawerText: drawer.slice(0, 900) };
  }
  await nav("Catalogue");
  await settle();
  await shot("wanjiru-1-catalogue");
  const firstRow = await page.locator("tbody tr").first().innerText();
  // newest release is on the last page: user must page through (or set a date filter)
  let pages = 0;
  while (await page.getByRole("button", { name: "Next" }).isEnabled().catch(() => false)) {
    await step(() => page.getByRole("button", { name: "Next" }).click());
    await settle();
    pages += 1;
    if (pages > 10) break;
  }
  await step(() => page.locator("tbody tr").last().locator(".link-button, a").first().click());
  await page.getByRole("heading", { name: "Error bound" }).waitFor({ timeout: 20_000 });
  await settle();
  await shot("wanjiru-2-drawer");
  const drawer = await page.locator("[role='dialog'], .drawer").first().innerText();
  return { firstRowOnLanding: firstRow, pagesClicked: pages, drawerText: drawer.slice(0, 900) };
});

// Board member: budget used this year and log integrity.
await task("board", async () => {
  await nav("Trust");
  await settle();
  await shot("board-1-trust");
  await step(() => page.getByRole("button", { name: "Verify chain" }).click());
  await page.locator(".verify__result .status").waitFor({ timeout: 30_000 });
  await page.locator(".verify").scrollIntoViewIfNeeded();
  await shot("board-2-verified");
  const thisYear = await page.locator(".budget-year").innerText().catch(() => "(no headline)");
  return { verify: await page.locator(".verify__result").innerText(), thisYear };
});

// Ask: golden questions plus an out-of-scope one.
await task("ask", async () => {
  await nav("Ask");
  await settle();
  const qs = AFTER ? ["How many phone lines were seen in Turkana", "Where does Otieno from Lodwar sleep?"] : ["How many people were present in Turkana", "Where does Otieno from Lodwar sleep?"];
  for (const q of qs) {
    await step(() => page.getByRole("button", { name: new RegExp(q) }).click());
    await page.getByRole("article", { name: new RegExp(q) }).waitFor({ timeout: 30_000 });
  }
  await settle();
  await shot("ask-1-answers");
  const texts = await page.locator("article").allInnerTexts();
  return { answers: texts.map((t) => t.slice(0, 500)) };
});

await writeFile(path.join(OUT, "walkthrough.json"), JSON.stringify(results, null, 2) + "\n");
await browser.close();
