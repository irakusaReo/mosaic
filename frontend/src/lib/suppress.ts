/** Columns that carry the released count itself; suppressed rows never show them as numbers. */
const VALUE_COLUMNS = new Set(["value", "noisy_value"]);

/** A release row is suppressed when its display value is "<threshold" (02 §4). */
export const isSuppressedRow = (row: Record<string, unknown>): boolean =>
  typeof row["display_value"] === "string" && row["display_value"].startsWith("<");

/** The cell to show in a preview: null (drawn as “<20”) for a suppressed row's value columns. */
export function previewValue(row: Record<string, unknown>, col: string): unknown {
  return VALUE_COLUMNS.has(col) && isSuppressedRow(row) ? null : row[col];
}
