import { Route, Routes } from "react-router";

import { Layout } from "./components/Layout";
import { ROUTES } from "./routes";
import { MapStub } from "./views/MapStub";
import { NotFound } from "./views/NotFound";
import { RouteStub } from "./views/RouteStub";

export function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        {ROUTES.map((r) =>
          r.path === "/" ? (
            <Route key={r.path} index element={<RouteStub route={r} />} />
          ) : (
            <Route
              key={r.path}
              path={r.path.slice(1)}
              element={r.path === "/map" ? <MapStub route={r} /> : <RouteStub route={r} />}
            />
          ),
        )}
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
