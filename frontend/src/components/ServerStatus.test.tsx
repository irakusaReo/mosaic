import { act, screen } from "@testing-library/react";

import { HEALTH, json, renderWithProviders } from "../test/render";
import { ServerStatus } from "./ServerStatus";

describe("<ServerStatus>", () => {
  it("shows the waking state once /health has taken longer than the threshold", async () => {
    vi.useFakeTimers();
    vi.mocked(fetch).mockImplementation(() => new Promise<Response>(() => undefined)); // never answers
    renderWithProviders(<ServerStatus thresholdMs={3000} />);

    await act(() => vi.advanceTimersByTimeAsync(2900));
    expect(screen.queryByText("Waking the demo server…")).not.toBeInTheDocument();

    await act(() => vi.advanceTimersByTimeAsync(200));
    expect(screen.getByRole("status")).toHaveTextContent("Waking the demo server…");
    // 07: no duration or hosting claims in the copy
    expect(screen.getByRole("status").textContent).not.toMatch(/\d|second|minute|render|free/i);
  });

  it("shows nothing when /health answers quickly", async () => {
    vi.mocked(fetch).mockResolvedValue(json(HEALTH));
    renderWithProviders(<ServerStatus thresholdMs={50} />);
    await new Promise((r) => setTimeout(r, 120));
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    expect(fetch).toHaveBeenCalledTimes(1);
    const req = vi.mocked(fetch).mock.calls[0]?.[0] as Request;
    expect(req.url).toBe("http://localhost:8000/api/v1/health");
  });
});
