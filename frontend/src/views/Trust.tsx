import { useState } from "react";

import { useAudit, useBudget, useVerifyAudit } from "../api/hooks";
import { BudgetGauge } from "../components/data/BudgetGauge";
import { ErrorState, Loading, QueryView } from "../components/data/States";
import { Figure } from "../components/Figure";
import { datasetLabel, formatStamp } from "../lib/format";
import type { RouteDef } from "../routes";
import { PageHeader } from "../components/PageHeader";
import { Term } from "../components/Term";
import { yearTotal } from "../lib/budget";
import { Button } from "../components/ds";

const AUDIT_PAGE = 20;

export const PROHIBITED_USES = [
  "Law enforcement",
  "Protest or crowd monitoring",
  "Crowd control",
  "Tracking or singling out individuals",
  "Attempts to re-identify anyone",
  "Onward sale of releases",
  "Credit scoring or lending decisions about individuals",
  "Market-trading use",
  "Singling out a business, merchant or agent",
];

export function Trust({ route }: { route: RouteDef }) {
  const verify = useVerifyAudit();
  return (
    <section className="page page--wide" aria-labelledby="page-title">
      <PageHeader route={route} />
      <TrustStory verify={verify} />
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
          const now = yearTotal(b);
          return (
            <>
              {now ? (
                <p className="budget-year">
                  <span className="budget-year__label">
                    This year (<span data-source="ledger">{now.year}</span>):
                  </span>{" "}
                  <Figure value={now.spent} digits={2} source="ledger" note="Sum of the budget spent by every dataset this year (basic composition)" /> of{" "}
                  <Figure value={now.cap} digits={2} source="ledger" note="Sum of the annual caps of every dataset" /> privacy budget used, as a{" "}
                  <Term id="totalPerPhoneLine" /> across all datasets.
                </p>
              ) : null}
              <p>
                What is protected: {b.privacy_unit} (a phone line). Each dataset has a yearly cap on its privacy budget (ε), and budgets add up across releases ({b.composition}{" "}
                composition). Together the caps allow up to ε <Figure value={total} digits={0} source="ledger" note="Sum of the annual caps" /> per year for one phone line. These are demo settings chosen to show useful detail; real values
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

type Verify = ReturnType<typeof useVerifyAudit>;

/** UX-09: the three things a board member needs, before any detail. Verify chain is the primary action here. */
function TrustStory({ verify }: { verify: Verify }) {
  return (
    <section aria-label="Trust at a glance" className="trust-story">
      <article className="ds-card trust-story__card">
        <h2 className="ds-card__title">What is protected</h2>
        <p>
          Mosaic publishes only totals for areas, never records about any one phone line. Totals about phone lines get <Term id="privacyProtection" /> once, before
          publishing. Small counts are hidden, and a scanner checks that no phone-line identifier appears in any published file.
        </p>
      </article>
      <article className="ds-card trust-story__card">
        <h2 className="ds-card__title">How it is checked</h2>
        <p>
          Every release and download is written to a signed <Term id="auditLog" />. Anyone can check that no entry was changed, removed or reordered.
        </p>
        <VerifyChain verify={verify} />
      </article>
      <article className="ds-card trust-story__card">
        <h2 className="ds-card__title">What is not allowed</h2>
        <ul className="prohibited prohibited--short">
          {PROHIBITED_USES.slice(0, 4).map((u) => (
            <li key={u}>{u}</li>
          ))}
        </ul>
        <a href="#licence-title">See every prohibited use</a>
      </article>
    </section>
  );
}

function VerifyChain({ verify }: { verify: Verify }) {
  return (
    <div className="verify">
      <Button variant="primary" onClick={() => { verify.mutate(); }} disabled={verify.isPending}>
        {verify.isPending ? "Verifying…" : "Verify chain"}
      </Button>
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
  );
}

function AuditSection() {
  const [offset, setOffset] = useState(0);
  const audit = useAudit(AUDIT_PAGE, offset);

  return (
    <section aria-labelledby="audit-title" className="block">
      <h2 id="audit-title">Audit log</h2>
      <p>Every release and download is written to a hash-chained log signed with Ed25519 (a standard digital signature). Anyone holding the public key can check that no entry was changed, removed or reordered.</p>
      <p className="muted">
        Use <strong>Verify chain</strong> at the top of this page to check every entry.
      </p>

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
            <Button variant="secondary" disabled={offset === 0} onClick={() => { setOffset(Math.max(0, offset - AUDIT_PAGE)); }}>
              Earlier entries
            </Button>
            <span>
              Entries <Figure value={offset} source="audit" focusable={false} /> to{" "}
              <Figure value={Math.min(offset + AUDIT_PAGE, audit.data.total) - 1} source="audit" focusable={false} /> of{" "}
              <Figure value={audit.data.total} source="audit" focusable={false} />
            </span>
            <Button variant="secondary" disabled={offset + AUDIT_PAGE >= audit.data.total} onClick={() => { setOffset(offset + AUDIT_PAGE); }}>
              Later entries
            </Button>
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
          We attacked our own releases with an attacker who knows where every synthetic phone line except one was, and asks whether that one phone line
          was present. Against a single weekly release they barely beat a coin toss, exactly as far as differential privacy allows. Over a full year of weekly
          releases the same attacker does much better, because privacy loss adds up. That is why every dataset has an annual cap, and why these demo caps would
          need review through a DPIA. A leak scanner checks every published file for synthetic identifiers, coordinates finer than an area's centre and
          day-level timestamps.
        </p>
        <p className="muted">Differentially private, with a documented privacy budget: risk is bounded, not zero.</p>
      </section>
    </>
  );
}
