import { ChevronLeftIcon, ChevronRightIcon } from "lucide-react";
import { lazy, Suspense, useMemo, type ReactNode } from "react";
import { useSearchParams } from "react-router";

import type { Schemas } from "../api/client";
import { useAllReleases, useBboxes, useCalibration, useCounties, useMpesa, useNetwork, usePresence, useUnits } from "../api/hooks";
import { BiggestChanges } from "../components/map/BiggestChanges";
import type { Comparison } from "../lib/changes";
import { DivLegend, SeqLegend } from "../components/data/Legend";
import { Empty, ErrorState, Loading } from "../components/data/States";
import { IconButton } from "../components/ds";
import { Figure } from "../components/Figure";
import { classify, DIV_TOKENS, divergingBreaks, divergingClass, quantileBreaks, SEQ_TOKENS } from "../lib/classes";
import { formatDay, formatWeek } from "../lib/format";
import type { RouteDef } from "../routes";
import { PageHeader } from "../components/PageHeader";
import { PlacePicker } from "../components/place/PlacePicker";
import { countyNetwork, countyPresence } from "../lib/aggregate";
import { countyPeople, roundEstimate } from "../lib/calibration";
import { parsePlace, placePatch, type Place, type PlaceIndex } from "../lib/places";
import { Term } from "../components/Term";
import { EconomicFigures } from "../components/economic/EconomicFigures";
import { EconomicNotice } from "../components/economic/EconomicNotice";
import { choropleth, KENYA, parseMeasure, ranking, weekIndex, type Mpesa } from "../lib/economy";
import { MeasureSwitch } from "../components/economic/MeasureSwitch";

// MapLibre (about 1 MB) loads after the controls and legend, so the page reads at once on a phone.
const CountyMap = lazy(() => import("../components/map/CountyMap").then((m) => ({ default: m.CountyMap })));
const UnitMap = lazy(() => import("../components/map/UnitMap").then((m) => ({ default: m.UnitMap })));

export const LAYERS = [
  { id: "presence", label: "Presence", hint: "Estimated phone lines seen at night in each area" },
  { id: "change", label: "Change vs last week", hint: "Estimated phone lines this week against the week before" },
  { id: "availability", label: "Network availability", hint: "Share of time sites were up" },
  { id: "peak", label: "Peak load", hint: "Busiest-hour load against capacity" },
  { id: "economic", label: "Economic activity", hint: "M-PESA activity by county, published late on purpose" },
] as const;
export type LayerId = (typeof LAYERS)[number]["id"];

const NETWORK_NOTE = "Network KPI: describes network sites, not people, so no noise is added (ε = 0 in the ledger)";
const NAIROBI = 47; // default county for the ranking when All Kenya is chosen (Otieno's task)

type PresenceRow = Schemas["PresenceRow"];
type NetworkRow = Schemas["NetworkRow"];

const thresholdOf = (display: string) => (display.startsWith("<") ? Number(display.slice(1)) : undefined);
const isSuppressed = (r: PresenceRow) => r.display_value.startsWith("<");

/** `withCi={false}` where the ± half-width is printed next to the value, so the ± marker is not doubled. */
function PresenceFigure({ row, release, note, withCi = true }: { row: PresenceRow; release: string; note?: string; withCi?: boolean }) {
  const t = thresholdOf(row.display_value);
  return (
    <Figure
      value={isSuppressed(row) ? null : row.value}
      source={release}
      {...(isSuppressed(row) || !withCi ? {} : { ci: [Math.max(0, row.value - row.ci95_halfwidth), row.value + row.ci95_halfwidth] as [number, number] })}
      {...(t !== undefined ? { threshold: t } : {})}
      {...(note ? { note } : {})}
    />
  );
}

export function MapExplorer({ route }: { route: RouteDef }) {
  const [params, setParams] = useSearchParams();
  const layer: LayerId = LAYERS.some((l) => l.id === params.get("layer")) ? (params.get("layer") as LayerId) : "presence";
  const units = useUnits();
  const counties = useCounties();
  const weeks = useAllReleases("presence_weekly");

  const list = weeks.data ?? [];
  const wanted = params.get("week");
  const idx = Math.max(0, wanted ? list.findIndex((w) => w.period_start <= wanted && wanted <= w.period_end) : list.length - 1);
  const current = list[idx];
  const previous = idx > 0 ? list[idx - 1] : undefined;
  const bboxes = useBboxes();
  const calibration = useCalibration();
  const mpesa = useMpesa();
  const measure = parseMeasure(params.get("view"));

  const presence = usePresence(layer === "presence" || layer === "change" ? (current?.period_start ?? "") : "");
  const prevPresence = usePresence(layer === "change" ? (previous?.period_start ?? "") : "");
  const network = useNetwork(layer === "availability" || layer === "peak" ? (current?.period_start ?? "") : "");

  /** Week, layer and comparison replace the history entry; a new place pushes one, so Back restores the previous place. */
  const set = (patch: Record<string, string | null>, push = false) => {
    const next = new URLSearchParams(params);
    for (const [k, v] of Object.entries(patch)) {
      if (v === null) next.delete(k);
      else next.set(k, v);
    }
    setParams(next, { replace: !push });
  };

  const model = useMemo(() => layer === "economic" ? null : buildModel(layer, presence.data, prevPresence.data, network.data), [layer, presence.data, prevPresence.data, network.data]);
  const countyName = useMemo(() => new Map((counties.data?.features ?? []).map((f) => [f.properties.county_code, f.properties.county_name])), [counties.data]);
  const countyList = useMemo(() => [...countyName].map(([code, name]) => ({ code, name })).sort((a, b) => a.name.localeCompare(b.name)), [countyName]);
  const placeIndex = useMemo<PlaceIndex | null>(
    () =>
      units.data && counties.data
        ? { counties: new Set(counties.data.features.map((f) => f.properties.county_code)), unitCounty: new Map(units.data.features.map((f) => [f.properties.unit_id, f.properties.county_code])) }
        : null,
    [units.data, counties.data],
  );
  const place = parsePlace(params, placeIndex);
  const selected = place.unit;
  const setPlace = (p: Place) => {
    if (p.county === place.county && p.unit === place.unit) return;
    set(placePatch(p), true);
  };
  const pickUnit = (id: string) => {
    setPlace({ county: placeIndex?.unitCounty.get(id) ?? null, unit: id });
  };
  const unitProps = useMemo(() => (units.data ? units.data.features.map((f) => f.properties) : []), [units.data]);
  const focusBox = useMemo(() => {
    if (!bboxes.data) return null;
    if (place.unit) return bboxes.data.units.find((u) => u.unit_id === place.unit)?.bbox ?? null;
    if (place.county !== null) return bboxes.data.counties.find((c) => c.county_code === place.county)?.bbox ?? null;
    return bboxes.data.national;
  }, [bboxes.data, place.unit, place.county]);
  const rankCounty = place.county ?? NAIROBI;
  const comparison: Comparison = params.get("cmp") === "wow" ? "wow" : "4v4";

  /** County-level M-PESA figures, on every layer; a sub-county shows its county's figures and says so. */
  const economicPanel = place.county !== null && mpesa.data && current ? (
    <EconomicFigures
      mpesa={mpesa.data}
      code={place.county}
      week={current.period_start}
      heading={`M-PESA activity, ${countyName.get(place.county) ?? ""} county`}
      note={selected ? "This is the county’s figure. Economic releases are never published for a sub-county." : undefined}
    />
  ) : null;

  const active = layer === "change" ? presence : layer === "presence" ? presence : network;
  const activeError = active.isError ? active.error : layer === "change" && prevPresence.isError ? prevPresence.error : null;

  return (
    <section className="page page--wide" aria-labelledby="page-title">
      <PageHeader route={route} />

      {weeks.isError ? (
        <ErrorState error={weeks.error} what="the list of weeks" onRetry={() => void weeks.refetch()} />
      ) : !current ? (
        <Loading label="Loading weeks…" />
      ) : (
        <>
          {countyList.length > 0 ? (
            <div className="map-controls-place">
              <PlacePicker idPrefix="map" counties={countyList} units={unitProps} value={place} onChange={setPlace} />
            </div>
          ) : counties.isError ? (
            <ErrorState error={counties.error} what="the county list" onRetry={() => void counties.refetch()} />
          ) : null}
          <div className="controls" role="group" aria-label="Map controls">
            <fieldset className="segmented">
              <legend>Layer</legend>
              {LAYERS.map((l) => (
                <label key={l.id} className={l.id === layer ? "segmented__opt segmented__opt--on" : "segmented__opt"} title={l.hint}>
                  <input type="radio" name="layer" value={l.id} checked={l.id === layer} onChange={() => { set({ layer: l.id }); }} />
                  {l.label}
                </label>
              ))}
            </fieldset>
            <div className="week">
              <label htmlFor="week-slider" className="week__label">
                Week: <time dateTime={current.period_start}>{formatWeek(current.period_start, current.period_end)}</time>
              </label>
              <div className="week__row">
                <IconButton icon={ChevronLeftIcon} label="Previous week" className="ds-icon-button--outlined" disabled={idx === 0} onClick={() => { set({ week: list[idx - 1]?.period_start ?? null }); }} />
                <input
                  id="week-slider"
                  type="range"
                  min={0}
                  max={list.length - 1}
                  step={1}
                  value={idx}
                  aria-valuetext={`Week of ${formatDay(current.period_start)}`}
                  onChange={(e) => { set({ week: list[Number(e.target.value)]?.period_start ?? null }); }}
                />
                <IconButton icon={ChevronRightIcon} label="Next week" className="ds-icon-button--outlined" disabled={idx === list.length - 1} onClick={() => { set({ week: list[idx + 1]?.period_start ?? null }); }} />
              </div>
              <p className="week__ends muted">
                <time dateTime={list[0]?.period_start}>{formatDay(list[0]?.period_start ?? "")}</time> to{" "}
                <time dateTime={list[list.length - 1]?.period_start}>{formatDay(list[list.length - 1]?.period_start ?? "")}</time>
              </p>
            </div>
          </div>

          {layer === "economic" ? (
            <EconomicNotice />
          ) : null}
          {layer === "economic" ? (
            mpesa.isError ? (
              <ErrorState error={mpesa.error} what="the M-PESA activity index" onRetry={() => void mpesa.refetch()} />
            ) : counties.isError ? (
              <ErrorState error={counties.error} what="the county boundaries" onRetry={() => void counties.refetch()} />
            ) : !mpesa.data || !counties.data ? (
              <Loading label="Loading the map…" height={480} />
            ) : (
              <EconomicLayer
                mpesa={mpesa.data}
                counties={counties.data}
                week={current.period_start}
                measure={measure}
                onMeasure={(v) => { set({ view: v === "yoy" ? null : v }); }}
                county={place.county}
                bbox={place.county !== null ? (bboxes.data?.counties.find((c) => c.county_code === place.county)?.bbox ?? null) : (bboxes.data?.national ?? null)}
                onSelect={(code) => { setPlace({ county: code, unit: null }); }}
                panel={economicPanel}
              />
            )
          ) : units.isError ? (
            <ErrorState error={units.error} what="unit boundaries" onRetry={() => void units.refetch()} />
          ) : activeError ? (
            <ErrorState error={activeError} what="this layer" onRetry={() => void active.refetch()} />
          ) : layer === "change" && !previous ? (
            <Empty title="No earlier week to compare">Move the slider to a later week to see the change.</Empty>
          ) : !units.data || !model ? (
            <Loading label="Loading the map…" height={480} />
          ) : (
            <div className="map-layout">
              <Suspense fallback={<Loading label="Loading the map…" height={480} />}>
              <UnitMap
                units={units.data}
                tokens={model.tokens}
                selected={selected}
                onSelect={pickUnit}
                {...(counties.data ? { counties: counties.data } : {})}
                focus={{ county: place.county, unit: place.unit, bbox: focusBox }}
                tooltip={(id) => <UnitDetail model={model} unitId={id} compact />}
                label={`Map of areas coloured by ${LAYERS.find((l) => l.id === layer)?.label ?? layer}`}
              />
              </Suspense>
              <aside className="map-side">
                {model.legend}
                <section className="unit-pick" aria-labelledby="place-detail-title">
                  <h2 id="place-detail-title" className="unit-pick__title">
                    {selected ? "Area details" : place.county !== null ? "County details" : "Details"}
                  </h2>
                  {selected ? (
                    <UnitDetail model={model} unitId={selected} county={countyName} />
                  ) : place.county !== null ? (
                    <CountyDetail
                      layer={layer}
                      code={place.county}
                      name={countyName.get(place.county) ?? ""}
                      cur={presence.data}
                      prev={prevPresence.data}
                      net={network.data}
                      people={calibration.data ? countyPeople(calibration.data, place.county) : null}
                    />
                  ) : (
                    <p className="muted">Choose a county or area above, or click an area on the map.</p>
                  )}
                  {economicPanel}
                </section>
              </aside>
            </div>
          )}
          {list.length > 0 && countyList.length > 0 ? (
            <BiggestChanges
              weeks={list}
              index={idx}
              counties={countyList}
              county={rankCounty}
              {...(place.county === null ? { note: "Showing Nairobi. Choose a county at the top of the page to rank its areas." } : {})}
              comparison={comparison}
              onComparison={(c) => { set({ cmp: c === "wow" ? "wow" : null }); }}
              onPickUnit={pickUnit}
            />
          ) : null}
        </>
      )}
    </section>
  );
}

/** 07 "Economic activity" layer: county shapes only, with "Not published yet" for weeks inside the lag. */
function EconomicLayer({ mpesa, counties, week, measure, onMeasure, county, bbox, onSelect, panel }: {
  mpesa: Mpesa;
  counties: NonNullable<ReturnType<typeof useCounties>["data"]>;
  week: string;
  measure: ReturnType<typeof parseMeasure>;
  onMeasure: (m: ReturnType<typeof parseMeasure>) => void;
  county: number | null;
  bbox: readonly number[] | null;
  onSelect: (code: number) => void;
  panel: ReactNode;
}) {
  const i = weekIndex(mpesa, week);
  const rows = useMemo(() => (i < 0 ? [] : ranking(mpesa, i, measure)), [mpesa, i, measure]);
  const paint = useMemo(() => choropleth(rows, measure), [rows, measure]);
  const release = mpesa.periods[i]?.release_id ?? "synthetic";
  const lastWeek = mpesa.periods.at(-1)?.start ?? "";
  return (
    <>
      <div className="controls"><MeasureSwitch measure={measure} onChange={onMeasure} name="map-econ-view" /></div>
      {rows.length === 0 ? (
        i < 0 && week > lastWeek ? (
          <Empty title="Not published yet">
            Economic releases come out <Figure value={mpesa.lag_weeks} source="config" note="Publication lag" /> weeks late on purpose. The latest published week starts on <time dateTime={lastWeek}>{formatDay(lastWeek)}</time>.
          </Empty>
        ) : (
          <Empty title="No value for this week">The change on a year ago needs a release from a year earlier. Choose a later week, or show the index.</Empty>
        )
      ) : (
        <div className="map-layout">
          <Suspense fallback={<Loading label="Loading the map…" height={480} />}>
            <CountyMap
              counties={counties}
              tokens={paint.tokens}
              selected={county}
              onSelect={onSelect}
              bbox={bbox}
              label="Map of counties coloured by economic activity"
              tooltip={(code) => <EconomicFigures mpesa={mpesa} code={code} week={week} compact />}
            />
          </Suspense>
          <aside className="map-side">
            {paint.div ? (
              <DivLegend breaks={paint.div} source={release} title="M-PESA activity, change on a year ago (%)" merged={false} />
            ) : (
              <SeqLegend breaks={paint.seq ?? []} digits={1} source={release} title="M-PESA activity index" />
            )}
            <section className="unit-pick" aria-labelledby="place-detail-title">
              <h2 id="place-detail-title" className="unit-pick__title">{county !== null ? "County details" : "Details"}</h2>
              {panel ?? <EconomicFigures mpesa={mpesa} code={KENYA} week={week} compact />}
            </section>
          </aside>
        </div>
      )}
    </>
  );
}

type Model = {
  tokens: Record<string, string>;
  legend: ReactNode;
  detail: (unitId: string) => { name: string; county: number | null; merged: boolean | null; lines: { label: string; value: ReactNode }[]; release: string } | null;
};

function buildModel(layer: LayerId, cur?: Schemas["Presence"], prev?: Schemas["Presence"], net?: Schemas["Network"]): Model | null {
  if (layer === "presence") {
    if (!cur) return null;
    const rows = new Map(cur.rows.map((r) => [r.unit_id, r]));
    const shown = cur.rows.filter((r) => !isSuppressed(r));
    const breaks = quantileBreaks(shown.map((r) => r.value), SEQ_TOKENS.length);
    const tokens: Record<string, string> = {};
    for (const r of shown) tokens[r.unit_id] = SEQ_TOKENS[classify(r.value, breaks)] ?? "--seq-1";
    const t = cur.rows.map((r) => thresholdOf(r.display_value)).find((x) => x !== undefined) ?? 20;
    return {
      tokens,
      legend: <SeqLegend breaks={breaks} source={cur.release_id} title="Estimated phone lines seen at night (scaled estimate), per area" threshold={t} merged />,
      detail: (id) => {
        const r = rows.get(id);
        if (!r) return null;
        return {
          name: r.unit_name,
          county: r.county_code,
          merged: r.merged,
          release: cur.release_id,
          lines: [
            { label: "Estimated phone lines", value: <PresenceFigure row={r} release={cur.release_id} /> },
            { label: "Margin of error", value: <>± <Figure value={r.ci95_halfwidth} digits={0} source={cur.release_id} note="Half-width of the 95% interval from the added noise" /></> },
          ],
        };
      },
    };
  }
  if (layer === "change") {
    if (!cur || !prev) return null;
    const before = new Map(prev.rows.map((r) => [r.unit_id, r]));
    const change = new Map<string, number>();
    for (const r of cur.rows) {
      const p = before.get(r.unit_id);
      if (!p || isSuppressed(r) || isSuppressed(p) || p.value <= 0) continue;
      change.set(r.unit_id, ((r.value - p.value) / p.value) * 100);
    }
    const breaks = divergingBreaks([...change.values()]);
    const tokens: Record<string, string> = {};
    for (const [id, c] of change) tokens[id] = DIV_TOKENS[divergingClass(c, breaks)] ?? "--div-mid";
    const rows = new Map(cur.rows.map((r) => [r.unit_id, r]));
    return {
      tokens,
      legend: <DivLegend breaks={breaks} source={cur.release_id} title="Change in estimated phone lines against the week before (%)" />,
      detail: (id) => {
        const r = rows.get(id);
        if (!r) return null;
        const p = before.get(id);
        const c = change.get(id);
        return {
          name: r.unit_name,
          county: r.county_code,
          merged: r.merged,
          release: cur.release_id,
          lines: [
            { label: "Change", value: c === undefined ? <span className="muted">Not available</span> : <Figure value={c} digits={1} unit="%" signed source={cur.release_id} note={`Against ${prev.release_id}`} /> },
            { label: "This week", value: <><PresenceFigure row={r} release={cur.release_id} withCi={false} /> ± <Figure value={r.ci95_halfwidth} source={cur.release_id} note="Margin of error (95% confidence)" /></> },
            { label: "Week before", value: p ? <><PresenceFigure row={p} release={prev.release_id} withCi={false} /> ± <Figure value={p.ci95_halfwidth} source={prev.release_id} note="Margin of error (95% confidence)" /></> : <span className="muted">Not available</span> },
          ],
        };
      },
    };
  }
  if (!net) return null;
  const key: keyof NetworkRow = layer === "availability" ? "availability_pct" : "peak_load_pct";
  const digits = layer === "availability" ? 1 : 0;
  const rows = new Map(net.rows.map((r) => [r.unit_id, r]));
  const breaks = quantileBreaks(net.rows.map((r) => r[key]), SEQ_TOKENS.length);
  const tokens: Record<string, string> = {};
  for (const r of net.rows) tokens[r.unit_id] = SEQ_TOKENS[classify(r[key], breaks)] ?? "--seq-1";
  return {
    tokens,
    legend: <SeqLegend breaks={breaks} source={net.release_id} unit="%" digits={digits} title={layer === "availability" ? "Network availability (%)" : "Peak load (% of capacity)"} />,
    detail: (id) => {
      const r = rows.get(id);
      if (!r) return null;
      return {
        name: r.unit_name,
        county: null,
        merged: null,
        release: net.release_id,
        lines: [
          { label: layer === "availability" ? "Availability" : "Peak load", value: <Figure value={r[key]} digits={digits} unit="%" source={net.release_id} note={NETWORK_NOTE} /> },
          { label: "Sites", value: <Figure value={r.sites} source={net.release_id} note={NETWORK_NOTE} /> },
        ],
      };
    },
  };
}

function UnitDetail({ model, unitId, compact = false, county }: { model: Model; unitId: string; compact?: boolean; county?: ReadonlyMap<number, string> }) {
  const d = model.detail(unitId);
  if (!d) return <p className="muted">No value for this unit in this release.</p>;
  return (
    <div className={compact ? "unit-detail unit-detail--tip" : "unit-detail"}>
      <p className="unit-detail__name">
        {d.name}
        {county && d.county !== null && county.has(d.county) ? <span className="muted">, {county.get(d.county)}</span> : null}
      </p>
      <dl>
        {d.lines.map((l) => (
          <div key={l.label}>
            <dt>{l.label}</dt>
            <dd>{l.value}</dd>
          </div>
        ))}
        {d.merged !== null ? (
          <div>
            <dt>Combined area</dt>
            <dd>{d.merged ? "Yes: small areas combined to protect privacy" : "No"}</dd>
          </div>
        ) : null}
        <div>
          <dt>Release</dt>
          <dd>
            <code data-source={d.release}>{d.release}</code>
          </dd>
        </div>
      </dl>
    </div>
  );
}

/** County panel: the release summed over the county's areas (lib/aggregate.ts), with the people estimate where calibrated. */
function CountyDetail({
  layer,
  code,
  name,
  cur,
  prev,
  net,
  people,
}: {
  layer: LayerId;
  code: number;
  name: string;
  cur: Schemas["Presence"] | undefined;
  prev: Schemas["Presence"] | undefined;
  net: Schemas["Network"] | undefined;
  people: number | null;
}) {
  const lines: { label: string; value: ReactNode }[] = [];
  let release: string | null = null;
  let note: string | null = null;
  const SUM = "Sum of the county's published areas";
  const MARGIN = "Approx. 95% margin of error of the sum: each area's noise combined (normal approximation)";
  if ((layer === "presence" || layer === "change") && cur) {
    const now = countyPresence(cur.rows, code);
    release = cur.release_id;
    if (now) {
      lines.push({ label: layer === "change" ? "This week" : "Phone lines", value: <><Figure value={now.total} source={cur.release_id} note={SUM} /> <span className="muted">(approx. ± <Figure value={now.margin} digits={0} source={cur.release_id} note={MARGIN} />)</span></> });
      if (layer === "change" && prev) {
        const before = countyPresence(prev.rows, code);
        if (before) {
          lines.push({ label: "Week before", value: <><Figure value={before.total} source={prev.release_id} note={SUM} /> <span className="muted">(approx. ± <Figure value={before.margin} digits={0} source={prev.release_id} note={MARGIN} />)</span></> });
          if (before.total > 0) lines.unshift({ label: "Change", value: <Figure value={((now.total - before.total) / before.total) * 100} digits={1} unit="%" signed source={cur.release_id} note={`County totals, against ${prev.release_id}`} /> });
        }
      }
      lines.push({ label: "Areas", value: <Figure value={now.areas} source={cur.release_id} note="Areas with a published value this week" /> });
      if (now.hidden > 0) note = `${String(now.hidden)} small ${now.hidden === 1 ? "area is" : "areas are"} hidden this week to protect privacy and not counted.`;
    }
  } else if ((layer === "availability" || layer === "peak") && net) {
    const key = layer === "availability" ? "availability_pct" : "peak_load_pct";
    const agg = countyNetwork(net.rows, code, key);
    release = net.release_id;
    if (agg) {
      lines.push({ label: layer === "availability" ? "Availability" : "Peak load", value: <Figure value={agg.average} digits={layer === "availability" ? 1 : 0} unit="%" source={net.release_id} note={`Average over the county's sites. ${NETWORK_NOTE}`} /> });
      lines.push({ label: "Sites", value: <Figure value={agg.sites} source={net.release_id} note={NETWORK_NOTE} /> });
    }
  }
  return (
    <div className="unit-detail">
      <p className="unit-detail__name">{name}</p>
      {lines.length === 0 ? <p className="muted">No value for this county in this release.</p> : null}
      <dl>
        {lines.map((l) => (
          <div key={l.label}>
            <dt>{l.label}</dt>
            <dd>{l.value}</dd>
          </div>
        ))}
        {people !== null ? (
          <div>
            <dt>Residents</dt>
            <dd>
              ≈ <Figure value={roundEstimate(people)} source="calibration" note="Model estimate of residents, averaged over all published weeks; not a headcount" /> <Term id="peopleEstimate" />
            </dd>
          </div>
        ) : null}
        {release ? (
          <div>
            <dt>Release</dt>
            <dd>
              <code data-source={release}>{release}</code>
            </dd>
          </div>
        ) : null}
      </dl>
      {note ? <p className="muted">{note}</p> : null}
    </div>
  );
}
