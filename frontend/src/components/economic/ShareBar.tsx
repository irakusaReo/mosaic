export type Segment = { key: string; label: string; value: number; token: string };

/**
 * One 100% bar with a gap between segments. Decorative: the numbers sit beside it (or in the table), so it is
 * hidden from assistive technology.
 */
export function ShareBar({ segments }: { segments: readonly Segment[] }) {
  return (
    <span className="share-bar" aria-hidden="true">
      {segments.filter((s) => s.value > 0).map((s) => (
        <span key={s.key} className="share-bar__seg" title={s.label} style={{ flexGrow: s.value, background: `var(${s.token})` }} />
      ))}
    </span>
  );
}

export function ShareLegend({ items }: { items: readonly { key: string; label: string; token: string }[] }) {
  return (
    <ul className="chart-legend" aria-label="Legend" data-source="config">
      {items.map((i) => (
        <li key={i.key}>
          <span className="chart-legend__swatch chart-legend__swatch--band" style={{ background: `var(${i.token})` }} aria-hidden="true" />
          {i.label}
        </li>
      ))}
    </ul>
  );
}
