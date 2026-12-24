import type { Schemas } from "../api/client";
import { classify, DIV_TOKENS, divergingBreaks, divergingClass, quantileBreaks, SEQ_TOKENS } from "./classes";

/** Economic Signals view logic (07): pure functions over the columnar /mpesa responses. */
export type Mpesa = Schemas["Mpesa"];
export type Series = Schemas["MpesaSeries"];
export type Forecast = Schemas["MpesaForecast"];
export type EconomicEvent = Schemas["MpesaEvent"];
export type Measure = "index" | "yoy";
export const KENYA = 0;
/** 07: up to four counties on one chart, the chosen county (or Kenya) and three others. */
export const MAX_COMPARE = 3;

export const parseMeasure = (v: string | null): Measure => (v === "index" ? "index" : "yoy");

/** `?compare=10,,47`: a removed county leaves its slot empty, so the others keep their colour. */
export function parseCompare(raw: string | null, chosen: number): (number | null)[] {
  const seen = new Set<number>([chosen]);
  const slots = (raw ?? "").split(",").slice(0, MAX_COMPARE).map((s) => {
    const n = Number(s);
    if (s === "" || !Number.isInteger(n) || n < 0 || n > 47 || seen.has(n)) return null;
    seen.add(n);
    return n;
  });
  while (slots.length < MAX_COMPARE) slots.push(null);
  return slots;
}
export function formatCompare(slots: readonly (number | null)[]): string | null {
  return slots.some((s) => s !== null) ? slots.map((s) => (s === null ? "" : String(s))).join(",").replace(/,+$/, "") : null;
}

export function seriesOf(m: Mpesa, code: number): Series | undefined {
  return code === KENYA ? m.national : m.counties.find((c) => c.county_code === code);
}

export type Cell = { index: number; indexCi: number; yoy: number | null; yoyCi: number | null; release: string; week: string };
/** One series in one published week; null when that week is not published. */
export function cellAt(m: Mpesa, code: number, i: number): Cell | null {
  const s = seriesOf(m, code);
  const p = m.periods[i];
  const index = s?.index_value[i];
  if (!s || !p || index === undefined) return null;
  return { index, indexCi: s.ci95_halfwidth, yoy: s.yoy_pct[i] ?? null, yoyCi: s.yoy_ci95[i] ?? null, release: p.release_id, week: p.start };
}
export const weekIndex = (m: Mpesa, week: string | null): number => (week === null ? m.periods.length - 1 : m.periods.findIndex((p) => p.start === week));

const valueOf = (c: Cell, measure: Measure) => (measure === "index" ? c.index : c.yoy);
export type CountyValue = { code: number; name: string; cell: Cell; value: number };
/** Counties with a value for this measure and week, highest first. */
export function ranking(m: Mpesa, i: number, measure: Measure): CountyValue[] {
  return m.counties
    .flatMap((c): CountyValue[] => {
      const cell = cellAt(m, c.county_code, i);
      const value = cell ? valueOf(cell, measure) : null;
      return cell && value !== null ? [{ code: c.county_code, name: c.county_name, cell, value }] : [];
    })
    .sort((a, b) => b.value - a.value || a.name.localeCompare(b.name));
}

export type Choropleth = { tokens: Record<number, string>; seq: number[] | null; div: [number, number, number] | null };
export function choropleth(rows: readonly CountyValue[], measure: Measure): Choropleth {
  const values = rows.map((r) => r.value);
  if (measure === "index") {
    const seq = quantileBreaks(values, SEQ_TOKENS.length);
    return { tokens: Object.fromEntries(rows.map((r) => [r.code, SEQ_TOKENS[classify(r.value, seq)] ?? "--seq-1"])), seq, div: null };
  }
  const div = divergingBreaks(values);
  return { tokens: Object.fromEntries(rows.map((r) => [r.code, DIV_TOKENS[divergingClass(r.value, div)] ?? "--div-mid"])), seq: null, div };
}

/** Margins under a tenth keep a second digit, so a tight margin never reads as "± 0.0". */
export const marginDigits = (v: number | null): number => (v !== null && Math.abs(v) < 0.1 ? 2 : 1);

export type ChartRow = { week: string; release?: string } & Record<`v${number}` | `f${number}`, number | undefined> &
  Record<`b${number}` | `g${number}`, [number, number] | undefined>;
/** Rows for the compare chart: v and b are published values and margins, f and g the model's weeks and 80% range. */
export function compareRows(m: Mpesa, slots: readonly (Series | null)[], forecasts: readonly (Forecast | undefined)[]): ChartRow[] {
  const rows: ChartRow[] = m.periods.map((p, i) => {
    const r: ChartRow = { week: p.start, release: p.release_id };
    slots.forEach((s, k) => {
      const v = s?.index_value[i];
      if (!s || v === undefined) return;
      r[`v${k}`] = v;
      r[`b${k}`] = [v - s.ci95_halfwidth, v + s.ci95_halfwidth];
      // the model line starts at the last published point, so the two lines meet
      if (i === m.periods.length - 1 && forecasts[k]) r[`f${k}`] = v;
    });
    return r;
  });
  const ahead = new Map<string, ChartRow>();
  slots.forEach((s, k) => {
    if (!s) return;
    for (const p of forecasts[k]?.points ?? []) {
      const r: ChartRow = ahead.get(p.week) ?? { week: p.week };
      r[`f${k}`] = p.yhat;
      r[`g${k}`] = [p.lo80, p.hi80];
      ahead.set(p.week, r);
    }
  });
  return [...rows, ...[...ahead.values()].sort((a, b) => a.week.localeCompare(b.week))];
}

export type EventSpan = { type: string; from: string; to: string; counties: string[] };
/** Events that touch the counties on show (all of them for Kenya), clipped to the weeks on the chart. */
export function eventSpans(events: readonly EconomicEvent[], codes: readonly number[], weeks: readonly string[]): EventSpan[] {
  const all = codes.includes(KENYA);
  return events
    .filter((e) => all || e.county_codes.some((c) => codes.includes(c)))
    .flatMap((e) => {
      const a = weeks.findIndex((w) => w >= e.start_week);
      const end = weeks.findIndex((w) => w > e.end_week);
      if (a < 0 || end === 0) return [];
      const from = weeks[a];
      const to = end < 0 ? weeks.at(-1) : weeks[end];
      return from && to ? [{ type: e.type, from, to, counties: all ? e.counties : e.counties.filter((_, i) => codes.includes(e.county_codes[i] ?? -1)) }] : [];
    });
}

/** Read a number from an untyped artefact block (scorecards are free-form dictionaries in the API). */
export function numberAt(doc: unknown, ...path: string[]): number | null {
  let x: unknown = doc;
  for (const p of path) x = typeof x === "object" && x !== null ? (x as Record<string, unknown>)[p] : undefined;
  return typeof x === "number" ? x : null;
}
export function textAt(doc: unknown, ...path: string[]): string | null {
  let x: unknown = doc;
  for (const p of path) x = typeof x === "object" && x !== null ? (x as Record<string, unknown>)[p] : undefined;
  return typeof x === "string" ? x : null;
}
