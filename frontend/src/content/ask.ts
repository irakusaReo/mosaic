/** UX-10: suggestions grouped by who would ask them, in plain words. Each was checked against the live index. */
export const SUGGESTION_GROUPS: readonly { who: string; questions: readonly string[] }[] = [
  {
    who: "County planner",
    questions: [
      "How many phone lines were seen in Turkana in the week of 2025-08-04, and how precise is that?",
      "How many moves went from Machakos to Nairobi in August 2025?",
    ],
  },
  { who: "Analyst", questions: ["How often did the forecasts beat a simple seasonal guess in the back-tests?", "How did merchant payments in Turkana change during the drought?"] },
  { who: "Statistician", questions: ["Why are some areas merged in a release?"] },
  {
    who: "Privacy board",
    questions: ["How much privacy budget does each weekly presence release use?", "Where does Otieno from Lodwar sleep?"],
  },
];
export const SUGGESTIONS = SUGGESTION_GROUPS.flatMap((g) => g.questions);
/** Shown after a refusal about a person: questions about areas instead. */
export const AREA_ALTERNATIVES = [SUGGESTIONS[0] ?? "", SUGGESTIONS[1] ?? ""];
export const REFUSED_EXAMPLE = "Where does Otieno from Lodwar sleep?";
