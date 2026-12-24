"""Retrieval by intent plus BM25, and template answers built only from document fields (04 §4.3)."""

from __future__ import annotations

import re
from typing import Any

from mosaic.ai.ask import economy
from mosaic.ai.ask.index import Index
from mosaic.ai.ask.intent import COUNTIES, Intent
from mosaic.ai.ask.numbers import tokenize
from mosaic.ai.ask.types import Doc

NAMES = {c: n for n, c in COUNTIES.items()}
NOT_PUBLISHED = "That is not in published releases."
SUM_LABEL = "post-processed sum of DP unit values"
DATASET_WORD = {
    "presence_weekly": "presence",
    "od_monthly": "origin-destination",
    "network_weekly": "network",
}


def _period(d: Doc) -> str:
    word = "month" if d.meta.get("dataset") == "od_monthly" else "week"
    return f"{word} {d.meta['period_start']} to {d.meta['period_end']}"


def _f(d: Doc) -> dict[str, Any]:
    fields: dict[str, Any] = d.meta.get("fields", {})
    return fields


def _ans(
    text: str, cites: list[str], figures: list[dict[str, Any]] | None = None, conf: str = "high"
) -> dict[str, Any]:
    return {
        "answer": text,
        "citations": list(dict.fromkeys(cites)),
        "figures": figures or [],
        "confidence": conf,
    }


def _num(s: str) -> float:
    return float(s.replace(",", ""))


def route(it: Intent) -> str:
    if it.has("economic"):
        return "economic"
    if it.has("forecast"):
        return "forecast"
    if it.has("alerts"):
        return "alerts"
    if it.has("od") and it.counties:
        return "od"
    if it.has("network") and it.counties:
        return "network"
    if it.has("calibration") and not (it.counties and it.day):
        return "calibration"
    if it.counties:
        return "presence"
    if it.has("epsilon", "bound", "merge", "threshold"):
        return "method"
    if it.has("national", "top", "period"):
        return "card"
    return "search"


def _dataset(it: Intent) -> str:
    if it.has("od"):
        return "od_monthly"
    if it.has("network"):
        return "network_weekly"
    return "presence_weekly"


def _day(it: Intent, dataset: str) -> str | None:
    if dataset == "od_monthly":
        return f"{it.month}-01" if it.month else None
    return it.day


def intent_docs(question: str, it: Intent, index: Index) -> tuple[str, list[Doc]]:
    kind = route(it)
    docs: list[Doc] = []
    if kind == "economic":
        docs += economy.retrieve(question, it, index)
    elif kind == "forecast":
        docs.append(index.by_id["artifact:forecast_scorecard"])
        docs += [index.by_id[f"artifact:forecast_scorecard#c{c:02d}"] for c in it.counties[:1]]
    elif kind == "alerts":
        docs.append(index.by_id["artifact:alerts"])
        for d in index.of_kind("alert"):
            codes = set(d.meta.get("county_codes", []))
            weeks = _f(d)["weeks"]
            if it.counties and not codes & set(it.counties):
                continue
            if it.month and not any(str(w).startswith(it.month) for w in weeks):
                continue
            docs.append(d)
    elif kind == "calibration":
        docs.append(index.by_id["artifact:calibration"])
        docs += [index.by_id[f"artifact:calibration#c{c:02d}"] for c in it.counties[:1]]
    elif kind in ("od", "network", "presence"):
        dataset = {"od": "od_monthly", "network": "network_weekly", "presence": "presence_weekly"}[
            kind
        ]
        card = index.card_for(dataset, _day(it, dataset))
        if card is not None:
            cd = index.county_doc(card, it.counties[0])
            docs += [d for d in (cd, card) if d is not None]
            if kind == "presence":
                docs.append(index.by_id[f"artifact:calibration#c{it.counties[0]:02d}"])
    elif kind in ("method", "card"):
        dataset = _dataset(it)
        card = index.card_for(dataset, _day(it, dataset))
        if card is not None:
            docs.append(card)
    return kind, docs


def retrieve(question: str, it: Intent, index: Index, top_k: int) -> tuple[str, list[Doc]]:
    kind, docs = intent_docs(question, it, index)
    seen = {d.doc_id for d in docs}
    if kind in ("search", "method"):
        docs += [d for d in index.search(question, 3, kinds={"method"}) if d.doc_id not in seen]
        seen = {d.doc_id for d in docs}
    for d in index.search(question, top_k):
        if d.doc_id not in seen:
            docs.append(d)
            seen.add(d.doc_id)
    return kind, docs


def _best_sentences(question: str, doc: Doc, n: int = 2) -> str:
    q = set(tokenize(question))
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", doc.text) if len(s.strip()) > 20]
    ranked = sorted(sentences, key=lambda s: -len(q & set(tokenize(s))))
    keep = [s for s in sentences if s in ranked[:n]]
    return " ".join(keep)


def answer(question: str, it: Intent, kind: str, docs: list[Doc]) -> dict[str, Any]:
    if not docs:
        return _ans(NOT_PUBLISHED, [], conf="low")
    if kind == "economic":
        found = economy.answer(question, it, docs)
        return _ans(*found) if found else _ans(NOT_PUBLISHED, [], conf="low")
    d0 = docs[0]
    f = _f(d0)
    if kind == "forecast":
        return _ans(
            f"In the backtests, damped ETS beat the seasonal-naive baseline on MASE in {f['pct']}% "
            f"of "
            f"{f['n_units']} release units (target {f['target']}%). Median MASE was "
            f"{f['mase_ets']} for damped "
            f"ETS and {f['mase_sn']} for seasonal-naive. Forecasts are computed from noisy DP "
            f"releases.",
            [d0.doc_id],
            [{"value": _num(f["pct"]), "unit": "% of units", "source_id": d0.doc_id}],
        )
    if kind == "alerts":
        alerts = [d for d in docs if d.kind == "alert"]
        if re.search(r"injected|evaluat|recall|detect|false", question, re.I) or not (
            it.counties or it.month
        ):
            return _ans(
                f"The alert evaluation detected {f['detected']} of {f['events']} injected events, "
                f"with "
                f"{f['per10']} false alerts per 10 weeks ({f['n']} alerts published).",
                [d0.doc_id],
                [{"value": _num(f["detected"]), "unit": "events detected", "source_id": d0.doc_id}],
            )
        if not alerts:
            return _ans("No published alerts match that question.", [d0.doc_id], conf="medium")
        parts = [
            f"{_f(a)['id']} ({_f(a)['type']}, weeks {', '.join(_f(a)['weeks'])}, "
            f"{', '.join(_f(a)['counties'])}, "
            f"peak z {_f(a)['z']})"
            for a in alerts
        ]
        return _ans("Published alerts: " + "; ".join(parts) + ".", [a.doc_id for a in alerts])
    if kind == "calibration":
        cites = [d0.doc_id]
        text = (
            f"The calibration has a leave-one-out R² of {f['loo_r2']} across {f['n']} counties. "
            f"The synthetic "
            "world is generated from census totals, so this validates the pipeline, not real-world "
            "accuracy."
        )
        if len(docs) > 1 and docs[1].kind == "calibration_county":
            c = docs[1]
            text += (
                f" The mean people estimate for that county is {_f(c)['pop_est']} (model "
                f"estimate from synthetic data)."
            )
            cites.append(c.doc_id)
        return _ans(text, cites)
    if kind == "presence":
        if d0.kind != "county":
            return _ans(NOT_PUBLISHED, [], conf="low")
        county = NAMES[int(d0.meta["county_code"])]
        rid = str(d0.release_id)
        sims = (
            f"{county} had {f['sum']} synthetic SIMs present in the {_period(d0)} (release {rid}; "
            f"{SUM_LABEL}, "
            f"approx. 95% error bound ±{f['sum_bound']} from {f['n']} release units). Scaled "
            f"estimate: {f['sum_est']} estimated phone lines, approx. 95% bound "
            f"±{f['sum_est_bound']}."
        )
        figures = [
            {"value": _num(f["sum"]), "unit": "synthetic SIMs", "source_id": d0.doc_id},
            {
                "value": _num(f["sum_est"]),
                "unit": "estimated phone lines (scaled estimate)",
                "source_id": d0.doc_id,
            },
        ]
        cites = [rid, d0.doc_id]
        if it.has("people"):
            text = (
                f"The calibrated estimate for {county} in the {_period(d0)} is {f['people']} "
                f"people, with an "
                f"approx. 95% error bound of ±{f['people_bound']}. This is a model estimate from "
                f"synthetic data "
                f"(calibration method 04 §3). It rests on DP presence counts: {sims}"
            )
            figures.insert(
                0,
                {
                    "value": _num(f["people"]),
                    "unit": "people (model estimate)",
                    "source_id": d0.doc_id,
                },
            )
            cal = [d for d in docs if d.kind == "calibration_county"]
            cites += [c.doc_id for c in cal[:1]]
            return _ans(text, cites, figures)
        return _ans(sims[0].upper() + sims[1:], cites, figures)
    if kind == "od":
        if d0.kind != "od_county":
            return _ans(NOT_PUBLISHED, [], conf="low")
        origin = NAMES[int(d0.meta["county_code"])]
        dest: dict[str, str] = f["dest"]
        rid = str(d0.release_id)
        if len(it.counties) > 1 and NAMES[it.counties[1]] in dest:
            to = NAMES[it.counties[1]]
            return _ans(
                f"In the {_period(d0)} (release {rid}), the published flow from {origin} to {to} "
                f"was {dest[to]} "
                f"moves of synthetic SIMs (DP, 95% error bound per flow ±{f['ci95']}).",
                [rid, d0.doc_id],
                [{"value": _num(dest[to]), "unit": "synthetic SIM moves", "source_id": d0.doc_id}],
            )
        top = sorted(dest.items(), key=lambda kv: -_num(kv[1]))[:3]
        return _ans(
            f"In the {_period(d0)} (release {rid}), the largest published flows from {origin} were "
            + "; ".join(f"to {k} {v}" for k, v in top)
            + f" (95% error bound per flow ±{f['ci95']}).",
            [rid, d0.doc_id],
        )
    if kind == "network":
        if d0.kind != "network_county":
            return _ans(NOT_PUBLISHED, [], conf="low")
        county = NAMES[int(d0.meta["county_code"])]
        return _ans(
            f"In the {_period(d0)} (release {d0.release_id}), mean network availability across the "
            f"{f['n']} "
            f"release units in {county} was {f['mean']}% (non-personal site KPIs, no DP noise).",
            [str(d0.release_id), d0.doc_id],
            [{"value": _num(f["mean"]), "unit": "% availability", "source_id": d0.doc_id}],
        )
    if kind in ("method", "card") and d0.kind == "release_card":
        rid, word = d0.doc_id, DATASET_WORD[str(d0.meta["dataset"])]
        if kind == "card" and it.has("top"):
            return _ans(
                f"In the {_period(d0)} (release {rid}), the release unit with the highest presence "
                f"was "
                f"{f['top_unit']} ({f['top_county']}) with {f['top_value']} synthetic SIMs "
                f"(scaled estimate {f['top_value_est']} estimated phone lines).",
                [rid],
                [{"value": _num(f["top_value"]), "unit": "synthetic SIMs", "source_id": rid}],
            )
        if kind == "card" and it.has("national"):
            return _ans(
                f"In the {_period(d0)} (release {rid}), the national total was {f['total']} "
                f"synthetic SIMs "
                f"({SUM_LABEL}, approx. 95% error bound ±{f['total_bound']}); scaled estimate "
                f"{f['total_est']} estimated phone lines, approx. 95% bound "
                f"±{f['total_est_bound']}.",
                [rid],
                [{"value": _num(f["total"]), "unit": "synthetic SIMs", "source_id": rid}],
            )
        if kind == "card":
            return _ans(f"Release {rid} covers the {_period(d0)}.", [rid])
        if it.has("merge") and "merged" in f:
            return _ans(
                f"In release {rid}, {f['merged']} of {f['n_units']} release units are merged "
                f"sub-counties. Units are "
                f"merged when the expected number of synthetic SIMs (public line model, KNBS 2026) "
                f"is below "
                f"{f['min_expected']}; the rule uses "
                "public data and is applied before any noise is added.",
                [rid],
            )
        if it.has("threshold") and "threshold" in f:
            return _ans(
                f'Noisy {word} values below {f["threshold"]} are displayed as "<{f["threshold"]}". '
                f"This is "
                f"post-processing of the DP release, so it costs no extra privacy budget (release "
                f"{rid}).",
                [rid],
            )
        if it.has("bound") and "ci95" in f:
            return _ans(
                f"Each published {word} value has a 95% error bound of ±{f['ci95']} (Laplace noise "
                f"scale "
                f"b = {f['scale']}, release {rid}).",
                [rid],
                [{"value": _num(f["ci95"]), "unit": "95% error bound", "source_id": rid}],
            )
        if "cap" in f:
            return _ans(
                f"The {word} releases use ε = {f['epsilon']} per release, with one synthetic SIM "
                f"as the privacy "
                f"unit. The annual cap is ε = {f['cap']} per calendar year under basic composition "
                f"(release {rid}).",
                [rid],
                [{"value": _num(f["epsilon"]), "unit": "epsilon per release", "source_id": rid}],
            )
    for d in docs:
        if d.kind == "method" or kind == "search":
            text = _best_sentences(question, d)
            if text:
                return _ans(text, [d.doc_id], conf="medium")
    return _ans(NOT_PUBLISHED, [], conf="low")
