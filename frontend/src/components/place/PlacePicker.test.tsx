import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";

import type { Place } from "../../lib/places";
import { Combobox } from "./Combobox";
import { PlacePicker } from "./PlacePicker";

const OPTS = [
  { value: "", label: "All Kenya" },
  { value: "1", label: "Mombasa" },
  { value: "47", label: "Nairobi" },
  { value: "23", label: "Turkana" },
];

function Box({ initial = "", onChange = vi.fn() }: { initial?: string; onChange?: (v: string) => void }) {
  const [v, setV] = useState(initial);
  return (
    <Combobox
      id="c"
      label="County"
      options={OPTS}
      value={v}
      onChange={(x) => {
        setV(x);
        onChange(x);
      }}
    />
  );
}

const input = () => screen.getByRole("combobox", { name: "County" });

describe("Combobox (WAI-ARIA list autocomplete)", () => {
  it("is a labelled combobox, collapsed, showing the chosen option", () => {
    render(<Box initial="23" />);
    expect(input()).toHaveAttribute("aria-expanded", "false");
    expect(input()).toHaveAttribute("aria-autocomplete", "list");
    expect(input()).toHaveValue("Turkana");
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
  });

  it("filters as you type and announces the number of results", () => {
    render(<Box />);
    fireEvent.change(input(), { target: { value: "na" } });
    expect(input()).toHaveAttribute("aria-expanded", "true");
    const list = screen.getByRole("listbox");
    expect(within(list).getAllByRole("option").map((o) => o.textContent)).toEqual(["Nairobi", "Turkana"]);
    expect(input()).toHaveAttribute("aria-controls", list.id);
    expect(screen.getByRole("status")).toHaveTextContent("2 results");
  });

  it("moves the active option with the arrow keys (wrapping) and picks it with Enter", () => {
    const onChange = vi.fn();
    render(<Box onChange={onChange} />);
    fireEvent.change(input(), { target: { value: "na" } });
    fireEvent.keyDown(input(), { key: "ArrowDown" });
    const first = screen.getByRole("option", { name: "Nairobi" });
    expect(input()).toHaveAttribute("aria-activedescendant", first.id);
    expect(first).toHaveAttribute("aria-selected", "true");
    fireEvent.keyDown(input(), { key: "ArrowDown" });
    fireEvent.keyDown(input(), { key: "ArrowDown" }); // wraps to the first
    expect(input()).toHaveAttribute("aria-activedescendant", first.id);
    fireEvent.keyDown(input(), { key: "ArrowUp" }); // wraps to the last
    fireEvent.keyDown(input(), { key: "Enter" });
    expect(onChange).toHaveBeenLastCalledWith("23");
    expect(input()).toHaveValue("Turkana");
    expect(input()).toHaveAttribute("aria-expanded", "false");
  });

  it("opens on ArrowDown with an empty box, All Kenya first", () => {
    render(<Box />);
    fireEvent.keyDown(input(), { key: "ArrowDown" });
    expect(screen.getAllByRole("option")[0]).toHaveTextContent("All Kenya");
  });

  it("Escape closes the list, then a second Escape restores the chosen name", () => {
    render(<Box initial="1" />);
    fireEvent.change(input(), { target: { value: "tur" } });
    fireEvent.keyDown(input(), { key: "Escape" });
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
    fireEvent.keyDown(input(), { key: "Escape" });
    expect(input()).toHaveValue("Mombasa");
  });

  it("picks an option with a click", () => {
    const onChange = vi.fn();
    render(<Box onChange={onChange} />);
    fireEvent.keyDown(input(), { key: "ArrowDown" });
    fireEvent.click(screen.getByRole("option", { name: "Mombasa" }));
    expect(onChange).toHaveBeenLastCalledWith("1");
  });

  it("shows 'No matches' (not an option) when nothing matches", () => {
    render(<Box />);
    fireEvent.change(input(), { target: { value: "zzz" } });
    expect(screen.queryAllByRole("option")).toHaveLength(0);
    expect(screen.getByText("No matches")).toBeInTheDocument();
  });

  it("has a clear button that resets to the first option and returns focus", () => {
    const onChange = vi.fn();
    render(<Box initial="47" onChange={onChange} />);
    fireEvent.click(screen.getByRole("button", { name: "Clear County" }));
    expect(onChange).toHaveBeenLastCalledWith("");
    expect(input()).toHaveFocus();
    expect(screen.queryByRole("button", { name: "Clear County" })).not.toBeInTheDocument();
  });

  it("restores the chosen name when focus leaves without a pick", () => {
    render(<Box initial="47" />);
    fireEvent.change(input(), { target: { value: "xx" } });
    fireEvent.blur(input());
    expect(input()).toHaveValue("Nairobi");
  });

  it("follows a value changed from outside (e.g. a map click)", () => {
    const { rerender } = render(<Combobox id="c" label="County" options={OPTS} value="1" onChange={vi.fn()} />);
    rerender(<Combobox id="c" label="County" options={OPTS} value="23" onChange={vi.fn()} />);
    expect(input()).toHaveValue("Turkana");
  });
});

const COUNTIES = [
  { code: 47, name: "Nairobi" },
  { code: 6, name: "Taita Taveta" },
];
const UNITS = [
  { unit_id: "U-280", unit_name: "Westlands", county_code: 47, merged: false },
  { unit_id: "U-024", unit_name: "Voi", county_code: 6, merged: true },
];

function Picker({ onChange = vi.fn() }: { onChange?: (p: Place) => void }) {
  const [p, setP] = useState<Place>({ county: null, unit: null });
  return (
    <PlacePicker
      counties={COUNTIES}
      units={UNITS}
      value={p}
      onChange={(next) => {
        setP(next);
        onChange(next);
      }}
    />
  );
}

describe("PlacePicker: linked county and sub-county", () => {
  it("disables the area box until a county is chosen, then lists only that county's areas", () => {
    const onChange = vi.fn();
    render(<Picker onChange={onChange} />);
    const area = screen.getByRole("combobox", { name: "Sub-county / area" });
    expect(area).toBeDisabled();
    const county = screen.getByRole("combobox", { name: "County" });
    fireEvent.change(county, { target: { value: "nai" } });
    fireEvent.keyDown(county, { key: "Enter" }); // Enter with one match picks it
    expect(onChange).toHaveBeenLastCalledWith({ county: 47, unit: null });
    expect(area).toBeEnabled();
    expect(area).toHaveValue("Whole county");
    fireEvent.keyDown(area, { key: "ArrowDown" });
    expect(screen.getAllByRole("option").map((o) => o.textContent)).toEqual(["Whole county", "Westlands"]);
    act(() => {
      fireEvent.click(screen.getByRole("option", { name: "Westlands" }));
    });
    expect(onChange).toHaveBeenLastCalledWith({ county: 47, unit: "U-280" });
  });

  it("labels a merged area plainly", () => {
    render(<Picker />);
    const county = screen.getByRole("combobox", { name: "County" });
    fireEvent.change(county, { target: { value: "taita" } });
    fireEvent.keyDown(county, { key: "Enter" });
    fireEvent.keyDown(screen.getByRole("combobox", { name: "Sub-county / area" }), { key: "ArrowDown" });
    expect(screen.getByRole("option", { name: /Other areas \(combined to protect privacy\)/ })).toHaveTextContent("Includes Voi");
  });

  it("county-only mode (Flows, Twin) has no area box", () => {
    render(<PlacePicker counties={COUNTIES} value={{ county: 47, unit: null }} onChange={vi.fn()} all={false} />);
    expect(screen.queryByRole("combobox", { name: "Sub-county / area" })).not.toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "County" })).toHaveValue("Nairobi");
  });
});
