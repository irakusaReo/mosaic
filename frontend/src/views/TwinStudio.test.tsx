import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import type { TwinMapProps } from "../components/twin/TwinMap";
import { ROUTES } from "../routes";
import { json, renderWithProviders } from "../test/render";
import { SCENARIO_LABEL, TABS, TwinStudio } from "./TwinStudio";

import FX from "../test/fixtures.json";

// jsdom has no WebGL: the stand-in map exposes the same callbacks as buttons (drop the golden
// path pins, click a unit), so the screen logic is tested here and the real map in Playwright.
const PINS = FX["twin:facility:normal"].params.points as { lat: number; lon: number }[];
vi.mock("../components/twin/TwinMap", () => ({
  TwinMap: (p: TwinMapProps) => (
    <div data-testid="twin-map" data-mode={p.mode} data-best={p.bestSite ?? ""}>
      <button type="button" onClick={() => { p.onPinsChange(PINS.slice(0, p.maxPins)); }}>
        Drop pins
      </button>
      <button type="button" onClick={() => { p.onUnitClick(FX["twin:county"].units[0]?.unit_id ?? ""); }}>
        Click a unit
      </button>
    </div>
  ),
}));

const found = ROUTES.find((r) => r.path === "/twin");
if (!found) throw new Error("no /twin route");
const ROUTE = found;
const UNITS = {
  type: "FeatureCollection",
  // small squares side by side, so sites can be placed inside an area without a mouse
  features: FX["twin:county"].units.map((u, i) => ({
    type: "Feature",
    geometry: { type: "Polygon", coordinates: [[[35 + i, 3], [35.5 + i, 3], [35.5 + i, 3.5], [35 + i, 3.5], [35 + i, 3]]] },
    properties: { unit_id: u.unit_id, unit_name: u.unit_name, county_code: 23, merged: u.merged, n_adm2: 1 },
  })),
};

type Posted = { type: string; params: Record<string, unknown> };
/** API stand-in; `scenario` decides the answer to each POST. */
function mockApi(scenario: (body: Posted) => Promise<Response>) {
  const posted: Posted[] = [];
  vi.mocked(fetch).mockImplementation(async (input) => {
    const req = input as Request;
    const p = new URL(req.url).pathname.replace(/^\/api\/v1/, "");
    if (p === "/twin/counties") return json(FX["twin:counties"]);
    if (p === "/twin/23") return json(FX["twin:county"]);
    if (p === "/twin/backtest") return json(FX["twin:backtest"]);
    if (p === "/geo/units") return json(UNITS);
    if (p === "/twin/23/scenario" && req.method === "POST") {
      const body = (await req.json()) as Posted;
      posted.push(body);
      return scenario(body);
    }
    return json({ title: "Not found", status: 404 }, 404);
  });
  return posted;
}

const facility = (b: Posted) => Promise.resolve(json(b.params.condition === "drought" ? FX["twin:facility:drought"] : FX["twin:facility:normal"]));

/** Type a county into the shared place picker and pick it with Enter (WAI-ARIA combobox). */
function chooseCounty(name: string) {
  const box = screen.getByRole("combobox", { name: "County" });
  fireEvent.change(box, { target: { value: name } });
  fireEvent.keyDown(box, { key: "Enter" });
}

async function openTurkana() {
  renderWithProviders(<TwinStudio route={ROUTE} />, { route: "/twin" });
  await waitFor(() => { expect(screen.getByRole("combobox", { name: "County" })).toHaveValue("Turkana"); });
  chooseCounty("Turkana");
  return screen.findByTestId("twin-map");
}

describe("Twin Studio (07 /twin)", () => {
  it("always shows the 'Scenario, not prediction' label, before and after a county is chosen", async () => {
    mockApi(facility);
    renderWithProviders(<TwinStudio route={ROUTE} />, { route: "/twin?county=1" });
    expect(screen.getByTestId("scenario-label")).toHaveTextContent(SCENARIO_LABEL);
    await waitFor(() => { expect(screen.getByRole("combobox", { name: "County" })).toHaveValue("Mombasa"); });
    fireEvent.keyDown(screen.getByRole("combobox", { name: "County" }), { key: "ArrowDown" });
    expect(screen.getAllByRole("option")).toHaveLength(47); // all 47, no "All Kenya"
    fireEvent.keyDown(screen.getByRole("combobox", { name: "County" }), { key: "Escape" });
    chooseCounty("Turkana");
    await screen.findByTestId("twin-map");
    expect(screen.getByTestId("scenario-label")).toHaveTextContent(SCENARIO_LABEL);
  });

  it("offers all five library scenarios as tabs and switches the map mode", async () => {
    mockApi(facility);
    await openTurkana();
    const tabs = screen.getAllByRole("tab");
    expect(tabs.map((t) => t.textContent)).toEqual(TABS.map((t) => t.label));
    expect(screen.getByTestId("twin-map")).toHaveAttribute("data-mode", "pins");
    fireEvent.click(screen.getByRole("tab", { name: "Road change" }));
    expect(screen.getByRole("tab", { name: "Road change" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByTestId("twin-map")).toHaveAttribute("data-mode", "pair");
    fireEvent.click(screen.getByRole("tab", { name: "Network capacity" }));
    expect(screen.getByTestId("twin-map")).toHaveAttribute("data-mode", "none");
    expect(screen.getByRole("button", { name: "Run scenario" })).toBeEnabled();
  });

  it("runs both conditions and compares them, highlighting the best site with bands", async () => {
    const posted = mockApi(facility);
    await openTurkana();
    expect(screen.getByRole("button", { name: "Run with normal conditions" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Drop pins" }));
    fireEvent.click(screen.getByRole("button", { name: "Run with normal conditions" }));
    expect(await screen.findByRole("columnheader", { name: "Normal conditions" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("radio", { name: "Drought" }));
    fireEvent.click(screen.getByRole("button", { name: "Run with drought conditions" }));
    expect(await screen.findByRole("columnheader", { name: "Drought conditions" })).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "Normal conditions" })).toBeInTheDocument();

    expect(posted.map((b) => [b.type, b.params.condition, (b.params.points as unknown[]).length])).toEqual([
      ["facility_placement", "normal", 3],
      ["facility_placement", "drought", 3],
    ]);
    const best = FX["twin:facility:drought"].best_site;
    const row = document.querySelector(`tr[data-site="${String(best)}"]`) as HTMLElement;
    expect(row).toHaveClass("twin-table__best");
    expect(within(row).getByText("Best site")).toBeInTheDocument();
    expect(row.querySelectorAll(".band-bar").length).toBe(2);
    expect(screen.getByTestId("twin-map")).toHaveAttribute("data-best", String(best));
    // the assumptions accordion now holds this run's assumptions
    expect(screen.getByText(FX["twin:facility:drought"].assumptions[0] ?? "")).toBeInTheDocument();
  });

  it("shows a loading state while a scenario runs", async () => {
    let release: (r: Response) => void = () => undefined;
    mockApi(() => new Promise((resolve) => { release = resolve; }));
    await openTurkana();
    fireEvent.click(screen.getByRole("button", { name: "Drop pins" }));
    fireEvent.click(screen.getByRole("button", { name: "Run with normal conditions" }));
    expect(await screen.findByText("Running the scenario many times to show the spread…")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Running…" })).toBeDisabled();
    release(json(FX["twin:facility:normal"]));
    expect(await screen.findByRole("columnheader", { name: "Normal conditions" })).toBeInTheDocument();
    expect(screen.queryByText("Running the scenario many times to show the spread…")).not.toBeInTheDocument();
  });

  it("explains a guardrail refusal (422) in plain words with the server's reason", async () => {
    const reason = "inflow must be at most 21,184 people (20% of the unit population)";
    mockApi(() => Promise.resolve(json({ type: "about:blank", title: "Invalid request", status: 422, detail: reason }, 422)));
    await openTurkana();
    fireEvent.click(screen.getByRole("tab", { name: "Event surge" }));
    fireEvent.click(screen.getByRole("button", { name: "Click a unit" }));
    fireEvent.change(screen.getByLabelText("Visitors (people)"), { target: { value: "10000000" } });
    fireEvent.click(screen.getByRole("button", { name: "Run scenario" }));
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("This scenario was not run");
    expect(alert).toHaveTextContent(reason);
    expect(alert).not.toHaveTextContent(/could not load/i);
  });

  it("links the back-test card to /twin/backtest with its result", async () => {
    mockApi(facility);
    renderWithProviders(<TwinStudio route={ROUTE} />, { route: "/twin" });
    expect(await screen.findByRole("link", { name: "See the full back-test" })).toHaveAttribute("href", "/twin/backtest");
    expect(screen.getByText(/Targets not met/)).toBeInTheDocument();
  });
});

describe("Twin Studio guided flow (UX-02, UX-03, D3)", () => {
  it("opens on Turkana with clinic placement, never on an empty view", async () => {
    mockApi(facility);
    renderWithProviders(<TwinStudio route={ROUTE} />, { route: "/twin" });
    expect(await screen.findByTestId("twin-map")).toHaveAttribute("data-mode", "pins");
    expect(screen.getByRole("tab", { name: "Clinic placement" })).toHaveAttribute("aria-selected", "true");
    for (const step of ["Choose a county", "Choose what to plan", "Place sites and set the options", "Results"]) expect(screen.getByRole("heading", { level: 2, name: step })).toBeInTheDocument();
  });

  it("places a site without the mouse, inside the chosen area, and names it", async () => {
    mockApi(facility);
    renderWithProviders(<TwinStudio route={ROUTE} />, { route: "/twin" });
    await screen.findByTestId("twin-map");
    await waitFor(() => { expect(screen.getByLabelText("Add a site in").querySelectorAll("option").length).toBe(6); });
    fireEvent.change(screen.getByLabelText("Add a site in"), { target: { value: "U-125" } });
    fireEvent.click(screen.getByRole("button", { name: "Add site" }));
    expect(screen.getByText(/Site 1: Turkana North/)).toBeInTheDocument();
  });

  it("fills three example sites in the three areas with the most people", async () => {
    mockApi(facility);
    renderWithProviders(<TwinStudio route={ROUTE} />, { route: "/twin" });
    await screen.findByTestId("twin-map");
    await waitFor(() => { expect(screen.getByRole("button", { name: "Example: three sites" })).toBeEnabled(); });
    fireEvent.click(screen.getByRole("button", { name: "Example: three sites" }));
    const list = screen.getByRole("list", { name: "" });
    expect(within(list).getAllByRole("listitem").map((li) => li.textContent.split(" (")[0])).toEqual(["Site 1: Turkana North", "Site 2: Turkana West", "Site 3: Loima"]);
    expect(screen.getByRole("button", { name: "Add site" })).toBeDisabled();
  });

  it("puts a summary sentence above the results, built from the response", async () => {
    mockApi(facility);
    renderWithProviders(<TwinStudio route={ROUTE} />, { route: "/twin" });
    await screen.findByTestId("twin-map");
    fireEvent.click(screen.getByRole("button", { name: "Drop pins" }));
    fireEvent.click(screen.getByRole("button", { name: "Run with normal conditions" }));
    const summary = await screen.findByText(/covers the most people in normal conditions/);
    expect(summary).toHaveTextContent(/^Site 2/);
    const values = [...summary.querySelectorAll("[data-figure] data")].map((d) => d.getAttribute("value"));
    expect(values).toEqual(["43000", "36700", "60000", "102000", "84200", "122000"]);
  });
});
