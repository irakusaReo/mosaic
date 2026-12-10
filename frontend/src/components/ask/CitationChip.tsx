import { Link } from "react-router";

const RELEASE = /^(MOS-[A-Z]{3}-\d{8}-[0-9a-f]{6})/;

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
    const base = { calibration: "Calibration", forecast_scorecard: "Forecast scorecard", alerts: "Alerts" }[name] ?? name;
    return part?.startsWith("ALR-") ? `Alert ${part}` : base;
  }
  if (id.startsWith("doc:")) return `Method: ${id.slice(4).split("#")[0] ?? ""}`;
  return id;
}

/** 07 /ask: a citation as a chip; releases link to /catalogue?id=… */
export function CitationChip({ id }: { id: string }) {
  const to = citationTarget(id);
  const label = citationLabel(id);
  if (to) {
    return (
      <Link className="chip chip--link" to={to} title={`Open ${label} in the catalogue`}>
        {label}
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
