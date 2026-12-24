import { Link } from "react-router";

import type { Schemas } from "../../api/client";
import { alertTypeLabel, formatDay } from "../../lib/format";
import { AnswerText } from "../ask/AnswerBubble";
import { Figure } from "../Figure";
import { isEconomicAlert } from "../../content/economic";
import { Badge } from "../ds";

export type AlertItem = Schemas["Alert"];

/** 07 /forecasts alert feed: newest first; choosing one highlights it (the parent shows its units). */
/** The alert threshold from the alerts artefact's method (config `anomaly_robust_z`); null if absent. */
export function alertThreshold(method: unknown): number | null {
  if (typeof method !== "object" || method === null) return null;
  const z = (method as Record<string, unknown>)["z_threshold"];
  return typeof z === "number" ? z : null;
}

export function AlertFeed({
  alerts,
  selected,
  onSelect,
  threshold,
}: {
  alerts: readonly AlertItem[];
  selected: string | null;
  onSelect: (id: string) => void;
  threshold: number | null;
}) {
  const list = [...alerts].sort((a, b) => b.peak_week.localeCompare(a.peak_week));
  return (
    <ol className="alert-feed" aria-label="Alerts, newest first">
      {list.map((a) => {
        const on = a.id === selected;
        return (
          <li key={a.id} className={on ? "alert-item alert-item--on" : "alert-item"}>
            <button type="button" className="alert-item__button" aria-pressed={on} onClick={() => { onSelect(a.id); }}>
              <Badge tone={a.severity === "low" ? "neutral" : "alert"}>{alertTypeLabel(a.type)}</Badge>
              <span className="alert-item__where">{a.counties.join(", ")}</span>
              <span className="muted">
                Week of <time dateTime={a.peak_week}>{formatDay(a.peak_week)}</time> · {a.severity} severity · unusualness score{" "}
                <Figure value={Math.abs(a.z)} digits={1} source={a.release_ids[0] ?? "synthetic"} note="Robust z-score of the change" focusable={false} />
                {threshold !== null ? (
                  <>
                    {" "}
                    (alerts start at <Figure value={threshold} digits={1} source="alerts" note="Alert threshold from the alerts method" focusable={false} />)
                  </>
                ) : null}
              </span>
            </button>
            {on ? (
              <div className="alert-item__body">
                <p>{AnswerText({ text: a.explanation, source: a.release_ids[0] ?? "synthetic" })}</p>
                {isEconomicAlert(a.type) ? (
                  <Link className="alert-item__link" to={`/economic?county=${String(a.county_codes[0] ?? 0)}&week=${a.peak_week}`}>
                    Open Economic signals at this week
                  </Link>
                ) : (
                  <>
                    <p className="muted">Units: {a.unit_names.join(", ")}</p>
                    <Link className="alert-item__link" to={`/map?week=${a.peak_week}&unit=${a.peak_unit}`}>
                      Open the Map explorer at this week
                    </Link>
                  </>
                )}
              </div>
            ) : null}
          </li>
        );
      })}
    </ol>
  );
}
