import type { LucideIcon } from "lucide-react";
import type { ButtonHTMLAttributes } from "react";

import { Icon } from "./Icon";

type Props = ButtonHTMLAttributes<HTMLButtonElement> & {
  /** primary: the one main action on a screen (DIRA pill, filled). secondary: outlined pill. quiet: text-only. */
  variant?: "primary" | "secondary" | "quiet";
  icon?: LucideIcon;
};

export function Button({ variant = "secondary", icon, className, type = "button", children, ...rest }: Props) {
  const cls = `ds-button ds-button--${variant}${className ? ` ${className}` : ""}`;
  return (
    <button type={type} className={cls} {...rest}>
      {icon ? <Icon icon={icon} /> : null}
      {children}
    </button>
  );
}
