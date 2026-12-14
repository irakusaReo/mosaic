import type { ReactNode } from "react";

import type { RouteDef } from "../routes";
import { PageHeader } from "../components/PageHeader";

/** Placeholder screen for a route that later prompts fill in (P11+). */
export function RouteStub({ route, children }: { route: RouteDef; children?: ReactNode }) {
  return (
    <section className="page" aria-labelledby="page-title">
      <p className="eyebrow">Coming in a later step</p>
      <PageHeader route={route} />
      {children}
    </section>
  );
}
