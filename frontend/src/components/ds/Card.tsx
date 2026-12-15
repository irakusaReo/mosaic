import type { ReactNode } from "react";

/** DIRA card: white surface, hairline border, 10 px radius. */
export function Card({ title, as: Tag = "div", className, children }: { title?: ReactNode; as?: "div" | "section" | "article" | "li"; className?: string; children?: ReactNode }) {
  return (
    <Tag className={className ? `ds-card ${className}` : "ds-card"}>
      {title ? <h2 className="ds-card__title">{title}</h2> : null}
      {children}
    </Tag>
  );
}
