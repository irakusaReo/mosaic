import { useMemo } from "react";

import { countyOptions, unitOptions, type Place } from "../../lib/places";
import { Combobox } from "./Combobox";

type County = { code: number; name: string };
type Unit = { unit_id: string; unit_name: string; county_code: number; merged: boolean };

/**
 * One place picker for every view: a County combobox and, when `units` are given, a linked
 * "Sub-county / area" combobox that lists only that county's release units. Map explorer uses
 * both; Flows and Twin Studio use the county box alone. The caller owns the state (URL).
 */
export function PlacePicker({
  counties,
  units,
  value,
  onChange,
  all = true,
  idPrefix = "place",
  countyLabel = "County",
}: {
  counties: readonly County[];
  units?: readonly Unit[];
  value: Place;
  onChange: (next: Place) => void;
  /** offer "All Kenya" (Map, Flows); Twin Studio needs a county */
  all?: boolean;
  idPrefix?: string;
  countyLabel?: string;
}) {
  const cOpts = useMemo(() => countyOptions(counties, { all }), [counties, all]);
  const uOpts = useMemo(() => (units ? unitOptions(units, value.county) : []), [units, value.county]);
  return (
    <div className="place-picker" role="group" aria-label="Choose a place">
      <Combobox
        id={`${idPrefix}-county`}
        label={countyLabel}
        options={cOpts}
        value={value.county === null ? "" : String(value.county)}
        onChange={(v) => {
          onChange({ county: v ? Number(v) : null, unit: null });
        }}
        placeholder="Type a county name"
      />
      {units ? (
        <Combobox
          id={`${idPrefix}-unit`}
          label="Sub-county / area"
          options={value.county === null ? [{ value: "", label: "" }] : uOpts}
          value={value.unit ?? ""}
          onChange={(v) => {
            onChange({ county: value.county, unit: v || null });
          }}
          disabled={value.county === null}
          hint="Choose a county first"
          placeholder={value.county === null ? "Choose a county first" : "Type an area name"}
        />
      ) : null}
    </div>
  );
}
