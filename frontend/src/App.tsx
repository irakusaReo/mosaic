import type { ReactElement } from "react";
import { Route, Routes } from "react-router";

import { Layout } from "./components/Layout";
import { ROUTES, type RouteDef } from "./routes";
import { About } from "./views/About";
import { Ask } from "./views/Ask";
import { Catalogue } from "./views/Catalogue";
import { Economic } from "./views/Economic";
import { Flows } from "./views/Flows";
import { Forecasts } from "./views/Forecasts";
import { MapExplorer } from "./views/MapExplorer";
import { NotFound } from "./views/NotFound";
import { Overview } from "./views/Overview";
import { Report } from "./views/Report";
import { RouteStub } from "./views/RouteStub";
import { Trust } from "./views/Trust";
import { TwinBacktest } from "./views/TwinBacktest";
import { TwinStudio } from "./views/TwinStudio";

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
          const element = SCREENS[r.path]?.(r) ?? <RouteStub route={r} />;
          return r.path === "/" ? <Route key={r.path} index element={element} /> : <Route key={r.path} path={r.path.slice(1)} element={element} />;
        })}
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
