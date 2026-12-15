/// <reference types="node" />
/**
 * DIRA PRO alignment (docs/brand/DIRA-PRO-MAPPING.md): every colour, font size, spacing value and radius
 * lives in tokens.css. Other stylesheets and components may only reference tokens.
 */
import { readdirSync, readFileSync } from "node:fs";
import { join, relative } from "node:path";

// Read from disk: vitest runs with `css: false`, so CSS imports (even ?raw) come back empty.
const SRC = join(__dirname, "..");
const walk = (dir: string): string[] =>
  readdirSync(dir, { withFileTypes: true }).flatMap((e): string[] => (e.isDirectory() ? walk(join(dir, e.name)) : [join(dir, e.name)]));
const read = (files: string[]) => Object.fromEntries(files.map((f) => [relative(SRC, f), readFileSync(f, "utf8")]));
const ALL = walk(SRC);
const tokensCss = readFileSync(join(__dirname, "tokens.css"), "utf8");
const CSS = read(ALL.filter((f) => f.endsWith(".css") && !f.endsWith("tokens.css")));
const CODE = read(ALL.filter((f) => /\.tsx?$/.test(f) && !/\.test\.tsx?$/.test(f) && !f.includes("schema.d.ts") && !f.includes(join("src", "test"))));

const stripComments = (s: string) => s.replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[^:])\/\/.*$/gm, "$1");
const COLOUR = /#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?|oklch|oklab)\(/;
/** Declarations whose value must come from a token (or be a keyword / zero). */
const TOKEN_ONLY = /^(font-size|font-weight|font-family|border-radius|margin(?:-[a-z]+)?|padding(?:-[a-z]+)?|gap|row-gap|column-gap|inset)$/;
const LITERAL_LENGTH = /(?<![\w-])-?\d*\.?\d+(px|rem|em)\b/;

function declarations(css: string): { prop: string; value: string }[] {
  const out: { prop: string; value: string }[] = [];
  for (const m of stripComments(css).matchAll(/([a-z-]+)\s*:\s*([^;{}]+)[;}]/g)) {
    const [, prop, value] = m;
    if (prop && value && !prop.startsWith("--")) out.push({ prop, value: value.trim() });
  }
  return out;
}

describe("styling comes only from tokens.css", () => {
  it("finds the stylesheets and components it checks", () => {
    expect(Object.keys(CSS).length).toBeGreaterThanOrEqual(2);
    expect(Object.keys(CODE).length).toBeGreaterThan(20);
  });

  it.each(Object.keys(CSS))("%s has no literal colours, font sizes, spacing or radii", (file) => {
    const bad: string[] = [];
    for (const { prop, value } of declarations(CSS[file] ?? "")) {
      if (COLOUR.test(value)) bad.push(`${prop}: ${value}`);
      if (TOKEN_ONLY.test(prop) && LITERAL_LENGTH.test(value.replace(/var\([^)]*\)/g, ""))) bad.push(`${prop}: ${value}`);
      if (prop === "font-weight" && /^\d+$/.test(value)) bad.push(`${prop}: ${value}`);
    }
    expect(bad).toEqual([]);
  });

  it.each(Object.keys(CODE))("%s has no literal colours or inline font sizes", (file) => {
    const src = stripComments(CODE[file] ?? "");
    const bad = [...src.matchAll(/["'`][^"'`\n]*["'`]/g)].map((m) => m[0]).filter((s) => COLOUR.test(s));
    for (const m of src.matchAll(/style=\{\{([^}]*)\}\}/g)) {
      if (/\b(fontSize|fontFamily|fontWeight|borderRadius|padding\w*|margin\w*|gap)\s*:/.test(m[1] ?? "")) bad.push(`inline style: ${m[1] ?? ""}`);
    }
    expect(bad).toEqual([]);
  });

  it("labels every DIRA PRO fallback token", () => {
    // Values taken from the public web, not from DIRA PRO itself, must say so (mapping doc §1).
    expect(tokensCss).toMatch(/public-web approximation, replace with DIRA PRO/);
    expect(tokensCss).toMatch(/--ds-green-500:\s*#2cb34a;\s*\/\*\s*\[PW\]/i);
  });

  it("no longer uses the old accent #00A651", () => {
    expect(tokensCss.toLowerCase()).not.toContain("#00a651");
  });
});
