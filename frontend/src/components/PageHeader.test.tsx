import { screen } from "@testing-library/react";

import { ROUTES, routeByPath } from "../routes";
import { renderWithProviders } from "../test/render";
import { PageHeader } from "./PageHeader";

describe("<PageHeader>", () => {
  it("answers what, why and what next for every routed screen", () => {
    for (const r of ROUTES.filter((x) => x.path !== "/")) {
      const { unmount } = renderWithProviders(<PageHeader route={r} />);
      expect(screen.getByRole("heading", { level: 1, name: r.title })).toBeInTheDocument();
      expect(screen.getByText(r.summary)).toBeInTheDocument();
      if (r.next) expect(screen.getByRole("link", { name: new RegExp(r.next.label) })).toHaveAttribute("href", r.next.to);
      unmount();
    }
  });

  it("gives every data screen a why and a next step", () => {
    for (const r of ROUTES.filter((x) => x.path !== "/" && x.path !== "/about")) {
      expect(r.why, r.path).toBeTruthy();
      expect(r.next, r.path).toBeTruthy();
    }
  });

  it("shows a breadcrumb on nested routes", () => {
    const r = routeByPath("/twin/backtest");
    if (!r) throw new Error("missing route");
    renderWithProviders(<PageHeader route={r} />);
    const crumbs = screen.getByRole("navigation", { name: "Breadcrumb" });
    expect(crumbs).toHaveTextContent("Twin Studio");
    expect(screen.getByRole("link", { name: "Twin Studio" })).toHaveAttribute("href", "/twin");
  });

  it("keeps figures out of header copy (numbers go through <Figure>)", () => {
    for (const r of ROUTES) expect(`${r.summary} ${r.why ?? ""} ${r.next?.label ?? ""}`, r.path).not.toMatch(/\d/);
  });
});
