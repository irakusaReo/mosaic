"""County twin calibration (05 §1), pipeline-time: `make twin` (stage calibrate).

Inputs are published DP releases (presence, OD), the AI calibration artefact (04 §3), geo files
and config only. No agent corresponds to a real or synthetic SIM: a cohort is `P_c / N_c` people
placed in a release unit with seeded coordinates.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import shapely
from shapely.geometry import shape

from mosaic.calibration import inputs
from mosaic.config import get_config

AI_DIR = inputs.DATA / "artifacts" / "ai"
OUT_DIR = inputs.DATA / "artifacts" / "twin"
EARTH_KM = 6371.0088
TRANSFER_NOTE = (
    "Transfer assumption: this pastoral county is not in the detected drought, so its "
    "drought shares apply the pattern observed in the detected drought counties (hub unit "
    "and other units, relative to baseline), scaled by its pastoral share (share of its "
    "prior population in rural release units)."
)


def n_agents(pop: float) -> int:
    """05 §1.4: N_c = clamp(round(P_c / people_per_agent), min, max)."""
    t = get_config().twin
    return int(
        min(max(round(pop / t.people_per_agent), t.agents_per_county_min), t.agents_per_county_max)
    )


def _haversine_km(
    lon1: np.ndarray, lat1: np.ndarray, lon2: np.ndarray, lat2: np.ndarray
) -> np.ndarray:
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dp, dl = p2 - p1, np.radians(lon2 - lon1)
    a = np.sin(dp / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    out: np.ndarray = 2 * EARTH_KM * np.arcsin(np.sqrt(a))
    return out


def _latest_od(
    releases_dir: Path, before: dt.date | None = None
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """The latest OD month (ending strictly before `before`, when given), SHA-checked."""
    folder = releases_dir / "od_monthly"
    manifests = [
        json.loads(p.read_text(encoding="utf-8")) for p in sorted(folder.glob("*.manifest.json"))
    ]
    if before is not None:
        manifests = [m for m in manifests if dt.date.fromisoformat(m["period_end"]) < before]
    if not manifests:
        raise ValueError(f"no OD release ends before {before}")
    m = manifests[-1]
    path = folder / f"{m['period_start']}__{m['release_id']}.parquet"
    if hashlib.sha256(path.read_bytes()).hexdigest() != m["file_sha256"]:
        raise ValueError(f"SHA-256 of {path.name} does not match its manifest")
    return pd.read_parquet(path, columns=["origin_code", "dest_code", "value"]), m


def _sample_points(geom: Any, n: int, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """n points uniform in lon/lat within the polygon (rejection sampling in its bounding box)."""
    if n == 0:
        return np.empty(0), np.empty(0)
    minx, miny, maxx, maxy = geom.bounds
    xs: list[np.ndarray] = []
    ys: list[np.ndarray] = []
    got = 0
    while got < n:
        x = rng.uniform(minx, maxx, 4 * n)
        y = rng.uniform(miny, maxy, 4 * n)
        ok = shapely.contains_xy(geom, x, y)
        xs.append(x[ok])
        ys.append(y[ok])
        got += int(ok.sum())
    return np.concatenate(xs)[:n], np.concatenate(ys)[:n]


PASTORAL_CLASSIFICATION = "public ASAL classification (assumption), list from config"


def drought_window(ai_dir: Path = AI_DIR) -> dict[str, Any]:
    """Drought window and counties: the P13 detection in alerts.json, else config (fallback).

    The alert(s) are the ones P13's evaluation linked to the drought event. Their weeks and
    counties define the window; the configured window is only a cross-check (they must
    overlap) and the fallback. Only dates and county names come from here: drought VALUES
    always come from DP presence releases.
    """
    ev = next(e for e in get_config().synth.events if e.type == "drought")
    c_start = dt.date.fromisoformat(str(ev.start_week))
    c_end = c_start + dt.timedelta(weeks=int(ev.weeks))  # exclusive
    alerts = json.loads((ai_dir / "alerts.json").read_text(encoding="utf-8"))["alerts"]
    evaluation = json.loads((ai_dir / "alerts_eval.json").read_text(encoding="utf-8"))
    linked: list[str] = next(
        (e["alert_ids"] for e in evaluation["events"] if e["type"] == "drought"), []
    )
    found = [a for a in alerts if a["id"] in set(linked)]
    config = {
        "counties": list(ev.counties),
        "start_week": c_start.isoformat(),
        "window_end": (c_end - dt.timedelta(weeks=1)).isoformat(),
        "weeks": int(ev.weeks),
    }
    if not found:
        return {
            "source": "config_fallback",
            "counties": list(ev.counties),
            "start": c_start,
            "end": c_end,
            "alert_ids": [],
            "config": config,
            "difference": None,
        }
    weeks = sorted({dt.date.fromisoformat(w) for a in found for w in a["weeks"]})
    start, end = weeks[0], weeks[-1] + dt.timedelta(weeks=1)
    if not (start < c_end and c_start < end):
        raise ValueError(
            f"drought alert window {start}..{end} does not overlap config {c_start}..{c_end}"
        )
    counties = sorted({c for a in found for c in a["counties"]})
    difference = {
        "start_weeks_after_config": (start - c_start).days // 7,
        "end_weeks_after_config": (end - c_end).days // 7,
        "length_weeks_alert": (end - start).days // 7,
        "length_weeks_config": int(ev.weeks),
        "config_counties_not_in_alert": sorted(set(ev.counties) - set(counties)),
    }
    return {
        "source": "alerts",
        "counties": counties,
        "start": start,
        "end": end,
        "alert_ids": [a["id"] for a in found],
        "config": config,
        "difference": difference,
    }


def _hub_pattern(base: pd.Series, drought: pd.Series) -> tuple[float, float]:
    """Ratio drought / baseline for the hub (highest baseline unit) and for the other units."""
    hub = str(base.idxmax())
    rest_b = base.drop(hub).sum()
    rest_d = drought.drop(hub).sum()
    return float(drought[hub] / base[hub]), float(rest_d / rest_b) if rest_b > 0 else 1.0


def build(
    releases_dir: Path = inputs.RELEASES_DIR,
    geo_dir: Path = inputs.GEO_DIR,
    ai_dir: Path = AI_DIR,
    out_dir: Path = OUT_DIR,
    before: dt.date | None = None,
    only: set[int] | None = None,
) -> dict[str, Any]:
    """Write one calibration per county to `out_dir`.

    `before` (back-test, 05 §5) keeps only releases whose period ends strictly before that
    date and calibrates no drought distribution (it would need the test window); `only`
    limits the counties written.
    """
    cfg = get_config()
    t = cfg.twin
    panel = inputs.load_presence_panel(releases_dir)
    frame = panel.frame
    weeks = panel.weeks
    if before is not None:
        frame = frame[frame["week"] < before]
        weeks = [w for w in weeks if w < before]
    base_weeks = weeks[-t.baseline_weeks :]
    census = inputs.load_census()
    names = {
        int(c): str(n) for c, n in zip(census["county_code"], census["county_name"], strict=True)
    }
    codes_by_name = {v: k for k, v in names.items()}
    units = inputs.load_release_units(geo_dir).set_index("unit_id")
    calib = json.loads((ai_dir / "calibration.json").read_text(encoding="utf-8"))
    pop = {c["county_code"]: float(c["pop_est"]) for c in calib["counties"]}
    geoms = {
        f["properties"]["unit_id"]: shape(f["geometry"])
        for f in json.loads((geo_dir / "release_units.geojson").read_text(encoding="utf-8"))[
            "features"
        ]
    }
    od, od_manifest = _latest_od(releases_dir, before)
    od_start = dt.date.fromisoformat(od_manifest["period_start"])
    od_end = dt.date.fromisoformat(od_manifest["period_end"])
    od_weeks = ((od_end - od_start).days + 1) / 7

    window = drought_window(ai_dir)
    d_start, d_end = window["start"], window["end"]
    d_codes = {codes_by_name[n] for n in window["counties"]} if before is None else set()
    window_doc = {
        "drought_window_source": window["source"],
        "pastoral_classification": PASTORAL_CLASSIFICATION,
        "drought_window": {
            "start_week": d_start.isoformat(),
            "window_end": (d_end - dt.timedelta(weeks=1)).isoformat(),
            "counties": window["counties"],
            "alert_ids": window["alert_ids"],
            "config": window["config"],
            "difference": window["difference"],
        },
    }
    pastoral = {codes_by_name[n] for n in cfg.synth.pastoral_counties} - d_codes
    if before is not None:
        pastoral = set()  # back-test: no drought information before the event
    in_base = frame["week"].isin(base_weeks)
    in_drought = (frame["week"] >= d_start) & (frame["week"] < d_end)
    base_mean = frame[in_base].groupby("unit_id")["value"].mean().clip(lower=0)
    drought_mean = frame[in_drought].groupby("unit_id")["value"].mean().clip(lower=0)
    base_ids = frame[in_base].drop_duplicates("release_id")["release_id"].tolist()
    drought_ids = frame[in_drought].drop_duplicates("release_id")["release_id"].tolist()

    # the observed drought pattern, averaged over the drought counties (05 §1.2)
    hub_r, rest_r = [], []
    for code in sorted(d_codes):
        d_ids = units.index[units["county_code"] == code]
        h, r = _hub_pattern(base_mean[d_ids], drought_mean[d_ids])
        hub_r.append(h)
        rest_r.append(r)
    pattern = {
        "hub_ratio": round(float(np.mean(hub_r)), 4) if hub_r else 1.0,
        "rest_ratio": round(float(np.mean(rest_r)), 4) if rest_r else 1.0,
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    calibrated_at = dt.datetime.now(dt.UTC).replace(microsecond=0).isoformat()
    summary: dict[str, Any] = {}
    for code in sorted(pop):
        if only is not None and code not in only:
            continue
        rng = np.random.default_rng(cfg.seed + t.seed_offset + code)
        ids = sorted(str(x) for x in units.index[units["county_code"] == code])
        u = units.loc[ids]
        b = base_mean.reindex(ids).fillna(0.0)
        shares = (b / b.sum()).to_numpy()

        # drought distribution (05 §1.2)
        drought_doc: dict[str, Any]
        if code in d_codes:
            d = drought_mean.reindex(ids).fillna(0.0)
            d_shares = (d / d.sum()).to_numpy()
            drought_doc = {"method": "observed", "release_ids": drought_ids}
        elif code in pastoral:
            rural = float(u.loc[~u["urban"], "prior_pop"].sum() / u["prior_pop"].sum())
            hub = int(np.argmax(shares))
            factor = np.full(len(ids), 1 + rural * (pattern["rest_ratio"] - 1))
            factor[hub] = 1 + rural * (pattern["hub_ratio"] - 1)
            raw = shares * factor
            d_shares = raw / raw.sum()
            drought_doc = {
                "method": "transfer_assumption",
                "flag": "ASSUMPTION",
                "pastoral_share": round(rural, 4),
                "pattern": pattern,
                "source_counties": sorted(d_codes),
                "note": TRANSFER_NOTE,
            }
        else:
            d_shares = shares
            drought_doc = {
                "method": "baseline",
                "note": "Not a pastoral county: drought = baseline."
                if before is None
                else f"Back-test calibration before {before}: no drought information.",
            }

        drought_doc = {**drought_doc, **window_doc}

        # agents and cohorts (05 §1.3-4)
        p_c = pop[code]
        n = n_agents(p_c)
        weight = p_c / n
        counts = rng.multinomial(n, shares)
        unit_idx, xs, ys = [], [], []
        for i, uid in enumerate(ids):
            x, y = _sample_points(geoms[uid], int(counts[i]), rng)
            unit_idx += [i] * int(counts[i])
            xs += np.round(x, t.coord_decimals).tolist()
            ys += np.round(y, t.coord_decimals).tolist()

        # mobility kernel (05 §1.5)
        cent = [geoms[uid].representative_point() for uid in ids]
        lon = np.array([p.x for p in cent])
        lat = np.array([p.y for p in cent])
        dist = np.maximum(
            _haversine_km(lon[:, None], lat[:, None], lon[None, :], lat[None, :]), 1.0
        )
        grav = u["prior_pop"].to_numpy()[None, :] / dist**t.gravity_distance_decay
        np.fill_diagonal(grav, 0.0)
        out_rows = od[(od["origin_code"] == code) & (od["dest_code"] != code)]
        out_total = float(out_rows["value"].clip(lower=0).sum())
        out_share = min(out_total / od_weeks / float(b.sum()), 1.0)
        move = min(out_share / (1 - t.within_county_move_share), 1.0)
        within = move - out_share
        rows = np.zeros((len(ids), len(ids)))
        for i in range(len(ids)):
            g = grav[i].sum()
            if g > 0:
                rows[i] = within * grav[i] / g
                rows[i, i] = 1 - move
            else:  # a single-unit county: no within-county destination
                rows[i, i] = 1 - out_share
        dest = out_rows[out_rows["value"] > 0].sort_values("dest_code")
        dest_p = (dest["value"] / dest["value"].sum()).to_numpy() if len(dest) else np.array([])

        doc: dict[str, Any] = {
            "meta": {
                "synthetic": True,
                "label": "County twin calibration (synthetic, DP-derived). "
                "Scenario input, not prediction.",
                "county_code": code,
                "county_name": names[code],
                "calibrated_at": calibrated_at,
                "release_ids": base_ids
                + [od_manifest["release_id"]]
                + (drought_ids if code in d_codes else []),
                "population_source": "data/artifacts/ai/calibration.json (04 §3 pop_est)",
                "backtest": {
                    "ref": "data/artifacts/twin/backtest.json",
                    "status": "drought counties back-tested (05 §5); see the report",
                },
            },
            "population": {"P_c": round(p_c, 1), "n_agents": n, "weight": round(weight, 4)},
            "units": [
                {
                    "unit_id": uid,
                    "unit_name": str(u.at[uid, "unit_name"]),
                    "urban": bool(u.at[uid, "urban"]),
                    "merged": bool(u.at[uid, "merged"]),
                    "baseline_share": round(float(shares[i]), 6),
                    "drought_share": round(float(d_shares[i]), 6),
                }
                for i, uid in enumerate(ids)
            ],
            "drought": drought_doc,
            "kernel": {
                "method": "gravity on unit centroids (prior_pop / km^decay), "
                "rescaled to the DP OD outflow",
                "gravity_distance_decay": t.gravity_distance_decay,
                "within_county_move_share": t.within_county_move_share,
                "out_share": round(out_share, 6),
                "out_share_note": "weekly: OD outflow of the latest month / weeks in month "
                "/ mean county presence",
                "rows": np.round(rows, 6).tolist(),
                "dest_codes": dest["dest_code"].astype(int).tolist(),
                "dest_probs": np.round(dest_p, 6).tolist(),
            },
            "cohorts": {"unit": unit_idx, "x": xs, "y": ys, "weight": [round(weight, 4)] * n},
        }
        # rounding: make each row (plus out_share) sum to one exactly
        k = doc["kernel"]
        for i, row in enumerate(k["rows"]):
            row[i] = round(row[i] + 1 - sum(row) - k["out_share"], 6)
        if k["dest_probs"]:
            k["dest_probs"][-1] = round(k["dest_probs"][-1] + 1 - sum(k["dest_probs"]), 6)
        for key in ("baseline_share", "drought_share"):
            doc["units"][-1][key] = round(
                doc["units"][-1][key] + 1 - sum(x[key] for x in doc["units"]), 6
            )
        path = out_dir / f"{code}.json"
        path.write_text(json.dumps(doc, separators=(",", ":")), encoding="utf-8")
        size = path.stat().st_size
        if size > t.max_calibration_kib * 1024:
            raise ValueError(
                f"{path.name} is {size} bytes, above {t.max_calibration_kib} KiB (05 §1.6)"
            )
        summary[str(code)] = {
            "n": n,
            "kib": round(size / 1024, 1),
            "drought": drought_doc["method"],
        }
    if any(math.isnan(v) for v in pattern.values()):
        raise ValueError("drought pattern is undefined")
    return {
        "counties": len(summary),
        "pattern": pattern,
        "max_kib": max(s["kib"] for s in summary.values()),
        "by_county": summary,
    }
