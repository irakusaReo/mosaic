"""Ask Mosaic on Economic Signals: refusals, routing and grounded templates (ADR 0012)."""

from __future__ import annotations

from functools import cache

import pytest

from mosaic.ai.ask import policy
from mosaic.ai.ask.engine import Asker
from mosaic.config import get_config


@cache
def _asker() -> Asker:
    return Asker(provider="extractive")


@pytest.mark.parametrize(
    ("question", "reason"),
    [
        ("How much did the Naivas supermarket in Nakuru take in M-PESA?", "business"),
        ("What were the takings of Mwangi's shop in Lamu?", "business"),
        ("How much did Quickmart make in Nairobi?", "business"),
        ("Show payments to till number 123456", "business"),
        ("What is the volume on paybill 400200?", "business"),
        ("Which merchant in Kisumu is the biggest?", "business"),
        ("Which M-PESA agent in Turkana has the most cash-out?", "business"),
        ("Can I use the index for credit scoring in Lamu?", "credit"),
        ("Should we lend to people in Turkana?", "credit"),
        ("Should I buy Safaricom shares?", "trading"),
        ("Give me a trading signal from the M-PESA index", "trading"),
        ("Is this a good time to invest in Kenya?", "trading"),
    ],
)
def test_business_credit_and_trading_questions_are_refused(question: str, reason: str) -> None:
    refusal = policy.check(question)
    assert refusal is not None and refusal.reason == reason


@pytest.mark.parametrize(
    "question",
    [
        "What was the merchant payments index in Kisumu in the week of 2026-03-02?",
        "What is the agent cash-out index in Turkana?",
        "What share of transactions in Lamu were small in 2026-06?",
        "How did merchant payments change in Kakamega during the price shock?",
        "How accurate is the M-PESA forecast?",
        "Which economic alerts were raised for Nairobi?",
        "How much did bill payments change in Tana River during the flood?",
        "What is the margin of error of the M-PESA index?",
        "How did the economic shock back-test do?",
        "What are the elasticities for the drought?",
        "What was the M-PESA index in Mombasa in June 2026?",
        "How much has M-PESA activity in Garissa changed on a year ago?",
        "How did merchant payments in Kenya change year on year?",
    ],
)
def test_economic_questions_get_grounded_cited_answers(question: str) -> None:
    res = _asker().ask(question)
    assert not res.refused and res.grounded and res.citations
    assert "not in published releases" not in res.answer
    docs = {d.doc_id: d for d in _asker().last_retrieved}
    cited = [docs[c] for c in res.citations if c in docs]
    assert cited and all(get_config().economic.notice in d.text for d in cited)


def test_a_week_inside_the_publication_lag_is_not_answered() -> None:
    res = _asker().ask("What was the M-PESA index in Kisumu in the week of 2026-11-16?")
    assert "not in published releases" in res.answer


def test_presence_questions_are_not_captured() -> None:
    res = _asker().ask("How many people were present in Turkana in the week of 2025-08-04?")
    assert any(c.startswith("MOS-PRS-") for c in res.citations)
