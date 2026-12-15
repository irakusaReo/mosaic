import type { Schemas } from "../../api/client";
import { Figure } from "../Figure";

type Card = Schemas["ForecastScorecard"];
type Median = { damped_ets: { mase: number }; seasonal_naive: { mase: number } };
type CountyRow = { county_code: number; county_name: string; n_units: number; pct_units_beating_baseline: number; median: Median };

/** 07 /forecasts scorecard with a plain-language reading (source: the forecast scorecard artefact). */
export function Scorecard({ card, countyCode }: { card: Card; countyCode: number | null }) {
  const nat = card.national as { n_units: number; pct_units_beating_baseline: number; median: Median };
  const target = (card.target as { pct_units_beating_baseline: number }).pct_units_beating_baseline;
  const county = (card.counties as CountyRow[]).find((c) => c.county_code === countyCode);
  const met = nat.pct_units_beating_baseline >= target;
  const src = "Forecast scorecard (synthetic)";
  return (
    <section className="ds-card scorecard" aria-labelledby="scorecard-title" data-source={src}>
      <h2 id="scorecard-title" className="ds-card__title">
        Back-test scorecard
      </h2>
      <p className="scorecard__headline">
        <Figure value={nat.pct_units_beating_baseline} digits={1} unit="%" source={src} /> of <Figure value={nat.n_units} source={src} /> units
      </p>
      <p>
        In rolling back-tests, the damped-trend forecast was more accurate than the simple “same week last season” baseline for this share of areas (target{" "}
        <Figure value={target} unit="%" source={src} />, {met ? "met" : "not met"}). Median error score (MASE, lower is better):{" "}
        <Figure value={nat.median.damped_ets.mase} digits={2} source={src} /> against <Figure value={nat.median.seasonal_naive.mase} digits={2} source={src} /> for the baseline.
      </p>
      {county ? (
        <p>
          In {county.county_name}, the forecast beat the baseline for <Figure value={county.pct_units_beating_baseline} digits={1} unit="%" source={src} /> of its{" "}
          <Figure value={county.n_units} source={src} /> units.
        </p>
      ) : null}
      <p className="muted scorecard__note">{sentence(card.honesty_note)}</p>
    </section>
  );
}

const sentence = (s: string) => {
  const t = s.trim();
  return t ? `${t.charAt(0).toUpperCase()}${t.slice(1)}${/[.!?]$/.test(t) ? "" : "."}` : t;
};
