import { ChevronLeftIcon, ChevronRightIcon, XIcon } from "lucide-react";
import { lazy, Suspense, useMemo, useState, type ReactNode } from "react";
import { Link, useSearchParams } from "react-router";

import type { Schemas } from "../api/client";
import { useBboxes, useCounties, useMpesa, useMpesaBands, useMpesaCategories, useMpesaEvents, useMpesaForecasts, useRelease } from "../api/hooks";
import { DivLegend, SeqLegend } from "../components/data/Legend";
import { Empty, Loading, QueryView } from "../components/data/States";
import { IconButton } from "../components/ds";
import { CategoryPanels, ValueBands } from "../components/economic/Categories";
import { CompareChart, SLOT_TOKENS } from "../components/economic/CompareChart";
import { EconomicFigures } from "../components/economic/EconomicFigures";
import { EconomicNotice } from "../components/economic/EconomicNotice";
import { MeasureSwitch } from "../components/economic/MeasureSwitch";
import { Figure, FigureTabStops } from "../components/Figure";
import { PageHeader } from "../components/PageHeader";
import { API_BASE_URL } from "../config";
import { eventLabel } from "../content/economic";
import { cellAt, choropleth, compareRows, formatCompare, KENYA, numberAt, parseCompare, parseMeasure, ranking, seriesOf, textAt, weekIndex, type CountyValue, type Forecast, type Measure, type Mpesa, type Series, marginDigits } from "../lib/economy";
import { datasetLabel, formatDay } from "../lib/format";
import type { RouteDef } from "../routes";

const CountyMap = lazy(() => import("../components/map/CountyMap").then((m) => ({ default: m.CountyMap })));
const TOP = 5;
const MODEL_LABEL: Record<string, string> = { seasonal_naive: "same week last year", damped_ets: "smoothed recent trend" };

/** 07 "Economic Signals page" (ADR 0012). State lives in the URL: ?county=&compare=&week=&view=. */
export function Economic({ route }: { route: RouteDef }) {
  const mpesa = useMpesa();
  return (
    <section className="page page--wide" aria-labelledby="page-title">
      <PageHeader route={route} compact />
      <EconomicNotice />
      <QueryView query={mpesa} what="the M-PESA activity index" loadingHeight={360}>
        {(m) => (m.periods.length === 0 ? <Empty title="No economic releases yet" /> : <Signals m={m} />)}
      </QueryView>
    </section>
  );
}

function Signals({ m }: { m: Mpesa }) {
  const [params, setParams] = useSearchParams();
  const raw = Number(params.get("county"));
  const chosen = seriesOf(m, raw) ? raw : KENYA;
  const compare = parseCompare(params.get("compare"), chosen);
  const measure = parseMeasure(params.get("view"));
  const found = weekIndex(m, params.get("week"));
  const i = found < 0 ? m.periods.length - 1 : found;
  const set = (patch: Record<string, string | null>, push = false) => {
    const next = new URLSearchParams(params);
    for (const [k, v] of Object.entries(patch)) {
      if (v === null) next.delete(k);
      else next.set(k, v);
    }
    setParams(next, { replace: !push });
  };
  const choose = (code: number) => {
    set({ county: code === KENYA ? null : String(code), compare: formatCompare(compare.map((c) => (c === code ? null : c))) }, true);
  };
  const names = useMemo(() => [...m.counties].sort((a, b) => a.county_name.localeCompare(b.county_name)), [m]);
  const series = seriesOf(m, chosen) ?? m.national;

  return (
    <>
      <Headline m={m} />
      <CountySection m={m} i={i} measure={measure} chosen={chosen} names={names} choose={choose} set={set} />
      <CompareSection m={m} chosen={series} compare={compare} names={names} onCompare={(c) => { set({ compare: formatCompare(c) }); }} />
      <Breakdown code={chosen} name={series.county_name} />
      <Method m={m} />
    </>
  );
}

function Headline({ m }: { m: Mpesa }) {
  const cell = cellAt(m, KENYA, m.periods.length - 1);
  if (!cell) return null;
  return (
    <section aria-labelledby="econ-headline" className="block block--tight">
      <h2 id="econ-headline" className="section-title section-title--first">
        Kenya, week of <time dateTime={cell.week}>{formatDay(cell.week)}</time>
      </h2>
      <div className="tiles">
        <div className="tile">
          <p className="tile__kicker">Change on a year ago</p>
          <p className="tile__figure">
            {cell.yoy === null ? <span className="muted">Not available</span> : <><Figure value={cell.yoy} digits={1} unit="%" signed source={cell.release} /> <span className="tile__unit">± <Figure value={cell.yoyCi} digits={marginDigits(cell.yoyCi)} source={cell.release} note="Approx. 95% margin of error, percentage points" /></span></>}
          </p>
          <p className="tile__meta muted">The fairest guide: it compares the same time of year.</p>
        </div>
        <div className="tile">
          <p className="tile__kicker">National activity index</p>
          <p className="tile__figure">
            <Figure value={cell.index} digits={1} source={cell.release} /> <span className="tile__unit">± <Figure value={cell.indexCi} digits={marginDigits(cell.indexCi)} source={cell.release} note="Margin of error (95% confidence)" /></span>
          </p>
          <p className="tile__meta muted" data-source={cell.release}>{m.index_base}.</p>
        </div>
        <div className="tile">
          <p className="tile__kicker">Change against the baseline</p>
          <p className="tile__figure">
            <Figure value={cell.index - 100} digits={1} unit="%" signed source={cell.release} />
          </p>
          <p className="tile__meta muted">The baseline weeks include December, a busy month, so a value below the baseline is not a fall in the economy.</p>
        </div>
      </div>
      <p className="econ-lag">
        <strong>
          Published <Figure value={m.lag_weeks} source="config" note="Publication lag, dp.datasets.mpesa_index_weekly.lag_weeks" /> weeks late on purpose:
        </strong>{" "}
        a safeguard against market-moving use. <span className="muted" data-source={cell.release}>{m.note} Release {cell.release}.</span>
      </p>
    </section>
  );
}

type Patch = (patch: Record<string, string | null>, push?: boolean) => void;
function CountySection({ m, i, measure, chosen, names, choose, set }: { m: Mpesa; i: number; measure: Measure; chosen: number; names: readonly Series[]; choose: (c: number) => void; set: Patch }) {
  const counties = useCounties();
  const bboxes = useBboxes();
  const period = m.periods[i];
  const rows = useMemo(() => ranking(m, i, measure), [m, i, measure]);
  const paint = useMemo(() => choropleth(rows, measure), [rows, measure]);
  if (!period) return null;
  const last = m.periods.length - 1;
  // the whole country stays in view: the point of this map is comparing counties
  const bbox = bboxes.data?.national ?? null;
  const goto = (k: number) => { set({ week: k >= last ? null : (m.periods[k]?.start ?? null) }); };
  const title = measure === "yoy" ? "Change on a year ago (%)" : "Activity index";
  return (
    <section aria-labelledby="econ-counties" className="block">
      <h2 id="econ-counties" className="section-title">County by county</h2>
      <div className="controls" role="group" aria-label="Map controls">
        <div className="field">
          <label htmlFor="econ-county">County</label>
          <select id="econ-county" value={chosen} onChange={(e) => { choose(Number(e.target.value)); }}>
            <option value={KENYA}>All Kenya</option>
            {names.map((c) => <option key={c.county_code} value={c.county_code}>{c.county_name}</option>)}
          </select>
        </div>
        <MeasureSwitch measure={measure} onChange={(v) => { set({ view: v === "yoy" ? null : v }); }} />
        <div className="week">
          <label htmlFor="econ-week" className="week__label">
            Week of <time dateTime={period.start}>{formatDay(period.start)}</time>
          </label>
          <div className="week__row">
            <IconButton icon={ChevronLeftIcon} label="Previous week" className="ds-icon-button--outlined" disabled={i === 0} onClick={() => { goto(i - 1); }} />
            <input id="econ-week" type="range" min={0} max={last} value={i} aria-valuetext={`Week of ${formatDay(period.start)}`} onChange={(e) => { goto(Number(e.target.value)); }} />
            <IconButton icon={ChevronRightIcon} label="Next week" className="ds-icon-button--outlined" disabled={i === last} onClick={() => { goto(i + 1); }} />
          </div>
        </div>
      </div>
      {rows.length === 0 ? (
        <Empty title="No year-on-year change for this week">It needs a release from a year earlier. Choose a later week, or switch to the index.</Empty>
      ) : (
        <div className="map-layout">
          <QueryView query={counties} what="the county map" loadingHeight={480}>
            {(fc) => (
              <Suspense fallback={<Loading label="Loading the map…" height={480} />}>
                <CountyMap
                  counties={fc}
                  tokens={paint.tokens}
                  selected={chosen === KENYA ? null : chosen}
                  onSelect={choose}
                  bbox={bbox}
                  label={`Map of counties coloured by ${measure === "yoy" ? "change on a year ago" : "activity index"}`}
                  tooltip={(code) => <EconomicFigures mpesa={m} code={code} week={period.start} compact />}
                />
              </Suspense>
            )}
          </QueryView>
          <aside className="map-side">
            {paint.div ? <DivLegend breaks={paint.div} source={period.release_id} title={title} merged={false} /> : <SeqLegend breaks={paint.seq ?? []} digits={1} source={period.release_id} title={title} />}
            <EconomicFigures mpesa={m} code={chosen} week={period.start} compact />
          </aside>
        </div>
      )}
      {rows.length > 0 ? <Ranking rows={rows} measure={measure} chosen={chosen} choose={choose} /> : null}
    </section>
  );
}

function Ranking({ rows, measure, chosen, choose }: { rows: readonly CountyValue[]; measure: Measure; chosen: number; choose: (c: number) => void }) {
  const digits = 1;
  const unit = measure === "yoy" ? "%" : "";
  const value = (r: CountyValue) => {
    const ci = measure === "yoy" ? r.cell.yoyCi : r.cell.indexCi;
    return (
      <>
        <Figure value={r.value} digits={digits} unit={unit} signed={measure === "yoy"} source={r.cell.release} /> <span className="muted">± <Figure value={ci} digits={marginDigits(ci)} source={r.cell.release} /></span>
      </>
    );
  };
  const button = (r: CountyValue) => (
    <button type="button" className="link-button" aria-pressed={r.code === chosen} onClick={() => { choose(r.code); }}>
      {r.name}
    </button>
  );
  const list = (title: string, items: readonly CountyValue[]) => (
    <div>
      <h3>{title}</h3>
      <ol className="econ-rank">{items.map((r) => <li key={r.code}>{button(r)} <span>{value(r)}</span></li>)}</ol>
    </div>
  );
  return (
    <FigureTabStops value={false}>
      <div className="econ-ranks">
        {list(measure === "yoy" ? "Highest change on a year ago" : "Highest index", rows.slice(0, TOP))}
        {list(measure === "yoy" ? "Lowest change on a year ago" : "Lowest index", rows.slice(-TOP).reverse())}
      </div>
      <p className="muted">Counties whose margins overlap cannot be told apart, so read close ranks as ties.</p>
      <LazyDetails summary="Table: every county">
        {() => (
          <div className="table-scroll" role="region" aria-label="Every county" tabIndex={0}>
            <table className="data-table data-table--compact">
              <caption className="visually-hidden">Every county, highest first</caption>
              <thead><tr><th scope="col">County</th><th scope="col" className="num">{measure === "yoy" ? "Change on a year ago" : "Index"}</th></tr></thead>
              <tbody>{rows.map((r) => <tr key={r.code}><th scope="row">{button(r)}</th><td className="num">{value(r)}</td></tr>)}</tbody>
            </table>
          </div>
        )}
      </LazyDetails>
    </FigureTabStops>
  );
}

/** Long tables are only built once opened. */
function LazyDetails({ summary, children }: { summary: string; children: () => ReactNode }) {
  const [open, setOpen] = useState(false);
  return (
    <details className="table-toggle" onToggle={(e) => { setOpen(e.currentTarget.open); }}>
      <summary>{summary}</summary>
      {open ? children() : null}
    </details>
  );
}

function CompareSection({ m, chosen, compare, names, onCompare }: { m: Mpesa; chosen: Series; compare: readonly (number | null)[]; names: readonly Series[]; onCompare: (c: (number | null)[]) => void }) {
  const codes = [chosen.county_code, ...compare];
  const slots = codes.map((c) => (c === null ? null : (seriesOf(m, c) ?? null)));
  const forecasts = useMpesaForecasts(codes);
  const events = useMpesaEvents();
  const found = forecasts.map((f) => f.data);
  const rows = compareRows(m, slots, found);
  const free = compare.indexOf(null);
  const shownEvents = (events.data?.events ?? []).filter((e) => codes.includes(KENYA) || e.county_codes.some((c) => codes.includes(c)));
  const failed = forecasts.some((f) => f.isError);
  return (
    <section aria-labelledby="econ-compare" className="block">
      <h2 id="econ-compare" className="section-title">Compare up to four places</h2>
      <div className="controls" role="group" aria-label="Places on the chart">
        <ul className="econ-slots" aria-label="Places shown">
          {slots.map((s, k) =>
            s ? (
              <li key={s.county_code} className="econ-slot">
                <span className="chart-legend__swatch chart-legend__swatch--solid" style={{ borderColor: `var(${SLOT_TOKENS[k] ?? "--cat-1"})` }} aria-hidden="true" />
                {s.county_name}
                {k > 0 ? <IconButton icon={XIcon} label={`Remove ${s.county_name}`} onClick={() => { onCompare(compare.map((c, j) => (j === k - 1 ? null : c))); }} /> : null}
              </li>
            ) : null,
          )}
        </ul>
        <div className="field">
          <label htmlFor="econ-add">Add a place</label>
          <select id="econ-add" value="" disabled={free < 0} onChange={(e) => { const code = Number(e.target.value); onCompare(compare.map((c, j) => (j === free ? code : c))); }}>
            <option value="" disabled>{free < 0 ? "Four places shown" : "Choose…"}</option>
            {codes.includes(KENYA) ? null : <option value={KENYA}>Kenya</option>}
            {names.filter((c) => !codes.includes(c.county_code)).map((c) => <option key={c.county_code} value={c.county_code}>{c.county_name}</option>)}
          </select>
        </div>
      </div>
      <CompareChart rows={rows} slots={slots} events={events.data?.events ?? []} />
      {shownEvents.length > 0 ? (
        <ul className="econ-events" aria-label="Injected events on the chart">
          {shownEvents.map((e) => (
            <li key={e.type}>
              <strong>{eventLabel(e.type)}</strong>, from the week of <time dateTime={e.start_week}>{formatDay(e.start_week)}</time>: {e.counties.join(", ")} <span className="muted">(injected in the synthetic data)</span>
            </li>
          ))}
        </ul>
      ) : null}
      {failed ? <p className="muted">The estimate for recent weeks could not be loaded, so the chart shows published weeks only.</p> : null}
      {found[0] ? <ForecastHonesty f={found[0]} /> : null}
      <LazyDetails summary="Table: every week on the chart">
        {() => <CompareTable m={m} slots={slots} forecasts={found} />}
      </LazyDetails>
    </section>
  );
}

/** The back-test in plain words, from the artefact's own figures: what beat what, and how well the range held. */
function ForecastHonesty({ f }: { f: Forecast }) {
  const SRC = "economic-forecast";
  const model = textAt(f.scorecard, "model") ?? "";
  const cov = numberAt(f.scorecard, "median", "selected_held_out", "coverage80");
  const aim = numberAt(f.settings, "interval");
  const mase = numberAt(f.scorecard, "median", "selected_held_out", "mase");
  const pct = numberAt(f.across_counties, "pct_counties_beating_baseline");
  const target = numberAt(f.target, "pct_counties_beating_baseline");
  const held = numberAt(f.across_counties, "pct_counties_selected_beating_baseline_held_out");
  return (
    <details className="table-toggle" open>
      <summary>How good is the estimate?</summary>
      <p>
        The dashed line for {f.county_name} uses the “{MODEL_LABEL[model] ?? model}” model.
        {mase !== null ? <> On past weeks it had not seen, its typical error was <Figure value={mase} digits={2} source={SRC} note="Mean absolute scaled error, median over held-out folds" /> times the usual change from one week to the next,</> : null}
        {cov !== null ? <> and its range held the published value <Figure value={cov * 100} unit="%" source={SRC} note="Median coverage of the interval over held-out folds" /> of the time{aim !== null ? <>, where <Figure value={aim * 100} unit="%" source={SRC} note="Nominal coverage of the interval" /> was the aim</> : null}.</> : null}
      </p>
      <p>
        {pct !== null ? <>Across the counties, the trend model beat the “same week last year” guess in <Figure value={pct} digits={1} unit="%" source={SRC} />{target !== null ? <> (target <Figure value={target} unit="%" source={SRC} />)</> : null}.</> : null}
        {held !== null ? <> But the model picked for each county beat that guess in only <Figure value={held} digits={1} unit="%" source={SRC} /> on weeks kept aside for testing, so treat the dashed line as a guide.</> : null}
      </p>
      <p className="muted" data-source={SRC}>{f.honesty_note.charAt(0).toUpperCase() + f.honesty_note.slice(1)}</p>
    </details>
  );
}

function CompareTable({ m, slots, forecasts }: { m: Mpesa; slots: readonly (Series | null)[]; forecasts: readonly (Forecast | undefined)[] }) {
  const shown = slots.flatMap((s, k) => (s ? [{ s, k }] : []));
  const ahead = forecasts[0]?.points ?? [];
  return (
    <FigureTabStops value={false}>
      <div className="table-scroll econ-scroll" role="region" aria-label="Index by week" tabIndex={0}>
        <table className="data-table data-table--compact">
          <caption className="visually-hidden">Index by week, newest first</caption>
          <thead><tr><th scope="col">Week</th><th scope="col">Status</th>{shown.map(({ s }) => <th scope="col" className="num" key={s.county_code}>{s.county_name}</th>)}</tr></thead>
          <tbody>
            {[...ahead].reverse().map((p) => (
              <tr key={p.week}>
                <th scope="row"><time dateTime={p.week}>{formatDay(p.week)}</time></th>
                <td>{p.kind === "nowcast" ? "Estimate" : "Forecast"}</td>
                {shown.map(({ s, k }) => {
                  const q = forecasts[k]?.points.find((x) => x.week === p.week);
                  return <td className="num" key={s.county_code}>{q ? <><Figure value={q.yhat} digits={1} source="economic-forecast" /> <span className="muted">(<Figure value={q.lo80} digits={1} source="economic-forecast" /> to <Figure value={q.hi80} digits={1} source="economic-forecast" />)</span></> : null}</td>;
                })}
              </tr>
            ))}
            {m.periods.map((p, i) => ({ p, i })).reverse().map(({ p, i }) => (
              <tr key={p.start}>
                <th scope="row"><time dateTime={p.start}>{formatDay(p.start)}</time></th>
                <td>Published</td>
                {shown.map(({ s }) => <td className="num" key={s.county_code}><Figure value={s.index_value[i] ?? null} digits={1} source={p.release_id} /> <span className="muted">± <Figure value={s.ci95_halfwidth} digits={marginDigits(s.ci95_halfwidth)} source={p.release_id} /></span></td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </FigureTabStops>
  );
}

function Breakdown({ code, name }: { code: number; name: string }) {
  const categories = useMpesaCategories(code);
  const bands = useMpesaBands(code);
  const events = useMpesaEvents();
  return (
    <>
      <section aria-labelledby="econ-categories" className="block">
        <h2 id="econ-categories" className="section-title">What people use M-PESA for: {name}</h2>
        <p>In a drought, merchant payments tend to fall while cash-out rises. That pattern says more than the total does.</p>
        <QueryView query={categories} what="the categories" loadingHeight={320}>{(d) => <CategoryPanels data={d} events={events.data?.events ?? []} />}</QueryView>
      </section>
      <section aria-labelledby="econ-bands" className="block">
        <h2 id="econ-bands" className="section-title">Small and large transactions: {name}</h2>
        <p>Share of each month’s transactions by size. These are counts of transactions, not shillings.</p>
        <QueryView query={bands} what="the transaction sizes" loadingHeight={320}>{(d) => <ValueBands data={d} />}</QueryView>
      </section>
    </>
  );
}

function Method({ m }: { m: Mpesa }) {
  const categories = useMpesaCategories(KENYA);
  const bands = useMpesaBands(KENYA);
  const ids = [m.periods.at(-1)?.release_id, categories.data?.periods.at(-1)?.release_id, bands.data?.periods.at(-1)?.release_id].filter((x): x is string => x !== undefined);
  return (
    <section aria-labelledby="econ-method" className="block">
      <h2 id="econ-method" className="section-title">Method and downloads</h2>
      <ul>
        <li>Counties are the finest level there is. Nothing here describes a person, a merchant, an agent or a sub-county.</li>
        <li>Each phone line counts for only a limited number of transactions, so the index understates heavy use and changes look smaller than they are.</li>
        <li>Random noise is added once, when a release is published. Every margin on this page comes from that noise.</li>
        <li>Category mixes and event effects in the synthetic data are assumptions, not findings about Kenya.</li>
        <li>Not to be used for credit scoring or lending decisions about individuals, for market trading, or to single out a business. <Link to="/trust#licence-title">See every prohibited use</Link></li>
      </ul>
      <div className="table-scroll" role="region" aria-label="Latest releases" tabIndex={0}>
        <table className="data-table">
          <caption>Latest release of each dataset</caption>
          <thead>
            <tr><th scope="col">Dataset</th><th scope="col">Release</th><th scope="col" className="num">Privacy budget (ε)</th><th scope="col" className="num">Most transactions counted per line</th><th scope="col" className="num">Margin of error on each count</th><th scope="col">Download</th></tr>
          </thead>
          <tbody>{ids.map((id) => <MethodRow key={id} id={id} />)}</tbody>
        </table>
      </div>
      <p>
        Every earlier week and month is in the catalogue: <Link to="/catalogue?dataset=mpesa_index_weekly">index</Link>, <Link to="/catalogue?dataset=mpesa_category_weekly">categories</Link>, <Link to="/catalogue?dataset=mpesa_bands_monthly">transaction sizes</Link>.
      </p>
    </section>
  );
}

function MethodRow({ id }: { id: string }) {
  const release = useRelease(id);
  const doc: Schemas["ReleaseDetail"]["manifest"] | undefined = release.data?.manifest;
  const file = (f: string) => `${API_BASE_URL}/api/v1/releases/${encodeURIComponent(id)}/download?format=${f}`;
  const cell = (key: string, digits: number) => { const v = numberAt(doc, key); return <td className="num">{v === null ? "…" : <Figure value={v} digits={digits} source={id} />}</td>; };
  return (
    <tr>
      <th scope="row">{datasetLabel(textAt(doc, "dataset") ?? "")}</th>
      <td><Link to={`/catalogue?id=${id}`}><code data-source={id}>{id}</code></Link></td>
      {cell("epsilon", 2)}
      {cell("contributions_bound", 0)}
      {cell("ci95_halfwidth", 0)}
      <td><a href={file("csv")} download>CSV</a> · <a href={file("parquet")} download>Parquet</a></td>
    </tr>
  );
}
