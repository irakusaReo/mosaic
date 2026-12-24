import type { GeoJSONSource, MapLayerMouseEvent } from "maplibre-gl";
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";

import type { CountyCollection } from "../../api/hooks";
import { bboxOf, cssVar } from "./mapStyle";
import { useFitFocus } from "./useFitFocus";
import { useMapLibre } from "./useMapLibre";

const SRC = "county-values";
const FILL = "county-fill";
const HALO = "county-halo";
const LINE = "county-line";

export type CountyMapProps = {
  counties: CountyCollection;
  /** CSS custom property per county code; counties without one use the neutral "no value" grey. */
  tokens: Readonly<Record<number, string>>;
  selected: number | null;
  onSelect: (code: number) => void;
  tooltip: (code: number) => ReactNode;
  label: string;
  /** Fit to this [west, south, east, north] box when it changes. */
  bbox?: readonly number[] | null;
};

/**
 * Choropleth on county shapes (07 Economic Signals). Economic releases stop at county level, so no
 * sub-county line is drawn that could suggest a finer figure.
 */
export function CountyMap({ counties, tokens, selected, onSelect, tooltip, label, bbox = null }: CountyMapProps) {
  const el = useRef<HTMLDivElement>(null);
  const bounds = useMemo(() => bboxOf(counties), [counties]);
  const { map, ready, fallback, theme } = useMapLibre(el, bounds);
  const [hover, setHover] = useState<{ code: number; x: number; y: number } | null>(null);
  const onSelectRef = useRef(onSelect);
  useEffect(() => {
    onSelectRef.current = onSelect;
  });

  useEffect(() => {
    if (!map || !ready) return;
    map.addSource(SRC, { type: "geojson", data: counties, promoteId: "county_code" });
    map.addLayer({ id: FILL, type: "fill", source: SRC, paint: { "fill-color": ["coalesce", ["feature-state", "color"], cssVar("--privacy-suppressed")], "fill-opacity": 0.9 } });
    map.addLayer({ id: "county-edge", type: "line", source: SRC, paint: { "line-color": cssVar("--border-strong"), "line-width": 0.75 } });
    map.addLayer({ id: HALO, type: "line", source: SRC, filter: ["==", ["get", "county_code"], -1], paint: { "line-color": cssVar("--surface-1"), "line-width": 6 } });
    map.addLayer({ id: LINE, type: "line", source: SRC, filter: ["==", ["get", "county_code"], -1], paint: { "line-color": cssVar("--text-primary"), "line-width": 3 } });
    const code = (e: MapLayerMouseEvent) => {
      const c: unknown = e.features?.[0]?.properties["county_code"];
      return typeof c === "number" ? c : null;
    };
    map.on("mousemove", FILL, (e) => {
      const c = code(e);
      if (c === null) return;
      map.getCanvas().style.cursor = "pointer";
      setHover({ code: c, x: e.point.x, y: e.point.y });
    });
    map.on("mouseleave", FILL, () => {
      map.getCanvas().style.cursor = "";
      setHover(null);
    });
    map.on("click", FILL, (e) => {
      const c = code(e);
      if (c !== null) onSelectRef.current(c);
    });
  }, [map, ready, counties]);

  useEffect(() => {
    if (!map || !ready || !map.getSource<GeoJSONSource>(SRC)) return;
    for (const f of counties.features) {
      const id = f.properties.county_code;
      const token = tokens[id];
      if (token) map.setFeatureState({ source: SRC, id }, { color: cssVar(token) });
      else map.removeFeatureState({ source: SRC, id }, "color");
    }
  }, [map, ready, counties, tokens, theme]);

  useEffect(() => {
    if (!map || !ready || !map.getLayer(LINE)) return;
    map.setFilter(LINE, ["==", ["get", "county_code"], selected ?? -1]);
    map.setFilter(HALO, ["==", ["get", "county_code"], selected ?? -1]);
    map.getContainer().dataset["outlined"] = selected === null ? "" : `county:${String(selected)}`;
  }, [map, ready, counties, selected]);
  const view = useFitFocus(map, ready, bbox, selected === null ? "kenya" : `county:${String(selected)}`);

  return (
    <div className="map-wrap">
      <div ref={el} className="map" role="group" aria-roledescription="map" aria-label={label} data-ready={ready || undefined} data-bounds={view?.bounds} data-focus={view?.focus} />
      {hover ? (
        <div className="map-tip" style={{ left: hover.x, top: hover.y }} role="presentation">
          {tooltip(hover.code)}
        </div>
      ) : null}
      {fallback ? <p className="muted map-note">Basemap unavailable; showing boundaries only.</p> : null}
    </div>
  );
}
