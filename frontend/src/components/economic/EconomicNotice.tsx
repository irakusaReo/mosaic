import { TriangleAlertIcon } from "lucide-react";

import { ECONOMIC_NOTICE } from "../../content/economic";
import { Icon } from "../ds";

/** The permanent notice on every economic view (ADR 0012): always visible, never dismissible. */
export function EconomicNotice({ compact = false }: { compact?: boolean }) {
  return (
    <p className={compact ? "econ-notice econ-notice--compact" : "econ-notice"} role="note" aria-label="M-PESA notice">
      <Icon icon={TriangleAlertIcon} />
      <span>{ECONOMIC_NOTICE}</span>
    </p>
  );
}
