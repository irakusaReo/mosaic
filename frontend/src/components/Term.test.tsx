import { fireEvent, render, screen } from "@testing-library/react";

import { GLOSSARY, glossaryTip } from "../content/glossary";
import { Term } from "./Term";

describe("<Term>", () => {
  it("shows the plain label and describes it with the glossary entry", () => {
    render(<Term id="privacyBudget" />);
    const button = screen.getByRole("button", { name: GLOSSARY.privacyBudget.label });
    expect(button).toHaveAccessibleDescription(glossaryTip("privacyBudget"));
    expect(glossaryTip("privacyBudget")).toContain("ε (epsilon)");
  });

  it("opens on tap or focus and always closes on Escape (WCAG 1.4.13)", () => {
    const { container } = render(<Term id="phoneLines">1,612 phone lines</Term>);
    const button = screen.getByRole("button", { name: "1,612 phone lines" });
    const term = container.querySelector(".term");
    expect(term).not.toHaveAttribute("data-open");
    fireEvent.focus(button);
    expect(term).toHaveAttribute("data-open");
    fireEvent.keyDown(document, { key: "Escape" });
    expect(term).not.toHaveAttribute("data-open");
    fireEvent.mouseEnter(term as Element);
    expect(term).toHaveAttribute("data-open");
    fireEvent.keyDown(document, { key: "Escape" });
    expect(term).not.toHaveAttribute("data-open");
    fireEvent.click(button);
    expect(term).toHaveAttribute("data-open");
  });
});

describe("glossary", () => {
  it("never uses the banned words (10 §B)", () => {
    const all = JSON.stringify(GLOSSARY).toLowerCase();
    for (const banned of ["anonymous", "100% private", "marketplace", "sells", "impossible to re-identify"]) expect(all).not.toContain(banned);
  });

  it("never calls a phone-line count people (D1)", () => {
    expect(GLOSSARY.phoneLines.text).toMatch(/not a person/);
    expect(GLOSSARY.phoneLines.label).toBe("estimated phone lines");
  });
});
