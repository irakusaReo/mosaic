import { useState } from "react";
import { Area, CartesianGrid, ComposedChart, Line, ReferenceArea, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import type { Schemas } from "../../api/client";
import { CATEGORIES, categoryLabel, SHOCKS } from "../../content/economic";
import { numberAt, textAt } from "../../lib/economy";
import { formatDay } from "../../lib/format";
import { useDocumentTheme } from "../../lib/theme";
import { EconomicNotice } from "../economic/EconomicNotice";
import { ShareBar, ShareLegend } from "../economic/ShareBar";
import { Figure, FigureTabStops } from "../Figure";
import { cssVar } from "../map/mapStyle";
import { BandBar, BandFigures, SCENARIO_SOURCE } from "./BandBar";

type Shock = Schemas["EconomicShockResult"];
type ShockCounty = Schemas["ShockCounty"];
const LABEL = "Scenario, not prediction";
const ELASTICITY = "elasticities";
const BACKTEST = "economic-backtest";

/** 05 §3 economic_shock: index path against the no-shock baseline, category mix, elasticities and back-test. */
export function EconomicShockResults({ result }: { result: Shock }) {
  const [code, setCode] = useState<number | null>(null);
  const county = result.counties.find((c) => c.county_code === code) ?? result.counties[0];
  if (!county) return null;
  return (
    <div data-testid="shock-results">
      <EconomicNotice />
      <p><strong>{LABEL}.</strong> Based on published releases that come out <Figure value={result.lag_weeks} source="config" note="Publication lag" /> weeks late on purpose.</p>
      {result.counties.length > 1 ? (
        <fieldset className="segmented">
          <legend>County</legend>
          {result.counties.map((c) => (
            <label key={c.county_code} className={c === county ? "segmented__opt segmented__opt--on" : "segmented__opt"}>
              <input type="radio" name="shock-county" checked={c === county} onChange={() => { setCode(c.county_code); }} />
              {c.county_name}
            </label>
          ))}
        </fieldset>
      ) : null}
      {county.suppressed ? <p className="muted">{county.county_name} is below the minimum population, so no result is shown.</p> : <ShockDetail county={county} result={result} />}
      <Elasticities result={result} />
    </div>
  );
}

function ShockDetail({ county, result }: { county: ShockCounty; result: Shock }) {
  const theme = useDocumentTheme();
  const c = { line: cssVar("--seq-4"), band: cssVar("--seq-1"), grid: cssVar("--border"), axis: cssVar("--text-secondary") };
  const data = county.weeks.map((w) => ({ week: w.week, p50: w.total.p50, band: [w.total.p5, w.total.p95], w }));
  const active = county.weeks.filter((w) => w.shock_active);
  const low = county.weeks.reduce((a, b) => (Math.abs((b.total.p50 ?? 100) - 100) > Math.abs((a.total.p50 ?? 100) - 100) ? b : a));
  const shock = SHOCKS.find((s) => s.id === result.shock)?.label ?? result.shock;
  const start = active[0]?.week;
  const end = active.at(-1)?.week;
  return (
    <>
      <p className="twin-summary">
        {shock} in {county.county_name}: activity is furthest from normal in week <span data-source={SCENARIO_SOURCE}>{low.week}</span>, at <BandFigures band={low.total} digits={1} />, where{" "}
        <span data-source={SCENARIO_SOURCE}>100</span> is no shock.
      </p>
      <figure className="chart" data-source={SCENARIO_SOURCE} data-theme-key={theme}>
        <figcaption className="chart__title">Projected activity index, {county.county_name}</figcaption>
        <ul className="chart-legend" aria-label="Legend">
          <li><span className="chart-legend__swatch chart-legend__swatch--dashed" style={{ borderColor: c.line }} aria-hidden="true" />Projected index (middle value)</li>
          <li><span className="chart-legend__swatch chart-legend__swatch--band" style={{ background: c.band }} aria-hidden="true" />5th to 95th percentile</li>
          <li><span className="chart-legend__swatch chart-legend__swatch--band econ-event-swatch" aria-hidden="true" />Shock weeks</li>
        </ul>
        <div className="chart__plot">
          <ResponsiveContainer width="100%" height={280}>
            <ComposedChart data={data} margin={{ top: 12, right: 24, bottom: 28, left: 16 }}>
              <CartesianGrid stroke={c.grid} vertical={false} />
              <XAxis dataKey="week" type="number" domain={[0.5, data.length + 0.5]} ticks={data.map((d) => d.week)} stroke={c.axis} tick={{ fill: c.axis, fontSize: 12 }}
                label={{ value: "Week of the scenario", position: "insideBottom", offset: -18, fill: c.axis, fontSize: 12 }} />
              <YAxis domain={[(min: number) => Math.floor(Math.min(min, 99)), (max: number) => Math.ceil(Math.max(max, 101))]} stroke={c.axis} tick={{ fill: c.axis, fontSize: 12 }} width={56}
                label={{ value: "Index (no shock = 100)", angle: -90, position: "insideLeft", fill: c.axis, fontSize: 12, style: { textAnchor: "middle" } }} />
              {start !== undefined && end !== undefined ? <ReferenceArea x1={start - 0.5} x2={end + 0.5} fill={c.axis} fillOpacity={0.12} stroke="none" /> : null}
              <ReferenceLine y={100} stroke={c.axis} strokeWidth={1.5} label={{ value: "No shock", position: "insideBottomLeft", fill: c.axis, fontSize: 12 }} />
              <Tooltip content={(p) => <ShockTip active={p.active} payload={p.payload} />} cursor={{ stroke: c.axis, strokeWidth: 1 }} />
              <Area dataKey="band" stroke="none" fill={c.band} fillOpacity={0.45} isAnimationActive={false} />
              <Line dataKey="p50" stroke={c.line} strokeWidth={2} strokeDasharray="6 4" dot={{ r: 4, fill: c.line, strokeDasharray: "0" }} isAnimationActive={false} />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
        <p className="chart__note muted">{result.index_base}. The latest published index the scenario starts from: {county.baseline_index !== null ? <Figure value={county.baseline_index} digits={1} source={result.release_ids.at(-1) ?? SCENARIO_SOURCE} /> : "not available"}.</p>
      </figure>

      <h3 className="section-title">Mix of transactions, week by week</h3>
      <ShareLegend items={CATEGORIES} />
      <ol className="econ-mix">
        <li>
          <span className="econ-mix__week">No shock</span>
          <ShareBar segments={CATEGORIES.map((k) => ({ ...k, value: county.baseline_mix?.[k.key] ?? 0 }))} />
        </li>
        {county.weeks.map((w) => (
          <li key={w.week}>
            <span className="econ-mix__week" data-source={SCENARIO_SOURCE}>Week {w.week}{w.shock_active ? "" : " (after)"}</span>
            <ShareBar segments={CATEGORIES.map((k) => ({ ...k, value: w.mix[k.key]?.p50 ?? 0 }))} />
          </li>
        ))}
      </ol>
      <details className="table-toggle">
        <summary>Table: index and share by week, with ranges</summary>
        <FigureTabStops value={false}>
          <div className="table-scroll" role="region" aria-label="Index and share by week" tabIndex={0}>
            <table className="data-table data-table--compact">
              <caption className="visually-hidden">Projected index, and share of each category, middle value and 5th to 95th percentile</caption>
              <thead><tr><th scope="col">Week</th><th scope="col">Index</th>{CATEGORIES.map((k) => <th scope="col" key={k.key}>{k.label}</th>)}</tr></thead>
              <tbody>
                {county.weeks.map((w) => (
                  <tr key={w.week}>
                    <th scope="row" data-source={SCENARIO_SOURCE}>{w.week}</th>
                    <td><BandFigures band={w.total} digits={1} /></td>
                    {CATEGORIES.map((k) => { const b = w.mix[k.key]; return <td key={k.key}>{b ? <BandFigures band={b} digits={1} unit="%" /> : null}</td>; })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </FigureTabStops>
      </details>
    </>
  );
}

function ShockTip({ active, payload }: { active?: boolean | undefined; payload?: readonly { payload?: unknown }[] | undefined }) {
  const p = payload?.[0]?.payload as { w: Schemas["ShockWeek"] } | undefined;
  if (!active || !p) return null;
  return (
    <div className="chart-tip">
      <p className="muted" data-source={SCENARIO_SOURCE}>Week {p.w.week}{p.w.shock_active ? ", shock under way" : ", after the shock"}</p>
      <p><BandFigures band={p.w.total} digits={1} /></p>
      <p className="muted">{LABEL}</p>
    </div>
  );
}

function Elasticities({ result }: { result: Shock }) {
  const e = result.elasticity;
  const counties = Array.isArray(e["counties"]) ? e["counties"].filter((x): x is string => typeof x === "string") : [];
  const start = textAt(e, "start_week");
  const keys = ["total", ...CATEGORIES.map((k) => k.key)];
  const max = Math.max(1, ...keys.map((k) => Math.abs(numberAt(e, "mean_change_pct", k) ?? 0) + 2 * (numberAt(e, "spread_pct_points", k) ?? 0)));
  return (
    <>
      <h3 className="section-title">Where these effects come from</h3>
      <p>
        Measured from published releases during one injected event{start ? <>, from the week of <time dateTime={start}>{formatDay(start)}</time></> : null}, in{" "}
        <Figure value={numberAt(e, "n_counties")} source={ELASTICITY} /> {counties.length === 1 ? "county" : "counties"}: {counties.join(", ")}.
      </p>
      {e["based_on_one_event"] === true ? <p className="econ-caution"><strong>One county only.</strong> There was no second county to compare with, so the spread is borrowed from the drought. Treat the range as a rough guide.</p> : null}
      {result.beyond_history ? <p className="econ-caution"><strong>Beyond what was seen.</strong> This shock is stronger or longer than the injected event, so the result is stretched past the evidence.</p> : null}
      <ul className="ranked">
        {keys.map((k) => {
          const mean = numberAt(e, "mean_change_pct", k);
          const sd = numberAt(e, "spread_pct_points", k) ?? 0;
          return mean === null ? null : (
            <li key={k} className="ranked__row">
              <span className="ranked__name">{categoryLabel(k)}</span>
              <span><Figure value={mean} digits={1} unit="%" signed source={ELASTICITY} note="Average change over the event weeks" /> <span className="muted">(counties differ by about ± <Figure value={sd} digits={1} source={ELASTICITY} note="Standard deviation between counties, percentage points" /> points)</span></span>
              <BandBar band={{ p5: mean - 2 * sd, p50: mean, p95: mean + 2 * sd }} min={-max} max={max} token="--seq-4" />
            </li>
          );
        })}
      </ul>
      <details className="table-toggle">
        <summary>Method</summary>
        <p className="muted" data-source={ELASTICITY}>{textAt(e, "method")}</p>
        <p className="muted" data-source={ELASTICITY}>{textAt(e, "uncertainty")}</p>
      </details>
    </>
  );
}

type Displacement = Schemas["DisplacementResult"];
/** Displacement: pressure on host areas and activity lost where people leave. */
export function DisplacementEconomy({ result }: { result: Displacement }) {
  const e = result.economic;
  const origins = e.origins.filter((o) => !o.suppressed);
  const hosts = e.hosts;
  const max = Math.max(1, ...hosts.map((h) => h.added_activity_pct.p95 ?? 0));
  const lost = Math.max(1, ...origins.map((o) => Math.abs(o.activity_lost_pct.p95 ?? 0)), ...origins.map((o) => Math.abs(o.activity_lost_pct.p5 ?? 0)));
  return (
    <section className="econ-block" aria-label="Economic effect" data-testid="economic-block">
      <h3 className="section-title">Economic effect in week <span data-source={SCENARIO_SOURCE}>{e.week}</span></h3>
      <EconomicNotice compact />
      <h4>Activity lost where people leave</h4>
      {origins.length === 0 ? <p className="muted">Every affected area is below the minimum population.</p> : (
        <ul className="ranked">
          {origins.map((o) => (
            <li key={o.unit_id} className="ranked__row">
              <span className="ranked__name">{o.unit_name}</span>
              <BandFigures band={o.activity_lost_pct} unit="%" digits={1} />
              <BandBar band={o.activity_lost_pct} max={lost} token="--div-neg-2" />
            </li>
          ))}
        </ul>
      )}
      <h4>Pressure on areas that receive people</h4>
      {hosts.length === 0 ? <p className="muted">Every receiving area is below the minimum population.</p> : (
        <ul className="ranked">
          {hosts.map((h) => (
            <li key={h.destination} className="ranked__row">
              <span className="ranked__name">{h.name}<span className="muted"> {h.kind === "county" ? "(another county)" : "(unit in this county)"}</span></span>
              <span>Extra activity <BandFigures band={h.added_activity_pct} unit="%" digits={1} /><span className="muted"> · arrivals </span><BandFigures band={h.arrivals_pct} unit="%" digits={1} /></span>
              <BandBar band={h.added_activity_pct} max={max} token="--div-pos-2" />
            </li>
          ))}
        </ul>
      )}
      <p className="muted">Compared with each area’s usual level, from its share of the county’s published M-PESA activity.</p>
    </section>
  );
}

type Surge = Schemas["SurgeResult"];
/** Event surge: the likely range of extra spending, stated as a range first. */
export function SurgeEconomy({ result }: { result: Surge }) {
  const e = result.economic;
  const row = (label: string, b: Schemas["Band"]) => <li className="ranked__row"><span className="ranked__name">{label}</span><BandFigures band={b} unit="%" digits={1} signed /><BandBar band={b} min={Math.min(0, b.p5 ?? 0)} max={Math.max(1, e.merchant_uplift_pct.p95 ?? 1, e.total_uplift_pct.p95 ?? 1)} token="--seq-4" /></li>;
  return (
    <section className="econ-block" aria-label="Economic effect" data-testid="economic-block">
      <h3 className="section-title">Expected spending uplift across the county</h3>
      <EconomicNotice compact />
      <ul className="ranked">
        {row("Merchant payments (Lipa na M-PESA)", e.merchant_uplift_pct)}
        {row("All transactions", e.total_uplift_pct)}
      </ul>
      <p className="muted">Number of transactions, not shillings.{e.based_on_one_event ? " This rests on one past event in one county, so the range is wide." : ""}</p>
    </section>
  );
}

type Doc = Schemas["TwinEconomic"];
/** Economic back-test in plain words, from its own figures and targets. */
export function EconomicBacktestSummary({ doc }: { doc: Doc }) {
  const b = doc.backtest;
  const n = (...p: string[]) => numberAt(b, ...p);
  const target = n("targets", "coverage");
  const met = b["met"] === true;
  return (
    <>
      <p>
        We hid each drought county in turn and predicted it from the others. The published figure fell inside the range <Figure value={(n("categories", "coverage") ?? 0) * 100} unit="%" source={BACKTEST} note="By category and week" /> of the time
        {target !== null ? <> (target <Figure value={target * 100} unit="%" source={BACKTEST} />)</> : null}. The typical miss was <Figure value={n("categories", "mae")} digits={1} source={BACKTEST} /> index points, against{" "}
        <Figure value={n("categories", "mae_no_shock")} digits={1} source={BACKTEST} /> for assuming no shock.
      </p>
      <p className={met ? "status status--good" : "status status--critical"}>{met ? "Targets met" : "Targets not met: read the results with care."}</p>
      <p className="muted" data-source={BACKTEST}>{textAt(b, "caveat")}</p>
    </>
  );
}

export function EconomicBacktest({ doc }: { doc: Doc }) {
  const rows = Array.isArray(doc.backtest["counties"]) ? (doc.backtest["counties"] as unknown[]) : [];
  return (
    <section aria-labelledby="econ-bt" className="block">
      <h2 id="econ-bt" className="section-title">Economic shock back-test</h2>
      <EconomicNotice />
      <EconomicBacktestSummary doc={doc} />
      <p className="muted" data-source={BACKTEST}>{textAt(doc.backtest, "method")}</p>
      <FigureTabStops value={false}>
        <div className="table-scroll" role="region" aria-label="Back-test by county" tabIndex={0}>
          <table className="data-table data-table--compact">
            <caption>Each county, predicted from the other three</caption>
            <thead><tr><th scope="col">County</th><th scope="col" className="num">Categories inside the range</th><th scope="col" className="num">Typical miss (index points)</th><th scope="col" className="num">Miss if no shock is assumed</th><th scope="col" className="num">Total inside the range</th></tr></thead>
            <tbody>
              {rows.map((r) => {
                const name = textAt(r, "county_name") ?? "";
                return (
                  <tr key={name}>
                    <th scope="row">{name}</th>
                    <td className="num"><Figure value={(numberAt(r, "categories", "coverage") ?? 0) * 100} unit="%" source={BACKTEST} /></td>
                    <td className="num"><Figure value={numberAt(r, "categories", "mae")} digits={1} source={BACKTEST} /></td>
                    <td className="num"><Figure value={numberAt(r, "categories", "mae_no_shock")} digits={1} source={BACKTEST} /></td>
                    <td className="num"><Figure value={(numberAt(r, "total", "coverage") ?? 0) * 100} unit="%" source={BACKTEST} /></td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </FigureTabStops>
    </section>
  );
}
