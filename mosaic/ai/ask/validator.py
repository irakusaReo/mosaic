"""Grounding validator (04 §4.3), always on, for every provider."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from mosaic.ai.ask.numbers import IDS, parse_dates, parse_numbers
from mosaic.ai.ask.types import Doc
from mosaic.config import get_config


@dataclass
class Validation:
    ok: bool
    problems: list[str] = field(default_factory=list)


def _close(x: float, pool: Sequence[float], tol: float) -> bool:
    ax = abs(x)
    return any(abs(ax - abs(m)) <= tol * max(abs(m), 1e-9) or ax == abs(m) for m in pool)


def _epsilons() -> set[float]:
    return {d.epsilon for d in get_config().dp.datasets.values()} | {0.0}


def validate(answer: dict[str, Any], retrieved: Sequence[Doc], tol: float) -> Validation:
    problems: list[str] = []
    ids = {d.doc_id for d in retrieved} | {d.release_id for d in retrieved if d.release_id}
    citations = [str(c) for c in answer.get("citations", [])]
    for c in citations:
        if c not in ids:
            problems.append(f"citation {c} is not among the retrieved documents")
    cited = [
        d
        for d in retrieved
        if d.doc_id in citations or (d.release_id and d.release_id in citations)
    ]
    pool = [n for d in cited for n in d.numbers]
    context = [n for d in retrieved for n in d.numbers]
    context_text = " ".join(d.text for d in retrieved)
    text = str(answer.get("answer", ""))

    def allowed_extra(x: float) -> bool:
        is_year = x.is_integer() and 1900 <= x <= 2100
        is_week = x.is_integer() and 1 <= x <= 53
        return (is_year or is_week or x in _epsilons()) and x in context

    for x in parse_numbers(text):
        if not _close(x, pool, tol) and not allowed_extra(x):
            problems.append(f"number {x:g} is not in the cited documents")
    for f in answer.get("figures", []) or []:
        try:
            v = float(f["value"])
        except (KeyError, TypeError, ValueError):
            problems.append("figure without a numeric value")
            continue
        src = str(f.get("source_id", ""))
        src_docs = [d for d in retrieved if src in (d.doc_id, d.release_id)]
        if src not in citations or not src_docs:
            problems.append(f"figure source {src} is not a cited, retrieved document")
        elif not _close(v, [n for d in src_docs for n in d.numbers], tol):
            problems.append(f"figure {v:g} is not in its source {src}")
    for ident in IDS.findall(text):
        if ident not in context_text and ident not in ids:
            problems.append(f"ID {ident} in the answer is not in the retrieved documents")
    for day in parse_dates(text):
        if day not in context_text:
            problems.append(f"date {day} is not in the retrieved documents")
    if parse_numbers(text) and not citations:
        problems.append("numbers given without citations")
    return Validation(ok=not problems, problems=problems)
