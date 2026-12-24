"""DP release catalogue (02 §1, 2, 4, 6, 7). Reads the committed data/releases (SYNTHETIC)."""

import hashlib
import json
import re
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import pytest

from mosaic.config import REPO_ROOT, get_config
from mosaic.dp import BudgetExceeded
from mosaic.releases.build import (
    DATASET_CODES,
    LEDGER_NAME,
    MANIFEST_FIELDS,
    build_releases,
    display_values,
    post_process,
)

RELEASES = REPO_ROOT / "data" / "releases"
EXPECTED_COUNTS = {
    "presence_weekly": 104,
    "od_monthly": 24,
    "mpesa_index_weekly": 100,
    "mpesa_category_weekly": 100,
    "mpesa_bands_monthly": 23,
    "network_weekly": 104,
}
FORBIDDEN = re.compile(r"sim|msisdn|imsi|(^|_)lat($|_)|(^|_)lon($|_)|latitude|longitude", re.I)
ID_RE = re.compile(r"^MOS-(PRS|ODM|MPX|MPC|MPV|NET)-\d{8}-[0-9a-f]{6}$")


def _manifests(dataset: str) -> list[dict[str, object]]:
    return [
        json.loads(p.read_text(encoding="utf-8"))
        for p in sorted((RELEASES / dataset).glob("*.manifest.json"))
    ]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# --- post-processing (pure) ---------------------------------------------------------------


def test_post_process_rounds_and_clamps() -> None:
    assert post_process(np.array([-3.4, 0.4, 19.5, 20.2])).tolist() == [0, 0, 20, 20]


def test_display_value_threshold() -> None:
    assert display_values(np.array([0, 19, 20, 250]), threshold=20) == ["<20", "<20", "20", "250"]


# --- catalogue --------------------------------------------------------------------------------


@pytest.mark.parametrize(("dataset", "n"), EXPECTED_COUNTS.items())
def test_release_counts(dataset: str, n: int) -> None:
    assert len(list((RELEASES / dataset).glob("*.parquet"))) == n
    assert len(list((RELEASES / dataset).glob("*.csv"))) == n
    assert len(_manifests(dataset)) == n


@pytest.mark.parametrize("dataset", EXPECTED_COUNTS)
def test_manifest_fields_ids_and_hashes(dataset: str) -> None:
    code = DATASET_CODES[dataset]
    for m in _manifests(dataset):
        assert set(MANIFEST_FIELDS) <= set(m), set(MANIFEST_FIELDS) - set(m)
        rid = str(m["release_id"])
        assert ID_RE.match(rid) and rid.split("-")[1] == code
        assert rid.split("-")[2] == str(m["period_start"]).replace("-", "")
        stem = f"{m['period_start']}__{rid}"
        assert _sha(RELEASES / dataset / f"{stem}.parquet") == m["file_sha256"]
        assert _sha(RELEASES / dataset / f"{stem}.csv") == m["csv_sha256"]
        assert m["rows"] == pq.read_metadata(RELEASES / dataset / f"{stem}.parquet").num_rows
        assert m["synthetic"] is True
        assert len(str(m["code_version"])) == 40


def test_presence_unit_set_hash_matches_release_units() -> None:
    digest = _sha(REPO_ROOT / "data" / "geo" / "release_units.parquet")
    assert {m["unit_set_sha256"] for m in _manifests("presence_weekly")} == {digest}
    assert {m["unit_set_sha256"] for m in _manifests("network_weekly")} == {digest}


MPESA = ["mpesa_index_weekly", "mpesa_category_weekly", "mpesa_bands_monthly"]


@pytest.mark.parametrize("dataset", MPESA)
def test_mpesa_manifests_carry_notice_lag_and_prohibited_uses(dataset: str) -> None:
    for m in _manifests(dataset):
        assert "restricted" not in m  # ADR 0012 removed the gate
        assert m["lag_weeks"] == 4
        assert m["demo_notice"] == get_config().economic.notice
        assert m["prohibited_uses"] == get_config().economic.prohibited_uses


def test_value_band_months_are_all_past_the_lag() -> None:
    last_week = max(str(m["period_start"]) for m in _manifests("mpesa_index_weekly"))
    last_month = max(str(m["period_end"]) for m in _manifests("mpesa_bands_monthly"))
    assert pd.Timestamp(last_month) <= pd.Timestamp(last_week) + pd.Timedelta(days=6)


@pytest.mark.parametrize(
    ("dataset", "cell"), [("mpesa_category_weekly", "category"), ("mpesa_bands_monthly", "band")]
)
def test_mpesa_cells_cover_every_public_key_and_shares_sum_to_100(dataset: str, cell: str) -> None:
    econ = get_config().economic
    keys = econ.categories if cell == "category" else econ.bands
    for path in (RELEASES / dataset).glob("*.parquet"):
        df = pd.read_parquet(path)
        assert len(df) == 47 * len(keys)
        assert df.groupby("county_code")[cell].apply(list).map(lambda x: x == keys).all()
        assert df.groupby("county_code")["share_pct"].sum().between(99.9, 100.1).all()
        assert (df["share_pct"] >= 0).all() and (df["ci95_halfwidth"] > 0).all()


def test_mpesa_index_is_lagged_by_four_weeks() -> None:
    ms = _manifests("mpesa_index_weekly")
    last_presence = max(str(m["period_start"]) for m in _manifests("presence_weekly"))
    last_mpesa = max(str(m["period_start"]) for m in ms)
    assert (pd.Timestamp(last_presence) - pd.Timestamp(last_mpesa)).days == 28


# --- values -----------------------------------------------------------------------------------


@pytest.mark.parametrize("dataset", ["presence_weekly", "od_monthly"])
def test_values_non_negative_and_display(dataset: str) -> None:
    threshold = get_config().dp.display_threshold
    for path in (RELEASES / dataset).glob("*.parquet"):
        df = pd.read_parquet(path)
        assert (df["value"] >= 0).all()
        assert (df["value"] == np.maximum(0, np.round(df["noisy_value"]))).all()
        low = df["value"] < threshold
        assert (df.loc[low, "display_value"] == "<20").all()
        assert (df.loc[~low, "display_value"] == df.loc[~low, "value"].astype(str)).all()


def test_presence_rows_cover_release_units() -> None:
    units = pd.read_parquet(REPO_ROOT / "data" / "geo" / "release_units.parquet")
    df = pd.read_parquet(next((RELEASES / "presence_weekly").glob("*.parquet")))
    assert df["unit_id"].tolist() == units["unit_id"].tolist()


def test_od_has_no_diagonal() -> None:
    df = pd.read_parquet(next((RELEASES / "od_monthly").glob("*.parquet")))
    assert len(df) == 47 * 46
    assert (df["origin_code"] != df["dest_code"]).all()


# --- privacy hygiene ---------------------------------------------------------------------------


def test_no_forbidden_columns_or_timestamps() -> None:
    for path in RELEASES.rglob("*.parquet"):
        schema = pq.read_schema(path)
        for f in schema:
            assert not FORBIDDEN.search(f.name), (path, f.name)
            assert not str(f.type).startswith(("timestamp", "date")), (path, f.name)


def test_total_size_under_30_mb() -> None:
    total = sum(p.stat().st_size for p in RELEASES.rglob("*") if p.is_file())
    print(f"data/releases: {total / 1e6:.2f} MB")
    assert total <= 30 * 1024 * 1024


# --- budget ledger -------------------------------------------------------------------------------


def test_ledger_totals_per_year() -> None:
    led = json.loads((RELEASES / LEDGER_NAME).read_text(encoding="utf-8"))
    ds = led["datasets"]
    assert ds["presence_weekly"]["by_year"]["2025"] == {"spent": 13.0, "releases": 52}
    assert ds["od_monthly"]["by_year"]["2025"] == {"spent": 6.0, "releases": 12}
    assert ds["mpesa_index_weekly"]["by_year"]["2025"] == {"spent": 2.6, "releases": 52}
    assert ds["mpesa_category_weekly"]["by_year"]["2025"] == {"spent": 5.2, "releases": 52}
    assert ds["mpesa_bands_monthly"]["by_year"]["2025"] == {"spent": 1.2, "releases": 12}
    assert sum(d["by_year"]["2025"]["spent"] for d in ds.values()) == pytest.approx(28.0)
    net = [e for e in led["entries"] if e["dataset"] == "network_weekly"]
    assert len(net) == 104 and all(e["epsilon"] == 0 for e in net)
    assert len(led["entries"]) == sum(EXPECTED_COUNTS.values())


def test_second_run_without_rebuild_fails_on_budget(tmp_path: Path) -> None:
    shutil.copy(RELEASES / LEDGER_NAME, tmp_path / LEDGER_NAME)
    with pytest.raises(BudgetExceeded):
        build_releases(releases_dir=tmp_path, rebuild=False)
    assert sorted(p.name for p in tmp_path.iterdir()) == [LEDGER_NAME]  # nothing written


# --- rescale (ADR 0011 §3.5, §5) ------------------------------------------------------------


@pytest.mark.parametrize("dataset", ["presence_weekly", "od_monthly", *MPESA])
def test_dp_manifests_carry_the_scale(dataset: str) -> None:
    n = get_config().synth.scale_n
    for m in _manifests(dataset):
        assert m["scale_n"] == n
        assert f"value x {n}" in str(m["scale_note"]) and "[F-19]" in str(m["scale_note"])


def national_margin_95(n_units: int, noise_scale: float) -> float:
    """95% margin of a sum of n_units independent Laplace(noise_scale) draws (normal approx.):
    each draw has variance 2 b^2, so the sum has sd b * sqrt(2 n)."""
    return 1.959964 * noise_scale * float(np.sqrt(2 * n_units))


def test_released_national_presence_sum_matches_truth_within_margin() -> None:
    """Released national sum vs the synthetic truth it was drawn from (raw world, local only).

    Each week's released sum should sit inside its 95% margin about 95% of the time; with 104
    weeks a handful outside is expected, so the test asks for at least 85% inside and none
    beyond 4 sd. Truth per week = rows in the week's row group minus outage-unobserved nulls."""
    raw = REPO_ROOT / "data" / "raw_synthetic" / "weekly_presence_truth.parquet"
    if not raw.exists():
        pytest.skip("raw synthetic world not built (run `make synth`)")
    meta = pq.ParquetFile(raw).metadata
    col = meta.schema.names.index("unit_id")
    truth = [
        meta.row_group(w).num_rows - meta.row_group(w).column(col).statistics.null_count
        for w in range(meta.num_row_groups)
    ]
    start = get_config().synth.history_start_monday
    inside, z_max = 0, 0.0
    manifests = _manifests("presence_weekly")
    for m in manifests:
        week = (pd.Timestamp(str(m["period_start"])).date() - start).days // 7
        stem = f"{m['period_start']}__{m['release_id']}"
        released = int(
            pd.read_parquet(RELEASES / "presence_weekly" / f"{stem}.parquet")["value"].sum()
        )
        b = float(m["noise_scale"])  # type: ignore[arg-type]
        n_units = int(m["rows"])  # type: ignore[call-overload]
        margin = national_margin_95(n_units, b)
        diff = released - truth[week]
        inside += abs(diff) <= margin
        z_max = max(z_max, abs(diff) / (b * np.sqrt(2 * n_units)))
    print(f"SYNTHETIC national presence: {inside}/{len(manifests)} weeks inside the 95% margin")
    assert inside >= 0.85 * len(manifests)
    assert z_max < 4
