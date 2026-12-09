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

export const cssVar = (name: string, fallback: string): string =>
  getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback;
