import { Outlet, useLocation } from "react-router";

import { ErrorBoundary } from "./ErrorBoundary";
import { Header } from "./Header";
import { ServerStatus } from "./ServerStatus";
import { SyntheticBanner } from "./SyntheticBanner";

export function Layout() {
  const { pathname } = useLocation();
  return (
    <div className="shell">
      <a className="skip-link" href="#main">Skip to content</a>
      <SyntheticBanner />
      <Header />
      <ServerStatus />
      <main id="main" className="main" tabIndex={-1}>
        <ErrorBoundary resetKey={pathname}>
          <Outlet />
        </ErrorBoundary>
      </main>
      <footer className="footer">
        <p>Mosaic is a demonstration built on synthetic data. Boundaries: geoBoundaries (CC BY 4.0).</p>
      </footer>
    </div>
  );
}
