import type { ReactNode } from "react";
import { Link } from "react-router";

import { routeByPath, type RouteDef } from "../routes";

/**
 * One header for every screen: the title, what you are looking at, why it matters and what to do next.
 * Nested routes get a breadcrumb back to their parent. Text comes from routes.tsx.
 */
export function PageHeader({ route, children }: { route: RouteDef; children?: ReactNode }) {
  const parent = route.parent ? routeByPath(route.parent) : undefined;
  return (
    <header className="page-header">
      {parent ? (
        <nav aria-label="Breadcrumb" className="breadcrumb">
          <ol>
            <li>
              <Link to={parent.path}>{parent.title}</Link>
            </li>
            <li aria-current="page">{route.title}</li>
          </ol>
        </nav>
      ) : null}
      <h1 id="page-title">{route.title}</h1>
      <p className="lede">{route.summary}</p>
      {route.why ? <p className="page-header__why">{route.why}</p> : null}
      {children}
      {route.next ? (
        <p className="page-header__next">
          <Link to={route.next.to}>
            {route.next.label} <span aria-hidden="true">→</span>
          </Link>
        </p>
      ) : null}
    </header>
  );
}
