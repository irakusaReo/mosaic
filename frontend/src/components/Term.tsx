import { useId, useState, type ReactNode } from "react";

import { GLOSSARY, glossaryTip, type GlossaryId } from "../content/glossary";

/**
 * A plain-language word with its technical term on demand (hover, keyboard focus or tap).
 * The explanation comes only from the glossary, so the wording is the same on every screen.
 * Do not put a <Term> inside a link or button: it is itself a button.
 */
export function Term({ id, children }: { id: GlossaryId; children?: ReactNode }) {
  const tipId = useId();
  const [open, setOpen] = useState(false);
  return (
    <span className="term" data-open={open || undefined}>
      <button
        type="button"
        className="term__trigger"
        aria-describedby={tipId}
        aria-expanded={open}
        onClick={() => { setOpen((o) => !o); }}
        onBlur={() => { setOpen(false); }}
        onKeyDown={(e) => {
          if (e.key === "Escape") setOpen(false);
        }}
      >
        {children ?? GLOSSARY[id].label}
      </button>
      <span role="tooltip" id={tipId} className="term__tip" data-source="glossary">
        {glossaryTip(id)}
      </span>
    </span>
  );
}
