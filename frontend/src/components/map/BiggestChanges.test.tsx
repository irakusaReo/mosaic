import { fireEvent, screen, within } from "@testing-library/react";

import type { Schemas } from "../../api/client";
import { json, renderWithProviders } from "../../test/render";
import { BiggestChanges } from "./BiggestChanges";

const H = 4 * Math.log(20); // half-width for Laplace scale 4: approx. margin 7.84 (4 v 4), 15.68 (week on week)
const day = (i: number) => `2026-01-${String(i + 1).padStart(2, "0")}`;
const WEEKS: Schemas["ReleaseSummary"][] = Array.from({ length: 8 }, (_, i) => ({
  release_id: `MOS-PRS-202601${String(i + 1).padStart(2, "0")}-00000${String(i)}`,
  dataset: "presence_weekly",
  period_start: day(i),
  period_end: day(i),
  epsilon: 1,
  rows: 3,
  restricted: false,
  file_sha256: "",
}));

// A rises clearly; C moves by less than the margin; X is in another county
const SERIES: Record<string, { name: string; county: number; values: number[] }> = {
  A: { name: "Alpha", county: 47, values: [100, 100, 100, 100, 120, 120, 120, 120] },
  C: { name: "Gamma", county: 47, values: [300, 300, 300, 300, 304, 304, 304, 304] },
  X: { name: "Other", county: 1, values: [10, 10, 10, 10, 90, 90, 90, 90] },
};
const presence = (i: number): Schemas["Presence"] => ({
  release_id: WEEKS[i]?.release_id ?? "",
  week_start: day(i),
  week_end: day(i),
  rows: Object.entries(SERIES).map(([id, s]) => ({
    unit_id: id,
    unit_name: s.name,
    county_code: s.county,
    value: s.values[i] ?? 0,
    display_value: String(s.values[i] ?? 0),
    ci95_halfwidth: H,
    synthetic_value: 0,
    merged: false,
  })),
  meta: { synthetic: true, generated_at: "", scale_n: 20, scale_note: "" },
});

beforeEach(() => {
  vi.mocked(fetch).mockImplementation((input) => {
    const u = new URL((input as Request).url);
    const i = WEEKS.findIndex((w) => w.period_start === u.searchParams.get("week"));
    if (u.pathname.endsWith("/presence") && i >= 0) return Promise.resolve(json(presence(i)));
    return Promise.resolve(json({ title: "Not found", status: 404 }, 404));
  });
});

function setup(comparison: "4v4" | "wow" = "4v4") {
  const onPickUnit = vi.fn();
  const onComparison = vi.fn();
  renderWithProviders(
    <BiggestChanges
      weeks={WEEKS}
      index={7}
      counties={[
        { code: 1, name: "Mombasa" },
        { code: 47, name: "Nairobi" },
      ]}
      county={47}
      comparison={comparison}
      onCounty={vi.fn()}
      onComparison={onComparison}
      onPickUnit={onPickUnit}
    />,
  );
  return { onPickUnit, onComparison };
}

describe("BiggestChanges (D2)", () => {
  it("ranks only the county's areas, clear changes first, with the approx. margin from each release's noise", async () => {
    const { onPickUnit } = setup();
    expect(screen.getByRole("heading", { name: "Biggest changes in Nairobi" })).toBeInTheDocument();
    const table = await screen.findByRole("table");
    const rows = within(table).getAllByRole("row").slice(1);
    expect(rows).toHaveLength(2); // Other (county 1) is left out
    expect(rows[0]).toHaveTextContent("Alpha");
    expect(rows[0]).toHaveTextContent("Clear change");
    expect(rows[1]).toHaveTextContent("Gamma");
    expect(rows[1]).toHaveTextContent("Within the margin of error: may be noise");
    const margins = [...table.querySelectorAll("td:last-child [data-figure] data")].map((d) => Number(d.getAttribute("value")));
    expect(margins).toHaveLength(2);
    for (const m of margins) expect(m).toBeCloseTo(7.84, 6);
    fireEvent.click(within(rows[0] as HTMLElement).getByRole("button", { name: "Alpha" }));
    expect(onPickUnit).toHaveBeenCalledWith("A");
  });

  it("week on week uses only the last two releases and doubles the margin", async () => {
    setup("wow");
    const table = await screen.findByRole("table");
    expect(within(table).getAllByRole("row")).toHaveLength(3);
    const presenceCalls = vi.mocked(fetch).mock.calls.filter(([r]) => new URL((r as Request).url).pathname.endsWith("/presence"));
    expect(presenceCalls).toHaveLength(2);
    const margins = [...table.querySelectorAll("td:last-child [data-figure] data")].map((d) => Number(d.getAttribute("value")));
    for (const m of margins) expect(m).toBeCloseTo(15.68, 6);
    expect(screen.getByRole("radio", { name: "Week on week" })).toBeChecked();
  });
});
