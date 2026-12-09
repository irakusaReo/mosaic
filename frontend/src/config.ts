/**
 * Front-end tunables. Values mirror docs/07-UI-SPEC.md ("Data and state"); the API's own
 * numbers live in config/mosaic.yaml and reach the UI through the API, never hard-coded here.
 */
/**
 * API origin for the client. 09 sets VITE_API_BASE_URL to ".../api/v1"; the generated paths
 * already start with /api/v1, so a trailing /api/v1 (and slash) is removed here.
 */
export function apiOrigin(raw: string | undefined): string {
  return (raw ?? "http://localhost:8000/api/v1").replace(/\/+$/, "").replace(/\/api\/v1$/, "");
}
export const API_BASE_URL: string = apiOrigin(import.meta.env.VITE_API_BASE_URL);

/** 07: show "Waking the demo server…" when /health takes more than 3 s. */
export const WAKING_THRESHOLD_MS = 3000;

/**
 * 07 map style: OpenFreeMap "positron" (listed on openfreemap.org/quick_start), blank fallback.
 * ASSUMPTION: in dark mode we use OpenFreeMap's "dark" style (same page) so the map matches
 * the theme; 07 only names positron for the muted light look.
 */
export const MAP_STYLE_URL = {
  light: "https://tiles.openfreemap.org/styles/positron",
  dark: "https://tiles.openfreemap.org/styles/dark",
} as const;

/** Source label used when a number is not tied to a release (07: source={releaseId|'synthetic'}). */
export const SYNTHETIC_SOURCE = "synthetic";
