import { useMemo } from "react";
import { useSearchParams } from "react-router";

import { useAllReleases, useCounties, useOD, useRelease } from "../api/hooks";
import { SeqLegend } from "../components/data/Legend";
import { MatrixHeatmap } from "../components/data/MatrixHeatmap";
import { ErrorState, Loading, QueryView } from "../components/data/States";
import { Figure, FigureTabStops } from "../components/Figure";
import { FlowMap, type FlowArc } from "../components/map/FlowMap";
import { classify, quantileBreaks, SEQ_TOKENS } from "../lib/classes";
import { formatMonth } from "../lib/format";
import type { RouteDef } from "../routes";
import { PageHeader } from "../components/PageHeader";
import { Term } from "../components/Term";

const WIDTHS = [1.5, 2.5, 3.5, 5, 6.5];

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

  // ADR 0011: the API serves scaled estimates (value x N), so the manifest's threshold and margin scale too
  const scale = od.data?.meta.scale_n ?? NaN;
  const threshold = Number(manifest.data?.manifest["display_threshold"] ?? NaN) * scale;
  const ci95 = Number(manifest.data?.manifest["ci95_halfwidth"] ?? NaN) * scale;

  const { arcs, breaks, byId } = useMemo(() => {
    const top = od.data?.top ?? [];
    const br = quantileBreaks(top.map((f) => f.value), SEQ_TOKENS.length);
    const list: FlowArc[] = top.map((f) => {
      const cls = classify(f.value, br);
      return { id: `${String(f.origin_code)}-${String(f.dest_code)}`, origin: f.origin_code, dest: f.dest_code, token: SEQ_TOKENS[cls] ?? "--seq-3", width: WIDTHS[cls] ?? 2 };
    });
    return { arcs: list, breaks: br, byId: new Map(top.map((f) => [`${String(f.origin_code)}-${String(f.dest_code)}`, f])) };
  }, [od.data]);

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
            <div className="field">
              <label htmlFor="month">Month</label>
              <select id="month" data-source="catalogue" value={month} onChange={(e) => { setParams({ month: e.target.value }, { replace: true }); }}>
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
                <h2>Busiest flows</h2>
                <p className="muted">
                  The busiest <Term id="movement" /> in <time dateTime={data.month}>{formatMonth(data.month)}</time>. Arcs bend to the right of their direction of travel.
                </p>
                <div className="map-layout">
                  {counties.data ? (
                    <FlowMap
                      counties={counties.data}
                      arcs={arcs}
                      label={`Map of the busiest flows between counties in ${formatMonth(data.month)}`}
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
                      {data.top.map((f) => (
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
