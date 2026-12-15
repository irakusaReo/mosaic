import type { GeoJSONSource, MapLayerMouseEvent } from "maplibre-gl";
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";

import type { CountyCollection } from "../../api/hooks";
import { arcBetween, bboxOf, centroidOf, cssVar } from "./mapStyle";
import { useFitFocus } from "./useFitFocus";
import { useMapLibre } from "./useMapLibre";

export type FlowArc = { id: string; origin: number; dest: number; token: string; width: number };

const COUNTY_SRC = "counties";
const ARC_SRC = "arcs";
const ARC = "arc-line";
const FOCUS_LINE = "county-focus";

/**
 * Top flows as arcs between county centroids (07 /flows, MapLibre line layers). Each arc bulges
 * to the right of its direction, so A→B and B→A stay apart; colour and width follow the class.
 */
export function FlowMap({
  counties,
  arcs,
  tooltip,
  label,
  focus,
}: {
  counties: CountyCollection;
  arcs: readonly FlowArc[];
  tooltip: (id: string) => ReactNode;
  label: string;
  /** the place picker's county: outlined, with the map fitted to `bbox` (null county: all Kenya) */
  focus?: { county: number | null; bbox: readonly number[] | null };
}) {
  const el = useRef<HTMLDivElement>(null);
  const bounds = useMemo(() => bboxOf(counties), [counties]);
  const { map, ready, fallback, theme } = useMapLibre(el, bounds);
  const [hover, setHover] = useState<{ id: string; x: number; y: number } | null>(null);

  const centroids = useMemo(() => {
    const m = new Map<number, [number, number]>();
    for (const f of counties.features) {
      const c = centroidOf(f.geometry);
      if (c) m.set(f.properties.county_code, c);
    }
    return m;
  }, [counties]);

  useEffect(() => {
    if (!map || !ready) return;
    map.addSource(COUNTY_SRC, { type: "geojson", data: counties });
    map.addLayer({ id: "county-line", type: "line", source: COUNTY_SRC, paint: { "line-color": cssVar("--border-strong"), "line-width": 0.6 } });
    map.addLayer({ id: FOCUS_LINE, type: "line", source: COUNTY_SRC, filter: ["==", ["get", "county_code"], -1], paint: { "line-color": cssVar("--text-primary"), "line-width": 2.5 } });
    map.addSource(ARC_SRC, { type: "geojson", data: { type: "FeatureCollection", features: [] }, promoteId: "id" });
    map.addLayer({
      id: ARC,
      type: "line",
      source: ARC_SRC,
      layout: { "line-cap": "round", "line-join": "round" },
      paint: {
        "line-color": ["get", "color"],
        "line-width": ["case", ["boolean", ["feature-state", "hover"], false], ["+", ["get", "width"], 2], ["get", "width"]],
        "line-opacity": ["case", ["boolean", ["feature-state", "hover"], false], 1, 0.85],
      },
    });
    let hoverId: string | undefined;
    map.on("mousemove", ARC, (e: MapLayerMouseEvent) => {
      const id = e.features?.[0]?.id;
      if (typeof id !== "string") return;
      if (hoverId && hoverId !== id) map.setFeatureState({ source: ARC_SRC, id: hoverId }, { hover: false });
      hoverId = id;
      map.setFeatureState({ source: ARC_SRC, id }, { hover: true });
      map.getCanvas().style.cursor = "pointer";
      setHover({ id, x: e.point.x, y: e.point.y });
    });
    map.on("mouseleave", ARC, () => {
      if (hoverId) map.setFeatureState({ source: ARC_SRC, id: hoverId }, { hover: false });
      hoverId = undefined;
      map.getCanvas().style.cursor = "";
      setHover(null);
    });
  }, [map, ready, counties]);

  useEffect(() => {
    const src = map?.getSource<GeoJSONSource>(ARC_SRC);
    if (!map || !ready || !src) return;
    const colours = new Map<string, string>();
    const features: GeoJSON.Feature<GeoJSON.LineString>[] = [];
    // thinnest first so the heaviest flows draw on top
    for (const a of [...arcs].sort((x, y) => x.width - y.width)) {
      const o = centroids.get(a.origin);
      const d = centroids.get(a.dest);
      if (!o || !d) continue;
      if (!colours.has(a.token)) colours.set(a.token, cssVar(a.token));
      features.push({ type: "Feature", properties: { id: a.id, color: colours.get(a.token), width: a.width }, geometry: { type: "LineString", coordinates: arcBetween(o, d) } });
    }
    void src.setData({ type: "FeatureCollection", features });
  }, [map, ready, arcs, centroids, theme]);

  const fCounty = focus?.county ?? null;
  useEffect(() => {
    if (!map || !ready || !map.getLayer(FOCUS_LINE)) return;
    map.setFilter(FOCUS_LINE, ["==", ["get", "county_code"], fCounty ?? -1]);
    map.getContainer().dataset["outlined"] = fCounty !== null ? `county:${String(fCounty)}` : "";
  }, [map, ready, fCounty]);
  const view = useFitFocus(map, ready, focus?.bbox ?? null, fCounty !== null ? `county:${String(fCounty)}` : "kenya");

  return (
    <div className="map-wrap">
      <div ref={el} className="map" role="group" aria-roledescription="map" aria-label={label} data-bounds={view?.bounds} data-focus={view?.focus} />
      {hover ? (
        <div className="map-tip" style={{ left: hover.x, top: hover.y }} role="presentation">
          {tooltip(hover.id)}
        </div>
      ) : null}
      {fallback ? <p className="muted map-note">Basemap unavailable; showing boundaries only.</p> : null}
    </div>
  );
}
