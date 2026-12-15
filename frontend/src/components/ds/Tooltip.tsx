import { useEffect, useId, useRef, useState, type ReactElement } from "react";


/**
 * A short label shown on hover AND keyboard focus (used on the collapsed sidebar rail). It is hoverable,
 * dismissable with Escape and stays while the pointer or focus is on the trigger (WCAG 1.4.13).
 * The child keeps its own accessible name; the tip repeats it visually. The wrapper is always rendered, so
 * switching `disabled` never remounts the trigger (focus stays on it).
 */
export function Tooltip({ label, disabled = false, side = "right", children }: { label: string; disabled?: boolean; side?: "right" | "top"; children: ReactElement }) {
  const id = useId();
  const [pos, setPos] = useState<{ top: number; left: number } | null>(null);
  const wrap = useRef<HTMLSpanElement>(null);
  const open = pos !== null;
  // Fixed position from the trigger's box, so the bubble is not clipped by the scrolling sidebar.
  const setOpen = (next: boolean) => {
    if (disabled) return;
    const r = wrap.current?.getBoundingClientRect();
    if (!next || !r) { setPos(null); return; }
    setPos(side === "right" ? { top: r.top + r.height / 2, left: r.right } : { top: r.top, left: r.left + r.width / 2 });
  };
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setPos(null);
    };
    document.addEventListener("keydown", onKey);
    return () => { document.removeEventListener("keydown", onKey); };
  }, [open]);
  return (
    <span ref={wrap} className={`ds-tip ds-tip--${side}`} onMouseEnter={() => { setOpen(true); }} onMouseLeave={() => { setOpen(false); }}
      // React focus events bubble, so focusing the trigger inside opens the tip.
      onFocus={() => { setOpen(true); }}
      onBlur={() => { setOpen(false); }}
    >
      {children}
      {pos && !disabled ? <span role="tooltip" id={id} className="ds-tip__bubble" style={{ top: pos.top, left: pos.left }}>{label}</span> : null}
    </span>
  );
}
