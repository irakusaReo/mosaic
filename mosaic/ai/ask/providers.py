"""LLM provider for Ask Mosaic (04 §4.3): Ollama /api/chat with a JSON-schema `format`.

Request shape (docs.ollama.com/api/chat, checked 2026-12-10): {model, messages, stream: false,
format: <JSON schema>, options: {temperature, seed}}; the reply's message.content is a JSON
string that follows the schema. The configured model must be listed by /api/tags; it is never
swapped for another one.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any

import httpx

from mosaic.ai.ask.types import Doc
from mosaic.config import get_config

ANSWER_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "answer": {"type": "string"},
        "citations": {"type": "array", "items": {"type": "string"}},
        "figures": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "value": {"type": "number"},
                    "unit": {"type": "string"},
                    "source_id": {"type": "string"},
                },
                "required": ["value", "unit", "source_id"],
            },
        },
        "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
    },
    "required": ["answer", "citations", "figures", "confidence"],
}

SYSTEM = (
    "You answer questions about Mosaic, a demo of differentially private releases built on "
    "synthetic data. Use only the provided context documents. Every number in your answer must "
    "appear in the context; copy numbers exactly as written. Cite the ID of every document you "
    "use in `citations` (the ID shown in square brackets, written without the brackets). If the "
    'context does not contain the answer, say "not in published releases". Never speculate about '
    "individuals. Answer in one to three plain sentences, in UK English."
)


class OllamaUnreachableError(RuntimeError):
    pass


class ModelMissingError(RuntimeError):
    pass


class OllamaProvider:
    def __init__(self, base_url: str, model: str) -> None:
        cfg = get_config().ai.ask
        self.base_url = base_url.rstrip("/")
        self.model = model
        # The reachability budget covers connect and read, so give each phase three quarters of it.
        self.probe_timeout = httpx.Timeout(cfg.reachability_timeout_s * 0.75)
        self.chat_timeout = httpx.Timeout(
            cfg.chat_timeout_s, connect=cfg.reachability_timeout_s * 0.75
        )

    def _tags(self) -> list[str]:
        try:
            r = httpx.get(f"{self.base_url}/api/tags", timeout=self.probe_timeout)
            r.raise_for_status()
        except httpx.HTTPError as exc:
            raise OllamaUnreachableError(
                f"Ollama is not reachable at {self.base_url}: {exc}"
            ) from exc
        return [str(m.get("name")) for m in r.json().get("models", [])]

    def check(self) -> None:
        names = self._tags()
        if self.model not in names:
            raise ModelMissingError(
                f"Ollama is running but the configured model {self.model!r} is not installed. "
                f"Run `ollama pull {self.model}` (config.ai.ask.ollama_chat_model); no other model "
                f"is used."
            )

    @staticmethod
    def context(docs: Sequence[Doc]) -> str:
        return "\n\n".join(f"[{d.doc_id}] {d.text}" for d in docs)

    def chat(
        self, question: str, docs: Sequence[Doc], problems: Sequence[str] = ()
    ) -> dict[str, Any]:
        cfg = get_config().ai.ask
        user = f"Context documents:\n{self.context(docs)}\n\nQuestion: {question}"
        if problems:
            user += (
                "\n\nYour previous answer failed the grounding check: "
                + "; ".join(problems)
                + ". Answer again using only numbers and IDs from the context."
            )
        body = {
            "model": self.model,
            "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}],
            "stream": False,
            "format": ANSWER_SCHEMA,
            "options": {"temperature": cfg.temperature, "seed": cfg.llm_seed},
        }
        try:
            r = httpx.post(f"{self.base_url}/api/chat", json=body, timeout=self.chat_timeout)
            r.raise_for_status()
        except httpx.HTTPError as exc:
            raise OllamaUnreachableError(f"Ollama chat failed: {exc}") from exc
        content = r.json()["message"]["content"]
        parsed = json.loads(content)
        if not isinstance(parsed, dict):
            raise ValueError("Ollama reply is not a JSON object")
        # Formatting only: drop the brackets the context uses to mark IDs. Grounding is unchanged.
        cites = parsed.get("citations", [])
        parsed["citations"] = [str(c).strip().strip("[]").strip() for c in cites]
        for f in parsed.get("figures", []) or []:
            if isinstance(f, dict) and "source_id" in f:
                f["source_id"] = str(f["source_id"]).strip().strip("[]").strip()
        return parsed
