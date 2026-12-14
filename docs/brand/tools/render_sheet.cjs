// Render the BRAND.md figures (construction grid, clear space, do/don't, header) with Playwright.
// Usage (repo root): node docs/brand/tools/render_sheet.cjs [webUrl]
// webUrl (optional, e.g. http://localhost:4173) adds header screenshots in light and dark.
const path = require("path");
const fs = require("fs");
const { chromium } = require("playwright");

const root = path.resolve(__dirname, "../../..");
const pub = path.join(root, "frontend/public/brand");
const out = path.join(root, "docs/brand/img");
fs.mkdirSync(out, { recursive: true });
const mark = fs.readFileSync(path.join(pub, "mosaic-mark.svg"), "utf8");
const inner = mark.replace(/^<svg[^>]*>/, "").replace(/<\/svg>$/, "").replace(/<title>.*?<\/title>/, "");
const svgOf = (body, extra = "") => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" ${extra}>${body}</svg>`;

// construction: 24-unit grid, tile/gap annotations, clear space = 1 tile (7/24 of mark width)
const grid = Array.from({ length: 25 }, (_, i) =>
  `<line x1="${i}" y1="0" x2="${i}" y2="24" stroke="#cbd5e1" stroke-width="0.04"/><line x1="0" y1="${i}" x2="24" y2="${i}" stroke="#cbd5e1" stroke-width="0.04"/>`).join("");
const construction = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="-2 -2 28 28" width="520" height="520">
  <rect x="-2" y="-2" width="28" height="28" fill="#fff"/>${grid}
  <g opacity="0.9">${inner}</g>
  <g fill="none" stroke="#dc3c3d" stroke-width="0.08"><rect x="0" y="0" width="7" height="7"/><rect x="0" y="8.5" width="15.5" height="15.5"/></g>
  <g font-family="system-ui,sans-serif" font-size="0.75" fill="#dc3c3d">
  <text x="0" y="-0.6">tile 7</text><text x="7.05" y="-0.6">gap 1.5</text><text x="0.3" y="23.3" fill="#fff">merged block 15.5 (2 tiles + gap)</text>
  <text x="17.2" y="-0.6">noise inset 0.9</text><text x="24.3" y="12">0.5</text><text x="24.3" y="20.7">0.2</text><text x="10.6" y="-0.6">0.35</text></g></svg>`;

const clear = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="-8 -8 40 40" width="360" height="360">
  <rect x="-8" y="-8" width="40" height="40" fill="#f8fafc"/>
  <rect x="-7" y="-7" width="38" height="38" fill="none" stroke="#dc3c3d" stroke-width="0.12" stroke-dasharray="0.6 0.4"/>
  ${inner}
  <g fill="#dc3c3d" opacity="0.18"><rect x="-7" y="-7" width="7" height="7"/><rect x="24" y="24" width="7" height="7"/></g>
  <text x="0.5" y="-4.6" font-family="system-ui,sans-serif" font-size="1.15" fill="#dc3c3d">clear space x = 1 tile = 7/24 of mark width</text></svg>`;

let k = 0;
const tilesMulti = inner.replace(/fill="#0f172a"/g, () => `fill="${["#e11d48", "#2563eb", "#f59e0b", "#7c3aed", "#0ea5e9"][k++ % 5]}"`);
const donts = [
  ["Do: colour on light", svgOf(inner), "#ffffff"],
  ["Do: reversed on dark", svgOf(inner.replace(/#0f172a/g, "#f8fafc").replace(/#007a39/g, "#00a651")), "#0f172a"],
  ["Do: one colour", svgOf(inner.replace(/#[0-9a-f]{6}/g, "#000000")), "#ffffff"],
  ["Don't: rotate", svgOf(`<g transform="rotate(20 12 12)">${inner}</g>`), "#ffffff"],
  ["Don't: stretch", svgOf(inner, 'preserveAspectRatio="none" style="width:100%;height:60%"'), "#ffffff"],
  ["Don't: recolour tiles", svgOf(tilesMulti), "#ffffff"],
  ["Don't: add a gradient", svgOf(`<defs><linearGradient id="g"><stop offset="0" stop-color="#00a651"/><stop offset="1" stop-color="#7c3aed"/></linearGradient></defs>${inner.replace(/fill="#[0-9a-f]{6}"/g, 'fill="url(#g)"')}`), "#ffffff"],
  ["Don't: green mark on light (#00a651 tiles)", svgOf(inner.replace(/#0f172a/g, "#00a651")), "#ffffff"],
  ["Don't: rearrange or add tiles", svgOf(inner.replace('x="0" y="8.5" width="15.5" height="15.5"', 'x="8.5" y="8.5" width="7" height="7"')), "#ffffff"],
  ["Don't: place on busy imagery", svgOf(inner), "repeating-linear-gradient(45deg,#84b9f3 0 6px,#f09a93 6px 12px)"],
];
const doHtml = `<div id="dd" style="display:grid;grid-template-columns:repeat(5,170px);gap:14px;padding:16px;background:#f8fafc;font:13px system-ui,sans-serif;color:#0f172a">
${donts.map(([l, s, bg]) => `<figure style="margin:0"><div style="height:120px;display:flex;align-items:center;justify-content:center;border:1px solid #e2e8f0;border-radius:8px;background:${bg}"><div style="width:72px;height:72px;display:flex;align-items:center;justify-content:center">${s.replace("<svg ", '<svg width="72" height="72" ')}</div></div><figcaption style="margin-top:6px;color:${l.startsWith("Do:") ? "#007a39" : "#a12528"};font-weight:600">${l}</figcaption></figure>`).join("")}</div>`;

(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ deviceScaleFactor: 2 });
  await p.setContent(`<body style="margin:0;display:flex;gap:24px;align-items:flex-start;background:#fff"><div id="c">${construction}</div><div id="k">${clear}</div></body>`);
  await p.locator("#c").screenshot({ path: path.join(out, "construction.png") });
  await p.locator("#k").screenshot({ path: path.join(out, "clear-space.png") });
  await p.setContent(`<body style="margin:0">${doHtml}</body>`);
  await p.locator("#dd").screenshot({ path: path.join(out, "do-dont.png") });
  // true-size favicon check: 16 and 32 px PNGs enlarged x8 without smoothing, on light and dark tabs
  const b64 = (n) => fs.readFileSync(path.join(pub, n)).toString("base64");
  await p.setContent(`<body style="margin:0"><div id="f" style="display:flex;gap:16px;padding:16px;font:13px system-ui;background:#fff">
    ${[["favicon-16.png", 16, "#ffffff"], ["favicon-16.png", 16, "#dee1e6"], ["favicon-32.png", 32, "#ffffff"]].map(([n, s, bg]) =>
      `<figure style="margin:0;text-align:center"><img src="data:image/png;base64,${b64(n)}" style="width:${s * 8}px;height:${s * 8}px;image-rendering:pixelated;background:${bg};border:1px solid #e2e8f0"><figcaption>${n}, x8, on ${bg}</figcaption></figure>`).join("")}</div></body>`);
  await p.locator("#f").screenshot({ path: path.join(out, "favicon-pixels.png") });
  const web = process.argv[2];
  if (web) {
    for (const theme of ["light", "dark"]) {
      const q = await b.newPage({ viewport: { width: 1280, height: 200 }, deviceScaleFactor: 2 });
      await q.addInitScript((t) => localStorage.setItem("mosaic-theme", t), theme);
      await q.goto(web + "/about");
      await q.locator("header.header").waitFor();
      await q.locator("header.header").screenshot({ path: path.join(out, `header-${theme}.png`) });
      await q.close();
    }
  }
  await b.close();
  console.log(fs.readdirSync(out).join("\n"));
})();
