import { render, screen } from "@testing-library/react";

import { Figure } from "./Figure";

describe("<Figure>", () => {
  it("formats with en-GB grouping, tabular value and a release source tooltip", () => {
    render(<Figure value={12345.678} digits={1} source="MOS-PRS-20250804-75d5ba" />);
    const value = screen.getByText("12,345.7");
    expect(value.tagName).toBe("DATA");
    expect(value).toHaveAttribute("value", "12345.678");
    expect(screen.getByRole("tooltip")).toHaveTextContent("Release MOS-PRS-20250804-75d5ba");
    expect(value).toHaveAccessibleDescription("Release MOS-PRS-20250804-75d5ba");
  });

  it("labels numbers not tied to a release as synthetic demo data", () => {
    render(<Figure value={47} source="synthetic" />);
    expect(screen.getByRole("tooltip")).toHaveTextContent(/^Synthetic demo data$/);
  });

  it("adds the 95% CI to the tooltip when given", () => {
    render(<Figure value={120} ci={[101.2, 138.9]} digits={0} unit="%" source="MOS-NET-20250804-aaaaaa" />);
    expect(screen.getByRole("tooltip")).toHaveTextContent("Release MOS-NET-20250804-aaaaaa · 95% CI 101% to 139%");
  });

  it("shows a suppressed cell as grey <20, never a value", () => {
    const { container } = render(<Figure value={null} source="MOS-ODM-20250801-bbbbbb" />);
    expect(screen.getByText("<20")).toHaveClass("figure__value--suppressed");
    expect(container.querySelector("[data-figure]")).toHaveAttribute("data-suppressed", "true");
    expect(screen.getByRole("tooltip")).toHaveTextContent(/^Suppressed: fewer than 20/);
  });
});
