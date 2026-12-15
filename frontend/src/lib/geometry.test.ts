import { contains, interiorPoint } from "./geometry";

const square: GeoJSON.Polygon = { type: "Polygon", coordinates: [[[0, 0], [4, 0], [4, 4], [0, 4], [0, 0]]] };
// a "C" shape: its bounding-box centre (2, 2) is outside the shape
const cShape: GeoJSON.Polygon = { type: "Polygon", coordinates: [[[0, 0], [4, 0], [4, 1], [1, 1], [1, 3], [4, 3], [4, 4], [0, 4], [0, 0]]] };
const withHole: GeoJSON.Polygon = { type: "Polygon", coordinates: [square.coordinates[0] ?? [], [[1, 1], [3, 1], [3, 3], [1, 3], [1, 1]]] };

describe("geometry", () => {
  it("tests containment and respects holes", () => {
    expect(contains(square, 2, 2)).toBe(true);
    expect(contains(square, 5, 2)).toBe(false);
    expect(contains(withHole, 2, 2)).toBe(false);
    expect(contains(withHole, 0.5, 2)).toBe(true);
  });

  it("finds a point inside concave shapes and shapes with holes", () => {
    for (const g of [square, cShape, withHole]) {
      const p = interiorPoint(g);
      expect(p).not.toBeNull();
      if (p) expect(contains(g, p.lon, p.lat)).toBe(true);
    }
    expect(contains(cShape, 2, 2)).toBe(false);
  });

  it("uses the largest part of a multipolygon", () => {
    const multi: GeoJSON.MultiPolygon = { type: "MultiPolygon", coordinates: [[[[10, 10], [10.1, 10], [10.1, 10.1], [10, 10.1], [10, 10]]], square.coordinates] };
    const p = interiorPoint(multi);
    expect(p && p.lon < 4).toBe(true);
  });
});
