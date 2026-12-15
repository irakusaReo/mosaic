import type { StyleSpecification } from "maplibre-gl";

/** Blank style used when the OpenFreeMap style cannot be loaded (07: fall back to a blank style). */
export function blankStyle(background: string): StyleSpecification {
  return {
    version: 8,
    sources: {},
    layers: [{ id: "background", type: "background", paint: { "background-color": background } }],
  };
}

/** Fetch the basemap style; resolve to the blank style on any failure or after `timeoutMs`. */
export async function loadStyle(
  url: string,
  background: string,
  timeoutMs = 5000,
  fetchImpl: typeof fetch = fetch,
): Promise<{ style: StyleSpecification | string; fallback: boolean }> {
  const ctrl = new AbortController();
  const t = setTimeout(() => {
    ctrl.abort();
  }, timeoutMs);
  try {
    const res = await fetchImpl(url, { signal: ctrl.signal });
    if (!res.ok) throw new Error(`style ${String(res.status)}`);
    return { style: (await res.json()) as StyleSpecification, fallback: false };
  } catch {
    return { style: blankStyle(background), fallback: true };
  } finally {
    clearTimeout(t);
  }
}

/** [[west, south], [east, north]] of every coordinate in a FeatureCollection. */
export function bboxOf(fc: GeoJSON.FeatureCollection): [[number, number], [number, number]] {
  let w = Infinity, s = Infinity, e = -Infinity, n = -Infinity;
  const visit = (c: unknown): void => {
    if (Array.isArray(c) && typeof c[0] === "number" && typeof c[1] === "number") {
      w = Math.min(w, c[0]); e = Math.max(e, c[0]);
      s = Math.min(s, c[1]); n = Math.max(n, c[1]);
    } else if (Array.isArray(c)) c.forEach(visit);
  };
  for (const f of fc.features) if ("coordinates" in f.geometry) visit(f.geometry.coordinates);
  return [[w, s], [e, n]];
}

/** A token's current value from tokens.css (theme-aware). Empty when stylesheets are not loaded (unit tests). */
export const cssVar = (name: string): string => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

/** Area-weighted centroid of the largest outer ring of a (Multi)Polygon. */
export function centroidOf(geometry: GeoJSON.Geometry): [number, number] | null {
  const rings: number[][][] =
    geometry.type === "Polygon"
      ? [geometry.coordinates[0] ?? []]
      : geometry.type === "MultiPolygon"
        ? geometry.coordinates.map((p) => p[0] ?? [])
        : [];
  let best: { a: number; x: number; y: number } | null = null;
  for (const ring of rings) {
    let a = 0, x = 0, y = 0;
    for (let i = 0; i < ring.length - 1; i++) {
      const [x0 = 0, y0 = 0] = ring[i] ?? [];
      const [x1 = 0, y1 = 0] = ring[i + 1] ?? [];
      const f = x0 * y1 - x1 * y0;
      a += f; x += (x0 + x1) * f; y += (y0 + y1) * f;
    }
    if (a !== 0 && (!best || Math.abs(a) > Math.abs(best.a))) best = { a, x: x / (3 * a), y: y / (3 * a) };
  }
  return best ? [best.x, best.y] : null;
}

/** Points along a gentle arc from a to b, bulging to the right of the direction of travel. */
export function arcBetween(a: [number, number], b: [number, number], steps = 24, bulge = 0.18): [number, number][] {
  const [ax, ay] = a, [bx, by] = b;
  const mx = (ax + bx) / 2, my = (ay + by) / 2;
  const dx = bx - ax, dy = by - ay;
  const cx = mx + dy * bulge, cy = my - dx * bulge;
  const out: [number, number][] = [];
  for (let i = 0; i <= steps; i++) {
    const t = i / steps, u = 1 - t;
    out.push([u * u * ax + 2 * u * t * cx + t * t * bx, u * u * ay + 2 * u * t * cy + t * t * by]);
  }
  return out;
}

/** 8×8 RGBA diagonal hatch for merged units (07: merged = hatched). */
export function hatchImage(rgb: [number, number, number], alpha = 200): { width: number; height: number; data: Uint8Array } {
  const size = 8;
  const data = new Uint8Array(size * size * 4);
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const on = (x + y) % size === 0 || (x + y) % size === 1;
      const i = (y * size + x) * 4;
      data[i] = rgb[0]; data[i + 1] = rgb[1]; data[i + 2] = rgb[2]; data[i + 3] = on ? alpha : 0;
    }
  }
  return { width: size, height: size, data };
}

export function hexToRgb(hex: string): [number, number, number] {
  const m = /^#?([0-9a-f]{6})$/i.exec(hex.trim());
  const n = m?.[1] ? parseInt(m[1], 16) : 0x64748b;
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}
