import { lazy, Suspense, type ReactElement } from "react";
import { Route, Routes } from "react-router";

import { Loading } from "./components/data/States";
import { Layout } from "./components/Layout";
import { ROUTES, type RouteDef } from "./routes";
import { NotFound } from "./views/NotFound";
import { Overview } from "./views/Overview";
import { RouteStub } from "./views/RouteStub";

// Routes other than the overview load on demand, so the first screen does not download MapLibre or the charts.
const About = lazy(() => import("./views/About").then((m) => ({ default: m.About })));
const Ask = lazy(() => import("./views/Ask").then((m) => ({ default: m.Ask })));
const Catalogue = lazy(() => import("./views/Catalogue").then((m) => ({ default: m.Catalogue })));
const Economic = lazy(() => import("./views/Economic").then((m) => ({ default: m.Economic })));
const Flows = lazy(() => import("./views/Flows").then((m) => ({ default: m.Flows })));
const Forecasts = lazy(() => import("./views/Forecasts").then((m) => ({ default: m.Forecasts })));
const MapExplorer = lazy(() => import("./views/MapExplorer").then((m) => ({ default: m.MapExplorer })));
const Report = lazy(() => import("./views/Report").then((m) => ({ default: m.Report })));
const Trust = lazy(() => import("./views/Trust").then((m) => ({ default: m.Trust })));
const TwinBacktest = lazy(() => import("./views/TwinBacktest").then((m) => ({ default: m.TwinBacktest })));
const TwinStudio = lazy(() => import("./views/TwinStudio").then((m) => ({ default: m.TwinStudio })));

/** Shown while a route's code loads: its heading and summary at once, so the page reads straight away. */
function PageFallback({ route }: { route: RouteDef }) {
  return (
    <section className="page page--wide" aria-labelledby="page-title">
      <h1 id="page-title">{route.title}</h1>
      <p className="lede">{route.summary}</p>
      <Loading label="Loading the page…" height={320} />
    </section>
  );
}

const SCREENS: Record<string, (r: RouteDef) => ReactElement> = {
  "/": (r) => <Overview route={r} />,
  "/map": (r) => <MapExplorer route={r} />,
  "/flows": (r) => <Flows route={r} />,
  "/catalogue": (r) => <Catalogue route={r} />,
  "/trust": (r) => <Trust route={r} />,
  "/forecasts": (r) => <Forecasts route={r} />,
  "/ask": (r) => <Ask route={r} />,
  "/twin": (r) => <TwinStudio route={r} />,
  "/twin/backtest": (r) => <TwinBacktest route={r} />,
  "/economic": (r) => <Economic route={r} />,
  "/report": (r) => <Report route={r} />,
  "/about": (r) => <About route={r} />,
};

export function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        {ROUTES.map((r) => {
          const screen = SCREENS[r.path]?.(r) ?? <RouteStub route={r} />;
          const element = <Suspense fallback={<PageFallback route={r} />}>{screen}</Suspense>;
          return r.path === "/" ? <Route key={r.path} index element={element} /> : <Route key={r.path} path={r.path.slice(1)} element={element} />;
        })}
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
