import type { Token } from "../lib/summaries";
import { Figure } from "./Figure";

/** Renders a summary sentence from tokens: text as text, every number through <Figure> with its source. */
export function Sentence({ tokens, className }: { tokens: readonly Token[]; className?: string }) {
  return (
    <p className={className}>
      {tokens.map((t, i) =>
        typeof t === "string" ? (
          t
        ) : "text" in t ? (
          <span key={i} data-source={t.source}>
            {t.text}
          </span>
        ) : (
          <Figure key={i} value={t.value} source={t.source} {...(t.digits !== undefined ? { digits: t.digits } : {})} {...(t.unit ? { unit: t.unit } : {})} {...(t.note ? { note: t.note } : {})} />
        ),
      )}
    </p>
  );
}
