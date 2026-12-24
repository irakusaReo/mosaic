import { Link } from "react-router";

import { formatDay, formatMonth } from "../../lib/format";

const RELEASE = /^(MOS-[A-Z]{3}-\d{8}-[0-9a-f]{6})/;

const ARTEFACTS: Record<string, string> = {
  calibration: "Calibration",
  forecast_scorecard: "Forecast scorecard",
  alerts: "Alerts",
  economic_scorecard: "M-PESA forecast scorecard",
  economic_alerts: "M-PESA alerts",
  economic_elasticities: "Economic shock effects",
  economic_backtest: "Economic shock back-test",
};

/** The catalogue link for a citation, or null when it is not a release (artefact, methodology). */
export function citationTarget(id: string): string | null {
  const m = RELEASE.exec(id);
  return m ? `/catalogue?id=${m[1]}` : null;
}

/** Short, plain label for a citation ID. */
export function citationLabel(id: string): string {
  const m = RELEASE.exec(id);
  if (m?.[1]) return m[1];
  if (id.startsWith("artifact:")) {
    const [name = "", part] = id.slice("artifact:".length).split("#");
    const base = ARTEFACTS[name] ?? (name.startsWith("economy-") ? "M-PESA summary" : name);
    return part?.startsWith("ALR-") ? `Alert ${part}` : base;
  }
  if (id.startsWith("doc:")) return `Method: ${id.slice(4).split("#")[0] ?? ""}`;
  return id;
}

/** UX-10: when a release covers, from the period start in its ID (CLAUDE.md §7), e.g. "week of 4 Aug 2025". */
export function citationPeriod(id: string): string | null {
  const m = /^MOS-([A-Z]{3})-(\d{4})(\d{2})(\d{2})-/.exec(id);
  if (!m) return null;
  const iso = `${m[2] ?? ""}-${m[3] ?? ""}-${m[4] ?? ""}`;
  return m[1] === "ODM" || m[1] === "MPV" ? `month of ${formatMonth(iso)}` : `week of ${formatDay(iso)}`;
}

/** 07 /ask: a citation as a chip; releases link to /catalogue?id=… */
export function CitationChip({ id }: { id: string }) {
  const to = citationTarget(id);
  const label = citationLabel(id);
  const period = citationPeriod(id);
  if (to) {
    return (
      <Link className="chip chip--link" to={to} title={`Open ${label} in the catalogue`}>
        {label}
        {period ? <span className="chip__period"> · {period}</span> : null}
      </Link>
    );
  }
  return (
    <span className="chip" title={id}>
      {label}
    </span>
  );
}

/** One chip per release (county documents of the same release share it), others as they come. */
export function uniqueCitations(ids: readonly string[]): string[] {
  const seen = new Set<string>();
  const out: string[] = [];
  for (const id of ids) {
    const key = citationTarget(id) ?? citationLabel(id);
    if (seen.has(key)) continue;
    seen.add(key);
    out.push(id);
  }
  return out;
}
