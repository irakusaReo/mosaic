import { useState, type SyntheticEvent } from "react";

import { useAsk, useHealth } from "../api/hooks";
import { AnswerBubble, MODE_LABEL, type AskResult } from "../components/ask/AnswerBubble";
import { ErrorState } from "../components/data/States";
import type { RouteDef } from "../routes";
import { PageHeader } from "../components/PageHeader";
import { REFUSED_EXAMPLE, SUGGESTION_GROUPS } from "../content/ask";
import { Button } from "../components/ds";

export const DISCLAIMER = "Answers come only from published synthetic releases.";

const MAX_CHARS = 500; // config.ai.ask.max_question_chars, also enforced by the API (422)
const HELP = `Up to ${String(MAX_CHARS)} characters. Questions about individual people, specific businesses, law enforcement, protests, credit scoring, trading or raw data are refused.`;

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
      <PageHeader route={route} />
      <p className="disclaimer" role="note">
        {DISCLAIMER}
        {health.data ? <span className="muted"> Answers on this server are {MODE_LABEL[health.data.llm_mode] ?? health.data.llm_mode}.</span> : null}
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
          <Button type="submit" variant="primary" disabled={ask.isPending || draft.trim() === ""}>
            {ask.isPending ? "Asking…" : "Ask"}
          </Button>
        </div>
        <p id="ask-help" className="muted ask-form__help" data-source="config.ai.ask">
          {HELP}
        </p>
      </form>

      <h2 className="section-title">Suggested questions</h2>
      <div className="suggestion-groups" data-source="question">
        {SUGGESTION_GROUPS.map((g) => (
          <section key={g.who} className="suggestion-group" aria-label={`Questions a ${g.who.toLowerCase()} might ask`}>
            <h3 className="suggestion-group__who">{g.who}</h3>
            <ul className="suggestions">
              {g.questions.map((q) => (
                <li key={q}>
                  <button type="button" className="suggestion" disabled={ask.isPending} onClick={() => { setDraft(q); send(q); }}>
                    {q}
                    {q === REFUSED_EXAMPLE ? <span className="muted"> (shows a refusal)</span> : null}
                  </button>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>

      <div className="conversation" aria-busy={ask.isPending}>
        {pending ? (
          <p className="answer answer--pending" role="status" data-source="question">
            Looking up “{pending}” in the published releases…
          </p>
        ) : null}
        {ask.isError ? <ErrorState error={ask.error} what="an answer" onRetry={() => { send(draft); }} /> : null}
        {/* New answers are announced politely; earlier ones stay below for reference. */}
        <div aria-live="polite" aria-atomic="true" className="conversation__latest">
          {latest ? <AnswerBubble question={latest.question} result={latest.result} onAsk={ask.isPending ? undefined : send} /> : null}
        </div>
        {earlier.length > 0 ? (
          <div className="conversation__earlier" aria-label="Earlier answers" role="region">
            {earlier.map((t, i) => (
              <AnswerBubble key={turns.length - 2 - i} question={t.question} result={t.result} onAsk={ask.isPending ? undefined : send} />
            ))}
          </div>
        ) : null}
      </div>
    </section>
  );
}
