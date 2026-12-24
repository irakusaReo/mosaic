import type { Schemas } from "../api/client";

type Summary = Schemas["ReleaseSummary"];
export type Order = "newest" | "oldest";

/** Dataset order used to break ties between releases of the same period (matches the API's order). */
const DATASET_ORDER = ["presence_weekly", "od_monthly", "network_weekly", "mpesa_index_weekly", "mpesa_category_weekly", "mpesa_bands_monthly"];
const rank = (d: string) => {
  const i = DATASET_ORDER.indexOf(d);
  return i < 0 ? DATASET_ORDER.length : i;
};

/** UX-06: the catalogue lists the newest releases first by default; ties keep the dataset order. */
export function sortReleases(items: readonly Summary[], order: Order): Summary[] {
  return [...items].sort((a, b) => {
    const byPeriod = a.period_start.localeCompare(b.period_start);
    const p = order === "newest" ? -byPeriod : byPeriod;
    return p !== 0 ? p : rank(a.dataset) - rank(b.dataset);
  });
}

/** The catalogue filters, applied in the browser with the API's rules (dataset; period start within from..to). */
export function filterReleases(items: readonly Summary[], f: { dataset?: string; from?: string; to?: string }): Summary[] {
  return items.filter((r) => (!f.dataset || r.dataset === f.dataset) && (!f.from || r.period_start >= f.from) && (!f.to || r.period_start <= f.to));
}

/** The newest release of each dataset, in dataset order (the "Latest releases" strip). */
export function latestPerDataset(items: readonly Summary[]): Summary[] {
  const best = new Map<string, Summary>();
  for (const r of items) {
    const cur = best.get(r.dataset);
    if (!cur || r.period_start > cur.period_start) best.set(r.dataset, r);
  }
  return [...best.values()].sort((a, b) => rank(a.dataset) - rank(b.dataset));
}
