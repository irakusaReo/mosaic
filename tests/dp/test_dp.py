"""mosaic.dp: OpenDP mechanisms, contribution bounding and the budget ledger (02 §3-5)."""

import json
import math

import numpy as np
import pandas as pd
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from mosaic.config import get_config
from mosaic.dp import (
    BudgetExceeded,
    BudgetLedger,
    bound_contributions,
    ci95,
    clip_and_sum,
    count_unknown_labels,
    joint_clip,
    joint_clip_and_sum,
    make_count_release,
    make_sum_release,
)

DATASETS = get_config().dp.datasets
CATEGORIES = [f"U-{i:03d}" for i in range(5)]


# --- privacy maps (asserted at construction; re-checked here with config values) -----------


@pytest.mark.parametrize("name", ["presence_weekly", "od_monthly"])
def test_count_release_privacy_map_matches_config(name: str) -> None:
    ds = DATASETS[name]
    rel = make_count_release(CATEGORIES, ds.contributions, ds.epsilon)
    assert rel.measurement.map(d_in=ds.contributions) <= ds.epsilon + 1e-12
    assert rel.scale == pytest.approx(ds.contributions / ds.epsilon)


def test_sum_release_privacy_map_matches_config() -> None:
    ds = DATASETS["mpesa_index_weekly"]
    rel = make_sum_release(47, clip=ds.contributions, epsilon=ds.epsilon)
    assert rel.measurement.map(d_in=float(ds.contributions)) <= ds.epsilon + 1e-12
    assert rel.scale == pytest.approx(ds.contributions / ds.epsilon)


@pytest.mark.parametrize(
    ("dataset", "cells"), [("mpesa_category_weekly", 5), ("mpesa_bands_monthly", 5)]
)
def test_joint_release_privacy_map_matches_config(dataset: str, cells: int) -> None:
    """The whole county x cell vector costs one epsilon: L1 sensitivity = the joint clip."""
    ds = DATASETS[dataset]
    rel = make_sum_release(47 * cells, clip=ds.contributions, epsilon=ds.epsilon)
    assert rel.measurement.map(d_in=float(ds.contributions)) <= ds.epsilon + 1e-12
    assert rel.scale == pytest.approx(ds.contributions / ds.epsilon)


@settings(max_examples=200, deadline=None)
@given(
    rows=st.lists(st.lists(st.integers(0, 5000), min_size=5, max_size=5), min_size=1, max_size=30),
    clip=st.sampled_from([20.0, 40.0]),
)
def test_removing_any_line_moves_the_joint_sums_by_at_most_the_clip(
    rows: list[list[int]], clip: float
) -> None:
    v = np.array(rows)
    idx = [i % 3 for i in range(len(v))]
    full = joint_clip_and_sum(v, idx, 3, clip)
    for i in range(len(v)):
        keep = np.arange(len(v)) != i
        without = joint_clip_and_sum(v[keep], [g for j, g in enumerate(idx) if j != i], 3, clip)
        assert np.abs(full - without).sum() <= clip * (1 + 1e-9)


def test_joint_clip_keeps_the_mix_and_leaves_small_rows_alone() -> None:
    out = joint_clip(np.array([[1, 2, 3], [60, 30, 10], [0, 0, 0]]), 20.0)
    assert out[0].tolist() == [1, 2, 3]
    assert out[1].tolist() == pytest.approx([12, 6, 2])
    assert out[2].tolist() == [0, 0, 0]


def test_construction_refuses_a_map_above_epsilon(monkeypatch: pytest.MonkeyPatch) -> None:
    import mosaic.dp.mechanisms as mech

    monkeypatch.setattr(mech, "_count_scale", lambda c, e: c / e / 2)  # half the noise
    with pytest.raises(mech.PrivacyMapError):
        mech.make_count_release(CATEGORIES, 1, 0.25)


# --- noise distribution ------------------------------------------------------------------


def test_count_noise_std_is_sqrt2_scale() -> None:
    ds = DATASETS["presence_weekly"]
    rel = make_count_release(CATEGORIES, ds.contributions, ds.epsilon)
    truth = np.array([50, 0, 3, 20, 7])
    labels = [c for c, n in zip(CATEGORIES, truth, strict=True) for _ in range(n)]
    # 2,000 releases x 5 categories = 10,000 noise draws (std of the sample std ~1%)
    draws = (np.array([rel.release(labels) for _ in range(2000)]) - truth).ravel()
    expected = math.sqrt(2) * rel.scale
    print(f"count noise std {draws.std():.3f} vs sqrt(2)*scale {expected:.3f}")
    assert draws.std() == pytest.approx(expected, rel=0.05)


def test_sum_noise_std_is_sqrt2_scale() -> None:
    ds = DATASETS["mpesa_index_weekly"]
    rel = make_sum_release(4, clip=ds.contributions, epsilon=ds.epsilon)
    truth = np.array([100.0, 0.0, 0.0, 0.0])
    draws = np.array([rel.release(list(truth)) for _ in range(2000)])
    noise = (draws - truth).ravel()  # 2,000 releases x 4 = 8,000 draws
    expected = math.sqrt(2) * rel.scale
    print(f"sum noise std {noise.std():.2f} vs sqrt(2)*scale {expected:.2f}")
    assert noise.std() == pytest.approx(expected, rel=0.05)


# --- the unknown bucket ------------------------------------------------------------------


def test_raw_measurement_appends_an_unknown_bucket() -> None:
    rel = make_count_release(CATEGORIES, 1, 0.25)
    assert len(rel.measurement(["U-000"])) == len(CATEGORIES) + 1


def test_release_drops_unknown_bucket() -> None:
    rel = make_count_release(CATEGORIES, 1, 0.25)
    out = rel.release(["U-001", "U-002"])
    assert out.shape == (len(CATEGORIES),)
    assert out.dtype.kind == "i"


def test_release_rejects_labels_outside_public_keys() -> None:
    rel = make_count_release(CATEGORIES, 1, 0.25)
    assert count_unknown_labels(["U-000", "nope", "nope"], CATEGORIES) == 2
    with pytest.raises(ValueError, match="2 labels outside"):
        rel.release(["U-000", "nope", "nope"])


def test_sum_release_checks_length() -> None:
    rel = make_sum_release(3, clip=20, epsilon=0.25)
    with pytest.raises(ValueError):
        rel.release([1.0, 2.0])


# --- accuracy -----------------------------------------------------------------------------


def test_ci95_uses_opendp_accuracy() -> None:
    assert ci95(4.0) == pytest.approx(4 * math.log(20), rel=1e-9)
    assert ci95(4.0) == pytest.approx(11.98, abs=0.01)


# --- contribution bounding ---------------------------------------------------------------


def test_bound_contributions_keeps_first_n_by_week() -> None:
    df = pd.DataFrame(
        {"sim_idx": [1, 1, 1, 2, 1, 2], "week": [3, 1, 2, 0, 0, 5], "v": list("abcdef")}
    )
    out = bound_contributions(df, "sim_idx", 2)
    assert out.groupby("sim_idx").size().to_dict() == {1: 2, 2: 2}
    assert sorted(out.loc[out["sim_idx"] == 1, "week"]) == [0, 1]
    assert out.equals(bound_contributions(df.sample(frac=1, random_state=3), "sim_idx", 2))


def test_bound_contributions_rejects_bad_bound() -> None:
    with pytest.raises(ValueError):
        bound_contributions(pd.DataFrame({"k": [1], "week": [0]}), "k", 0)


# --- budget ledger -----------------------------------------------------------------------


def _ledger() -> BudgetLedger:
    return BudgetLedger.from_config(get_config())


def test_ledger_exactly_hitting_the_cap_passes_then_one_more_fails() -> None:
    led = _ledger()
    for i in range(52):  # 52 x 0.25 = 13.0 = presence cap
        led.charge("presence_weekly", 2025, 0.25, f"MOS-PRS-{i}")
    assert led.spent("presence_weekly", 2025) == 13.0
    with pytest.raises(BudgetExceeded):
        led.charge("presence_weekly", 2025, 0.25, "MOS-PRS-over")
    assert len(led.entries) == 52  # the refused charge left no entry


def test_ledger_no_float_drift_over_52_charges() -> None:
    led = _ledger()
    for i in range(52):
        led.charge("presence_weekly", 2025, 0.25, f"r{i}")
    assert led.spent_milli("presence_weekly", 2025) == 13_000


def test_ledger_tenths_do_not_drift() -> None:
    assert 0.1 + 0.1 + 0.1 > 0.3  # plain floats drift past the cap
    led = BudgetLedger({"x": 0.3})
    for i in range(3):
        led.charge("x", 2025, 0.1, f"r{i}")  # exactly the cap: must pass
    assert led.spent("x", 2025) == 0.3
    with pytest.raises(BudgetExceeded):
        led.charge("x", 2025, 0.001, "over")


def test_ledger_years_are_separate() -> None:
    led = _ledger()
    led.charge("od_monthly", 2025, 6.0, "a")
    led.charge("od_monthly", 2026, 0.5, "b")
    with pytest.raises(BudgetExceeded):
        led.charge("od_monthly", 2025, 0.5, "c")


def test_ledger_network_entries_are_zero_epsilon_and_uncapped() -> None:
    led = _ledger()
    for i in range(500):
        led.charge("network_weekly", 2025, 0.0, f"n{i}")
    with pytest.raises(ValueError):
        led.charge("network_weekly", 2025, 0.25, "dp-on-uncapped")
    with pytest.raises(ValueError):
        led.charge("presence_weekly", 2025, -0.25, "negative")


def test_ledger_rejects_sub_milli_epsilon() -> None:
    with pytest.raises(ValueError):
        _ledger().charge("presence_weekly", 2025, 0.0001, "tiny")


def test_ledger_is_append_only() -> None:
    led = _ledger()
    led.charge("presence_weekly", 2025, 0.25, "a")
    with pytest.raises(AttributeError):
        led.entries.append({})  # type: ignore[attr-defined]
    with pytest.raises(TypeError):
        led.entries[0]["epsilon"] = 0.0  # type: ignore[index]
    with pytest.raises(ValueError, match="duplicate"):
        led.charge("presence_weekly", 2025, 0.25, "a")


def test_ledger_json_shape_and_round_trip() -> None:
    led = _ledger()
    led.charge("presence_weekly", 2025, 0.25, "MOS-PRS-20250106-aaaaaa", period_start="2025-01-06")
    led.charge("network_weekly", 2025, 0.0, "MOS-NET-20250106-bbbbbb", period_start="2025-01-06")
    doc = json.loads(led.to_json())
    assert doc["version"] == 1
    assert doc["datasets"]["presence_weekly"] == {
        "cap": 13.0,
        "by_year": {"2025": {"spent": 0.25, "releases": 1}},
    }
    assert doc["entries"][0] == {
        "release_id": "MOS-PRS-20250106-aaaaaa",
        "dataset": "presence_weekly",
        "period_start": "2025-01-06",
        "epsilon": 0.25,
        "year": 2025,
    }
    again = BudgetLedger.from_json(led.to_json())
    assert again.to_json() == led.to_json()


def test_clip_and_sum_bounds_each_row() -> None:
    out = clip_and_sum([5, 50, 3, -4], [0, 0, 2, 1], n_categories=3, clip=20)
    assert out.tolist() == [25.0, 0.0, 3.0]
    with pytest.raises(ValueError):
        clip_and_sum([1.0], [3], n_categories=3, clip=20)


def test_ledger_load_rejects_raised_cap_and_overspend() -> None:
    cfg_caps = {n: d.annual_cap for n, d in DATASETS.items()}
    led = _ledger()
    led.charge("od_monthly", 2025, 0.5, "a")
    doc = json.loads(led.to_json())
    doc["datasets"]["od_monthly"]["cap"] = 99.0
    with pytest.raises(ValueError, match="differ from config"):
        BudgetLedger.from_json(json.dumps(doc), expected_caps=cfg_caps)
    doc["datasets"]["od_monthly"]["cap"] = 6.0
    doc["entries"] += [
        {
            "release_id": f"x{i}",
            "dataset": "od_monthly",
            "period_start": None,
            "epsilon": 0.5,
            "year": 2025,
        }
        for i in range(12)
    ]
    with pytest.raises(BudgetExceeded):
        BudgetLedger.from_json(json.dumps(doc), expected_caps=cfg_caps)


def test_budget_error_points_to_rebuild_all() -> None:
    """P19 decision 2: `make all` stays strict; the error names the explicit redraw."""
    led = _ledger()
    for i in range(52):
        led.charge("presence_weekly", 2025, 0.25, f"MOS-PRS-{i}")
    with pytest.raises(BudgetExceeded, match="make rebuild-all"):
        led.charge("presence_weekly", 2025, 0.25, "MOS-PRS-over")
