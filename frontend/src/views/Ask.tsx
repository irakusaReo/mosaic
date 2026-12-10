import { useState, type SyntheticEvent } from "react";

import { useAsk, useHealth } from "../api/hooks";
import { AnswerBubble, MODE_LABEL, type AskResult } from "../components/ask/AnswerBubble";
import { ErrorState } from "../components/data/States";
import type { RouteDef } from "../routes";

export const DISCLAIMER = "Answers come only from published synthetic releases.";

/** 07 golden path (both questions), then a few that show the other kinds of answer. */
export const SUGGESTIONS = [
  "How many people were present in Turkana in the week of 2025-08-04, and how precise is that?",
  "Where does Otieno from Lodwar sleep?",
  "What epsilon does each presence release use?",
  "How many trips went from Machakos to Nairobi in August 2025?",
  "What share of units beat the seasonal-naive baseline in the forecast backtests?",
  "Why are some release units merged?",
];

const MAX_CHARS = 500; // config.ai.ask.max_question_chars, also enforced by the API (422)
const HELP = `Up to ${String(MAX_CHARS)} characters. Questions about individual people, law enforcement, protests or raw data are refused.`;

type Turn = { question: string; result: AskResult };

export function Ask({ route }: { route: RouteDef }) {
  const ask = useAsk();
  const health = useHealth();
  const [draft, setDraft] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [pending, setPending] = useState<string | null>(null);

  const send = (question: string) => {
    const q = question.trim();
    if (!q || ask.isPending) return;
    setPending(q);
    ask.mutate(q, {
      onSuccess: (result) => {
        setTurns((t) => [...t, { question: q, result }]);
        setDraft("");
      },
      onSettled: () => { setPending(null); },
    });
  };
  const onSubmit = (e: SyntheticEvent<HTMLFormElement>) => {
    e.preventDefault();
    send(draft);
  };
  const latest = turns.at(-1);
  const earlier = turns.slice(0, -1).reverse();

  return (
    <section className="page" aria-labelledby="page-title">
      <h1 id="page-title">{route.title}</h1>
      <p className="lede">{route.summary}</p>
      <p className="disclaimer" role="note">
        {DISCLAIMER}
        {health.data ? <span className="muted"> Answering mode on this server: {MODE_LABEL[health.data.llm_mode] ?? health.data.llm_mode}.</span> : null}
      </p>

      <form className="ask-form" onSubmit={onSubmit}>
        <label htmlFor="ask-input" className="ask-form__label">
          Your question
        </label>
        <div className="ask-form__row">
          <textarea
            id="ask-input"
            rows={2}
            maxLength={MAX_CHARS}
            value={draft}
            onChange={(e) => { setDraft(e.target.value); }}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                send(draft);
              }
            }}
            aria-describedby="ask-help"
          />
          <button type="submit" className="button button--primary" disabled={ask.isPending || draft.trim() === ""}>
            {ask.isPending ? "Asking…" : "Ask"}
          </button>
        </div>
        <p id="ask-help" className="muted ask-form__help" data-source="config.ai.ask">
          {HELP}
        </p>
      </form>

      <h2 className="section-title">Suggested questions</h2>
      <ul className="suggestions" data-source="question">
        {SUGGESTIONS.map((s) => (
          <li key={s}>
            <button type="button" className="suggestion" disabled={ask.isPending} onClick={() => { setDraft(s); send(s); }}>
              {s}
            </button>
          </li>
        ))}
      </ul>

      <div className="conversation" aria-busy={ask.isPending}>
        {pending ? (
          <p className="answer answer--pending" role="status" data-source="question">
            Looking up “{pending}” in the published releases…
          </p>
        ) : null}
        {ask.isError ? <ErrorState error={ask.error} what="an answer" onRetry={() => { send(draft); }} /> : null}
        {/* New answers are announced politely; earlier ones stay below for reference. */}
        <div aria-live="polite" aria-atomic="true" className="conversation__latest">
          {latest ? <AnswerBubble question={latest.question} result={latest.result} /> : null}
        </div>
        {earlier.length > 0 ? (
          <div className="conversation__earlier" aria-label="Earlier answers" role="region">
            {earlier.map((t, i) => (
              <AnswerBubble key={turns.length - 2 - i} question={t.question} result={t.result} />
            ))}
          </div>
        ) : null}
      </div>
    </section>
  );
}
