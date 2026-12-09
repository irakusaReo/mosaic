import { render, screen } from "@testing-library/react";

import { BudgetGauge } from "./BudgetGauge";

describe("<BudgetGauge>", () => {
  it("exposes spent against cap as an accessible meter", () => {
    render(<BudgetGauge label="2026" spent={11.75} cap={13} releases={47} />);
    const meter = screen.getByRole("meter", { name: "2026: privacy budget spent" });
    expect(meter).toHaveAttribute("aria-valuenow", "11.75");
    expect(meter).toHaveAttribute("aria-valuemax", "13");
    expect(meter).toHaveAttribute("aria-valuetext", "11.75 of 13 epsilon spent (90.4%)");
    expect(screen.getByText("Within cap")).toBeInTheDocument();
  });

  it("routes every number through <Figure> with the ledger as source", () => {
    const { container } = render(<BudgetGauge label="2026" spent={11.75} cap={13} releases={47} />);
    const figures = [...container.querySelectorAll("[data-figure]")];
    expect(figures.map((f) => f.querySelector("data")?.textContent)).toEqual(["11.75", "13.00", "47"]);
    expect(figures.every((f) => f.getAttribute("data-source") === "ledger")).toBe(true);
  });

  it("says in words (not colour alone) when the cap is reached, and never overfills", () => {
    const { container } = render(<BudgetGauge label="2025" spent={13} cap={13} releases={52} />);
    expect(screen.getByText(/Cap reached/)).toBeInTheDocument();
    expect(container.querySelector<HTMLElement>(".gauge__fill")?.style.width).toBe("100%");
  });

  it("clamps an over-spent ledger to a full bar", () => {
    const { container } = render(<BudgetGauge label="x" spent={20} cap={13} releases={1} />);
    expect(container.querySelector<HTMLElement>(".gauge__fill")?.style.width).toBe("100%");
    expect(screen.getByRole("meter")).toHaveAttribute("aria-valuenow", "13");
  });
});
