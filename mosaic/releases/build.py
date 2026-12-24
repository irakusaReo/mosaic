"""DP release catalogue (02 §1, 2, 4, 6, 7). SYNTHETIC data only.

mosaic.releases is the only reader of the raw synthetic FILES (never the generator module).
Every release is planned and charged against the budget ledger BEFORE any raw file is read or
any noise is drawn, so a run that would exceed a cap writes nothing.
"""

from __future__ import annotations

import calendar
import datetime as dt
import hashlib
import json
import secrets
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from mosaic.audit import AuditLog, load_signing_key
from mosaic.config import DEFAULT_CONFIG_PATH, REPO_ROOT, MosaicConfig, get_config
from mosaic.dp import (
    BudgetLedger,
    bound_contributions,
    ci95,
    clip_and_sum,
    joint_clip_and_sum,
    make_count_release,
    make_sum_release,
)

RAW_DIR = REPO_ROOT / "data" / "raw_synthetic"
GEO_DIR = REPO_ROOT / "data" / "geo"
RELEASES_DIR = REPO_ROOT / "data" / "releases"
LEDGER_NAME = "budget_ledger.json"
AUDIT_LOG_NAME = "audit.log.jsonl"
DATASET_CODES = {
    "presence_weekly": "PRS",
    "od_monthly": "ODM",
    "mpesa_index_weekly": "MPX",
    "mpesa_category_weekly": "MPC",
    "mpesa_bands_monthly": "MPV",
    "network_weekly": "NET",
}
MANIFEST_FIELDS = (
    "release_id",
    "dataset",
    "period_start",
    "period_end",
    "unit_set_sha256",
    "privacy_unit",
    "mechanism",
    "epsilon",
    "l1_sensitivity",
    "contributions_bound",
    "noise_scale",
    "ci95_halfwidth",
    "display_threshold",
    "rows",
    "file_sha256",
    "csv_sha256",
    "code_version",
    "config_sha256",
    "created_at",
    "coverage_note",
    "bias_note",
    "synthetic",
)


# --- pure post-processing (02 §4) -------------------------------------------------------------


def post_process(noisy: np.ndarray[Any, Any]) -> np.ndarray[Any, np.dtype[np.int64]]:
    return np.maximum(0, np.round(np.asarray(noisy, dtype=np.float64))).astype(np.int64)


def display_values(values: np.ndarray[Any, Any], threshold: int) -> list[str]:
    return [f"<{threshold}" if v < threshold else str(int(v)) for v in values]


# --- planning ----------------------------------------------------------------------------------


@dataclass(frozen=True)
class Planned:
    dataset: str
    period_start: dt.date
    period_end: dt.date
    epsilon: float
    release_id: str
    index: int  # week index (weekly) or month index (monthly)


def _new_id(dataset: str, period_start: dt.date, taken: set[str]) -> str:
    while True:
        rid = f"MOS-{DATASET_CODES[dataset]}-{period_start:%Y%m%d}-{secrets.token_hex(3)}"
        if rid not in taken:
            taken.add(rid)
            return rid


def _months(start: dt.date, weeks: int) -> list[dt.date]:
    last = start + dt.timedelta(weeks=weeks - 1)
    out, d = [], start.replace(day=1)
    while d <= last:
        out.append(d)
        d = (d.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
    return out


def plan(cfg: MosaicConfig) -> list[Planned]:
    s, ds = cfg.synth, cfg.dp.datasets
    start, weeks = s.history_start_monday, s.history_weeks
    taken: set[str] = set()
    out: list[Planned] = []
    for w in range(weeks):
        p0 = start + dt.timedelta(weeks=w)
        p1 = p0 + dt.timedelta(days=6)
        out.append(
            Planned(
                "presence_weekly",
                p0,
                p1,
                ds["presence_weekly"].epsilon,
                _new_id("presence_weekly", p0, taken),
                w,
            )
        )
    for i, m0 in enumerate(_months(start, weeks)):
        m1 = m0.replace(day=calendar.monthrange(m0.year, m0.month)[1])
        out.append(
            Planned(
                "od_monthly", m0, m1, ds["od_monthly"].epsilon, _new_id("od_monthly", m0, taken), i
            )
        )
    for name in ("mpesa_index_weekly", "mpesa_category_weekly"):
        for w in range(weeks - ds[name].lag_weeks):
            p0 = start + dt.timedelta(weeks=w)
            p1 = p0 + dt.timedelta(days=6)
            out.append(Planned(name, p0, p1, ds[name].epsilon, _new_id(name, p0, taken), w))
    # value bands: a month is released only when every one of its weeks is past the lag (02 §2)
    name = "mpesa_bands_monthly"
    last_open = start + dt.timedelta(weeks=weeks - ds[name].lag_weeks - 1)
    for i, m0 in enumerate(_months(start, weeks)):
        m1 = m0.replace(day=calendar.monthrange(m0.year, m0.month)[1])
        last_monday = m1 - dt.timedelta(days=m1.weekday())
        if last_monday <= last_open:
            out.append(Planned(name, m0, m1, ds[name].epsilon, _new_id(name, m0, taken), i))
    for w in range(weeks):
        p0 = start + dt.timedelta(weeks=w)
        out.append(
            Planned(
                "network_weekly",
                p0,
                p0 + dt.timedelta(days=6),
                0.0,
                _new_id("network_weekly", p0, taken),
                w,
            )
        )
    return out


# --- helpers -----------------------------------------------------------------------------------


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _git_sha() -> str:
    out = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, capture_output=True, text=True, check=True
    )
    return out.stdout.strip()


def _county_set_sha(units: pd.DataFrame) -> str:
    pairs = sorted(set(zip(units["county_code"].astype(int), units["county_name"], strict=True)))
    return hashlib.sha256(json.dumps(pairs, separators=(",", ":")).encode()).hexdigest()


@dataclass
class Writer:
    root: Path
    common: dict[str, Any]
    audit: AuditLog | None = None

    def write(self, p: Planned, df: pd.DataFrame, fields: dict[str, Any]) -> dict[str, Any]:
        folder = self.root / p.dataset
        folder.mkdir(parents=True, exist_ok=True)
        stem = f"{p.period_start.isoformat()}__{p.release_id}"
        df.to_parquet(folder / f"{stem}.parquet", index=False)
        df.to_csv(folder / f"{stem}.csv", index=False, lineterminator="\n")
        manifest = {
            "release_id": p.release_id,
            "dataset": p.dataset,
            "period_start": p.period_start.isoformat(),
            "period_end": p.period_end.isoformat(),
            **self.common,
            **fields,
            "rows": len(df),
            "file_sha256": _sha(folder / f"{stem}.parquet"),
            "csv_sha256": _sha(folder / f"{stem}.csv"),
            "created_at": dt.datetime.now(dt.UTC).replace(microsecond=0).isoformat(),
            "synthetic": True,
        }
        (folder / f"{p.release_id}.manifest.json").write_text(
            json.dumps(manifest, indent=1), encoding="utf-8"
        )
        if self.audit is not None:  # one signed `release` event per release (02 §8)
            self.audit.append("release", p.release_id, manifest, ts=manifest["created_at"])
        return manifest


def _scale_fields(cfg: MosaicConfig) -> dict[str, Any]:
    """ADR 0011 §3.5: how a published count relates to real lines (post-processing only)."""
    n = cfg.synth.scale_n
    return {
        "scale_n": n,
        "scale_note": f"Counts are synthetic lines; 1 synthetic line = {n} real one-month active "
        f"lines (calibrated to Safaricom Kenya HY27 [F-19]). Estimated phone lines = value x {n} "
        f"and margin = ci95_halfwidth x {n} (scaled estimate, post-processing).",
    }


def _dp_fields(dataset: str, cfg: MosaicConfig, scale: float, unit_sha: str) -> dict[str, Any]:
    d = cfg.dp.datasets[dataset]
    return {
        **_scale_fields(cfg),
        "unit_set_sha256": unit_sha,
        "privacy_unit": cfg.dp.privacy_unit,
        "mechanism": "laplace (OpenDP 0.16.0, discrete sampling)",
        "epsilon": d.epsilon,
        "l1_sensitivity": d.contributions,
        "contributions_bound": d.contributions,
        "noise_scale": scale,
        "ci95_halfwidth": round(ci95(scale), 4),
        "display_threshold": cfg.dp.display_threshold,
    }


# --- datasets ----------------------------------------------------------------------------------


def _presence(
    cfg: MosaicConfig,
    items: list[Planned],
    w: Writer,
    raw: Path,
    units: pd.DataFrame,
    runits: pd.DataFrame,
    unit_sha: str,
    truth_out: dict[int, pd.Series],
) -> None:
    unit_of = units.set_index("adm2_id")["release_unit_id"]
    unit_str = unit_of.reindex(range(int(units["adm2_id"].max()) + 1)).to_numpy()
    ds = cfg.dp.datasets["presence_weekly"]
    rel = make_count_release(runits["unit_id"].tolist(), ds.contributions, ds.epsilon)
    fields = _dp_fields("presence_weekly", cfg, rel.scale, unit_sha) | {
        "coverage_note": "Lines observed at night in the week; outage-unobserved lines are absent",
        "bias_note": "Counts synthetic lines (see scale_note), not people",
    }
    # one row group per week (ADR 0011 §3.4): read a week at a time
    truth = pq.ParquetFile(raw / "weekly_presence_truth.parquet")
    for p in items:
        wk = truth.read_row_group(p.index).to_pandas().dropna(subset=["unit_id"])
        if not (wk["week"] == p.index).all():
            raise ValueError(f"presence row group {p.index} holds another week")
        wk = bound_contributions(wk, "sim_idx", ds.contributions)
        labels = unit_str[wk["unit_id"].astype(int).to_numpy()].tolist()
        truth_out[p.index] = pd.Series(labels).value_counts()
        noisy = rel.release(labels)
        value = post_process(noisy)
        df = pd.DataFrame(
            {
                "unit_id": runits["unit_id"],
                "unit_name": runits["unit_name"],
                "county_code": runits["county_code"].astype("int16"),
                "value": value,
                "noisy_value": noisy.astype("int64"),
                "display_value": display_values(value, cfg.dp.display_threshold),
                "ci95_halfwidth": fields["ci95_halfwidth"],
                "merged": runits["merged"].astype(bool),
            }
        )
        w.write(p, df, fields)


def _od(
    cfg: MosaicConfig, items: list[Planned], w: Writer, raw: Path, county_sha: str, codes: list[int]
) -> None:
    ds = cfg.dp.datasets["od_monthly"]
    pairs = [(o, d) for o in codes for d in codes if o != d]
    cats = [f"{o:02d}-{d:02d}" for o, d in pairs]
    rel = make_count_release(cats, ds.contributions, ds.epsilon)
    fields = _dp_fields("od_monthly", cfg, rel.scale, county_sha) | {
        "coverage_note": "Week-to-week county changes between observed weeks, by arrival week",
        "bias_note": "At most 4 moves per SIM per month are counted (contribution bound)",
    }
    moves = pq.read_table(raw / "weekly_moves_truth.parquet").to_pandas()
    start = cfg.synth.history_start_monday
    wk_start = pd.Timestamp(start) + pd.to_timedelta(moves["week"].astype(int) * 7, unit="D")
    moves["month"] = wk_start.dt.strftime("%Y-%m")
    for p in items:
        m = moves[moves["month"] == f"{p.period_start:%Y-%m}"]
        m = bound_contributions(
            m[["sim_idx", "week", "from_county", "to_county"]], "sim_idx", ds.contributions
        )
        labels = [f"{o:02d}-{d:02d}" for o, d in zip(m["from_county"], m["to_county"], strict=True)]
        noisy = rel.release(labels)
        value = post_process(noisy)
        df = pd.DataFrame(
            {
                "origin_code": np.array([o for o, _ in pairs], dtype="int16"),
                "dest_code": np.array([d for _, d in pairs], dtype="int16"),
                "value": value,
                "noisy_value": noisy.astype("int64"),
                "display_value": display_values(value, cfg.dp.display_threshold),
                "ci95_halfwidth": fields["ci95_halfwidth"],
            }
        )
        w.write(p, df, fields)


def _check_period(frame: pd.DataFrame, column: str, p: Planned) -> None:
    """The raw row group must hold this period only, with one row per line (the privacy unit),
    so that the clip bounds everything a line contributes to the release."""
    if not (frame[column] == p.index).all():
        raise ValueError(f"M-PESA row group {p.index} holds another {column}")
    if frame["sim_idx"].duplicated().any():
        raise ValueError(f"M-PESA truth has more than one row per line in a {column}")


def _mpesa_fields(cfg: MosaicConfig, dataset: str, scale: float, county_sha: str) -> dict[str, Any]:
    """Manifest fields shared by the three M-PESA datasets (02 §7, ADR 0012)."""
    return _dp_fields(dataset, cfg, scale, county_sha) | {
        "lag_weeks": cfg.dp.datasets[dataset].lag_weeks,
        "demo_notice": cfg.economic.notice,
        "prohibited_uses": cfg.economic.prohibited_uses,
        "ci95_note": "manifest ci95_halfwidth is on the noisy_sum scale; the column is on the "
        "scale of the published index or share",
    }


def _index_note(cfg: MosaicConfig) -> str:
    return f"mean of the first {cfg.economic.index_base_weeks} noisy weekly sums = 100"


def _mpesa(
    cfg: MosaicConfig, items: list[Planned], w: Writer, raw: Path, county_sha: str, codes: list[int]
) -> None:
    ds = cfg.dp.datasets["mpesa_index_weekly"]
    rel = make_sum_release(len(codes), clip=ds.contributions, epsilon=ds.epsilon)
    pos = {c: i for i, c in enumerate(codes)}
    tx = pq.ParquetFile(raw / "mpesa_weekly_truth.parquet")  # one row group per week
    noisy_sums = []
    for p in items:
        cols = ["week", "sim_idx", "county_code", "txn"]
        wk = tx.read_row_group(p.index, columns=cols).to_pandas()
        _check_period(wk, "week", p)
        sums = clip_and_sum(
            wk["txn"].to_numpy(),
            wk["county_code"].map(pos).to_numpy(),
            len(codes),
            float(ds.contributions),
        )
        noisy_sums.append(rel.release(list(sums)))
    # post-processing only from here on
    base = np.mean(np.stack(noisy_sums[: cfg.economic.index_base_weeks]), axis=0)
    half = ci95(rel.scale)
    fields = _mpesa_fields(cfg, "mpesa_index_weekly", rel.scale, county_sha) | {
        "index_base": _index_note(cfg),
        "coverage_note": "Synthetic lines' weekly M-PESA transaction counts (all M-PESA "
        "customers on the line) by home county",
        "bias_note": f"Each line-week clipped to {ds.contributions} transactions; heavy users and "
        "lines with two M-PESA customers are understated, and so are changes during a shock",
    }
    for p, noisy in zip(items, noisy_sums, strict=True):
        df = pd.DataFrame(
            {
                "county_code": np.array(codes, dtype="int16"),
                "index_value": np.round(noisy / base * 100, 2),
                "noisy_sum": np.round(noisy, 2),
                "ci95_halfwidth": np.round(half / np.abs(base) * 100, 2),
                "lag_weeks": np.full(len(codes), ds.lag_weeks, dtype="int16"),
            }
        )
        w.write(p, df, fields)


def shares_pct(cells: np.ndarray[Any, Any]) -> np.ndarray[Any, np.dtype[np.float64]]:
    """Share of each cell in its row, in percent, with negative noisy cells set to 0 (02 §4)."""
    v = np.maximum(np.asarray(cells, dtype=np.float64), 0.0)
    total = v.sum(axis=1, keepdims=True)
    out: np.ndarray[Any, np.dtype[np.float64]] = v / np.where(total > 0, total, 1.0) * 100
    return out


def _joint_draws(
    cfg: MosaicConfig,
    dataset: str,
    items: list[Planned],
    path: Path,
    period_col: str,
    cells: list[str],
    codes: list[int],
) -> tuple[list[np.ndarray[Any, Any]], float]:
    """One DP draw per period over all county x cell sums, from jointly clipped lines."""
    ds = cfg.dp.datasets[dataset]
    rel = make_sum_release(len(codes) * len(cells), clip=ds.contributions, epsilon=ds.epsilon)
    lookup = np.full(max(codes) + 1, -1, dtype=np.int64)
    lookup[codes] = np.arange(len(codes))
    source = pq.ParquetFile(path)
    out = []
    for p in items:
        cols = [period_col, "sim_idx", "county_code", *cells]
        frame = source.read_row_group(p.index, columns=cols).to_pandas()
        _check_period(frame, period_col, p)
        sums = joint_clip_and_sum(
            frame[cells].to_numpy(),
            lookup[frame["county_code"].to_numpy()],
            len(codes),
            float(ds.contributions),
        )
        out.append(rel.release(list(sums)).reshape(len(codes), len(cells)))
    return out, rel.scale


def _mpesa_category(
    cfg: MosaicConfig, items: list[Planned], w: Writer, raw: Path, county_sha: str, codes: list[int]
) -> None:
    name, cats = "mpesa_category_weekly", cfg.economic.categories
    ds = cfg.dp.datasets[name]
    path = raw / "mpesa_weekly_truth.parquet"
    draws, scale = _joint_draws(cfg, name, items, path, "week", cats, codes)
    base = np.mean(np.stack(draws[: cfg.economic.index_base_weeks]), axis=0)
    half = ci95(scale)
    fields = _mpesa_fields(cfg, name, scale, county_sha) | {
        "index_base": _index_note(cfg) + " (per county and category)",
        "coverage_note": "Synthetic lines' weekly M-PESA transaction counts by category and home "
        "county: " + ", ".join(cats),
        "bias_note": f"Each line-week is scaled so its categories sum to at most "
        f"{ds.contributions} transactions. Drawn separately from mpesa_index_weekly, so the "
        "categories do not sum exactly to that index",
    }
    for p, noisy in zip(items, draws, strict=True):
        df = pd.DataFrame(
            {
                "county_code": np.repeat(np.array(codes, dtype="int16"), len(cats)),
                "category": cats * len(codes),
                "index_value": np.round(noisy / base * 100, 2).ravel(),
                "share_pct": np.round(shares_pct(noisy), 2).ravel(),
                "noisy_sum": np.round(noisy, 2).ravel(),
                "ci95_halfwidth": np.round(half / np.abs(base) * 100, 2).ravel(),
                "lag_weeks": np.full(noisy.size, ds.lag_weeks, dtype="int16"),
            }
        )
        w.write(p, df, fields)


def _mpesa_bands(
    cfg: MosaicConfig, items: list[Planned], w: Writer, raw: Path, county_sha: str, codes: list[int]
) -> None:
    name, bands = "mpesa_bands_monthly", cfg.economic.bands
    ds = cfg.dp.datasets[name]
    path = raw / "mpesa_bands_monthly_truth.parquet"
    draws, scale = _joint_draws(cfg, name, items, path, "month", bands, codes)
    half = ci95(scale)
    fields = _mpesa_fields(cfg, name, scale, county_sha) | {
        "coverage_note": "Synthetic lines' monthly M-PESA transaction counts by value band (KES "
        "per transaction) and home county; a week belongs to the month of its Monday",
        "bias_note": f"Each line-month is scaled so its bands sum to at most {ds.contributions} "
        "transactions, so heavy users weigh less. Counts of transactions, not amounts",
    }
    for p, noisy in zip(items, draws, strict=True):
        total = np.maximum(noisy, 0).sum(axis=1, keepdims=True)
        df = pd.DataFrame(
            {
                "county_code": np.repeat(np.array(codes, dtype="int16"), len(bands)),
                "band": bands * len(codes),
                "share_pct": np.round(shares_pct(noisy), 2).ravel(),
                "noisy_sum": np.round(noisy, 2).ravel(),
                "ci95_halfwidth": np.round(
                    np.broadcast_to(half / np.maximum(total, 1.0) * 100, noisy.shape), 2
                ).ravel(),
                "lag_weeks": np.full(noisy.size, ds.lag_weeks, dtype="int16"),
            }
        )
        w.write(p, df, fields)


def _network(
    cfg: MosaicConfig,
    items: list[Planned],
    w: Writer,
    raw: Path,
    units: pd.DataFrame,
    runits: pd.DataFrame,
    unit_sha: str,
) -> None:
    fields = {
        "unit_set_sha256": unit_sha,
        "privacy_unit": "none (non-personal site KPIs)",
        "mechanism": "none",
        "epsilon": 0.0,
        "l1_sensitivity": None,
        "contributions_bound": None,
        "noise_scale": 0.0,
        "ci95_halfwidth": 0.0,
        "display_threshold": None,
        "coverage_note": "All synthetic sites, averaged by release unit",
        "bias_note": "peak_load_pct is the mean of site peak loads x 100; may exceed 100",
    }
    net = pq.read_table(raw / "network_sites_weekly.parquet").to_pandas()
    net["unit_id"] = net["adm2_id"].map(units.set_index("adm2_id")["release_unit_id"])
    for p in items:
        g = net[net["week"] == p.index].groupby("unit_id")
        agg = pd.DataFrame(
            {
                "availability_pct": g["availability_pct"].mean().round(2),
                "avg_throughput_mbps": g["throughput_mbps"].mean().round(2),
                "peak_load_pct": (g["peak_load"].mean() * 100).round(1),
                "sites": g.size().astype("int32"),
            }
        ).reindex(runits["unit_id"])
        df = agg.reset_index().rename(columns={"index": "unit_id"})
        w.write(p, df, fields)


# --- entry point -------------------------------------------------------------------------------


def build_releases(
    cfg: MosaicConfig | None = None,
    releases_dir: Path = RELEASES_DIR,
    rebuild: bool = False,
    raw_dir: Path = RAW_DIR,
    geo_dir: Path = GEO_DIR,
) -> dict[str, Any]:
    cfg = cfg or get_config()
    caps = {n: d.annual_cap for n, d in cfg.dp.datasets.items()}
    ledger_path = releases_dir / LEDGER_NAME
    if rebuild:
        for name in DATASET_CODES:
            shutil.rmtree(releases_dir / name, ignore_errors=True)
        ledger_path.unlink(missing_ok=True)
        (releases_dir / AUDIT_LOG_NAME).unlink(missing_ok=True)
    ledger = (
        BudgetLedger.from_json(ledger_path.read_text(encoding="utf-8"), expected_caps=caps)
        if ledger_path.exists()
        else BudgetLedger(caps)
    )
    items = plan(cfg)
    # preflight: charge everything first; BudgetExceeded here means nothing is written
    for p in items:
        ledger.charge(
            p.dataset,
            p.period_start.year,
            p.epsilon,
            p.release_id,
            period_start=p.period_start.isoformat(),
        )

    units = pd.read_parquet(geo_dir / "units.parquet")
    runits = pd.read_parquet(geo_dir / "release_units.parquet")
    unit_sha = _sha(geo_dir / "release_units.parquet")
    county_sha = _county_set_sha(units)
    codes = sorted(int(c) for c in units["county_code"].unique())
    audit = AuditLog(releases_dir / AUDIT_LOG_NAME, load_signing_key())
    writer = Writer(
        releases_dir,
        {"code_version": _git_sha(), "config_sha256": _sha(DEFAULT_CONFIG_PATH)},
        audit,
    )
    by: dict[str, list[Planned]] = {n: [p for p in items if p.dataset == n] for n in DATASET_CODES}
    truth: dict[int, pd.Series] = {}
    steps: list[tuple[str, Callable[[], None]]] = [
        (
            "presence_weekly",
            lambda: _presence(
                cfg, by["presence_weekly"], writer, raw_dir, units, runits, unit_sha, truth
            ),
        ),
        ("od_monthly", lambda: _od(cfg, by["od_monthly"], writer, raw_dir, county_sha, codes)),
        (
            "mpesa_index_weekly",
            lambda: _mpesa(cfg, by["mpesa_index_weekly"], writer, raw_dir, county_sha, codes),
        ),
        (
            "mpesa_category_weekly",
            lambda: _mpesa_category(
                cfg, by["mpesa_category_weekly"], writer, raw_dir, county_sha, codes
            ),
        ),
        (
            "mpesa_bands_monthly",
            lambda: _mpesa_bands(
                cfg, by["mpesa_bands_monthly"], writer, raw_dir, county_sha, codes
            ),
        ),
        (
            "network_weekly",
            lambda: _network(cfg, by["network_weekly"], writer, raw_dir, units, runits, unit_sha),
        ),
    ]
    for _, step in steps:
        step()
    ledger_path.write_text(ledger.to_json(), encoding="utf-8")
    return {
        "synthetic": True,
        "release_counts": {n: len(v) for n, v in by.items()},
        "ledger": ledger.to_dict()["datasets"],
        "turkana_drought_peak": _turkana_table(
            cfg, releases_dir, by["presence_weekly"], truth, units
        ),
    }


def _turkana_table(
    cfg: MosaicConfig,
    releases_dir: Path,
    items: list[Planned],
    truth: dict[int, pd.Series],
    units: pd.DataFrame,
) -> list[dict[str, Any]]:
    drought = next(e for e in cfg.synth.events if e.type == "drought")
    peak = (drought.start_week - cfg.synth.history_start_monday).days // 7
    peak += cfg.synth.dynamics.drought_ramp_weeks - 1
    p = next(i for i in items if i.index == peak)
    df = pd.read_parquet(releases_dir / p.dataset / f"{p.period_start}__{p.release_id}.parquet")
    code = int(units.loc[units["county_name"] == drought.counties[0], "county_code"].iloc[0])
    rows = df[df["county_code"] == code]
    out: list[dict[str, Any]] = []
    for r in rows.to_dict("records"):
        uid = str(r["unit_id"])
        out.append(
            {
                "release_id": p.release_id,
                "week": p.period_start.isoformat(),
                "unit_id": uid,
                "unit_name": str(r["unit_name"]),
                "truth": int(truth[peak].get(uid, 0)),
                "released": int(r["value"]),
                "display": str(r["display_value"]),
                "ci95": float(r["ci95_halfwidth"]),
            }
        )
    return out
