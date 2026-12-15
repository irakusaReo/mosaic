/**
 * County figures for the place picker's detail panel: post-processing of one published release,
 * summed over the county's areas. No new release and no new noise.
 *
 * Presence: total = sum of the published area values; hidden ("<20") areas are left out and counted.
 * Approx. 95% margin: each area's half-width h comes from Laplace noise with scale b = h / ln 20
 * (02 §4), variance 2b²; areas are independent, so the variances add and the margin is
 * 1.96 × √(Σ 2bᵢ²) (normal approximation, as in lib/changes.ts; labelled "approx.").
 */
const LN20 = Math.log(20);
const Z95 = 1.96;

type PresenceRow = { county_code: number; value: number; ci95_halfwidth: number; display_value: string };
type NetworkRow = { county_code: number; sites: number; availability_pct: number; peak_load_pct: number };

export type CountyPresence = { total: number; margin: number; areas: number; hidden: number };

export function countyPresence(rows: readonly PresenceRow[], county: number): CountyPresence | null {
  const mine = rows.filter((r) => r.county_code === county);
  if (mine.length === 0) return null;
  const shown = mine.filter((r) => !r.display_value.startsWith("<"));
  const variance = shown.reduce((s, r) => s + 2 * (r.ci95_halfwidth / LN20) ** 2, 0);
  return {
    total: shown.reduce((s, r) => s + r.value, 0),
    margin: Z95 * Math.sqrt(variance),
    areas: shown.length,
    hidden: mine.length - shown.length,
  };
}

/** Network KPIs (not about people, no noise): total sites and the site-weighted average. */
export function countyNetwork(rows: readonly NetworkRow[], county: number, key: "availability_pct" | "peak_load_pct"): { sites: number; average: number; areas: number } | null {
  const mine = rows.filter((r) => r.county_code === county);
  const sites = mine.reduce((s, r) => s + r.sites, 0);
  if (mine.length === 0 || sites === 0) return null;
  return { sites, average: mine.reduce((s, r) => s + r[key] * r.sites, 0) / sites, areas: mine.length };
}
