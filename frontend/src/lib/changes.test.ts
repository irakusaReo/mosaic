import type { Schemas } from "../api/client";
import { rankChanges } from "./changes";

const H = 4 * Math.log(20); // half-width of a release with Laplace scale 4 (02 §4), = 11.98
const row = (unit_id: string, value: number, county_code = 47, display?: string): Schemas["PresenceRow"] => ({
  unit_id,
  unit_name: unit_id,
  county_code,
  value,
  display_value: display ?? String(value),
  ci95_halfwidth: H,
  synthetic_value: value,
  merged: false,
});
const week = (i: number, rows: Schemas["PresenceRow"][]): Schemas["Presence"] => ({
  release_id: `MOS-PRS-2026010${String(i)}-000000`,
  week_start: `2026-01-0${String(i)}`,
  week_end: `2026-01-0${String(i)}`,
  rows,
  meta: { synthetic: true, generated_at: "", scale_n: 20, scale_note: "" },
});

// 8 weeks: A goes 100 → 120 (a clear rise), B goes 200 → 190 (a fall), C goes 300 → 304 (noise), D is in another county
const A = [100, 100, 100, 100, 120, 120, 120, 120];
const B = [200, 200, 200, 200, 190, 190, 190, 190];
const C = [300, 302, 298, 300, 304, 304, 304, 304];
const WEEKS = A.map((_, i) => week(i + 1, [row("A", A[i] ?? 0), row("B", B[i] ?? 0), row("C", C[i] ?? 0), row("D", 999, 1)]));

describe("rankChanges (D2)", () => {
  it("compares the mean of the last 4 releases with the mean of the 4 before, with the hand-computed margin", () => {
    const r = rankChanges(WEEKS, 47, "4v4");
    if (!r) throw new Error("no ranking");
    // Laplace scale b = 4 for every release: Var(mean of 4) = 4 × 2 × 4² / 4² = 8; Var(diff) = 8 + 8 = 16;
    // margin = 1.96 × √16 = 7.84
    for (const c of r.changes) expect(c.margin).toBeCloseTo(7.84, 6);
    const a = r.changes.find((c) => c.unitId === "A");
    expect(a?.diff).toBe(20);
    expect(a?.pct).toBeCloseTo(20, 6);
    expect(a?.withinMargin).toBe(false);
    const c = r.changes.find((x) => x.unitId === "C");
    expect(c?.diff).toBe(4); // 304 − 300
    expect(c?.withinMargin).toBe(true);
    // clear changes first, by size of % change (rise or fall); the within-margin row last; other counties left out
    expect(r.changes.map((x) => x.unitId)).toEqual(["A", "B", "C"]);
    expect(r.changes.find((x) => x.unitId === "B")?.pct).toBeCloseTo(-5, 6);
  });

  it("week on week uses the last two releases only, with margin 1.96 × √(2b² + 2b²)", () => {
    const r = rankChanges(WEEKS, 47, "wow");
    if (!r) throw new Error("no ranking");
    // b = 4: Var(diff) = 2·16 + 2·16 = 64, margin = 1.96 × 8 = 15.68
    expect(r.changes[0]?.margin).toBeCloseTo(15.68, 6);
    expect(r.changes.every((x) => x.diff === 0)).toBe(true);
    expect(r.recent).toHaveLength(1);
  });

  it("leaves out areas with a hidden (<20) value in the window and needs enough weeks", () => {
    const withHidden = WEEKS.map((w, i) => (i === 6 ? { ...w, rows: [...w.rows.filter((x) => x.unit_id !== "A"), row("A", 0, 47, "<20")] } : w));
    const r = rankChanges(withHidden, 47, "4v4");
    expect(r?.notEnoughData.map((x) => x.unitId)).toEqual(["A"]);
    expect(rankChanges(WEEKS.slice(0, 7), 47, "4v4")).toBeNull();
  });
});
