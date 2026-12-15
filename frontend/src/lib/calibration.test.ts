import type { Schemas } from "../api/client";
import { countyPeople, nationalPeople, roundEstimate } from "./calibration";

const CAL: Schemas["Calibration"] = {
  honesty_note: "",
  method: {},
  national: { pop_est: 47480645 },
  counties: [{ county_code: 23, pop_est: 926000.4 }, { county_code: 1, pop_est: "x" }],
  ridge: {},
  meta: { synthetic: true, generated_at: "", scale_n: 20, scale_note: "" },
};

describe("calibration reads", () => {
  it("reads national and county estimates, and rejects non-numbers", () => {
    expect(nationalPeople(CAL)).toBe(47480645);
    expect(countyPeople(CAL, 23)).toBe(926000.4);
    expect(countyPeople(CAL, 1)).toBeNull();
    expect(countyPeople(CAL, 99)).toBeNull();
  });

  it("rounds estimates to three significant figures", () => {
    expect(roundEstimate(888252)).toBe(888000);
    expect(roundEstimate(47480645)).toBe(47500000);
    expect(roundEstimate(1612)).toBe(1610);
  });
});
