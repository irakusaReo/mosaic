import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";

import { BrandLockup } from "./components/brand/BrandLockup";

import indexHtml from "../index.html?raw";
import manifestText from "../public/manifest.webmanifest?raw";

// Vite loads the shipped files at test time: SVG as text, PNG as a base64 data URL.
const SVG_TEXT = import.meta.glob<string>("../public/brand/*.svg", { query: "?raw", import: "default", eager: true });
const PNG_DATA = import.meta.glob<string>("../public/brand/*.png", { query: "?inline", import: "default", eager: true });
const SHIPPED: Record<string, string> = {};
for (const [k, v] of Object.entries({ ...SVG_TEXT, ...PNG_DATA })) SHIPPED[k.split("/").pop() ?? k] = v;

const REQUIRED = [
  "mosaic-mark.svg",
  "mosaic-mark-mono.svg",
  "mosaic-mark-reversed.svg",
  "mosaic-lockup-horizontal.svg",
  "mosaic-lockup-stacked.svg",
  "favicon.svg",
  "favicon-32.png",
  "favicon-16.png",
  "apple-touch-icon.png",
  "icon-192.png",
  "icon-512.png",
  "og-image.png",
];

/** Width and height from a PNG's IHDR chunk. */
function pngSize(dataUrl: string): [number, number] {
  const bin = atob(dataUrl.slice(dataUrl.indexOf(",") + 1));
  expect(bin.slice(1, 4)).toBe("PNG");
  const u32 = (o: number) => ((bin.charCodeAt(o) << 24) | (bin.charCodeAt(o + 1) << 16) | (bin.charCodeAt(o + 2) << 8) | bin.charCodeAt(o + 3)) >>> 0;
  return [u32(16), u32(20)];
}

describe("brand assets (docs/brand/BRAND.md)", () => {
  it.each(REQUIRED)("%s exists", (name) => {
    expect(SHIPPED[name]?.length ?? 0).toBeGreaterThan(0);
  });

  const svgs = Object.keys(SHIPPED).filter((n) => n.endsWith(".svg"));

  it.each(svgs)("%s is valid, under 4 KB, viewBox-only, titled, self-contained", (name) => {
    const text = SHIPPED[name] ?? "";
    expect(new TextEncoder().encode(text).length).toBeLessThan(4096);
    const doc = new DOMParser().parseFromString(text, "image/svg+xml");
    expect(doc.getElementsByTagName("parsererror")).toHaveLength(0);
    const root = doc.documentElement;
    expect(root.tagName).toBe("svg");
    expect(root.getAttribute("viewBox")).toMatch(/^0 0 [\d.]+ [\d.]+$/);
    expect(root.hasAttribute("width")).toBe(false);
    expect(root.hasAttribute("height")).toBe(false);
    expect(root.querySelector(":scope > title")?.textContent).toMatch(/Mosaic/);
    // no raster, no external references, no fonts
    expect(text).not.toMatch(/<image|<text|href=|@import|@font-face|url\(/);
  });

  it.each([
    ["favicon-16.png", 16, 16],
    ["favicon-32.png", 32, 32],
    ["apple-touch-icon.png", 180, 180],
    ["icon-192.png", 192, 192],
    ["icon-512.png", 512, 512],
    ["og-image.png", 1200, 630],
  ])("%s is %dx%d", (name, w, h) => {
    expect(pngSize(SHIPPED[name] ?? "")).toEqual([w, h]);
  });

  it("the manifest lists the app icons", () => {
    const m = JSON.parse(manifestText) as { name: string; icons: { src: string }[] };
    expect(m.name).toMatch(/Mosaic/);
    const srcs = m.icons.map((i) => i.src);
    expect(srcs).toEqual(expect.arrayContaining(["/brand/icon-192.png", "/brand/icon-512.png"]));
  });

  it("index.html wires favicon, theme-color, manifest and OG tags", () => {
    const html = indexHtml;
    expect(html).toContain('rel="icon" type="image/svg+xml" href="/brand/favicon.svg"');
    expect(html).toContain('href="/brand/favicon-32.png"');
    expect(html).toContain('rel="apple-touch-icon" href="/brand/apple-touch-icon.png"');
    expect(html).toContain('rel="manifest" href="/manifest.webmanifest"');
    expect(html).toMatch(/name="theme-color"[^>]+media="\(prefers-color-scheme: light\)"/);
    expect(html).toMatch(/name="theme-color"[^>]+media="\(prefers-color-scheme: dark\)"/);
    expect(html).toContain('property="og:image"');
    expect(html).toContain('name="twitter:card" content="summary_large_image"');
  });

  it("no copy overstates privacy", () => {
    expect(indexHtml).not.toMatch(/anonymous|100% private|untraceable/i);
  });
});

describe("BrandLockup", () => {
  it("renders the mark and wordmark as one decorative SVG inside the home link", () => {
    const { container } = render(
      <MemoryRouter>
        <a href="/" aria-label="Mosaic home">
          <BrandLockup />
        </a>
      </MemoryRouter>,
    );
    expect(screen.getByRole("link", { name: "Mosaic home" })).toBeInTheDocument();
    const svg = container.querySelector("svg");
    expect(svg?.getAttribute("aria-hidden")).toBe("true");
    expect(svg?.querySelectorAll("rect")).toHaveLength(6);
    expect(svg?.querySelector("rect")?.getAttribute("fill")).toBe("var(--logo-accent)");
    expect(svg?.querySelector("path")?.getAttribute("fill")).toBe("currentColor");
  });
});
