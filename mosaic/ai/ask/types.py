"""Shared types for Ask Mosaic (04 §4)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Doc:
    """One retrievable document. `numbers` holds every numeric value in `text` (parsed)."""

    doc_id: str
    release_id: str | None
    text: str
    numbers: list[float]
    kind: str = "other"
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Refusal:
    reason: str
    message: str


@dataclass
class AskResult:
    answer: str
    citations: list[str]
    figures: list[dict[str, Any]]
    grounded: bool
    mode: str
    refused: bool = False
    refusal_reason: str | None = None
    confidence: str = "high"
    fallback_reason: str | None = None
    llm_attempts: int = 0
