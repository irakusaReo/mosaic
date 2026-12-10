"""Number, date and token parsing shared by the corpus, the validator and retrieval (04 §4)."""

from __future__ import annotations

import re

DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
MONTH = re.compile(r"\b\d{4}-(?:0[1-9]|1[0-2])\b")
IDS = re.compile(r"\b(?:MOS-[A-Z]{3}-\d{8}-[0-9a-f]{6}|ALR-\d{8}-[0-9a-f]{8}|U-\d{3})\b", re.I)
DOC_REF = re.compile(r"\b(?:doc|artifact):[\w.#-]+", re.I)
CODE = re.compile(r"#c\d+")
NUMBER = re.compile(
    r"(?<![\w.])\d{1,3}(?:,\d{3})+(?:\.\d+)?(?![\w])|(?<![\w.,])\d+(?:\.\d+)?(?![\w])"
)
TOKEN = re.compile(r"\d{4}-\d{2}-\d{2}|mos-[a-z]{3}-\d{8}-[0-9a-f]{6}|[a-zε']+|\d+(?:\.\d+)?")


def strip_refs(text: str) -> str:
    """Remove dates, months, IDs and doc references so only quantities remain."""
    for pat in (DOC_REF, IDS, CODE, DATE, MONTH):
        text = pat.sub(" ", text)
    return text


def parse_numbers(text: str) -> list[float]:
    return [float(m.replace(",", "")) for m in NUMBER.findall(strip_refs(text))]


def parse_dates(text: str) -> list[str]:
    return DATE.findall(text)


def tokenize(text: str) -> list[str]:
    return TOKEN.findall(text.lower())


def fmt_int(x: float) -> str:
    return f"{round(x):,}"


def fmt(x: float, digits: int = 2) -> str:
    return f"{x:,.{digits}f}"
