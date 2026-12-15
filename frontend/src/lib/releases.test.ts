import type { Schemas } from "../api/client";
import { filterReleases, latestPerDataset, sortReleases } from "./releases";

const r = (release_id: string, dataset: Schemas["ReleaseSummary"]["dataset"], period_start: string): Schemas["ReleaseSummary"] => ({
  release_id,
  dataset,
  period_start,
  period_end: period_start,
  epsilon: 1,
  rows: 1,
  restricted: false,
  file_sha256: "",
});
// API order: by dataset, then period
const ITEMS = [
  r("P1", "presence_weekly", "2026-11-16"),
  r("P2", "presence_weekly", "2026-11-23"),
  r("O1", "od_monthly", "2026-10-01"),
  r("N1", "network_weekly", "2026-11-16"),
  r("N2", "network_weekly", "2026-11-23"),
];

describe("sortReleases (UX-06)", () => {
  it("puts the newest period first and keeps dataset order within a period", () => {
    expect(sortReleases(ITEMS, "newest").map((x) => x.release_id)).toEqual(["P2", "N2", "P1", "N1", "O1"]);
  });
  it("can list the oldest first", () => {
    expect(sortReleases(ITEMS, "oldest").map((x) => x.release_id)).toEqual(["O1", "P1", "N1", "P2", "N2"]);
  });
  it("does not change the input", () => {
    sortReleases(ITEMS, "newest");
    expect(ITEMS[0]?.release_id).toBe("P1");
  });
});

describe("latestPerDataset", () => {
  it("keeps the newest release of each dataset, in dataset order", () => {
    expect(latestPerDataset([...ITEMS].reverse()).map((x) => x.release_id)).toEqual(["P2", "O1", "N2"]);
  });
});

describe("filterReleases", () => {
  it("matches the API's rules: dataset, and period start within from..to inclusive", () => {
    expect(filterReleases(ITEMS, { dataset: "network_weekly" }).map((x) => x.release_id)).toEqual(["N1", "N2"]);
    expect(filterReleases(ITEMS, { from: "2026-11-16", to: "2026-11-16" }).map((x) => x.release_id)).toEqual(["P1", "N1"]);
    expect(filterReleases(ITEMS, {})).toHaveLength(5);
  });
});
