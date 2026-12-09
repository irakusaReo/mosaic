import { Area, CartesianGrid, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { cssVar } from "../map/mapStyle";
import { formatDay } from "../../lib/format";
import { useDocumentTheme } from "../../lib/theme";
import { Figure } from "../Figure";

export type IndexPoint = { week: string; value: number; low: number; high: number; release: string };

/**
 * One series over time with its 95% band (dataviz: single series, so the title names it and no
 * legend box; recessive grid; crosshair tooltip that also lists the release ID).
 */
export function IndexChart({ points, title, yLabel, sourceNote }: { points: readonly IndexPoint[]; title: string; yLabel: string; sourceNote: string }) {
  const theme = useDocumentTheme();
  const c = {
    line: cssVar("--seq-4", "#1757ac"),
    band: cssVar("--seq-1", "#84b9f3"),
    grid: cssVar("--border", "#e2e8f0"),
    axis: cssVar("--text-secondary", "#475569"),
  };
  const data = points.map((p) => ({ ...p, band: [p.low, p.high] as [number, number] }));

  return (
    <figure className="chart" data-source={sourceNote} data-theme-key={theme}>
      <figcaption className="chart__title">{title}</figcaption>
      <div className="chart__plot">
        <ResponsiveContainer width="100%" height={320}>
          <ComposedChart data={data} margin={{ top: 8, right: 16, bottom: 28, left: 16 }}>
            <CartesianGrid stroke={c.grid} vertical={false} />
            <XAxis
              dataKey="week"
              tickFormatter={(w: string) => formatDay(w)}
              stroke={c.axis}
              tick={{ fill: c.axis, fontSize: 12 }}
              minTickGap={48}
              label={{ value: "Week starting", position: "insideBottom", offset: -18, fill: c.axis, fontSize: 12 }}
            />
            <YAxis
              stroke={c.axis}
              tick={{ fill: c.axis, fontSize: 12 }}
              domain={["auto", "auto"]}
              width={56}
              label={{ value: yLabel, angle: -90, position: "insideLeft", fill: c.axis, fontSize: 12, style: { textAnchor: "middle" } }}
            />
            <Tooltip content={(p) => <IndexTip active={p.active} payload={p.payload} />} cursor={{ stroke: c.axis, strokeWidth: 1 }} />
            <Area dataKey="band" stroke="none" fill={c.band} fillOpacity={0.45} isAnimationActive={false} name="95% interval" />
            <Line dataKey="value" stroke={c.line} strokeWidth={2} dot={false} isAnimationActive={false} name="Index" />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
      <p className="chart__note muted">Shaded band: 95% interval from the added noise.</p>
    </figure>
  );
}

function IndexTip({ active, payload }: { active?: boolean | undefined; payload?: readonly { payload?: unknown }[] | undefined }) {
  const p = payload?.[0]?.payload as IndexPoint | undefined;
  if (!active || !p) return null;
  return (
    <div className="chart-tip">
      <p className="chart-tip__value">
        <Figure value={p.value} digits={1} source={p.release} ci={[p.low, p.high]} focusable={false} />
      </p>
      <p className="muted">
        Week of <time dateTime={p.week}>{formatDay(p.week)}</time>
      </p>
      <p>
        <code data-source={p.release}>{p.release}</code>
      </p>
    </div>
  );
}
