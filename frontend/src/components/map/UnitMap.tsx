import type { GeoJSONSource, MapLayerMouseEvent } from "maplibre-gl";
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";

import type { UnitCollection } from "../../api/hooks";
import { bboxOf, cssVar, hatchImage, hexToRgb } from "./mapStyle";
import { useMapLibre } from "./useMapLibre";

const SRC = "units";
const FILL = "unit-fill";
const HATCH = "unit-hatch";
const LINE = "unit-line";

export type UnitMapProps = {
  units: UnitCollection;
  /** CSS custom property (e.g. "--seq-3") per unit_id; units without one use the suppressed grey. */
  tokens: Readonly<Record<string, string>>;
  selected: string | null;
  onSelect: (unitId: string) => void;
  /** Tooltip body for a hovered unit. */
  tooltip: (unitId: string) => ReactNode;
  label: string;
};

/**
 * Choropleth of the release units (07 /map). Colours are set per unit with feature-state so a
 * week or layer change repaints without reloading geometry; merged units are hatched; hovering
 * shows a tooltip and clicking selects (the selection also comes from the unit picker).
 */
export function UnitMap({ units, tokens, selected, onSelect, tooltip, label }: UnitMapProps) {
  const el = useRef<HTMLDivElement>(null);
  const bounds = useMemo(() => bboxOf(units), [units]);
  const { map, ready, fallback, theme } = useMapLibre(el, bounds);
  const [hover, setHover] = useState<{ id: string; x: number; y: number } | null>(null);
  const onSelectRef = useRef(onSelect);
  useEffect(() => {
    onSelectRef.current = onSelect;
  });

  // sources, layers and events, once per map instance
  useEffect(() => {
    if (!map || !ready) return;
    const line = cssVar("--border-strong", "#cbd5e1");
    const strong = cssVar("--text-primary", "#0f172a");
    map.addImage("hatch", hatchImage(hexToRgb(cssVar("--privacy-merged-line", "#64748b"))));
    map.addSource(SRC, { type: "geojson", data: units, promoteId: "unit_id" });
    map.addLayer({
      id: FILL,
      type: "fill",
      source: SRC,
      paint: {
        "fill-color": ["coalesce", ["feature-state", "color"], cssVar("--privacy-suppressed", "#cbd5e1")],
        "fill-opacity": 0.9,
      },
    });
    map.addLayer({ id: HATCH, type: "fill", source: SRC, filter: ["==", ["get", "merged"], true], paint: { "fill-pattern": "hatch" } });
    map.addLayer({
      id: LINE,
      type: "line",
      source: SRC,
      paint: {
        "line-color": ["case", ["any", ["boolean", ["feature-state", "hover"], false], ["boolean", ["feature-state", "selected"], false]], strong, line],
        "line-width": ["case", ["boolean", ["feature-state", "selected"], false], 2.5, ["boolean", ["feature-state", "hover"], false], 2, 0.5],
      },
    });
    let hoverId: string | undefined;
    const move = (e: MapLayerMouseEvent) => {
      const id = e.features?.[0]?.id;
      if (typeof id !== "string") return;
      if (hoverId && hoverId !== id) map.setFeatureState({ source: SRC, id: hoverId }, { hover: false });
      hoverId = id;
      map.setFeatureState({ source: SRC, id }, { hover: true });
      map.getCanvas().style.cursor = "pointer";
      setHover({ id, x: e.point.x, y: e.point.y });
    };
    const leave = () => {
      if (hoverId) map.setFeatureState({ source: SRC, id: hoverId }, { hover: false });
      hoverId = undefined;
      map.getCanvas().style.cursor = "";
      setHover(null);
    };
    const click = (e: MapLayerMouseEvent) => {
      const id = e.features?.[0]?.id;
      if (typeof id === "string") onSelectRef.current(id);
    };
    map.on("mousemove", FILL, move);
    map.on("mouseleave", FILL, leave);
    map.on("click", FILL, click);
  }, [map, ready, units]);

  // colours (and theme) → feature-state
  useEffect(() => {
    if (!map || !ready || !map.getSource<GeoJSONSource>(SRC)) return;
    const resolved = new Map<string, string>();
    for (const f of units.features) {
      const token = tokens[f.properties.unit_id];
      if (!token) {
        map.removeFeatureState({ source: SRC, id: f.properties.unit_id }, "color");
        continue;
      }
      if (!resolved.has(token)) resolved.set(token, cssVar(token, "#94a3b8"));
      map.setFeatureState({ source: SRC, id: f.properties.unit_id }, { color: resolved.get(token) });
    }
  }, [map, ready, units, tokens, theme]);

  // selection → feature-state
  useEffect(() => {
    if (!map || !ready || !selected || !map.getSource(SRC)) return;
    map.setFeatureState({ source: SRC, id: selected }, { selected: true });
    return () => {
      if (map.getSource(SRC)) map.setFeatureState({ source: SRC, id: selected }, { selected: false });
    };
  }, [map, ready, selected]);

  return (
    <div className="map-wrap">
      <div ref={el} className="map" role="group" aria-roledescription="map" aria-label={label} />
      {hover ? (
        <div className="map-tip" style={{ left: hover.x, top: hover.y }} role="presentation">
          {tooltip(hover.id)}
        </div>
      ) : null}
      {fallback ? <p className="muted map-note">Basemap unavailable; showing boundaries only.</p> : null}
    </div>
  );
}
