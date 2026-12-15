import { screen, within } from "@testing-library/react";

import { renderWithProviders } from "../../test/render";
import { AnswerBubble, type AskResult } from "./AnswerBubble";
import { CitationChip, citationPeriod, citationTarget } from "./CitationChip";

const META = { synthetic: true as const, generated_at: "2026-12-10T00:00:00+00:00", release_ids: ["MOS-PRS-20250804-75d5ba"], scale_n: 20, scale_note: "" };

const GROUNDED: AskResult = {
  answer:
    "The calibrated estimate for Turkana in the week 2025-08-04 to 2025-08-10 is 888,252 people, with an approx. 95% error bound of ±14,965 (calibration method 04 §3).",
  citations: ["MOS-PRS-20250804-75d5ba", "MOS-PRS-20250804-75d5ba#c23", "artifact:calibration#c23"],
  figures: [{ value: 888252, unit: "people (model estimate)", source_id: "MOS-PRS-20250804-75d5ba#c23" }],
  grounded: true,
  mode: "extractive",
  refused: false,
  refusal_reason: null,
  confidence: "high",
  meta: META,
};

const REFUSED: AskResult = {
  answer: "Mosaic only publishes aggregate, differentially private counts for areas. It cannot answer questions about individual people.",
  citations: [],
  figures: [],
  grounded: true,
  mode: "extractive",
  refused: true,
  refusal_reason: "individual",
  confidence: "high",
  meta: { ...META, release_ids: [] },
};

describe("citation chips", () => {
  it("link a release or a county document to its release in the catalogue", () => {
    expect(citationTarget("MOS-PRS-20250804-75d5ba#c23")).toBe("/catalogue?id=MOS-PRS-20250804-75d5ba");
    renderWithProviders(<CitationChip id="MOS-PRS-20250804-75d5ba#c23" />);
    const link = screen.getByRole("link", { name: /MOS-PRS-20250804-75d5ba/ });
    expect(link).toHaveAttribute("href", "/catalogue?id=MOS-PRS-20250804-75d5ba");
  });

  it("show artefacts and methodology sections as labelled chips without a catalogue link", () => {
    expect(citationTarget("artifact:calibration#c23")).toBeNull();
    renderWithProviders(<CitationChip id="doc:02-DP-SPEC#privacy-unit" />);
    expect(screen.queryByRole("link")).toBeNull();
    expect(screen.getByText(/02-DP-SPEC/)).toBeInTheDocument();
  });

  it("are deduplicated per release in an answer, with every number in a <Figure>", () => {
    const { container } = renderWithProviders(<AnswerBubble question="Q" result={GROUNDED} />);
    const links = screen.getAllByRole("link", { name: /MOS-PRS-20250804-75d5ba/ });
    expect(links).toHaveLength(1);
    expect(screen.getByText("Grounded")).toBeInTheDocument();
    expect(screen.getByText("Extractive")).toBeInTheDocument();
    const answer = container.querySelector(".answer__text");
    const nums = [...(answer?.querySelectorAll("[data-figure] data") ?? [])].map((d) => d.textContent);
    expect(nums).toEqual(["888,252", "95", "14,965"]);
    // no bare digits outside figures, dates and IDs
    const bare = (answer?.textContent ?? "")
      .replace("04 §3", "")
      .replace(/\d{4}-\d{2}-\d{2}/g, "")
      .replace(/MOS-[A-Z]{3}-\d{8}-[0-9a-f]{6}/g, "");
    const inFigures = nums.join("");
    expect(bare.replace(/[^\d]/g, "")).toBe(inFigures.replace(/[^\d]/g, ""));
  });
});

describe("refusals", () => {
  it("render in a distinct style that states the reason, with no citations or grounded badge", () => {
    const { container } = renderWithProviders(<AnswerBubble question="Where does Otieno from Lodwar sleep?" result={REFUSED} />);
    const bubble = container.querySelector(".answer");
    expect(bubble).toHaveClass("answer--refused");
    const region = within(bubble as HTMLElement);
    expect(region.getByText("Refused: individual-level question")).toBeInTheDocument();
    expect(region.getByText(/cannot answer questions about individual people/)).toBeInTheDocument();
    expect(region.queryByRole("link")).toBeNull();
    expect(region.queryByText("Grounded")).toBeNull();
  });
});

describe("citationPeriod (UX-10)", () => {
  it("names the week or month a release covers from its ID", () => {
    expect(citationPeriod("MOS-PRS-20250804-75d5ba#c23")).toBe("week of 4 Aug 2025");
    expect(citationPeriod("MOS-ODM-20250801-0da003")).toBe("month of August 2025");
    expect(citationPeriod("artifact:alerts")).toBeNull();
  });
});

describe("refusal alternatives (UX-10)", () => {
  it("offers two questions about areas, which can be asked with one click", () => {
    const onAsk = vi.fn();
    renderWithProviders(<AnswerBubble question="Where does Otieno from Lodwar sleep?" result={REFUSED} onAsk={onAsk} />);
    expect(screen.getByText("Refused: individual-level question")).toBeInTheDocument();
    expect(screen.getByText(/can't answer questions about individual people/)).toBeInTheDocument();
    const buttons = screen.getAllByRole("button", { name: /Turkana|Machakos/ });
    expect(buttons).toHaveLength(2);
    buttons[0]?.click();
    expect(onAsk).toHaveBeenCalledWith(expect.stringMatching(/^How many phone lines were seen in Turkana/));
  });
});
