"""Privacy red-team (02 §9). SYNTHETIC data only. Run: `uv run python scripts/redteam.py`.

This script plays the motivated intruder. It may read data/raw_synthetic because it acts as
the attacker's "oracle" (all-but-one knowledge); it is not part of the package and nothing
in mosaic/ imports it. OpenDP noise is not seedable, so numbers move slightly between runs.

Outputs: docs/evidence/redteam.json and docs/img/redteam-differencing.svg.
"""

from __future__ import annotations

import importlib
import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from sklearn.metrics import roc_auc_score, roc_curve

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mosaic.config import get_config  # noqa: E402
from mosaic.dp import bound_contributions, make_count_release  # noqa: E402

RAW = ROOT / "data" / "raw_synthetic"
GEO = ROOT / "data" / "geo"
RELEASES = ROOT / "data" / "releases"
OUT_JSON = ROOT / "docs" / "evidence" / "redteam.json"
OUT_SVG = ROOT / "docs" / "img" / "redteam-differencing.svg"


# --- helpers ------------------------------------------------------------------------------


def dlaplace_pmf(k: np.ndarray[Any, Any], scale: float) -> np.ndarray[Any, Any]:
    """Discrete Laplace pmf used by OpenDP for integer counts: P(k) ∝ exp(-|k| / scale)."""
    a = math.exp(-1.0 / scale)
    return (1 - a) / (1 + a) * np.exp(-np.abs(k) / scale)


def auc_with_ci(
    pos: np.ndarray[Any, Any], neg: np.ndarray[Any, Any], n_boot: int
) -> dict[str, float]:
    y = np.r_[np.ones(len(pos)), np.zeros(len(neg))]
    s = np.r_[pos, neg].astype(float)
    auc = float(roc_auc_score(y, s))
    fpr, tpr, _ = roc_curve(y, s)
    rng = np.random.default_rng(get_config().seed + 9001)  # bootstrap only; noise is OpenDP's
    boots = []
    for _ in range(n_boot):
        p = rng.choice(pos, len(pos))
        n = rng.choice(neg, len(neg))
        boots.append(roc_auc_score(y, np.r_[p, n].astype(float)))
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return {
        "auc": round(auc, 4),
        "ci95_low": round(float(lo), 4),
        "ci95_high": round(float(hi), 4),
        "advantage": round(float(np.max(tpr - fpr)), 4),
    }


def dp_bounds(eps: float) -> dict[str, float]:
    """Best possible attack against any eps-DP mechanism (ROC envelope)."""
    f = np.linspace(0, 1, 200_001)
    tpr = np.minimum(np.minimum(math.exp(eps) * f, 1 - math.exp(-eps) * (1 - f)), 1.0)
    return {
        "epsilon": eps,
        "max_auc": round(float(np.trapezoid(tpr, f)), 4),
        "max_advantage": round((math.exp(eps) - 1) / (math.exp(eps) + 1), 4),
        "loose_advantage_bound_e_eps_minus_1": round(math.exp(eps) - 1, 4),
    }


def exact_auc(scale: float, shift: int = 1) -> float:
    """AUC of the optimal attacker for this exact mechanism: P(X+shift > Y) + ½P(=)."""
    k = np.arange(-400, 401)
    p = dlaplace_pmf(k, scale)
    cdf = np.cumsum(p)
    # P(Y < x) for x = k + shift, and P(Y = x)
    lt = np.interp(k + shift - 1, k, cdf, left=0, right=1)
    eq = np.interp(k + shift, k, p, left=0, right=0)
    return float(np.sum(p * (lt + 0.5 * eq)))


# --- 1 + 2: differencing and membership inference -----------------------------------------


def differencing(cfg: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    rt = cfg.dp.redteam
    ds = cfg.dp.datasets["presence_weekly"]
    units = pd.read_parquet(GEO / "units.parquet")
    runits = pd.read_parquet(GEO / "release_units.parquet")
    drought = next(e for e in cfg.synth.events if e.type == "drought")
    week = (drought.start_week - cfg.synth.history_start_monday).days // 7
    week += cfg.synth.dynamics.drought_ramp_weeks - 1
    county = drought.counties[0]
    code = int(units.loc[units["county_name"] == county, "county_code"].iloc[0])

    unit_of = units.set_index("adm2_id")["release_unit_id"]
    table = pq.read_table(
        RAW / "weekly_presence_truth.parquet", filters=[("week", "=", week)]
    ).to_pandas()
    table = table.dropna(subset=["unit_id"])
    table = bound_contributions(table, "sim_idx", ds.contributions)
    table["label"] = unit_of.reindex(table["unit_id"].astype(int)).to_numpy()
    cats = runits.loc[runits["county_code"] == code, "unit_id"].tolist()
    toy = table[table["label"].isin(cats)].sort_values("sim_idx")

    # target: the lowest sim_idx in the county's largest unit (deterministic choice)
    big = toy["label"].value_counts().idxmax()
    target = int(toy.loc[toy["label"] == big, "sim_idx"].min())
    d_in = toy["label"].tolist()
    d_out = toy.loc[toy["sim_idx"] != target, "label"].tolist()
    truth_in = pd.Series(d_in).value_counts().reindex(cats, fill_value=0).to_numpy()
    truth_out = pd.Series(d_out).value_counts().reindex(cats, fill_value=0).to_numpy()
    k = cats.index(big)

    rel = make_count_release(cats, ds.contributions, ds.epsilon)
    n = rt.differencing_trials
    noisy_in = np.array([rel.release(d_in) for _ in range(n)])
    noisy_out = np.array([rel.release(d_out) for _ in range(n)])

    # attacker knows every SIM except the target: subtract the all-but-one count
    score_in = noisy_in[:, k] - truth_out[k]
    score_out = noisy_out[:, k] - truth_out[k]

    # agreement with the theoretical discrete Laplace
    grid = np.arange(-40, 41)
    emp = np.array([(score_out == g).mean() for g in grid])
    theo = dlaplace_pmf(grid, rel.scale)
    a = math.exp(-1 / rel.scale)
    theo_std = math.sqrt(2 * a) / (1 - a)
    emp_in = np.array([(score_in == g).mean() for g in grid])
    ok = (emp * n >= 300) & (emp_in * n >= 300)
    log_ratio = np.log(emp_in[ok] / emp[ok])
    theo_ratio = (np.abs(grid[ok]) - np.abs(grid[ok] - 1)) / rel.scale
    se = np.sqrt(1 / (emp_in[ok] * n) + 1 / (emp[ok] * n))  # delta-method sampling error

    # per-category noise from the same releases, pooled for the composed (one-year) attack
    noise = np.r_[(noisy_in - truth_in).ravel(), (noisy_out - truth_out).ravel()]
    rng = np.random.default_rng(cfg.seed + 9002)
    noise = rng.permutation(noise)
    w = rt.composed_weeks
    pooled_emp = np.array([(noise == g).mean() for g in grid])
    mid = len(noise) // 2
    pooled_in, pooled_out = noise[:mid] + 1, noise[mid : 2 * mid]
    half = len(noise) // 2 // w * w
    comp_in = noise[:half].reshape(-1, w).sum(axis=1) + w  # target present in every week
    comp_out = noise[half : 2 * half].reshape(-1, w).sum(axis=1)

    result = {
        "release_dataset": "presence_weekly",
        "week_index": week,
        "county": county,
        "unit_id": big,
        "categories": len(cats),
        "toy_records": len(d_in),
        "epsilon_per_release": ds.epsilon,
        "noise_scale": rel.scale,
        "trials_per_dataset": n,
        "empirical_std_out": round(float(score_out.std()), 3),
        "theoretical_std": round(theo_std, 3),
        "empirical_mean_in": round(float(score_in.mean()), 3),
        "empirical_mean_out": round(float(score_out.mean()), 3),
        "total_variation_vs_theory": round(float(0.5 * np.abs(emp - theo).sum()), 4),
        "pooled_noise_draws": len(noise),
        "pooled_std": round(float(noise.std()), 3),
        "pooled_total_variation_vs_theory": round(float(0.5 * np.abs(pooled_emp - theo).sum()), 4),
        "max_abs_log_ratio_in_vs_out": round(float(np.abs(log_ratio).max()), 4),
        "theoretical_max_abs_log_ratio": ds.epsilon,
        "max_abs_z_vs_theory": round(float(np.abs((log_ratio - theo_ratio) / se).max()), 2),
        "bins_used_for_ratio": int(ok.sum()),
    }
    single = auc_with_ci(score_in, score_out, rt.bootstrap_resamples)
    composed = auc_with_ci(comp_in, comp_out, rt.bootstrap_resamples)
    pooled = auc_with_ci(pooled_in, pooled_out, rt.bootstrap_resamples // 10)
    mia = {
        "single_release": single
        | {
            "exact_optimal_auc_this_mechanism": round(exact_auc(rel.scale), 4),
            "dp_bound": dp_bounds(ds.epsilon),
        },
        "single_release_pooled": pooled
        | {
            "samples_per_class": mid,
            "note": "every category's noise from the same releases, target shift +1",
        },
        "one_year_composed": composed
        | {
            "weeks": w,
            "samples_per_class": len(comp_in),
            "dp_bound": dp_bounds(ds.epsilon * w),
        },
        "attacker": "all-but-one knowledge; score = released count - known count of the others",
    }
    plot = {"grid": grid, "emp_in": emp_in, "emp_out": emp, "theo": theo, "scale": rel.scale}
    return {"differencing": result, "membership_inference": mia}, plot


# --- 3: small cells -----------------------------------------------------------------------


def small_cells(cfg: Any) -> dict[str, Any]:
    runits = pd.read_parquet(GEO / "release_units.parquet")
    threshold = cfg.dp.min_expected_sims_per_unit
    published: set[str] = set()
    shown_lt = cells = 0
    for p in sorted((RELEASES / "presence_weekly").glob("*.parquet")):
        df = pd.read_parquet(p, columns=["unit_id", "display_value"])
        published |= set(df["unit_id"])
        cells += len(df)
        shown_lt += int((df["display_value"] == f"<{cfg.dp.display_threshold}").sum())
    exp = runits.set_index("unit_id")["expected_sims"]
    below = sorted(u for u in published if exp.get(u, 0) < threshold)
    return {
        "threshold_expected_sims": threshold,
        "published_units": len(published),
        "min_expected_sims": round(float(exp[list(published)].min()), 1),
        "units_below_threshold": below,
        "unknown_units": sorted(published - set(exp.index)),
        "presence_cells": cells,
        "cells_displayed_below_threshold": shown_lt,
        "pass": not below and published <= set(exp.index),
    }


# --- 4: API surface -----------------------------------------------------------------------

API_CHECKS = [
    "no endpoint accepts epsilon, seed, noise, scale, refresh, rerun or a free-form query",
    "every data endpoint reads a committed release or artefact file; nothing calls mosaic.dp",
    "the same request returns byte-identical values (no fresh noise per call)",
    "every M-PESA response carries the ADR 0012 notice and lag, at county level and nothing finer",
    "twin scenarios read DP-derived artefacts only (no raw path reachable)",
]
FORBIDDEN_PARAMS = {"epsilon", "eps", "seed", "noise", "scale", "refresh", "rerun", "query", "sql"}


# The only routes that take a body: a question for retrieval-only Ask, and a twin scenario (05, 06).
BODY_ROUTES = {"/api/v1/ai/ask", "/api/v1/twin/{county_code}/scenario"}


def _body_fields(node: Any, schemas: dict[str, Any], seen: set[str]) -> set[str]:
    """Every property name reachable from a request body schema."""
    if isinstance(node, list):
        return set().union(*(_body_fields(n, schemas, seen) for n in node)) if node else set()
    if not isinstance(node, dict):
        return set()
    out = {k.lower() for k in node.get("properties", {})}
    ref = str(node.get("$ref", "")).rpartition("/")[2]
    if ref and ref not in seen:
        seen.add(ref)
        out |= _body_fields(schemas[ref], schemas, seen)
    for value in node.values():
        out |= _body_fields(value, schemas, seen)
    return out


def api_surface() -> dict[str, Any]:
    """Automatic part of 02 §9.4, from the generated OpenAPI spec (FastAPI >= 0.137 keeps a
    route tree, so walking app.routes is not reliable) plus a repeat-request check."""
    try:
        main = importlib.import_module("mosaic.api.main")
    except ModuleNotFoundError:
        return {"status": "pending: API not built yet (re-run after P09)", "checks": API_CHECKS}
    from fastapi.testclient import TestClient

    client = TestClient(main.app)
    spec = client.get("/api/v1/openapi.json").json()
    routes = []
    for path, ops in sorted(spec["paths"].items()):
        for method, op in ops.items():
            params = [p["name"] for p in op.get("parameters", [])]
            body = "requestBody" in op
            fields = _body_fields(op.get("requestBody", {}), spec["components"]["schemas"], set())
            bad = sorted(({x.lower() for x in params} | fields) & FORBIDDEN_PARAMS)
            routes.append(
                {
                    "method": method.upper(),
                    "path": path,
                    "params": params,
                    "body": body,
                    "forbidden": bad,
                }
            )
    week = {"week": "2025-08-04"}
    a = client.get("/api/v1/presence", params=week).json()["rows"]
    b = client.get("/api/v1/presence", params=week).json()["rows"]
    paths = ("mpesa", "mpesa/categories", "mpesa/value-bands", "mpesa/forecast")
    mpesa = [client.get(f"/api/v1/{p}").json() for p in paths]
    eco = importlib.import_module("mosaic.config").get_config().economic
    mpesa_ok = all(m["notice"] == eco.notice and m["lag_weeks"] == 4 for m in mpesa) and not any(
        "unit_id" in json.dumps(m) for m in mpesa
    )
    no_noise_imports = not any(
        "mosaic.dp" in src.read_text(encoding="utf-8")
        or "mosaic.releases" in src.read_text(encoding="utf-8")
        for src in (ROOT / "mosaic" / "api").rglob("*.py")
    )
    results = {
        API_CHECKS[0]: not any(r["forbidden"] for r in routes)
        and {r["path"] for r in routes if r["body"]} <= BODY_ROUTES,
        API_CHECKS[1]: no_noise_imports,
        API_CHECKS[2]: a == b,
        API_CHECKS[3]: mpesa_ok,
        API_CHECKS[4]: "pending: twin endpoints arrive with V3",
    }
    return {
        "status": "checked",
        "routes": routes,
        "results": results,
        "pass": all(v is True for k, v in results.items() if k != API_CHECKS[4]),
    }


# --- figure (static SVG, no plotting dependency) ------------------------------------------


def svg(plot: dict[str, Any]) -> str:
    grid, e_in, e_out, theo = plot["grid"], plot["emp_in"], plot["emp_out"], plot["theo"]
    sel = (grid >= -15) & (grid <= 15)
    grid, e_in, e_out, theo = grid[sel], e_in[sel], e_out[sel], theo[sel]
    theo_in = dlaplace_pmf(grid - 1, plot["scale"])
    W, H, L, R, T, B = 760, 420, 56, 16, 72, 48
    pw, ph = W - L - R, H - T - B
    ymax = math.ceil(max(e_in.max(), e_out.max(), theo.max()) * 50 + 0.5) / 50
    step = pw / len(grid)
    bw = (step - 2) / 2  # two bars per bin with a 2px surface gap

    def x(i: int) -> float:
        return L + i * step

    def y(v: float) -> float:
        return T + ph - v / ymax * ph

    ink, ink2, grid_c = "#191919", "#666666", "#e6e6e6"
    c_in, c_out = "#257de0", "#f47230"
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" '
        f'height="{H}" font-family="system-ui, sans-serif" font-size="12">',
        f'<rect width="{W}" height="{H}" fill="#ffffff"/>',
        f'<text x="{L}" y="20" fill="{ink}" font-size="14" font-weight="600">'
        "Released count minus the attacker\u2019s known count (SYNTHETIC)</text>",
    ]
    lx: float = L
    for label, col, dash in [
        ("Target in (D)", c_in, None),
        ("Target out (D\u2032)", c_out, None),
        ("Theory, out", ink, None),
        ("Theory, in", ink, "4 3"),
    ]:
        if dash is None and col != ink:
            out.append(f'<rect x="{lx}" y="39" width="10" height="10" rx="2" fill="{col}"/>')
        else:
            d = f' stroke-dasharray="{dash}"' if dash else ""
            out.append(
                f'<line x1="{lx}" y1="44" x2="{lx + 14}" y2="44" stroke="{col}" '
                f'stroke-width="2"{d}/>'
            )
        out.append(f'<text x="{lx + 18}" y="48" fill="{ink2}">{label}</text>')
        lx = lx + 18 + 7.2 * len(label) + 22
    for v in np.arange(0, ymax + 1e-9, 0.02):
        out.append(
            f'<line x1="{L}" x2="{W - R}" y1="{y(v):.1f}" y2="{y(v):.1f}" '
            f'stroke="{grid_c}" stroke-width="1"/>'
        )
        out.append(
            f'<text x="{L - 6}" y="{y(v) + 4:.1f}" fill="{ink2}" text-anchor="end">{v:.2f}</text>'
        )
    for i, g in enumerate(grid):
        for j, (val, col, name) in enumerate([(e_in[i], c_in, "in"), (e_out[i], c_out, "out")]):
            h = max(0.0, y(0) - y(val))
            bx = x(i) + 1 + j * (bw + 0)
            r = min(2.0, h / 2)
            out.append(
                f'<rect x="{bx:.1f}" y="{y(val):.1f}" width="{bw - 1:.1f}" height="{h:.1f}" '
                f'rx="{r:.1f}" fill="{col}"><title>{g:+d}, target {name}: '
                f"{val:.4f}</title></rect>"
            )
        if g % 5 == 0:
            out.append(
                f'<text x="{x(i) + step / 2:.1f}" y="{T + ph + 16}" fill="{ink2}" '
                f'text-anchor="middle">{g:+d}</text>'
            )
    for series, dash in [(theo, ""), (theo_in, ' stroke-dasharray="4 3"')]:
        pts = " ".join(f"{x(i) + step / 2:.1f},{y(v):.1f}" for i, v in enumerate(series))
        out.append(f'<polyline points="{pts}" fill="none" stroke="{ink}" stroke-width="2"{dash}/>')
    out.append(f'<line x1="{L}" x2="{W - R}" y1="{y(0)}" y2="{y(0)}" stroke="{ink2}"/>')
    out.append(
        f'<text x="{L + pw / 2}" y="{H - 8}" fill="{ink2}" text-anchor="middle">'
        "difference (count)</text>"
    )
    out.append(
        f'<text x="14" y="{T + ph / 2}" fill="{ink2}" text-anchor="middle" '
        f'transform="rotate(-90 14 {T + ph / 2})">share of trials</text>'
    )
    out.append("</svg>")
    return "\n".join(out) + "\n"


def main() -> int:
    cfg = get_config()
    if "--api-only" in sys.argv:  # refresh only the API section of the committed report
        report = json.loads(OUT_JSON.read_text(encoding="utf-8"))
        report["api_surface"] = api_surface()
        OUT_JSON.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
        print(json.dumps(report["api_surface"], indent=1))
        return 0 if report["api_surface"].get("pass") else 1
    if not (RAW / "weekly_presence_truth.parquet").exists():
        print("raw synthetic world not built: run `make synth` first")
        return 1
    attacks, plot = differencing(cfg)
    report = {
        "synthetic": True,
        **attacks,
        "small_cells": small_cells(cfg),
        "api_surface": api_surface(),
    }
    OUT_JSON.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    OUT_SVG.write_text(svg(plot), encoding="utf-8")
    print(json.dumps(report, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
