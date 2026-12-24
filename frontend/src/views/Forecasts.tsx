import { useMemo, useState } from "react";
import { useSearchParams } from "react-router";

import { useAlerts, useCounties, usePresenceSeries, useScorecard, useUnits } from "../api/hooks";
import { AlertFeed, alertThreshold } from "../components/ai/AlertFeed";
import { Term } from "../components/Term";
import { Scorecard } from "../components/ai/Scorecard";
import { SeriesChart } from "../components/charts/SeriesChart";
import { Empty, ErrorState, Loading } from "../components/data/States";
import { UnitMap } from "../components/map/UnitMap";
import { EconomicNotice } from "../components/economic/EconomicNotice";
import { isEconomicAlert } from "../content/economic";
import type { RouteDef } from "../routes";
import { PageHeader } from "../components/PageHeader";

const HIGHLIGHT = "--div-pos-2";
const OTHER = "--div-mid";

export function Forecasts({ route }: { route: RouteDef }) {
  const [params, setParams] = useSearchParams();
  const units = useUnits();
  const counties = useCounties();
  const alerts = useAlerts();
  const scorecard = useScorecard();

  const countyName = useMemo(() => {
    const m = new Map<number, string>();
    for (const f of counties.data?.features ?? []) m.set(f.properties.county_code, f.properties.county_name);
    return m;
  }, [counties.data]);
  const options = useMemo(
    () =>
      (units.data?.features ?? [])
        .map((f) => ({ ...f.properties, label: `${f.properties.unit_name} (${countyName.get(f.properties.county_code) ?? "county"})` }))
        .sort((a, b) => a.label.localeCompare(b.label)),
    [units.data, countyName],
  );

  const alertList = useMemo(() => alerts.data?.alerts ?? [], [alerts.data]);
  const [kind, setKind] = useState<"people" | "economic" | null>(null);
  const latestAlert = alertList.filter((a) => !isEconomicAlert(a.type)).sort((a, b) => b.peak_week.localeCompare(a.peak_week))[0];
  const fallbackUnit = options.find((o) => o.unit_id === latestAlert?.peak_unit) ?? options[0];
  const unitId = params.get("unit") ?? fallbackUnit?.unit_id ?? "";
  const alertId = params.get("alert");
  const chosenAlert = alertList.find((a) => a.id === alertId) ?? null;
  const economic = (kind ?? (chosenAlert && isEconomicAlert(chosenAlert.type) ? "economic" : "people")) === "economic";
  const feed = alertList.filter((a) => isEconomicAlert(a.type) === economic);
  const unit = options.find((o) => o.unit_id === unitId);
  const series = usePresenceSeries(unitId);
  const [query, setQuery] = useState("");

  const set = (patch: Record<string, string | null>) => {
    const next = new URLSearchParams(params);
    for (const [k, v] of Object.entries(patch)) {
      if (v === null) next.delete(k);
      else next.set(k, v);
    }
    setParams(next, { replace: true });
  };

  const eventWeeks = useMemo(() => alertList.filter((a) => a.units.includes(unitId)).flatMap((a) => a.weeks), [alertList, unitId]);
  const tokens = useMemo(() => {
    const t: Record<string, string> = {};
    const on = new Set(chosenAlert?.units ?? []);
    // an economic alert is about a whole county, so all of it is highlighted
    const whole = new Set(chosenAlert && isEconomicAlert(chosenAlert.type) ? chosenAlert.county_codes : []);
    for (const o of options) t[o.unit_id] = on.has(o.unit_id) || whole.has(o.county_code) ? HIGHLIGHT : OTHER;
    return t;
  }, [options, chosenAlert]);

  // The mini map zooms to the counties of the chosen alert (remounted per alert, so it refits).
  const miniUnits = useMemo(() => {
    if (!units.data || !chosenAlert) return units.data;
    const codes = new Set(chosenAlert.county_codes);
    return { ...units.data, features: units.data.features.filter((f) => codes.has(f.properties.county_code)) };
  }, [units.data, chosenAlert]);

  const pick = (text: string) => {
    setQuery(text);
    const q = text.trim().toLowerCase();
    const hit = options.find((o) => o.label.toLowerCase() === q) ?? (q.length > 2 ? options.find((o) => o.label.toLowerCase().includes(q)) : undefined);
    if (hit && options.find((o) => o.label.toLowerCase() === q)) set({ unit: hit.unit_id });
  };

  return (
    <section className="page page--wide" aria-labelledby="page-title">
      <PageHeader route={route} />

      <div className="forecast-layout">
        <div className="forecast-main">
          <div className="unit-picker">
            <label htmlFor="unit-search">Find an area by sub-county or county</label>
            <input
              id="unit-search"
              type="search"
              list="unit-options"
              placeholder={unit ? unit.label : "Type a sub-county or county"}
              value={query}
              onChange={(e) => { pick(e.target.value); }}
              autoComplete="off"
            />
            <datalist id="unit-options">
              {options.map((o) => (
                <option key={o.unit_id} value={o.label} />
              ))}
            </datalist>
            {unit ? (
              <p className="muted unit-picker__current">
                Showing {unit.label}
                {unit.merged ? ", an area combined from small sub-counties to protect privacy" : ""}
                {params.get("unit") === null && !alertId && latestAlert?.peak_unit === unit.unit_id ? ", because it had the latest alert" : ""}.
              </p>
            ) : null}
          </div>

          {series.isError ? (
            <ErrorState error={series.error} what="this area's weekly counts" onRetry={() => void series.refetch()} />
          ) : series.isPending || !unit ? (
            <Loading label="Loading the series…" height={340} />
          ) : (
            <SeriesChart series={series.data} eventWeeks={eventWeeks} title={`Estimated phone lines seen at night in ${unit.label}, week by week (scaled estimate, synthetic)`} />
          )}

          {scorecard.isError ? (
            <ErrorState error={scorecard.error} what="the scorecard" onRetry={() => void scorecard.refetch()} />
          ) : scorecard.isPending ? (
            <Loading label="Loading the scorecard…" />
          ) : (
            <Scorecard card={scorecard.data} countyCode={unit?.county_code ?? null} />
          )}
        </div>

        <aside className="forecast-side" aria-labelledby="alerts-title">
          <h2 id="alerts-title" className="ds-card__title">
            Alert feed
          </h2>
          {alerts.isError ? (
            <ErrorState error={alerts.error} what="the alerts" onRetry={() => void alerts.refetch()} />
          ) : alerts.isPending || units.isPending ? (
            <Loading label="Loading alerts…" />
          ) : alertList.length === 0 ? (
            <Empty title="No alerts">No week stood out from its forecast.</Empty>
          ) : (
            <>
              <fieldset className="segmented">
                <legend>Alerts about</legend>
                {(["people", "economic"] as const).map((k) => (
                  <label key={k} className={(k === "economic") === economic ? "segmented__opt segmented__opt--on" : "segmented__opt"}>
                    <input type="radio" name="alert-kind" checked={(k === "economic") === economic} onChange={() => { setKind(k); set({ alert: null }); }} />
                    {k === "people" ? "People and network" : "M-PESA activity"}
                  </label>
                ))}
              </fieldset>
              {economic ? <EconomicNotice compact /> : null}
              {miniUnits ? (
                <div className="mini-map">
                  <UnitMap
                    key={chosenAlert?.id ?? "all"}
                    units={miniUnits}
                    tokens={tokens}
                    selected={chosenAlert && !isEconomicAlert(chosenAlert.type) ? chosenAlert.peak_unit : null}
                    onSelect={(id) => { set({ unit: id }); }}
                    tooltip={(id) => options.find((o) => o.unit_id === id)?.label ?? id}
                    label={chosenAlert ? `Map of release units; the units of alert ${chosenAlert.id} are highlighted` : "Map of release units; choose an alert to highlight its units"}
                  />
                  <p className="muted map-note">{chosenAlert ? isEconomicAlert(chosenAlert.type) ? `Showing ${chosenAlert.counties.join(", ")}. This alert is about the whole county.` : `Showing ${chosenAlert.counties.join(", ")}; areas highlighted: ${chosenAlert.unit_names.join(", ")}.` : "Choose an alert to highlight its areas."}</p>
                </div>
              ) : null}
              {feed.length === 0 ? <Empty title="No alerts of this kind" /> : null}
              <AlertFeed alerts={feed} threshold={alertThreshold(alerts.data.method)} selected={alertId} onSelect={(id) => {
                const a = alertList.find((x) => x.id === id);
                set({ alert: id === alertId ? null : id, unit: a && !isEconomicAlert(a.type) ? a.peak_unit : unitId });
              }} />
              <p className="muted">
                The <Term id="unusualness" /> says how far a week is from typical weeks. Alerts are computed from privacy-protected releases of synthetic data, so a
                single flag can be noise.
              </p>
            </>
          )}
        </aside>
      </div>
    </section>
  );
}
