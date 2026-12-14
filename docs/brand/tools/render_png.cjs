// Rasterise the brand SVGs to the PNG exports with Playwright's Chromium (pre-installed).
// Usage (repo root): node docs/brand/tools/render_png.cjs
// Each SVG is drawn into an exactly sized page at deviceScaleFactor 1, so a 16 px PNG is
// what a browser really paints at 16 px.
const path = require("path");
const fs = require("fs");
const { chromium } = require("playwright");

const root = path.resolve(__dirname, "../../..");
const pub = path.join(root, "frontend/public/brand");
const tools = __dirname;

const jobs = [
  { src: path.join(tools, "favicon-static.svg"), out: "favicon-16.png", w: 16, h: 16, transparent: true },
  { src: path.join(tools, "favicon-static.svg"), out: "favicon-32.png", w: 32, h: 32, transparent: true },
  { src: path.join(pub, "app-icon.svg"), out: "apple-touch-icon.png", w: 180, h: 180 },
  { src: path.join(pub, "app-icon.svg"), out: "icon-192.png", w: 192, h: 192 },
  { src: path.join(pub, "app-icon.svg"), out: "icon-512.png", w: 512, h: 512 },
  { src: path.join(tools, "og-image.svg"), out: "og-image.png", w: 1200, h: 630 },
];

(async () => {
  const browser = await chromium.launch();
  for (const j of jobs) {
    const page = await browser.newPage({ viewport: { width: j.w, height: j.h }, deviceScaleFactor: 1 });
    const svg = fs.readFileSync(j.src, "utf8");
    await page.setContent(
      `<!doctype html><html><body style="margin:0;background:transparent">` +
        `<img src="data:image/svg+xml;base64,${Buffer.from(svg).toString("base64")}" width="${j.w}" height="${j.h}" style="display:block"></body></html>`,
    );
    await page.waitForFunction(() => document.images[0].complete);
    await page.screenshot({ path: path.join(pub, j.out), omitBackground: !!j.transparent, clip: { x: 0, y: 0, width: j.w, height: j.h } });
    await page.close();
    console.log(`${j.out} ${j.w}x${j.h} ${fs.statSync(path.join(pub, j.out)).size} B`);
  }
  await browser.close();
})();
