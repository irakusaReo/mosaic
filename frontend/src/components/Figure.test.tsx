import { render, screen } from "@testing-library/react";

import { Figure } from "./Figure";

describe("<Figure>", () => {
  it("uses the manifest display threshold for suppressed values", () => {
    render(<Figure value={null} threshold={25} source="MOS-ODM-20250801-0da003" />);
    expect(screen.getByText("<25")).toBeInTheDocument();
    expect(screen.getByRole("tooltip")).toHaveTextContent("Hidden to protect privacy: fewer than 25 · Release MOS-ODM-20250801-0da003");
  });

  it("signs changes and names non-release sources", () => {
    render(<Figure value={12.34} digits={1} unit="%" signed source="ledger" note="Change against last week" />);
    expect(screen.getByText("+12.3%")).toBeInTheDocument();
    expect(screen.getByRole("tooltip")).toHaveTextContent("Privacy budget ledger · Change against last week");
  });

  it("labels verified facts by ID", () => {
    render(<Figure value={47564296} source="F-05" />);
    expect(screen.getByText("47,564,296")).toBeInTheDocument();
    expect(screen.getByRole("tooltip")).toHaveTextContent("Verified fact F-05");
  });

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
    expect(screen.getByRole("tooltip")).toHaveTextContent("Release MOS-NET-20250804-aaaaaa · margin of error (95%) 101% to 139%");
  });

  it("shows a suppressed cell as grey <20, never a value", () => {
    const { container } = render(<Figure value={null} source="MOS-ODM-20250801-bbbbbb" />);
    expect(screen.getByText("<20")).toHaveClass("figure__value--suppressed");
    expect(container.querySelector("[data-figure]")).toHaveAttribute("data-suppressed", "true");
    expect(screen.getByRole("tooltip")).toHaveTextContent(/^Hidden to protect privacy: fewer than 20 · Release MOS-ODM-20250801-bbbbbb$/);
  });

  it("never puts an interval on a suppressed value, so it cannot be read back (P19 privacy review)", () => {
    render(<Figure value={null} ci={[2, 26]} source="MOS-PRS-20250804-aaaaaa" />);
    expect(screen.getByRole("tooltip")).not.toHaveTextContent("CI");
  });
});
