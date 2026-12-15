import { act, fireEvent, render, screen } from "@testing-library/react";
import { MapIcon } from "lucide-react";

import { Badge, Button, Card, Icon, Tooltip } from ".";

describe("ds/Icon (Lucide)", () => {
  it("renders one decorative SVG with the shared class and stroke", () => {
    const { container } = render(<Icon icon={MapIcon} />);
    const svg = container.querySelector("svg");
    expect(svg).not.toBeNull();
    expect(svg?.getAttribute("aria-hidden")).toBe("true");
    expect(svg?.getAttribute("class")).toContain("ds-icon");
    expect(svg?.getAttribute("stroke-width")).toBe("1.75");
    expect(svg?.getAttribute("stroke")).toBe("currentColor");
  });
});

describe("ds/Button", () => {
  it("defaults to a secondary type=button", () => {
    render(<Button>Download</Button>);
    const b = screen.getByRole("button", { name: "Download" });
    expect(b).toHaveAttribute("type", "button");
    expect(b.className).toBe("ds-button ds-button--secondary");
  });

  it("supports primary and quiet variants, an icon and extra classes", () => {
    render(
      <>
        <Button variant="primary" icon={MapIcon} className="extra">Show</Button>
        <Button variant="quiet" type="submit">Go</Button>
      </>,
    );
    const show = screen.getByRole("button", { name: "Show" });
    expect(show.className).toBe("ds-button ds-button--primary extra");
    expect(show.querySelector("svg.ds-icon")).not.toBeNull();
    expect(screen.getByRole("button", { name: "Go" })).toHaveAttribute("type", "submit");
  });
});

describe("ds/Card and Badge", () => {
  it("renders a card with an optional heading", () => {
    render(<Card title="What is protected" as="section">Body</Card>);
    expect(screen.getByRole("heading", { name: "What is protected" })).toBeInTheDocument();
    expect(screen.getByText("Body").closest(".ds-card")?.tagName).toBe("SECTION");
  });

  it("renders a badge with its tone class", () => {
    render(<Badge tone="restricted">Restricted</Badge>);
    expect(screen.getByText("Restricted").className).toBe("ds-badge ds-badge--restricted");
  });
});

describe("ds/Tooltip (WCAG 1.4.13)", () => {
  const setup = () =>
    render(
      <Tooltip label="Flows">
        <a href="/flows" aria-label="Flows">x</a>
      </Tooltip>,
    );

  it("is hidden until hover or keyboard focus", () => {
    setup();
    expect(screen.queryByRole("tooltip")).toBeNull();
    fireEvent.mouseEnter(screen.getByRole("link").parentElement as HTMLElement);
    expect(screen.getByRole("tooltip")).toHaveTextContent("Flows");
    fireEvent.mouseLeave(screen.getByRole("link").parentElement as HTMLElement);
    expect(screen.queryByRole("tooltip")).toBeNull();
    fireEvent.focus(screen.getByRole("link"));
    expect(screen.getByRole("tooltip")).toHaveTextContent("Flows");
  });

  it("closes on Escape and on blur", () => {
    setup();
    fireEvent.focus(screen.getByRole("link"));
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("tooltip")).toBeNull();
    fireEvent.focus(screen.getByRole("link"));
    fireEvent.blur(screen.getByRole("link"));
    expect(screen.queryByRole("tooltip")).toBeNull();
  });

  it("renders only the child when disabled", () => {
    render(
      <Tooltip label="Flows" disabled>
        <a href="/flows">Flows</a>
      </Tooltip>,
    );
    fireEvent.focus(screen.getByRole("link"));
    expect(screen.queryByRole("tooltip")).toBeNull();
  });
});

describe("ds/IconButton", () => {
  it("is a 44 px button named by its label, with a decorative icon", async () => {
    const { IconButton } = await import(".");
    render(<IconButton icon={MapIcon} label="Close" />);
    const b = screen.getByRole("button", { name: "Close" });
    expect(b).toHaveAttribute("type", "button");
    expect(b.className).toBe("ds-icon-button");
    expect(b.querySelector("svg")).toHaveAttribute("aria-hidden", "true");
  });
});

describe("ds/Badge tones", () => {
  it.each(["neutral", "good", "warn", "restricted", "dp", "alert"] as const)("%s", (tone) => {
    render(<Badge tone={tone}>x</Badge>);
    expect(screen.getByText("x")).toHaveClass(`ds-badge--${tone}`);
  });
});

describe("ds/Tooltip keeps focus when it is switched on or off", () => {
  it("does not remount the trigger when `disabled` changes", () => {
    const { rerender } = render(
      <Tooltip label="Collapse" disabled>
        <button type="button">Toggle</button>
      </Tooltip>,
    );
    const b = screen.getByRole("button", { name: "Toggle" });
    b.focus();
    rerender(
      <Tooltip label="Collapse">
        <button type="button">Toggle</button>
      </Tooltip>,
    );
    expect(screen.getByRole("button", { name: "Toggle" })).toBe(b);
    expect(b).toHaveFocus();
  });
});

describe("ds/Tooltip position", () => {
  it("follows its trigger after a layout change, and does not come back at old coordinates after being disabled", () => {
    const { rerender } = render(
      <Tooltip label="Forecasts">
        <button type="button">F</button>
      </Tooltip>,
    );
    const wrap = screen.getByRole("button", { name: "F" }).parentElement as HTMLElement;
    let right = 248;
    wrap.getBoundingClientRect = () => ({ top: 100, height: 40, right, left: right - 50, bottom: 140, width: 50, x: right - 50, y: 100, toJSON: () => ({}) });
    fireEvent.mouseEnter(wrap);
    expect(screen.getByRole("tooltip").style.left).toBe("248px");
    right = 68;
    act(() => { window.dispatchEvent(new Event("mosaic:layoutchange")); });
    expect(screen.getByRole("tooltip").style.left).toBe("68px");
    rerender(
      <Tooltip label="Forecasts" disabled>
        <button type="button">F</button>
      </Tooltip>,
    );
    rerender(
      <Tooltip label="Forecasts">
        <button type="button">F</button>
      </Tooltip>,
    );
    expect(screen.queryByRole("tooltip")).toBeNull();
  });
});
