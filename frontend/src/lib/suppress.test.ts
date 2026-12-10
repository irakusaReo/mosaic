import { describe, expect, it } from "vitest";

import { previewValue } from "./suppress";

describe("previewValue (P19 privacy review: no number beside “<20”)", () => {
  const small = { unit_id: "U1", value: 12, noisy_value: 12, display_value: "<20", ci95_halfwidth: 9.8 };
  const big = { unit_id: "U2", value: 140, noisy_value: 140, display_value: "140", ci95_halfwidth: 9.8 };

  it("hides the value columns of a suppressed row", () => {
    expect(previewValue(small, "value")).toBeNull();
    expect(previewValue(small, "noisy_value")).toBeNull();
  });
  it("keeps the other columns and every column of a shown row", () => {
    expect(previewValue(small, "ci95_halfwidth")).toBe(9.8);
    expect(previewValue(small, "display_value")).toBe("<20");
    expect(previewValue(big, "value")).toBe(140);
  });
});
