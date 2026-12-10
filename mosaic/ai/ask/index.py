"""Load the persisted corpus and BM25 index (04 §4.1) and look documents up by intent."""

from __future__ import annotations

import json
import pickle
from functools import cached_property
from pathlib import Path
from typing import Any

import numpy as np

from mosaic.ai.ask.numbers import tokenize
from mosaic.ai.ask.types import Doc


class Index:
    def __init__(self, ai_dir: Path) -> None:
        self.ai_dir = ai_dir
        docs: list[Doc] = []
        with (ai_dir / "ask_docs.jsonl").open(encoding="utf-8") as fh:
            for line in fh:
                r = json.loads(line)
                docs.append(
                    Doc(r["doc_id"], r["release_id"], r["text"], r["numbers"], r["kind"], r["meta"])
                )
        self.docs = docs
        self.by_id = {d.doc_id: d for d in docs}
        with (ai_dir / "ask_index.pkl").open("rb") as fh:
            self.bm25: Any = pickle.load(fh)

    def search(self, query: str, k: int, kinds: set[str] | None = None) -> list[Doc]:
        scores = np.asarray(self.bm25.get_scores(tokenize(query)), dtype=float)
        order = np.argsort(-scores, kind="stable")
        out: list[Doc] = []
        for i in order:
            if scores[i] <= 0:
                break
            d = self.docs[int(i)]
            if kinds is None or d.kind in kinds:
                out.append(d)
                if len(out) == k:
                    break
        return out

    @cached_property
    def cards(self) -> dict[str, list[Doc]]:
        out: dict[str, list[Doc]] = {}
        for d in self.docs:
            if d.kind == "release_card":
                out.setdefault(str(d.meta["dataset"]), []).append(d)
        for v in out.values():
            v.sort(key=lambda d: str(d.meta["period_start"]))
        return out

    def card_for(self, dataset: str, day: str | None) -> Doc | None:
        cards = self.cards.get(dataset, [])
        if not cards:
            return None
        if day is None:
            return cards[-1]
        for d in cards:
            if str(d.meta["period_start"]) <= day <= str(d.meta["period_end"]):
                return d
        return None

    def county_doc(self, card: Doc, code: int) -> Doc | None:
        return self.by_id.get(f"{card.doc_id}#c{code:02d}")

    def of_kind(self, kind: str) -> list[Doc]:
        return [d for d in self.docs if d.kind == kind]
