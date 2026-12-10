"""04 §4.1: the Ask corpus carries the twin back-test summary once P17 has written it."""

from __future__ import annotations

import json

from mosaic.config import REPO_ROOT

AI = REPO_ROOT / "data" / "artifacts" / "ai"
BACKTEST = REPO_ROOT / "data" / "artifacts" / "twin" / "backtest.json"


def test_corpus_has_the_twin_backtest_summary_with_its_scores() -> None:
    docs = [json.loads(x) for x in (AI / "ask_docs.jsonl").read_text().splitlines()]
    doc = next(d for d in docs if d["doc_id"] == "artifact:twin_backtest")
    bt = json.loads(BACKTEST.read_text())
    assert doc["kind"] == "twin_backtest"
    assert f"{bt['spearman_rho']:g}" in doc["text"]
    assert f"{round(bt['coverage'] * 100, 1):g}%" in doc["text"]
    assert "not met" in doc["text"] or bt["met"]
