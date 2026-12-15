import type { ReactNode } from "react";

/** Small label. Tone colours are status/privacy tokens; the text always says what the tone means. */
export function Badge({ tone = "neutral", children }: { tone?: "neutral" | "good" | "warn" | "restricted" | "dp" | "alert"; children: ReactNode }) {
  return <span className={`ds-badge ds-badge--${tone}`}>{children}</span>;
}
