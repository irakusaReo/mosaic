"""Economic side of the twin (05 §1b, §3, §5, ADR 0012): elasticities, activity rates, projection
and the leave-one-county-out back-test. Runtime-safe: numpy and pandas only.

Everything is estimated from the published M-PESA releases. The injected events come from public
config (dates and counties only); no value of the synthetic raw world is ever read here.

Elasticity: an event study with difference-in-differences. For every affected county, the log of
its weekly sum minus its own mean over the weeks before the event, minus the median of the same
quantity over the unaffected counties. A projection for one county draws

    log change(week) = severity * (mean path(week) + T * spread * shape(week)) + weekly noise

where T is a Student t draw shared by all categories (one county responds more or less strongly
than another; ASSUMPTION), spread is the between-county standard deviation widened by
sqrt(1 + 1/n) for a new county, and weekly noise is the county's own week-to-week residual in
the releases, which includes the DP noise.
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
import pandas as pd

from mosaic.calibration import inputs
from mosaic.calibration.economy import CATEGORY, INDEX, CountySeries, load_series
from mosaic.config import SynthEvent, get_config

Array = npt.NDArray[np.float64]
OUT_DIR = inputs.DATA / "artifacts" / "twin"
ELASTICITIES, BACKTEST = "econ_elasticities.json", "econ_backtest.json"
SHOCK_EVENT = {
    "drought": "drought",
    "flood": "flood",
    "price_supply": "price_shock",
    "event": "surge",
}
SITE_KEYS = {  # which transactions matter for a site type (05 §3)
    "clinic": ["total"],
    "school": ["total"],
    "depot": ["total"],
    "tower": ["total"],
    "retail_outlet": ["merchant"],
    "agent_outlet": ["cash_in", "cash_out"],
}
LABEL = "Scenario, not prediction"


# --- event study --------------------------------------------------------------------------


def mpesa_events() -> dict[str, SynthEvent]:
    """The injected events with an M-PESA effect, one per type (public config)."""
    return {e.type: e for e in get_config().synth.events if e.type in SHOCK_EVENT.values()}


def log_panel(total: CountySeries, cats: CountySeries) -> Array:
    """(weeks, counties, 1 + categories) log noisy sums: total first."""
    if total.periods != cats.periods or total.codes != cats.codes:
        raise ValueError("the index and category releases cover different weeks or counties")
    return np.log(np.maximum(np.concatenate([total.sums, cats.sums], axis=2), 1.0))


def keys_of(cats: CountySeries) -> list[str]:
    return ["total", *cats.keys]


def _affected_mask(weeks: list[dt.date], codes: list[int], by_name: dict[str, int]) -> Array:
    """1 where a county is inside, or recovering from, any M-PESA event."""
    rec = get_config().economic.twin.recovery_weeks
    mask = np.zeros((len(weeks), len(codes)))
    for ev in mpesa_events().values():
        end = ev.start_week + dt.timedelta(weeks=ev.weeks + rec[ev.type])
        rows = [ev.start_week <= w < end for w in weeks]
        for name in ev.counties:
            mask[rows, codes.index(by_name[name])] = 1
    return mask


def event_effects(
    x: Array, weeks: list[dt.date], codes: list[int], by_name: dict[str, int], ev: SynthEvent
) -> tuple[Array, Array, Array]:
    """(on, recovery, noise): log effects per affected county, and its pre-event weekly residual.

    on: (counties, event weeks, keys); recovery: (counties, recovery weeks, keys);
    noise: (all counties, keys) standard deviation before the event.
    """
    cfg = get_config()
    pre_n, rec_n = cfg.twin.baseline_weeks, cfg.economic.twin.recovery_weeks[ev.type]
    s = weeks.index(ev.start_week)
    if s < pre_n:
        raise ValueError(f"fewer than {pre_n} published weeks before the {ev.type}")
    own = [codes.index(by_name[n]) for n in ev.counties]
    window = slice(s - pre_n, min(s + ev.weeks + rec_n, len(weeks)))
    touched = _affected_mask(weeks, codes, by_name)[window].any(axis=0)
    controls = [i for i in range(len(codes)) if not touched[i]]
    level = x[window] - x[s - pre_n : s].mean(axis=0)
    did = level - np.median(level[:, controls], axis=1, keepdims=True)
    noise = did[:pre_n].std(axis=0, ddof=1)
    on = did[pre_n : pre_n + ev.weeks][:, own].transpose(1, 0, 2)
    rec = did[pre_n + ev.weeks :][:, own].transpose(1, 0, 2)
    return on, rec, noise


def summarise(on: Array, rec: Array) -> dict[str, Any]:
    """Mean path and between-county spread. The spread is NaN when only one county was hit."""
    n = on.shape[0]
    per_county = on.mean(axis=1)  # (counties, keys)
    spread = per_county.std(axis=0, ddof=1) if n > 1 else np.full(on.shape[2], np.nan)
    return {"n": n, "on": on.mean(axis=0), "recovery": rec.mean(axis=0), "spread": spread}


def path_for(est: dict[str, Any], duration: int, horizon: int) -> tuple[Array, Array]:
    """(mean log path, shape) over the horizon, (weeks, keys) and (weeks,).

    A shock longer than the event holds the last level; a shorter one recovers from the level it
    reached. Shape is the size of the total-index effect against its event mean, at most 1.
    """
    on, rec = np.asarray(est["on"]), np.asarray(est["recovery"])
    path = np.zeros((horizon, on.shape[1]))
    for w in range(min(duration, horizon)):
        path[w] = on[min(w, len(on) - 1)]
    last = on[min(duration, len(on)) - 1]
    end = on[-1]
    for r in range(len(rec)):
        if duration + r < horizon:
            left = np.clip(np.divide(rec[r], end, out=np.zeros_like(end), where=end != 0), 0, 1)
            path[duration + r] = last * left
    mean_total = abs(float(on[:, 0].mean()))
    shape = np.clip(np.abs(path[:, 0]) / mean_total, 0, 1) if mean_total > 0 else np.zeros(horizon)
    return path, shape


def draw_log_change(
    est: dict[str, Any],
    noise: Array,
    severity: float,
    duration: int,
    horizon: int,
    rng: np.random.Generator,
) -> Array:
    """(draws, weeks, keys) of the log change against the county's baseline."""
    k = get_config().economic.twin.draws
    path, shape = path_for(est, duration, horizon)
    n = int(est["spread_n"])
    t = rng.standard_t(n - 1, size=k)
    wide = np.asarray(est["spread"]) * np.sqrt(1 + 1 / n)
    sign = np.where(np.asarray(est["on"]).mean(axis=0) < 0, -1.0, 1.0)
    between = t[:, None, None] * shape[None, :, None] * (wide * sign)[None, None, :]
    weekly = rng.normal(size=(k, horizon, len(noise))) * noise
    out: Array = severity * (path[None] + between) + weekly
    return out


def bands(values: Array, digits: int = 1) -> dict[str, float]:
    p5, p50, p95 = np.percentile(values, [5, 50, 95])
    return {
        "p5": round(float(p5), digits),
        "p50": round(float(p50), digits),
        "p95": round(float(p95), digits),
    }


# --- estimates ----------------------------------------------------------------------------


def estimate(
    x: Array, weeks: list[dt.date], codes: list[int], by_name: dict[str, int]
) -> dict[str, dict[str, Any]]:
    """Elasticity estimates per event type. One-county events borrow the drought's spread."""
    out: dict[str, dict[str, Any]] = {}
    for kind, ev in mpesa_events().items():
        on, rec, _ = event_effects(x, weeks, codes, by_name, ev)
        out[kind] = summarise(on, rec) | {"event": ev}
    for est in out.values():
        own = est["n"] > 1
        est["based_on_one_event"] = not own
        est["spread_from"] = est["event"].type if own else "drought"
        est["spread_n"] = est["n"] if own else out["drought"]["n"]
        if not own:
            est["spread"] = out["drought"]["spread"]
    return out


def weekly_noise(x: Array, weeks: list[dt.date], codes: list[int], by: dict[str, int]) -> Array:
    """(counties, keys): week-to-week residual outside events, from first differences."""
    d = np.diff(x, axis=0)
    rel = d - np.median(d, axis=1, keepdims=True)
    mask = _affected_mask(weeks, codes, by)
    clean = (mask[1:] + mask[:-1]) == 0
    out = np.empty(x.shape[1:])
    for c in range(x.shape[1]):
        out[c] = rel[clean[:, c], c].std(axis=0, ddof=1) / np.sqrt(2)
    return out


def activity_rates(
    level: Array, population: Array, urban_share: Array
) -> tuple[Array, Array, Array]:
    """Rural and urban rates per person and key, by least squares over the counties.

    level: weekly transactions (counties, keys). Returns (rural, urban, r2) per key; rates are
    floored at a tenth of the national mean, because an ecological fit can go negative.
    """
    y = level / population[:, None]
    a = np.column_stack([np.ones(len(urban_share)), urban_share])
    coef, *_ = np.linalg.lstsq(a, y, rcond=None)
    fit = a @ coef
    ss = ((y - y.mean(axis=0)) ** 2).sum(axis=0)
    r2 = 1 - ((y - fit) ** 2).sum(axis=0) / np.where(ss > 0, ss, 1)
    floor = 0.1 * level.sum(axis=0) / population.sum()
    return np.maximum(coef[0], floor), np.maximum(coef[0] + coef[1], floor), r2


def _round(a: Array, digits: int = 5) -> Any:
    return np.round(np.asarray(a, float), digits).tolist()


def _write(path: Path, doc: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def _names() -> dict[int, str]:
    c = inputs.load_census()
    return {int(a): str(b) for a, b in zip(c["county_code"], c["county_name"], strict=True)}


def build(
    releases_dir: Path = inputs.RELEASES_DIR,
    ai_dir: Path = inputs.ARTIFACTS_DIR,
    out_dir: Path = OUT_DIR,
) -> dict[str, Any]:
    """Write econ_elasticities.json: elasticities, activity rates and county baselines."""
    cfg = get_config()
    total, cats = load_series(INDEX, releases_dir), load_series(CATEGORY, releases_dir)
    names = _names()
    by_name = {n: c for c, n in names.items()}
    keys, x = keys_of(cats), log_panel(total, cats)
    est = estimate(x, total.periods, total.codes, by_name)
    noise = weekly_noise(x, total.periods, total.codes, by_name)

    cal = json.loads((ai_dir / "calibration.json").read_text(encoding="utf-8"))
    pop = {int(c["county_code"]): float(c["pop_est"]) for c in cal["counties"]}
    units = inputs.load_release_units()
    urban = units["prior_pop_2026"].where(units["urban"], 0.0).groupby(units["county_code"]).sum()
    share = urban / units.groupby("county_code")["prior_pop_2026"].sum()
    n_base = cfg.twin.baseline_weeks
    sums = np.concatenate([total.sums, cats.sums], axis=2)
    level = np.maximum(sums[-n_base:].mean(axis=0), 0) * cfg.synth.scale_n
    base = np.concatenate([total.base, cats.base], axis=1)
    index = sums[-n_base:].mean(axis=0) / base * 100
    p = np.array([pop[c] for c in total.codes])
    rural, urb, r2 = activity_rates(level, p, share.loc[total.codes].to_numpy(float))

    events: dict[str, Any] = {}
    for shock, kind in SHOCK_EVENT.items():
        e = est[kind]
        mean, wide = e["on"].mean(axis=0), e["spread"]
        events[shock] = {
            "event_type": kind,
            "counties": list(e["event"].counties),
            "start_week": e["event"].start_week.isoformat(),
            "weeks": e["event"].weeks,
            "n_counties": e["n"],
            "based_on_one_event": e["based_on_one_event"],
            "spread_from": e["spread_from"],
            "spread_n": e["spread_n"],
            "keys": keys,
            "on": _round(e["on"]),
            "recovery": _round(e["recovery"]),
            "spread": _round(wide),
            "mean_change_pct": {
                k: round(100 * float(np.expm1(mean[i])), 1) for i, k in enumerate(keys)
            },
            "spread_pct_points": {k: round(100 * float(wide[i]), 1) for i, k in enumerate(keys)},
        }
    doc = {
        "meta": {
            "synthetic": True,
            "label": LABEL,
            "release_ids": total.release_ids + cats.release_ids,
            "population_source": "data/artifacts/ai/calibration.json (04 §3 pop_est)",
        },
        "notice": cfg.economic.notice,
        "method": {
            "elasticity": "Event study, difference-in-differences: log weekly sum minus the "
            f"county's own mean over the {n_base} weeks before the event, minus the median of the "
            "same in counties with no M-PESA event. Averaged over the affected counties, by week.",
            "uncertainty": "Between-county spread (Student t, widened for a new county) plus the "
            "county's own week-to-week noise in the releases, which includes the DP noise.",
            "one_event": "The flood and the surge hit one county each, so their spread is "
            "borrowed from the drought.",
            "limits": "Published index, not true volume: each line is clipped to "
            f"{cfg.dp.datasets[INDEX].contributions} transactions a week, so falls look smaller. "
            "Transactions, not shillings.",
        },
        "events": events,
        "activity": {
            "baseline_weeks": [d.isoformat() for d in total.periods[-n_base:]],
            "release_ids": total.release_ids[-n_base:] + cats.release_ids[-n_base:],
            "keys": keys,
            "rates_note": "Weekly clipped transactions per person, rural and urban, by regression "
            "of county rates on urban population share (ASSUMPTION: ecological fit).",
            "rural_rate": _round(rural),
            "urban_rate": _round(urb),
            "r2": _round(r2, 3),
            "counties": {
                str(c): {
                    "county_name": names[c],
                    "population": round(float(p[i]), 1),
                    "weekly_transactions": _round(level[i], 0),
                    "baseline_index": _round(index[i], 2),
                    "weekly_noise": _round(noise[i]),
                }
                for i, c in enumerate(total.codes)
            },
        },
    }
    _write(out_dir / ELASTICITIES, doc)
    return {k: v["mean_change_pct"] for k, v in events.items()}


# --- back-test (05 §5) --------------------------------------------------------------------


def run_backtest(
    releases_dir: Path = inputs.RELEASES_DIR, out_dir: Path = OUT_DIR
) -> dict[str, Any]:
    """Leave one drought county out: elasticities from the other three, baseline from releases
    that end before the drought. Scored once, never tuned."""
    cfg = get_config()
    tw = cfg.economic.twin
    ev = mpesa_events()["drought"]
    total, cats = load_series(INDEX, releases_dir), load_series(CATEGORY, releases_dir)
    before_t = load_series(INDEX, releases_dir, before=ev.start_week)
    before_c = load_series(CATEGORY, releases_dir, before=ev.start_week)
    names = _names()
    by_name = {n: c for c, n in names.items()}
    keys, codes, weeks = keys_of(cats), total.codes, total.periods
    x = log_panel(total, cats)
    past = log_panel(before_t, before_c)
    n_base = cfg.twin.baseline_weeks
    s = weeks.index(ev.start_week)
    noise = weekly_noise(past, before_t.periods, codes, by_name)
    rows: list[dict[str, Any]] = []
    counties = []
    for name in ev.counties:
        i = codes.index(by_name[name])
        others = ev.model_copy(update={"counties": [c for c in ev.counties if c != name]})
        on, rec, _ = event_effects(x, weeks, codes, by_name, others)
        est = summarise(on, rec)
        est["spread_n"] = est["n"]
        rng = np.random.default_rng([cfg.seed + tw.seed_offset, by_name[name]])
        change = np.exp(draw_log_change(est, noise[i], 1.0, ev.weeks, ev.weeks, rng)) * 100
        base = past[-n_base:, i].mean(axis=0)
        seen = np.exp(x[s : s + ev.weeks, i] - base) * 100
        for w in range(ev.weeks):
            for j, key in enumerate(keys):
                b = bands(change[:, w, j], 2)
                o = float(seen[w, j])
                rows.append(
                    {
                        "county_code": by_name[name],
                        "county_name": name,
                        "week": weeks[s + w].isoformat(),
                        "key": key,
                        "observed": round(o, 2),
                        "predicted": b,
                        "inside_band": b["p5"] <= o <= b["p95"],
                    }
                )
    frame = pd.DataFrame(rows)
    frame["err"] = [abs(r["predicted"]["p50"] - r["observed"]) for r in rows]
    frame["err0"] = (frame["observed"] - 100).abs()
    cat = frame[frame["key"] != "total"]
    tot = frame[frame["key"] == "total"]

    def score(f: pd.DataFrame) -> dict[str, float]:
        return {
            "coverage": round(float(f["inside_band"].mean()), 4),
            "mae": round(float(f["err"].mean()), 2),
            "mae_no_shock": round(float(f["err0"].mean()), 2),
            "n": len(f),
        }

    for name in ev.counties:
        counties.append(
            {
                "county_name": name,
                "elasticities_from": [c for c in ev.counties if c != name],
                "categories": score(cat[cat["county_name"] == name]),
                "total": score(tot[tot["county_name"] == name]),
            }
        )
    main = score(cat)
    shortfall = []
    if main["coverage"] < tw.target_coverage:
        shortfall.append(
            f"Band coverage {main['coverage']:.0%} is below the target {tw.target_coverage:.0%}."
        )
    if main["mae"] >= main["mae_no_shock"]:
        shortfall.append("The error is not lower than assuming no shock.")
    doc = {
        "meta": {
            "synthetic": True,
            "release_ids": total.release_ids[: s + ev.weeks] + cats.release_ids[: s + ev.weeks],
        },
        "label": "Economic back-test (synthetic, DP-derived). Method check, not a forecast.",
        "notice": cfg.economic.notice,
        "method": "Leave one county out: for each drought county, elasticities come from the "
        "other three and the baseline and noise from releases that end before the drought. The "
        "economic_shock projection (drought, severity 1) is compared with that county's releases. "
        "Index points, 100 = the county's own mean over the 12 weeks before.",
        "caveat": "All four counties share one synthetic event, so this checks the method, not "
        "real-world skill.",
        "calibration_cutoff": ev.start_week.isoformat(),
        "scored_window": {"start_week": ev.start_week.isoformat(), "weeks": ev.weeks},
        "targets": {"coverage": tw.target_coverage, "mae": "lower than assuming no shock"},
        "categories": main,
        "total": score(tot),
        "met": not shortfall,
        "shortfall": shortfall,
        "counties": counties,
        "rows": rows,
    }
    _write(out_dir / BACKTEST, doc)
    return {k: doc[k] for k in ("categories", "total", "met", "shortfall")}
