"""Ask Mosaic engine (04 §4): policy, retrieval, provider, grounding validator and fallback."""

from __future__ import annotations

import os
from functools import cached_property
from pathlib import Path
from typing import Any

from mosaic.ai.ask import extractive, intent, policy
from mosaic.ai.ask.index import Index
from mosaic.ai.ask.providers import ModelMissingError, OllamaProvider, OllamaUnreachableError
from mosaic.ai.ask.types import AskResult, Doc
from mosaic.ai.ask.validator import validate
from mosaic.config import REPO_ROOT, get_config

AI_DIR = REPO_ROOT / "data" / "artifacts" / "ai"
__all__ = ["AI_DIR", "Asker", "ModelMissingError"]


class Asker:
    def __init__(
        self,
        provider: str | None = None,
        ollama_base_url: str | None = None,
        ai_dir: Path | None = None,
    ) -> None:
        cfg = get_config().ai.ask
        self.provider = provider or os.environ.get("MOSAIC_LLM_PROVIDER", cfg.provider_default)
        if self.provider not in ("ollama", "extractive"):
            raise ValueError(f"unknown LLM provider {self.provider!r}")
        self.base_url = ollama_base_url or os.environ.get(
            "MOSAIC_OLLAMA_BASE_URL", cfg.ollama_base_url
        )
        self.ai_dir = ai_dir or AI_DIR
        self.last_retrieved: list[Doc] = []

    @cached_property
    def index(self) -> Index:
        return Index(self.ai_dir)

    def _result(self, raw: dict[str, Any], grounded: bool, mode: str, **kw: Any) -> AskResult:
        return AskResult(
            answer=str(raw.get("answer", "")),
            citations=[str(c) for c in raw.get("citations", [])],
            figures=list(raw.get("figures", []) or []),
            grounded=grounded,
            mode=mode,
            confidence=str(raw.get("confidence", "medium")),
            **kw,
        )

    def ask(self, question: str) -> AskResult:
        cfg = get_config().ai.ask
        refusal = policy.check(question)
        if refusal is not None:
            self.last_retrieved = []
            return AskResult(
                answer=refusal.message,
                citations=[],
                figures=[],
                grounded=True,
                mode=self.provider,
                refused=True,
                refusal_reason=refusal.reason,
                confidence="high",
            )
        it = intent.parse(question)
        kind, docs = extractive.retrieve(question, it, self.index, cfg.top_k)
        context = docs[: max(cfg.context_docs, len(docs) - cfg.top_k)]
        fallback: str | None = None
        attempts = 0
        if self.provider == "ollama":
            llm = OllamaProvider(self.base_url, cfg.ollama_chat_model)
            try:
                llm.check()  # ModelMissingError propagates: never switch models silently
            except OllamaUnreachableError:
                fallback = "ollama unreachable"
            else:
                problems: list[str] = []
                for attempts in (1, 2):
                    try:
                        raw = llm.chat(question, context, problems)
                    except (OllamaUnreachableError, ValueError, KeyError) as exc:
                        problems = [f"invalid reply: {exc}"]
                        continue
                    check = validate(raw, context, cfg.number_tolerance_rel)
                    if check.ok:
                        self.last_retrieved = context
                        return self._result(raw, True, "ollama", llm_attempts=attempts)
                    problems = check.problems
                fallback = "grounding check failed twice: " + "; ".join(problems)[:300]
        raw = extractive.answer(question, it, kind, docs)
        check = validate(raw, docs, cfg.number_tolerance_rel)
        self.last_retrieved = docs
        return self._result(
            raw, check.ok, "extractive", fallback_reason=fallback, llm_attempts=attempts
        )
