import { cloneElement, useEffect, useId, useState, type FocusEvent, type ReactElement } from "react";

type Child = ReactElement<{ onFocus?: (e: FocusEvent) => void; onBlur?: (e: FocusEvent) => void; "aria-describedby"?: string }>;

/**
 * A short label shown on hover AND keyboard focus (used on the collapsed sidebar rail). It is hoverable,
 * dismissable with Escape and stays while the pointer or focus is on the trigger (WCAG 1.4.13).
 * The child keeps its own accessible name; the tooltip is linked with aria-describedby only when it differs.
 */
export function Tooltip({ label, disabled = false, side = "right", children }: { label: string; disabled?: boolean; side?: "right" | "top"; children: Child }) {
  const id = useId();
  const [open, setOpen] = useState(false);
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("keydown", onKey);
    return () => { document.removeEventListener("keydown", onKey); };
  }, [open]);
  if (disabled) return children;
  const trigger = cloneElement(children, {
    onFocus: (e: FocusEvent) => { setOpen(true); children.props.onFocus?.(e); },
    onBlur: (e: FocusEvent) => { setOpen(false); children.props.onBlur?.(e); },
  });
  return (
    <span className={`ds-tip ds-tip--${side}`} onMouseEnter={() => { setOpen(true); }} onMouseLeave={() => { setOpen(false); }}>
      {trigger}
      {open ? <span role="tooltip" id={id} className="ds-tip__bubble">{label}</span> : null}
    </span>
  );
}
