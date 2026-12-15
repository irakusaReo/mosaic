/**
 * The busiest moves to and from one county, read from the published 47 × 47 matrix of the same
 * release (no new figures). Values under the display threshold stay hidden ("<20"), as in the
 * matrix; every cell shares the release's 95% half-width from its manifest.
 */
type Matrix = { codes: number[]; names: string[]; values: (number | null)[][] };
export type CountyFlow = { origin_code: number; origin_name: string; dest_code: number; dest_name: string; value: number; display_value: string; ci95_halfwidth: number };

export function countyFlows(m: Matrix, county: number, threshold: number, ci95: number, n: number): CountyFlow[] {
  const i = m.codes.indexOf(county);
  if (i < 0) return [];
  const out: CountyFlow[] = [];
  const add = (o: number, d: number) => {
    const v = m.values[o]?.[d];
    if (v === null || v === undefined || v < threshold) return;
    out.push({ origin_code: m.codes[o] ?? 0, origin_name: m.names[o] ?? "", dest_code: m.codes[d] ?? 0, dest_name: m.names[d] ?? "", value: v, display_value: String(v), ci95_halfwidth: ci95 });
  };
  for (let j = 0; j < m.codes.length; j++) {
    if (j === i) continue;
    add(i, j);
    add(j, i);
  }
  return out.sort((a, b) => b.value - a.value).slice(0, n);
}
