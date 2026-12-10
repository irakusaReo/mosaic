import type { Schemas } from "../../api/client";
import { Figure } from "../Figure";

export type Band = Schemas["Band"];
export const SCENARIO_SOURCE = "scenario";

/**
 * One p5–p95 band with a p50 tick on a shared scale (05 §3 "results with bands"). The bar is
 * decorative; the numbers come from <Figure> beside it, so screen readers get the values.
 */
export function BandBar({ band, max, token = "--seq-3", min = 0 }: { band: Band; max: number; token?: string; min?: number }) {
  if (band.p50 === null || band.p5 === null || band.p95 === null || max <= min) return <span className="band-bar band-bar--empty" aria-hidden="true" />;
  const x = (v: number) => Math.max(0, Math.min(100, ((v - min) / (max - min)) * 100));
  const zero = min < 0 ? x(0) : null;
  return (
    <svg className="band-bar" viewBox="0 0 100 12" preserveAspectRatio="none" aria-hidden="true" focusable="false">
      {zero !== null ? <line x1={zero} x2={zero} y1={0} y2={12} className="band-bar__zero" /> : null}
      <rect x={x(band.p5)} y={3} width={Math.max(0.6, x(band.p95) - x(band.p5))} height={6} rx={2} style={{ fill: `var(${token})`, opacity: 0.35 }} />
      <rect x={Math.max(0, x(band.p50) - 0.6)} y={0} width={1.2} height={12} style={{ fill: `var(${token})` }} />
    </svg>
  );
}

/** "p50 (p5 to p95)" with each number through <Figure>; suppressed bands read "<5,000". */
export function BandFigures({ band, unit = "", digits = 0, signed = false, floor = 5000 }: { band: Band; unit?: string; digits?: number; signed?: boolean; floor?: number }) {
  if (band.p50 === null) return <Figure value={null} source={SCENARIO_SOURCE} threshold={floor} note="Below minimum population" />;
  return (
    <span className="band-figures">
      <Figure value={band.p50} source={SCENARIO_SOURCE} unit={unit} digits={digits} signed={signed} note="Median of seeded replications" />
      <span className="muted band-figures__range">
        {" ("}
        <Figure value={band.p5} source={SCENARIO_SOURCE} unit={unit} digits={digits} signed={signed} note="5th percentile" compact={false} />
        {" to "}
        <Figure value={band.p95} source={SCENARIO_SOURCE} unit={unit} digits={digits} signed={signed} note="95th percentile" />
        {")"}
      </span>
    </span>
  );
}
