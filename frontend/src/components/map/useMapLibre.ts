import "maplibre-gl/dist/maplibre-gl.css";

import { Map as MapLibreMap, setWorkerUrl, type LngLatBoundsLike } from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import { useCallback, useEffect, useState, type RefObject } from "react";

import { MAP_STYLE_URL } from "../../config";
import { useResizeOnLayoutChange } from "../../lib/sidebar";
import { useDocumentTheme, type Theme } from "../../lib/theme";
import { cssVar, loadStyle } from "./mapStyle";

// Vite worker setup (openfreemap.org/quick_start).
setWorkerUrl(workerUrl);

export const ATTRIBUTION = "Boundaries: geoBoundaries (CC BY 4.0)";

/**
 * Creates a MapLibre map in `container` with the themed OpenFreeMap style (blank fallback) and
 * the required attribution. The map is rebuilt when the theme changes, so callers add their
 * sources and layers whenever `map` changes and `ready` is true.
 */
export function useMapLibre(container: RefObject<HTMLDivElement | null>, bounds: LngLatBoundsLike | null) {
  const theme = useDocumentTheme();
  const [state, setState] = useState<{ map: MapLibreMap | null; ready: boolean; fallback: boolean; theme: Theme }>({
    map: null,
    ready: false,
    fallback: false,
    theme,
  });

  useEffect(() => {
    if (!container.current || !bounds) return;
    let cancelled = false;
    let map: MapLibreMap | undefined;
    void loadStyle(MAP_STYLE_URL[theme], cssVar("--surface-2")).then(({ style, fallback }) => {
      if (cancelled || !container.current) return;
      map = new MapLibreMap({
        container: container.current,
        style,
        bounds,
        fitBoundsOptions: { padding: 24 },
        attributionControl: { compact: false, customAttribution: ATTRIBUTION },
        dragRotate: false,
        pitchWithRotate: false,
        touchPitch: false,
      });
      const m = map;
      setState({ map: m, ready: false, fallback, theme });
      m.on("load", () => {
        if (!cancelled) setState({ map: m, ready: true, fallback, theme });
      });
    });
    return () => {
      cancelled = true;
      map?.remove();
      setState((s) => ({ ...s, map: null, ready: false }));
    };
    // bounds are computed once per dataset; re-creating on identity change is intended
  }, [container, bounds, theme]);

  // The sidebar changes the map's width without a window resize; redraw once its transition ends (no blank strip).
  const { map } = state;
  const resize = useCallback(() => { map?.resize(); }, [map]);
  useResizeOnLayoutChange(map ? resize : null);

  return state;
}
