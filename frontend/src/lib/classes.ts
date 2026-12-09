/**
 * Class breaks for choropleths and heatmaps. Breaks come from the data (quantiles), rounded to
 * two significant figures, so no tunable numbers are hard-coded in the UI.
 */
export function niceRound(x: number): number {
  if (x === 0 || !Number.isFinite(x)) return x;
  const p = 10 ** (Math.floor(Math.log10(Math.abs(x))) - 1);
  return Math.round(x / p) * p;
}

function quantile(sorted: readonly number[], q: number): number {
  if (sorted.length === 0) return NaN;
  const pos = (sorted.length - 1) * q;
  const lo = Math.floor(pos);
  const hi = Math.ceil(pos);
  const a = sorted[lo] ?? NaN;
  const b = sorted[hi] ?? NaN;
  return a + (b - a) * (pos - lo);
}

/** n-1 increasing, de-duplicated breaks splitting `values` into n quantile classes. */
export function quantileBreaks(values: readonly number[], n: number): number[] {
  const sorted = values.filter(Number.isFinite).slice().sort((a, b) => a - b);
  const out: number[] = [];
  for (let i = 1; i < n; i++) {
    const b = niceRound(quantile(sorted, i / n));
    if (Number.isFinite(b) && (out.length === 0 || b > (out[out.length - 1] ?? -Infinity))) out.push(b);
  }
  return out;
}

/** Index of the class `v` falls in, given increasing breaks (0..breaks.length). */
export function classify(v: number, breaks: readonly number[]): number {
  let i = 0;
  while (i < breaks.length && v >= (breaks[i] ?? Infinity)) i++;
  return i;
}

/**
 * Symmetric diverging breaks [b1, b2, b3] from the spread of |values|: the middle class
 * (|v| < b1) reads as "little change"; outer classes by quartiles of |v|.
 */
export function divergingBreaks(values: readonly number[]): [number, number, number] {
  const abs = values.filter(Number.isFinite).map(Math.abs).sort((a, b) => a - b);
  const b = [0.25, 0.5, 0.75].map((q) => niceRound(quantile(abs, q)));
  const [b1 = 0, b2 = 0, b3 = 0] = b;
  return [b1, Math.max(b2, b1), Math.max(b3, b2, b1)];
}

/** Diverging class from -3 (large fall) to +3 (large rise); 0 is the neutral middle. */
export function divergingClass(v: number, [b1, b2, b3]: readonly [number, number, number]): number {
  const a = Math.abs(v);
  const mag = a < b1 ? 0 : a < b2 ? 1 : a < b3 ? 2 : 3;
  return v < 0 ? -mag : mag;
}

export const SEQ_TOKENS = ["--seq-1", "--seq-2", "--seq-3", "--seq-4", "--seq-5"] as const;
export const DIV_TOKENS: Record<number, string> = {
  [-3]: "--div-neg-3",
  [-2]: "--div-neg-2",
  [-1]: "--div-neg-1",
  0: "--div-mid",
  1: "--div-pos-1",
  2: "--div-pos-2",
  3: "--div-pos-3",
};
