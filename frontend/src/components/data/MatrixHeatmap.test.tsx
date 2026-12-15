import { fireEvent, render, screen, within } from "@testing-library/react";

import { MatrixHeatmap } from "./MatrixHeatmap";

const NAMES = ["Mombasa", "Kwale", "Kilifi"];
const VALUES = [
  [null, 80, 7],
  [19, null, 20],
  [400, 0, null],
];

/** Shown cells are named by their visible value (WCAG 2.5.3); find them by position. */
const cellAt = (r: number, c: number) => {
  const el = document.querySelector<HTMLElement>(`[data-cell="${String(r)}-${String(c)}"]`);
  if (!el) throw new Error(`no cell ${String(r)}-${String(c)}`);
  return el;
};

function setup() {
  return render(
    <MatrixHeatmap names={NAMES} values={VALUES} releaseId="MOS-ODM-20250801-0da003" threshold={20} ci95={23.97} caption="Flows" />,
  );
}

describe("<MatrixHeatmap>", () => {
  it("shows cells below the display threshold as grey <20, never their value", () => {
    setup();
    const grid = screen.getByRole("grid", { name: "Flows" });
    const suppressed = [...grid.querySelectorAll(".matrix__cell--suppressed")];
    // 7, 19 and 0 are below 20; 20 itself is shown
    expect(suppressed).toHaveLength(3);
    for (const cell of suppressed) {
      expect(cell).toHaveTextContent(/^<20/);
      expect(cell.querySelector("[data-figure]")).toHaveAttribute("data-suppressed", "true");
      expect(cell.querySelector("data")).toHaveAttribute("value", "");
      expect(cell.querySelector("data")?.textContent).toBe("<20");
    }
    expect(cellAt(1, 2)).toHaveTextContent(/^20/);
  });

  it("leaves the diagonal empty and colours shown cells", () => {
    const { container } = setup();
    expect(container.querySelectorAll(".matrix__cell--diag")).toHaveLength(3);
    expect(container.querySelector(".matrix__cell--diag")?.textContent).toBe("");
    const cell = cellAt(2, 0);
    expect(cell.getAttribute("style")).toMatch(/var\(--seq-\d\)/);
    expect(cell).not.toHaveAttribute("aria-label");
    expect(screen.getAllByRole("gridcell").filter((c) => c.classList.contains("matrix__cell--suppressed")).every((c) => !c.getAttribute("style"))).toBe(true);
  });

  it("names the release and CI in each cell's tooltip", () => {
    setup();
    const cell = cellAt(2, 0);
    expect(within(cell).getByRole("tooltip")).toHaveTextContent("Release MOS-ODM-20250801-0da003 · margin of error (95%) 376 to 424 · Kilifi to Mombasa");
  });

  it("has one tab stop and moves with the arrow keys", () => {
    setup();
    const tabbable = screen.getAllByRole("gridcell").filter((c) => c.tabIndex === 0);
    expect(tabbable).toHaveLength(1);
    const start = cellAt(0, 1);
    start.focus();
    fireEvent.keyDown(start, { key: "ArrowDown" });
    expect(document.activeElement).toBe(screen.getByRole("gridcell", { name: "Kwale to Kwale: same county, not shown" }));
    fireEvent.keyDown(document.activeElement as Element, { key: "ArrowRight" });
    expect(document.activeElement).toBe(cellAt(1, 2));
    fireEvent.keyDown(document.activeElement as Element, { key: "Home" });
    expect(document.activeElement).toBe(cellAt(1, 0));
    expect(screen.getAllByRole("gridcell").filter((c) => c.tabIndex === 0)).toEqual([document.activeElement]);
  });

  it("shows the suppressed key in the legend", () => {
    setup();
    expect(screen.getByRole("group", { name: /Legend/ })).toHaveTextContent(/Too few to show \(<20.*hidden to protect privacy/);
  });
});
