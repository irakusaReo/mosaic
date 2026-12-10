import { bboxOf, blankStyle, loadStyle } from "./mapStyle";

describe("map style loading", () => {
  it("uses the remote style when it loads", async () => {
    const style = { version: 8, sources: {}, layers: [] };
    const res = await loadStyle("https://example.test/style", "#fff", 1000, () => Promise.resolve(new Response(JSON.stringify(style))));
    expect(res).toEqual({ style, fallback: false });
  });

  it("falls back to a blank style on HTTP error", async () => {
    const res = await loadStyle("https://example.test/style", "#123456", 1000, () => Promise.resolve(new Response("", { status: 503 })));
    expect(res.fallback).toBe(true);
    expect(res.style).toEqual(blankStyle("#123456"));
  });

  it("falls back to a blank style on timeout", async () => {
    const hang: typeof fetch = (_u, init) =>
      new Promise((_r, reject) => {
        init?.signal?.addEventListener("abort", () => {
          reject(new Error("aborted"));
        });
      });
    const res = await loadStyle("https://example.test/style", "#fff", 20, hang);
    expect(res.fallback).toBe(true);
  });

  it("computes the bounding box of every coordinate", () => {
    const fc: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: [
        { type: "Feature", properties: {}, geometry: { type: "Polygon", coordinates: [[[1, 2], [3, -4], [0, 5], [1, 2]]] } },
        { type: "Feature", properties: {}, geometry: { type: "MultiPolygon", coordinates: [[[[7, 0], [6, 1], [7, 0]]]] } },
      ],
    };
    expect(bboxOf(fc)).toEqual([[0, -4], [7, 5]]);
  });
});
