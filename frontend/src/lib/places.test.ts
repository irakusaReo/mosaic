import { describe, expect, it } from "vitest";

import { ALL_KENYA, countyOptions, filterOptions, MERGED_LABEL, overlayPadding, parsePlace, placePatch, unitOptions, WHOLE_COUNTY } from "./places";

const COUNTIES = [
  { code: 47, name: "Nairobi" },
  { code: 23, name: "Turkana" },
  { code: 6, name: "Taita Taveta" },
  { code: 1, name: "Mombasa" },
];
const UNITS = [
  { unit_id: "U-280", unit_name: "Westlands", county_code: 47, merged: false },
  { unit_id: "U-270", unit_name: "Dagoretti North", county_code: 47, merged: false },
  { unit_id: "U-024", unit_name: "Voi", county_code: 6, merged: true },
  { unit_id: "U-025", unit_name: "Mwatate", county_code: 6, merged: false },
  { unit_id: "U-200", unit_name: "Loima", county_code: 23, merged: false },
];

describe("countyOptions", () => {
  it("puts All Kenya first, then the counties alphabetically", () => {
    const opts = countyOptions(COUNTIES);
    expect(opts.map((o) => o.label)).toEqual([ALL_KENYA, "Mombasa", "Nairobi", "Taita Taveta", "Turkana"]);
    expect(opts[0]?.value).toBe("");
    expect(opts[1]?.value).toBe("1");
  });
  it("can leave out All Kenya (Twin Studio needs a county)", () => {
    expect(countyOptions(COUNTIES, { all: false }).map((o) => o.label)[0]).toBe("Mombasa");
  });
});

describe("unitOptions: the county → unit dependency", () => {
  it("is empty when no county is chosen", () => {
    expect(unitOptions(UNITS, null)).toEqual([]);
  });
  it("lists only the chosen county's units, Whole county first, alphabetically", () => {
    expect(unitOptions(UNITS, 47).map((o) => o.label)).toEqual([WHOLE_COUNTY, "Dagoretti North", "Westlands"]);
  });
  it("labels merged units as combined to protect privacy, still findable by name", () => {
    const opts = unitOptions(UNITS, 6);
    const merged = opts.find((o) => o.value === "U-024");
    expect(merged?.label).toBe(MERGED_LABEL);
    expect(merged?.detail).toBe("Includes Voi");
    expect(filterOptions(opts, "voi").map((o) => o.value)).toEqual(["U-024"]);
    // the merged unit sorts last, after the named areas
    expect(opts.map((o) => o.value)).toEqual(["", "U-025", "U-024"]);
  });
});

describe("filterOptions", () => {
  const opts = countyOptions(COUNTIES);
  it("returns everything for an empty query", () => {
    expect(filterOptions(opts, "  ")).toHaveLength(5);
  });
  it("matches case-insensitively anywhere in the name, word starts first", () => {
    expect(filterOptions(opts, "NA").map((o) => o.label)).toEqual(["Nairobi", "Turkana"]);
    expect(filterOptions(opts, "rob").map((o) => o.label)).toEqual(["Nairobi"]);
  });
  it("ignores accents and extra spaces", () => {
    expect(filterOptions([{ value: "x", label: "Murang'a" }, { value: "y", label: "Muranga" }], " murang ")).toHaveLength(2);
    expect(filterOptions([{ value: "x", label: "Élgeyo" }], "elg")).toHaveLength(1);
  });
  it("drops the All Kenya / Whole county reset option once the user types", () => {
    expect(filterOptions(opts, "a").some((o) => o.label === ALL_KENYA)).toBe(false);
  });
  it("returns nothing when no name matches", () => {
    expect(filterOptions(opts, "zzz")).toEqual([]);
  });
});

describe("parsePlace: URL state", () => {
  const index = { counties: new Set(COUNTIES.map((c) => c.code)), unitCounty: new Map(UNITS.map((u) => [u.unit_id, u.county_code])) };
  const p = (q: string) => parsePlace(new URLSearchParams(q), index);
  it("reads county and unit", () => {
    expect(p("county=47&unit=U-280&week=2025-08-04")).toEqual({ county: 47, unit: "U-280" });
  });
  it("is All Kenya when nothing is given", () => {
    expect(p("")).toEqual({ county: null, unit: null });
  });
  it("derives the county from a unit (older shared links had only ?unit=)", () => {
    expect(p("unit=U-200")).toEqual({ county: 23, unit: "U-200" });
  });
  it("drops a unit that is not in the chosen county, and unknown codes", () => {
    expect(p("county=47&unit=U-200")).toEqual({ county: 47, unit: null });
    expect(p("county=99")).toEqual({ county: null, unit: null });
    expect(p("county=abc&unit=U-999")).toEqual({ county: null, unit: null });
  });
  it("keeps the raw values while the geo lists are still loading", () => {
    expect(parsePlace(new URLSearchParams("county=47&unit=U-280"), null)).toEqual({ county: 47, unit: "U-280" });
  });
});

describe("placePatch", () => {
  it("choosing a county clears the unit; All Kenya clears both", () => {
    expect(placePatch({ county: 23 })).toEqual({ county: "23", unit: null });
    expect(placePatch({ county: null })).toEqual({ county: null, unit: null });
  });
  it("choosing a unit sets its county too", () => {
    expect(placePatch({ county: 47, unit: "U-280" })).toEqual({ county: "47", unit: "U-280" });
  });
});

describe("overlayPadding", () => {
  const map = { left: 0, top: 0, right: 800, bottom: 500, width: 800, height: 500 };
  it("is the base padding with nothing on top of the map", () => {
    expect(overlayPadding(map, [], 24)).toEqual({ top: 24, right: 24, bottom: 24, left: 24 });
  });
  it("adds the width of an overlay sidebar covering the left edge", () => {
    expect(overlayPadding(map, [{ left: -10, top: 0, right: 240, bottom: 900, width: 250, height: 900 }], 24).left).toBe(264);
  });
  it("adds a panel on the right edge to the right padding", () => {
    expect(overlayPadding(map, [{ left: 600, top: 0, right: 800, bottom: 500, width: 200, height: 500 }], 24).right).toBe(224);
  });
  it("ignores overlays that do not touch the map", () => {
    expect(overlayPadding(map, [{ left: 900, top: 0, right: 1000, bottom: 100, width: 100, height: 100 }], 24)).toEqual({ top: 24, right: 24, bottom: 24, left: 24 });
  });
  it("never leaves less than a third of the map to fit into", () => {
    const p = overlayPadding(map, [{ left: 0, top: 0, right: 790, bottom: 500, width: 790, height: 500 }], 24);
    expect(map.width - p.left - p.right).toBeGreaterThanOrEqual(map.width / 3 - 1);
  });
});
