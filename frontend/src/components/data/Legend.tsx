import { DIV_TOKENS, SEQ_TOKENS } from "../../lib/classes";
import { Figure, FigureTabStops } from "../Figure";

function Swatch({ token, className }: { token?: string | undefined; className?: string }) {
  return <span className={`swatch ${className ?? ""}`} style={token ? { background: `var(${token})` } : undefined} aria-hidden="true" />;
}

/** Sequential class legend; every bound is a <Figure> carrying the release ID. */
export function SeqLegend({
  breaks,
  source,
  unit = "",
  digits = 0,
  title,
  threshold,
  merged = false,
}: {
  breaks: readonly number[];
  source: string;
  unit?: string;
  digits?: number;
  title: string;
  /** Adds the grey "<threshold" (suppressed) key. */
  threshold?: number;
  /** Adds the hatched "merged unit" key. */
  merged?: boolean;
}) {
  const tokens = SEQ_TOKENS.slice(0, breaks.length + 1);
  return (
    <FigureTabStops value={false}>
    <div className="legend" role="group" aria-label={`Legend: ${title}`}>
      <p className="legend__title">{title}</p>
      <ul className="legend__items">
        {tokens.map((t, i) => {
          const lo = breaks[i - 1];
          const hi = breaks[i];
          return (
            <li key={t}>
              <Swatch token={t} />
              {lo === undefined && hi !== undefined ? (
                <span>
                  below <Figure value={hi} digits={digits} unit={unit} source={source} />
                </span>
              ) : hi === undefined && lo !== undefined ? (
                <span>
                  <Figure value={lo} digits={digits} unit={unit} source={source} /> and above
                </span>
              ) : lo !== undefined && hi !== undefined ? (
                <span>
                  <Figure value={lo} digits={digits} source={source} /> to <Figure value={hi} digits={digits} unit={unit} source={source} />
                </span>
              ) : (
                <span>all values</span>
              )}
            </li>
          );
        })}
        {threshold !== undefined ? (
          <li>
            <Swatch className="swatch--suppressed" />
            <span>
              Too few to show (<Figure value={null} threshold={threshold} source={source} />): hidden to protect privacy
            </span>
          </li>
        ) : null}
        {merged ? (
          <li>
            <Swatch className="swatch--merged privacy-merged" />
            <span>Small areas combined to protect privacy (hatched)</span>
          </li>
        ) : null}
      </ul>
    </div>
    </FigureTabStops>
  );
}

/** Diverging legend for change: blue = fewer, grey = little change, red = more. */
export function DivLegend({ breaks, source, unit = "%", title, merged = true }: { breaks: readonly [number, number, number]; source: string; unit?: string; title: string; merged?: boolean }) {
  const [b1, b2, b3] = breaks;
  const rows: { cls: number; text: React.ReactNode }[] = [
    { cls: -3, text: <>fall of <Figure value={b3} unit={unit} digits={1} source={source} /> or more</> },
    { cls: -2, text: <>fall of <Figure value={b2} unit={unit} digits={1} source={source} /> to <Figure value={b3} unit={unit} digits={1} source={source} /></> },
    { cls: -1, text: <>fall of <Figure value={b1} unit={unit} digits={1} source={source} /> to <Figure value={b2} unit={unit} digits={1} source={source} /></> },
    { cls: 0, text: <>little change (within <Figure value={b1} unit={unit} digits={1} source={source} />)</> },
    { cls: 1, text: <>rise of <Figure value={b1} unit={unit} digits={1} source={source} /> to <Figure value={b2} unit={unit} digits={1} source={source} /></> },
    { cls: 2, text: <>rise of <Figure value={b2} unit={unit} digits={1} source={source} /> to <Figure value={b3} unit={unit} digits={1} source={source} /></> },
    { cls: 3, text: <>rise of <Figure value={b3} unit={unit} digits={1} source={source} /> or more</> },
  ];
  return (
    <FigureTabStops value={false}>
    <div className="legend" role="group" aria-label={`Legend: ${title}`}>
      <p className="legend__title">{title}</p>
      <ul className="legend__items">
        {rows.map((r) => (
          <li key={r.cls}>
            <Swatch token={DIV_TOKENS[r.cls]} />
            <span>{r.text}</span>
          </li>
        ))}
        {merged ? (
          <li>
            <Swatch className="swatch--merged privacy-merged" />
            <span>Small areas combined to protect privacy (hatched)</span>
          </li>
        ) : null}
      </ul>
    </div>
    </FigureTabStops>
  );
}
