import { useMemo } from "react";

import type { Schemas } from "../../api/client";
import { useCalibration, usePresenceWeeks } from "../../api/hooks";
import { countyPeople, roundEstimate } from "../../lib/calibration";
import { rankChanges, WINDOW, type Comparison } from "../../lib/changes";
import { formatDay } from "../../lib/format";
import { Empty, ErrorState, Loading } from "../data/States";
import { Figure, FigureTabStops } from "../Figure";
import { Term } from "../Term";

const COMPARISONS: readonly { id: Comparison; label: string }[] = [
  { id: "4v4", label: "Last four weeks against the four before" },
  { id: "wow", label: "Week on week" },
];

/**
 * D2 / UX-05: the county's areas ranked by size of change, rises and falls alike, with an approx. margin
 * of error for each change. Post-processing of published presence releases only (lib/changes.ts).
 */
export function BiggestChanges({
  weeks,
  index,
  counties,
  county,
  comparison,
  onCounty,
  note: countyNote,
  onComparison,
  onPickUnit,
}: {
  weeks: readonly Schemas["ReleaseSummary"][];
  index: number;
  counties: readonly { code: number; name: string }[];
  county: number;
  comparison: Comparison;
  /** with no handler the panel follows a county chosen elsewhere (the map's place picker) and has no own select */
  onCounty?: (code: number) => void;
  /** one line under the intro, e.g. why this county is shown */
  note?: string;
  onComparison: (c: Comparison) => void;
  onPickUnit: (unitId: string) => void;
}) {
  const n = WINDOW[comparison];
  const wanted = useMemo(() => weeks.slice(Math.max(0, index + 1 - 2 * n), index + 1).map((w) => w.period_start), [weeks, index, n]);
  const queries = usePresenceWeeks(wanted);
  const calibration = useCalibration();
  const name = counties.find((c) => c.code === county)?.name ?? "this county";
  const loaded = queries.every((q) => q.data !== undefined);
  const failed = queries.find((q) => q.isError);
  const data = queries.map((q) => q.data);
  // cheap (a few thousand rows), so it is recomputed on each render rather than memoised
  const ranking = data.every((d): d is Schemas["Presence"] => d !== undefined) ? rankChanges(data, county, comparison) : null;
  const people = calibration.data ? countyPeople(calibration.data, county) : null;
  const latest = ranking?.recent.at(-1);
  const hidden = ranking?.notEnoughData.filter((u) => u.reason === "hidden").map((u) => u.name) ?? [];
  const missing = ranking?.notEnoughData.filter((u) => u.reason === "missing").map((u) => u.name) ?? [];
  const known = counties.some((c) => c.code === county);
  const src = latest?.release_id ?? "synthetic";
  const note = ranking ? `Post-processed from ${ranking.previous[0]?.release_id ?? ""} to ${latest?.release_id ?? ""}` : "Post-processed from published releases";

  return (
    <section className="ds-card changes" aria-labelledby="changes-title">
      <h2 id="changes-title" className="ds-card__title">
        Biggest changes in {name}
      </h2>
      <p className="muted changes__intro">
        Areas ranked by how much the number of <Term id="phoneLines" /> changed, rises and falls alike. Changes smaller than their <Term id="approxMargin" /> may just be the
        privacy noise, so they are listed last.
      </p>
      {countyNote ? <p className="muted changes__note">{countyNote}</p> : null}
      <div className="changes__controls">
        {onCounty ? (
        <div className="field">
          <label htmlFor="changes-county">County to rank</label>
          <select
            id="changes-county"
            value={county}
            onChange={(e) => {
              onCounty(Number(e.target.value));
            }}
          >
            {counties.map((c) => (
              <option key={c.code} value={c.code}>
                {c.name}
              </option>
            ))}
          </select>
        </div>
        ) : null}
        <fieldset className="segmented">
          <legend>Compare</legend>
          {COMPARISONS.map((c) => (
            <label key={c.id} className={c.id === comparison ? "segmented__opt segmented__opt--on" : "segmented__opt"}>
              <input
                type="radio"
                name="changes-comparison"
                value={c.id}
                checked={c.id === comparison}
                onChange={() => {
                  onComparison(c.id);
                }}
              />
              {c.label}
            </label>
          ))}
        </fieldset>
      </div>
      {people !== null ? (
        <p className="changes__people">
          Residents of {name}: ≈ <Figure value={roundEstimate(people)} source="calibration" note="Model estimate of residents, averaged over all published weeks; not a headcount" />{" "}
          <Term id="peopleEstimate" />.
        </p>
      ) : null}

      {failed ? (
        <ErrorState error={failed.error} what="the weeks to compare" onRetry={() => void failed.refetch()} />
      ) : !loaded ? (
        <Loading label="Comparing weeks…" />
      ) : !known ? (
        <Empty title="Choose a county">Choose a county to rank its areas.</Empty>
      ) : !ranking ? (
        <Empty title="Not enough weeks yet">Move the week slider later to compare with earlier weeks.</Empty>
      ) : (
        <>
          <p className="muted changes__period">
            {comparison === "wow" ? "Week of " : "Weeks of "}
            <time dateTime={ranking.recent[0]?.week_start}>{formatDay(ranking.recent[0]?.week_start ?? "")}</time>
            {comparison === "wow" ? null : (
              <>
                {" "}
                to <time dateTime={latest?.week_start}>{formatDay(latest?.week_start ?? "")}</time>
              </>
            )}
            , against {comparison === "wow" ? "the week of " : "the weeks of "}
            <time dateTime={ranking.previous[0]?.week_start}>{formatDay(ranking.previous[0]?.week_start ?? "")}</time>
            {comparison === "wow" ? null : (
              <>
                {" "}
                to <time dateTime={ranking.previous.at(-1)?.week_start}>{formatDay(ranking.previous.at(-1)?.week_start ?? "")}</time>
              </>
            )}
            .
          </p>
          {ranking.changes.length === 0 ? <Empty title="No areas to rank">Every area of {name} had a value hidden to protect privacy in these weeks.</Empty> : null}
          <FigureTabStops value={false}>
            <div className="table-scroll" hidden={ranking.changes.length === 0}>
              <table className="data-table data-table--compact changes__table">
                <caption className="visually-hidden">Areas of {name} ranked by change; changes within the margin of error last</caption>
                <thead>
                  <tr>
                    <th scope="col">Area</th>
                    <th scope="col" className="num">
                      Change
                    </th>
                    <th scope="col" className="num">
                      Phone lines, {comparison === "wow" ? "this week" : "recent average"}
                    </th>
                    <th scope="col">How sure</th>
                  </tr>
                </thead>
                <tbody>
                  {ranking.changes.map((c) => (
                    <tr key={c.unitId} className={c.withinMargin ? "changes__row--noise" : undefined}>
                      <th scope="row">
                        <button type="button" className="link-button link-button--text" onClick={() => { onPickUnit(c.unitId); }}>
                          {c.name}
                        </button>
                        {c.merged ? <span className="muted"> (combined area)</span> : null}
                      </th>
                      <td className="num">
                        {c.pct === null ? <span className="muted">Not available</span> : <Figure value={c.pct} digits={1} unit="%" signed source={src} note={note} />}{" "}
                        <span className="muted">
                          (<Figure value={c.diff} digits={0} signed source={src} note={note} />)
                        </span>
                      </td>
                      <td className="num">
                        <Figure value={c.recentMean} digits={0} source={src} note={note} />
                      </td>
                      <td>
                        {c.withinMargin ? (
                          <span className="changes__flag">Within the margin of error: may be noise</span>
                        ) : (
                          <span>Clear change</span>
                        )}{" "}
                        <span className="muted">
                          (approx. ± <Figure value={c.margin} digits={0} source={src} note="Approx. 95% margin of error of the change, from each release's noise level (normal approximation)" />)
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </FigureTabStops>
          {hidden.length > 0 ? (
            <p className="muted">
              Not ranked, because a value was too small to publish (hidden to protect privacy) in these weeks: {hidden.join(", ")}.
            </p>
          ) : null}
          {missing.length > 0 ? <p className="muted">Not ranked, because the area is not in every release of these weeks: {missing.join(", ")}.</p> : null}
        </>
      )}
    </section>
  );
}
