/** Small planar helpers for unit polygons (lon/lat), used to place and name clinic sites without a mouse. */
type Ring = readonly (readonly number[])[];
type Polys = Ring[][]; // polygons, each a list of rings (outer first)

function polygonsOf(g: GeoJSON.Geometry | null): Polys {
  if (!g) return [];
  if (g.type === "Polygon") return [g.coordinates];
  if (g.type === "MultiPolygon") return g.coordinates;
  return [];
}

function inRing(x: number, y: number, ring: Ring): boolean {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi = 0, yi = 0] = ring[i] ?? [];
    const [xj = 0, yj = 0] = ring[j] ?? [];
    if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

/** Even-odd test over every ring, so holes are respected. */
export function contains(g: GeoJSON.Geometry | null, lon: number, lat: number): boolean {
  return polygonsOf(g).some((rings) => rings.reduce((acc, r) => (inRing(lon, lat, r) ? !acc : acc), false));
}

const ringArea = (r: Ring) => {
  let a = 0;
  for (let i = 0, j = r.length - 1; i < r.length; j = i++) a += ((r[j]?.[0] ?? 0) + (r[i]?.[0] ?? 0)) * ((r[j]?.[1] ?? 0) - (r[i]?.[1] ?? 0));
  return Math.abs(a / 2);
};

/**
 * A point guaranteed to lie inside the geometry's largest polygon: the middle of the widest
 * horizontal run across it, on the line through the middle of its height. Null for empty geometry.
 */
export function interiorPoint(g: GeoJSON.Geometry | null): { lat: number; lon: number } | null {
  const polys = polygonsOf(g);
  const biggest = [...polys].sort((a, b) => ringArea(b[0] ?? []) - ringArea(a[0] ?? []))[0];
  const outer = biggest?.[0];
  if (!biggest || !outer || outer.length < 4) return null;
  const ys = outer.map((p) => p[1] ?? 0);
  const minY = Math.min(...ys);
  const maxY = Math.max(...ys);
  let best: { lat: number; lon: number; w: number } | null = null;
  // try a few scan lines near the middle in case one passes exactly through a vertex
  for (const f of [0.5, 0.45, 0.55, 0.4, 0.6, 0.3, 0.7]) {
    const y = minY + (maxY - minY) * f;
    const xs: number[] = [];
    for (const ring of biggest) {
      for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
        const [xi = 0, yi = 0] = ring[i] ?? [];
        const [xj = 0, yj = 0] = ring[j] ?? [];
        if (yi > y !== yj > y) xs.push(((xj - xi) * (y - yi)) / (yj - yi) + xi);
      }
    }
    xs.sort((a, b) => a - b);
    for (let k = 0; k + 1 < xs.length; k += 2) {
      const a = xs[k] ?? 0;
      const b = xs[k + 1] ?? 0;
      if (!best || b - a > best.w) best = { lon: (a + b) / 2, lat: y, w: b - a };
    }
    if (best) break;
  }
  return best ? { lat: best.lat, lon: best.lon } : null;
}
