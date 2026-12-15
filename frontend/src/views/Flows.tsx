import { useMemo } from "react";
import { useSearchParams } from "react-router";

import { useAllReleases, useBboxes, useCounties, useOD, useRelease } from "../api/hooks";
import { SeqLegend } from "../components/data/Legend";
import { MatrixHeatmap } from "../components/data/MatrixHeatmap";
import { Empty, ErrorState, Loading, QueryView } from "../components/data/States";
import { Figure, FigureTabStops } from "../components/Figure";
import { FlowMap, type FlowArc } from "../components/map/FlowMap";
import { classify, quantileBreaks, SEQ_TOKENS } from "../lib/classes";
import { formatMonth } from "../lib/format";
import type { RouteDef } from "../routes";
import { PageHeader } from "../components/PageHeader";
import { Term } from "../components/Term";
import { unionBox } from "../components/map/useFitFocus";
import { PlacePicker } from "../components/place/PlacePicker";
import { countyFlows } from "../lib/countyFlows";
import { parsePlace, placePatch, type Place } from "../lib/places";

const WIDTHS = [1.5, 2.5, 3.5, 5, 6.5];
/** flows shown for one county, from the full matrix (a view choice, not a data tunable) */
const COUNTY_FLOWS = 10;

export function Flows({ route }: { route: RouteDef }) {
  const [params, setParams] = useSearchParams();
  const months = useAllReleases("od_monthly");
  const list = months.data ?? [];
  const wanted = params.get("month");
  const current = list.find((m) => m.period_start.slice(0, 7) === wanted) ?? list[list.length - 1];
  const month = current?.period_start.slice(0, 7) ?? "";
  const od = useOD(month);
  const manifest = useRelease(od.data?.release_id ?? "");
  const counties = useCounties();
  const bboxes = useBboxes();
  const countyList = useMemo(() => (counties.data?.features ?? []).map((f) => ({ code: f.properties.county_code, name: f.properties.county_name })), [counties.data]);
  const countyCodes = useMemo(() => (counties.data ? { counties: new Set(countyList.map((c) => c.code)), unitCounty: new Map<string, number>() } : null), [counties.data, countyList]);
  const place = parsePlace(params, countyCodes);
  const county = place.county;
  const countyName = countyList.find((c) => c.code === county)?.name ?? "";
  /** a new county pushes a history entry, so Back restores the previous one; the month replaces */
  const setPlace = (p: Place) => {
    if (p.county === county) return;
    const next = new URLSearchParams(params);
    const patch = placePatch({ county: p.county });
    if (patch.county === null) next.delete("county");
    else next.set("county", patch.county);
    setParams(next);
  };

  // ADR 0011: the API serves scaled estimates (value x N), so the manifest's threshold and margin scale too
  const scale = od.data?.meta.scale_n ?? NaN;
  const threshold = Number(manifest.data?.manifest["display_threshold"] ?? NaN) * scale;
  const ci95 = Number(manifest.data?.manifest["ci95_halfwidth"] ?? NaN) * scale;

  // with a county chosen: its busiest moves to and from every county, read from the same release's matrix
  const top = useMemo(() => {
    if (!od.data) return [];
    if (county === null) return od.data.top;
    if (Number.isFinite(threshold) && Number.isFinite(ci95)) return countyFlows(od.data.matrix, county, threshold, ci95, COUNTY_FLOWS);
    return od.data.top.filter((f) => f.origin_code === county || f.dest_code === county);
  }, [od.data, county, threshold, ci95]);
  const focusBox = useMemo(() => {
    if (!bboxes.data) return null;
    if (county === null) return bboxes.data.national;
    const codes = new Set([county, ...top.flatMap((f) => [f.origin_code, f.dest_code])]);
    return unionBox(bboxes.data.counties.filter((c) => codes.has(c.county_code)).map((c) => c.bbox));
  }, [bboxes.data, county, top]);
  const { arcs, breaks, byId } = useMemo(() => {
    const br = quantileBreaks(top.map((f) => f.value), SEQ_TOKENS.length);
    const list: FlowArc[] = top.map((f) => {
      const cls = classify(f.value, br);
      return { id: `${String(f.origin_code)}-${String(f.dest_code)}`, origin: f.origin_code, dest: f.dest_code, token: SEQ_TOKENS[cls] ?? "--seq-3", width: WIDTHS[cls] ?? 2 };
    });
    return { arcs: list, breaks: br, byId: new Map(top.map((f) => [`${String(f.origin_code)}-${String(f.dest_code)}`, f])) };
  }, [top]);

  return (
    <section className="page page--wide" aria-labelledby="page-title">
      <PageHeader route={route} />

      {months.isError ? (
        <ErrorState error={months.error} what="the list of months" onRetry={() => void months.refetch()} />
      ) : !current ? (
        <Loading label="Loading months…" />
      ) : (
        <>
          <div className="controls">
            {countyList.length > 0 ? <PlacePicker idPrefix="flows" counties={countyList} value={place} onChange={setPlace} /> : null}
            <div className="field">
              <label htmlFor="month">Month</label>
              <select id="month" data-source="catalogue" value={month} onChange={(e) => { const next = new URLSearchParams(params);
                next.set("month", e.target.value);
                setParams(next, { replace: true }); }}>
                {list.map((m) => (
                  <option key={m.release_id} value={m.period_start.slice(0, 7)}>
                    {formatMonth(m.period_start)}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <QueryView query={od} what="flows for this month" loadingHeight={480}>
            {(data) => (
              <>
                <h2>{county === null ? "Busiest flows" : `Busiest flows to and from ${countyName}`}</h2>
                <p className="muted">
                  The busiest <Term id="movement" /> in <time dateTime={data.month}>{formatMonth(data.month)}</time>
                  {county === null ? null : <> that start or end in {countyName}, from the table of all county pairs below</>}. Arcs bend to the right of their direction of travel.
                </p>
                {county !== null && top.length === 0 ? (
                  <Empty title={`No flows to show for ${countyName} this month`}>
                    Every move to or from {countyName} this month is too small to publish (hidden to protect privacy).
                  </Empty>
                ) : null}
                <div className="map-layout">
                  {counties.data ? (
                    <FlowMap
                      counties={counties.data}
                      arcs={arcs}
                      focus={{ county, bbox: focusBox }}
                      label={`Map of the busiest flows between counties in ${formatMonth(data.month)}${county === null ? "" : `, to and from ${countyName}`}`}
                      tooltip={(id) => {
                        const f = byId.get(id);
                        return f ? (
                          <div className="unit-detail unit-detail--tip">
                            <p className="unit-detail__name">
                              {f.origin_name} to {f.dest_name}
                            </p>
                            <Figure value={f.value} source={data.release_id} ci={[Math.max(0, f.value - f.ci95_halfwidth), f.value + f.ci95_halfwidth]} /> moves (estimated phone lines, scaled estimate)
                          </div>
                        ) : null;
                      }}
                    />
                  ) : counties.isError ? (
                    <ErrorState error={counties.error} what="county boundaries" onRetry={() => void counties.refetch()} />
                  ) : (
                    <Loading label="Loading the map…" height={480} />
                  )}
                  <aside className="map-side">
                    <SeqLegend breaks={breaks} source={data.release_id} title="Moves between counties this month (estimated phone lines, scaled estimate); wider arcs carry more" />
                    <p className="muted">
                      Source: <code data-source={data.release_id}>{data.release_id}</code>
                    </p>
                  </aside>
                </div>

                <details className="table-toggle">
                  <summary>Show the busiest flows as a table</summary>
                  <FigureTabStops value={false}>
                  <table className="data-table">
                    <caption className="visually-hidden">Busiest flows</caption>
                    <thead>
                      <tr>
                        <th scope="col">From</th>
                        <th scope="col">To</th>
                        <th scope="col" className="num">
                          Moves (with margin of error)
                        </th>
                      </tr>
                    </thead>
                    <tbody>
                      {top.map((f) => (
                        <tr key={`${String(f.origin_code)}-${String(f.dest_code)}`}>
                          <td>{f.origin_name}</td>
                          <td>{f.dest_name}</td>
                          <td className="num">
                            <Figure value={f.value} source={data.release_id} ci={[Math.max(0, f.value - f.ci95_halfwidth), f.value + f.ci95_halfwidth]} />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  </FigureTabStops>
                </details>

                <h2>All county pairs</h2>
                {Number.isFinite(threshold) && Number.isFinite(ci95) ? (
                  <MatrixHeatmap
                    names={data.matrix.names}
                    values={data.matrix.values}
                    releaseId={data.release_id}
                    threshold={threshold}
                    ci95={ci95}
                    caption={`Moves between every pair of counties, ${formatMonth(data.month)}`}
                  />
                ) : manifest.isError ? (
                  <ErrorState error={manifest.error} what="the release manifest" onRetry={() => void manifest.refetch()} />
                ) : (
                  <Loading label="Loading the matrix…" height={360} />
                )}
              </>
            )}
          </QueryView>
        </>
      )}
    </section>
  );
}
