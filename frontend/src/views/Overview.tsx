import { Link } from "react-router";

import { useAlerts, useNationalReport } from "../api/hooks";
import { Empty, ErrorState, Loading } from "../components/data/States";
import { Figure } from "../components/Figure";
import { formatDay } from "../lib/format";
import type { RouteDef } from "../routes";
import { LockIcon } from "../components/LockIcon";

export const PRIVACY_STEPS = [
  {
    title: "Merge small areas",
    body: "Units with too few expected SIMs are merged with a neighbour before anything is counted, so no published cell describes a handful of people.",
  },
  {
    title: "Add noise once",
    body: "Each weekly or monthly table gets calibrated random noise when it is published, and is never re-drawn. The margin of error is printed next to every number.",
  },
  {
    title: "Spend a documented budget",
    body: "Every release is charged to a privacy budget with an annual cap per dataset. When a cap is reached, publishing stops for the year.",
  },
  {
    title: "Publish, sign and audit",
    body: "Releases are published once and licensed with prohibited uses. There is no query API, and a signed audit log records every release and download.",
  },
];

export function Overview({ route }: { route: RouteDef }) {
  const report = useNationalReport();
  const r = report.data;

  return (
    <section className="page page--wide" aria-labelledby="page-title">
      <h1 id="page-title">{route.title}</h1>
      <p className="lede">
        Mosaic publishes differentially private releases on where people are, how they move between counties and how the network performs. This demo runs entirely on synthetic data.
      </p>

      <h2 className="section-title">Products</h2>
      {report.isError ? <ErrorState error={report.error} what="the latest figures" onRetry={() => void report.refetch()} /> : null}
      <div className="tiles">
        <Link to="/map" className="tile">
          <p className="tile__kicker">Mobility</p>
          <p className="tile__title">Presence and flows</p>
          {r ? (
            <p className="tile__figure">
              <Figure value={r.presence.total} source={r.presence.release_id} /> <span className="tile__unit">synthetic SIMs present nationally</span>
            </p>
          ) : report.isPending ? (
            <Loading label="Loading…" />
          ) : null}
          {r ? (
            <p className="tile__meta muted">
              Week of <time dateTime={r.presence.week_start}>{formatDay(r.presence.week_start)}</time>
            </p>
          ) : null}
          <span className="tile__cta">Open the map</span>
        </Link>
        <Link to="/map?layer=availability" className="tile">
          <p className="tile__kicker">Network</p>
          <p className="tile__title">Availability and load</p>
          {r ? (
            <p className="tile__figure">
              <Figure value={r.network.mean_availability_pct} digits={1} unit="%" source={r.network.release_id} /> <span className="tile__unit">mean availability</span>
            </p>
          ) : report.isPending ? (
            <Loading label="Loading…" />
          ) : null}
          {r ? (
            <p className="tile__meta muted">
              Week of <time dateTime={r.network.week_start}>{formatDay(r.network.week_start)}</time>
            </p>
          ) : null}
          <span className="tile__cta">See network layers</span>
        </Link>
        <Link to="/economic" className="tile tile--restricted">
          <p className="tile__kicker">Economic</p>
          <p className="tile__title">
            <LockIcon /> Restricted
          </p>
          <p className="tile__meta">M-PESA activity signals are restricted in this demo.</p>
          <span className="tile__cta">Why it is restricted</span>
        </Link>
      </div>

      <h2 className="section-title">Latest alerts</h2>
      <LatestAlerts />

      <section aria-labelledby="privacy-title" className="block">
        <h2 id="privacy-title" className="section-title">
          How privacy works
        </h2>
        <ol className="privacy-steps">
          {PRIVACY_STEPS.map((s, i) => (
            <li key={s.title} className="privacy-step">
              <span className="privacy-step__n" aria-hidden="true">
                <StepIcon index={i} />
              </span>
              <h3>{s.title}</h3>
              <p>{s.body}</p>
            </li>
          ))}
        </ol>
        <p className="privacy-note">
          Differentially private, with a documented privacy budget: risk is bounded, not zero, and we show the bound. <Link to="/trust">See the budget and audit log</Link>.
        </p>
      </section>
    </section>
  );
}

function StepIcon({ index }: { index: number }) {
  const common = { fill: "none", stroke: "currentColor", strokeWidth: 1.75, strokeLinecap: "round" as const, strokeLinejoin: "round" as const };
  const paths = [
    <g key="merge" {...common}>
      <rect x="3" y="5" width="8" height="8" rx="1.5" />
      <rect x="13" y="11" width="8" height="8" rx="1.5" />
      <path d="M11 9h3a2 2 0 0 1 2 2" />
    </g>,
    <g key="noise" {...common}>
      <path d="M3 15c2-6 3 4 5-2s3 5 5-1 3 3 4 0 2-2 4-1" />
    </g>,
    <g key="budget" {...common}>
      <rect x="3" y="9" width="18" height="6" rx="3" />
      <path d="M6 12h7" />
    </g>,
    <g key="audit" {...common}>
      <path d="M12 3 5 6v5c0 4.5 3 8 7 10 4-2 7-5.5 7-10V6l-7-3Z" />
      <path d="m9 12 2 2 4-4" />
    </g>,
  ];
  return (
    <svg viewBox="0 0 24 24" width="28" height="28" aria-hidden="true" focusable="false">
      {paths[index]}
    </svg>
  );
}

/** 07 Overview: the three newest alerts, each linking to the feed on /forecasts. */
function LatestAlerts() {
  const alerts = useAlerts();
  if (alerts.isError) return <ErrorState error={alerts.error} what="the alerts" onRetry={() => void alerts.refetch()} />;
  if (alerts.isPending) return <Loading label="Loading alerts…" />;
  const list = [...alerts.data.alerts].sort((a, b) => b.peak_week.localeCompare(a.peak_week)).slice(0, 3);
  if (list.length === 0) return <Empty title="No alerts">No week stood out from its forecast.</Empty>;
  return (
    <ul className="latest-alerts">
      {list.map((a) => (
        <li key={a.id}>
          <Link to={`/forecasts?alert=${a.id}&unit=${a.peak_unit}`}>
            <span className="badge">{a.type}</span> {a.counties.join(", ")}, week of <time dateTime={a.peak_week}>{formatDay(a.peak_week)}</time>
          </Link>
        </li>
      ))}
    </ul>
  );
}
