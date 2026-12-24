import { HEALTH, json } from "../test/render";
import { api, ApiError, unwrap } from "./client";

describe("api client", () => {
  it("returns typed data on 2xx", async () => {
    vi.mocked(fetch).mockResolvedValue(json(HEALTH));
    const health = unwrap(await api.GET("/api/v1/health"));
    expect(health.meta.synthetic).toBe(true);
  });

  it("throws ApiError carrying the RFC 7807 problem on 4xx", async () => {
    const problem = { type: "about:blank", title: "Not built yet", status: 503, detail: "make releases" };
    vi.mocked(fetch).mockResolvedValue(json(problem, 503));
    const result = await api.GET("/api/v1/mpesa");
    expect(() => unwrap(result)).toThrow(ApiError);
    try {
      unwrap(result);
    } catch (e) {
      expect(e).toBeInstanceOf(ApiError);
      expect((e as ApiError).status).toBe(503);
      expect((e as ApiError).message).toBe("Not built yet");
    }
  });
});
