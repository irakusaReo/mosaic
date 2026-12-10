/** 07 "Information architecture": every route, in nav order. Screens are stubs until P11+. */
export type RouteDef = { path: string; label: string; title: string; summary: string; nav: boolean };

export const ROUTES: readonly RouteDef[] = [
  { path: "/", label: "Overview", title: "Privacy-safe population and network insights", summary: "Product tiles for Network, Mobility and Economic (restricted), latest alerts, and how privacy works in four steps.", nav: true },
  { path: "/map", label: "Map", title: "Map explorer", summary: "Presence, change against last week, network availability and peak load by unit, with a week slider and legend.", nav: true },
  { path: "/flows", label: "Flows", title: "Origin–destination flows", summary: "Monthly county-to-county flows: the busiest arcs on the map and a county matrix with suppressed cells marked.", nav: true },
  { path: "/catalogue", label: "Catalogue", title: "Release catalogue", summary: "Every published release with its manifest, preview, downloads and an explanation of its error bound.", nav: true },
  { path: "/trust", label: "Trust", title: "Trust and audit", summary: "Privacy budget spent against each cap, the signed audit log with a chain check, licence and prohibited uses.", nav: true },
  { path: "/forecasts", label: "Forecasts", title: "Forecasts and alerts", summary: "Series with forecasts and bands, back-test scorecards and an alert feed.", nav: true },
  { path: "/ask", label: "Ask", title: "Ask Mosaic", summary: "Questions answered only from published releases and verified facts, with citations.", nav: true },
  { path: "/twin", label: "Twin", title: "Twin Studio", summary: "County scenarios run on privacy-safe inputs, shown with uncertainty bands. Scenario, not prediction.", nav: true },
  { path: "/twin/backtest", label: "Twin back-test", title: "Twin back-test", summary: "How well the county twin reproduced a past drought it was not calibrated on. Scenario, not prediction.", nav: false },
  { path: "/economic", label: "Economic", title: "Economic signals (restricted)", summary: "Restricted in this demo: a real launch would require consultation with CBK and KNBS.", nav: true },
  { path: "/report", label: "Report", title: "Kenya Mobility and Connectivity Report (synthetic edition)", summary: "A printable national summary built from published releases.", nav: true },
  { path: "/about", label: "About", title: "About Mosaic", summary: "Method, verified facts, limitations and credits.", nav: true },
];
