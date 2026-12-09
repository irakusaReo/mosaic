import { act, fireEvent, screen, within } from "@testing-library/react";

import { App } from "./App";
import { BANNER_TEXT } from "./components/SyntheticBanner";
import { ROUTES } from "./routes";
import { HEALTH, json, renderWithProviders } from "./test/render";

// jsdom has no WebGL: the map component is exercised in the browser (Playwright), not here.
vi.mock("./components/map/CountyMap", () => ({ CountyMap: () => <div data-testid="county-map" /> }));

const COUNTIES = { type: "FeatureCollection", features: [] };

function mockApi() {
  vi.mocked(fetch).mockImplementation((input) => {
    const url = (input as Request).url;
    if (url.endsWith("/health")) return Promise.resolve(json(HEALTH));
    if (url.endsWith("/geo/counties")) return Promise.resolve(json(COUNTIES));
    return Promise.resolve(json({ title: "Not found", status: 404 }, 404));
  });
}

/** Text nodes inside <main> that are not inside a <Figure> (07: data views). */
function rawNumberText(root: HTMLElement): string[] {
  const out: string[] = [];
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    if (n.parentElement?.closest("[data-figure]")) continue;
    if (/(?<![\p{L}\p{N}_])[-+−]?\d/u.test(n.textContent ?? "")) out.push(n.textContent ?? "");
  }
  return out;
}

describe("app shell", () => {
  beforeEach(mockApi);

  it.each(ROUTES.map((r) => [r.path, r] as const))("renders %s inside the shell with the permanent banner", async (path, route) => {
    renderWithProviders(<App />, { route: path });
    expect(screen.getByRole("note", { name: "Data notice" })).toHaveTextContent(BANNER_TEXT);
    expect(await screen.findByRole("heading", { level: 1, name: route.title })).toBeInTheDocument();
    const nav = screen.getByRole("navigation", { name: "Main" });
    for (const r of ROUTES.filter((x) => x.path !== "/")) {
      expect(within(nav).getByRole("link", { name: r.label })).toHaveAttribute("href", r.path);
    }
  });

  it.each(ROUTES.map((r) => r.path))("renders no raw numbers outside <Figure> on %s", async (path) => {
    renderWithProviders(<App />, { route: path });
    await screen.findByRole("heading", { level: 1 });
    await act(() => new Promise((r) => setTimeout(r, 0)));
    expect(rawNumberText(screen.getByRole("main"))).toEqual([]);
  });

  it("shows a not-found screen for unknown paths", async () => {
    renderWithProviders(<App />, { route: "/nope" });
    expect(await screen.findByRole("heading", { name: "Page not found" })).toBeInTheDocument();
  });

  it("toggles and remembers the theme", () => {
    document.documentElement.dataset.theme = "light";
    renderWithProviders(<App />);
    fireEvent.click(screen.getByRole("button", { name: "Switch to dark theme" }));
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(localStorage.getItem("mosaic-theme")).toBe("dark");
    fireEvent.click(screen.getByRole("button", { name: "Switch to light theme" }));
    expect(document.documentElement.dataset.theme).toBe("light");
  });

  it("keeps the shell usable when a screen throws", async () => {
    const { ErrorBoundary } = await import("./components/ErrorBoundary");
    const Boom = () => {
      throw new Error("boom");
    };
    const spy = vi.spyOn(console, "error").mockImplementation(() => undefined);
    renderWithProviders(<ErrorBoundary><Boom /></ErrorBoundary>);
    expect(screen.getByRole("alert")).toHaveTextContent("Something went wrong on this screen");
    spy.mockRestore();
  });
});
