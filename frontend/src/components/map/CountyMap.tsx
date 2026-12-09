import "maplibre-gl/dist/maplibre-gl.css";

import { Map as MapLibreMap, setWorkerUrl, type MapLayerMouseEvent } from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import { useEffect, useRef, useState } from "react";

import type { CountyCollection } from "../../api/hooks";
import { MAP_STYLE_URL } from "../../config";
import { useDocumentTheme } from "../../lib/theme";
import { bboxOf, cssVar, loadStyle } from "./mapStyle";

// Vite worker setup (openfreemap.org/quick_start).
setWorkerUrl(workerUrl);

const SOURCE = "counties";
const FILL = "county-fill";
const LINE = "county-line";

function paintFor() {
  return {
    fill: cssVar("--seq-2", "#519ced"),
    line: cssVar("--border-strong", "#cbd5e1"),
    hoverLine: cssVar("--text-primary", "#0f172a"),
    background: cssVar("--surface-2", "#f1f5f9"),
  };
}

/**
 * County outline map: OpenFreeMap positron (dark style in dark mode; blank fallback), a GeoJSON source with
 * fill and line layers, feature-state hover and the required attribution (07 /map).
 * Data layers (presence, change, network) arrive with the map screen in P11.
 */
export function CountyMap({ counties, label }: { counties: CountyCollection; label: string }) {
  const el = useRef<HTMLDivElement>(null);
  const [hovered, setHovered] = useState<string | null>(null);
  const [fallback, setFallback] = useState(false);
  const theme = useDocumentTheme();

  useEffect(() => {
    if (!el.current) return;
    let map: MapLibreMap | undefined;
    let cancelled = false;
    let hoverId: number | string | undefined;
    const paint = paintFor();

    void loadStyle(MAP_STYLE_URL[theme], paint.background).then(({ style, fallback: fb }) => {
      if (cancelled || !el.current) return;
      setFallback(fb);
      map = new MapLibreMap({
        container: el.current,
        style,
        bounds: bboxOf(counties),
        fitBoundsOptions: { padding: 24 },
        attributionControl: { compact: false, customAttribution: "Boundaries: geoBoundaries (CC BY 4.0)" },
        dragRotate: false,
        pitchWithRotate: false,
      });
      const m = map;
      m.on("load", () => {
        m.addSource(SOURCE, { type: "geojson", data: counties, promoteId: "county_code" });
        m.addLayer({
          id: FILL,
          type: "fill",
          source: SOURCE,
          paint: {
            "fill-color": paint.fill,
            "fill-opacity": ["case", ["boolean", ["feature-state", "hover"], false], 0.55, 0.2],
          },
        });
        m.addLayer({
          id: LINE,
          type: "line",
          source: SOURCE,
          paint: {
            "line-color": ["case", ["boolean", ["feature-state", "hover"], false], paint.hoverLine, paint.line],
            "line-width": ["case", ["boolean", ["feature-state", "hover"], false], 2, 0.75],
          },
        });
      });
      m.on("mousemove", FILL, (e: MapLayerMouseEvent) => {
        const f = e.features?.[0];
        if (!f || f.id === undefined) return;
        if (hoverId !== undefined) m.setFeatureState({ source: SOURCE, id: hoverId }, { hover: false });
        hoverId = f.id;
        m.setFeatureState({ source: SOURCE, id: hoverId }, { hover: true });
        m.getCanvas().style.cursor = "pointer";
        setHovered(String(f.properties["county_name"] ?? ""));
      });
      m.on("mouseleave", FILL, () => {
        if (hoverId !== undefined) m.setFeatureState({ source: SOURCE, id: hoverId }, { hover: false });
        hoverId = undefined;
        m.getCanvas().style.cursor = "";
        setHovered(null);
      });
    });

    return () => {
      cancelled = true;
      map?.remove();
    };
  }, [counties, theme]); // rebuilt on theme change so basemap and colours follow it

  return (
    <figure className="map-figure">
      <div ref={el} className="map" role="img" aria-label={label} />
      <figcaption className="map-caption">
        <span aria-live="polite">{hovered ? `County: ${hovered}` : "Hover a county to highlight it."}</span>
        {fallback ? <span className="muted"> Basemap unavailable; showing boundaries only.</span> : null}
      </figcaption>
    </figure>
  );
}
