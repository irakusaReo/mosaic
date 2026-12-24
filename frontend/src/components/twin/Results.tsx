import { useMemo, useState } from "react";

import type { Schemas } from "../../api/client";
import { Figure } from "../Figure";
import { BandBar, BandFigures, SCENARIO_SOURCE, type Band } from "./BandBar";
import { DisplacementEconomy, SurgeEconomy } from "./Economic";
import { EconomicNotice } from "../economic/EconomicNotice";
import { Badge } from "../ds";

type Facility = Schemas["FacilityResult"];
const COND_TOKEN = { normal: "--seq-3", drought: "--div-pos-2" } as const;
const p95 = (b: Band) => b.p95 ?? 0;

/** Site placement: one row per site, normal and drought side by side when both have run. */
export function FacilityTable({ normal, drought, condition }: { normal?: Facility | undefined; drought?: Facility | undefined; condition: "normal" | "drought" }) {
  const shown = condition === "drought" ? (drought ?? normal) : (normal ?? drought);
  if (!shown) return null;
  const max = Math.max(1, ...[normal, drought].flatMap((r) => (r ? r.sites.map((s) => p95(s.population)) : [])));
  const best = shown.best_site;
  return (
    <div className="table-scroll">
      <table className="data-table twin-table" aria-describedby="facility-caption">
        <caption id="facility-caption" className="visually-hidden">
          People within the radius of each site, middle value and likely range (5th to 95th percentile) over repeated runs
        </caption>
        <thead>
          <tr>
            <th scope="col">Site</th>
            {normal ? <th scope="col">Normal conditions</th> : null}
            {drought ? <th scope="col">Drought conditions</th> : null}
            <th scope="col">Extra people reached by this site ({shown.condition})</th>
            <th scope="col">M-PESA activity nearby ({shown.condition})</th>
          </tr>
        </thead>
        <tbody>
          {shown.sites.map((s) => {
            const n = normal?.sites.find((x) => x.site === s.site);
            const d = drought?.sites.find((x) => x.site === s.site);
            const isBest = best === s.site;
            return (
              <tr key={s.site} className={isBest ? "twin-table__best" : undefined} data-site={s.site}>
                <th scope="row">
                  <span data-source="your pin">
                    Site {s.site}
                    <span className="muted twin-table__coords"> {s.point.lat.toFixed(3)}, {s.point.lon.toFixed(3)}</span>
                  </span>
                  {isBest ? <span className="twin-table__badge"><Badge tone="good">Best site</Badge></span> : null}
                </th>
                {normal ? (
                  <td>
                    {n ? <BandFigures band={n.population} /> : null}
                    {n ? <BandBar band={n.population} max={max} token={COND_TOKEN.normal} /> : null}
                  </td>
                ) : null}
                {drought ? (
                  <td>
                    {d ? <BandFigures band={d.population} /> : null}
                    {d ? <BandBar band={d.population} max={max} token={COND_TOKEN.drought} /> : null}
                  </td>
                ) : null}
                <td>
                  <BandFigures band={s.marginal_gain} />
                </td>
                <td data-testid="activity-index">
                  <BandFigures band={s.activity_index} />
                </td>
              </tr>
            );
          })}
        </tbody>
        <tfoot>
          <tr>
            <th scope="row">All sites together</th>
            {normal ? <td><BandFigures band={normal.combined} /></td> : null}
            {drought ? <td><BandFigures band={drought.combined} /></td> : null}
            <td />
            <td />
          </tr>
        </tfoot>
      </table>
      <p className="chart-legend">
        <span><span className="chart-legend__swatch chart-legend__swatch--band" style={{ background: `var(${COND_TOKEN.normal})` }} /> Normal</span>
        <span><span className="chart-legend__swatch chart-legend__swatch--band" style={{ background: `var(${COND_TOKEN.drought})` }} /> Drought</span>
        <span className="muted">Bar: 5th to 95th percentile; tick: median.</span>
      </p>
      <p className="muted">
        M-PESA activity nearby is an index: <span data-source="scenario">100</span> is an average sub-county of this county. It is modelled from the county’s published total and where people are, not measured at the site.
      </p>
      <EconomicNotice compact />
    </div>
  );
}

type Displacement = Schemas["DisplacementResult"];

/** Displacement: ranked destinations for the chosen week, with a week scrubber. */
export function DisplacementResults({ result }: { result: Displacement }) {
  const [week, setWeek] = useState(1);
  const w = result.weeks[week - 1] ?? result.weeks[0];
  const max = useMemo(() => Math.max(1, ...result.weeks.flatMap((x) => x.destinations.map(p95))), [result]);
  if (!w) return null;
  return (
    <div>
      <div className="week">
        <label htmlFor="disp-week" className="week__label">
          Week after the {result.displacement_type}: <span data-source="scenario">{week}</span>
        </label>
        <div className="week__row">
          <input id="disp-week" type="range" min={1} max={result.weeks.length} value={week} onChange={(e) => { setWeek(Number(e.target.value)); }} />
        </div>
      </div>
      {w.destinations.length === 0 ? (
        <p className="muted">Every destination this week is below minimum population.</p>
      ) : (
        <ol className="ranked">
          {w.destinations.map((d) => (
            <li key={d.destination} className="ranked__row">
              <span className="ranked__name">
                {d.name}
                <span className="muted"> {d.kind === "county" ? "(another county)" : "(unit in this county)"}</span>
              </span>
              <BandFigures band={d} />
              <BandBar band={d} max={max} />
            </li>
          ))}
        </ol>
      )}
      <p className="muted">
        {w.suppressed_destinations > 0 ? (
          <>
            Destinations below minimum population: <span data-source="scenario">{w.suppressed_destinations}</span>
            {w.suppressed_p50 !== null ? (
              <>
                , together <Figure value={w.suppressed_p50} source={SCENARIO_SOURCE} /> people
              </>
            ) : null}
            .
          </>
        ) : (
          "No destination is suppressed this week."
        )}
      </p>
      <DisplacementEconomy result={result} />
    </div>
  );
}

type Surge = Schemas["SurgeResult"];

export function SurgeResults({ result }: { result: Surge }) {
  const rows = [...result.units].sort((a, b) => (b.peak.p50 ?? -1) - (a.peak.p50 ?? -1));
  const max = Math.max(1, ...rows.map((r) => p95(r.peak)));
  return (
    <div>
      <ol className="ranked">
        {rows.map((u) => (
          <li key={u.unit_id} className="ranked__row">
            <span className="ranked__name">{u.unit_name}</span>
            <span>
              Peak <BandFigures band={u.peak} />
              <span className="muted"> · usual peak </span>
              <BandFigures band={u.baseline_peak} />
            </span>
            <BandBar band={u.peak} max={max} />
          </li>
        ))}
      </ol>
      <p className="muted">
        Visitors come from:{" "}
        {result.origins.map((o, i) => (
          <span key={o.county_code}>
            {i > 0 ? ", " : ""}
            {o.county_name} <Figure value={o.share * 100} source={SCENARIO_SOURCE} unit="%" />
          </span>
        ))}
        .
      </p>
      <SurgeEconomy result={result} />
    </div>
  );
}

type Road = Schemas["RoadResult"];

export function RoadResults({ result, names }: { result: Road; names: { a: string; b: string } }) {
  const flows = [
    { key: "a_to_b", label: `${names.a} to ${names.b}`, pair: result.flows.a_to_b },
    { key: "b_to_a", label: `${names.b} to ${names.a}`, pair: result.flows.b_to_a },
  ];
  const fmax = Math.max(1, ...flows.flatMap((f) => [p95(f.pair.baseline), p95(f.pair.scenario)]));
  const changes = result.units.filter((u) => !u.suppressed).sort((a, b) => Math.abs(b.change.p50 ?? 0) - Math.abs(a.change.p50 ?? 0));
  const cmax = Math.max(1, ...changes.map((u) => Math.max(Math.abs(u.change.p5 ?? 0), Math.abs(u.change.p95 ?? 0))));
  return (
    <div>
      <h3 className="section-title">Flows between the two units</h3>
      <p className="muted">Counted as {result.flows.unit}.</p>
      <ol className="ranked">
        {flows.map((f) => (
          <li key={f.key} className="ranked__row">
            <span className="ranked__name">{f.label}</span>
            <span>
              Now <BandFigures band={f.pair.baseline} />
              <span className="muted"> · with the road </span>
              <BandFigures band={f.pair.scenario} />
            </span>
            <span>
              <BandBar band={f.pair.baseline} max={fmax} token="--seq-2" />
              <BandBar band={f.pair.scenario} max={fmax} token="--seq-4" />
            </span>
          </li>
        ))}
      </ol>
      <h3 className="section-title">Change in unit population after the horizon</h3>
      <ol className="ranked">
        {changes.map((u) => (
          <li key={u.unit_id} className="ranked__row">
            <span className="ranked__name">{u.unit_name}</span>
            <BandFigures band={u.change} signed />
            <BandBar band={u.change} min={-cmax} max={cmax} token="--seq-4" />
          </li>
        ))}
      </ol>
    </div>
  );
}

type Network = Schemas["NetworkResult"];

export function NetworkResults({ result }: { result: Network }) {
  const rows = result.units_over_threshold;
  const max = Math.max(100, ...rows.map((r) => p95(r.band)));
  if (rows.length === 0) {
    return (
      <p className="muted">
        No unit is projected above <Figure value={result.threshold_pct} source={SCENARIO_SOURCE} unit="%" /> peak load.
      </p>
    );
  }
  return (
    <div>
      <p className="muted">
        Units projected above <Figure value={result.threshold_pct} source={SCENARIO_SOURCE} unit="%" /> peak load, highest first.
      </p>
      <ol className="ranked">
        {rows.map((u) => (
          <li key={u.unit_id} className="ranked__row">
            <span className="ranked__name">{u.unit_name}</span>
            <span>
              <BandFigures band={u.band} unit="%" digits={1} />
              <span className="muted"> · now </span>
              <Figure value={u.current_peak_load_pct} source={result.release_ids.at(-1) ?? SCENARIO_SOURCE} unit="%" digits={1} />
            </span>
            <BandBar band={u.band} max={max} token="--status-serious" />
          </li>
        ))}
      </ol>
    </div>
  );
}
