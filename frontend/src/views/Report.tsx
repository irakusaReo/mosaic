import { PrinterIcon } from "lucide-react";

import { useNationalReport } from "../api/hooks";
import { QueryView } from "../components/data/States";
import { Button } from "../components/ds";
import { Figure } from "../components/Figure";
import { datasetLabel, formatDay, formatMonth, formatStamp } from "../lib/format";
import type { RouteDef } from "../routes";

/** 07 /report: a printable national summary built only from published releases. */
export function Report({ route }: { route: RouteDef }) {
  const report = useNationalReport();
  return (
    <article className="page report" aria-labelledby="page-title">
      <div className="report__actions no-print">
        <Button variant="primary" icon={PrinterIcon} onClick={() => { window.print(); }}>
          Print or save as PDF
        </Button>
      </div>
      <p className="eyebrow">Synthetic edition</p>
      <h1 id="page-title">{route.title}</h1>
      <p className="report__notice">Every figure in this report is synthetic demo data from differentially private releases. It describes no real person, place or customer.</p>
      <QueryView query={report} what="the national report">
        {(r) => {
          const counties = [...r.counties].sort((a, b) => b.presence - a.presence);
          return (
            <>
              <p className="muted">
                Built <time dateTime={r.meta.generated_at}>{formatStamp(r.meta.generated_at)}</time> from the latest releases.
              </p>

              <section className="report__section">
                <h2>Where phone lines are</h2>
                <p className="report__headline">
                  <Figure value={r.presence.total} source={r.presence.release_id} /> phone lines (synthetic) seen at night nationally in the week of{" "}
                  <time dateTime={r.presence.week_start}>{formatDay(r.presence.week_start)}</time>.
                </p>
                <table className="data-table data-table--compact">
                  <caption>Presence by county, largest first</caption>
                  <thead>
                    <tr>
                      <th scope="col">County</th>
                      <th scope="col" className="num">
                        Phone lines (synthetic)
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {counties.map((c) => (
                      <tr key={c.county_code}>
                        <td>{c.county_name}</td>
                        <td className="num">
                          <Figure value={c.presence} source={r.presence.release_id} focusable={false} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </section>

              <section className="report__section">
                <h2>Mobility</h2>
                <table className="data-table data-table--compact">
                  <caption>
                    Busiest county-to-county flows, <time dateTime={r.od_month}>{formatMonth(r.od_month)}</time>
                  </caption>
                  <thead>
                    <tr>
                      <th scope="col">From</th>
                      <th scope="col">To</th>
                      <th scope="col" className="num">
                        Moves
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {r.top_flows.map((f) => (
                      <tr key={`${String(f.origin_code)}-${String(f.dest_code)}`}>
                        <td>{f.origin_name}</td>
                        <td>{f.dest_name}</td>
                        <td className="num">
                          <Figure value={f.value} source="report" ci={[Math.max(0, f.value - f.ci95_halfwidth), f.value + f.ci95_halfwidth]} focusable={false} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </section>

              <section className="report__section">
                <h2>Connectivity</h2>
                <p>
                  Across <Figure value={r.network.units} source={r.network.release_id} /> areas in the week of{" "}
                  <time dateTime={r.network.week_start}>{formatDay(r.network.week_start)}</time>, mean network availability was{" "}
                  <Figure value={r.network.mean_availability_pct} digits={1} unit="%" source={r.network.release_id} /> and mean throughput{" "}
                  <Figure value={r.network.mean_throughput_mbps} digits={1} unit=" Mbps" source={r.network.release_id} />.
                </p>
              </section>

              <section className="report__section">
                <h2>Privacy budget</h2>
                <table className="data-table data-table--compact">
                  <caption>ε spent against each annual cap</caption>
                  <thead>
                    <tr>
                      <th scope="col">Dataset</th>
                      <th scope="col">Year</th>
                      <th scope="col" className="num">
                        Spent
                      </th>
                      <th scope="col" className="num">
                        Cap
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {r.budget.flatMap((d) =>
                      d.years.map((y) => (
                        <tr key={`${d.dataset}-${String(y.year)}`}>
                          <td>{datasetLabel(d.dataset)}</td>
                          <td>
                            <time dateTime={String(y.year)}>{String(y.year)}</time>
                          </td>
                          <td className="num">
                            <Figure value={y.spent} digits={2} source="ledger" focusable={false} />
                          </td>
                          <td className="num">
                            <Figure value={d.annual_cap} digits={2} source="ledger" focusable={false} />
                          </td>
                        </tr>
                      )),
                    )}
                  </tbody>
                </table>
              </section>

              <section className="report__section">
                <h2>Sources</h2>
                <ul className="sources">
                  {(r.meta.release_ids ?? []).map((id) => (
                    <li key={id}>
                      <code data-source={id}>{id}</code>
                    </li>
                  ))}
                </ul>
                <p className="muted">Boundaries: geoBoundaries gbOpen KEN ADM1/ADM2 (<span data-source="F-17">CC BY 4.0</span>) <cite data-source="F-17">[F-17]</cite>.</p>
              </section>
            </>
          );
        }}
      </QueryView>
    </article>
  );
}
