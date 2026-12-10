import { classify, divergingBreaks, divergingClass, niceRound, quantileBreaks } from "./classes";

describe("class breaks", () => {
  it("rounds to two significant figures", () => {
    expect(niceRound(1234)).toBe(1200);
    expect(niceRound(0.04567)).toBeCloseTo(0.046);
    expect(niceRound(-87)).toBe(-87);
  });

  it("splits values into quantile classes", () => {
    const values = Array.from({ length: 100 }, (_, i) => i + 1);
    const breaks = quantileBreaks(values, 5);
    expect(breaks).toEqual([21, 41, 60, 80]);
    expect(classify(1, breaks)).toBe(0);
    expect(classify(21, breaks)).toBe(1);
    expect(classify(100, breaks)).toBe(4);
  });

  it("drops duplicate breaks for flat data", () => {
    expect(quantileBreaks([5, 5, 5, 5], 5)).toEqual([5]);
    expect(quantileBreaks([], 5)).toEqual([]);
  });

  it("gives symmetric diverging classes with a neutral middle", () => {
    const br = divergingBreaks([-40, -20, -10, -2, 0, 3, 9, 22, 41]);
    expect(br[0]).toBeLessThanOrEqual(br[1]);
    expect(br[1]).toBeLessThanOrEqual(br[2]);
    expect(divergingClass(0, br)).toBe(0);
    expect(divergingClass(-1000, br)).toBe(-3);
    expect(divergingClass(1000, br)).toBe(3);
  });
});
