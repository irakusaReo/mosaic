import { useMemo, useRef, useState, type KeyboardEvent } from "react";

import { classify, quantileBreaks, SEQ_TOKENS } from "../../lib/classes";
import { Figure } from "../Figure";
import { SeqLegend } from "./Legend";

export type MatrixHeatmapProps = {
  names: readonly string[];
  /** values[origin][destination]; null on the diagonal. */
  values: readonly (readonly (number | null)[])[];
  releaseId: string;
  /** From the release manifest. */
  threshold: number;
  ci95: number;
  caption: string;
};

type Cell = { r: number; c: number };

/**
 * Origin × destination heatmap (07 /flows). Sequential blue by quantile class; cells below the
 * display threshold (scaled) are grey "<threshold" (never a value); the diagonal is empty.
 * One tab stop: arrow keys, Home and End move the focused cell, whose tooltip shows its value.
 */
export function MatrixHeatmap({ names, values, releaseId, threshold, ci95, caption }: MatrixHeatmapProps) {
  const [active, setActive] = useState<Cell>({ r: 0, c: 1 });
  const grid = useRef<HTMLTableElement>(null);
  const n = names.length;

  const breaks = useMemo(
    () => quantileBreaks(values.flat().filter((v): v is number => v !== null && v >= threshold), SEQ_TOKENS.length),
    [values, threshold],
  );

  const move = (e: KeyboardEvent) => {
    const k = e.key;
    let { r, c } = active;
    if (k === "ArrowRight") c = Math.min(n - 1, c + 1);
    else if (k === "ArrowLeft") c = Math.max(0, c - 1);
    else if (k === "ArrowDown") r = Math.min(n - 1, r + 1);
    else if (k === "ArrowUp") r = Math.max(0, r - 1);
    else if (k === "Home") c = 0;
    else if (k === "End") c = n - 1;
    else return;
    e.preventDefault();
    setActive({ r, c });
    grid.current?.querySelector<HTMLElement>(`[data-cell="${String(r)}-${String(c)}"]`)?.focus();
  };

  return (
    <figure className="matrix" data-source={releaseId}>
      <div className="matrix__scroll">
        <table className="matrix__grid" role="grid" aria-label={caption} ref={grid} onKeyDown={move}>
          <thead>
            <tr>
              <th scope="col" className="matrix__corner">
                <span className="visually-hidden">Origin, then destination</span>
              </th>
              {names.map((name) => (
                <th key={name} scope="col" className="matrix__col">
                  <span>{name}</span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {values.map((row, r) => (
              <tr key={names[r]}>
                <th scope="row" className="matrix__row">
                  {names[r]}
                </th>
                {row.map((v, c) => {
                  const isActive = active.r === r && active.c === c;
                  const label = `${names[r] ?? ""} to ${names[c] ?? ""}`;
                  if (v === null) {
                    return (
                      <td
                        key={c}
                        role="gridcell"
                        data-cell={`${String(r)}-${String(c)}`}
                        tabIndex={isActive ? 0 : -1}
                        className="matrix__cell matrix__cell--diag"
                        aria-label={`${label}: same county, not shown`}
                        onFocus={() => {
                          setActive({ r, c });
                        }}
                      />
                    );
                  }
                  const suppressed = v < threshold;
                  const tone = suppressed ? undefined : SEQ_TOKENS[classify(v, breaks)];
                  return (
                    <td
                      key={c}
                      role="gridcell"
                      data-cell={`${String(r)}-${String(c)}`}
                      tabIndex={isActive ? 0 : -1}
                      // the name is the visible value (WCAG 2.5.3); row and column headers give the pair
                      className={suppressed ? "matrix__cell matrix__cell--suppressed" : "matrix__cell"}
                      style={tone ? { background: `var(${tone})` } : undefined}
                      data-tone={tone}
                      onFocus={() => {
                        setActive({ r, c });
                      }}
                    >
                      <Figure
                        compact
                        focusable={false}
                        value={suppressed ? null : v}
                        threshold={threshold}
                        source={releaseId}
                        {...(suppressed ? {} : { ci: [Math.max(0, v - ci95), v + ci95] as const })}
                        note={label}
                      />
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <figcaption className="matrix__caption">
        <SeqLegend breaks={breaks} source={releaseId} threshold={threshold} title="Moves between counties this month (estimated phone lines, scaled estimate)" />
        <p className="muted">Rows are origins, columns are destinations. Use the arrow keys to move between cells.</p>
      </figcaption>
    </figure>
  );
}
