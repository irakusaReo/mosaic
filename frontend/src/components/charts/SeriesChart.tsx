import { Area, CartesianGrid, ComposedChart, Line, ReferenceArea, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import type { Schemas } from "../../api/client";
import { formatDay } from "../../lib/format";
import { useDocumentTheme } from "../../lib/theme";
import { Figure } from "../Figure";
import { isSuppressedRow } from "../../lib/suppress";
import { cssVar } from "../map/mapStyle";

// Method labels (not data), kept as strings so the band width reads naturally.
const BAND_LABEL = "80% forecast band";
const NOTE = "Solid: published values (privacy-protected). Dashed: forecast with its 80% band.";
const BAND_TIP = "80% band:";

type Row = {
  week: string;
  observed?: number;
  ci?: number;
  release?: string;
  forecast?: number;
  model?: string;
  band?: [number, number];
};

export function seriesRows(s: Schemas["PresenceSeries"]): Row[] {
  const rows = new Map<string, Row>();
  const at = (w: string): Row => {
    let r = rows.get(w);
    if (!r) {
      r = { week: w };
      rows.set(w, r);
    }
    return r;
  };
  // a suppressed week ("<20") leaves a gap in the line rather than plotting the hidden count
  for (const p of s.points)
    Object.assign(at(p.week), isSuppressedRow(p) ? { release: p.release_id } : { observed: p.value, ci: p.ci95_halfwidth, release: p.release_id });
  for (const f of s.forecast ?? []) Object.assign(at(f.week), { forecast: f.yhat, model: f.model });
  for (const b of s.interval ?? []) at(b.week).band = [b.lo80, b.hi80];
  // join the dashed forecast to the last observed week so the two lines meet
  const last = s.points.at(-1);
  if (last && (s.forecast?.length ?? 0) > 0) at(last.week).forecast = last.value;
  return [...rows.values()].sort((a, b) => a.week.localeCompare(b.week));
}

/**
 * 07 /forecasts: observed (solid), forecast (dashed), 80% band and shaded alert weeks for one unit.
 * Two series, so a legend is shown; the line style (solid or dashed) also carries identity.
 */
export function SeriesChart({ series, eventWeeks, title }: { series: Schemas["PresenceSeries"]; eventWeeks: readonly string[]; title: string }) {
  const theme = useDocumentTheme();
  const c = {
    line: cssVar("--seq-4", "#1757ac"),
    band: cssVar("--seq-1", "#84b9f3"),
    event: cssVar("--status-warning", "#fbb315"),
    grid: cssVar("--border", "#e2e8f0"),
    axis: cssVar("--text-secondary", "#475569"),
  };
  const data = seriesRows(series);
  const weeks = data.map((d) => d.week);
  const shaded = eventWeeks.filter((w) => weeks.includes(w));

  return (
    <figure className="chart" data-source={series.points.at(-1)?.release_id ?? "synthetic"} data-theme-key={theme}>
      <figcaption className="chart__title">{title}</figcaption>
      <ul className="chart-legend" aria-label="Legend">
        <li><span className="chart-legend__swatch chart-legend__swatch--solid" style={{ borderColor: c.line }} aria-hidden="true" />Published weekly count</li>
        <li><span className="chart-legend__swatch chart-legend__swatch--dashed" style={{ borderColor: c.line }} aria-hidden="true" />Forecast</li>
        <li><span className="chart-legend__swatch chart-legend__swatch--band" style={{ background: c.band }} aria-hidden="true" />{BAND_LABEL}</li>
        {shaded.length > 0 ? <li><span className="chart-legend__swatch chart-legend__swatch--band" style={{ background: c.event, opacity: 0.5 }} aria-hidden="true" />Alert weeks</li> : null}
      </ul>
      <div className="chart__plot">
        <ResponsiveContainer width="100%" height={340}>
          <ComposedChart data={data} margin={{ top: 8, right: 16, bottom: 28, left: 16 }}>
            <CartesianGrid stroke={c.grid} vertical={false} />
            <XAxis dataKey="week" tickFormatter={(w: string) => formatDay(w)} stroke={c.axis} tick={{ fill: c.axis, fontSize: 12 }} minTickGap={48}
              label={{ value: "Week starting", position: "insideBottom", offset: -18, fill: c.axis, fontSize: 12 }} />
            <YAxis stroke={c.axis} tick={{ fill: c.axis, fontSize: 12 }} domain={["auto", "auto"]} width={56}
              label={{ value: "Phone lines (synthetic)", angle: -90, position: "insideLeft", fill: c.axis, fontSize: 12, style: { textAnchor: "middle" } }} />
            {shaded.map((w) => {
              const next = weeks[weeks.indexOf(w) + 1] ?? w;
              return <ReferenceArea key={w} x1={w} x2={next} fill={c.event} fillOpacity={0.22} stroke="none" ifOverflow="extendDomain" />;
            })}
            <Tooltip content={(p) => <SeriesTip active={p.active} payload={p.payload} />} cursor={{ stroke: c.axis, strokeWidth: 1 }} />
            <Area dataKey="band" stroke="none" fill={c.band} fillOpacity={0.45} isAnimationActive={false} name={BAND_LABEL} legendType="square" />
            <Line dataKey="observed" stroke={c.line} strokeWidth={2} dot={false} isAnimationActive={false} name="Published weekly count" connectNulls={false} />
            <Line dataKey="forecast" stroke={c.line} strokeWidth={2} strokeDasharray="6 4" dot={false} isAnimationActive={false} name="Forecast" />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
      <p className="chart__note muted">{shaded.length > 0 ? `${NOTE} Shaded weeks: published alerts for this area.` : NOTE}</p>
    </figure>
  );
}

function SeriesTip({ active, payload }: { active?: boolean | undefined; payload?: readonly { payload?: unknown }[] | undefined }) {
  const r = payload?.[0]?.payload as Row | undefined;
  if (!active || !r) return null;
  return (
    <div className="chart-tip">
      <p className="muted">
        Week of <time dateTime={r.week}>{formatDay(r.week)}</time>
      </p>
      {r.observed !== undefined && r.release ? (
        <p>
          Observed <Figure value={r.observed} source={r.release} ci={[r.observed - (r.ci ?? 0), r.observed + (r.ci ?? 0)]} focusable={false} />
        </p>
      ) : null}
      {r.forecast !== undefined && r.observed === undefined ? (
        <p>
          Forecast <Figure value={r.forecast} digits={0} source="synthetic" {...(r.model ? { note: `Model ${r.model}` } : {})} focusable={false} />
          {r.band ? (
            <>
              {" "}({BAND_TIP} <Figure value={r.band[0]} source="synthetic" focusable={false} /> to <Figure value={r.band[1]} source="synthetic" focusable={false} />)
            </>
          ) : null}
        </p>
      ) : null}
    </div>
  );
}
