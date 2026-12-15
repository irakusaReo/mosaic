import { useEffect, useId, useState, type ReactNode } from "react";

import { GLOSSARY, glossaryTip, type GlossaryId } from "../content/glossary";

/**
 * A plain-language word with its technical term on demand (hover, keyboard focus or tap).
 * The explanation comes only from the glossary, so the wording is the same on every screen.
 * One piece of state drives visibility, so Escape always hides the tip (WCAG 1.4.13), whether it
 * was opened by hover, focus or tap. Do not put a <Term> inside a link or button: it is itself a button.
 */
export function Term({ id, children }: { id: GlossaryId; children?: ReactNode }) {
  const tipId = useId();
  const [open, setOpen] = useState(false);
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("keydown", onKey);
    return () => { document.removeEventListener("keydown", onKey); };
  }, [open]);
  return (
    <span
      className="term"
      data-open={open || undefined}
      onMouseEnter={() => { setOpen(true); }}
      onMouseLeave={() => { setOpen(false); }}
    >
      <button
        type="button"
        className="term__trigger"
        aria-describedby={tipId}
        onClick={() => { setOpen((o) => !o); }}
        onFocus={() => { setOpen(true); }}
        onBlur={() => { setOpen(false); }}
      >
        {children ?? GLOSSARY[id].label}
      </button>
      <span role="tooltip" id={tipId} className="term__tip" data-source="glossary">
        {glossaryTip(id)}
      </span>
    </span>
  );
}
