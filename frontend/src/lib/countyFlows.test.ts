import { describe, expect, it } from "vitest";

import { countyFlows } from "./countyFlows";

const matrix = {
  codes: [1, 2, 3],
  names: ["A", "B", "C"],
  values: [
    [null, 500, 12],
    [300, null, 40],
    [25, 900, null],
  ],
};

describe("countyFlows: a county's busiest flows from the published matrix", () => {
  it("lists moves to and from the county, largest first, hiding values under the threshold", () => {
    const f = countyFlows(matrix, 1, 20, 7, 10);
    expect(f.map((x) => `${x.origin_name}>${x.dest_name}:${String(x.value)}`)).toEqual(["A>B:500", "B>A:300", "C>A:25"]);
    expect(f.every((x) => x.ci95_halfwidth === 7)).toBe(true);
  });
  it("keeps at most n", () => {
    expect(countyFlows(matrix, 2, 20, 7, 2).map((x) => x.value)).toEqual([900, 500]);
  });
  it("is empty for an unknown county", () => {
    expect(countyFlows(matrix, 9, 20, 7, 10)).toEqual([]);
  });
});
