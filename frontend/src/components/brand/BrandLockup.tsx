import { LOCKUP_WIDTH, MARK_TILES, WORDMARK_PATH } from "./geometry";

/**
 * Horizontal Mosaic lockup (mark + wordmark), drawn inline so it follows the theme:
 * tiles use the text colour, the merged block uses --logo-accent (docs/brand/DIRA-PRO-MAPPING.md).
 * Decorative: the enclosing link carries the accessible name. See docs/brand/BRAND.md.
 */
export function BrandLockup({ height = 24 }: { height?: number }) {
  return (
    <svg
      viewBox={`0 0 ${LOCKUP_WIDTH} 24`}
      height={height}
      width={(height * LOCKUP_WIDTH) / 24}
      aria-hidden="true"
      focusable="false"
      className="brand__lockup"
    >
      {MARK_TILES.map((t, i) => (
        <rect
          key={i}
          x={t.x}
          y={t.y}
          width={t.w}
          height={t.h}
          rx={t.r}
          fill={t.role === "acc" ? "var(--logo-accent)" : "currentColor"}
        />
      ))}
      <path d={WORDMARK_PATH} fill="currentColor" />
    </svg>
  );
}

/** The mark alone (collapsed sidebar rail). Decorative, like the lockup. */
export function BrandMark({ height = 24 }: { height?: number }) {
  return (
    <svg viewBox="0 0 24 24" height={height} width={height} aria-hidden="true" focusable="false" className="brand__mark">
      {MARK_TILES.map((t, i) => (
        <rect key={i} x={t.x} y={t.y} width={t.w} height={t.h} rx={t.r} fill={t.role === "acc" ? "var(--logo-accent)" : "currentColor"} />
      ))}
    </svg>
  );
}
