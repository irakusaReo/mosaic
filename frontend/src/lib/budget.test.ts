import type { Schemas } from "../api/client";
import { yearTotal } from "./budget";

const BUDGET = {
  privacy_unit: "one synthetic SIM",
  composition: "basic",
  datasets: [
    { dataset: "presence_weekly", annual_cap: 13, years: [{ year: 2025, spent: 13, releases: 52, remaining: 0 }, { year: 2026, spent: 11.75, releases: 47, remaining: 1.25 }] },
    { dataset: "od_monthly", annual_cap: 6, years: [{ year: 2025, spent: 6, releases: 12, remaining: 0 }, { year: 2026, spent: 5.5, releases: 11, remaining: 0.5 }] },
    { dataset: "mpesa_index_weekly", annual_cap: 13, years: [{ year: 2026, spent: 10.75, releases: 43, remaining: 2.25 }] },
  ],
  uncapped: [{ dataset: "network_weekly", releases: 104 }],
  meta: { synthetic: true, generated_at: "" },
} as unknown as Schemas["Budget"];

describe("yearTotal (UX-09)", () => {
  it("sums the budget spent across datasets for the latest year (basic composition, per phone line)", () => {
    // 11.75 + 5.5 + 10.75 = 28; caps 13 + 6 + 13 = 32
    expect(yearTotal(BUDGET)).toEqual({ year: 2026, spent: 28, cap: 32, releases: 101 });
  });
  it("can total an earlier year; the cap is always the sum of every dataset's cap", () => {
    expect(yearTotal(BUDGET, 2025)).toEqual({ year: 2025, spent: 19, cap: 32, releases: 64 });
  });
  it("returns null when nothing was published", () => {
    expect(yearTotal({ ...BUDGET, datasets: [] })).toBeNull();
  });
});
