import { apiOrigin } from "./config";

describe("apiOrigin", () => {
  it.each([
    ["https://mosaic-api.example.test/api/v1", "https://mosaic-api.example.test"],
    ["https://mosaic-api.example.test/api/v1/", "https://mosaic-api.example.test"],
    ["http://localhost:8000", "http://localhost:8000"],
    [undefined, "http://localhost:8000"],
  ])("maps %s to %s", (raw, origin) => {
    expect(apiOrigin(raw)).toBe(origin);
  });
});
