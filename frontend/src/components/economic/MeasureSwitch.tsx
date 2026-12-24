import type { Measure } from "../../lib/economy";

export function MeasureSwitch({ measure, onChange, name = "econ-view" }: { measure: Measure; onChange: (m: Measure) => void; name?: string }) {
  return (
    <fieldset className="segmented">
      <legend>Show</legend>
      {(["yoy", "index"] as const).map((v) => (
        <label key={v} className={v === measure ? "segmented__opt segmented__opt--on" : "segmented__opt"}>
          <input type="radio" name={name} value={v} checked={v === measure} onChange={() => { onChange(v); }} />
          {v === "yoy" ? "Change on a year ago" : "Index"}
        </label>
      ))}
    </fieldset>
  );
}
