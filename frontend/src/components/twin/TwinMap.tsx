import { Marker, type GeoJSONSource, type MapLayerMouseEvent } from "maplibre-gl";
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";

import type { UnitCollection } from "../../api/hooks";
import { bboxOf, cssVar } from "../map/mapStyle";
import { useMapLibre } from "../map/useMapLibre";

const SRC = "twin-units";
const FILL = "twin-fill";
const LINE = "twin-line";
const RINGS = "twin-rings";
const RING_FILL = "twin-ring-fill";
const RING_LINE = "twin-ring-line";

export type Pin = { lat: number; lon: number };
/** What a click on the map does: drop pins, toggle units, pick a unit pair, or nothing. */
export type MapMode = "pins" | "units" | "unit" | "pair" | "none";

export type TwinMapProps = {
  units: UnitCollection;
  mode: MapMode;
  pins: readonly Pin[];
  onPinsChange: (pins: Pin[]) => void;
  maxPins: number;
  radiusKm: number;
  /** Highlighted pin (the best site), 1-based. */
  bestSite: number | null;
  /** unit_id → CSS token for its fill; others use the neutral fill. */
  marks: Readonly<Record<string, string>>;
  onUnitClick: (unitId: string) => void;
  tooltip: (unitId: string) => ReactNode;
  label: string;
};

/** Polygon approximating a circle of `km` around a point (for the facility radius). */
export function circle(center: Pin, km: number, steps = 48): [number, number][] {
  const out: [number, number][] = [];
  const dLat = km / 110.574;
  const dLon = km / (111.32 * Math.cos((center.lat * Math.PI) / 180));
  for (let i = 0; i <= steps; i++) {
    const t = (i / steps) * 2 * Math.PI;
    out.push([center.lon + dLon * Math.cos(t), center.lat + dLat * Math.sin(t)]);
  }
  return out;
}

const round3 = (x: number) => Math.round(x * 1000) / 1000;

function pinElement(n: number, best: boolean): HTMLElement {
  const el = document.createElement("div");
  el.className = best ? "twin-pin twin-pin--best" : "twin-pin";
  el.textContent = String(n);
  el.setAttribute("aria-label", best ? `Site ${String(n)}, best site` : `Site ${String(n)}`);
  el.dataset.pin = String(n);
  return el;
}

/**
 * County map for Twin Studio (07 /twin): release units of one county, click to drop up to
 * `maxPins` draggable pins (clinic placement), toggle units (displacement), or pick one unit or
 * a pair (surge, road change). Pins are kept at 3 dp, as the API echoes them.
 */
export function TwinMap(props: TwinMapProps) {
  const { units, mode, pins, radiusKm, bestSite, marks, tooltip, label } = props;
  const el = useRef<HTMLDivElement>(null);
  const bounds = useMemo(() => bboxOf(units), [units]);
  const { map, ready, fallback, theme } = useMapLibre(el, bounds);
  const [hover, setHover] = useState<{ id: string; x: number; y: number } | null>(null);
  // the map that has drawn its unit layers; clicks before that find no features
  const [drawn, setDrawn] = useState<typeof map>(null);
  const latest = useRef(props);
  useEffect(() => {
    latest.current = props;
  });

  useEffect(() => {
    if (!map || !ready) return;
    // the container can settle after the map is created: refit to the county once it is ready
    map.resize();
    map.fitBounds(bounds, { padding: 24, animate: false });
    map.addSource(SRC, { type: "geojson", data: units, promoteId: "unit_id" });
    map.addLayer({
      id: FILL,
      type: "fill",
      source: SRC,
      paint: { "fill-color": ["coalesce", ["feature-state", "color"], cssVar("--privacy-merged-fill")], "fill-opacity": 0.75 },
    });
    map.addLayer({
      id: LINE,
      type: "line",
      source: SRC,
      paint: {
        "line-color": cssVar("--text-secondary"),
        "line-width": ["case", ["boolean", ["feature-state", "hover"], false], 2.5, 1],
      },
    });
    map.addSource(RINGS, { type: "geojson", data: { type: "FeatureCollection", features: [] } });
    map.addLayer({ id: RING_FILL, type: "fill", source: RINGS, paint: { "fill-color": cssVar("--seq-3"), "fill-opacity": 0.12 } });
    map.addLayer({ id: RING_LINE, type: "line", source: RINGS, paint: { "line-color": cssVar("--seq-4"), "line-width": 1.5, "line-dasharray": [2, 1] } });

    let hoverId: string | undefined;
    const move = (e: MapLayerMouseEvent) => {
      const id = e.features?.[0]?.id;
      if (typeof id !== "string") return;
      if (hoverId && hoverId !== id) map.setFeatureState({ source: SRC, id: hoverId }, { hover: false });
      hoverId = id;
      map.setFeatureState({ source: SRC, id }, { hover: true });
      map.getCanvas().style.cursor = latest.current.mode === "none" ? "" : "pointer";
      setHover({ id, x: e.point.x, y: e.point.y });
    };
    const leave = () => {
      if (hoverId) map.setFeatureState({ source: SRC, id: hoverId }, { hover: false });
      hoverId = undefined;
      map.getCanvas().style.cursor = "";
      setHover(null);
    };
    const click = (e: MapLayerMouseEvent) => {
      const p = latest.current;
      const id = e.features?.[0]?.id;
      if (typeof id !== "string") return;
      if (p.mode === "pins") {
        if (p.pins.length >= p.maxPins) return;
        p.onPinsChange([...p.pins, { lat: round3(e.lngLat.lat), lon: round3(e.lngLat.lng) }]);
      } else if (p.mode !== "none") {
        p.onUnitClick(id);
      }
    };
    map.on("mousemove", FILL, move);
    map.on("mouseleave", FILL, leave);
    map.on("click", FILL, click);
    map.once("idle", () => { setDrawn(map); });
  }, [map, ready, units, bounds]);

  // unit fills
  useEffect(() => {
    if (!map || !ready || !map.getSource<GeoJSONSource>(SRC)) return;
    for (const f of units.features) {
      const token = marks[f.properties.unit_id];
      if (token) map.setFeatureState({ source: SRC, id: f.properties.unit_id }, { color: cssVar(token) });
      else map.removeFeatureState({ source: SRC, id: f.properties.unit_id }, "color");
    }
  }, [map, ready, units, marks, theme]);

  // pins (draggable markers) and their radius rings
  useEffect(() => {
    if (!map || !ready) return;
    const markers = pins.map((pin, i) => {
      const m = new Marker({ element: pinElement(i + 1, bestSite === i + 1), draggable: mode === "pins" })
        .setLngLat([pin.lon, pin.lat])
        .addTo(map);
      m.on("dragend", () => {
        const ll = m.getLngLat();
        const next = [...latest.current.pins];
        next[i] = { lat: round3(ll.lat), lon: round3(ll.lng) };
        latest.current.onPinsChange(next);
      });
      return m;
    });
    const rings = map.getSource<GeoJSONSource>(RINGS);
    void rings?.setData({
      type: "FeatureCollection",
      features: mode === "pins" ? pins.map((p) => ({ type: "Feature", properties: {}, geometry: { type: "Polygon", coordinates: [circle(p, radiusKm)] } })) : [],
    });
    return () => {
      for (const m of markers) m.remove();
    };
  }, [map, ready, pins, radiusKm, bestSite, mode, theme]);

  return (
    <div className="map-wrap">
      <div ref={el} className="map twin-map" role="group" aria-roledescription="map" aria-label={label} data-ready={(ready && drawn === map) || undefined} />
      {hover ? (
        <div className="map-tip" style={{ left: hover.x, top: hover.y }} role="presentation">
          {tooltip(hover.id)}
        </div>
      ) : null}
      {fallback ? <p className="muted map-note">Basemap unavailable; showing boundaries only.</p> : null}
    </div>
  );
}
