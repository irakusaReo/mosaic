import { useId } from "react";

import { SYNTHETIC_SOURCE } from "../config";

export type FigureProps = {
  /** The number to show. `null` means the cell was suppressed (shown as "<20", never a value). */
  value: number | null;
  /** A release ID, or "synthetic" for a number not tied to a release. */
  source: string;
  /** Optional 95% confidence interval [low, high] for the tooltip. */
  ci?: readonly [number, number];
  /** Fraction digits (default 0). */
  digits?: number;
  /** Unit text after the number, e.g. "%" or " SIMs". */
  unit?: string;
  /** Suppression threshold label (07: grey "<20"). */
  suppressedLabel?: string;
};

const formatter = (digits: number) =>
  new Intl.NumberFormat("en-GB", { minimumFractionDigits: digits, maximumFractionDigits: digits });

export function sourceLabel(source: string): string {
  return source === SYNTHETIC_SOURCE ? "Synthetic demo data" : `Release ${source}`;
}

/**
 * The only component allowed to render a number in a data view (07 "Data and state").
 * Shows the value with tabular numerals and a tooltip naming its source and, when given,
 * its 95% confidence interval. The tooltip text is also exposed to assistive tech.
 */
export function Figure({ value, source, ci, digits = 0, unit = "", suppressedLabel = "<20" }: FigureProps) {
  const tipId = useId();
  const fmt = formatter(digits);
  const ciText = ci ? `95% CI ${fmt.format(ci[0])}${unit} to ${fmt.format(ci[1])}${unit}` : null;
  const tip = [sourceLabel(source), ciText].filter(Boolean).join(" · ");
  const suppressed = value === null;

  return (
    <span className="figure" data-figure="" data-source={source} data-suppressed={suppressed || undefined}>
      <data
        className={suppressed ? "figure__value figure__value--suppressed" : "figure__value"}
        value={suppressed ? "" : String(value)}
        tabIndex={0}
        aria-describedby={tipId}
      >
        {suppressed ? suppressedLabel : `${fmt.format(value)}${unit}`}
        {ci && !suppressed ? <span className="figure__ci" aria-hidden="true">±</span> : null}
      </data>
      <span role="tooltip" id={tipId} className="figure__tip">
        {suppressed ? `Suppressed: fewer than 20 · ${tip}` : tip}
      </span>
    </span>
  );
}
