import type { Schemas } from "../api/client";
import { roundEstimate } from "./calibration";

/**
 * Plain-language summary sentences built only from figures in an API response (UX-02, UX-12).
 * A sentence is a list of tokens: text, or a number with its source, which the UI renders through <Figure>.
 * No free-text claims: every number comes from the response, rounded, with its range.
 */
export type NumberToken = { value: number; source: string; digits?: number; unit?: string; note?: string };
/** Text that names the user's own input (e.g. "Site 2"), labelled with where it came from. */
export type LabelToken = { text: string; source: string };
export type Token = string | NumberToken | LabelToken;

export const tokensToText = (tokens: readonly Token[]): string =>
  tokens
    .map((t) =>
      typeof t === "string" ? t : "text" in t ? t.text : `${t.value.toLocaleString("en-GB", { maximumFractionDigits: t.digits ?? 0, minimumFractionDigits: t.digits ?? 0 })}${t.unit ?? ""}`,
    )
    .join("");

type Facility = Schemas["FacilityResult"];
type Band = Schemas["Band"];
const SCENARIO = "scenario";
const ROUNDED = "Rounded median of the seeded runs";
const RANGE = "Rounded 5th to 95th percentile of the seeded runs";

/** "about 37,000 (32,000 to 43,000)", or null when the band is suppressed. */
function about(b: Band): Token[] | null {
  if (b.p50 === null || b.p5 === null || b.p95 === null) return null;
  return [
    "about ",
    { value: roundEstimate(b.p50), source: SCENARIO, note: ROUNDED },
    " (",
    { value: roundEstimate(b.p5), source: SCENARIO, note: RANGE },
    " to ",
    { value: roundEstimate(b.p95), source: SCENARIO, note: RANGE },
    ")",
  ];
}

const siteName = (n: number, names: readonly (string | null)[]): LabelToken => {
  const name = names[n - 1];
  return { text: name ? `Site ${String(n)} (${name})` : `Site ${String(n)}`, source: "your pin" };
};

/**
 * Clinic placement: which site covers the most people (the API's best_site), in drought when that has
 * run, else in normal conditions, with the other condition alongside and all sites together.
 */
export function facilitySummary(normal: Facility | undefined, drought: Facility | undefined, names: readonly (string | null)[] = []): Token[] | null {
  const main = drought ?? normal;
  if (!main || main.best_site === null) return null;
  const best = main.best_site;
  const site = main.sites.find((s) => s.site === best);
  const mainBand = site ? about(site.population) : null;
  if (!site || !mainBand) return null;
  const cond = main.condition === "drought" ? "in drought" : "in normal conditions";
  const out: Token[] = [siteName(best, names), ` covers the most people ${cond}: `, ...mainBand, "."];
  const other = main === drought ? normal : undefined;
  const otherSite = other?.sites.find((s) => s.site === best);
  const otherBand = otherSite ? about(otherSite.population) : null;
  if (otherBand) out.push(" In normal conditions it covers ", ...otherBand, ".");
  if (main.sites.length > 1) {
    const all = about(main.combined);
    if (all) out.push(" All ", { text: String(main.sites.length), source: "your pin" }, " sites together cover ", ...all, ` ${cond}.`);
  }
  return out;
}

type Backtest = Schemas["TwinBacktest"];

/** The twin back-test in plain words, from its own figures and targets (UX-12). */
export function backtestSummary(bt: Backtest): Token[] {
  const rhoTarget = bt.targets.spearman_rho;
  const covTarget = bt.targets.coverage;
  const out: Token[] = [
    "When the twin replayed a past drought, its order of which areas changed most matched the published data with a rank agreement of ",
    { value: bt.spearman_rho, source: "twin-backtest", digits: 2 },
  ];
  if (typeof rhoTarget === "number") out.push(" (target ", { value: rhoTarget, source: "twin-backtest", digits: 1 }, ")");
  out.push(", and ", { value: Math.round(bt.coverage * 100), source: "twin-backtest", unit: "%" }, " of areas fell inside its range");
  if (typeof covTarget === "number") out.push(" (target ", { value: Math.round(covTarget * 100), source: "twin-backtest", unit: "%" }, ")");
  out.push(bt.met ? ". Its results held up in this test." : ". Use it to compare options, not to forecast exact numbers.");
  return out;
}
