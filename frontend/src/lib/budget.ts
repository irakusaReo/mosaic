import type { Schemas } from "../api/client";

export type YearTotal = { year: number; spent: number; cap: number; releases: number };

/**
 * UX-09: one year's privacy budget, summed across datasets. Under basic composition (02-DP-SPEC §2)
 * privacy loss adds up across every release that could include the same phone line, so the total
 * per phone line for a year is the sum of what each dataset spent. Caps are summed over every capped dataset,
 * the same total as the Trust page's "together the caps allow". Defaults to the latest year in the ledger. Non-DP releases (ε = 0) add nothing.
 */
export function yearTotal(budget: Schemas["Budget"], year?: number): YearTotal | null {
  const years = budget.datasets.flatMap((d) => d.years.map((y) => y.year));
  if (years.length === 0) return null;
  const target = year ?? Math.max(...years);
  let spent = 0;
  let cap = 0;
  let releases = 0;
  for (const d of budget.datasets) {
    cap += d.annual_cap;
    const y = d.years.find((x) => x.year === target);
    if (!y) continue;
    spent += y.spent;
    releases += y.releases;
  }
  return { year: target, spent, cap, releases };
}
