import { fireEvent, screen, within } from "@testing-library/react";

import { ROUTES } from "../routes";
import { renderWithProviders } from "../test/render";
import { Header } from "./Header";

describe("<Header>", () => {
  it("offers every nav route, grouped, with Explore and More labelled", () => {
    renderWithProviders(<Header />);
    const nav = screen.getByRole("navigation", { name: "Main" });
    for (const r of ROUTES.filter((x) => x.nav && x.path !== "/")) expect(within(nav).getByRole("link", { name: r.label })).toHaveAttribute("href", r.path);
    expect(within(nav).getByRole("list", { name: "Explore" })).toBeInTheDocument();
    expect(within(nav).getByRole("list", { name: "More" })).toBeInTheDocument();
  });

  it("opens and closes the small-screen menu", () => {
    renderWithProviders(<Header />);
    const toggle = screen.getByRole("button", { name: "Menu" });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(toggle);
    expect(screen.getByRole("button", { name: "Close menu" })).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("navigation", { name: "Main" })).toHaveClass("nav--open");
    fireEvent.click(screen.getByRole("link", { name: "Twin" }));
    expect(screen.getByRole("button", { name: "Menu" })).toHaveAttribute("aria-expanded", "false");
  });

  it("closes the menu on Escape", () => {
    renderWithProviders(<Header />);
    fireEvent.click(screen.getByRole("button", { name: "Menu" }));
    fireEvent.keyDown(screen.getByRole("link", { name: "Map" }), { key: "Escape" });
    expect(screen.getByRole("button", { name: "Menu" })).toHaveAttribute("aria-expanded", "false");
  });
});
