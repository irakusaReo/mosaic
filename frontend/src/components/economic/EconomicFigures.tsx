import type { ReactNode } from "react";

import { cellAt, KENYA, seriesOf, weekIndex, type Mpesa, marginDigits } from "../../lib/economy";
import { formatDay } from "../../lib/format";
import { Figure } from "../Figure";
import { EconomicNotice } from "./EconomicNotice";

/** A county's index and change in one week, with margins and the release ID. "Not published yet" inside the lag. */
export function EconomicFigures({ mpesa, code, week, compact = false, heading, note }: { mpesa: Mpesa; code: number; week: string | null; compact?: boolean; heading?: string; note?: ReactNode }) {
  const cell = cellAt(mpesa, code, weekIndex(mpesa, week));
  const name = code === KENYA ? "Kenya" : (seriesOf(mpesa, code)?.county_name ?? "");
  return (
    <div className={compact ? "unit-detail unit-detail--tip" : "unit-detail"} data-testid="economic-figures">
      <p className="unit-detail__name">{heading ?? name}</p>
      {cell ? (
        <dl>
          <div>
            <dt>Change on a year ago</dt>
            <dd>
              {cell.yoy === null ? (
                <span className="muted">Needs a full year of releases</span>
              ) : (
                <>
                  <Figure value={cell.yoy} digits={1} unit="%" signed source={cell.release} /> <span className="muted">(± <Figure value={cell.yoyCi} digits={marginDigits(cell.yoyCi)} source={cell.release} note="Approx. 95% margin of error, percentage points" />)</span>
                </>
              )}
            </dd>
          </div>
          <div>
            <dt>Activity index</dt>
            <dd>
              <Figure value={cell.index} digits={1} source={cell.release} /> <span className="muted">(± <Figure value={cell.indexCi} digits={marginDigits(cell.indexCi)} source={cell.release} note="Margin of error (95% confidence)" />)</span>
            </dd>
          </div>
          <div>
            <dt>Week of</dt>
            <dd><time dateTime={cell.week}>{formatDay(cell.week)}</time></dd>
          </div>
          <div>
            <dt>Release</dt>
            <dd><code data-source={cell.release}>{cell.release}</code></dd>
          </div>
        </dl>
      ) : (
        <p>
          <strong>Not published yet.</strong> Economic releases come out <Figure value={mpesa.lag_weeks} source="config" note="Publication lag, dp.datasets.mpesa_index_weekly.lag_weeks" /> weeks late on purpose.
        </p>
      )}
      {note ? <p className="muted">{note}</p> : null}
      {compact ? null : <EconomicNotice compact />}
    </div>
  );
}
