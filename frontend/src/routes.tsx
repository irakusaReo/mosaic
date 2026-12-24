/**
 * 07 "Information architecture": every route, in nav order, with the plain-language page header.
 * `summary` answers "What am I looking at?", `why` answers "Why does it matter?", `next` is "What can I do next?".
 * Copy here must not contain figures: numbers go through <Figure> with a source.
 */
export type NavGroup = "explore" | "ask" | "plan" | "trust" | "more";
export type RouteDef = {
  path: string;
  label: string;
  title: string;
  summary: string;
  why?: string;
  next?: { to: string; label: string };
  /** Parent route for breadcrumbs (nested pages only). */
  parent?: string;
  nav: boolean;
  group?: NavGroup;
};

export const NAV_GROUPS: readonly { id: NavGroup; label: string }[] = [
  { id: "explore", label: "Explore" },
  { id: "ask", label: "Ask" },
  { id: "plan", label: "Plan" },
  { id: "trust", label: "Trust" },
  { id: "more", label: "More" },
];

export const ROUTES: readonly RouteDef[] = [
  {
    path: "/",
    label: "Overview",
    title: "Privacy-safe population and network insights",
    summary: "Where people are, how they move between counties and how the network performs, published so that no individual is exposed.",
    nav: true,
  },
  {
    path: "/map",
    label: "Map",
    title: "Map explorer",
    summary: "Each area of Kenya coloured by the estimated number of phone lines seen there at night, week by week.",
    why: "Shows where activity rises or falls, for example when people leave an area during a drought.",
    next: { to: "/forecasts", label: "See the alerts for unusual weeks" },
    nav: true,
    group: "explore",
  },
  {
    path: "/flows",
    label: "Flows",
    title: "Movement between counties",
    summary: "How many moves between each pair of counties were counted each month, with the busiest routes drawn on the map.",
    why: "Shows which routes are busy, for planning transport, supplies and network capacity.",
    next: { to: "/map", label: "Compare with the map of areas" },
    nav: true,
    group: "explore",
  },
  {
    path: "/economic",
    label: "Economic Signals",
    title: "Economic signals",
    summary: "How busy M-PESA is in each county, week by week and by type of transaction, published with privacy noise and several weeks late on purpose.",
    why: "Shows how a drought, a flood or a price shock reaches everyday spending.",
    next: { to: "/twin?tab=economic", label: "Try an economic shock in Twin Studio" },
    nav: true,
    group: "explore",
  },
  {
    path: "/forecasts",
    label: "Forecasts",
    title: "Forecasts and alerts",
    summary: "Weekly counts for one area with a forecast for the coming weeks, and alerts for weeks that looked unusual.",
    why: "Early warning of people leaving an area, crowd surges and network outages.",
    next: { to: "/twin", label: "Plan a response in Twin Studio" },
    nav: true,
    group: "explore",
  },
  {
    path: "/ask",
    label: "Ask Mosaic",
    title: "Ask Mosaic",
    summary: "Ask a question in plain words. Answers come only from published releases and method notes, and show their sources.",
    why: "A quick answer without reading tables, with every number checked before it is shown.",
    next: { to: "/catalogue", label: "Browse the releases behind the answers" },
    nav: true,
    group: "ask",
  },
  {
    path: "/twin",
    label: "Twin Studio",
    title: "Twin Studio",
    summary: "Try out a decision, such as where to put a clinic or what a drought does to trade, on a simulation of a county built from published releases.",
    why: "Compare options before acting. Every result is a scenario, not a prediction, and shows its range.",
    next: { to: "/twin/backtest", label: "See how the twin did on a past drought" },
    nav: true,
    group: "plan",
  },
  {
    path: "/twin/backtest",
    label: "Twin back-test",
    title: "Twin back-test",
    summary: "How well the county twin reproduced a past drought it was not calibrated on. Scenario, not prediction.",
    why: "Shows how far to trust the twin's results before using them.",
    next: { to: "/twin", label: "Back to Twin Studio" },
    parent: "/twin",
    nav: false,
  },
  {
    path: "/trust",
    label: "Trust & audit",
    title: "Trust and audit",
    summary: "What is protected, how anyone can check it, and what the data may never be used for.",
    why: "You can see how much privacy budget was used and confirm the log of every release has not been changed.",
    next: { to: "/catalogue", label: "Browse the releases" },
    nav: true,
    group: "trust",
  },
  {
    path: "/catalogue",
    label: "Catalogue",
    title: "Release catalogue",
    summary: "Every table Mosaic has published, newest first, with how it was made private and how accurate it is.",
    why: "Every number in this app traces back to one of these releases.",
    next: { to: "/trust", label: "See the privacy budget these releases used" },
    nav: true,
    group: "more",
  },
  {
    path: "/report",
    label: "Report",
    title: "Kenya Mobility and Connectivity Report (synthetic edition)",
    summary: "A printable national summary built from published releases.",
    why: "A short view to share with people who will not use the app.",
    next: { to: "/catalogue", label: "Check the releases it cites" },
    nav: true,
    group: "more",
  },
  {
    path: "/about",
    label: "About",
    title: "About Mosaic",
    summary: "How Mosaic works, the facts it relies on, its limits and credits.",
    next: { to: "/trust", label: "See the trust and audit page" },
    nav: true,
    group: "more",
  },
];

export const routeByPath = (path: string): RouteDef | undefined => ROUTES.find((r) => r.path === path);
