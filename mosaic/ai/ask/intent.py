"""Keyword and regex intent rules for retrieval and extractive answers (04 §4.3)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import pandas as pd

from mosaic.config import REPO_ROOT, get_config

MONTHS = {
    m: i
    for i, m in enumerate(
        [
            "january",
            "february",
            "march",
            "april",
            "may",
            "june",
            "july",
            "august",
            "september",
            "october",
            "november",
            "december",
        ],
        start=1,
    )
}

KEYS = {
    "economic": (
        r"\bm-?pesa\b|\beconom|\belasticit|\bmerchants?\b|\blipa na\b|\bcash[- ]?(?:in|out)\b|"
        r"\bbill payments?\b|\bperson[- ]to[- ]person\b|\btransactions?\b|\bvalue bands?\b"
    ),
    "forecast": r"\bforecast|\bpredict|\bbacktest|\bmase\b|\bbaseline\b|seasonal.naive|\bets\b",
    "alerts": r"\balerts?\b|\banomal|\bdisplacement\b|\bsurge\b|\boutage\b|injected events?",
    "calibration": r"\bcalibrat|\bloo\b|r²|r2\b|\bridge\b|\bvalidat",
    "epsilon": r"\bepsilon\b|ε|\bprivacy budget|\bbudget\b|\bannual cap|\bcap\b",
    "bound": (
        r"error bound|\bprecis|\bmargin|\bconfidence interval|\buncertain|±|"
        r"\bnoise scale|\blaplace"
    ),
    "merge": r"\bmerg",
    "threshold": r"<\s*20|display threshold|below 20|\bsuppress",
    "od": (
        r"\bflows?\b|\btrips?\b|\btravel|\bmoves?\b|\bmoved\b|\bmovement|\borigin|"
        r"\bdestination|\bfrom \w[\w' -]* to \w"
    ),
    "network": r"\bnetwork\b|\bavailability\b|\bthroughput\b|\bpeak load|\bsites?\b",
    "national": r"\bnational\b|\bkenya\b|\bnationwide\b|\ball counties\b|\bin total\b",
    "top": r"\bhighest\b|\bmost\b|\blargest\b|\bbiggest\b|\btop\b",
    "period": r"\bwhat period\b|\bwhich period\b|\bcover\b|\bcovers\b|\bstart and end\b",
    "people": r"\bpeople\b|\bpopulation\b|\bresidents\b|\bpersons\b",
}


def _counties() -> dict[str, int]:
    df = pd.read_csv(REPO_ROOT / get_config().geo.counties_csv)
    return {str(n): int(c) for c, n in zip(df["county_code"], df["county_name"], strict=True)}


COUNTIES = _counties()


@dataclass
class Intent:
    flags: set[str] = field(default_factory=set)
    counties: list[int] = field(default_factory=list)  # in order of appearance
    day: str | None = None  # ISO date
    month: str | None = None  # YYYY-MM

    def has(self, *names: str) -> bool:
        return any(n in self.flags for n in names)


def parse(question: str) -> Intent:
    q = question.lower()
    it = Intent(flags={k for k, pat in KEYS.items() if re.search(pat, q)})
    found = []
    for name, code in COUNTIES.items():
        m = re.search(rf"\b{re.escape(name.lower())}\b", q)
        if m:
            found.append((m.start(), code))
    it.counties = [c for _, c in sorted(found)]
    if m := re.search(r"\b(\d{4}-\d{2}-\d{2})\b", q):
        it.day = m[1]
        it.month = m[1][:7]
    elif m := re.search(r"\b(\d{4})-(0[1-9]|1[0-2])\b", q):
        it.month = f"{m[1]}-{m[2]}"
    elif m := re.search(r"\b(" + "|".join(MONTHS) + r")\s+(\d{4})\b", q):
        it.month = f"{m[2]}-{MONTHS[m[1]]:02d}"
    return it
