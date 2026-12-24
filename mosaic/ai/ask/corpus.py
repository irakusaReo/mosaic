"""Corpus and BM25 index for Ask Mosaic (04 §4.1), built at `make ai` from published files only.

Inputs: DP releases and manifests (data/releases), geo release units, the county seed, the AI
artefacts (calibration, forecast scorecard, alerts) and the methodology docs. Outputs:
data/artifacts/ai/ask_docs.jsonl and ask_index.pkl. Economic documents: see economy.py.
"""

from __future__ import annotations

import json
import math
import pickle
import re
from collections.abc import Iterable
from pathlib import Path
from typing import Any, cast

import pandas as pd
from rank_bm25 import BM25Okapi

from mosaic.ai.ask import economy
from mosaic.ai.ask.numbers import fmt, fmt_int, parse_numbers, tokenize
from mosaic.ai.ask.types import Doc
from mosaic.config import REPO_ROOT, get_config

DATASETS = ("presence_weekly", "od_monthly", "network_weekly")
METHOD_DOCS = (
    "02-DP-SPEC.md",
    "03-DATA-SPEC.md",
    "04-AI-LAYER-SPEC.md",
    "05-TWIN-SPEC.md",
    "VERIFIED_FACTS.md",
)
LABEL = {
    "presence_weekly": "Presence",
    "od_monthly": "Origin-destination flows",
    "network_weekly": "Network KPIs",
}
SUM_LABEL = "post-processed sum of DP unit values"


def _rows(df: pd.DataFrame) -> Iterable[Any]:
    """Row tuples typed as Any: pandas stubs type each field as a broad scalar union."""
    return cast(Iterable[Any], df.itertuples())


def _doc(doc_id: str, release_id: str | None, text: str, kind: str, **meta: Any) -> Doc:
    return Doc(
        doc_id=doc_id,
        release_id=release_id,
        text=text,
        numbers=parse_numbers(text),
        kind=kind,
        meta=meta,
    )


def _manifests(releases_dir: Path, dataset: str) -> list[dict[str, Any]]:
    return sorted(
        (
            json.loads(p.read_text(encoding="utf-8"))
            for p in (releases_dir / dataset).glob("*.manifest.json")
        ),
        key=lambda m: m["period_start"],
    )


def _table(releases_dir: Path, m: dict[str, Any]) -> pd.DataFrame:
    return pd.read_parquet(
        releases_dir / m["dataset"] / f"{m['period_start']}__{m['release_id']}.parquet"
    )


def _period(m: dict[str, Any]) -> str:
    word = "month" if m["dataset"] == "od_monthly" else "week"
    return f"{word} {m['period_start']} to {m['period_end']}"


def _card_head(m: dict[str, Any]) -> str:
    cap = get_config().dp.datasets.get(m["dataset"])
    head = (
        f"{LABEL[m['dataset']]} release {m['release_id']} (dataset {m['dataset']}), {_period(m)}. "
        f"Synthetic demo data. Privacy unit: {m['privacy_unit']}. Mechanism: {m['mechanism']}. "
        f"Epsilon (ε) per release: {m['epsilon']:g}."
    )
    if cap is not None:
        head += (
            f" Annual ε cap for {m['dataset']}: {cap.annual_cap:g} (basic composition per "
            f"calendar year)."
        )
    if m["epsilon"] > 0:
        head += (
            f" Laplace noise scale b = {m['noise_scale']:g}; 95% error bound per published value "
            f"±{fmt(m['ci95_halfwidth'])}. Values below {m['display_threshold']} are displayed as "
            f'"<{m["display_threshold"]}" (post-processing).'
        )
    return head


def presence_docs(
    releases_dir: Path, units: pd.DataFrame, counties: dict[int, str], factors: dict[str, float]
) -> Iterable[Doc]:
    cal = get_config().dp
    n_scale = get_config().synth.scale_n
    for m in _manifests(releases_dir, "presence_weekly"):
        df = _table(releases_dir, m).merge(units[["unit_id", "urban"]], on="unit_id", how="left")
        rid, b = m["release_id"], float(m["noise_scale"])
        total = float(df["value"].sum())
        bound = 1.96 * math.sqrt(2 * len(df)) * b
        top = df.sort_values(["value", "unit_id"], ascending=[False, True])

        def fmt_u(r: Any) -> str:
            return f"{r.unit_name} ({counties[int(r.county_code)]}) {fmt_int(r.value)}"

        merged = int(df["merged"].sum())
        text = (
            _card_head(m)
            + f" Release units: {len(df)}, of which {merged} are merged sub-counties (public merge "
            f"rule: "
            "expected synthetic SIMs (public line model, KNBS 2026) of at least "
            f"{cal.min_expected_sims_per_unit} per "
            f"unit, applied "
            f"before noise). National total ({SUM_LABEL}): {fmt_int(total)} synthetic SIMs, "
            f"approx. 95% "
            f"error bound ±{fmt(bound, 1)}; scaled estimate {fmt_int(total * n_scale)} estimated "
            f"phone lines (1 synthetic line = {n_scale} real lines), approx. 95% bound "
            f"±{fmt_int(bound * n_scale)}. Highest units: "
            f"{'; '.join(fmt_u(r) for r in _rows(top.head(5)))}. "
            f"Lowest units: {'; '.join(fmt_u(r) for r in _rows(top.tail(5)))}."
        )
        top1 = top.iloc[0]
        text += (
            f" Highest unit as a scaled estimate: {top1.unit_name} "
            f"{fmt_int(top1.value * n_scale)} estimated phone lines."
        )
        yield _doc(
            rid,
            rid,
            text,
            "release_card",
            dataset="presence_weekly",
            period_start=m["period_start"],
            period_end=m["period_end"],
            fields={
                "total": fmt_int(total),
                "total_bound": fmt(bound, 1),
                "total_est": fmt_int(total * n_scale),
                "total_est_bound": fmt_int(bound * n_scale),
                "scale_n": str(n_scale),
                "epsilon": f"{m['epsilon']:g}",
                "cap": f"{cal.datasets['presence_weekly'].annual_cap:g}",
                "ci95": fmt(m["ci95_halfwidth"]),
                "scale": f"{b:g}",
                "threshold": str(m["display_threshold"]),
                "merged": str(merged),
                "n_units": str(len(df)),
                "min_expected": str(cal.min_expected_sims_per_unit),
                "top_unit": str(top1.unit_name),
                "top_county": counties[int(top1.county_code)],
                "top_value": fmt_int(top1.value),
                "top_value_est": fmt_int(top1.value * n_scale),
            },
        )
        for code, g in df.groupby("county_code", sort=True):
            c = int(cast(int, code))
            n = len(g)
            s = float(g["value"].sum())
            sb = 1.96 * math.sqrt(2 * n) * b
            f = g["unit_id"].map(factors).to_numpy(float)
            people = float((g["value"].to_numpy(float) * f).sum())
            people_b = 1.96 * math.sqrt(2 * float((f**2).sum())) * b
            rows = "; ".join(
                f"{r.unit_name}{' (merged)' if r.merged else ''} {fmt_int(r.value)} (shown "
                f"{r.display_value})"
                for r in _rows(g.sort_values("unit_id"))
            )
            text = (
                f"Presence in {counties[c]} county, {_period(m)}, release {rid}. Synthetic SIMs "
                f"counted at "
                f"night, DP ε {m['epsilon']:g}, 95% bound per unit ±{fmt(m['ci95_halfwidth'])}. "
                f"Units: {rows}. County sum ({SUM_LABEL}): {fmt_int(s)} synthetic SIMs, approx. "
                f"95% error "
                f"bound ±{fmt(sb, 1)} (1.96·sqrt(2n)·b with n = {n} units); scaled estimate "
                f"{fmt_int(s * n_scale)} estimated phone lines (1 synthetic line = {n_scale} real "
                f"lines), approx. 95% bound ±{fmt_int(sb * n_scale)}. Calibrated people "
                f"estimate for "
                f"this week: {fmt_int(people)} people, approx. 95% bound ±{fmt_int(people_b)} "
                f"(model estimate "
                "from synthetic data, calibration method 04 §3)."
            )
            yield _doc(
                f"{rid}#c{c:02d}",
                rid,
                text,
                "county",
                dataset="presence_weekly",
                county_code=c,
                period_start=m["period_start"],
                period_end=m["period_end"],
                fields={
                    "sum": fmt_int(s),
                    "sum_bound": fmt(sb, 1),
                    "sum_est": fmt_int(s * n_scale),
                    "sum_est_bound": fmt_int(sb * n_scale),
                    "n": str(n),
                    "people": fmt_int(people),
                    "people_bound": fmt_int(people_b),
                },
            )


def od_docs(releases_dir: Path, counties: dict[int, str]) -> Iterable[Doc]:
    for m in _manifests(releases_dir, "od_monthly"):
        df = _table(releases_dir, m)
        rid = m["release_id"]
        top = df.sort_values(["value", "origin_code", "dest_code"], ascending=[False, True, True])

        def f(r: Any) -> str:
            return (
                f"{counties[int(r.origin_code)]} to {counties[int(r.dest_code)]} {fmt_int(r.value)}"
            )

        text = (
            _card_head(m)
            + f" County pairs: {len(df)}. Total flows ({SUM_LABEL}): {fmt_int(df['value'].sum())}. "
            f"Largest flows: {'; '.join(f(r) for r in _rows(top.head(5)))}."
        )
        yield _doc(
            rid,
            rid,
            text,
            "release_card",
            dataset="od_monthly",
            period_start=m["period_start"],
            period_end=m["period_end"],
            fields={
                "epsilon": f"{m['epsilon']:g}",
                "ci95": fmt(m["ci95_halfwidth"]),
                "cap": f"{get_config().dp.datasets['od_monthly'].annual_cap:g}",
                "scale": f"{m['noise_scale']:g}",
                "threshold": str(m["display_threshold"]),
            },
        )
        for code, g in df.groupby("origin_code", sort=True):
            c = int(cast(int, code))
            flows = "; ".join(
                f"to {counties[int(r.dest_code)]} {fmt_int(r.value)}"
                for r in _rows(g.sort_values("dest_code"))
            )
            text = (
                f"Origin-destination flows from {counties[c]} county, {_period(m)}, release {rid}: "
                f"county-to-county "
                f"moves of synthetic SIMs (DP ε {m['epsilon']:g}, 95% bound per flow "
                f"±{fmt(m['ci95_halfwidth'])}). "
                f"Flows: {flows}."
            )
            dest = {counties[int(r.dest_code)]: fmt_int(r.value) for r in _rows(g)}
            yield _doc(
                f"{rid}#c{c:02d}",
                rid,
                text,
                "od_county",
                dataset="od_monthly",
                county_code=c,
                period_start=m["period_start"],
                period_end=m["period_end"],
                fields={"dest": dest, "ci95": fmt(m["ci95_halfwidth"])},
            )


def network_docs(
    releases_dir: Path, units: pd.DataFrame, counties: dict[int, str]
) -> Iterable[Doc]:
    for m in _manifests(releases_dir, "network_weekly"):
        df = _table(releases_dir, m).merge(
            units[["unit_id", "unit_name", "county_code"]], on="unit_id"
        )
        rid = m["release_id"]
        text = (
            _card_head(m)
            + f" Non-personal site KPIs averaged by release unit; no DP noise. National mean "
            f"availability {fmt(df['availability_pct'].mean())}%, mean throughput "
            f"{fmt(df['avg_throughput_mbps'].mean())} Mbps."
        )
        yield _doc(
            rid,
            rid,
            text,
            "release_card",
            dataset="network_weekly",
            period_start=m["period_start"],
            period_end=m["period_end"],
            fields={"epsilon": "0"},
        )
        for code, g in df.groupby("county_code", sort=True):
            c = int(cast(int, code))
            rows = "; ".join(
                f"{r.unit_name} availability {fmt(r.availability_pct)}%, throughput "
                f"{fmt(r.avg_throughput_mbps)} Mbps"
                for r in _rows(g.sort_values("unit_id"))
            )
            mean = fmt(g["availability_pct"].mean())
            text = (
                f"Network KPIs in {counties[c]} county, {_period(m)}, release {rid} (non-personal, "
                f"no DP). "
                f"Mean availability across its {len(g)} release units: {mean}%. Units: {rows}."
            )
            yield _doc(
                f"{rid}#c{c:02d}",
                rid,
                text,
                "network_county",
                dataset="network_weekly",
                county_code=c,
                period_start=m["period_start"],
                period_end=m["period_end"],
                fields={"mean": mean, "n": str(len(g))},
            )


def artefact_docs(ai_dir: Path) -> Iterable[Doc]:
    cal = json.loads((ai_dir / "calibration.json").read_text(encoding="utf-8"))
    r = cal["ridge"]
    text = (
        f"Calibration artefact (04 §3). {cal['honesty_note']} Method: {cal['method']['pop_est']}. "
        f"Ridge regression of log KNBS 2026 county population on log presence, log area and "
        f"urban share, "
        f"leave-one-out R² {r['loo_r2']:g} across {r['n']} counties. National people estimate "
        f"{fmt_int(cal['national']['pop_est'])} against the KNBS 2026 county projections, "
        f"summed, {fmt_int(cal['national']['knbs_pop_2026'])} [F-21]. "
        "People figures are model estimates from synthetic data."
    )
    yield _doc(
        "artifact:calibration",
        None,
        text,
        "calibration",
        fields={"loo_r2": f"{r['loo_r2']:g}", "n": str(r["n"])},
    )
    for c in cal["counties"]:
        text = (
            f"Calibration for {c['county_name']} county (04 §3): mean people estimate over all "
            f"published weeks "
            f"{fmt_int(c['pop_est'])} people (model estimate from synthetic data), KNBS 2026 "
            f"county projection {fmt_int(c['knbs_pop_2026'])} ([F-21]), ratio "
            f"{c['ratio_to_knbs_2026']:g}. "
            f"{c['bias_note']}"
        )
        yield _doc(
            f"artifact:calibration#c{c['county_code']:02d}",
            None,
            text,
            "calibration_county",
            county_code=int(c["county_code"]),
            fields={"pop_est": fmt_int(c["pop_est"])},
        )

    sc = json.loads((ai_dir / "forecast_scorecard.json").read_text(encoding="utf-8"))
    nat, med = sc["national"], sc["national"]["median"]
    text = (
        f"Forecast scorecard (04 §1), backtests with {sc['settings']['folds']} rolling folds and a "
        f"horizon of "
        f"{sc['settings']['horizon_weeks']} weeks over {nat['n_units']} release units. Share of "
        f"units where damped "
        f"ETS beats the seasonal-naive baseline on MASE: {nat['pct_units_beating_baseline']:g}% "
        f"(target "
        f"{sc['target']['pct_units_beating_baseline']:g}%). Median MASE: damped ETS "
        f"{med['damped_ets']['mase']:g}, "
        f"seasonal-naive {med['seasonal_naive']['mase']:g}. Median 80% interval coverage: damped "
        f"ETS "
        f"{med['damped_ets']['coverage80']:g}. Note: {sc['honesty_note']}."
    )
    yield _doc(
        "artifact:forecast_scorecard",
        None,
        text,
        "scorecard",
        fields={
            "pct": f"{nat['pct_units_beating_baseline']:g}",
            "target": f"{sc['target']['pct_units_beating_baseline']:g}",
            "mase_ets": f"{med['damped_ets']['mase']:g}",
            "mase_sn": f"{med['seasonal_naive']['mase']:g}",
            "n_units": str(nat["n_units"]),
        },
    )
    for c in sc["counties"]:
        text = (
            f"Forecast scorecard for {c['county_name']} county: {c['n_units']} release units; "
            f"damped ETS beats "
            f"seasonal-naive in {c['pct_units_beating_baseline']:g}% of them; median MASE damped "
            f"ETS "
            f"{c['median']['damped_ets']['mase']:g}, seasonal-naive "
            f"{c['median']['seasonal_naive']['mase']:g}."
        )
        yield _doc(
            f"artifact:forecast_scorecard#c{c['county_code']:02d}",
            None,
            text,
            "scorecard_county",
            county_code=int(c["county_code"]),
        )

    al = json.loads((ai_dir / "alerts.json").read_text(encoding="utf-8"))
    ev = json.loads((ai_dir / "alerts_eval.json").read_text(encoding="utf-8"))
    for a in al["alerts"]:
        text = (
            f"Alert {a['id']}: type {a['type']}, severity {a['severity']}, weeks "
            f"{', '.join(a['weeks'])}, counties "
            f"{', '.join(a['counties'])}, peak z {abs(a['z']):.2f}. {a['explanation']}"
        )
        yield _doc(
            f"artifact:alerts#{a['id']}",
            None,
            text,
            "alert",
            county_codes=a["county_codes"],
            fields={
                "id": a["id"],
                "type": a["type"],
                "weeks": a["weeks"],
                "z": f"{abs(a['z']):.2f}",
                "counties": a["counties"],
            },
        )
    rc, fa = ev["recall"], ev["false_alerts"]
    text = (
        f"Alert evaluation (04 §2) against the injected events listed in the public config: "
        f"{rc['detected']} of {rc['events']} injected events detected; {fa['count']} false alerts "
        f"over "
        f"{fa['weeks_evaluated']} scored weeks, {fa['per_10_weeks']:g} per 10 weeks (target at "
        f"most "
        f"{ev['targets']['false_alerts_per_10_weeks']:g}). Alerts published: {len(al['alerts'])}."
    )
    yield _doc(
        "artifact:alerts",
        None,
        text,
        "alerts_summary",
        fields={
            "detected": str(rc["detected"]),
            "events": str(rc["events"]),
            "per10": f"{fa['per_10_weeks']:g}",
            "n": str(len(al["alerts"])),
        },
    )


def twin_docs(twin_dir: Path) -> Iterable[Doc]:
    """The twin back-test summary (05 §5), read as a published artefact file."""
    path = twin_dir / "backtest.json"
    if not path.exists():
        return
    bt = json.loads(path.read_text(encoding="utf-8"))
    t = bt["targets"]
    verdict = "met" if bt["met"] else "not met"
    text = (
        f"Twin back-test (05 §5): the drought counties were calibrated only on releases ending "
        f"before {bt['calibration_cutoff']}, then the displacement scenario (severity "
        f"{bt['scenario']['severity']:g}, all rural units) ran over the drought window. Across "
        f"{bt['n_units']} release units, Spearman rho of unit changes {bt['spearman_rho']:g} "
        f"(target {t['spearman_rho']:g}); observed changes inside the p5-p95 band "
        f"{round(bt['coverage'] * 100, 1):g}% (target {round(t['coverage'] * 100, 1):g}%). "
        f"Targets {verdict}. Twin outputs are scenarios, not predictions."
    )
    yield _doc(
        "artifact:twin_backtest",
        None,
        text,
        "twin_backtest",
        fields={
            "rho": f"{bt['spearman_rho']:g}",
            "coverage": f"{round(bt['coverage'] * 100, 1):g}",
            "n_units": str(bt["n_units"]),
        },
    )


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:60]


def _sections(text: str, stem: str) -> Iterable[tuple[str, str]]:
    """(heading, body) pairs, split at headings of level 1 to 3."""
    title, buf = stem, list[str]()
    for line in text.splitlines():
        if re.match(r"^#{1,3} ", line):
            yield title, " ".join(x.strip() for x in buf if x.strip())
            title, buf = line.lstrip("#").strip(), []
        else:
            buf.append(line)
    yield title, " ".join(x.strip() for x in buf if x.strip())


def method_docs(docs_dir: Path) -> Iterable[Doc]:
    for name in METHOD_DOCS:
        stem = name.removesuffix(".md")
        seen: dict[str, int] = {}
        for title, body in _sections((docs_dir / name).read_text(encoding="utf-8"), stem):
            if not body:
                continue
            slug = _slug(title) or "intro"
            seen[slug] = seen.get(slug, 0) + 1
            if seen[slug] > 1:
                slug = f"{slug}-{seen[slug]}"
            yield _doc(f"doc:{stem}#{slug}", None, f"{stem} — {title}. {body}", "method")


def build(
    releases_dir: Path, geo_dir: Path, ai_dir: Path, docs_dir: Path = REPO_ROOT / "docs"
) -> dict[str, Any]:
    units = pd.read_parquet(geo_dir / "release_units.parquet")
    census = pd.read_csv(REPO_ROOT / get_config().geo.counties_csv)
    counties = {
        int(c): str(n) for c, n in zip(census["county_code"], census["county_name"], strict=True)
    }
    # people per synthetic line in each release unit (ADR 0011 §3.5): N / lines_per_person
    n = get_config().synth.scale_n
    factors = {str(r.unit_id): n / float(r.lines_per_person) for r in _rows(units)}
    docs: list[Doc] = [
        *presence_docs(releases_dir, units, counties, factors),
        *od_docs(releases_dir, counties),
        *network_docs(releases_dir, units, counties),
        *economy.docs(releases_dir, ai_dir, counties, _doc),
        *artefact_docs(ai_dir),
        *twin_docs(ai_dir.parent / "twin"),
        *method_docs(docs_dir),
    ]
    with (ai_dir / "ask_docs.jsonl").open("w", encoding="utf-8") as fh:
        for d in docs:
            row = {
                "doc_id": d.doc_id,
                "release_id": d.release_id,
                "kind": d.kind,
                "text": d.text,
                "numbers": d.numbers,
                "meta": d.meta,
            }
            fh.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
    index = BM25Okapi([tokenize(d.text) for d in docs])
    with (ai_dir / "ask_index.pkl").open("wb") as fh:
        pickle.dump(index, fh, protocol=pickle.HIGHEST_PROTOCOL)
    kinds: dict[str, int] = {}
    for d in docs:
        kinds[d.kind] = kinds.get(d.kind, 0) + 1
    return {"docs": len(docs), "by_kind": kinds}
