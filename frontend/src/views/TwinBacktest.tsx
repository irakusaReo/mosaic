import { Link } from "react-router";

import { useTwinBacktest, useTwinEconomic } from "../api/hooks";
import { QueryView } from "../components/data/States";
import { Figure } from "../components/Figure";
import { BandBar } from "../components/twin/BandBar";
import { EconomicBacktest } from "../components/twin/Economic";
import type { RouteDef } from "../routes";
import { PageHeader } from "../components/PageHeader";

const SRC = "twin-backtest";

/** 05 §5: the drought back-test of the county twin, with its shortfall and hypothesis. */
export function TwinBacktest({ route }: { route: RouteDef }) {
  const bt = useTwinBacktest();
  const economic = useTwinEconomic();
  return (
    <section className="page page--wide" aria-labelledby="page-title">
      <p>
        <Link to="/twin">Back to Twin Studio</Link>
      </p>
      <PageHeader route={route} />
      <QueryView query={bt} what="the back-test">
        {(b) => {
          const lim = Math.max(0.05, ...b.units.flatMap((u) => [Math.abs(u.observed_change), Math.abs(u.simulated_change.p5 ?? 0), Math.abs(u.simulated_change.p95 ?? 0)]));
          return (
            <>
              <div className="tiles">
                <div className="tile">
                  <p className="tile__kicker">Rank agreement (Spearman rho)</p>
                  <p className="tile__figure">
                    <Figure value={b.spearman_rho} source={SRC} digits={2} />
                  </p>
                  <p className="muted">
                    Target <Figure value={b.targets.spearman_rho ?? null} source={SRC} digits={1} /> or more
                  </p>
                </div>
                <div className="tile">
                  <p className="tile__kicker">Units inside their simulated band</p>
                  <p className="tile__figure">
                    <Figure value={b.coverage * 100} source={SRC} unit="%" />
                  </p>
                  <p className="muted">
                    Target <Figure value={(b.targets.coverage ?? 0) * 100} source={SRC} unit="%" /> or more
                  </p>
                </div>
              </div>
              <p className={b.met ? "status status--good" : "status status--critical"}>{b.met ? "Targets met." : "Targets not met. Nothing was tuned on the test window."}</p>
              {b.shortfall.length ? (
                <ul>
                  {b.shortfall.map((s) => (
                    <li key={s} data-source={SRC}>{s}</li>
                  ))}
                </ul>
              ) : null}
              {b.hypothesis ? (
                <div className="ds-card">
                  <h2 className="ds-card__title">Hypothesis</h2>
                  <p>{b.hypothesis}</p>
                </div>
              ) : null}
              <h2 className="section-title">How it was run</h2>
              <p data-source={SRC}>
                Calibrated on releases ending before <time dateTime={b.calibration_cutoff}>{b.calibration_cutoff}</time> (from the {b.drought_window_source === "alerts" ? "detected drought alert" : "configured drought start"}), then
                the displacement scenario ran over the configured drought window. {b.method}
              </p>
              <h2 className="section-title">Units</h2>
              <div className="table-scroll">
                <table className="data-table data-table--compact">
                  <thead>
                    <tr>
                      <th scope="col">County</th>
                      <th scope="col">Unit</th>
                      <th scope="col">Observed change</th>
                      <th scope="col">Simulated median and band</th>
                      <th scope="col">Band</th>
                      <th scope="col">Inside</th>
                    </tr>
                  </thead>
                  <tbody>
                    {b.units.map((u) => (
                      <tr key={u.unit_id}>
                        <td>{u.county_name}</td>
                        <td>{u.unit_name}</td>
                        <td>
                          <Figure value={u.observed_change * 100} source={SRC} unit="%" signed digits={1} />
                        </td>
                        <td>
                          <Figure value={(u.simulated_change.p50 ?? 0) * 100} source={SRC} unit="%" signed digits={1} />{" "}
                          <span className="muted">
                            (<Figure value={(u.simulated_change.p5 ?? 0) * 100} source={SRC} unit="%" signed digits={1} /> to{" "}
                            <Figure value={(u.simulated_change.p95 ?? 0) * 100} source={SRC} unit="%" signed digits={1} />)
                          </span>
                        </td>
                        <td className="twin-bt-bar">
                          <BandBar band={u.simulated_change} min={-lim} max={lim} />
                        </td>
                        <td>{u.inside_band ? "Yes" : "No"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          );
        }}
      </QueryView>
      <QueryView query={economic} what="the economic back-test">{(d) => <EconomicBacktest doc={d} />}</QueryView>
    </section>
  );
}
