import { Area, CartesianGrid, ComposedChart, Line, ReferenceArea, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import type { Schemas } from "../../api/client";
import { CATEGORIES, VALUE_BANDS } from "../../content/economic";
import { eventSpans, type EconomicEvent, marginDigits } from "../../lib/economy";
import { formatDay, formatMonth } from "../../lib/format";
import { useDocumentTheme } from "../../lib/theme";
import { Figure, FigureTabStops } from "../Figure";
import { Badge } from "../ds";
import { cssVar } from "../map/mapStyle";
import { ShareBar, ShareLegend } from "./ShareBar";

const YEAR = 52; // weeks, as the API's year-on-year change; only used to pick the comparison row
const MONTHS = 12;

type Point = { week: string; value: number; band: [number, number]; release: string };

/** 07: five small multiples on one shared scale with margins, the share now and a year ago, and low-precision marks. */
export function CategoryPanels({ data, events }: { data: Schemas["MpesaCategories"]; events: readonly EconomicEvent[] }) {
  const theme = useDocumentTheme();
  const c = { grid: cssVar("--border"), axis: cssVar("--text-secondary") };
  const all = data.categories.flatMap((k) => k.index_value.flatMap((v) => [v - k.ci95_halfwidth, v + k.ci95_halfwidth]));
  const domain: [number, number] = [Math.floor(Math.min(...all) / 10) * 10, Math.ceil(Math.max(...all) / 10) * 10];
  const last = data.periods.length - 1;
  const spans = eventSpans(events, [data.county_code], data.periods.map((p) => p.start));
  const release = data.periods[last]?.release_id ?? "synthetic";
  return (
    <>
      <div className="small-multiples">
        {CATEGORIES.map((cat) => {
          const k = data.categories.find((x) => x.category === cat.key);
          if (!k) return null;
          const points = data.periods.map((p, i): Point => {
            const v = k.index_value[i] ?? 0;
            return { week: p.start, value: v, band: [v - k.ci95_halfwidth, v + k.ci95_halfwidth], release: p.release_id };
          });
          const colour = cssVar(cat.token);
          const yoy = k.yoy_pct[last] ?? null;
          return (
            <figure key={cat.key} className="chart small-multiple" data-source={release} data-theme-key={theme} data-category={cat.key}>
              <figcaption className="chart__title">
                <span className="chart-legend__swatch chart-legend__swatch--band" style={{ background: `var(${cat.token})` }} aria-hidden="true" /> {cat.label}{" "}
                {k.low_precision ? <Badge tone="warn">Low precision</Badge> : null}
              </figcaption>
              <p className="small-multiple__now">
                <Figure value={k.index_value[last] ?? null} digits={1} source={release} /> <span className="muted">± <Figure value={k.ci95_halfwidth} digits={marginDigits(k.ci95_halfwidth)} source={release} /></span>
                {yoy !== null ? <span className="muted"> · <Figure value={yoy} digits={1} unit="%" signed source={release} /> on a year ago</span> : null}
              </p>
              <div className="chart__plot">
                <ResponsiveContainer width="100%" height={150}>
                  <ComposedChart data={points} margin={{ top: 4, right: 8, bottom: 0, left: 0 }}>
                    <CartesianGrid stroke={c.grid} vertical={false} />
                    <XAxis dataKey="week" tickFormatter={(w: string) => formatMonth(w)} stroke={c.axis} tick={{ fill: c.axis, fontSize: 12 }} minTickGap={64} />
                    <YAxis domain={domain} stroke={c.axis} tick={{ fill: c.axis, fontSize: 12 }} width={36} />
                    {spans.map((e) => <ReferenceArea key={`${e.type}-${e.from}`} x1={e.from} x2={e.to} fill={c.axis} fillOpacity={0.14} stroke="none" />)}
                    <Tooltip content={(p) => <PointTip active={p.active} payload={p.payload} />} cursor={{ stroke: c.axis, strokeWidth: 1 }} />
                    <Area dataKey="band" stroke="none" fill={colour} fillOpacity={0.3} isAnimationActive={false} />
                    <Line dataKey="value" stroke={colour} strokeWidth={2} dot={false} isAnimationActive={false} />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            </figure>
          );
        })}
      </div>
      <p className="muted chart__note">
        All five panels share one scale. Each category is set against its own first weeks, so the panels show change, not size. Shaded weeks: injected events.
        {data.categories.some((k) => k.low_precision) ? " Low precision: the margin is wide next to the value, so read only large changes." : ""}
      </p>

      <h3 className="section-title">Share of transactions by category</h3>
      <div className="table-scroll" role="region" aria-label="Share of transactions by category" tabIndex={0}>
        <FigureTabStops value={false}>
        <table className="data-table share-table">
          <caption className="visually-hidden">Share of transactions by category, latest week and a year earlier</caption>
          <thead>
            <tr>
              <th scope="col">Week</th>
              <th scope="col">Split</th>
              {CATEGORIES.map((k) => <th scope="col" key={k.key} className="num"><span className="chart-legend__swatch chart-legend__swatch--band" style={{ background: `var(${k.token})` }} aria-hidden="true" /> {k.label}</th>)}
            </tr>
          </thead>
          <tbody>
            {[last, last - YEAR].filter((i) => i >= 0).map((i) => {
              const p = data.periods[i];
              if (!p) return null;
              const share = (key: string) => data.categories.find((x) => x.category === key)?.share_pct[i] ?? 0;
              return (
                <tr key={p.start}>
                  <th scope="row"><time dateTime={p.start}>{formatDay(p.start)}</time></th>
                  <td className="share-table__bar"><ShareBar segments={CATEGORIES.map((k) => ({ ...k, value: share(k.key) }))} /></td>
                  {CATEGORIES.map((k) => <td key={k.key} className="num"><Figure value={share(k.key)} digits={1} unit="%" source={p.release_id} /></td>)}
                </tr>
              );
            })}
          </tbody>
        </table>
        </FigureTabStops>
      </div>
    </>
  );
}

function PointTip({ active, payload }: { active?: boolean | undefined; payload?: readonly { payload?: unknown }[] | undefined }) {
  const p = payload?.[0]?.payload as Point | undefined;
  if (!active || !p) return null;
  return (
    <div className="chart-tip">
      <p className="chart-tip__value"><Figure value={p.value} digits={1} source={p.release} ci={p.band} focusable={false} /></p>
      <p className="muted">Week of <time dateTime={p.week}>{formatDay(p.week)}</time></p>
      <p><code data-source={p.release}>{p.release}</code></p>
    </div>
  );
}

/** 07: monthly share of transactions by size, newest first. Bars and numbers together, so the table is the chart. */
export function ValueBands({ data }: { data: Schemas["MpesaBands"] }) {
  const last = data.periods.length - 1;
  const row = (i: number) => {
    const p = data.periods[i];
    if (!p) return null;
    const at = (key: string) => data.bands.find((x) => x.band === key);
    return (
      <tr key={p.start}>
        <th scope="row"><time dateTime={p.start}>{formatMonth(p.start)}</time></th>
        <td className="share-table__bar"><ShareBar segments={VALUE_BANDS.map((b) => ({ ...b, value: at(b.key)?.share_pct[i] ?? 0 }))} /></td>
        {VALUE_BANDS.map((b) => {
          const v = at(b.key)?.share_pct[i] ?? null;
          const ci = at(b.key)?.ci95_halfwidth[i] ?? 0;
          return <td key={b.key} className="num"><Figure value={v} digits={1} unit="%" source={p.release_id} {...(v === null ? {} : { ci: [Math.max(0, v - ci), v + ci] as [number, number] })} /></td>;
        })}
      </tr>
    );
  };
  const months = Array.from({ length: data.periods.length }, (_, i) => last - i);
  const head = (caption: string, list: number[]) => (
    <div className="table-scroll" role="region" aria-label={caption} tabIndex={0}>
      <FigureTabStops value={false}>
      <table className="data-table share-table">
        <caption className="visually-hidden">{caption}</caption>
        <thead>
          <tr>
            <th scope="col">Month</th>
            <th scope="col">Split</th>
            {VALUE_BANDS.map((b) => <th scope="col" key={b.key} className="num" data-source="config"><span className="chart-legend__swatch chart-legend__swatch--band" style={{ background: `var(${b.token})` }} aria-hidden="true" /> {b.label}</th>)}
          </tr>
        </thead>
        <tbody>{list.map(row)}</tbody>
      </table>
      </FigureTabStops>
    </div>
  );
  return (
    <>
      <ShareLegend items={VALUE_BANDS} />
      {head("Share of transactions by size, last twelve months, newest first", months.slice(0, MONTHS))}
      {months.length > MONTHS ? (
        <details className="table-toggle">
          <summary>Earlier months</summary>
          {head("Share of transactions by size, earlier months", months.slice(MONTHS))}
        </details>
      ) : null}
    </>
  );
}
