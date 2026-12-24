import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { App } from "./App";
import { BANNER_TEXT } from "./components/SyntheticBanner";
import { ROUTES } from "./routes";
import { HEALTH, json, renderWithProviders } from "./test/render";

import FX from "./test/fixtures.json";

// jsdom has no WebGL: the map components are exercised in the browser (Playwright), not here.
vi.mock("./components/map/UnitMap", () => ({ UnitMap: () => <div data-testid="unit-map" /> }));
vi.mock("./components/map/CountyMap", () => ({ CountyMap: () => <div data-testid="county-map" /> }));
vi.mock("./components/map/FlowMap", () => ({ FlowMap: () => <div data-testid="flow-map" /> }));
vi.mock("./components/twin/TwinMap", () => ({ TwinMap: () => <div data-testid="twin-map" /> }));

const UNITS = {
  type: "FeatureCollection",
  features: FX["presence:current"].rows.map((r) => ({
    type: "Feature",
    geometry: null,
    properties: { unit_id: r.unit_id, unit_name: r.unit_name, county_code: r.county_code, merged: r.merged, n_adm2: 1 },
  })),
};
const EMPTY_FC = { type: "FeatureCollection", features: [] };
const CALIBRATION = {
  honesty_note: "Validates the pipeline, not real-world accuracy.",
  method: {},
  national: { pop_est: 47480645 },
  counties: [{ county_code: 23, county_name: "Turkana", pop_est: 926000 }],
  ridge: {},
  meta: { synthetic: true, generated_at: "2026-12-10T00:00:00+00:00", release_ids: [] },
};

/** Answers every API call the screens make from the trimmed synthetic fixtures. */
function mockApi() {
  vi.mocked(fetch).mockImplementation((input) => {
    const u = new URL((input as Request).url);
    const q = u.searchParams;
    const p = u.pathname.replace(/^\/api\/v1/, "");
    const body = ((): unknown => {
      if (p === "/health") return HEALTH;
      if (p === "/geo/units") return UNITS;
      if (p === "/geo/counties") return EMPTY_FC;
      if (p === "/meta/facts") return FX.facts;
      if (p === "/report/national") return FX.report;
      if (p === "/privacy/budget") return FX.budget;
      if (p === "/privacy/audit") return FX.audit;
      if (p === "/releases") {
        const d = q.get("dataset");
        return d === "presence_weekly" ? FX["releases:presence_weekly"] : d === "od_monthly" ? FX["releases:od_monthly"] : FX["releases:all"];
      }
      if (p === `/releases/${FX.od.release_id}`) return FX["release:od"];
      if (p === "/presence") return q.get("week") === FX["presence:current"].week_start ? FX["presence:current"] : FX["presence:previous"];
      if (p === "/network") return FX.network;
      if (p === "/presence/series") return FX.series;
      if (p === "/ai/alerts") return FX.alerts;
      if (p === "/ai/forecast-scorecard") return FX.scorecard;
      if (p === "/ai/calibration") return CALIBRATION;
      if (p === "/od") return FX.od;
      if (p === "/twin/counties") return FX["twin:counties"];
      if (p === "/twin/backtest") return FX["twin:backtest"];
      if (p === "/twin/23") return FX["twin:county"];
      if (p === "/mpesa") return FX.mpesa;
      if (p === "/mpesa/categories") return FX["mpesa:categories"];
      if (p === "/mpesa/value-bands") return FX["mpesa:bands"];
      if (p === "/mpesa/events") return FX["mpesa:events"];
      if (p === "/mpesa/forecast") return FX["mpesa:forecast"];
      if (p === "/twin/economic") return FX["twin:economic"];
      if (/^\/releases\/MOS-MP/.test(p)) return FX["release:mpx"];
      return undefined;
    })();
    return Promise.resolve(body === undefined ? json({ title: "Not found", status: 404 }, 404) : json(body));
  });
}

/**
 * Text nodes inside <main> with a number that carries no source label (07: data views).
 * Labelled containers: <Figure>, any element with data-source (release IDs, charts, cited
 * facts) and <time> (dates).
 */
function rawNumberText(root: HTMLElement): string[] {
  const out: string[] = [];
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    if (n.parentElement?.closest("[data-figure], [data-source], time")) continue;
    if (/(?<![\p{L}\p{N}_]|\p{L}-)[-+−]?\d/u.test(n.textContent ?? "")) out.push(n.textContent ?? "");
  }
  return out;
}

describe("app shell", () => {
  beforeEach(mockApi);

  it.each(ROUTES.map((r) => [r.path, r] as const))("renders %s inside the shell with the permanent banner", async (path, route) => {
    renderWithProviders(<App />, { route: path });
    expect(screen.getByRole("note", { name: "Data notice" })).toHaveTextContent(BANNER_TEXT);
    expect(await screen.findByRole("heading", { level: 1, name: route.title })).toBeInTheDocument();
    expect(screen.queryByText(/something went wrong/i)).not.toBeInTheDocument();
    const nav = screen.getByRole("navigation", { name: "Main" });
    for (const r of ROUTES.filter((x) => x.nav && x.path !== "/")) {
      expect(within(nav).getByRole("link", { name: new RegExp(`^${r.label}`) })).toHaveAttribute("href", r.path);
    }
  });

  it.each(ROUTES.map((r) => r.path))("renders data and no unlabelled numbers on %s", async (path) => {
    renderWithProviders(<App />, { route: path });
    await screen.findByRole("heading", { level: 1 });
    await waitFor(() => {
      expect(screen.queryAllByRole("status").filter((e) => e.getAttribute("aria-busy") === "true")).toEqual([]);
    });
    const main = screen.getByRole("main");
    expect(within(main).queryAllByRole("alert")).toEqual([]);
    expect(rawNumberText(main)).toEqual([]);
  });

  it("puts the M-PESA notice in the catalogue drawer of an M-PESA release, with its prohibited uses", async () => {
    renderWithProviders(<App />, { route: `/catalogue?id=${FX["release:mpx"].manifest.release_id}` });
    const notice = await screen.findByRole("note", { name: "M-PESA notice" });
    expect(notice).toHaveTextContent(FX.mpesa.notice);
    expect(screen.getByText("Credit scoring or lending decisions about individuals")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "CSV" }).getAttribute("href")).not.toContain("preview");
  });

  it("shows the national index and the notice on the overview tile", async () => {
    renderWithProviders(<App />, { route: "/" });
    const tile = (await screen.findByText("national activity index")).closest("a") as HTMLElement;
    expect(tile).toHaveAttribute("href", "/economic");
    expect(within(tile).getByRole("note", { name: "M-PESA notice" })).toBeInTheDocument();
    expect(tile.querySelector("data")).toHaveAttribute("value", String(FX.mpesa.national.index_value.at(-1)));
  });

  it("keeps economic alerts in their own list, with the notice", async () => {
    renderWithProviders(<App />, { route: "/forecasts" });
    fireEvent.click(await screen.findByRole("radio", { name: "M-PESA activity" }));
    expect(screen.getByRole("note", { name: "M-PESA notice" })).toBeInTheDocument();
    const items = document.querySelectorAll(".alert-item");
    expect(items.length).toBe(FX.alerts.alerts.filter((a) => a.units.length === 0).length);
    fireEvent.click(within(items[0] as HTMLElement).getByRole("button"));
    expect(screen.getByRole("link", { name: "Open Economic signals at this week" })).toHaveAttribute("href", expect.stringMatching(/^\/economic\?county=\d+&week=/));
  });

  it("shows the economic layer on the map with the notice, and 'Not published yet' inside the lag", async () => {
    renderWithProviders(<App />, { route: "/map?layer=economic" });
    // the presence fixture's newest week is inside the four-week lag
    expect(await screen.findByText("Not published yet")).toBeInTheDocument();
    expect(screen.getByRole("note", { name: "M-PESA notice" })).toHaveTextContent(FX.mpesa.notice);
  });

  it("lists every verified fact with its F-ID on /about", async () => {
    renderWithProviders(<App />, { route: "/about" });
    for (const f of FX.facts.facts) expect(await screen.findByText(f.id)).toBeInTheDocument();
    expect(screen.getAllByText(/geoBoundaries gbOpen KEN ADM1\/ADM2/).length).toBeGreaterThan(0);
    expect(screen.getByRole("link", { name: "OpenStreetMap" })).toHaveAttribute("href", "https://www.openstreetmap.org/copyright");
  });

  it("opens the manifest drawer from a catalogue deep link", async () => {
    renderWithProviders(<App />, { route: `/catalogue?id=${FX.od.release_id}` });
    expect(await screen.findByRole("heading", { level: 3, name: "Error bound" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "CSV" })).toHaveAttribute("href", expect.stringContaining(`/releases/${FX.od.release_id}/download?format=csv`));
  });

  it("verifies the audit chain on /trust", async () => {
    renderWithProviders(<App />, { route: "/trust" });
    vi.mocked(fetch).mockImplementationOnce(() => Promise.resolve(json(FX.verify)));
    fireEvent.click(await screen.findByRole("button", { name: "Verify chain" }));
    expect(await screen.findByText(/Chain verified/)).toBeInTheDocument();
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

describe("overview first run (UX-01)", () => {
  beforeEach(mockApi);

  it("states the value, offers three start-here tasks and says why it is safe above the products", async () => {
    renderWithProviders(<App />, { route: "/" });
    expect(await screen.findByText(/Mosaic helps county planners/)).toBeInTheDocument();
    const start = screen.getByRole("heading", { name: "Start here" }).closest("section");
    if (!start) throw new Error("no start-here section");
    expect(within(start).getByRole("link", { name: /Explore the map/ })).toHaveAttribute("href", "/map");
    expect(within(start).getByRole("link", { name: /Ask a question/ })).toHaveAttribute("href", "/ask");
    expect(within(start).getByRole("link", { name: /Plan a clinic/ })).toHaveAttribute("href", "/twin?county=23&tab=site");
    expect(screen.getByRole("heading", { name: "Why it is safe" })).toBeInTheDocument();
    // the people estimate sits beside the phone-line count, with its own source, never instead of it
    const estimate = await screen.findByText("people (model estimate)");
    expect(estimate.parentElement?.querySelector('[data-source="calibration"]')).not.toBeNull();
    expect(screen.getByText("estimated phone lines seen at night, nationally (scaled estimate)")).toBeInTheDocument();
  });

  it("labels alert types in plain words", async () => {
    renderWithProviders(<App />, { route: "/" });
    await screen.findByRole("heading", { name: "Latest alerts" });
    await waitFor(() => {
      expect(document.querySelectorAll(".latest-alerts .ds-badge").length).toBeGreaterThan(0);
    });
    for (const b of document.querySelectorAll(".latest-alerts .ds-badge")) expect(b.textContent).not.toMatch(/^(unclassified|surge|outage|displacement)$/);
  });
});
