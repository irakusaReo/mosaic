import { Area, CartesianGrid, ComposedChart, Line, ReferenceArea, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { eventLabel } from "../../content/economic";
import { eventSpans, type ChartRow, type EconomicEvent, type Series, marginDigits } from "../../lib/economy";
import { formatDay } from "../../lib/format";
import { useDocumentTheme } from "../../lib/theme";
import { Figure } from "../Figure";
import { cssVar } from "../map/mapStyle";

/** Colour belongs to the slot, so removing one county never recolours the others. */
export const SLOT_TOKENS = ["--cat-1", "--cat-2", "--cat-3", "--cat-4"] as const;
const slotToken = (k: number) => SLOT_TOKENS[k] ?? "--cat-1";
const RANGE_LABEL = "80% range of the estimate";

/**
 * 07 Economic Signals: published index (solid, with its margin) and the nowcast and forecast (dashed, with
 * an 80% range) for up to four places, on one axis, with injected events as labelled shaded spans.
 */
export function CompareChart({ rows, slots, events }: { rows: readonly ChartRow[]; slots: readonly (Series | null)[]; events: readonly EconomicEvent[] }) {
  const theme = useDocumentTheme();
  const c = { grid: cssVar("--border"), axis: cssVar("--text-secondary"), event: cssVar("--text-secondary") };
  const shown = slots.flatMap((s, k) => (s ? [{ s, k, colour: cssVar(slotToken(k)) }] : []));
  const spans = eventSpans(events, shown.map((x) => x.s.county_code), rows.map((r) => r.week));
  const lastPublished = [...rows].reverse().find((r) => r.release)?.week;
  return (
    <figure className="chart" data-source="M-PESA index releases" data-theme-key={theme}>
      <figcaption className="chart__title">M-PESA activity index, week by week (synthetic)</figcaption>
      <ul className="chart-legend" aria-label="Legend">
        {shown.map(({ s, k, colour }) => (
          <li key={k}>
            <span className="chart-legend__swatch chart-legend__swatch--solid" style={{ borderColor: colour }} aria-hidden="true" />
            {s.county_name}
          </li>
        ))}
        <li>
          <span className="chart-legend__swatch chart-legend__swatch--dashed" style={{ borderColor: c.axis }} aria-hidden="true" />
          Estimate for weeks not yet published, and forecast
        </li>
        <li>
          <span className="chart-legend__swatch chart-legend__swatch--band" style={{ background: c.axis, opacity: 0.25 }} aria-hidden="true" />
          {RANGE_LABEL}
        </li>
        {spans.length > 0 ? (
          <li>
            <span className="chart-legend__swatch chart-legend__swatch--band econ-event-swatch" aria-hidden="true" />
            Injected events
          </li>
        ) : null}
      </ul>
      <div className="chart__plot">
        <ResponsiveContainer width="100%" height={380}>
          <ComposedChart data={[...rows]} margin={{ top: 36, right: 16, bottom: 28, left: 16 }}>
            <CartesianGrid stroke={c.grid} vertical={false} />
            <XAxis dataKey="week" tickFormatter={(w: string) => formatDay(w)} stroke={c.axis} tick={{ fill: c.axis, fontSize: 12 }} minTickGap={48}
              label={{ value: "Week starting", position: "insideBottom", offset: -18, fill: c.axis, fontSize: 12 }} />
            <YAxis stroke={c.axis} tick={{ fill: c.axis, fontSize: 12 }} domain={["auto", "auto"]} width={56}
              label={{ value: "Index (first weeks = 100)", angle: -90, position: "insideLeft", fill: c.axis, fontSize: 12, style: { textAnchor: "middle" } }} />
            {spans.map((e, i) => (
              <ReferenceArea key={`${e.type}-${e.from}`} x1={e.from} x2={e.to} fill={c.event} fillOpacity={0.14} stroke={c.event} strokeOpacity={0.35}
                label={{ value: eventLabel(e.type), position: "top", dy: i % 2 ? -14 : 0, fill: c.axis, fontSize: 12 }} />
            ))}
            {lastPublished ? <ReferenceLine x={lastPublished} stroke={c.axis} strokeDasharray="2 3" /> : null}
            <Tooltip content={(p) => <CompareTip active={p.active} payload={p.payload} shown={shown} />} cursor={{ stroke: c.axis, strokeWidth: 1 }} />
            {shown.map(({ k, colour }) => <Area key={`g${String(k)}`} dataKey={`g${String(k)}`} stroke="none" fill={colour} fillOpacity={0.14} isAnimationActive={false} />)}
            {shown.map(({ k, colour }) => <Area key={`b${String(k)}`} dataKey={`b${String(k)}`} stroke="none" fill={colour} fillOpacity={0.3} isAnimationActive={false} />)}
            {shown.map(({ k, colour }) => <Line key={`v${String(k)}`} dataKey={`v${String(k)}`} stroke={colour} strokeWidth={2} dot={false} isAnimationActive={false} />)}
            {shown.map(({ k, colour }) => <Line key={`f${String(k)}`} dataKey={`f${String(k)}`} stroke={colour} strokeWidth={2} strokeDasharray="5 4" dot={false} isAnimationActive={false} />)}
          </ComposedChart>
        </ResponsiveContainer>
      </div>
      <p className="chart__note muted">
        Shading around each solid line: 95% margin from the added noise. Right of the dotted line, nothing is published yet: the dashed line is a model estimate.
      </p>
    </figure>
  );
}

type Shown = { s: Series; k: number; colour: string }[];
function CompareTip({ active, payload, shown }: { active?: boolean | undefined; payload?: readonly { payload?: unknown }[] | undefined; shown: Shown }) {
  const r = payload?.[0]?.payload as ChartRow | undefined;
  if (!active || !r) return null;
  return (
    <div className="chart-tip">
      <p className="muted">
        Week of <time dateTime={r.week}>{formatDay(r.week)}</time>
      </p>
      {shown.map(({ s, k, colour }) => {
        const v = r[`v${k}`];
        const f = r[`f${k}`];
        const g = r[`g${k}`];
        if (v === undefined && f === undefined) return null;
        return (
          <p key={k}>
            <span className="chart-legend__swatch chart-legend__swatch--solid" style={{ borderColor: colour }} aria-hidden="true" /> {s.county_name}{" "}
            {v !== undefined && r.release ? (
              <>
                <Figure value={v} digits={1} source={r.release} focusable={false} /> ± <Figure value={s.ci95_halfwidth} digits={marginDigits(s.ci95_halfwidth)} source={r.release} focusable={false} />
              </>
            ) : f !== undefined ? (
              <>
                about <Figure value={f} digits={1} source="economic-forecast" focusable={false} />
                {g ? <> (<Figure value={g[0]} digits={1} source="economic-forecast" focusable={false} /> to <Figure value={g[1]} digits={1} source="economic-forecast" focusable={false} />)</> : null}
              </>
            ) : null}
          </p>
        );
      })}
      {r.release ? <p><code data-source={r.release}>{r.release}</code></p> : <p className="muted">Model estimate, not a release</p>}
    </div>
  );
}
