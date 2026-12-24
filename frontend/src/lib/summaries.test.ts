import type { Schemas } from "../api/client";
import FX from "../test/fixtures.json";
import { backtestSummary, facilitySummary, tokensToText } from "./summaries";

const normal = FX["twin:facility:normal"] as unknown as Schemas["FacilityResult"];
const drought = FX["twin:facility:drought"] as unknown as Schemas["FacilityResult"];

describe("facilitySummary (UX-02)", () => {
  it("names the API's best site with its rounded median and range, from the response only", () => {
    // fixture: site 2 has the highest median, 43,025.7 (36,721.9 to 60,035.9); combined 102,061.0 (84,150.3 to 121,572.6)
    const t = facilitySummary(normal, undefined, [null, "Loima", null]);
    expect(t && tokensToText(t)).toBe(
      "Site 2 (Loima) covers the most people in normal conditions: about 43,000 (36,700 to 60,000). All 3 sites together cover about 102,000 (84,100 to 122,000) in normal conditions.",
    );
  });

  it("leads with drought when it has run, and gives normal conditions for the same site", () => {
    const t = facilitySummary(normal, drought);
    if (!t) throw new Error("no summary");
    const best = drought.best_site ?? 0;
    expect(tokensToText(t)).toMatch(new RegExp(`^Site ${String(best)} covers the most people in drought: about [\\d,]+ \\([\\d,]+ to [\\d,]+\\)\\. In normal conditions it covers about`));
    // every number is a token with a source, never baked into the text
    for (const tok of t) if (typeof tok === "string") expect(tok).not.toMatch(/\d{2,}/);
  });

  it("returns nothing when there is no best site", () => {
    expect(facilitySummary(undefined, undefined)).toBeNull();
    expect(facilitySummary({ ...normal, best_site: null }, undefined)).toBeNull();
  });
});

describe("backtestSummary (UX-12)", () => {
  it("states the figures against their targets and the honest reading when targets are not met", () => {
    const bt = { ...(FX["twin:backtest"] as unknown as Schemas["TwinBacktest"]), spearman_rho: 0.08, coverage: 0.45, targets: { spearman_rho: 0.6, coverage: 0.7 }, met: false };
    expect(tokensToText(backtestSummary(bt))).toBe(
      "When the twin replayed a past drought, its order of which areas changed most matched the published data with a rank agreement of 0.08 (target 0.6), and 45% of areas fell inside its range (target 70%). Use it to compare options, not to forecast exact numbers.",
    );
  });
});
