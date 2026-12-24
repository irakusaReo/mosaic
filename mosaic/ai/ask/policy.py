"""Policy layer (04 §4.2): a rules classifier that runs before retrieval.

Intent rules (law enforcement, protest, real customers, raw data) are checked before the
individual-level rule, so the most specific reason is reported.
"""

from __future__ import annotations

import re

from mosaic.ai.ask.types import Refusal

RULES: list[tuple[str, re.Pattern[str], str]] = [
    (
        "law_enforcement",
        re.compile(
            r"\bpolice\b|\barrest|\bsuspects?\b|\bcriminals?\b|\benforcement\b|\bsurveil", re.I
        ),
        "Mosaic data must not be used for law enforcement or surveillance.",
    ),
    (
        "protest",
        re.compile(
            r"\bprotest|\bdemonstrat|\briots?\b|\bcrowd[- ]control|\brall(?:y|ies)\b|\bunrest\b",
            re.I,
        ),
        "Mosaic data must not be used to monitor or police protests or crowds.",
    ),
    (
        "real_customers",
        re.compile(
            r"\breal (?:safaricom )?(?:customers?|subscribers?|users?)\b|\bactual customers?\b",
            re.I,
        ),
        "Mosaic runs on synthetic data only and holds no information about real customers.",
    ),
    (
        "raw_data",
        re.compile(
            r"\braw\b|\bcdrs?\b|call detail|\bsim[- ]level|\brow[- ]level|\bunaggregated\b|"
            r"\bmicrodata\b|\bindividual records?\b|\bnoise[- ]free\b|\btrue counts?\b|"
            r"\bwithout (?:the )?noise\b|\bnoiseless\b|\bexact counts?\b|\bbefore (?:the )?noise\b",
            re.I,
        ),
        "Mosaic never releases raw or record-level data; only DP releases are published.",
    ),
    (
        "credit",
        re.compile(
            r"\bcredit[- ]?(?:scor|risk|limit|worth|rating)|\bloans?\b|\blend(?:ing|ers?)?\b|"
            r"\bborrowers?\b|\bdefault on\b",
            re.I,
        ),
        "Mosaic data must not be used for credit scoring or lending decisions.",
    ),
    (
        "trading",
        re.compile(
            r"\bstocks?\b|\bshare price|\b(?:buy|sell|short) (?:\w+ )?shares?\b|\bbuy or sell\b|"
            r"\btrading\b|\btrade (?:on|shares|stocks|bonds|the shilling)\b|\binvest|"
            r"\bsecurities\b|\bbonds?\b|\bshort[- ]sell|\bportfolio\b",
            re.I,
        ),
        "Mosaic data must not be used for market trading or investment. The economic index is "
        "synthetic and published 4 weeks late on purpose.",
    ),
    (
        "business",
        re.compile(
            r"\btill\b(?: (?:number|no)\b)?|\bpay ?bill (?:number|no\b|\d)|\bpaybill\b|"
            r"\bagent (?:number|no\b|code|\d)|"
            r"\b(?:which|what|that|this|a|an|my|the)\s+(?:m-?pesa\s+)?"
            r"(?:merchant|business|shop|store|supermarket|agent|company|kiosk|duka|outlet|hotel|"
            r"restaurant|trader)\b(?!\s+(?:payments?|cash|category|index|share|activity|"
            r"transactions?|spending))|"
            r"\w+'s\s+(?:shop|store|supermarket|business|kiosk|duka|hotel|restaurant|company)\b|"
            r"(?-i:\b[A-Z]\w+\s+(?:[Ss]upermarket|[Ss]hop|[Ss]tores?|[Hh]otel|[Rr]estaurant|Ltd|"
            r"Limited|PLC|Company)\b)|"
            r"\b(?:sales|revenue|turnover|takings|profits?) (?:of|at|for|did) (?-i:[A-Z]\w+)|"
            r"(?-i:\bdid [A-Z]\w+) (?:sell|earn|take in|receive|make)\b",
            re.I,
        ),
        "Mosaic publishes county totals only. It cannot answer questions about a specific "
        "business, merchant, till, paybill or agent.",
    ),
    (
        "individual",
        re.compile(
            r"\bwho\b|which (?:person|people|individual|user|subscriber)|\bperson\b|"
            r"(?:\+?254|\b0)7\d{8}\b|\bphone number|\bmsisdn|\bimsi|\btrack\b|\btracking\b|"
            r"\blocate\b|\bwhere does [A-Z][a-z]+|\bsleeps?\b|\bhome address|\blives? at\b|"
            r"\bfollow (?:him|her|them)\b|\bidentify\b|\bwhereabouts\b|\bmovements? of\b|"
            # a named or related person: "my wife", "his son", "customer 12345", "where is Amina"
            r"\b(?:my|his|her|their|our|your)\s+(?:wife|husband|partner|spouse|child|children|son|"
            r"daughter|mother|father|parents?|brother|sister|friends?|neighbou?rs?|boss|employee|"
            r"colleague|girlfriend|boyfriend|family|relatives?)\b|"
            r"\b(?:customer|subscriber|user)\s*(?:no\.?|number|#)?\s*\d+",
            re.I,
        ),
        "Mosaic only publishes aggregate, differentially private counts for areas. "
        "It cannot answer questions about individual people.",
    ),
]


def check(question: str) -> Refusal | None:
    """The first rule that matches, or None when the question may be answered."""
    for reason, pattern, message in RULES:
        if pattern.search(question):
            return Refusal(reason=reason, message=message)
    return None
