// @vitest-environment node
// Runs the real eslint.config.js (typed linting) on fixture files written into the scoped
// folders, so this checks the rule and where it applies. Fixtures are removed afterwards.
import { rm, writeFile, mkdir } from "node:fs/promises";
import path from "node:path";

import { ESLint } from "eslint";
import { describe, expect, it } from "vitest";

const root = path.resolve(import.meta.dirname, "..");
const eslint = new ESLint({ cwd: root });
let seq = 0;

async function rawNumberMessages(code, dir = "src/views") {
  seq += 1;
  const file = path.join(root, dir, `__lint_fixture_${String(process.pid)}_${String(seq)}.tsx`);
  await mkdir(path.dirname(file), { recursive: true });
  await writeFile(file, code);
  try {
    const [result] = await eslint.lintFiles([file]);
    const fatal = result.messages.filter((m) => m.fatal);
    if (fatal.length) throw new Error(fatal.map((m) => m.message).join("\n"));
    return result.messages.filter((m) => m.ruleId === "mosaic/no-raw-numbers").map((m) => m.line);
  } finally {
    await rm(file, { force: true });
  }
}

const HEAD = `const Figure = (_p: { value: number; source: string }) => null;\ndeclare const n: number;\ndeclare const s: string;\ndeclare const maybe: number | null;\n`;

// The first typed lint builds a TypeScript program (several seconds).
describe("mosaic/no-raw-numbers", { timeout: 60_000 }, () => {
  it.each([
    ["digits in JSX text", `export const A = () => <p>47 counties</p>;`],
    ["numeric literal child", `export const A = () => <p>{12}</p>;`],
    ["typed number child", `export const A = () => <p>{n}</p>;`],
    ["nullable number child", `export const A = () => <p>{maybe}</p>;`],
    ["formatting call", `export const A = () => <p>{n.toFixed(1)}</p>;`],
    ["Intl format", `export const A = () => <p>{new Intl.NumberFormat("en-GB").format(n)}</p>;`],
    ["template with a number", "export const A = () => <p>{`${n} SIMs`}</p>;"],
    ["conditional branch", `export const A = ({ ok }: { ok: boolean }) => <p>{ok ? n : "none"}</p>;`],
  ])("reports %s", async (_name, body) => {
    expect(await rawNumberMessages(HEAD + body)).toHaveLength(1);
  });

  it.each([
    ["a number inside <Figure>", `export const A = () => <p><Figure value={n} source="synthetic" /></p>;`],
    ["digits that are part of a word", `export const A = () => <p>Phase V2 and P10</p>;`],
    ["a hyphenated name", `export const A = () => <p>SHA-256 and ADM1/ADM2</p>;`],
    ["a date in <time>", `export const A = () => <p><time dateTime="2025-08-04">4 Aug 2025</time></p>;`],
    ["a cited fact ID", `export const A = () => <p>DPIA <cite data-source="F-08">[F-08]</cite></p>;`],
    ["a string child", `export const A = () => <p>{s}</p>;`],
    ["a number in an attribute", "export const A = () => <div aria-label={`${n}`} />;"],
    ["ReactNode children", `import type { ReactNode } from "react";\nexport const A = ({ children }: { children: ReactNode }) => <p>{children}</p>;`],
  ])("allows %s", async (_name, body) => {
    expect(await rawNumberMessages(HEAD + body)).toEqual([]);
  });

  it("applies to data components and not to shell chrome", async () => {
    const code = HEAD + `export const A = () => <p>{n}</p>;`;
    expect(await rawNumberMessages(code, "src/components/map")).toHaveLength(1);
    expect(await rawNumberMessages(code, "src/components")).toEqual([]);
  });
});
