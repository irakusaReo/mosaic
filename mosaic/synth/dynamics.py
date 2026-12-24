"""Synthetic world, stage 2: weekly location, events, M-PESA and network (03 §2.3-2.5).

SYNTHETIC data only. Reads sites.parquet and sims.parquet from the raw folder (stage 1) and
writes the weekly truth files beside them. Each week is vectorised over all SIMs; the only
Python loop is over the 104 weeks. Presence and M-PESA truth are streamed: one Parquet row
group per week, so peak memory does not grow with the number of weeks (ADR 0011 §3.4).
"""

from __future__ import annotations

import datetime as dt
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from mosaic.config import MosaicConfig, SynthEvent
from mosaic.synth.mpesa import (
    LineSplitter,
    MpesaWorld,
    bands_schema,
    month_weeks,
    weekly_schema,
)
from mosaic.synth.population import CAPACITY_CLASSES
from mosaic.synth.rng import rng_for

WEEKLY_FILES = (
    "weekly_presence_truth.parquet",
    "weekly_moves_truth.parquet",
    "mpesa_weekly_truth.parquet",
    "mpesa_bands_monthly_truth.parquet",
    "network_sites_weekly.parquet",
)
UNOBSERVED = -1


@dataclass(frozen=True)
class Geo:
    """Unit-level lookups, all indexed by adm2_id (0..U-1)."""

    county: np.ndarray  # (U,) county_code per unit
    urban: np.ndarray  # (U,) bool
    dist_km: np.ndarray  # (U, U) centroid distances
    gravity_cdf: np.ndarray  # (U, U) cumulative destination probabilities per origin
    hub: dict[int, int]  # county_code -> highest-prior adm2_id
    adjacency: dict[int, list[int]]  # county_code -> adjacent county codes


def load_geo(cfg: MosaicConfig, geo_dir: Path) -> tuple[pd.DataFrame, Geo]:
    units = pd.read_parquet(geo_dir / "units.parquet").sort_values("adm2_id")
    units = units.reset_index(drop=True)
    if units["adm2_id"].tolist() != list(range(len(units))):
        raise ValueError("units.parquet adm2_id must be 0..U-1")
    county = units["county_code"].to_numpy().astype(np.int16)
    xy = units[["x_m", "y_m"]].to_numpy()
    dist_km = np.hypot(xy[:, None, 0] - xy[None, :, 0], xy[:, None, 1] - xy[None, :, 1]) / 1000

    # gravity over ADM2 centroids: mass = prior_pop, decay exponent from config, 70% in county
    mass = units["prior_pop"].to_numpy()
    with np.errstate(divide="ignore"):
        g = mass[None, :] / dist_km**cfg.synth.gravity_distance_decay
    np.fill_diagonal(g, 0.0)
    same = county[:, None] == county[None, :]
    within_share = cfg.synth.dynamics.gravity_within_county_share
    g_in, g_out = np.where(same, g, 0.0), np.where(same, 0.0, g)
    s_in, s_out = g_in.sum(1, keepdims=True), g_out.sum(1, keepdims=True)
    w_in = np.where(s_in > 0, within_share, 0.0)  # single-ADM2 counties send everyone out
    probs = w_in * g_in / np.where(s_in > 0, s_in, 1) + (1 - w_in) * g_out / s_out
    cdf = np.cumsum(probs, axis=1)
    cdf[:, -1] = 1.0

    ranked = units.sort_values(["prior_pop", "area_km2"], ascending=False)
    hub: dict[int, int] = {}
    for c, a in zip(ranked["county_code"], ranked["adm2_id"], strict=True):
        hub.setdefault(int(c), int(a))  # first row per county is its highest-prior ADM2
    adj_raw = json.loads((geo_dir / "county_adjacency.json").read_text(encoding="utf-8"))
    adjacency = {int(k): [int(v) for v in vs] for k, vs in adj_raw["adjacency"].items()}
    geo = Geo(county, units["urban"].to_numpy(), dist_km, cdf, hub, adjacency)
    return units, geo


def county_codes(units: pd.DataFrame, names: list[str]) -> list[int]:
    lookup = dict(zip(units["county_name"], units["county_code"], strict=True))
    missing = [n for n in names if n not in lookup]
    if missing:
        raise ValueError(f"event counties not found in data/geo: {missing}")
    return [int(lookup[n]) for n in names]


def week_index(cfg: MosaicConfig, day: dt.date) -> int:
    return (day - cfg.synth.history_start_monday).days // 7


def drought_intensity(k: int, weeks: int, ramp: int, ret: int) -> float:
    """Displaced fraction k weeks after the start: 3-week ramp, plateau, 4-week return."""
    if 0 <= k < weeks:
        return min((k + 1) / ramp, 1.0)
    if weeks <= k < weeks + ret:
        return 1.0 - (k - weeks + 1) / ret
    return 0.0


def _nearest(dist_row: np.ndarray, allowed: np.ndarray) -> int:
    d = np.where(allowed, dist_row, np.inf)
    return int(np.argmin(d))


@dataclass(frozen=True)
class Displacement:
    """An event resolved to fixed per-SIM draws: who may move and where to."""

    event: SynthEvent
    start: int
    codes: list[int]
    draw: np.ndarray  # (N,) fixed uniform; SIM moves if draw < share * intensity
    eligible: np.ndarray  # (N,) bool
    dest: np.ndarray  # (N,) int16 destination unit (only meaningful where eligible)


def resolve_events(
    cfg: MosaicConfig, units: pd.DataFrame, geo: Geo, home: np.ndarray
) -> list[Displacement]:
    n, home_county = len(home), geo.county[home]
    out: list[Displacement] = []
    dyn = cfg.synth.dynamics
    for e in cfg.synth.events:
        if e.type in ("outage", "price_shock"):  # neither moves anyone (ADR 0012 §3)
            continue
        codes = county_codes(units, e.counties)
        rng = rng_for(f"event_{e.type}")
        draw, pick, pick2 = rng.random(n), rng.random(n), rng.random(n)
        dest = home.astype(np.int16).copy()
        in_event = np.isin(home_county, codes)
        if e.type == "drought":
            eligible = in_event & ~geo.urban[home]
            for c in codes:
                m = eligible & (home_county == c)
                adj_hubs = np.array([geo.hub[a] for a in geo.adjacency[c]], dtype=np.int16)
                to_adj = adj_hubs[
                    np.minimum((pick2 * len(adj_hubs)).astype(int), len(adj_hubs) - 1)
                ]
                dest[m] = np.where(pick[m] < dyn.drought_hub_share, geo.hub[c], to_adj[m])
        elif e.type == "flood":
            eligible = in_event
            not_affected = ~np.isin(geo.county, codes)
            flood_dest = np.array(
                [_nearest(geo.dist_km[u], not_affected) for u in range(len(geo.county))],
                dtype=np.int16,
            )
            dest[eligible] = flood_dest[home[eligible]]
        else:  # surge: SIMs from counties adjacent to the listed county, to its hub
            eligible = np.zeros(n, dtype=bool)
            for c in codes:
                m = np.isin(home_county, geo.adjacency[c]) & ~in_event
                eligible |= m
                dest[m] = geo.hub[c]
        out.append(Displacement(e, week_index(cfg, e.start_week), codes, draw, eligible, dest))
    return out


def event_intensity(cfg: MosaicConfig, e: SynthEvent, w: int) -> float:
    k = w - week_index(cfg, e.start_week)
    if e.type == "drought":
        dyn = cfg.synth.dynamics
        return drought_intensity(k, e.weeks, dyn.drought_ramp_weeks, dyn.drought_return_weeks)
    return 1.0 if 0 <= k < e.weeks else 0.0


def _share(e: SynthEvent) -> float:
    share = e.inflow_share if e.type == "surge" else e.displaced_share
    if share is None:
        raise ValueError(f"{e.type} event needs a share in config")
    return share


def pastoral_targets(geo: Geo) -> np.ndarray:
    """Nearest other ADM2 in the same or an adjacent county, per unit."""
    n_units = len(geo.county)
    out = np.empty(n_units, dtype=np.int16)
    for u in range(n_units):
        c = int(geo.county[u])
        allowed = np.isin(geo.county, [c, *geo.adjacency[c]])
        allowed[u] = False
        out[u] = _nearest(geo.dist_km[u], allowed)
    return out


def _write(table: pa.Table, path: Path) -> None:
    pq.write_table(table, path, compression="zstd")


def _writer(path: Path, schema: pa.Schema) -> pq.ParquetWriter:
    """Streaming writer: each write_table call becomes one row group (one week)."""
    return pq.ParquetWriter(path, schema, compression="zstd")


def build_dynamics(cfg: MosaicConfig, out_dir: Path, geo_dir: Path) -> dict[str, Any]:
    s, dyn = cfg.synth, cfg.synth.dynamics
    units, geo = load_geo(cfg, geo_dir)
    sims = pd.read_parquet(out_dir / "sims.parquet")
    sites = pd.read_parquet(out_dir / "sites.parquet")
    n, n_weeks, n_sites = len(sims), s.history_weeks, len(sites)
    home = sims["home_unit"].to_numpy().astype(np.int64)
    home_site = sims["home_site"].to_numpy()
    home_county = geo.county[home]

    # fixed per-SIM draws
    away_p = np.minimum(s.inter_county_weekly_move_prob * sims["mobility_propensity"].to_numpy(), 1)
    seasonal = sims["pastoral"].to_numpy() & (
        rng_for("pastoral_seasonal").random(n) < s.pastoral_seasonal_amplitude
    )
    seasonal_dest = pastoral_targets(geo)[home[seasonal]]
    events = resolve_events(cfg, units, geo, home)
    outages = [e for e in s.events if e.type == "outage"]
    outage_codes = {i: county_codes(units, e.counties) for i, e in enumerate(outages)}

    # site lookups (sites are ordered by adm2_id)
    site_unit = sites["adm2_id"].to_numpy()
    site_count = np.bincount(site_unit, minlength=len(units))
    site_start = np.concatenate([[0], np.cumsum(site_count)[:-1]])
    site_county = sites["county_code"].to_numpy()
    cap_idx = pd.Categorical(sites["capacity_class"], categories=CAPACITY_CLASSES).codes
    capacity = np.array([getattr(s.network.capacity_subscribers, c) for c in CAPACITY_CLASSES])
    base_tp = np.array([getattr(s.network.base_throughput_mbps, c) for c in CAPACITY_CLASSES])
    site_capacity, site_base = capacity[cap_idx], base_tp[cap_idx]

    # ADR 0011 §3.3: every line holds one M-PESA customer, some hold two; a line's weekly
    # transactions are the sum over its customers (MPX clips the line total to 20)
    mp_county = home_county.astype(np.int16)
    two = np.flatnonzero(sims["mpesa_customers"].to_numpy() == 2)
    ln = s.mpesa_weekly_txn_lognormal
    world = MpesaWorld.build(
        cfg,
        home_county,
        geo.urban[home],
        lambda names: county_codes(units, names),
        lambda e, w: event_intensity(cfg, e, w),
    )
    months = month_weeks(s.history_start_monday, n_weeks)
    month_of = {w: i for i, ws in enumerate(months) for w in ws}
    n_groups, n_cats = world.mix.shape
    by_category, by_band = LineSplitter("mpesa_category", n), LineSplitter("mpesa_band", n)
    month_txn = np.zeros(n, dtype=np.int32)  # line totals of the running month
    month_cats = np.zeros((n_groups, n_cats))  # group category totals of the running month

    rngs = {
        k: rng_for(k)
        for k in (
            "week_away",
            "week_destination",
            "week_present_site",
            "week_outage",
            "mpesa_txn",
            "mpesa_txn_second",
            "site_availability",
        )
    }
    counts = np.zeros((n_weeks, len(units)), dtype=np.int64)  # observed lines per unit per week
    unobserved = np.zeros(n_weeks, dtype=np.int64)
    moves: list[pa.Table] = []
    network: list[pa.Table] = []
    prev_county: np.ndarray | None = None
    sim_idx = np.arange(n, dtype=np.int32)
    sim_idx_arr = pa.array(sim_idx)
    presence_schema = pa.schema(
        [("week", pa.int16()), ("sim_idx", pa.int32()), ("unit_id", pa.int16())]
    )
    mpesa_schema, band_schema = weekly_schema(cfg), bands_schema(cfg)
    presence_writer = _writer(out_dir / "weekly_presence_truth.parquet", presence_schema)
    mpesa_writer = _writer(out_dir / "mpesa_weekly_truth.parquet", mpesa_schema)
    bands_writer = _writer(out_dir / "mpesa_bands_monthly_truth.parquet", band_schema)

    for w in range(n_weeks):
        start = s.history_start_monday + dt.timedelta(weeks=w)
        loc = home.copy()
        # baseline gravity moves
        away = rngs["week_away"].random(n) < away_p
        u = rngs["week_destination"].random(int(away.sum()))
        dest = (geo.gravity_cdf[home[away]] < u[:, None]).sum(axis=1)
        loc[away] = np.minimum(dest, len(units) - 1)
        # pastoral seasonality
        if start.month in dyn.dry_season_months:
            loc[seasonal] = seasonal_dest
        # displacement events (drought, flood, surge)
        for d in events:
            f = event_intensity(cfg, d.event, w)
            if f > 0:
                moved = d.eligible & (d.draw < _share(d.event) * f)
                loc[moved] = d.dest[moved]
        # physical site of each SIM (for load), before any SIM is dropped from presence
        at_home = loc == home
        r = rngs["week_present_site"].random(n)
        present_site = np.where(
            at_home, home_site, site_start[loc] + np.floor(r * site_count[loc]).astype(np.int64)
        )
        observed = loc.astype(np.int16)
        availability = rngs["site_availability"].beta(
            s.network.availability_beta.a, s.network.availability_beta.b, n_sites
        )
        availability = availability * 100
        for i, e in enumerate(outages):
            if 0 <= w - week_index(cfg, e.start_week) < e.weeks:
                in_c = np.isin(geo.county[loc], outage_codes[i])
                hidden = in_c & (rngs["week_outage"].random(n) < dyn.outage_unobserved_share)
                observed[hidden] = UNOBSERVED
                if e.availability_drop is None:
                    raise ValueError("outage event needs availability_drop in config")
                availability[np.isin(site_county, outage_codes[i])] *= 1 - e.availability_drop
        seen = observed[observed >= 0]
        counts[w] = np.bincount(seen, minlength=len(units))
        unobserved[w] = n - len(seen)
        week_col = pa.array(np.full(n, w, dtype=np.int16))
        presence_writer.write_table(
            pa.Table.from_arrays(
                [week_col, sim_idx_arr, pa.array(observed, mask=observed == UNOBSERVED)],
                schema=presence_schema,
            ),
            row_group_size=n,  # exactly one row group per week
        )

        # county-to-county moves against the previous week (observed weeks only)
        cur_county = np.where(observed >= 0, geo.county[loc], UNOBSERVED).astype(np.int16)
        if prev_county is not None:
            ch = (prev_county >= 0) & (cur_county >= 0) & (prev_county != cur_county)
            k = int(ch.sum())
            moves.append(
                pa.table(
                    {
                        "week": pa.array(np.full(k, w, dtype=np.int16)),
                        "sim_idx": pa.array(sim_idx[ch]),
                        "from_county": pa.array(prev_county[ch]),
                        "to_county": pa.array(cur_county[ch]),
                    }
                )
            )
        prev_county = cur_county

        # M-PESA, attributed to the home county
        december = s.mpesa.december_multiplier if start.month == 12 else 1.0
        volume, mix = world.week(w)
        txn = rngs["mpesa_txn"].lognormal(ln.mean_log, ln.sigma_log, n)
        txn[two] += rngs["mpesa_txn_second"].lognormal(ln.mean_log, ln.sigma_log, len(two))
        total = np.round(txn * december * volume[world.group]).astype(np.int32)
        cats = by_category.split(total, mix, world.group)
        mpesa_writer.write_table(
            pa.Table.from_arrays(
                [
                    week_col,
                    sim_idx_arr,
                    pa.array(mp_county),
                    pa.array(total),
                    *[pa.array(cats[:, j]) for j in range(n_cats)],
                ],
                schema=mpesa_schema,
            ),
            row_group_size=n,  # exactly one row group per week
        )
        del txn  # keeps peak memory under the 2 GB limit (03 §4)
        month_txn += total
        for j in range(n_cats):
            month_cats[:, j] += np.bincount(world.group, weights=cats[:, j], minlength=n_groups)
        mi = month_of[w]
        if w == months[mi][-1]:  # the month's last week: split its transactions by value band
            probs = world.band_probs(month_cats, months[mi])
            bands = by_band.split(month_txn, probs, world.group)
            bands_writer.write_table(
                pa.Table.from_arrays(
                    [
                        pa.array(np.full(n, mi, dtype=np.int16)),
                        sim_idx_arr,
                        pa.array(mp_county),
                        *[pa.array(bands[:, j]) for j in range(bands.shape[1])],
                    ],
                    schema=band_schema,
                ),
                row_group_size=n,  # exactly one row group per month
            )
            month_txn[:] = 0
            month_cats[:] = 0

        # network KPIs per site
        present = np.bincount(present_site, minlength=n_sites)
        load = present * s.scale_n / site_capacity  # real lines at the site / capacity
        throughput = site_base * (1 - s.network.load_throughput_penalty * np.minimum(load, 1))
        network.append(
            pa.table(
                {
                    "week": pa.array(np.full(n_sites, w, dtype=np.int16)),
                    "site_id": pa.array(sites["site_id"].to_numpy()),
                    "adm2_id": pa.array(site_unit.astype(np.int16)),
                    "county_code": pa.array(site_county.astype(np.int16)),
                    "capacity_class": pa.array(sites["capacity_class"].to_numpy()),
                    "present_sims": pa.array(present.astype(np.int32)),
                    "availability_pct": pa.array(availability.astype(np.float32)),
                    "peak_load": pa.array(load.astype(np.float32)),
                    "throughput_mbps": pa.array(throughput.astype(np.float32)),
                }
            )
        )

    presence_writer.close()
    mpesa_writer.close()
    bands_writer.close()
    _write(pa.concat_tables(moves), out_dir / "weekly_moves_truth.parquet")
    _write(pa.concat_tables(network), out_dir / "network_sites_weekly.parquet")
    return event_effects(cfg, units, geo, counts, unobserved, out_dir)


def event_effects(
    cfg: MosaicConfig,
    units: pd.DataFrame,
    geo: Geo,
    counts: np.ndarray,
    unobserved_by_week: np.ndarray,
    out_dir: Path,
) -> dict[str, Any]:
    """Event effects read back from truth (SYNTHETIC), using the same definitions as the tests.

    `counts` is observed lines per (week, adm2_id); `unobserved_by_week` the lines dropped."""
    by_type = {e.type: e for e in cfg.synth.events}

    def present(week: int, unit_ids: list[int]) -> float:
        return float(counts[week, unit_ids].sum())

    def before(w0: int, unit_ids: list[int]) -> float:
        return float(np.mean([present(w, unit_ids) for w in range(w0 - 4, w0)]))

    def units_of(name: str, drop_hub: bool = False) -> list[int]:
        c = county_codes(units, [name])[0]
        ids = [int(u) for u in np.flatnonzero(geo.county == c)]
        return [u for u in ids if u != geo.hub[c]] if drop_hub else ids

    out: dict[str, Any] = {"synthetic": True}
    dr = by_type["drought"]
    w0 = week_index(cfg, dr.start_week)
    peak = w0 + cfg.synth.dynamics.drought_ramp_weeks - 1
    rural = units_of(dr.counties[0], drop_hub=True)
    b, p = before(w0, rural), present(peak, rural)
    out["drought"] = {
        "county": dr.counties[0],
        "metric": "presence in non-hub ADM2s, peak week vs mean of 4 weeks before",
        "before": round(b, 1),
        "peak": p,
        "change": round(p / b - 1, 4),
    }
    fl = by_type["flood"]
    w0, w1 = week_index(cfg, fl.start_week), week_index(cfg, fl.start_week) + fl.weeks
    tana = units_of(fl.counties[0])
    b = float(np.mean([present(w, tana) for w in [*range(w0 - 3, w0), *range(w1, w1 + 3)]]))
    p = float(np.mean([present(w, tana) for w in range(w0, w1)]))
    out["flood"] = {
        "county": fl.counties[0],
        "metric": "mean presence in event weeks vs the 3 weeks either side",
        "before": round(b, 1),
        "during": round(p, 1),
        "change": round(p / b - 1, 4),
    }
    su = by_type["surge"]
    w0 = week_index(cfg, su.start_week)
    nbi = units_of(su.counties[0])
    b, p = before(w0, nbi), present(w0, nbi)
    out["surge"] = {
        "county": su.counties[0],
        "before": round(b, 1),
        "during": p,
        "change": round(p / b - 1, 4),
    }
    ou = by_type["outage"]
    w0 = week_index(cfg, ou.start_week)
    code = county_codes(units, ou.counties)[0]
    net = pq.read_table(
        out_dir / "network_sites_weekly.parquet",
        columns=["week", "county_code", "availability_pct"],
        filters=[("county_code", "=", code)],
    ).to_pandas()
    base = float(net.loc[net["week"] != w0, "availability_pct"].mean())
    during = float(net.loc[net["week"] == w0, "availability_pct"].mean())
    unobserved = int(unobserved_by_week[w0])
    out["outage"] = {
        "county": ou.counties[0],
        "availability_baseline_pct": round(base, 2),
        "availability_outage_pct": round(during, 2),
        "ratio": round(during / base, 3),
        "unobserved_sims": unobserved,
    }
    return out
