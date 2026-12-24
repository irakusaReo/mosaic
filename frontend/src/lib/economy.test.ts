import type { Mpesa } from "./economy";
import { cellAt, choropleth, compareRows, eventSpans, formatCompare, KENYA, parseCompare, ranking, seriesOf, weekIndex } from "./economy";

import FX from "../test/fixtures.json";

const M = FX.mpesa as unknown as Mpesa;
const last = M.periods.length - 1;

describe("economic view logic (07)", () => {
  it("keeps every county in its own colour slot when one is removed", () => {
    expect(parseCompare("10,42,47", 23)).toEqual([10, 42, 47]);
    expect(formatCompare([10, null, 47])).toBe("10,,47");
    expect(parseCompare("10,,47", 23)).toEqual([10, null, 47]);
    expect(formatCompare([null, null, null])).toBeNull();
  });

  it("drops repeats, the chosen county, unknown codes and anything past three", () => {
    expect(parseCompare("23,99,abc", 23)).toEqual([null, null, null]);
    expect(parseCompare("1,1,2,3", 23)).toEqual([1, null, 2]);
    expect(parseCompare("0", 23)).toEqual([KENYA, null, null]);
  });

  it("reads one week with its margin and release, and nothing for an unpublished week", () => {
    const c = cellAt(M, KENYA, last);
    expect(c).toMatchObject({ index: M.national.index_value[last], release: M.periods[last]?.release_id });
    expect(weekIndex(M, "2099-01-05")).toBe(-1);
    expect(cellAt(M, KENYA, -1)).toBeNull();
  });

  it("ranks counties highest first and colours each of them", () => {
    const rows = ranking(M, last, "yoy");
    expect(rows.map((r) => r.value)).toEqual([...rows.map((r) => r.value)].sort((a, b) => b - a));
    expect(Object.keys(choropleth(rows, "yoy").tokens)).toHaveLength(M.counties.length);
    expect(choropleth(rows, "index").div).toBeNull();
  });

  it("joins the model line to the last published week and never marks it as published", () => {
    const forecast = FX["mpesa:forecast"] as unknown as NonNullable<Parameters<typeof compareRows>[2][number]>;
    const rows = compareRows(M, [seriesOf(M, 23) ?? null], [forecast]);
    const joint = rows[last];
    expect(joint?.f0).toBe(joint?.v0);
    const ahead = rows.slice(last + 1);
    expect(ahead).toHaveLength(forecast.points.length);
    expect(ahead.every((r) => r.release === undefined && r.v0 === undefined && r.g0 !== undefined)).toBe(true);
  });

  it("shows only events that touch the places on the chart, and all of them for Kenya", () => {
    const events = FX["mpesa:events"].events as Parameters<typeof eventSpans>[0];
    const weeks = ["2025-07-14", "2025-07-21", "2025-09-22", "2025-09-29", "2026-02-02", "2026-03-09", "2026-03-16", "2026-04-27", "2026-05-11", "2026-05-18", "2026-09-28", "2026-10-05"];
    expect(eventSpans(events, [23], weeks)).toEqual([{ type: "drought", from: "2025-07-21", to: "2025-09-29", counties: ["Turkana"] }]);
    expect(eventSpans(events, [KENYA], weeks).map((e) => e.type)).toEqual(["drought", "price_shock", "flood", "surge"]);
    expect(eventSpans(events, [1], weeks)).toEqual([]);
  });
});
