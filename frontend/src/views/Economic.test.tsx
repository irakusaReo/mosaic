import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { ECONOMIC_NOTICE } from "../content/economic";
import { ROUTES } from "../routes";
import { json, renderWithProviders } from "../test/render";
import { Economic } from "./Economic";

import FX from "../test/fixtures.json";

vi.mock("../components/map/CountyMap", () => ({
  CountyMap: (p: { onSelect: (c: number) => void; tokens: Record<number, string> }) => (
    <button type="button" data-testid="county-map" data-coloured={Object.keys(p.tokens).length} onClick={() => { p.onSelect(42); }}>map</button>
  ),
}));

const found = ROUTES.find((r) => r.path === "/economic");
if (!found) throw new Error("no /economic route");
const ROUTE = found;

function mockApi(fail: string[] = []) {
  const asked: string[] = [];
  vi.mocked(fetch).mockImplementation((input) => {
    const u = new URL((input as Request).url);
    const p = u.pathname.replace(/^\/api\/v1/, "");
    asked.push(p + u.search);
    const body = fail.includes(p)
      ? undefined
      : ({ "/mpesa": FX.mpesa, "/mpesa/categories": FX["mpesa:categories"], "/mpesa/value-bands": FX["mpesa:bands"], "/mpesa/events": FX["mpesa:events"], "/mpesa/forecast": FX["mpesa:forecast"], "/geo/counties": { type: "FeatureCollection", features: [] } } as Record<string, unknown>)[p] ??
        (p.startsWith("/releases/") ? FX["release:mpx"] : undefined);
    return Promise.resolve(body === undefined ? json({ title: "Not found", status: 404 }, 404) : json(body));
  });
  return asked;
}
const open = (route = "/economic") => { renderWithProviders(<Economic route={ROUTE} />, { route }); };

describe("Economic signals (07, ADR 0012)", () => {
  it("shows the API's exact notice before any data arrives, with no way to close it", async () => {
    mockApi(["/mpesa"]);
    open();
    const notice = screen.getByRole("note", { name: "M-PESA notice" });
    expect(notice).toHaveTextContent(ECONOMIC_NOTICE);
    expect(ECONOMIC_NOTICE).toBe(FX.mpesa.notice);
    expect(within(notice).queryByRole("button")).not.toBeInTheDocument();
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(notice).toBeInTheDocument();
  });

  it("states the headline, the lag as a safeguard, and the release behind it", async () => {
    mockApi();
    open();
    expect(await screen.findByText(/a safeguard against market-moving use/)).toBeInTheDocument();
    expect(screen.getByText(/^Published/, { selector: "strong" })).toHaveTextContent("Published 4");
    const last = FX.mpesa.periods.at(-1)?.release_id ?? "";
    expect(screen.getAllByText(new RegExp(last)).length).toBeGreaterThan(0);
  });

  it("choosing a county on the map drives the whole page", async () => {
    const asked = mockApi();
    open();
    fireEvent.click(await screen.findByTestId("county-map"));
    expect(await screen.findByRole("heading", { name: "What people use M-PESA for: Kisumu" })).toBeInTheDocument();
    await waitFor(() => { expect(asked).toContain("/mpesa/categories?county_code=42"); });
    expect(screen.getByLabelText("County")).toHaveValue("42");
  });

  it("compares up to four places and keeps the add control closed when full", async () => {
    mockApi();
    open("/economic?county=23&compare=42,47");
    const slots = await screen.findByRole("list", { name: "Places shown" });
    expect(within(slots).getAllByRole("listitem").map((l) => l.textContent)).toEqual(["Turkana", "Kisumu", "Nairobi"]);
    fireEvent.change(screen.getByLabelText("Add a place"), { target: { value: "0" } });
    expect(within(slots).getAllByRole("listitem")).toHaveLength(4);
    expect(screen.getByLabelText("Add a place")).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Remove Kisumu" }));
    expect(within(slots).getAllByRole("listitem").map((l) => l.textContent)).toEqual(["Turkana", "Nairobi", "Kenya"]);
  });

  it("names the events on the chart and reports the back-test, including what missed", async () => {
    mockApi();
    open("/economic?county=23");
    const events = await screen.findByRole("list", { name: "Injected events on the chart" });
    expect(events).toHaveTextContent("Drought");
    expect(events).not.toHaveTextContent("Flood");
    expect(await screen.findByText(/on weeks kept aside for testing/)).toHaveTextContent(`${String(FX["mpesa:forecast"].across_counties.pct_counties_selected_beating_baseline_held_out)}%`);
  });

  it("offers a table of the chart, built when opened, that tells estimates from published weeks", async () => {
    mockApi();
    open("/economic?county=23");
    await screen.findByText(/How good is the estimate/);
    expect(screen.queryByRole("region", { name: "Index by week" })).not.toBeInTheDocument();
    const details = screen.getByText("Table: every week on the chart").closest("details") as HTMLDetailsElement;
    details.open = true;
    fireEvent(details, new Event("toggle"));
    const table = await screen.findByRole("region", { name: "Index by week" });
    expect(within(table).getAllByText("Published")).toHaveLength(FX.mpesa.periods.length);
    expect(within(table).getAllByText("Estimate")).toHaveLength(4);
  });

  it("shows five categories on one page with their share, and downloads without a preview flag", async () => {
    mockApi();
    open("/economic?county=23");
    await waitFor(() => { expect(document.querySelectorAll(".small-multiple")).toHaveLength(5); });
    await waitFor(() => { expect(screen.getAllByRole("link", { name: "Parquet" })).toHaveLength(3); });
    for (const a of screen.getAllByRole("link", { name: "Parquet" })) expect(a.getAttribute("href")).toMatch(/\/releases\/MOS-MP[A-Z]-.*format=parquet$/);
  });
});
