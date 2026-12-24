import type { ReactNode } from "react";

import type { Schemas } from "../../api/client";
import { Figure } from "../Figure";
import { Term } from "../Term";
import { AREA_ALTERNATIVES } from "../../content/ask";
import { CitationChip, uniqueCitations } from "./CitationChip";
import { isEconomicSource } from "../../content/economic";
import { EconomicNotice } from "../economic/EconomicNotice";
import { Badge } from "../ds";

export type AskResult = Schemas["AskResponse"];

export const REFUSAL_LABEL: Record<string, string> = {
  individual: "individual-level question",
  law_enforcement: "law-enforcement use",
  protest: "protest or crowd monitoring",
  real_customers: "real customer data",
  raw_data: "raw or record-level data",
  credit: "credit scoring or lending",
  trading: "market-trading use",
  business: "question about a specific business",
};

export const MODE_LABEL: Record<string, string> = { ollama: "written by a local language model", extractive: "quoted from releases" };
const MODE_BADGE: Record<string, ReactNode> = { ollama: "Local language model", extractive: <Term id="extractive">Extractive</Term> };

// Dates, months and IDs stay text; everything else that looks like a quantity becomes a <Figure>.
const TOKEN =
  /(MOS-[A-Z]{3}-\d{8}-[0-9a-f]{6}(?:#c\d+)?|ALR-\d{8}-[0-9a-f]{8}|U-\d{3}|\d{4}-\d{2}-\d{2}|\d{4}-\d{2}\b|\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)/g;
const NUMBER = /^(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?$/;

/** Answer prose with each number wrapped in <Figure> (07: every number goes through Figure). */
export function AnswerText({ text, source }: { text: string; source: string }): ReactNode[] {
  const out: ReactNode[] = [];
  let last = 0;
  let k = 0;
  for (const m of text.matchAll(TOKEN)) {
    const tok = m[0];
    const at = m.index;
    if (!NUMBER.test(tok)) continue;
    // a number glued to a word or a section sign (e.g. "04 §3", "1.96·sqrt") is left as text
    const before = text[at - 1] ?? " ";
    if (/[\w§·]/.test(before) || /^\d/.test(text[at + tok.length] ?? "")) continue;
    // section references such as "04 §3" and zero-padded codes stay as written
    if (/^0\d/.test(tok) || text.startsWith(" §", at + tok.length)) continue;
    out.push(text.slice(last, at));
    const digits = tok.includes(".") ? (tok.split(".")[1]?.length ?? 0) : 0;
    out.push(<Figure key={k++} value={Number(tok.replaceAll(",", ""))} digits={digits} source={source} />);
    last = at + tok.length;
  }
  out.push(text.slice(last));
  return out;
}

const releaseOf = (id: string) => /^MOS-[A-Z]{3}-\d{8}-[0-9a-f]{6}/.exec(id)?.[0] ?? id;

export function AnswerBubble({ question, result, onAsk }: { question: string; result: AskResult; onAsk?: ((q: string) => void) | undefined }) {
  const primary = releaseOf(result.citations[0] ?? "synthetic");
  if (result.refused) {
    const reason = REFUSAL_LABEL[result.refusal_reason ?? ""] ?? "outside what Mosaic answers";
    return (
      <article className="answer answer--refused" aria-label={`Refused answer to: ${question}`}>
        <p className="answer__q" data-source="question">{question}</p>
        <p className="answer__refusal">
          <span aria-hidden="true">⊘ </span>Refused: {reason}
        </p>
        {result.refusal_reason === "individual" ? (
          <div className="answer__alternatives">
            <p>Mosaic can't answer questions about individual people. You can ask about areas instead, for example:</p>
            <ul>
              {AREA_ALTERNATIVES.map((q) => (
                <li key={q}>
                  <button type="button" className="suggestion" disabled={!onAsk} onClick={() => onAsk?.(q)}>
                    {q}
                  </button>
                </li>
              ))}
            </ul>
          </div>
        ) : null}
        <p className="answer__text muted">{result.answer}</p>
      </article>
    );
  }
  return (
    <article className="answer" aria-label={`Answer to: ${question}`}>
      <p className="answer__q" data-source="question">{question}</p>
      <div className="answer__badges">
        <Badge tone={result.grounded ? "good" : "warn"}>{result.grounded ? <Term id="grounded">Grounded</Term> : "Not grounded"}</Badge>
        <Badge>{MODE_BADGE[result.mode] ?? result.mode}</Badge>
      </div>
      <p className="answer__text">{AnswerText({ text: result.answer, source: primary })}</p>
      {result.citations.some(isEconomicSource) ? <EconomicNotice compact /> : null}
      {result.figures.length > 0 ? (
        <ul className="answer__figures" aria-label="Figures">
          {result.figures.map((f, i) => (
            <li key={i}>
              <Figure value={f.value} source={releaseOf(f.source_id)} digits={Number.isInteger(f.value) ? 0 : 2} /> <span className="muted">{f.unit}</span>
            </li>
          ))}
        </ul>
      ) : null}
      {result.citations.length > 0 ? (
        <div className="answer__cites">
          <span className="muted">Source: published release</span>
          {uniqueCitations(result.citations).map((c) => (
            <CitationChip key={c} id={c} />
          ))}
        </div>
      ) : null}
    </article>
  );
}
