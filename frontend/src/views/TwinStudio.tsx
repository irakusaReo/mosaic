import { lazy, Suspense, useMemo, useState, type ReactNode } from "react";
import { Link, useSearchParams } from "react-router";

import { ApiError } from "../api/client";
import { useScenario, useTwinBacktest, useTwinCounties, useTwinCounty, useUnits, type ScenarioResult } from "../api/hooks";
import { ErrorState, Loading } from "../components/data/States";
import { Figure } from "../components/Figure";
import { SCENARIO_SOURCE } from "../components/twin/BandBar";
import { DisplacementResults, FacilityTable, NetworkResults, RoadResults, SurgeResults } from "../components/twin/Results";
import type { MapMode, Pin } from "../components/twin/TwinMap";
import { Sentence } from "../components/Sentence";
import { contains, interiorPoint } from "../lib/geometry";
import { backtestSummary, facilitySummary } from "../lib/summaries";
import type { RouteDef } from "../routes";
import { PageHeader } from "../components/PageHeader";

// MapLibre (about 1 MB) loads after the page text, so the label and forms show at once.
const TwinMap = lazy(() => import("../components/twin/TwinMap").then((m) => ({ default: m.TwinMap })));

export const SCENARIO_LABEL = "Scenario, not prediction";
/** D3: with no county in the URL, Twin Studio opens on Turkana (the golden-path county), never on an empty view. */
export const DEFAULT_COUNTY = 23;
export const EXAMPLE_SITES = 3;
const MAX_PINS = 3; // config.twin.scenario.max_sites, also enforced by the API (422)

/** 05 §3 library, in the order of 07 /twin. */
export const TABS = [
  { id: "clinic", type: "facility_placement", label: "Clinic placement", hint: "Click the map, or choose an area below, to add up to three sites. Drag a site on the map to move it." },
  { id: "displacement", type: "displacement", label: "Displacement", hint: "Click areas on the map to mark them as affected." },
  { id: "surge", type: "event_surge", label: "Event surge", hint: "Click the area that hosts the event." },
  { id: "road", type: "road_change", label: "Road change", hint: "Click area A, then area B." },
  { id: "network", type: "network_capacity", label: "Network capacity", hint: "No map input: set the growth and run." },
] as const;
type TabId = (typeof TABS)[number]["id"];

const SELECTED = "--seq-3";
const PAIR = { a: "--seq-4", b: "--div-pos-2" } as const;

/** A friendly reading of an API refusal (05 §4 guardrails answer 422 with the reason). */
export function ScenarioError({ error }: { error: unknown }) {
  if (error instanceof ApiError && error.status === 422) {
    return (
      <div className="state state--refused" role="alert">
        <p className="state__title">This scenario was not run</p>
        <p className="state__body">{error.problem?.detail ?? "The inputs are outside what the twin accepts."}</p>
        <p className="state__body muted">Twin Studio runs only the five library scenarios, on inputs within their published ranges.</p>
      </div>
    );
  }
  if (error instanceof ApiError && error.status === 429) {
    return (
      <div className="state state--refused" role="alert">
        <p className="state__title">Too many runs in a short time</p>
        <p className="state__body">Please wait a minute, then run the scenario again.</p>
      </div>
    );
  }
  return <ErrorState error={error} what="the scenario" />;
}

function Field({ id, label, children, help }: { id: string; label: string; children: ReactNode; help?: ReactNode }) {
  return (
    <div className="field twin-field">
      <label htmlFor={id}>{label}</label>
      {children}
      {help ? <p className="muted twin-field__help">{help}</p> : null}
    </div>
  );
}

export function TwinStudio({ route }: { route: RouteDef }) {
  const [params, setParams] = useSearchParams();
  const counties = useTwinCounties();
  const allUnits = useUnits();
  const backtest = useTwinBacktest();
  const run = useScenario();

  const code = Number(params.get("county")) || DEFAULT_COUNTY;
  const tab: TabId = TABS.some((t) => t.id === params.get("tab")) ? (params.get("tab") as TabId) : "clinic";
  const twin = useTwinCounty(code);
  const set = (patch: Record<string, string | null>) => {
    const next = new URLSearchParams(params);
    for (const [k, v] of Object.entries(patch)) {
      if (v === null) next.delete(k);
      else next.set(k, v);
    }
    setParams(next, { replace: true });
  };

  // inputs
  const [query, setQuery] = useState("");
  const [siteUnit, setSiteUnit] = useState("");
  const [pins, setPins] = useState<Pin[]>([]);
  const [radius, setRadius] = useState(25);
  const [condition, setCondition] = useState<"normal" | "drought">("normal");
  const [affected, setAffected] = useState<string[]>([]);
  const [severity, setSeverity] = useState(0.12);
  const [dispType, setDispType] = useState<"drought" | "flood">("drought");
  const [surgeUnit, setSurgeUnit] = useState<string | null>(null);
  const [inflow, setInflow] = useState(5000);
  const [surgeWeeks, setSurgeWeeks] = useState(1);
  const [pair, setPair] = useState<{ a: string | null; b: string | null }>({ a: null, b: null });
  const [friction, setFriction] = useState(30);
  const [growth, setGrowth] = useState(20);
  // results, keyed by tab (clinic also by condition) with the inputs they were run on
  const [results, setResults] = useState<Record<string, { key: string; result: ScenarioResult }>>({});
  const [errorTab, setErrorTab] = useState<string | null>(null);

  const countyRows = useMemo(() => [...(counties.data?.counties ?? [])].sort((a, b) => (a.county_name ?? "").localeCompare(b.county_name ?? "")), [counties.data]);
  const countyUnits = useMemo(() => {
    if (!allUnits.data) return null;
    return { ...allUnits.data, features: allUnits.data.features.filter((f) => f.properties.county_code === code) };
  }, [allUnits.data, code]);
  const unitInfo = useMemo(() => new Map((twin.data?.units ?? []).map((u) => [u.unit_id, u])), [twin.data]);
  const unitName = (id: string | null) => (id ? (unitInfo.get(id)?.unit_name ?? id) : "not chosen");
  const areaOptions = useMemo(() => [...(countyUnits?.features ?? [])].sort((a, b) => a.properties.unit_name.localeCompare(b.properties.unit_name)), [countyUnits]);
  /** The area a site falls in, so sites read "Site 1: Loima" rather than coordinates alone. */
  const areaAt = (p: Pin): string | null => areaOptions.find((f) => contains(f.geometry, p.lon, p.lat))?.properties.unit_name ?? null;
  const pinAt = (unitId: string): Pin | null => {
    const f = areaOptions.find((x) => x.properties.unit_id === unitId);
    const pt = f ? interiorPoint(f.geometry) : null;
    return pt ? { lat: Math.round(pt.lat * 1000) / 1000, lon: Math.round(pt.lon * 1000) / 1000 } : null;
  };
  /** UX-03: place a site without the mouse, at a point inside the chosen area. */
  const addSiteAt = (unitId: string) => {
    const pin = pinAt(unitId);
    if (pin && pins.length < MAX_PINS) setPins([...pins, pin]);
  };
  /** D3: three example sites, in the three areas with the most people in the twin. */
  const exampleSites = () => {
    const top = [...(twin.data?.units ?? [])].filter((u) => !u.suppressed).sort((a, b) => (b.population ?? 0) - (a.population ?? 0)).slice(0, EXAMPLE_SITES);
    const next = top.map((u) => pinAt(u.unit_id)).filter((p): p is Pin => p !== null);
    if (next.length > 0) setPins(next);
  };

  const chooseCounty = (text: string) => {
    setQuery(text);
    const hit = countyRows.find((c) => (c.county_name ?? "").toLowerCase() === text.trim().toLowerCase());
    if (hit) {
      set({ county: String(hit.county_code) });
      setPins([]);
      setAffected([]);
      setSurgeUnit(null);
      setPair({ a: null, b: null });
      setResults({});
      run.reset();
    }
  };

  const active = TABS.find((t) => t.id === tab) ?? TABS[0];
  const inputs: Record<TabId, Record<string, unknown>> = {
    clinic: { points: pins, radius_km: radius, condition },
    displacement: { affected_units: affected, severity, type: dispType },
    surge: { unit_id: surgeUnit, inflow, weeks: surgeWeeks },
    road: { unit_a: pair.a, unit_b: pair.b, friction_reduction_pct: friction },
    network: { growth_pct: growth },
  };
  const slot = (t: TabId, cond = condition) => (t === "clinic" ? `clinic:${cond}` : t);
  const keyOf = (t: TabId, cond = condition) => JSON.stringify(t === "clinic" ? { ...inputs.clinic, condition: cond } : inputs[t]);
  const current = (t: TabId, cond = condition) => {
    const r = results[slot(t, cond)];
    return r && r.key === keyOf(t, cond) ? r.result : undefined;
  };

  const ready: Record<TabId, boolean> = {
    clinic: pins.length > 0,
    displacement: affected.length > 0,
    surge: surgeUnit !== null,
    road: pair.a !== null && pair.b !== null,
    network: true,
  };

  const submit = () => {
    const t = tab;
    const k = keyOf(t);
    const s = slot(t);
    setErrorTab(null);
    run.mutate(
      { county: code, type: active.type, params: inputs[t] },
      {
        onSuccess: (result) => { setResults((r) => ({ ...r, [s]: { key: k, result } })); },
        onError: () => { setErrorTab(t); },
      },
    );
  };

  const onUnitClick = (id: string) => {
    if (tab === "displacement") setAffected((a) => (a.includes(id) ? a.filter((x) => x !== id) : [...a, id]));
    else if (tab === "surge") setSurgeUnit(id);
    else if (tab === "road") setPair((p) => (p.a === null || p.b !== null ? { a: id, b: null } : { a: p.a, b: id }));
  };
  const mode: MapMode = { clinic: "pins", displacement: "units", surge: "unit", road: "pair", network: "none" }[tab] as MapMode;
  const marks = (() => {
    const m: Record<string, string> = {};
    if (tab === "displacement") for (const id of affected) m[id] = SELECTED;
    if (tab === "surge" && surgeUnit) m[surgeUnit] = SELECTED;
    if (tab === "road") {
      if (pair.a) m[pair.a] = PAIR.a;
      if (pair.b) m[pair.b] = PAIR.b;
    }
    return m;
  })();

  const clinicNormal = current("clinic", "normal");
  const clinicDrought = current("clinic", "drought");
  const clinicSummary = facilitySummary(
    clinicNormal?.type === "facility_placement" ? clinicNormal : undefined,
    clinicDrought?.type === "facility_placement" ? clinicDrought : undefined,
    pins.map(areaAt),
  );
  const shownResult = tab === "clinic" ? (condition === "drought" ? clinicDrought : clinicNormal) : current(tab);
  const lastResult = shownResult ?? Object.values(results).at(-1)?.result;
  const best = tab === "clinic" && shownResult?.type === "facility_placement" ? shownResult.best_site : null;
  const surgeMax = surgeUnit ? unitInfo.get(surgeUnit)?.population : undefined;
  const running = run.isPending;
  const floor = twin.data?.min_population_for_any_output ?? 5000;

  return (
    <section className="page page--wide twin-page" aria-labelledby="page-title">
      <PageHeader route={route} compact />
      <p className="twin-label" role="note" data-testid="scenario-label">
        <strong>{SCENARIO_LABEL}.</strong> A simulation built on privacy-protected releases of synthetic data; ranges show the spread over repeated runs.
      </p>

      <div className="twin-setup">
        <div className="twin-setup__county">
          <h2 className="twin-step">Choose a county</h2>
          <div className="unit-picker">
            <label htmlFor="county-search">County</label>
            <input
              id="county-search"
              type="search"
              list="county-options"
              placeholder={twin.data ? twin.data.county_name : "Type a county name, e.g. Turkana"}
              value={query}
              onChange={(e) => { chooseCounty(e.target.value); }}
              autoComplete="off"
            />
            <datalist id="county-options">
              {countyRows.map((c) => (
                <option key={c.county_code} value={c.county_name ?? ""} />
              ))}
            </datalist>
            {counties.isError ? <ErrorState error={counties.error} what="the county list" /> : null}
          </div>

            </div>
        <div className="twin-setup__scenario">
          <h2 className="twin-step">Choose what to plan</h2>
              <div role="tablist" aria-label="Scenario" className="twin-tabs">
                {TABS.map((t) => (
                  <button
                    key={t.id}
                    type="button"
                    role="tab"
                    id={`tab-${t.id}`}
                    aria-selected={t.id === tab}
                    aria-controls="twin-panel"
                    className={t.id === tab ? "twin-tab twin-tab--on" : "twin-tab"}
                    onClick={() => { set({ tab: t.id }); }}
                  >
                    {t.label}
                  </button>
                ))}
              </div>

        </div>
      </div>

      <div className="twin-layout">
        <div className="twin-main">
          <>
              <div role="tabpanel" id="twin-panel" aria-labelledby={`tab-${tab}`} className="twin-panel">
                <h2 className="twin-step">{tab === "clinic" ? "Place sites and set the options" : "Set the inputs"}</h2>
                <p className="muted">{active.hint}</p>
                {twin.isError ? <ErrorState error={twin.error} what="this county's twin" onRetry={() => void twin.refetch()} /> : null}
                {countyUnits && twin.data ? (
                  <Suspense fallback={<Loading label="Loading the county map…" height={420} />}>
                  <TwinMap
                    key={code}
                    units={countyUnits}
                    mode={mode}
                    pins={pins}
                    onPinsChange={setPins}
                    maxPins={MAX_PINS}
                    radiusKm={radius}
                    bestSite={best}
                    marks={marks}
                    onUnitClick={onUnitClick}
                    tooltip={(id) => {
                      const u = unitInfo.get(id);
                      return (
                        <span>
                          <strong>{u?.unit_name ?? id}</strong>
                          <br />
                          {u ? (
                            <>
                              About <Figure value={u.population} source={SCENARIO_SOURCE} threshold={floor} /> people
                              {u.urban ? " (urban)" : " (rural)"}
                            </>
                          ) : null}
                        </span>
                      );
                    }}
                    label={`Map of ${twin.data.county_name}'s release units. ${active.hint}`}
                  />
                  </Suspense>
                ) : (
                  <Loading label="Loading the county map…" height={420} />
                )}

                <form
                  className="twin-form"
                  noValidate
                  onSubmit={(e) => {
                    e.preventDefault();
                    submit();
                  }}
                >
                  {tab === "clinic" ? (
                    <>
                      <div className="twin-pins" aria-live="polite">
                        {pins.length === 0 ? (
                          <p className="muted">No sites yet.</p>
                        ) : (
                          <ul className="twin-pin-list">
                            {pins.map((p, i) => (
                              <li key={`${String(i)}-${String(p.lat)}-${String(p.lon)}`} data-source="your pin">
                                Site {i + 1}: {areaAt(p) ?? "outside the county"} <span className="muted">({p.lat.toFixed(3)}, {p.lon.toFixed(3)})</span>{" "}
                                <button type="button" className="link-button" onClick={() => { setPins(pins.filter((_, j) => j !== i)); }}>
                                  Remove
                                </button>
                              </li>
                            ))}
                          </ul>
                        )}
                      </div>
                      <div className="twin-add-site">
                        <div className="field">
                          <label htmlFor="site-area">Add a site in</label>
                          <select id="site-area" value={siteUnit || (areaOptions[0]?.properties.unit_id ?? "")} onChange={(e) => { setSiteUnit(e.target.value); }}>
                            {areaOptions.map((f) => (
                              <option key={f.properties.unit_id} value={f.properties.unit_id}>
                                {f.properties.unit_name}
                              </option>
                            ))}
                          </select>
                        </div>
                        <button
                          type="button"
                          className="button button--quiet"
                          disabled={pins.length >= MAX_PINS || areaOptions.length === 0}
                          onClick={() => { addSiteAt(siteUnit || (areaOptions[0]?.properties.unit_id ?? "")); }}
                        >
                          Add site
                        </button>
                        <button type="button" className="button button--quiet" disabled={!twin.data || areaOptions.length === 0} onClick={exampleSites}>
                          Example: three sites
                        </button>
                      </div>
                      <p className="muted twin-field__help">A site added from the list goes at a point inside that area. At most three sites.</p>
                      <Field id="radius" label="How far people travel to the clinic (km)" help={<span data-source="config">From 1 to 50 km.</span>}>
                        <div className="week__row">
                          <input id="radius" type="range" min={1} max={50} value={radius} onChange={(e) => { setRadius(Number(e.target.value)); }} />
                          <output htmlFor="radius" data-source="your input">{radius} km</output>
                        </div>
                      </Field>
                      <fieldset className="segmented">
                        <legend>Conditions</legend>
                        {(["normal", "drought"] as const).map((c) => (
                          <label key={c} className={c === condition ? "segmented__opt segmented__opt--on" : "segmented__opt"}>
                            <input type="radio" name="condition" value={c} checked={c === condition} onChange={() => { setCondition(c); }} />
                            {c === "normal" ? "Normal" : "Drought"}
                          </label>
                        ))}
                      </fieldset>
                    </>
                  ) : null}

                  {tab === "displacement" ? (
                    <>
                      <p className="twin-selection">
                        Affected units: {affected.length === 0 ? <span className="muted">none yet</span> : affected.map(unitName).join(", ")}
                      </p>
                      <Field id="severity" label="Severity (share of people displaced)" help={<span data-source="config">From 5% to 50%.</span>}>
                        <div className="week__row">
                          <input id="severity" type="range" min={0.05} max={0.5} step={0.01} value={severity} onChange={(e) => { setSeverity(Number(e.target.value)); }} />
                          <output htmlFor="severity" data-source="your input">{Math.round(severity * 100)}%</output>
                        </div>
                      </Field>
                      <fieldset className="segmented">
                        <legend>Type</legend>
                        {(["drought", "flood"] as const).map((c) => (
                          <label key={c} className={c === dispType ? "segmented__opt segmented__opt--on" : "segmented__opt"}>
                            <input type="radio" name="disp-type" value={c} checked={c === dispType} onChange={() => { setDispType(c); }} />
                            {c === "drought" ? "Drought" : "Flood"}
                          </label>
                        ))}
                      </fieldset>
                    </>
                  ) : null}

                  {tab === "surge" ? (
                    <>
                      <p className="twin-selection">Event unit: {unitName(surgeUnit)}</p>
                      <Field
                        id="inflow"
                        label="Visitors (people)"
                        help={
                          surgeMax ? (
                            <span data-source="config">
                              At most 20% of the unit's population: <Figure value={Math.floor(surgeMax * 0.2)} source={SCENARIO_SOURCE} />.
                            </span>
                          ) : (
                            "At most 20% of the area's population."
                          )
                        }
                      >
                        <input id="inflow" type="number" min={1} step={1} value={inflow} onChange={(e) => { setInflow(Number(e.target.value)); }} />
                      </Field>
                      <fieldset className="segmented">
                        <legend>Length of the event</legend>
                        {[1, 2].map((w) => (
                          <label key={w} className={w === surgeWeeks ? "segmented__opt segmented__opt--on" : "segmented__opt"}>
                            <input type="radio" name="surge-weeks" value={w} checked={w === surgeWeeks} onChange={() => { setSurgeWeeks(w); }} />
                            {w === 1 ? "One week" : "Two weeks"}
                          </label>
                        ))}
                      </fieldset>
                    </>
                  ) : null}

                  {tab === "road" ? (
                    <>
                      <p className="twin-selection">
                        <span className="chart-legend__swatch chart-legend__swatch--band" style={{ background: `var(${PAIR.a})` }} /> Unit A: {unitName(pair.a)}{" "}
                        <span className="chart-legend__swatch chart-legend__swatch--band" style={{ background: `var(${PAIR.b})` }} /> Unit B: {unitName(pair.b)}
                      </p>
                      <Field id="friction" label="Travel friction reduced by" help={<span data-source="config">From 10% to 60%.</span>}>
                        <div className="week__row">
                          <input id="friction" type="range" min={10} max={60} value={friction} onChange={(e) => { setFriction(Number(e.target.value)); }} />
                          <output htmlFor="friction" data-source="your input">{friction}%</output>
                        </div>
                      </Field>
                    </>
                  ) : null}

                  {tab === "network" ? (
                    <Field id="growth" label="Traffic growth" help={<span data-source="config">From 0% to 50%; flags areas projected above 0.85 peak load.</span>}>
                      <div className="week__row">
                        <input id="growth" type="range" min={0} max={50} value={growth} onChange={(e) => { setGrowth(Number(e.target.value)); }} />
                        <output htmlFor="growth" data-source="your input">{growth}%</output>
                      </div>
                    </Field>
                  ) : null}

                  <div className="twin-actions">
                    <button type="submit" className="button button--primary" disabled={!ready[tab] || running}>
                      {running ? "Running…" : tab === "clinic" ? `Run with ${condition} conditions` : "Run scenario"}
                    </button>
                    {tab === "clinic" && pins.length > 0 ? (
                      <button type="button" className="button button--quiet" onClick={() => { setPins([]); }}>
                        Clear sites
                      </button>
                    ) : null}
                  </div>
                </form>

                <h2 className="twin-step">Results</h2>
                <div className="twin-results" aria-live="polite" aria-busy={running}>
                  {running ? <Loading label="Running the scenario many times to show the spread…" /> : null}
                  {!running && run.isError && errorTab === tab ? <ScenarioError error={run.error} /> : null}
                  {!running && tab === "clinic" && clinicSummary ? <Sentence tokens={clinicSummary} className="twin-summary" /> : null}
                  {!running && tab === "clinic" && (clinicNormal ?? clinicDrought) ? (
                    <FacilityTable normal={clinicNormal?.type === "facility_placement" ? clinicNormal : undefined} drought={clinicDrought?.type === "facility_placement" ? clinicDrought : undefined} condition={condition} />
                  ) : null}
                  {!running && tab === "clinic" && !clinicNormal && !clinicDrought ? (
                    <p className="muted">{pins.length > 0 ? "Run the scenario under normal and drought conditions to compare them." : "Add sites, then run the scenario. Results appear here."}</p>
                  ) : null}
                  {!running && tab === "displacement" && shownResult?.type === "displacement" ? <DisplacementResults result={shownResult} /> : null}
                  {!running && tab === "surge" && shownResult?.type === "event_surge" ? <SurgeResults result={shownResult} /> : null}
                  {!running && tab === "road" && shownResult?.type === "road_change" ? <RoadResults result={shownResult} names={{ a: unitName(pair.a), b: unitName(pair.b) }} /> : null}
                  {!running && tab === "network" && shownResult?.type === "network_capacity" ? <NetworkResults result={shownResult} /> : null}
                </div>
              </div>
          </>
        </div>

        <aside className="twin-side">
          <details className="card twin-assumptions" open={false}>
            <summary className="card__title">Assumptions</summary>
            {lastResult ? (
              <ul>
                {lastResult.assumptions.map((a) => (
                  <li key={a}>{a}</li>
                ))}
              </ul>
            ) : (
              <p className="muted">Each run lists its assumptions here: cohorts of people built from DP presence releases, a gravity kernel scaled to DP flows, and bands that show seed noise only.</p>
            )}
            {lastResult ? (
              <p className="muted twin-sources" data-source={lastResult.release_ids[0] ?? "synthetic"}>
                Calibrated {lastResult.calibrated_at.slice(0, 10)} from {lastResult.release_ids.length} releases.
              </p>
            ) : null}
          </details>

          <div className="card twin-backtest">
            <h2 className="card__title">Back-test</h2>
            {backtest.isError ? (
              <ErrorState error={backtest.error} what="the back-test" />
            ) : backtest.isPending ? (
              <Loading label="Loading the back-test…" />
            ) : (
              <>
                <Sentence tokens={backtestSummary(backtest.data)} />
                <p className={backtest.data.met ? "status status--good" : "status status--critical"}>
                  {backtest.data.met ? "Targets met" : "Targets not met: read the twin's outputs with care."}
                </p>
                <Link to="/twin/backtest">See the full back-test</Link>
              </>
            )}
          </div>
        </aside>
      </div>
    </section>
  );
}
