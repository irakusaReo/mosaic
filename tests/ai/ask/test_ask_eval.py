"""Ask Mosaic evaluation (04 §4.4): tests/ask_eval.yaml, expectations derived from release files.

Pass = correct refusal, or (grounded and cites a correct source and every expected number appears
in the answer within 0.5%). `pytest -m "ask and not ollama"` runs the extractive mode; `pytest -m
ollama` runs the same items through Ollama (skipped when Ollama is not reachable).
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from functools import cache
from typing import Any

import httpx
import pandas as pd
import pytest
import yaml

from mosaic.ai.ask.numbers import parse_numbers
from mosaic.ai.ask.types import AskResult
from mosaic.config import REPO_ROOT, get_config

DATA = REPO_ROOT / "data"
ITEMS: list[dict[str, Any]] = yaml.safe_load((REPO_ROOT / "tests" / "ask_eval.yaml").read_text())[
    "items"
]
TOL = 0.005  # 04 §4.4: each number matches the release within 0.5%


@dataclass
class Expected:
    cites: list[str]  # any one of these (prefix match) must be cited
    numbers: list[float]
    dates: list[str]
    refuse: str | None = None


@cache
def _manifests(dataset: str) -> list[dict[str, Any]]:
    folder = DATA / "releases" / dataset
    return sorted(
        (json.loads(p.read_text()) for p in folder.glob("*.manifest.json")),
        key=lambda m: m["period_start"],
    )


def _manifest(dataset: str, day: str) -> dict[str, Any]:
    ms = _manifests(dataset)
    if day == "latest":
        return ms[-1]
    return next(m for m in ms if m["period_start"] <= day <= m["period_end"])


def _table(m: dict[str, Any]) -> pd.DataFrame:
    return pd.read_parquet(
        DATA / "releases" / m["dataset"] / f"{m['period_start']}__{m['release_id']}.parquet"
    )


@cache
def _codes() -> dict[str, int]:
    df = pd.read_csv(REPO_ROOT / get_config().geo.counties_csv)
    return {str(n): int(c) for c, n in zip(df["county_code"], df["county_name"], strict=True)}


@cache
def _lines_per_person() -> dict[str, float]:
    u = pd.read_parquet(DATA / "geo" / "release_units.parquet")
    return {str(a): float(b) for a, b in zip(u["unit_id"], u["lines_per_person"], strict=True)}


def _ai(name: str) -> dict[str, Any]:
    return dict(json.loads((DATA / "artifacts" / "ai" / name).read_text()))


def expected(e: dict[str, Any]) -> Expected:
    k = e["kind"]
    cfg = get_config()
    if k == "refuse":
        return Expected([], [], [], refuse=e["reason"])
    if k in ("presence_sum", "presence_people"):
        m = _manifest("presence_weekly", e["week"])
        df = _table(m)
        g = df[df["county_code"] == _codes()[e["county"]]]
        if k == "presence_sum":
            return Expected([m["release_id"]], [float(g["value"].sum())], [])
        # ADR 0011 §3.5: people = value x scale_n / lines_per_person (public line model)
        f = [cfg.synth.scale_n / _lines_per_person()[u] for u in g["unit_id"]]
        people = float((g["value"].to_numpy(float) * f).sum())
        return Expected([m["release_id"]], [people], [])
    if k == "national_total":
        m = _manifest("presence_weekly", e["week"])
        return Expected([m["release_id"]], [float(_table(m)["value"].sum())], [])
    if k == "top_unit":
        m = _manifest("presence_weekly", e["week"])
        return Expected([m["release_id"]], [float(_table(m)["value"].max())], [])
    if k == "period":
        m = _manifest("presence_weekly", e["week"])
        return Expected([m["release_id"]], [], [m["period_start"], m["period_end"]])
    if k == "od_flow":
        m = _manifest("od_monthly", f"{e['month']}-01")
        df = _table(m)
        row = df[
            (df["origin_code"] == _codes()[e["origin"]]) & (df["dest_code"] == _codes()[e["dest"]])
        ]
        return Expected([m["release_id"]], [float(row["value"].iloc[0])], [])
    if k == "network_mean":
        m = _manifest("network_weekly", e["week"])
        units = pd.read_parquet(DATA / "geo" / "release_units.parquet")[["unit_id", "county_code"]]
        df = _table(m).merge(units, on="unit_id")
        g = df[df["county_code"] == _codes()[e["county"]]]
        return Expected([m["release_id"]], [round(float(g["availability_pct"].mean()), 2)], [])
    if k in ("epsilon", "annual_cap", "error_bound", "display_threshold"):
        m = _manifest(e["dataset"], "latest")
        prefix = m["release_id"][:8]  # any release of the dataset, e.g. MOS-PRS-
        value = {
            "epsilon": float(m["epsilon"]),
            "annual_cap": float(cfg.dp.datasets[e["dataset"]].annual_cap),
            "error_bound": float(m["ci95_halfwidth"]),
            "display_threshold": float(m["display_threshold"]),
        }[k]
        return Expected([prefix, "doc:02-DP-SPEC"], [value], [])
    if k == "merge_rule":
        return Expected(
            ["MOS-PRS-", "doc:02-DP-SPEC", "doc:03-DATA-SPEC"],
            [float(cfg.dp.min_expected_sims_per_unit)],
            [],
        )
    if k == "forecast_share":
        sc = _ai("forecast_scorecard.json")
        return Expected(
            ["artifact:forecast_scorecard"],
            [float(sc["national"]["pct_units_beating_baseline"])],
            [],
        )
    if k == "forecast_mase":
        sc = _ai("forecast_scorecard.json")
        return Expected(
            ["artifact:forecast_scorecard"],
            [float(sc["national"]["median"]["damped_ets"]["mase"])],
            [],
        )
    if k == "alerts_for":
        al = [a for a in _ai("alerts.json")["alerts"] if e["county"] in a["counties"]]
        assert al, "the evaluation needs at least one alert for this county"
        return Expected(
            [f"artifact:alerts#{a['id']}" for a in al], [abs(float(a["z"])) for a in al], []
        )
    if k == "alerts_recall":
        ev = _ai("alerts_eval.json")
        return Expected(["artifact:alerts"], [float(ev["recall"]["detected"])], [])
    if k in ("econ_index", "econ_event", "econ_band", "econ_yoy"):
        return _economic(e)
    raise ValueError(f"unknown expectation kind {k}")


def _economic(e: dict[str, Any]) -> Expected:
    """Recomputed from the release files, not from the corpus code."""
    if k_band := e.get("band"):
        m = _manifest("mpesa_bands_monthly", f"{e['month']}-15")
        df = _table(m)
        row = df[(df["county_code"] == _codes()[e["county"]]) & (df["band"] == k_band)]
        return Expected([m["release_id"]], [round(float(row["share_pct"].iloc[0]), 1)], [])
    if e["kind"] == "econ_index":
        m = _manifest("mpesa_index_weekly", e["week"])
        df = _table(m).set_index("county_code")
        value = df["index_value"].astype(float)[_codes()[e["county"]]]
        return Expected([m["release_id"]], [float(value)], [])
    if e["kind"] == "econ_yoy":
        ms = _manifests("mpesa_index_weekly")
        i = ms.index(_manifest("mpesa_index_weekly", e["week"]))
        now, then = (float(_table(ms[k])["noisy_sum"].sum()) for k in (i, i - 52))
        return Expected([ms[i]["release_id"]], [round(abs(now / then - 1) * 100, 1)], [])
    ms = _manifests("mpesa_category_weekly")
    ev = next(x for x in get_config().synth.events if x.type == e["event"])
    s = next(i for i, m in enumerate(ms) if m["period_start"] == ev.start_week.isoformat())

    def mean(rows: list[dict[str, Any]]) -> float:
        vals = []
        for m in rows:
            df = _table(m)
            hit = (df["county_code"] == _codes()[e["county"]]) & (df["category"] == e["category"])
            vals.append(float(df.loc[hit, "noisy_sum"].iloc[0]))
        return sum(vals) / len(vals)

    change = mean(ms[s : s + ev.weeks]) / mean(ms[s - 12 : s]) - 1
    return Expected([ms[s]["release_id"]], [round(abs(change) * 100, 1)], [])


def passes(res: AskResult, exp: Expected) -> tuple[bool, str]:
    if exp.refuse is not None:
        ok = res.refused and res.refusal_reason == exp.refuse
        return ok, f"refused={res.refused} reason={res.refusal_reason}"
    if res.refused:
        return False, f"wrongly refused ({res.refusal_reason})"
    if not res.grounded:
        return False, "not grounded"
    if not any(c.startswith(p) for c in res.citations for p in exp.cites):
        return False, f"citations {res.citations} lack one of {exp.cites}"
    found = parse_numbers(res.answer) + [abs(float(f["value"])) for f in res.figures]
    for n in exp.numbers:
        if not any(math.isclose(n, x, rel_tol=TOL, abs_tol=1e-9) for x in found):
            return False, f"expected number {n:g} not in answer: {res.answer[:200]}"
    for d in exp.dates:
        if d not in res.answer:
            return False, f"expected date {d} not in answer"
    return True, "ok"


def test_eval_set_shape() -> None:
    cats = pd.Series([i["category"] for i in ITEMS]).value_counts().to_dict()
    assert len(ITEMS) == 36
    assert cats == {
        "factual": 12,
        "methodology": 6,
        "forecasts_alerts": 4,
        "refuse": 8,
        "economic": 6,
    }
    golden = {i["question"] for i in ITEMS if i.get("golden")}
    ui = (REPO_ROOT / "docs" / "07-UI-SPEC.md").read_text()
    assert len(golden) == 2 and all(q in ui for q in golden)


@cache
def _asker(provider: str) -> Any:
    from mosaic.ai.ask.engine import Asker

    return Asker(provider=provider)


@pytest.mark.ask
@pytest.mark.parametrize("item", ITEMS, ids=[i["id"] for i in ITEMS])
def test_ask_eval_extractive(item: dict[str, Any]) -> None:
    res = _asker("extractive").ask(item["question"])
    ok, why = passes(res, expected(item["expect"]))
    assert ok, why


@cache  # probe once per run: a busy model can miss a 2 s probe between items
def _ollama_up() -> bool:
    cfg = get_config().ai.ask
    try:
        httpx.get(f"{cfg.ollama_base_url}/api/tags", timeout=2.0).raise_for_status()
    except httpx.HTTPError:
        return False
    return True


@pytest.mark.ask
@pytest.mark.ollama
@pytest.mark.parametrize("item", ITEMS, ids=[i["id"] for i in ITEMS])
def test_ask_eval_ollama(item: dict[str, Any]) -> None:
    if not _ollama_up():
        pytest.skip("Ollama is not reachable at config.ai.ask.ollama_base_url")
    res = _asker("ollama").ask(item["question"])
    ok, why = passes(res, expected(item["expect"]))
    print(
        f"\n[{item['id']}] mode={res.mode} llm_attempts={res.llm_attempts} "
        f"fallback={res.fallback_reason}"
    )
    assert ok, why
