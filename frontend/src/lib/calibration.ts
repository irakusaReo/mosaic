import type { Schemas } from "../api/client";

/**
 * Typed reads of the calibration artefact (04 §3), whose schema is loose in the API contract.
 * These are model estimates of residents averaged over all published weeks: shown beside phone-line
 * counts as "≈ N people (model estimate)", never in place of them (D1).
 */
type Calibration = Schemas["Calibration"];
const num = (v: unknown): number | null => (typeof v === "number" && Number.isFinite(v) ? v : null);

export const nationalPeople = (c: Calibration): number | null => num(c.national.pop_est);

export const countyPeople = (c: Calibration, countyCode: number): number | null => {
  const row = c.counties.find((r) => r.county_code === countyCode);
  return row ? num(row.pop_est) : null;
};

/** Round a people estimate for display: to 3 significant figures, since it is a model estimate. */
export const roundEstimate = (n: number): number => {
  if (n === 0) return 0;
  const p = Math.pow(10, Math.floor(Math.log10(Math.abs(n))) - 2);
  return Math.round(n / p) * p;
};
