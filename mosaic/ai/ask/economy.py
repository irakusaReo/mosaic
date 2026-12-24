"""Ask Mosaic: economic documents and answers (04 §4.1, §4.3, ADR 0012).

Documents are grouped by county and month, and by county and category, to stay small. Each one
carries the Economic Signals notice, and every number in an answer is copied from a document.
"""

from __future__ import annotations

import datetime as dt
import json
import re
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

import numpy as np

from mosaic.ai.ask.index import Index
from mosaic.ai.ask.intent import COUNTIES, Intent
from mosaic.ai.ask.numbers import fmt
from mosaic.ai.ask.types import Doc
from mosaic.calibration.economy import (
    BANDS,
    CATEGORY,
    INDEX,
    NATIONAL,
    change_half,
    change_pct,
    load_series,
    shares,
)
from mosaic.config import get_config

MakeDoc = Callable[..., Doc]
CATEGORY_LABEL = {
    "p2p": "person-to-person transfers",
    "merchant": "merchant payments (Lipa na M-PESA)",
    "bill": "bill payments",
    "cash_in": "agent cash-in",
    "cash_out": "agent cash-out",
}
CATEGORY_WORDS = {
    "merchant": r"\bmerchant|\blipa na\b|\bspending\b|\bshopping\b",
    "bill": r"\bbills?\b",
    "cash_in": r"\bcash[- ]?in\b|\bdeposits?\b",
    "cash_out": r"\bcash[- ]?out\b|\bwithdraw",
    "p2p": r"\bperson[- ]to[- ]person\b|\bp2p\b|\btransfers?\b",
}
BAND_LABEL = {
    "kes_0_99": "under KES 100",
    "kes_100_499": "KES 100 to 499",
    "kes_500_2499": "KES 500 to 2,499",
    "kes_2500_9999": "KES 2,500 to 9,999",
    "kes_10000_plus": "KES 10,000 and over",
}
EVENT_LABEL = {
    "drought": "drought",
    "flood": "flood",
    "surge": "event surge",
    "price_shock": "price shock",
}
EVENT_WORDS = {
    "drought": r"\bdrought",
    "flood": r"\bflood",
    "surge": r"\bsurge\b|\bevent surge\b",
    "price_shock": r"\bprice\b|\bsupply shock\b",
}
YEAR_WORDS = re.compile(
    r"\byear[- ]on[- ]year\b|\byoy\b|\byear (?:ago|earlier|before)\b|\blast year\b|"
    r"\bannual change\b",
    re.I,
)
BAND_WORDS = re.compile(
    r"\bvalue bands?\b|\bsize of (?:the )?transactions?\b|\btransaction sizes?\b|\bkes\b|"
    r"\bsmall transactions?\b|\bshillings?\b",
    re.I,
)
MODEL_WORDS = re.compile(r"\belasticit|\beconomic shock\b|\bback-?test", re.I)


def signed(x: float) -> str:
    """'a fall of 12.3%' or 'a rise of 4.0%': the sign in words, the number copied as is."""
    return f"a {'fall' if x < 0 else 'rise'} of {fmt(abs(x), 1)}%"


def _place(code: int, names: dict[int, str]) -> str:
    return "Kenya (national)" if code == NATIONAL else f"{names[code]} county"


# --- documents ----------------------------------------------------------------------------


def docs(releases_dir: Path, ai_dir: Path, names: dict[int, str], doc: MakeDoc) -> Iterable[Doc]:
    """Release cards, county-month, county-category, scorecard, alerts and twin documents."""
    if not (releases_dir / INDEX).exists():
        return
    yield from _cards(releases_dir, doc)
    yield from _months(releases_dir, names, doc)
    yield from _categories(releases_dir, names, doc)
    yield from _artefacts(ai_dir, doc)


def _cards(releases_dir: Path, doc: MakeDoc) -> Iterable[Doc]:
    cfg = get_config()
    eco = cfg.economic
    index = load_series(INDEX, releases_dir)
    v = index.select(NATIONAL)
    national, ci = index.index(NATIONAL)
    yoy = change_pct(v[0][:, 0], eco.year_weeks)
    title = {
        INDEX: "M-PESA activity index",
        CATEGORY: "M-PESA index by category",
        BANDS: "M-PESA value bands",
    }
    for dataset, name in title.items():
        ds = cfg.dp.datasets[dataset]
        for i, path in enumerate(
            sorted(
                (releases_dir / dataset).glob("*.manifest.json"),
                key=lambda p: str(json.loads(p.read_text(encoding="utf-8"))["period_start"]),
            )
        ):
            m = json.loads(path.read_text(encoding="utf-8"))
            word = "month" if dataset == BANDS else "week"
            fields = {
                "epsilon": f"{m['epsilon']:g}",
                "cap": f"{ds.annual_cap:g}",
                "scale": f"{m['noise_scale']:g}",
                "lag": str(m["lag_weeks"]),
                "clip": str(ds.contributions),
            }
            text = (
                f"{name} release {m['release_id']} (dataset {dataset}), {word} "
                f"{m['period_start']} to {m['period_end']}. Synthetic demo data, county level. "
                f"Epsilon (ε) per release: {m['epsilon']:g}. Annual ε cap: {ds.annual_cap:g}. "
                f"Each line counts at most {ds.contributions} transactions per {word}. Laplace "
                f"noise scale b = {m['noise_scale']:g}. Published {m['lag_weeks']} weeks late on "
                "purpose."
            )
            if dataset == INDEX:
                fields |= {"index": fmt(national[i, 0]), "ci": fmt(ci[i, 0])}
                text += (
                    f" National index (sum of the 47 county sums): {fmt(national[i, 0])}, approx. "
                    f"95% error bound ±{fmt(ci[i, 0])}; 100 = the mean of the first "
                    f"{eco.index_base_weeks} published weeks."
                )
                if np.isfinite(yoy[i]):
                    n = eco.year_weeks
                    half = change_half(v[0][i, 0], v[0][i - n, 0], v[2])
                    fields |= {
                        "yoy": f"{yoy[i]:.1f}",
                        "yoy_ci": fmt(float(half)),
                        "origin_week": index.periods[i - n].isoformat(),
                    }
                    text += (
                        f" Change on the week of {fields['origin_week']}, a year earlier: "
                        f"{signed(yoy[i])}, approx. 95% bound ±{fields['yoy_ci']} percentage "
                        "points."
                    )
            yield doc(
                m["release_id"],
                m["release_id"],
                f"{text} {eco.notice}",
                "release_card",
                dataset=dataset,
                period_start=m["period_start"],
                period_end=m["period_end"],
                fields=fields,
            )


def _months(releases_dir: Path, names: dict[int, str], doc: MakeDoc) -> Iterable[Doc]:
    eco = get_config().economic
    index, cats, bands = (load_series(d, releases_dir) for d in (INDEX, CATEGORY, BANDS))
    months = sorted({p.isoformat()[:7] for p in index.periods})
    band_at = {p.isoformat()[:7]: i for i, p in enumerate(bands.periods)}
    for code in index.codes:
        x, ci = index.index(code)
        c, cci = cats.index(code)
        share = shares(cats.select(code)[0])
        bsum, _, bhalf = bands.select(code)
        bshare = shares(bsum)
        for month in months:
            weeks: dict[str, Any] = {}
            lines = []
            for t, p in enumerate(index.periods):
                if p.isoformat()[:7] != month:
                    continue
                row = {
                    k: [fmt(c[t, j]), fmt(cci[t, j]), fmt(share[t, j])]
                    for j, k in enumerate(cats.keys)
                }
                weeks[p.isoformat()] = {
                    "rid": index.release_ids[t],
                    "cat_rid": cats.release_ids[t],
                    "index": fmt(x[t, 0]),
                    "ci": fmt(ci[t, 0]),
                    "cats": row,
                }
                parts = "; ".join(
                    f"{CATEGORY_LABEL[k]} index {a} ±{b}, share {s}%"
                    for k, (a, b, s) in row.items()
                )
                lines.append(f"Week {p}: index {fmt(x[t, 0])} ±{fmt(ci[t, 0])}; {parts}.")
            fields: dict[str, Any] = {"month": month, "weeks": weeks}
            text = (
                f"M-PESA activity in {names[code]} county in {month}. Synthetic demo data, "
                f"transactions, not shillings. {' '.join(lines)}"
            )
            if month in band_at:
                b = band_at[month]
                half = bhalf / max(float(np.maximum(bsum[b], 0).sum()), 1.0) * 100
                fields["bands"] = {k: fmt(bshare[b, j], 1) for j, k in enumerate(bands.keys)}
                fields["band_ci"], fields["band_rid"] = fmt(half), bands.release_ids[b]
                text += (
                    " Value bands, share of transactions: "
                    + "; ".join(f"{BAND_LABEL[k]} {s}%" for k, s in fields["bands"].items())
                    + f" (95% error bound ±{fields['band_ci']} percentage points)."
                )
            yield doc(
                f"artifact:economy-{month}#c{code:02d}",
                None,
                f"{text} {eco.notice}",
                "econ_month",
                county_code=code,
                fields=fields,
            )


def _categories(releases_dir: Path, names: dict[int, str], doc: MakeDoc) -> Iterable[Doc]:
    cfg = get_config()
    eco, before = cfg.economic, cfg.twin.baseline_weeks
    total, cats = load_series(INDEX, releases_dir), load_series(CATEGORY, releases_dir)
    events = [e for e in cfg.synth.events if e.type in EVENT_LABEL]
    code_of = {n: c for c, n in names.items()}
    for code in [NATIONAL, *cats.codes]:
        for series, key in [(total, "total"), *((cats, k) for k in cats.keys)]:
            j = series.keys.index(key)
            label = "all M-PESA transactions" if key == "total" else CATEGORY_LABEL[key]
            sums, _, half = series.select(code)
            v = sums[:, j]
            index, ci = series.index(code)
            week = series.periods[-1].isoformat()
            yoy = float(change_pct(v, eco.year_weeks)[-1])
            fields: dict[str, Any] = {
                "key": key,
                "week": week,
                "rid": series.release_ids[-1],
                "index": fmt(index[-1, j]),
                "ci": fmt(ci[-1, j]),
                "events": {},
            }
            text = (
                f"M-PESA in {_place(code, names)}: {label}. Synthetic demo data. Latest published "
                f"week {week}: index {fields['index']}, 95% error bound ±{fields['ci']}."
            )
            if np.isfinite(yoy):
                bound = float(change_half(v[-1], v[-1 - eco.year_weeks], half))
                fields |= {"yoy": f"{yoy:.1f}", "yoy_ci": fmt(bound)}
                text += (
                    f" Year-on-year change: {signed(yoy)}, approx. 95% bound ±{fmt(bound)} "
                    "percentage points."
                )
            for e in events:
                if code == NATIONAL or code not in {code_of[n] for n in e.counties}:
                    continue
                s = series.periods.index(e.start_week)
                change = 100 * float(v[s : s + e.weeks].mean() / v[s - before : s].mean() - 1)
                end = e.start_week + dt.timedelta(weeks=e.weeks - 1)
                fields["events"][e.type] = {
                    "change": f"{change:.1f}",
                    "start_week": e.start_week.isoformat(),
                    "window_end": end.isoformat(),
                    "rid": series.release_ids[s],
                }
                text += (
                    f" During the injected {EVENT_LABEL[e.type]} (weeks {e.start_week} to {end}): "
                    f"{signed(change)} against the mean of the {before} weeks before."
                )
            yield doc(
                f"artifact:economy-{key}#c{code:02d}",
                None,
                f"{text} {eco.notice}",
                "econ_category",
                county_code=code,
                fields=fields | {"before": str(before)},
            )


def _artefacts(ai_dir: Path, doc: MakeDoc) -> Iterable[Doc]:
    def load(path: Path) -> dict[str, Any] | None:
        return dict(json.loads(path.read_text(encoding="utf-8"))) if path.exists() else None

    sc = load(ai_dir / "economic_scorecard.json")
    if sc:
        a, med = sc["across_counties"], sc["across_counties"]["median"]
        f = {
            "pct": f"{a['pct_counties_beating_baseline']:g}",
            "n": str(a["n_counties"]),
            "target": f"{sc['target']['pct_counties_beating_baseline']:g}",
            "mase_ets": f"{med['damped_ets']['mase']:g}",
            "mase_sn": f"{med['seasonal_naive']['mase']:g}",
            "nowcast": str(sc["settings"]["nowcast_weeks"]),
            "h": str(sc["settings"]["horizon_weeks"]),
        }
        yield doc(
            "artifact:economic_scorecard",
            None,
            f"Economic nowcast and forecast scorecard (04 §1b), M-PESA index, {f['n']} counties. "
            f"The first {f['nowcast']} of {f['h']} weeks are a nowcast. Damped ETS beats the "
            f"seasonal-naive baseline on MASE in {f['pct']}% of counties (target {f['target']}%). "
            f"Median MASE: damped ETS {f['mase_ets']}, seasonal-naive {f['mase_sn']}. "
            f"{sc['honesty_note']} {sc['notice']}",
            "econ_scorecard",
            fields=f,
        )
    al, ev = load(ai_dir / "economic_alerts.json"), load(ai_dir / "economic_alerts_eval.json")
    if al and ev:
        for x in al["alerts"]:
            f = {
                "id": x["id"],
                "type": x["type"].replace("_", " ").replace("econ", "economic"),
                "weeks": x["weeks"],
                "z": f"{abs(x['z']):.2f}",
                "counties": x["counties"],
            }
            yield doc(
                f"artifact:economic_alerts#{x['id']}",
                None,
                f"Economic alert {x['id']}: {f['type']}, severity {x['severity']}, weeks "
                f"{', '.join(x['weeks'])}, counties {', '.join(x['counties'])}, peak z {f['z']}. "
                f"{x['explanation']} {al['notice']}",
                "econ_alert",
                county_codes=x["county_codes"],
                fields=f,
            )
        rc, fa = ev["recall"], ev["false_alerts"]
        f = {
            "detected": str(rc["detected"]),
            "events": str(rc["events"]),
            "per10": f"{fa['per_10_weeks']:g}",
            "n": str(len(al["alerts"])),
        }
        yield doc(
            "artifact:economic_alerts",
            None,
            f"Economic alert evaluation (04 §2b): {f['detected']} of {f['events']} injected "
            f"economic events detected; {f['per10']} false alerts per 10 weeks (target at most "
            f"{ev['targets']['false_alerts_per_10_weeks']:g}). Economic alerts published: "
            f"{f['n']}. {al['notice']}",
            "econ_alerts_summary",
            fields=f,
        )
    twin = ai_dir.parent / "twin"
    el, bt = load(twin / "econ_elasticities.json"), load(twin / "econ_backtest.json")
    if el and bt:
        parts = []
        for shock, e in el["events"].items():
            changes = ", ".join(
                f"{CATEGORY_LABEL.get(k, 'total index')} {signed(c)}"
                for k, c in e["mean_change_pct"].items()
            )
            tag = ", based on one event" if e["based_on_one_event"] else ""
            parts.append(f"{shock.replace('_', ' ')} ({e['n_counties']} counties{tag}): {changes}")
        yield doc(
            "artifact:economic_elasticities",
            None,
            f"Economic elasticities (05 §1b), mean change in the published index during each "
            f"injected event. {'; '.join(parts)}. {el['method']['elasticity']} "
            f"{el['method']['uncertainty']} Scenario, not prediction. {el['notice']}",
            "econ_model",
        )
        c = bt["categories"]
        f = {
            "coverage": f"{round(100 * c['coverage'], 1):g}",
            "target": f"{round(100 * bt['targets']['coverage'], 1):g}",
            "mae": f"{c['mae']:g}",
            "mae0": f"{c['mae_no_shock']:g}",
            "met": "met" if bt["met"] else "not met",
        }
        yield doc(
            "artifact:economic_backtest",
            None,
            f"Economic shock back-test (05 §5) on the injected drought: {f['coverage']}% of "
            f"county-category-weeks fell inside the bands (target {f['target']}%); mean absolute "
            f"error {f['mae']} index points, against {f['mae0']} when no shock is assumed. "
            f"Targets {f['met']}. {bt['method']} {bt['caveat']} {bt['notice']}",
            "econ_backtest",
            fields=f,
        )


# --- retrieval and answers ----------------------------------------------------------------


def _category(question: str) -> str | None:
    return next((k for k, p in CATEGORY_WORDS.items() if re.search(p, question, re.I)), None)


def _event(question: str) -> str | None:
    return next((k for k, p in EVENT_WORDS.items() if re.search(p, question, re.I)), None)


def _get(index: Index, *ids: str | None) -> list[Doc]:
    return [index.by_id[i] for i in ids if i is not None and i in index.by_id]


def retrieve(question: str, it: Intent, index: Index) -> list[Doc]:
    """The documents an economic question needs, the one that answers it first."""
    code = it.counties[0] if it.counties else NATIONAL
    key = _category(question)
    if MODEL_WORDS.search(question):
        order = ["artifact:economic_backtest", "artifact:economic_elasticities"]
        if re.search(r"elasticit", question, re.I):
            order.reverse()
        return _get(index, *order)
    if it.has("forecast") or re.search(r"\bnowcast", question, re.I):
        return _get(index, "artifact:economic_scorecard")
    if it.has("alerts") and not _event(question):
        found = _get(index, "artifact:economic_alerts")
        for d in index.of_kind("econ_alert"):
            f = d.meta["fields"]
            if it.counties and not set(d.meta["county_codes"]) & set(it.counties):
                continue
            if it.month and not any(str(w).startswith(it.month) for w in f["weeks"]):
                continue
            found.append(d)
        return found
    if BAND_WORDS.search(question) and it.counties:
        card = index.card_for(BANDS, f"{it.month}-15" if it.month else None)
        if card is None:
            return []
        month = str(card.meta["period_start"])[:7]
        return _get(index, f"artifact:economy-{month}#c{code:02d}", card.doc_id)
    event = _event(question)
    dated = it.day or it.month
    if it.counties and (event or YEAR_WORDS.search(question)) and not dated:
        docs = _get(index, f"artifact:economy-{key or 'total'}#c{code:02d}")
        f = docs[0].meta["fields"] if docs else {}
        hit = f.get("events", {}).get(event) if event else None
        return docs + _get(index, hit["rid"] if hit else f.get("rid"))
    dataset = CATEGORY if key else INDEX
    if it.counties:
        day = it.day or (f"{it.month}-28" if it.month else None)
        card = index.card_for(dataset, day)
        if card is None:
            return []
        month = str(card.meta["period_start"])[:7]
        return _get(index, f"artifact:economy-{month}#c{code:02d}", card.doc_id)
    if key:
        return _get(index, f"artifact:economy-{key}#c00") if not dated else []
    card = index.card_for(INDEX, it.day or (f"{it.month}-28" if it.month else None))
    return [card] if card else []


def answer(question: str, it: Intent, docs: list[Doc]) -> tuple[str, list[str], list[Any]] | None:
    """(text, citations, figures), or None when no document answers the question."""
    if not docs:
        return None
    d, f = docs[0], docs[0].meta.get("fields", {})
    cites = [d.doc_id]
    if d.kind == "econ_scorecard":
        return (
            f"The M-PESA index has a nowcast for the {f['nowcast']} weeks not yet published and a "
            f"forecast after that. In the backtests, damped ETS beat the seasonal-naive baseline "
            f"on MASE in {f['pct']}% of {f['n']} counties (target {f['target']}%). Median MASE was "
            f"{f['mase_ets']} for damped ETS and {f['mase_sn']} for seasonal-naive. It has no "
            "seasonal term, so it misses the December rise.",
            cites,
            [_fig(f["pct"], "% of counties", d)],
        )
    if d.kind == "econ_alerts_summary":
        alerts = [x for x in docs if x.kind == "econ_alert"]
        if not (it.counties or it.month):
            return (
                f"The economic alert evaluation detected {f['detected']} of {f['events']} injected "
                f"economic events, with {f['per10']} false alerts per 10 weeks ({f['n']} economic "
                "alerts published).",
                cites,
                [_fig(f["detected"], "events detected", d)],
            )
        mine = [
            x for x in alerts if not it.counties or set(x.meta["county_codes"]) & set(it.counties)
        ]
        if not mine:
            return "No published economic alerts match that question.", cites, []
        rows = "; ".join(
            f"{g['id']} ({g['type']}, weeks {', '.join(g['weeks'])}, {', '.join(g['counties'])}, "
            f"peak z {g['z']})"
            for g in (x.meta["fields"] for x in mine)
        )
        return f"Published economic alerts: {rows}.", [x.doc_id for x in mine], []
    if d.kind == "econ_backtest":
        return (
            f"In the drought back-test of the economic shock scenario, {f['coverage']}% of "
            f"county-category-weeks fell inside the bands (target {f['target']}%), and the mean "
            f"absolute error was {f['mae']} index points against {f['mae0']} when no shock is "
            f"assumed. Targets {f['met']}. All four counties share one synthetic event, so this "
            "checks the method, not real-world skill.",
            cites,
            [_fig(f["coverage"], "% inside the bands", d)],
        )
    if d.kind == "econ_model":
        sentence = d.text.split("during each injected event. ", 1)[1].split(". ", 1)[0]
        return f"Mean change in the published index during each event: {sentence}.", cites, []
    if d.kind == "econ_category":
        place = "Kenya" if d.meta["county_code"] == NATIONAL else _county(d)
        label = "M-PESA activity" if f["key"] == "total" else CATEGORY_LABEL[f["key"]]
        event = _event(question)
        if event:
            e = f["events"].get(event)
            if e is None:
                return (
                    f"No injected {EVENT_LABEL[event]} hit {place}, so there is no change to "
                    "report.",
                    cites,
                    [],
                )
            return (
                f"In {place}, {label} showed {signed(float(e['change']))} during the injected "
                f"{EVENT_LABEL[event]} ({e['start_week']} to {e['window_end']}), against the mean of "
                f"the {f['before']} weeks before. These are changes in the published DP index.",
                [e["rid"], *cites] if e["rid"] in {x.doc_id for x in docs} else cites,
                [_fig(e["change"], "% change", d)],
            )
        head = (
            f"In {place}, the index of {label} was {f['index']} (95% error bound ±{f['ci']}) in "
            f"the week of {f['week']}, the latest published."
        )
        if "yoy" in f:
            head += (
                f" Year on year that is {signed(float(f['yoy']))}, approx. 95% bound "
                f"±{f['yoy_ci']} percentage points."
            )
        extra = [f["rid"]] if f["rid"] in {x.doc_id for x in docs} else []
        return head, extra + cites, [_fig(f["index"], "index points", d)]
    if d.kind == "econ_month":
        place = _county(d)
        if BAND_WORDS.search(question) and "bands" in f:
            top = max(f["bands"], key=lambda k: float(f["bands"][k]))
            return (
                f"In {place} in {f['month']} (release {f['band_rid']}), the shares of M-PESA "
                "transactions by size were: "
                + "; ".join(f"{BAND_LABEL[k]} {s}%" for k, s in f["bands"].items())
                + f". The 95% error bound is ±{f['band_ci']} percentage points.",
                [f["band_rid"], *cites],
                [_fig(f["bands"][top], f"% of transactions, {BAND_LABEL[top]}", d)],
            )
        card = docs[1] if len(docs) > 1 else None
        week = str(card.meta["period_start"]) if card else max(f["weeks"])
        w = f["weeks"][week]
        key = _category(question)
        if key:
            value, ci, share = w["cats"][key]
            return (
                f"In {place} in the week of {week} (release {w['cat_rid']}), the index of "
                f"{CATEGORY_LABEL[key]} was {value} (95% error bound ±{ci}), and its share of "
                f"transactions was {share}%.",
                [w["cat_rid"], *cites],
                [_fig(value, "index points", d)],
            )
        return (
            f"In {place} in the week of {week} (release {w['rid']}), the M-PESA activity index "
            f"was {w['index']} (95% error bound ±{w['ci']}). It counts transactions, not "
            "shillings.",
            [w["rid"], *cites],
            [_fig(w["index"], "index points", d)],
        )
    if d.kind == "release_card" and "index" in f:
        if it.has("epsilon", "bound"):
            return (
                f"The M-PESA index uses ε = {f['epsilon']} per weekly release, with an annual cap "
                f"of ε = {f['cap']}. Each line counts at most {f['clip']} transactions a week, "
                f"and the Laplace noise scale is b = {f['scale']}.",
                cites,
                [_fig(f["epsilon"], "epsilon per release", d)],
            )
        text = (
            f"The national M-PESA activity index was {f['index']} (approx. 95% error bound "
            f"±{f['ci']}) in the week of {d.meta['period_start']} (release {d.doc_id})."
        )
        figs = [_fig(f["index"], "index points", d)]
        if "yoy" in f:
            text += (
                f" Against the week of {f['origin_week']}, a year earlier, that is "
                f"{signed(float(f['yoy']))}, approx. 95% bound ±{f['yoy_ci']} percentage points."
            )
            if YEAR_WORDS.search(question):
                figs.insert(0, _fig(f["yoy"], "% change on a year ago", d))
        return text, cites, figs
    return None


def _county(d: Doc) -> str:
    return next(n for n, c in COUNTIES.items() if c == d.meta["county_code"])


def _fig(value: str, unit: str, d: Doc) -> dict[str, Any]:
    return {"value": float(value.replace(",", "")), "unit": unit, "source_id": d.doc_id}
