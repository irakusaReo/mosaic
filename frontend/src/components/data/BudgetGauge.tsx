import { Figure } from "../Figure";

export type BudgetGaugeProps = {
  /** Row label, e.g. "2025". */
  label: string;
  spent: number;
  cap: number;
  releases: number;
};

/**
 * One meter row (dataviz "meter list"): spent ε against the annual cap. The fill is the
 * sequential blue; the track is a lighter step of the same ramp. Reaching the cap is stated
 * in words with an icon, never by colour alone.
 */
export function BudgetGauge({ label, spent, cap, releases }: BudgetGaugeProps) {
  const ratio = cap > 0 ? Math.min(spent / cap, 1) : 0;
  const full = cap > 0 && spent >= cap;
  const pct = Math.round(ratio * 1000) / 10;
  return (
    <div className="gauge">
      <span className="gauge__label" data-source="ledger">
        {label}
      </span>
      <div
        className="gauge__track"
        role="meter"
        aria-label={`${label}: privacy budget spent`}
        aria-valuemin={0}
        aria-valuemax={cap}
        aria-valuenow={Math.min(spent, cap)}
        aria-valuetext={`${String(spent)} of ${String(cap)} epsilon spent (${String(pct)}%)`}
      >
        <div className="gauge__fill" style={{ width: `${String(ratio * 100)}%` }} />
      </div>
      <span className="gauge__figures">
        ε <Figure value={spent} digits={2} source="ledger" /> of <Figure value={cap} digits={2} source="ledger" />
        <span className="gauge__releases">
          {" · "}
          <Figure value={releases} source="ledger" note="Releases charged this year" /> {releases === 1 ? "release" : "releases"}
        </span>
      </span>
      <span className={full ? "gauge__state gauge__state--full" : "gauge__state"}>
        {full ? (
          <>
            <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true" focusable="false">
              <circle cx="8" cy="8" r="7" fill="none" stroke="currentColor" strokeWidth="1.5" />
              <path d="M6.3 5.2v5.6M9.7 5.2v5.6" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
            </svg>
            <span>
              Cap reached: publishing paused for the rest of <span data-source="ledger">{label}</span>, as designed
            </span>
          </>
        ) : (
          "Within cap"
        )}
      </span>
    </div>
  );
}
