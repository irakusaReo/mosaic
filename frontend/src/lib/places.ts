/**
 * Place picker logic (county → sub-county), pure so it is unit-tested: option lists, type-to-filter,
 * URL state (?county=&unit=) and the map padding that keeps a fitted shape clear of overlays.
 */

export const ALL_KENYA = "All Kenya";
export const WHOLE_COUNTY = "Whole county";
export const MERGED_LABEL = "Other areas (combined to protect privacy)";

export type PlaceOption = {
  /** "" is the reset option (All Kenya, Whole county) */
  value: string;
  label: string;
  /** secondary text shown under the label, also searched */
  detail?: string;
};

type County = { code: number; name: string };
type Unit = { unit_id: string; unit_name: string; county_code: number; merged: boolean };

const byName = (a: string, b: string) => a.localeCompare(b, "en-GB");

export function countyOptions(counties: readonly County[], { all = true }: { all?: boolean } = {}): PlaceOption[] {
  const sorted = [...counties].sort((a, b) => byName(a.name, b.name)).map((c) => ({ value: String(c.code), label: c.name }));
  return all ? [{ value: "", label: ALL_KENYA }, ...sorted] : sorted;
}

/** The chosen county's release units, Whole county first; merged units last, labelled plainly. */
export function unitOptions(units: readonly Unit[], county: number | null): PlaceOption[] {
  if (county === null) return [];
  const mine = units.filter((u) => u.county_code === county);
  const named = mine.filter((u) => !u.merged).sort((a, b) => byName(a.unit_name, b.unit_name));
  const merged = mine.filter((u) => u.merged).sort((a, b) => byName(a.unit_name, b.unit_name));
  return [
    { value: "", label: WHOLE_COUNTY },
    ...named.map((u) => ({ value: u.unit_id, label: u.unit_name })),
    ...merged.map((u) => ({ value: u.unit_id, label: MERGED_LABEL, detail: `Includes ${u.unit_name}` })),
  ];
}

const fold = (s: string) =>
  s
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/[^\p{L}\p{N} ]/gu, "")
    .toLowerCase()
    .replace(/\s+/g, " ")
    .trim();

/** Type-to-filter: substring match on label and detail; names whose words start with the query come first. */
export function filterOptions(options: readonly PlaceOption[], query: string): PlaceOption[] {
  const q = fold(query);
  if (!q) return [...options];
  const starts: PlaceOption[] = [];
  const contains: PlaceOption[] = [];
  for (const o of options) {
    if (o.value === "") continue;
    const text = fold(`${o.label} ${o.detail ?? ""}`);
    if (text.startsWith(q) || text.includes(` ${q}`)) starts.push(o);
    else if (text.includes(q)) contains.push(o);
  }
  return [...starts, ...contains];
}

export type Place = { county: number | null; unit: string | null };
export type PlaceIndex = { counties: ReadonlySet<number>; unitCounty: ReadonlyMap<string, number> };

/** ?county=&unit= → a consistent place. Unknown values are dropped once the geo lists have loaded. */
export function parsePlace(params: URLSearchParams, index: PlaceIndex | null): Place {
  const rawCounty = Number(params.get("county"));
  const county = Number.isInteger(rawCounty) && rawCounty > 0 ? rawCounty : null;
  const unit = params.get("unit") || null;
  if (!index) return { county, unit };
  const unitCounty = unit ? index.unitCounty.get(unit) : undefined;
  if (county !== null && index.counties.has(county)) return { county, unit: unitCounty === county ? unit : null };
  if (unitCounty !== undefined) return { county: unitCounty, unit };
  return { county: null, unit: null };
}

/** The URL change for a new place: a county alone clears the unit; All Kenya clears both. */
export function placePatch(place: { county: number | null; unit?: string | null }): Record<"county" | "unit", string | null> {
  return { county: place.county === null ? null : String(place.county), unit: place.county === null ? null : (place.unit ?? null) };
}

export type Rect = { left: number; top: number; right: number; bottom: number; width: number; height: number };
export type Padding = { top: number; right: number; bottom: number; left: number };

/**
 * fitBounds padding: `base` on every side, plus whatever part of the map an overlay (the tablet
 * sidebar, a floating panel) covers along the edge it sits on. At least a third of the map's width
 * and height is always left to fit the shape into.
 */
export function overlayPadding(map: Rect, overlays: readonly Rect[], base: number): Padding {
  const pad: Padding = { top: base, right: base, bottom: base, left: base };
  for (const o of overlays) {
    const w = Math.min(o.right, map.right) - Math.max(o.left, map.left);
    const h = Math.min(o.bottom, map.bottom) - Math.max(o.top, map.top);
    if (w <= 0 || h <= 0) continue;
    const cx = (Math.max(o.left, map.left) + Math.min(o.right, map.right)) / 2 - map.left;
    // a tall overlay covers a vertical strip (left or right); a wide one a horizontal strip
    if (h >= w) {
      if (cx < map.width / 2) pad.left = Math.max(pad.left, Math.min(o.right, map.right) - map.left + base);
      else pad.right = Math.max(pad.right, map.right - Math.max(o.left, map.left) + base);
    } else {
      const cy = (Math.max(o.top, map.top) + Math.min(o.bottom, map.bottom)) / 2 - map.top;
      if (cy < map.height / 2) pad.top = Math.max(pad.top, Math.min(o.bottom, map.bottom) - map.top + base);
      else pad.bottom = Math.max(pad.bottom, map.bottom - Math.max(o.top, map.top) + base);
    }
  }
  const room = (size: number, a: number, b: number): [number, number] => {
    const max = size - size / 3;
    if (a + b <= max) return [a, b];
    const k = max / (a + b);
    return [Math.floor(a * k), Math.floor(b * k)];
  };
  [pad.left, pad.right] = room(map.width, pad.left, pad.right);
  [pad.top, pad.bottom] = room(map.height, pad.top, pad.bottom);
  return pad;
}
