import { LockIcon } from "lucide-react";
import { useMemo, useState } from "react";

import { ApiError } from "../api/client";
import { useMpesa } from "../api/hooks";
import { IndexChart } from "../components/charts/IndexChart";
import { Empty, ErrorState, Loading } from "../components/data/States";
import { Icon } from "../components/ds";
import { Figure } from "../components/Figure";
import type { RouteDef } from "../routes";
import { PageHeader } from "../components/PageHeader";

export const RESTRICTED_COPY = "Restricted in this demo: a real launch would require consultation with CBK and KNBS.";

export function Economic({ route }: { route: RouteDef }) {
  const [preview, setPreview] = useState(false);
  // The server refuses the restricted index without preview=true; ask only once the toggle is on.
  const mpesa = useMpesa(true, { enabled: preview });
  const [county, setCounty] = useState<number | null>(null);

  const counties = useMemo(() => {
    const m = new Map<number, string>();
    for (const r of mpesa.data?.rows ?? []) m.set(r.county_code, r.county_name);
    return [...m.entries()].sort((a, b) => a[1].localeCompare(b[1]));
  }, [mpesa.data]);
  const chosen = county ?? counties[0]?.[0] ?? null;
  const points = useMemo(
    () =>
      (mpesa.data?.rows ?? [])
        .filter((r) => r.county_code === chosen)
        .map((r) => ({ week: r.week, value: r.index_value, low: r.index_value - r.ci95_halfwidth, high: r.index_value + r.ci95_halfwidth, release: r.release_id }))
        .sort((a, b) => a.week.localeCompare(b.week)),
    [mpesa.data, chosen],
  );
  const locked = !preview || (mpesa.error instanceof ApiError && mpesa.error.status === 403);

  return (
    <section className="page page--wide" aria-labelledby="page-title">
      <PageHeader route={route} />

      <div className="restricted">
        <Icon icon={LockIcon} className="lock-icon" />
        <p className="restricted__title">{RESTRICTED_COPY}</p>
        <p>
          The M-PESA activity index is built from synthetic transactions in this demo. It is shown only as a labelled preview so reviewers can judge the method; it is not for operational
          use.
        </p>
        <label className="check check--strong">
          <input type="checkbox" checked={preview} onChange={(e) => { setPreview(e.target.checked); }} />
          Show the restricted preview (synthetic data, lagged, for demonstration only)
        </label>
      </div>

      {locked ? null : mpesa.isError ? (
        <ErrorState error={mpesa.error} what="the restricted preview" onRetry={() => void mpesa.refetch()} />
      ) : mpesa.isPending ? (
        <Loading label="Loading the restricted preview…" height={360} />
      ) : mpesa.data.rows.length === 0 ? (
        <Empty title="No preview rows are available" />
      ) : (
        <div className="preview-frame" aria-label="Restricted preview">
          <p className="preview-frame__label">Restricted preview · Synthetic · Not for operational use</p>
          <p>
            {mpesa.data.note} Index base: <span data-source="mpesa">{String(mpesa.data.index_base)}</span>. The preview lags by{" "}
            <Figure value={mpesa.data.lag_weeks} source={points[0]?.release ?? "synthetic"} note="Weeks of lag applied to the preview" /> weeks.
          </p>
          <div className="field">
            <label htmlFor="county">County</label>
            <select id="county" value={chosen ?? ""} onChange={(e) => { setCounty(Number(e.target.value)); }}>
              {counties.map(([code, name]) => (
                <option key={code} value={code}>
                  {name}
                </option>
              ))}
            </select>
          </div>
          <IndexChart
            points={points}
            title={`M-PESA activity index, ${counties.find(([c]) => c === chosen)?.[1] ?? ""} (synthetic, restricted preview)`}
            yLabel="Index"
            sourceNote="Restricted M-PESA index releases"
          />
        </div>
      )}
    </section>
  );
}
