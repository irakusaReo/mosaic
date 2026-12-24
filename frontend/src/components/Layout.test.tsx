import { act, fireEvent, screen, within } from "@testing-library/react";
import { Route, Routes } from "react-router";

import { LAYOUT_CHANGE_EVENT, readSidebarPref, SIDEBAR_KEY, useResizeOnLayoutChange } from "../lib/sidebar";
import { ROUTES } from "../routes";
import { HEALTH, json, renderWithProviders } from "../test/render";
import { Layout } from "./Layout";

/** Pretend the viewport is `width` px wide for every matchMedia query the shell uses. */
function viewport(width: number, { reducedMotion = false } = {}) {
  Object.defineProperty(window, "matchMedia", {
    configurable: true,
    value: (query: string): Partial<MediaQueryList> => {
      const min = /min-width:\s*(\d+)px/.exec(query);
      const matches = min ? width >= Number(min[1]) : query.includes("reduce") ? reducedMotion : false;
      return { matches, media: query, addEventListener: () => undefined, removeEventListener: () => undefined };
    },
  });
}

function renderShell(route = "/map") {
  vi.mocked(fetch).mockImplementation(() => Promise.resolve(json(HEALTH)));
  return renderWithProviders(
    <Routes>
      <Route element={<Layout />}>
        {ROUTES.map((r) => <Route key={r.path} path={r.path} element={<h1>{r.title}</h1>} />)}
      </Route>
    </Routes>,
    { route },
  );
}

const nav = () => screen.getByRole("navigation", { name: "Main" });
const toggle = () => screen.getByRole("button", { name: /^(Collapse|Expand) sidebar$/ });
const shell = (c: HTMLElement) => c.querySelector(".shell") as HTMLElement;

describe("sidebar on desktop (>= 1024 px)", () => {
  beforeEach(() => { viewport(1440); });

  it("is expanded by default, with every route grouped and an aria-controls toggle", () => {
    const { container } = renderShell();
    expect(shell(container).dataset.sidebar).toBe("expanded");
    for (const r of ROUTES.filter((x) => x.nav && x.path !== "/")) expect(within(nav()).getByRole("link", { name: new RegExp(`^${r.label}`) })).toHaveAttribute("href", r.path);
    for (const g of ["Explore", "Ask", "Plan", "Trust", "More"]) expect(within(nav()).getByRole("list", { name: g })).toBeInTheDocument();
    expect(toggle()).toHaveAttribute("aria-expanded", "true");
    expect(toggle()).toHaveAttribute("aria-controls", "sidebar");
    expect(toggle()).toHaveAttribute("aria-keyshortcuts", "[");
    expect(screen.getByRole("link", { name: "Mosaic home" })).toHaveAttribute("href", "/");
  });

  it("marks the active route with aria-current and its group as active", () => {
    renderShell("/twin/backtest");
    expect(within(nav()).getByRole("link", { name: "Twin Studio" })).toHaveAttribute("aria-current", "page");
    expect(within(nav()).getByRole("list", { name: "Plan" }).closest("li")).toHaveAttribute("data-active", "true");
    expect(within(nav()).getByRole("list", { name: "Explore" }).closest("li")).not.toHaveAttribute("data-active");
  });

  it("lists Economic Signals among the Explore pages, without a lock (ADR 0012)", () => {
    renderShell();
    expect(within(within(nav()).getByRole("list", { name: "Explore" })).getByRole("link", { name: "Economic Signals" })).toHaveAttribute("href", "/economic");
  });

  it("collapses and expands with the toggle and remembers the choice", () => {
    const { container } = renderShell();
    fireEvent.click(toggle());
    expect(shell(container).dataset.sidebar).toBe("collapsed");
    expect(toggle()).toHaveAttribute("aria-expanded", "false");
    expect(toggle()).toHaveAccessibleName("Expand sidebar");
    expect(localStorage.getItem(SIDEBAR_KEY)).toBe("collapsed");
    fireEvent.click(toggle());
    expect(localStorage.getItem(SIDEBAR_KEY)).toBe("expanded");
  });

  it("keeps focus on the toggle when the rail opens or closes (no remount)", () => {
    renderShell();
    toggle().focus();
    fireEvent.click(toggle());
    expect(toggle()).toHaveFocus();
    fireEvent.click(toggle());
    expect(toggle()).toHaveFocus();
  });

  it("starts collapsed when that was remembered", () => {
    localStorage.setItem(SIDEBAR_KEY, "collapsed");
    const { container } = renderShell();
    expect(shell(container).dataset.sidebar).toBe("collapsed");
  });

  it("falls back to expanded and keeps working when storage is blocked", () => {
    const get = vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => { throw new Error("blocked"); });
    const set = vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => { throw new Error("blocked"); });
    expect(readSidebarPref()).toBe("expanded");
    const { container } = renderShell();
    expect(shell(container).dataset.sidebar).toBe("expanded");
    fireEvent.click(toggle());
    expect(shell(container).dataset.sidebar).toBe("collapsed");
    get.mockRestore();
    set.mockRestore();
  });

  it("toggles with the [ shortcut only while focus is in the sidebar (WCAG 2.1.4), and not while typing", () => {
    const { container } = renderShell();
    fireEvent.keyDown(document.body, { key: "[" });
    expect(shell(container).dataset.sidebar).toBe("expanded");
    fireEvent.keyDown(toggle(), { key: "[" });
    expect(shell(container).dataset.sidebar).toBe("collapsed");
    const input = document.createElement("input");
    document.body.appendChild(input);
    fireEvent.keyDown(input, { key: "[" });
    expect(shell(container).dataset.sidebar).toBe("collapsed");
    fireEvent.keyDown(toggle(), { key: "[", ctrlKey: true });
    expect(shell(container).dataset.sidebar).toBe("collapsed");
    input.remove();
  });

  it("shows a label tooltip on the rail on hover and on keyboard focus", () => {
    localStorage.setItem(SIDEBAR_KEY, "collapsed");
    renderShell();
    const flows = within(nav()).getByRole("link", { name: "Flows" });
    expect(flows).toHaveAttribute("aria-label", "Flows");
    fireEvent.focus(flows);
    expect(screen.getByRole("tooltip")).toHaveTextContent("Flows");
    fireEvent.blur(flows);
    fireEvent.mouseEnter(toggle().parentElement as HTMLElement);
    expect(screen.getByRole("tooltip")).toHaveTextContent("Expand sidebar ( [ )");
  });

  it("shows no tooltips when expanded (labels are visible)", () => {
    renderShell();
    fireEvent.focus(within(nav()).getByRole("link", { name: "Flows" }));
    expect(screen.queryByRole("tooltip")).toBeNull();
  });

  it("tells the maps to resize when the width transition ends", () => {
    const { container } = renderShell();
    const onChange = vi.fn();
    window.addEventListener(LAYOUT_CHANGE_EVENT, onChange);
    fireEvent.transitionEnd(shell(container), { propertyName: "grid-template-columns" });
    expect(onChange).toHaveBeenCalledTimes(1);
    fireEvent.transitionEnd(shell(container), { propertyName: "opacity" });
    expect(onChange).toHaveBeenCalledTimes(1);
    window.removeEventListener(LAYOUT_CHANGE_EVENT, onChange);
  });

  it("resizes at once when reduced motion means there is no transition", () => {
    viewport(1440, { reducedMotion: true });
    renderShell();
    const onChange = vi.fn();
    window.addEventListener(LAYOUT_CHANGE_EVENT, onChange);
    fireEvent.click(toggle());
    expect(onChange).toHaveBeenCalled();
    window.removeEventListener(LAYOUT_CHANGE_EVENT, onChange);
  });

  it("keeps the banner and the skip link outside the sidebar", () => {
    renderShell();
    const sidebar = screen.getByRole("complementary", { name: "Sidebar" });
    expect(within(sidebar).queryByRole("note", { name: "Data notice" })).toBeNull();
    expect(screen.getByRole("note", { name: "Data notice" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Skip to content" })).toHaveAttribute("href", "#main");
  });

  it("shows the Ask Mosaic mode from /health", async () => {
    renderShell();
    expect(await screen.findByText("Extractive")).toBeInTheDocument();
  });
});

describe("useResizeOnLayoutChange", () => {
  it("calls resize on each layout change and stops after unmount", async () => {
    const { renderHook } = await import("@testing-library/react");
    const resize = vi.fn();
    const { unmount } = renderHook(() => { useResizeOnLayoutChange(resize); });
    act(() => { window.dispatchEvent(new Event(LAYOUT_CHANGE_EVENT)); });
    expect(resize).toHaveBeenCalledTimes(1);
    unmount();
    window.dispatchEvent(new Event(LAYOUT_CHANGE_EVENT));
    expect(resize).toHaveBeenCalledTimes(1);
  });
});

describe("sidebar on tablet (768–1023 px)", () => {
  beforeEach(() => { viewport(900); });

  it("is a collapsed rail by default that expands as an overlay and closes on Escape or a link", () => {
    localStorage.setItem(SIDEBAR_KEY, "expanded"); // the desktop preference does not apply here
    const { container } = renderShell();
    expect(shell(container).dataset.sidebar).toBe("collapsed");
    fireEvent.click(toggle());
    expect(shell(container).dataset.sidebar).toBe("expanded");
    fireEvent.keyDown(within(nav()).getByRole("link", { name: "Flows" }), { key: "Escape" });
    expect(shell(container).dataset.sidebar).toBe("collapsed");
    expect(toggle()).toHaveFocus();
    fireEvent.click(toggle());
    fireEvent.click(within(nav()).getByRole("link", { name: "Flows" }));
    expect(shell(container).dataset.sidebar).toBe("collapsed");
  });
});

describe("drawer on mobile (< 768 px)", () => {
  beforeEach(() => { viewport(390); });

  it("hides the sidebar behind a Menu button in a compact top bar", () => {
    const { container } = renderShell();
    const menu = screen.getByRole("button", { name: "Menu" });
    expect(menu).toHaveAttribute("aria-expanded", "false");
    expect(menu).toHaveAttribute("aria-controls", "sidebar");
    expect(shell(container).dataset.sidebar).toBe("collapsed");
    expect(container.querySelector("#sidebar")).toHaveAttribute("inert");
    expect(screen.queryByRole("button", { name: /sidebar/ })).toBeNull();
  });

  it("makes the top bar and the page inert while the drawer is open", () => {
    const { container } = renderShell();
    const content = container.querySelector(".content");
    const topbar = container.querySelector(".topbar");
    expect(content).not.toHaveAttribute("inert");
    fireEvent.click(screen.getByRole("button", { name: "Menu" }));
    expect(content).toHaveAttribute("inert");
    expect(topbar).toHaveAttribute("inert");
    fireEvent.keyDown(document.body, { key: "Escape" });
    expect(content).not.toHaveAttribute("inert");
  });

  it("opens with focus inside, traps Tab, and closes on Escape with focus back on Menu", () => {
    const { container } = renderShell();
    const menu = screen.getByRole("button", { name: "Menu" });
    fireEvent.click(menu);
    expect(menu).toHaveAttribute("aria-expanded", "true");
    const drawer = container.querySelector("#sidebar") as HTMLElement;
    expect(drawer).not.toHaveAttribute("inert");
    const focusables = [...drawer.querySelectorAll<HTMLElement>('a[href], button:not([disabled])')];
    const first = focusables[0] as HTMLElement;
    const last = focusables[focusables.length - 1] as HTMLElement;
    expect(first).toHaveFocus();
    last.focus();
    fireEvent.keyDown(last, { key: "Tab" });
    expect(first).toHaveFocus();
    fireEvent.keyDown(first, { key: "Tab", shiftKey: true });
    expect(last).toHaveFocus();
    fireEvent.keyDown(last, { key: "Escape" });
    expect(menu).toHaveAttribute("aria-expanded", "false");
    expect(menu).toHaveFocus();
  });

  it("closes from the scrim, the close button and a route change", () => {
    const { container } = renderShell();
    const menu = screen.getByRole("button", { name: "Menu" });
    fireEvent.click(menu);
    fireEvent.click(container.querySelector(".scrim") as HTMLElement);
    expect(menu).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(menu);
    fireEvent.click(screen.getByRole("button", { name: "Close menu" }));
    expect(menu).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(menu);
    fireEvent.click(within(nav()).getByRole("link", { name: "Forecasts" }));
    expect(menu).toHaveAttribute("aria-expanded", "false");
    expect(menu).toHaveFocus();
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Forecasts and alerts");
  });
});
