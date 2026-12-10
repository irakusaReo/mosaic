import { Link } from "react-router";

import type { Schemas } from "../../api/client";
import { formatDay } from "../../lib/format";
import { AnswerText } from "../ask/AnswerBubble";
import { Figure } from "../Figure";

export type AlertItem = Schemas["Alert"];

const TYPE_LABEL: Record<string, string> = {
  displacement: "Displacement",
  surge: "Surge",
  outage: "Outage",
  unclassified: "Unclassified",
};

/** 07 /forecasts alert feed: newest first; choosing one highlights it (the parent shows its units). */
export function AlertFeed({ alerts, selected, onSelect }: { alerts: readonly AlertItem[]; selected: string | null; onSelect: (id: string) => void }) {
  const list = [...alerts].sort((a, b) => b.peak_week.localeCompare(a.peak_week));
  return (
    <ol className="alert-feed" aria-label="Alerts, newest first">
      {list.map((a) => {
        const on = a.id === selected;
        return (
          <li key={a.id} className={on ? "alert-item alert-item--on" : "alert-item"}>
            <button type="button" className="alert-item__button" aria-pressed={on} onClick={() => { onSelect(a.id); }}>
              <span className={`badge badge--sev-${a.severity}`}>{TYPE_LABEL[a.type] ?? a.type}</span>
              <span className="alert-item__where">{a.counties.join(", ")}</span>
              <span className="muted">
                Week of <time dateTime={a.peak_week}>{formatDay(a.peak_week)}</time> · {a.severity} severity · z{" "}
                <Figure value={Math.abs(a.z)} digits={2} source={a.release_ids[0] ?? "synthetic"} focusable={false} />
              </span>
            </button>
            {on ? (
              <div className="alert-item__body">
                <p>{AnswerText({ text: a.explanation, source: a.release_ids[0] ?? "synthetic" })}</p>
                <p className="muted">Units: {a.unit_names.join(", ")}</p>
                <Link className="alert-item__link" to={`/map?week=${a.peak_week}&unit=${a.peak_unit}`}>
                  Open the Map explorer at this week
                </Link>
              </div>
            ) : null}
          </li>
        );
      })}
    </ol>
  );
}
