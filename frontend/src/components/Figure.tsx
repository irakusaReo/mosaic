import { createContext, useContext, useId } from "react";

import { SYNTHETIC_SOURCE } from "../config";

export type FigureProps = {
  /** The number to show. `null` means the cell was suppressed (shown as "<20", never a value). */
  value: number | null;
  /** A release ID, "synthetic", a fact ID (F-xx), or a named source such as "ledger". */
  source: string;
  /** Optional 95% confidence interval [low, high] for the tooltip. */
  ci?: readonly [number, number];
  /** Fraction digits (default 0). */
  digits?: number;
  /** Unit text after the number, e.g. "%" or " SIMs". */
  unit?: string;
  /** Show a + sign for positive values (changes). */
  signed?: boolean;
  /** Display threshold from the release manifest; a suppressed value shows "<threshold". */
  threshold?: number;
  /** Extra tooltip context, e.g. "Merged unit". */
  note?: string;
  /** Keep the value for assistive tech and the tooltip only (dense cells such as a heatmap). */
  compact?: boolean;
  /** Set false when a parent (e.g. a grid cell) manages focus. Defaults to the nearest <FigureTabStops>. */
  focusable?: boolean;
};

const NAMED_SOURCES: Record<string, string> = {
  ledger: "Privacy budget ledger",
  audit: "Signed audit log",
  catalogue: "Release catalogue",
  report: "National report (built from releases)",
  scenario: "Twin scenario output (synthetic, derived from DP releases): scenario, not prediction",
  "twin-backtest": "Twin back-test (data/artifacts/twin/backtest.json)",
  alerts: "Anomaly alerts (data/artifacts/ai/alerts.json, computed from DP releases)",
  config: "Published settings (config/mosaic.yaml)",
  "economic-forecast": "Model estimate from published M-PESA releases (data/artifacts/ai/economic_forecasts.parquet): not a release",
  "economic-backtest": "Economic back-test (data/artifacts/twin/econ_backtest.json)",
  elasticities: "Effects estimated from published M-PESA releases (data/artifacts/twin/econ_elasticities.json)",
  calibration: "Calibrated population estimate (model estimate from DP releases, data/artifacts/ai/calibration.json)",
};

const formatter = (digits: number, signed: boolean) =>
  new Intl.NumberFormat("en-GB", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
    signDisplay: signed ? "exceptZero" : "auto",
  });

/**
 * Inside dense tables and grids, numbers are not separate tab stops (UX-15): wrap the table in
 * <FigureTabStops value={false}>. The tooltip still shows on hover and is the number's accessible description.
 */
export const FigureTabStops = createContext(true);

export function sourceLabel(source: string): string {
  if (source === SYNTHETIC_SOURCE) return "Synthetic demo data";
  if (source.startsWith("MOS-")) return `Release ${source}`;
  if (/^F-\d+$/.test(source)) return `Verified fact ${source}`;
  return NAMED_SOURCES[source] ?? source;
}

/**
 * The only component allowed to render a number in a data view (07 "Data and state").
 * Shows the value with tabular numerals and a tooltip naming its source and, when given,
 * its 95% confidence interval. The tooltip text is also exposed to assistive tech.
 */
export function Figure({
  value,
  source,
  ci,
  digits = 0,
  unit = "",
  signed = false,
  threshold = 20,
  note,
  compact = false,
  focusable,
}: FigureProps) {
  const tipId = useId();
  const tabStops = useContext(FigureTabStops);
  const canFocus = focusable ?? tabStops;
  const fmt = formatter(digits, signed);
  const plain = formatter(digits, false);
  const suppressed = value === null;
  // a suppressed value never gets an interval: its bounds would give the hidden number back
  const ciText = ci && !suppressed ? `margin of error (95%) ${plain.format(ci[0])}${unit} to ${plain.format(ci[1])}${unit}` : null;
  const tip = [
    suppressed ? `Hidden to protect privacy: fewer than ${plain.format(threshold)}` : null,
    sourceLabel(source),
    ciText,
    note ?? null,
  ]
    .filter(Boolean)
    .join(" · ");
  const shown = suppressed ? `<${plain.format(threshold)}` : `${fmt.format(value)}${unit}`;

  return (
    <span
      className={compact ? "figure figure--compact" : "figure"}
      data-figure=""
      data-source={source}
      data-suppressed={suppressed || undefined}
    >
      <data
        className={suppressed ? "figure__value figure__value--suppressed" : "figure__value"}
        value={suppressed ? "" : String(value)}
        tabIndex={canFocus ? 0 : undefined}
        aria-describedby={tipId}
      >
        {shown}
        {ci && !suppressed && !compact ? (
          <span className="figure__ci" aria-hidden="true">
            ±
          </span>
        ) : null}
      </data>
      <span role="tooltip" id={tipId} className="figure__tip">
        {tip}
      </span>
    </span>
  );
}
