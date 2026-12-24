import { Link } from "react-router";

import { useAlerts, useCalibration, useMpesa, useNationalReport } from "../api/hooks";
import { Empty, ErrorState, Loading } from "../components/data/States";
import { Badge } from "../components/ds";
import { EconomicNotice } from "../components/economic/EconomicNotice";
import { isEconomicAlert } from "../content/economic";
import { cellAt, KENYA } from "../lib/economy";
import { Figure } from "../components/Figure";
import { nationalPeople, roundEstimate } from "../lib/calibration";
import { alertTypeLabel, formatDay } from "../lib/format";
import type { RouteDef } from "../routes";

export const PRIVACY_STEPS = [
  {
    title: "Merge small areas",
    body: "Areas with too few expected phone lines are combined with a neighbour before anything is counted, so no published number describes a handful of people.",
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

/** UX-01: three task cards a first-time visitor can start from. */
export const START_HERE = [
  { to: "/map", title: "Explore the map", body: "See which areas were busier or quieter in any week, and how sure the numbers are." },
  { to: "/ask", title: "Ask a question", body: "Type a question in plain words and get an answer with its source." },
  { to: "/twin?county=23&tab=site", title: "Plan a clinic", body: "Compare sites for a mobile clinic in Turkana, in normal times and in drought." },
] as const;

/** UX-01: why it is safe, in three plain lines (detail in "How privacy works" and on /trust). */
export const WHY_SAFE = [
  { title: "Noise is added once", body: "Every published number has random noise added once and never re-drawn, and shows its margin of error." },
  { title: "Small areas are combined", body: "Areas with too few phone lines are combined with others in their county, and very small counts are hidden." },
  { title: "Use is capped and logged", body: "A yearly privacy budget limits what can be published, and a signed log of every release can be checked by anyone." },
] as const;

export function Overview({ route }: { route: RouteDef }) {
  const report = useNationalReport();
  const calibration = useCalibration();
  const r = report.data;
  const mpesa = useMpesa();
  const eco = mpesa.data ? cellAt(mpesa.data, KENYA, mpesa.data.periods.length - 1) : null;
  const people = calibration.data ? nationalPeople(calibration.data) : null;

  return (
    <section className="page page--wide" aria-labelledby="page-title">
      <header className="hero">
        <h1 id="page-title" className="hero-title">{route.title}</h1>
        <p className="hero__value">
          Mosaic helps county planners, analysts and statisticians see how busy each area is, how phone lines move between counties and how the mobile network is doing, from published totals
          designed to protect individuals.
        </p>
        <p className="muted hero__note">Everything in this demo is synthetic: no real customer data is used.</p>
      </header>

      <section aria-labelledby="start-title" className="block block--tight">
        <h2 id="start-title" className="section-title section-title--first">
          Start here
        </h2>
        <ul className="start-cards">
          {START_HERE.map((c) => (
            <li key={c.to}>
              <Link to={c.to} className="start-card">
                <span className="start-card__title">{c.title}</span>
                <span className="start-card__body">{c.body}</span>
                <span className="start-card__cta" aria-hidden="true">
                  Start →
                </span>
              </Link>
            </li>
          ))}
        </ul>
      </section>

      <section aria-labelledby="safe-title" className="why-safe">
        <h2 id="safe-title" className="why-safe__title">
          Why it is safe
        </h2>
        <ul className="why-safe__list">
          {WHY_SAFE.map((w) => (
            <li key={w.title}>
              <strong>{w.title}.</strong> {w.body}
            </li>
          ))}
        </ul>
        <p className="why-safe__more">
          Risk is bounded, not zero, and we show the bound. <Link to="/trust">See how it is checked</Link>
        </p>
      </section>

      <h2 className="section-title">What Mosaic publishes</h2>
      {report.isError ? <ErrorState error={report.error} what="the latest figures" onRetry={() => void report.refetch()} /> : null}
      <div className="tiles">
        <Link to="/map" className="tile">
          <p className="tile__kicker">Mobility</p>
          <p className="tile__title">Where people are and how they move</p>
          {r ? (
            <p className="tile__figure">
              <Figure value={r.presence.total} source={r.presence.release_id} ci={[Math.max(0, r.presence.total - r.presence.total_ci95_halfwidth), r.presence.total + r.presence.total_ci95_halfwidth]} note="Scaled estimate: the DP count multiplied by the scale, and its margin too" />{" "}
              <span className="tile__unit">estimated phone lines seen at night, nationally (scaled estimate)</span>
            </p>
          ) : report.isPending ? (
            <Loading label="Loading…" />
          ) : null}
          {people !== null ? (
            <p className="tile__meta">
              ≈ <Figure value={roundEstimate(people) / 1_000_000} digits={1} unit=" million" source="calibration" note="Model estimate of residents, averaged over all published weeks; not a headcount" />{" "}
              <span className="tile__unit">people (model estimate)</span>
            </p>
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
          <p className="tile__title">How the network is doing</p>
          {r ? (
            <p className="tile__figure">
              <Figure value={r.network.mean_availability_pct} digits={1} unit="%" source={r.network.release_id} /> <span className="tile__unit">of the time sites were up, on average</span>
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
        <Link to="/economic" className="tile">
          <p className="tile__kicker">Economic</p>
          <p className="tile__title">How busy M-PESA is</p>
          {eco ? (
            <>
              <p className="tile__figure">
                <Figure value={eco.index} digits={1} source={eco.release} ci={[eco.index - eco.indexCi, eco.index + eco.indexCi]} /> <span className="tile__unit">national activity index</span>
              </p>
              {eco.yoy !== null ? (
                <p className="tile__meta">
                  <Figure value={eco.yoy} digits={1} unit="%" signed source={eco.release} /> <span className="tile__unit">on a year ago</span>
                </p>
              ) : null}
              <p className="tile__meta muted">
                Week of <time dateTime={eco.week}>{formatDay(eco.week)}</time>, published late on purpose
              </p>
            </>
          ) : mpesa.isPending ? (
            <Loading label="Loading…" />
          ) : (
            <p className="tile__meta muted">The latest index could not be loaded.</p>
          )}
          <span className="tile__cta">See economic signals</span>
          <EconomicNotice compact />
        </Link>
      </div>

      <h2 className="section-title">Latest alerts</h2>
      <p className="muted">An alert marks a week when an area, or a county’s M-PESA activity, was unusually far from what was expected.</p>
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
    <>
    <ul className="latest-alerts">
      {list.map((a) => (
        <li key={a.id}>
          <Link to={isEconomicAlert(a.type) ? `/forecasts?alert=${a.id}` : `/forecasts?alert=${a.id}&unit=${a.peak_unit}`}>
            <Badge tone="alert">{alertTypeLabel(a.type)}</Badge> {a.counties.join(", ")}, week of <time dateTime={a.peak_week}>{formatDay(a.peak_week)}</time>
          </Link>
        </li>
      ))}
    </ul>
    {list.some((a) => isEconomicAlert(a.type)) ? <EconomicNotice compact /> : null}
    </>
  );
}
