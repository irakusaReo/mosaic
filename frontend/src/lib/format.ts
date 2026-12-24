/** Dates and labels (en-GB). Numbers are formatted only inside <Figure>. */
const DAY = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
const MONTH = new Intl.DateTimeFormat("en-GB", { month: "long", year: "numeric", timeZone: "UTC" });
const STAMP = new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeStyle: "short", timeZone: "UTC" });

const utc = (iso: string) => new Date(iso.length === 10 ? `${iso}T00:00:00Z` : iso);

export const formatDay = (iso: string) => DAY.format(utc(iso));
export const formatMonth = (isoMonth: string) => MONTH.format(utc(`${isoMonth.slice(0, 7)}-01`));
export const formatStamp = (iso: string) => `${STAMP.format(utc(iso))} UTC`;
/** "4 Aug 2025 to 10 Aug 2025" */
export const formatWeek = (start: string, end: string) => `${formatDay(start)} to ${formatDay(end)}`;

export const DATASET_LABEL: Record<string, string> = {
  presence_weekly: "Phone lines by area (weekly)",
  od_monthly: "Movement between counties (monthly)",
  network_weekly: "Network performance (weekly)",
  mpesa_index_weekly: "M-PESA activity index (weekly)",
  mpesa_category_weekly: "M-PESA activity by category (weekly)",
  mpesa_bands_monthly: "M-PESA transactions by size (monthly)",
};
export const datasetLabel = (d: string) => DATASET_LABEL[d] ?? d;

/** Plain names for alert types (UX-18); the technical type stays in data attributes and the API. */
export const ALERT_TYPE_LABEL: Record<string, string> = {
  displacement: "People leaving an area",
  surge: "Crowd surge",
  outage: "Network outage",
  econ_drop: "Sharp fall in activity",
  econ_rise: "Sharp rise in activity",
  cash_out_spike: "Cash-out spike",
  unclassified: "Unusual change",
};
export const alertTypeLabel = (t: string) => ALERT_TYPE_LABEL[t] ?? t;
