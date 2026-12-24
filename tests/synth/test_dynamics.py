"""Synthetic world, stage 2: weekly dynamics, events, M-PESA, network (03 §2.3-2.5, §3-4).

Every number here is SYNTHETIC. Event effects are read back from the truth files.
"""

import hashlib
import json
import resource
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import pytest

from mosaic.config import REPO_ROOT, SynthEvent, get_config

GEO_DIR = REPO_ROOT / "data" / "geo"
WEEKLY_FILES = (
    "weekly_presence_truth.parquet",
    "weekly_moves_truth.parquet",
    "mpesa_weekly_truth.parquet",
    "mpesa_bands_monthly_truth.parquet",
    "network_sites_weekly.parquet",
)
ALL_FILES = ("sites.parquet", "sims.parquet", *WEEKLY_FILES, "SYNTH_MANIFEST.json")
MAX_SECONDS = 300
MAX_RSS_BYTES = 2 * 1024**3

_BUILD = (
    "import sys; from pathlib import Path; from mosaic.synth.build import build_all; "
    "build_all(out_dir=Path(sys.argv[1]))"
)


def _run_build(out: Path) -> tuple[float, int]:
    """Full build in a child process; returns (seconds, peak RSS bytes of that child)."""
    before = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    start = time.perf_counter()
    subprocess.run([sys.executable, "-c", _BUILD, str(out)], cwd=REPO_ROOT, check=True)
    seconds = time.perf_counter() - start
    peak_kib = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss  # Linux: KiB
    assert peak_kib >= before
    return seconds, peak_kib * 1024


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> dict[str, object]:
    a = tmp_path_factory.mktemp("world_a")
    seconds, rss = _run_build(a)
    return {"dir": a, "seconds": seconds, "rss": rss}


@pytest.fixture(scope="module")
def out_dir(built: dict[str, object]) -> Path:
    path = built["dir"]
    assert isinstance(path, Path)
    return path


@pytest.fixture(scope="module")
def units() -> pd.DataFrame:
    return pd.read_parquet(GEO_DIR / "units.parquet")


class WeeklyPresence:
    """Reads weekly_presence_truth one week (row group) at a time: the full file has
    lines x 104 rows, too many to hold in a DataFrame at N = 20."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.file = pq.ParquetFile(path)
        self._cache: dict[int, pd.DataFrame] = {}

    def week(self, w: int) -> pd.DataFrame:
        if w not in self._cache:
            self._cache[w] = self.file.read_row_group(w).to_pandas()
        return self._cache[w]


@pytest.fixture(scope="module")
def presence(out_dir: Path) -> WeeklyPresence:
    return WeeklyPresence(out_dir / "weekly_presence_truth.parquet")


@pytest.fixture(scope="module")
def network(out_dir: Path) -> pd.DataFrame:
    return pd.read_parquet(out_dir / "network_sites_weekly.parquet")


def _event(kind: str) -> SynthEvent:
    return next(e for e in get_config().synth.events if e.type == kind)


def _week(e: SynthEvent) -> int:
    return (e.start_week - get_config().synth.history_start_monday).days // 7


def _code(units: pd.DataFrame, name: str) -> int:
    return int(units.loc[units["county_name"] == name, "county_code"].iloc[0])


def _hub(units: pd.DataFrame, code: int) -> int:
    c = units[units["county_code"] == code].sort_values(["prior_pop", "area_km2"], ascending=False)
    return int(c["adm2_id"].iloc[0])


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# --- runtime, RAM, determinism -----------------------------------------------------


def test_runtime_and_peak_ram(built: dict[str, object]) -> None:
    seconds, rss = built["seconds"], built["rss"]
    assert isinstance(seconds, float) and isinstance(rss, int)
    print(f"SYNTHETIC world build: {seconds:.1f} s, peak RSS {rss / 1024**2:.0f} MiB")
    assert seconds < MAX_SECONDS
    assert rss < MAX_RSS_BYTES


def test_deterministic_full_build(out_dir: Path, tmp_path: Path) -> None:
    _run_build(tmp_path)
    for name in ALL_FILES:
        assert _sha(tmp_path / name) == _sha(out_dir / name), name


def test_manifest_covers_every_file(out_dir: Path) -> None:
    m = json.loads((out_dir / "SYNTH_MANIFEST.json").read_text(encoding="utf-8"))
    assert m["synthetic"] is True
    assert m["seed"] == get_config().seed
    assert set(m["files"]) == set(ALL_FILES) - {"SYNTH_MANIFEST.json"}
    for name, digest in m["files"].items():
        assert _sha(out_dir / name) == digest
        assert m["row_counts"][name] == pq.read_metadata(out_dir / name).num_rows
    assert sorted(p.name for p in out_dir.iterdir()) == sorted(ALL_FILES)


# --- schema ---------------------------------------------------------------------------


def test_presence_schema(out_dir: Path, presence: WeeklyPresence) -> None:
    schema = pq.read_schema(out_dir / "weekly_presence_truth.parquet")
    assert str(schema.field("week").type) == "int16"
    assert str(schema.field("sim_idx").type) == "int32"
    assert str(schema.field("unit_id").type) == "int16"
    n_sims = pq.read_metadata(out_dir / "sims.parquet").num_rows
    weeks = get_config().synth.history_weeks
    meta = presence.file.metadata
    assert meta.num_rows == n_sims * weeks
    # streamed: one row group per week, in order (ADR 0011 §3.4)
    assert meta.num_row_groups == weeks
    for w in (0, weeks - 1):
        wk = presence.week(w)
        assert len(wk) == n_sims and set(wk["week"]) == {w}
        assert wk["sim_idx"].tolist() == list(range(n_sims))


def test_mpesa_truth_is_streamed_by_week(out_dir: Path) -> None:
    meta = pq.ParquetFile(out_dir / "mpesa_weekly_truth.parquet").metadata
    assert meta.num_row_groups == get_config().synth.history_weeks


def test_nulls_only_for_outage_unobserved(presence: WeeklyPresence, units: pd.DataFrame) -> None:
    outage = _event("outage")
    w0 = _week(outage)
    meta = presence.file.metadata
    col = meta.schema.names.index("unit_id")
    null_weeks = {
        w for w in range(meta.num_row_groups) if meta.row_group(w).column(col).statistics.null_count
    }
    assert null_weeks <= set(range(w0, w0 + outage.weeks))
    nakuru_units = set(units.loc[units["county_code"] == _code(units, "Nakuru"), "adm2_id"])
    wk = presence.week(w0)
    observed_nakuru = wk["unit_id"].isin(nakuru_units).sum()
    n_null = int(wk["unit_id"].isna().sum())
    share = n_null / (n_null + observed_nakuru)
    print(f"SYNTHETIC outage: {n_null} unobserved of {n_null + observed_nakuru} in Nakuru")
    target = get_config().synth.dynamics.outage_unobserved_share
    assert share == pytest.approx(target, abs=0.02)


# --- injected events are visible in truth ----------------------------------------------


def _count(presence: WeeklyPresence, week: int, unit_ids: set[int]) -> int:
    return int(presence.week(week)["unit_id"].isin(unit_ids).sum())


def test_drought_turkana_rural_share_falls(presence: WeeklyPresence, units: pd.DataFrame) -> None:
    """Rural share = Turkana-homed SIMs present in Turkana's non-hub ADM2s."""
    drought = _event("drought")
    code = _code(units, "Turkana")
    rural = set(units.loc[units["county_code"] == code, "adm2_id"]) - {_hub(units, code)}
    w0 = _week(drought)
    peak = w0 + get_config().synth.dynamics.drought_ramp_weeks - 1
    before = np.mean([_count(presence, w, rural) for w in range(w0 - 4, w0)])
    at_peak = _count(presence, peak, rural)
    change = at_peak / before - 1
    print(f"SYNTHETIC drought: Turkana rural presence {before:.0f} -> {at_peak} ({change:+.1%})")
    assert change <= -0.08


def test_drought_returns_after_event(presence: WeeklyPresence, units: pd.DataFrame) -> None:
    drought = _event("drought")
    dyn = get_config().synth.dynamics
    code = _code(units, "Turkana")
    rural = set(units.loc[units["county_code"] == code, "adm2_id"]) - {_hub(units, code)}
    w0 = _week(drought)
    before = np.mean([_count(presence, w, rural) for w in range(w0 - 4, w0)])
    after = _count(presence, w0 + drought.weeks + dyn.drought_return_weeks, rural)
    assert after == pytest.approx(before, rel=0.03)


def test_flood_tana_river_presence_falls(presence: WeeklyPresence, units: pd.DataFrame) -> None:
    """Baseline = the 3 weeks either side of the event, so pastoral dry-season moves (March)
    do not leak into the comparison."""
    flood = _event("flood")
    tana = set(units.loc[units["county_code"] == _code(units, "Tana River"), "adm2_id"])
    w0, w1 = _week(flood), _week(flood) + flood.weeks
    around = [*range(w0 - 3, w0), *range(w1, w1 + 3)]
    before = np.mean([_count(presence, w, tana) for w in around])
    during = np.mean([_count(presence, w, tana) for w in range(w0, w1)])
    change = during / before - 1
    print(f"SYNTHETIC flood: Tana River presence {before:.0f} -> {during:.0f} ({change:+.1%})")
    assert change <= -0.05


def test_surge_nairobi_week_rises(presence: WeeklyPresence, units: pd.DataFrame) -> None:
    surge = _event("surge")
    nairobi = set(units.loc[units["county_code"] == _code(units, "Nairobi"), "adm2_id"])
    w0 = _week(surge)
    before = np.mean([_count(presence, w, nairobi) for w in range(w0 - 4, w0)])
    during = _count(presence, w0, nairobi)
    after = _count(presence, w0 + surge.weeks, nairobi)
    change = during / before - 1
    print(f"SYNTHETIC surge: Nairobi presence {before:.0f} -> {during} ({change:+.1%})")
    assert change >= 0.02
    assert after < during


def test_outage_nakuru_availability_drops(network: pd.DataFrame, units: pd.DataFrame) -> None:
    outage = _event("outage")
    w0 = _week(outage)
    nak = network[network["county_code"] == _code(units, "Nakuru")]
    baseline = nak.loc[nak["week"] != w0, "availability_pct"].mean()
    during = nak.loc[nak["week"] == w0, "availability_pct"].mean()
    print(f"SYNTHETIC outage: Nakuru availability {baseline:.2f}% -> {during:.2f}%")
    assert during <= 0.7 * baseline


# --- moves, M-PESA, network -----------------------------------------------------------


def test_moves_are_county_changes(out_dir: Path) -> None:
    moves = pd.read_parquet(out_dir / "weekly_moves_truth.parquet")
    assert (moves["from_county"] != moves["to_county"]).all()
    assert moves["week"].min() >= 1
    assert moves["sim_idx"].dtype == np.int32
    assert len(moves) > 0


def test_mpesa_truth(out_dir: Path, units: pd.DataFrame) -> None:
    cfg = get_config().synth
    sims = pd.read_parquet(out_dir / "sims.parquet")
    weeks = [w for w in range(cfg.history_weeks) if w % 4 == 0]  # every 4th week keeps RAM low
    mp = pd.read_parquet(out_dir / "mpesa_weekly_truth.parquet", filters=[("week", "in", weeks)])
    # every line holds at least one M-PESA customer (ADR 0011 §3.3): one row per line per week
    assert len(mp) == len(sims) * len(weeks)
    assert (mp["txn"] >= 0).all()
    # a line with two M-PESA customers sums both customers' transactions
    two = sims.set_index("sim_idx")["mpesa_customers"].reindex(mp["sim_idx"]).to_numpy() == 2
    ratio = mp.loc[two, "txn"].mean() / mp.loc[~two, "txn"].mean()
    print(f"SYNTHETIC M-PESA two-customer line txn ratio {ratio:.3f}")
    assert ratio == pytest.approx(2.0, abs=0.1)
    start = pd.Timestamp(cfg.history_start_monday)
    month = (start + pd.to_timedelta(mp["week"].astype(int) * 7, unit="D")).dt.month
    dec = mp.loc[month == 12, "txn"].mean() / mp.loc[month.isin([10, 11]), "txn"].mean()
    print(f"SYNTHETIC M-PESA December ratio {dec:.3f}")
    assert dec == pytest.approx(cfg.mpesa.december_multiplier, abs=0.06)
    home = sims.set_index("sim_idx")["county_code"]
    assert (home.reindex(mp["sim_idx"]).to_numpy() == mp["county_code"].to_numpy()).all()


def _category_totals(out_dir: Path, week: int, code: int) -> pd.Series:
    f = pq.ParquetFile(out_dir / "mpesa_weekly_truth.parquet")
    df = f.read_row_group(week).to_pandas()
    cats = get_config().economic.categories
    assert (df[cats].sum(axis=1) == df["txn"]).all()  # the categories are a split of txn
    return df.loc[df["county_code"] == code, [*cats, "txn"]].sum()


@pytest.mark.parametrize("kind", ["drought", "flood", "surge", "price_shock"])
def test_events_move_mpesa_categories_as_configured(
    out_dir: Path, units: pd.DataFrame, kind: str
) -> None:
    """At full intensity each category moves by its log multiplier x a county factor (ADR 0012)."""
    e, mp = _event(kind), get_config().synth.mpesa
    code = _code(units, e.counties[0])
    at = _week(e) + (get_config().synth.dynamics.drought_ramp_weeks - 1 if kind == "drought" else 0)
    ratio = _category_totals(out_dir, at, code) / _category_totals(out_dir, _week(e) - 1, code)
    lo, hi = mp.event_response_range
    for c, m in mp.event_multipliers[kind].items():
        bounds = sorted([m**lo, m**hi])
        print(f"SYNTHETIC {kind} {e.counties[0]} {c}: x{ratio[c]:.3f} (range {bounds})")
        assert bounds[0] - 0.06 <= ratio[c] <= bounds[1] + 0.06


def test_value_bands_split_the_months_transactions(out_dir: Path) -> None:
    f = pq.ParquetFile(out_dir / "mpesa_bands_monthly_truth.parquet")
    assert f.metadata.num_row_groups == 24
    bands = f.read_row_group(0).to_pandas()  # December 2024: weeks 0 to 4
    weekly = pq.ParquetFile(out_dir / "mpesa_weekly_truth.parquet")
    txn = sum(weekly.read_row_group(w, columns=["txn"]).column(0).to_numpy() for w in range(5))
    assert (bands[get_config().economic.bands].sum(axis=1).to_numpy() == txn).all()


def test_network_schema_and_ranges(network: pd.DataFrame) -> None:
    assert set(network.columns) >= {
        "week",
        "site_id",
        "adm2_id",
        "county_code",
        "present_sims",
        "availability_pct",
        "peak_load",
        "throughput_mbps",
    }
    assert network["availability_pct"].between(0, 100).all()
    assert (network["peak_load"] >= 0).all()
    assert len(network) == get_config().synth.sites_total * get_config().synth.history_weeks


def test_network_median_peak_load_stays_near_design(network: pd.DataFrame) -> None:
    """Capacities are ASSUMPTION values chosen for a median peak load of about 0.45 (config
    comment); ADR 0011 §3.7 rescales them so the new national totals keep that median."""
    median = float(network["peak_load"].median())
    print(f"SYNTHETIC median site peak load {median:.3f}")
    assert 0.35 <= median <= 0.55
