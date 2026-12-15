import type { Schemas } from "../api/client";

/**
 * "Biggest changes in [county]" (D2): post-processing of published presence releases only.
 *
 * Default comparison: mean of the last 4 weekly releases against the mean of the 4 before (robust to
 * the noise in any single week); or week on week. The margin of error of the difference uses each
 * release's own noise level: a release's 95% half-width h comes from Laplace noise with scale
 * b = h / ln(20) (02 §4: half-width = scale × ln(1/α), α = 0.05), so its variance is 2b².
 * Releases are independent, so Var(mean of n) = Σ 2bᵢ² / n², Var(difference) = Var(recent) + Var(previous),
 * and the approx. 95% margin is 1.96 × √Var(difference) (normal approximation, labelled "approx.").
 */
type Presence = Schemas["Presence"];
type Row = Schemas["PresenceRow"];

export type Comparison = "4v4" | "wow";
export const WINDOW: Record<Comparison, number> = { "4v4": 4, wow: 1 };
const LN20 = Math.log(20);
const Z95 = 1.96;

export type Change = {
  unitId: string;
  name: string;
  merged: boolean;
  recentMean: number;
  previousMean: number;
  diff: number;
  pct: number | null;
  /** approx. 95% margin of error of `diff` */
  margin: number;
  /** |diff| is within the margin: the change may be noise */
  withinMargin: boolean;
};
export type NotRanked = { unitId: string; name: string; reason: "hidden" | "missing" };
export type Ranking = { changes: Change[]; notEnoughData: NotRanked[]; recent: Presence[]; previous: Presence[] };

const suppressed = (r: Row) => r.display_value.startsWith("<");
const variance = (rows: Row[]) => rows.reduce((s, r) => s + 2 * (r.ci95_halfwidth / LN20) ** 2, 0) / rows.length ** 2;
const mean = (rows: Row[]) => rows.reduce((s, r) => s + r.value, 0) / rows.length;

/**
 * Rank the county's areas by size of change. `weeks` are consecutive weekly releases, oldest first,
 * ending at the week being looked at; the last 2 × window are used. Clear changes come first, largest
 * percentage change first (rises and falls alike); changes within the margin of error follow.
 */
export function rankChanges(weeks: readonly Presence[], countyCode: number, comparison: Comparison): Ranking | null {
  const n = WINDOW[comparison];
  if (weeks.length < 2 * n) return null;
  const used = weeks.slice(-2 * n);
  const previous = used.slice(0, n);
  const recent = used.slice(n);
  const byWeek = (ws: Presence[]) => ws.map((w) => new Map(w.rows.map((r) => [r.unit_id, r])));
  const rMaps = byWeek(recent);
  const pMaps = byWeek(previous);
  const units = (recent.at(-1)?.rows ?? []).filter((r) => r.county_code === countyCode);
  const changes: Change[] = [];
  const notEnoughData: Ranking["notEnoughData"] = [];
  for (const u of units) {
    const rRows = rMaps.map((m) => m.get(u.unit_id)).filter((r): r is Row => r !== undefined);
    const pRows = pMaps.map((m) => m.get(u.unit_id)).filter((r): r is Row => r !== undefined);
    if (rRows.length < n || pRows.length < n || [...rRows, ...pRows].some(suppressed)) {
      notEnoughData.push({ unitId: u.unit_id, name: u.unit_name, reason: rRows.length < n || pRows.length < n ? "missing" : "hidden" });
      continue;
    }
    const recentMean = mean(rRows);
    const previousMean = mean(pRows);
    const diff = recentMean - previousMean;
    const margin = Z95 * Math.sqrt(variance(rRows) + variance(pRows));
    changes.push({
      unitId: u.unit_id,
      name: u.unit_name,
      merged: u.merged,
      recentMean,
      previousMean,
      diff,
      pct: previousMean > 0 ? (diff / previousMean) * 100 : null,
      margin,
      withinMargin: Math.abs(diff) <= margin,
    });
  }
  changes.sort((a, b) => Number(a.withinMargin) - Number(b.withinMargin) || Math.abs(b.pct ?? 0) - Math.abs(a.pct ?? 0));
  return { changes, notEnoughData, recent, previous };
}
