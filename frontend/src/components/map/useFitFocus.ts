import type { Map as MapLibreMap } from "maplibre-gl";
import { useEffect, useRef, useState } from "react";

import { overlayPadding } from "../../lib/places";

const FIT_PADDING = 24;
const FIT_MS = 800;
const FIT_MAX_ZOOM = 12;

const reducedMotion = () => typeof window.matchMedia === "function" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/** Padding that keeps the fitted shape clear of anything drawn over the map (the tablet sidebar overlay). */
function fitPadding(container: HTMLElement) {
  const overlays = [...document.querySelectorAll<HTMLElement>(".sidebar, [data-map-overlay]")].map((e) => e.getBoundingClientRect());
  return overlayPadding(container.getBoundingClientRect(), overlays, FIT_PADDING);
}

/**
 * Fits the map to a precomputed [west, south, east, north] box whenever `tag` changes. The first fit
 * after the map is (re)built jumps; later fits animate for 0.8 s unless the user prefers reduced
 * motion. Returns the settled view (bounds and tag) for the container's data attributes, which
 * the end-to-end tests read.
 */
export function useFitFocus(map: MapLibreMap | null, ready: boolean, box: readonly number[] | null, tag: string) {
  const [view, setView] = useState<{ bounds: string; focus: string } | null>(null);
  const fitted = useRef<MapLibreMap | null>(null);
  const key = box && box.length === 4 ? box.join(",") : "";
  useEffect(() => {
    if (!map || !ready || !key) return;
    const [w = 0, s = 0, e = 0, n = 0] = key.split(",").map(Number);
    const record = () => {
      const b = map.getBounds();
      setView({ bounds: [b.getWest(), b.getSouth(), b.getEast(), b.getNorth()].map((x) => x.toFixed(4)).join(","), focus: tag });
    };
    const duration = fitted.current !== map || reducedMotion() ? 0 : FIT_MS;
    fitted.current = map;
    map.once("moveend", record);
    map.fitBounds(
      [
        [w, s],
        [e, n],
      ],
      { padding: fitPadding(map.getContainer()), duration, maxZoom: FIT_MAX_ZOOM },
    );
    return () => {
      map.off("moveend", record);
    };
  }, [map, ready, key, tag]);
  return view;
}

/** The union of [west, south, east, north] boxes, or null for none. */
export function unionBox(boxes: readonly (readonly number[] | null | undefined)[]): number[] | null {
  const ok = boxes.filter((b): b is readonly number[] => !!b && b.length === 4);
  if (ok.length === 0) return null;
  return [Math.min(...ok.map((b) => b[0] ?? 0)), Math.min(...ok.map((b) => b[1] ?? 0)), Math.max(...ok.map((b) => b[2] ?? 0)), Math.max(...ok.map((b) => b[3] ?? 0))];
}
