import type { LucideIcon } from "lucide-react";

/** One icon set for the whole app: Lucide (ISC), 1.75 stroke, sized by --icon-size. Always decorative. */
export function Icon({ icon: Glyph, className }: { icon: LucideIcon; className?: string }) {
  return <Glyph aria-hidden="true" focusable="false" strokeWidth={1.75} className={className ? `ds-icon ${className}` : "ds-icon"} />;
}
