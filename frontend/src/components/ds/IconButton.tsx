import type { LucideIcon } from "lucide-react";
import type { ComponentPropsWithRef } from "react";

import { Icon } from "./Icon";

/** A 44 px square button with one icon; `label` is its accessible name. */
export function IconButton({ icon, label, className, ...rest }: Omit<ComponentPropsWithRef<"button">, "type" | "children"> & { icon: LucideIcon; label: string }) {
  return (
    <button type="button" aria-label={label} className={className ? `ds-icon-button ${className}` : "ds-icon-button"} {...rest}>
      <Icon icon={icon} />
    </button>
  );
}
