import type { ExpressionSpecification, GeoJSONSource, MapLayerMouseEvent } from "maplibre-gl";
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";

import type { CountyCollection, UnitCollection } from "../../api/hooks";
import { bboxOf, cssVar, hatchImage, hexToRgb } from "./mapStyle";
import { useFitFocus } from "./useFitFocus";
import { useMapLibre } from "./useMapLibre";

const SRC = "units";
const FILL = "unit-fill";
const HATCH = "unit-hatch";
const LINE = "unit-line";
const COUNTY_SRC = "counties";
const FOCUS_LINE = "focus-line";
const FOCUS_HALO = "focus-halo";
type BBox = readonly [number, number, number, number] | readonly number[];
/** What the picker chose; `bbox` is the precomputed box of the unit, else the county, else Kenya. */
export type MapFocus = { county: number | null; unit: string | null; bbox: BBox | null };

export type UnitMapProps = {
  units: UnitCollection;
  /** CSS custom property (e.g. "--seq-3") per unit_id; units without one use the suppressed grey. */
  tokens: Readonly<Record<string, string>>;
  selected: string | null;
  onSelect: (unitId: string) => void;
  /** Tooltip body for a hovered unit. */
  tooltip: (unitId: string) => ReactNode;
  label: string;
  /** county outlines, drawn for the focused county */
  counties?: CountyCollection;
  /** picker focus: fit to its box, outline it and dim everything else */
  focus?: MapFocus;
};

/**
 * Choropleth of the release units (07 /map). Colours are set per unit with feature-state so a
 * week or layer change repaints without reloading geometry; merged units are hatched; hovering
 * shows a tooltip and clicking selects (the selection also comes from the unit picker).
 */
export function UnitMap({ units, tokens, selected, onSelect, tooltip, label, counties, focus }: UnitMapProps) {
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
    const line = cssVar("--border-strong");
    const strong = cssVar("--text-primary");
    map.addImage("hatch", hatchImage(hexToRgb(cssVar("--privacy-merged-line"))));
    map.addSource(SRC, { type: "geojson", data: units, promoteId: "unit_id" });
    map.addLayer({
      id: FILL,
      type: "fill",
      source: SRC,
      paint: {
        "fill-color": ["coalesce", ["feature-state", "color"], cssVar("--privacy-suppressed")],
        "fill-opacity": 0.9,
      },
    });
    map.addLayer({ id: HATCH, type: "fill", source: SRC, filter: ["==", ["get", "merged"], true], paint: { "fill-pattern": "hatch" } });
    map.addLayer({
      id: LINE,
      type: "line",
      source: SRC,
      paint: {
        "line-color": ["case", ["any", ["boolean", ["feature-state", "hover"], false], ["boolean", ["feature-state", "selected"], false], ["boolean", ["feature-state", "focus"], false]], strong, line],
        "line-width": ["case", ["boolean", ["feature-state", "focus"], false], 3.5, ["boolean", ["feature-state", "selected"], false], 2.5, ["boolean", ["feature-state", "hover"], false], 2, 0.5],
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

  // county outlines for the focus (the county list can arrive after the units)
  useEffect(() => {
    if (!map || !ready || !counties || map.getSource(COUNTY_SRC)) return;
    map.addSource(COUNTY_SRC, { type: "geojson", data: counties, promoteId: "county_code" });
    // a light halo under a strong line, so the outline reads on any fill colour, in both themes
    map.addLayer({ id: FOCUS_HALO, type: "line", source: COUNTY_SRC, filter: ["==", ["get", "county_code"], -1], paint: { "line-color": cssVar("--surface-1"), "line-width": 6 } });
    map.addLayer({ id: FOCUS_LINE, type: "line", source: COUNTY_SRC, filter: ["==", ["get", "county_code"], -1], paint: { "line-color": cssVar("--text-primary"), "line-width": 3 } });
  }, [map, ready, counties]);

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
      if (!resolved.has(token)) resolved.set(token, cssVar(token));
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

  // focus → dim the rest, outline the place, fit the map to its precomputed box
  const fCounty = focus?.county ?? null;
  const fUnit = focus?.unit ?? null;
  const fBox = focus?.bbox ?? null;
  useEffect(() => {
    if (!map || !ready || !map.getLayer(FILL)) return;
    const inFocus: ExpressionSpecification | null = fUnit ? ["==", ["get", "unit_id"], fUnit] : fCounty !== null ? ["==", ["get", "county_code"], fCounty] : null;
    map.setPaintProperty(FILL, "fill-opacity", inFocus ? ["case", inFocus, 0.9, 0.25] : 0.9);
    map.setPaintProperty(HATCH, "fill-opacity", inFocus ? ["case", inFocus, 1, 0.25] : 1);
    if (map.getLayer(FOCUS_LINE)) {
      const outline: ExpressionSpecification = ["==", ["get", "county_code"], fUnit === null && fCounty !== null ? fCounty : -1];
      map.setFilter(FOCUS_LINE, outline);
      map.setFilter(FOCUS_HALO, outline);
    }
    // the focused unit: thick outline (the line layer reads the "focus" state)
    if (fUnit) map.setFeatureState({ source: SRC, id: fUnit }, { focus: true });
    // what is outlined now, for tests and debugging (a DOM attribute, not React state)
    map.getContainer().dataset["outlined"] = fUnit ? `unit:${fUnit}` : fCounty !== null && map.getLayer(FOCUS_LINE) ? `county:${String(fCounty)}` : "";
    return () => {
      if (fUnit && map.getSource(SRC)) map.setFeatureState({ source: SRC, id: fUnit }, { focus: false });
    };
  }, [map, ready, counties, fCounty, fUnit]);
  const view = useFitFocus(map, ready, fBox, fUnit ? `unit:${fUnit}` : fCounty !== null ? `county:${String(fCounty)}` : "kenya");

  return (
    <div className="map-wrap">
      <div
        ref={el}
        className="map"
        role="group"
        aria-roledescription="map"
        aria-label={label}
        data-bounds={view?.bounds}
        data-focus={view?.focus}
      />
      {hover ? (
        <div className="map-tip" style={{ left: hover.x, top: hover.y }} role="presentation">
          {tooltip(hover.id)}
        </div>
      ) : null}
      {fallback ? <p className="muted map-note">Basemap unavailable; showing boundaries only.</p> : null}
    </div>
  );
}
