import { useState } from "react";
import { useSearchParams } from "react-router";

import { ApiError, type Schemas } from "../api/client";
import { useRelease, useReleases, type ReleaseQuery } from "../api/hooks";
import { Drawer } from "../components/data/Drawer";
import { Empty, ErrorState, Loading } from "../components/data/States";
import { Figure, FigureTabStops } from "../components/Figure";
import { API_BASE_URL } from "../config";
import { datasetLabel, DATASET_LABEL, formatDay, formatStamp } from "../lib/format";
import { LockIcon } from "../components/LockIcon";
import { previewValue } from "../lib/suppress";
import type { RouteDef } from "../routes";
import { PageHeader } from "../components/PageHeader";

type Dataset = NonNullable<ReleaseQuery["dataset"]>;

export function Catalogue({ route }: { route: RouteDef }) {
  const [params, setParams] = useSearchParams();
  const dataset = (params.get("dataset") ?? "") as Dataset | "";
  const from = params.get("from") ?? "";
  const to = params.get("to") ?? "";
  const page = Math.max(1, Number(params.get("page") ?? "1") || 1);
  const openId = params.get("id");

  const query: ReleaseQuery = { page };
  if (dataset) query.dataset = dataset;
  if (from) query.from = from;
  if (to) query.to = to;
  const releases = useReleases(query);

  const set = (patch: Record<string, string | null>) => {
    const next = new URLSearchParams(params);
    for (const [k, v] of Object.entries(patch)) {
      if (v === null || v === "") next.delete(k);
      else next.set(k, v);
    }
    setParams(next, { replace: true });
  };

  const pages = releases.data ? Math.max(1, Math.ceil(releases.data.total / releases.data.page_size)) : 1;

  return (
    <section className="page page--wide" aria-labelledby="page-title">
      <PageHeader route={route} />

      <form className="controls" role="search" aria-label="Filter releases" onSubmit={(e) => { e.preventDefault(); }}>
        <div className="field">
          <label htmlFor="f-dataset">Dataset</label>
          <select id="f-dataset" value={dataset} onChange={(e) => { set({ dataset: e.target.value, page: null }); }}>
            <option value="">All datasets</option>
            {Object.entries(DATASET_LABEL).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <label htmlFor="f-from">Period from</label>
          <input id="f-from" type="date" value={from} onChange={(e) => { set({ from: e.target.value, page: null }); }} />
        </div>
        <div className="field">
          <label htmlFor="f-to">Period to</label>
          <input id="f-to" type="date" value={to} onChange={(e) => { set({ to: e.target.value, page: null }); }} />
        </div>
        {dataset || from || to ? (
          <button type="button" className="button button--quiet" onClick={() => { set({ dataset: null, from: null, to: null, page: null }); }}>
            Clear filters
          </button>
        ) : null}
      </form>

      {releases.isError ? (
        <ErrorState error={releases.error} what="the catalogue" onRetry={() => void releases.refetch()} />
      ) : releases.isPending ? (
        <Loading label="Loading the catalogue…" />
      ) : releases.data.items.length === 0 ? (
        <Empty title="No releases match these filters">Try a wider period or another dataset.</Empty>
      ) : (
        <>
          <FigureTabStops value={false}>
          <div className="table-scroll">
          <table className="data-table">
            <caption className="visually-hidden">Published releases</caption>
            <thead>
              <tr>
                <th scope="col">Release</th>
                <th scope="col">Dataset</th>
                <th scope="col">Period</th>
                <th scope="col" className="num">
                  ε
                </th>
                <th scope="col" className="num">
                  Rows
                </th>
                <th scope="col">Access</th>
              </tr>
            </thead>
            <tbody>
              {releases.data.items.map((r) => (
                <tr key={r.release_id}>
                  <td>
                    <button type="button" className="link-button" data-source={r.release_id} onClick={() => { set({ id: r.release_id }); }}>
                      {r.release_id}
                    </button>
                  </td>
                  <td>{datasetLabel(r.dataset)}</td>
                  <td>
                    <time dateTime={r.period_start}>{formatDay(r.period_start)}</time> to <time dateTime={r.period_end}>{formatDay(r.period_end)}</time>
                  </td>
                  <td className="num">
                    <Figure value={r.epsilon} digits={2} source={r.release_id} note={r.epsilon === 0 ? "Not differentially private" : "Privacy loss charged to the ledger"} />
                  </td>
                  <td className="num">
                    <Figure value={r.rows} source={r.release_id} />
                  </td>
                  <td>{r.restricted ? <span className="badge badge--restricted">Restricted</span> : <span className="badge">Open</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
          </div>
          </FigureTabStops>
          <nav className="pager" aria-label="Catalogue pages" data-source="catalogue">
            <button type="button" className="button button--quiet" disabled={page <= 1} onClick={() => { set({ page: String(page - 1) }); }}>
              Previous
            </button>
            <span>
              Page <Figure value={page} source="catalogue" focusable={false} /> of <Figure value={pages} source="catalogue" focusable={false} />
            </span>
            <button type="button" className="button button--quiet" disabled={page >= pages} onClick={() => { set({ page: String(page + 1) }); }}>
              Next
            </button>
          </nav>
        </>
      )}

      <Drawer title={openId ?? ""} open={Boolean(openId)} onClose={() => { set({ id: null }); }}>
        {openId ? <ReleaseDetail id={openId} /> : null}
      </Drawer>
    </section>
  );
}

function ReleaseDetail({ id }: { id: string }) {
  const [preview, setPreview] = useState(false);
  const detail = useRelease(id, preview);
  const restricted = detail.error instanceof ApiError && detail.error.status === 403;

  if (restricted) {
    return (
      <div className="restricted">
        <LockIcon />
        <p className="restricted__title">Restricted in this demo</p>
        <p>A real launch would require consultation with CBK and KNBS.</p>
        <label className="check check--strong">
          <input type="checkbox" checked={preview} onChange={(e) => { setPreview(e.target.checked); }} />
          Show the restricted preview (synthetic data, labelled, for demonstration only)
        </label>
      </div>
    );
  }
  if (detail.isError) return <ErrorState error={detail.error} what="this release" onRetry={() => void detail.refetch()} />;
  if (detail.isPending) return <Loading label="Loading the manifest…" />;
  return <Manifest data={detail.data} preview={preview} />;
}

const str = (v: unknown) => (typeof v === "string" ? v : v === null || v === undefined ? "" : JSON.stringify(v));
const num = (v: unknown) => (typeof v === "number" ? v : null);

function Manifest({ data, preview }: { data: Schemas["ReleaseDetail"]; preview: boolean }) {
  const m = data.manifest;
  const id = str(m["release_id"]);
  const eps = num(m["epsilon"]);
  const ci = num(m["ci95_halfwidth"]);
  const threshold = num(m["display_threshold"]);
  const scale = num(m["noise_scale"]);
  const restricted = id.startsWith("MOS-MPX-");
  const q = preview ? "&preview=true" : "";
  const cols = data.preview[0] ? Object.keys(data.preview[0]) : [];

  return (
    <div className="manifest">
      {restricted ? <p className="badge badge--restricted">Restricted preview: synthetic, lagged, not for operational use</p> : null}
      <dl className="manifest__grid">
        <div>
          <dt>Dataset</dt>
          <dd>{datasetLabel(str(m["dataset"]))}</dd>
        </div>
        <div>
          <dt>Period</dt>
          <dd>
            <time dateTime={str(m["period_start"])}>{formatDay(str(m["period_start"]))}</time> to <time dateTime={str(m["period_end"])}>{formatDay(str(m["period_end"]))}</time>
          </dd>
        </div>
        <div>
          <dt>Privacy unit</dt>
          <dd>{str(m["privacy_unit"]) || "Not applicable"}</dd>
        </div>
        <div>
          <dt>Mechanism</dt>
          <dd>{str(m["mechanism"]) || "None (not differentially private)"}</dd>
        </div>
        <div>
          <dt>ε (privacy loss)</dt>
          <dd>{eps === null ? "Not applicable" : <Figure value={eps} digits={2} source={id} />}</dd>
        </div>
        <div>
          <dt>Noise scale</dt>
          <dd>{scale === null ? "Not applicable" : <Figure value={scale} digits={1} source={id} />}</dd>
        </div>
        <div>
          <dt>Rows</dt>
          <dd>{num(m["rows"]) === null ? "" : <Figure value={num(m["rows"])} source={id} />}</dd>
        </div>
        <div>
          <dt>Published</dt>
          <dd>
            <time dateTime={str(m["created_at"])}>{formatStamp(str(m["created_at"]))}</time>
          </dd>
        </div>
      </dl>

      <h3>Error bound</h3>
      {ci !== null ? (
        <p>
          Noise was added once, when this release was published. For each value, the added noise is within ± <Figure value={ci} digits={1} source={id} /> in{" "}
          <Figure value={95} unit="%" source={id} note="Confidence level of the interval" /> of cases, so treat
          small differences between units with care.
          {threshold !== null ? (
            <>
              {" "}
              Values below <Figure value={threshold} source={id} /> are shown as “<Figure value={null} threshold={threshold} source={id} />” and never as a number.
            </>
          ) : null}
        </p>
      ) : (
        <p>This release is not differentially private: network KPIs are published without added noise and are recorded in the ledger with ε of zero.</p>
      )}
      {str(m["coverage_note"]) ? <p className="muted">Coverage: {str(m["coverage_note"])}</p> : null}
      {str(m["bias_note"]) ? <p className="muted">Bias: {str(m["bias_note"])}</p> : null}

      <h3>Downloads</h3>
      <ul className="downloads">
        <li>
          <a href={`${API_BASE_URL}/api/v1/releases/${encodeURIComponent(id)}/download?format=csv${q}`} download>
            CSV
          </a>{" "}
          <span className="muted">SHA-256</span> <code className="hash" data-source={id}>{str(m["csv_sha256"])}</code>
        </li>
        <li>
          <a href={`${API_BASE_URL}/api/v1/releases/${encodeURIComponent(id)}/download?format=parquet${q}`} download>
            Parquet
          </a>{" "}
          <span className="muted">SHA-256</span> <code className="hash" data-source={id}>{str(m["file_sha256"])}</code>
        </li>
      </ul>
      <p className="muted">Each download is recorded in the signed audit log.</p>

      <h3>Preview</h3>
      {data.preview.length === 0 ? (
        <Empty title="No rows to preview" />
      ) : (
        <FigureTabStops value={false}>
        <div className="table-scroll">
          <table className="data-table data-table--compact">
            <caption className="visually-hidden">First rows of {id}</caption>
            <thead>
              <tr>
                {cols.map((c) => (
                  <th key={c} scope="col">
                    {c}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {data.preview.slice(0, 20).map((row, i) => (
                <tr key={i}>
                  {cols.map((c) => {
                    const v = previewValue(row, c);
                    return (
                      <td key={c} className={typeof v === "number" ? "num" : undefined}>
                        {v === null && row[c] !== null ? <Figure value={null} {...(threshold !== null ? { threshold } : {})} source={id} focusable={false} /> : typeof v === "number" ? <Figure value={v} digits={Number.isInteger(v) ? 0 : 2} source={id} focusable={false} /> : <span data-source={id}>{str(v)}</span>}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        </FigureTabStops>
      )}
      <details>
        <summary>Provenance</summary>
        <dl className="manifest__grid">
          <div>
            <dt>Code version</dt>
            <dd>
              <code className="hash" data-source={id}>{str(m["code_version"])}</code>
            </dd>
          </div>
          <div>
            <dt>Config SHA-256</dt>
            <dd>
              <code className="hash" data-source={id}>{str(m["config_sha256"])}</code>
            </dd>
          </div>
          <div>
            <dt>Unit set SHA-256</dt>
            <dd>
              <code className="hash" data-source={id}>{str(m["unit_set_sha256"])}</code>
            </dd>
          </div>
        </dl>
      </details>
    </div>
  );
}
