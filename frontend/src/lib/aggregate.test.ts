import { describe, expect, it } from "vitest";

import { countyNetwork, countyPresence } from "./aggregate";

const row = (unit_id: string, county_code: number, value: number, h: number, display?: string) => ({
  unit_id,
  unit_name: unit_id,
  county_code,
  merged: false,
  value,
  ci95_halfwidth: h,
  display_value: display ?? String(value),
});

describe("countyPresence: sum of a county's published areas", () => {
  it("adds the areas and combines their noise into an approx. margin", () => {
    const rows = [row("a", 1, 100, 30), row("b", 1, 200, 40), row("c", 2, 999, 10)];
    const agg = countyPresence(rows, 1);
    expect(agg?.total).toBe(300);
    expect(agg?.areas).toBe(2);
    expect(agg?.hidden).toBe(0);
    // Laplace scale b = h / ln 20, variance 2b², summed; 95% margin = 1.96 × sd
    const sd = Math.sqrt(2 * (30 / Math.log(20)) ** 2 + 2 * (40 / Math.log(20)) ** 2);
    expect(agg?.margin).toBeCloseTo(1.96 * sd, 6);
  });
  it("leaves hidden (<20) areas out and says how many", () => {
    const agg = countyPresence([row("a", 1, 100, 30), row("b", 1, 12, 30, "<20")], 1);
    expect(agg?.total).toBe(100);
    expect(agg?.hidden).toBe(1);
  });
  it("is null for a county with no rows", () => {
    expect(countyPresence([row("a", 1, 100, 30)], 9)).toBeNull();
  });
});

describe("countyNetwork", () => {
  it("adds sites and gives the site-weighted average", () => {
    const net = [
      { unit_id: "a", unit_name: "a", county_code: 1, sites: 10, availability_pct: 99, peak_load_pct: 50 },
      { unit_id: "b", unit_name: "b", county_code: 1, sites: 30, availability_pct: 95, peak_load_pct: 70 },
    ];
    const agg = countyNetwork(net, 1, "availability_pct");
    expect(agg?.sites).toBe(40);
    expect(agg?.average).toBeCloseTo(96, 6);
    expect(countyNetwork(net, 2, "availability_pct")).toBeNull();
  });
});
