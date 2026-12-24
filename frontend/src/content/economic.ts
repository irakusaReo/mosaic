/**
 * Economic Signals copy (07 "Economic Signals page", ADR 0012). The notice is the exact sentence the API
 * sends with every economic response; it is kept here too so it shows before, and without, any data.
 */
export const ECONOMIC_NOTICE =
  "Demo only, synthetic data. A real launch of M-PESA economic indicators would require consultation with CBK and KNBS, embargo and lag rules, and is market-sensitive.";

/** Fixed order, so a category keeps its colour on every screen. */
export const CATEGORIES = [
  { key: "p2p", label: "Person to person", token: "--cat-1" },
  { key: "merchant", label: "Merchant payments (Lipa na M-PESA)", token: "--cat-2" },
  { key: "bill", label: "Bill payments", token: "--cat-3" },
  { key: "cash_in", label: "Agent cash-in", token: "--cat-4" },
  { key: "cash_out", label: "Agent cash-out", token: "--cat-5" },
] as const;
export const categoryLabel = (key: string) => (key === "total" ? "All transactions" : (CATEGORIES.find((c) => c.key === key)?.label ?? key));

/** Transaction sizes run from small to large, so they use the sequential ramp, not category colours. */
export const VALUE_BANDS = [
  { key: "kes_0_99", label: "KES 0 to 99", token: "--seq-1" },
  { key: "kes_100_499", label: "KES 100 to 499", token: "--seq-2" },
  { key: "kes_500_2499", label: "KES 500 to 2,499", token: "--seq-3" },
  { key: "kes_2500_9999", label: "KES 2,500 to 9,999", token: "--seq-4" },
  { key: "kes_10000_plus", label: "KES 10,000 or more", token: "--seq-5" },
] as const;

const EVENT_LABEL: Record<string, string> = { drought: "Drought", flood: "Flood", price_shock: "Price shock", surge: "Large event" };
export const eventLabel = (type: string) => EVENT_LABEL[type] ?? type;

export const SHOCKS = [
  { id: "drought", label: "Drought" },
  { id: "flood", label: "Flood" },
  { id: "price_supply", label: "Price or supply shock" },
  { id: "event", label: "Large event" },
] as const;
export type ShockId = (typeof SHOCKS)[number]["id"];

export const SITE_TYPES = [
  { id: "clinic", label: "Clinic" },
  { id: "school", label: "School" },
  { id: "depot", label: "Depot" },
  { id: "retail_outlet", label: "Retail outlet" },
  { id: "agent_outlet", label: "Agent outlet" },
  { id: "tower", label: "Tower" },
] as const;
export type SiteTypeId = (typeof SITE_TYPES)[number]["id"];

export const isEconomicAlert = (type: string) => type === "econ_drop" || type === "econ_rise" || type === "cash_out_spike";
/** M-PESA release IDs (index, categories, value bands) and the artefacts built from them. */
export const isEconomicSource = (id: string) => /^MOS-MP[A-Z]-/.test(id) || id.startsWith("artifact:econom");
