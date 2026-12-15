/**
 * One glossary for every tooltip and "Learn more" in the app, so the wording stays consistent.
 * `label` is the plain words used in the primary UI; `term` is the technical name; `text` explains it.
 * Plain definitions only: no statistics, laws or dates (those come from VERIFIED_FACTS with their IDs).
 * Language rules (10 §B): never "anonymous", "100% private", "marketplace" or "sells data".
 */
export type GlossaryEntry = { label: string; term: string; text: string };

export const GLOSSARY = {
  phoneLines: {
    label: "estimated phone lines",
    term: "Phone lines (scaled estimate)",
    text: "Counts of phone lines (SIM cards) seen in an area at night, in this demo's synthetic world. Each synthetic line stands for a fixed number of real lines, so every published count is multiplied by that number, and so is its margin of error. This scaling is done after the privacy noise, so it costs nothing extra. A phone line is not a person: one person may have several, or none.",
  },
  peopleEstimate: {
    label: "people (model estimate)",
    term: "Calibrated population estimate",
    text: "An estimate of residents made by scaling phone-line counts with a model calibrated to census totals. It is a model output, not a headcount.",
  },
  privacyProtection: {
    label: "privacy protection",
    term: "Differential privacy",
    text: "A mathematical method that adds carefully measured random noise to published totals, so they describe places well and say very little about any one person. Risk is bounded, not zero.",
  },
  privacyBudget: {
    label: "privacy budget used",
    term: "ε (epsilon)",
    text: "How much privacy loss a release is allowed. Smaller means more protection and more noise. Each dataset has a yearly cap; once it is spent, publishing stops for the rest of that year.",
  },
  totalPerPhoneLine: {
    label: "total per phone line",
    term: "Basic composition",
    text: "Privacy loss adds up across releases. A year's total is the sum of the budget of every release that could include the same phone line, across all datasets.",
  },
  marginOfError: {
    label: "margin of error",
    term: "95% confidence interval (CI95)",
    text: "Noise is added on purpose to protect privacy. In 95 cases out of 100 the published number is within this distance of the number before noise.",
  },
  approxMargin: {
    label: "approx. margin of error",
    term: "Normal approximation",
    text: "The margin for a change between two averages, worked out from the noise level stated in each release and rounded. Treat it as a guide.",
  },
  area: {
    label: "area",
    term: "Release unit (sub-county, ADM2)",
    text: "Most areas are sub-counties. A few small ones are combined with a neighbour so that no published number describes only a handful of people.",
  },
  combinedArea: {
    label: "combined area",
    term: "Merged unit",
    text: "Small sub-counties are combined with a neighbour before anything is counted, so that no published number describes only a handful of people.",
  },
  hidden: {
    label: "hidden (fewer than 20)",
    term: "Suppressed value (<20)",
    text: "Values below 20 are hidden to protect privacy. A hidden value is not zero.",
  },
  release: {
    label: "published release",
    term: "Release and release ID",
    text: "A table published once and never changed. Its ID (MOS-…) lets anyone find it in the catalogue, check its downloads and see how much privacy budget it used.",
  },
  movement: {
    label: "movement between counties",
    term: "Origin–destination (OD) flows",
    text: "Monthly counts of moves between counties: a phone line seen in one county one week and in another the next. Small flows are hidden to protect privacy.",
  },
  unusualness: {
    label: "unusualness score",
    term: "Robust z-score",
    text: "How far this week is from typical weeks, measured in typical swings.",
  },
  backtest: {
    label: "test on past data",
    term: "Back-test",
    text: "The model is given only older releases, asked about a period it has not seen, and compared with what was later published.",
  },
  errorScore: {
    label: "error score",
    term: "MASE (mean absolute scaled error)",
    text: "Forecast error compared with a simple baseline that repeats the same week last season. Lower is better; below 1 beats the baseline.",
  },
  likelyRange: {
    label: "likely range",
    term: "80% forecast interval",
    text: "The forecast expects the published value to fall inside this band about 80% of the time.",
  },
  scenario: {
    label: "scenario",
    term: "Scenario, not prediction",
    text: "What could happen under the inputs you chose, from a simulation of groups of people run many times. The range shows the spread of those runs, not every uncertainty.",
  },
  auditLog: {
    label: "tamper-evident log",
    term: "Hash-chained, signed audit log (Ed25519)",
    text: "Each entry is linked to the one before and digitally signed, so any change, deletion or reordering is detected when the chain is verified.",
  },
  grounded: {
    label: "checked against releases",
    term: "Grounded",
    text: "Every number in the answer matched a row in a published release before it was shown.",
  },
  extractive: {
    label: "quoted from releases",
    term: "Extractive mode",
    text: "The answer is assembled from retrieved release rows and method notes, without a language model.",
  },
  noNoise: {
    label: "no noise needed",
    term: "Network KPIs (ε = 0)",
    text: "Site performance figures describe network sites, not people, so no noise is added and no privacy budget is used. They are recorded in the budget ledger with ε = 0.",
  },
} as const satisfies Record<string, GlossaryEntry>;

export type GlossaryId = keyof typeof GLOSSARY;

/** The tooltip text for a glossary entry: technical term, then the explanation. */
export const glossaryTip = (id: GlossaryId): string => `${GLOSSARY[id].term}: ${GLOSSARY[id].text}`;
