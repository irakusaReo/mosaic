import { chromium } from "@playwright/test";
const b = await chromium.launch({ executablePath: "/opt/pw-browsers/chromium" });
const routes = (process.env.R ?? "/map").split(",");
for (const [w,h,tag] of [[1440,900,"d"],[390,844,"m"]]) {
  const p = await b.newPage({ viewport: { width: w, height: h } });
  for (const r of routes) {
    await p.goto("http://localhost:5173" + r); await p.waitForTimeout(3000);
    if (tag==="m" && process.env.MENU) { await p.getByRole("button",{name:"Menu"}).click(); await p.waitForTimeout(300); }
    const ov = await p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    const tabs = await p.evaluate(() => [...document.querySelectorAll('a[href],button:not([disabled]),input,select,textarea,[tabindex]:not([tabindex="-1"])')].filter(e => e.getClientRects().length).length);
    const name = `/tmp/chk-${tag}${r.replace(/[\/?=&]/g,"_")}.png`;
    await p.screenshot({ path: name, fullPage: !!process.env.FULL });
    console.log(tag, r, "overflow", ov, "tabstops", tabs, name);
  }
  await p.close();
}
await b.close();
