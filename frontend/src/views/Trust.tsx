import { useState } from "react";

import { useAudit, useBudget, useVerifyAudit } from "../api/hooks";
import { BudgetGauge } from "../components/data/BudgetGauge";
import { ErrorState, Loading, QueryView } from "../components/data/States";
import { Figure } from "../components/Figure";
import { datasetLabel, formatStamp } from "../lib/format";
import type { RouteDef } from "../routes";

const AUDIT_PAGE = 20;

export const PROHIBITED_USES = [
  "Law enforcement",
  "Protest or crowd monitoring",
  "Crowd control",
  "Tracking or singling out individuals",
  "Attempts to re-identify anyone",
  "Onward sale of releases",
];

export function Trust({ route }: { route: RouteDef }) {
  return (
    <section className="page page--wide" aria-labelledby="page-title">
      <h1 id="page-title">{route.title}</h1>
      <p className="lede">{route.summary}</p>
      <BudgetSection />
      <AuditSection />
      <Governance />
    </section>
  );
}

function BudgetSection() {
  const budget = useBudget();
  return (
    <section aria-labelledby="budget-title" className="block">
      <h2 id="budget-title">Privacy budget</h2>
      <QueryView query={budget} what="the privacy budget">
        {(b) => {
          const total = b.datasets.reduce((s, d) => s + d.annual_cap, 0);
          return (
            <>
              <p>
                Privacy unit: {b.privacy_unit}. Each dataset has an annual cap on ε under {b.composition} composition. Together the caps allow up to ε{" "}
                <Figure value={total} digits={0} source="ledger" note="Sum of the annual caps" /> per year for one synthetic SIM. These are demo settings chosen to show useful detail; real values
                would be set through the DPIA and the advisory board.
              </p>
              <div className="gauge-groups">
                {b.datasets.map((d) => (
                  <div key={d.dataset} className="gauge-group">
                    <h3>{datasetLabel(d.dataset)}</h3>
                    <p className="muted">
                      Annual cap ε <Figure value={d.annual_cap} digits={2} source="ledger" />
                    </p>
                    {d.years.map((y) => (
                      <BudgetGauge key={y.year} label={String(y.year)} spent={y.spent} cap={d.annual_cap} releases={y.releases} />
                    ))}
                  </div>
                ))}
              </div>
              {b.uncapped.length > 0 ? (
                <p className="muted">
                  Not differentially private, recorded with ε of zero:{" "}
                  {b.uncapped.map((u, i) => (
                    <span key={u.dataset}>
                      {i > 0 ? "; " : ""}
                      {datasetLabel(u.dataset)} (<Figure value={u.releases} source="ledger" /> {u.releases === 1 ? "release" : "releases"})
                    </span>
                  ))}
                  .
                </p>
              ) : null}
            </>
          );
        }}
      </QueryView>
    </section>
  );
}

function AuditSection() {
  const [offset, setOffset] = useState(0);
  const audit = useAudit(AUDIT_PAGE, offset);
  const verify = useVerifyAudit();

  return (
    <section aria-labelledby="audit-title" className="block">
      <h2 id="audit-title">Audit log</h2>
      <p>Every release and download is written to a hash-chained log signed with Ed25519. Anyone holding the public key can check that no entry was changed, removed or reordered.</p>
      <div className="verify">
        <button type="button" className="button button--primary" onClick={() => { verify.mutate(); }} disabled={verify.isPending}>
          {verify.isPending ? "Verifying…" : "Verify chain"}
        </button>
        <div aria-live="polite" className="verify__result">
          {verify.isError ? (
            <ErrorState error={verify.error} what="the verification result" />
          ) : verify.data ? (
            verify.data.ok ? (
              <p className="status status--good">
                <StatusIcon ok /> Chain verified: <Figure value={verify.data.checked} source="audit" /> entries checked, every hash and signature matches.
              </p>
            ) : (
              <p className="status status--critical">
                <StatusIcon ok={false} /> Chain broken at entry{" "}
                {verify.data.first_bad_seq === null ? "unknown" : <Figure value={verify.data.first_bad_seq} source="audit" />}.
              </p>
            )
          ) : null}
        </div>
      </div>

      {audit.isError ? (
        <ErrorState error={audit.error} what="the audit log" onRetry={() => void audit.refetch()} />
      ) : audit.isPending ? (
        <Loading label="Loading the audit log…" />
      ) : (
        <>
          <div className="table-scroll">
            <table className="data-table data-table--compact">
              <caption className="visually-hidden">Audit log entries</caption>
              <thead>
                <tr>
                  <th scope="col" className="num">
                    Entry
                  </th>
                  <th scope="col">Time</th>
                  <th scope="col">Event</th>
                  <th scope="col">Subject</th>
                  <th scope="col">Hash</th>
                </tr>
              </thead>
              <tbody>
                {audit.data.items.map((e) => (
                  <tr key={e.seq}>
                    <td className="num">
                      <Figure value={e.seq} source="audit" focusable={false} />
                    </td>
                    <td>
                      <time dateTime={e.ts}>{formatStamp(e.ts)}</time>
                    </td>
                    <td>{e.event}</td>
                    <td>
                      <code data-source="audit">{e.subject}</code>
                    </td>
                    <td>
                      <code className="hash" data-source="audit" title={e.hash}>
                        {e.hash.slice(0, 12)}…
                      </code>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <nav className="pager" aria-label="Audit log pages" data-source="audit">
            <button type="button" className="button button--quiet" disabled={offset === 0} onClick={() => { setOffset(Math.max(0, offset - AUDIT_PAGE)); }}>
              Earlier entries
            </button>
            <span>
              Entries <Figure value={offset} source="audit" focusable={false} /> to{" "}
              <Figure value={Math.min(offset + AUDIT_PAGE, audit.data.total) - 1} source="audit" focusable={false} /> of{" "}
              <Figure value={audit.data.total} source="audit" focusable={false} />
            </span>
            <button type="button" className="button button--quiet" disabled={offset + AUDIT_PAGE >= audit.data.total} onClick={() => { setOffset(offset + AUDIT_PAGE); }}>
              Later entries
            </button>
          </nav>
        </>
      )}
    </section>
  );
}

function StatusIcon({ ok }: { ok: boolean }) {
  return ok ? (
    <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true" focusable="false">
      <circle cx="8" cy="8" r="7" fill="none" stroke="currentColor" strokeWidth="1.5" />
      <path d="m5 8.2 2 2 4-4.4" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  ) : (
    <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true" focusable="false">
      <circle cx="8" cy="8" r="7" fill="none" stroke="currentColor" strokeWidth="1.5" />
      <path d="M5.5 5.5l5 5M10.5 5.5l-5 5" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
    </svg>
  );
}

function Governance() {
  return (
    <>
      <section aria-labelledby="dpia-title" className="block">
        <h2 id="dpia-title">Data protection impact assessment</h2>
        <p className="placeholder-note">Placeholder: this demo has no DPIA because it uses synthetic data only.</p>
        <p>
          A real launch would need one. Kenya's Data Protection Act requires a DPIA for high-risk processing, and the report is submitted before processing starts{" "}
          <cite data-source="F-08">[F-08]</cite>. The ODPC guidance notes on privacy-enhancing technologies <cite data-source="F-09">[F-09]</cite> and on artificial intelligence{" "}
          <cite data-source="F-10">[F-10]</cite> would be in its scope.
        </p>
      </section>
      <section aria-labelledby="licence-title" className="block">
        <h2 id="licence-title">Licence and prohibited uses</h2>
        <p>The licence for every release prohibits:</p>
        <ul className="prohibited">
          {PROHIBITED_USES.map((u) => (
            <li key={u}>{u}</li>
          ))}
        </ul>
      </section>
      <section aria-labelledby="redteam-title" className="block">
        <h2 id="redteam-title">Red-team summary</h2>
        <p>
          We attacked our own releases with an attacker who knows where every synthetic SIM except one was, and asks whether that one SIM
          was present. Against a single weekly release they barely beat a coin toss, exactly as far as differential privacy allows. Over a full year of weekly
          releases the same attacker does much better, because privacy loss adds up. That is why every dataset has an annual cap, and why these demo caps would
          need review through a DPIA. A leak scanner checks every published file for synthetic identifiers, coordinates finer than a unit's centre and
          day-level timestamps.
        </p>
        <p className="muted">Differentially private, with a documented privacy budget: risk is bounded, not zero.</p>
      </section>
    </>
  );
}
