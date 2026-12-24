"""mosaic.config: strict loading of config/mosaic.yaml."""

from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from mosaic.config import MosaicConfig, get_config, load_config

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "mosaic.yaml"


def test_get_config_loads_repo_config() -> None:
    cfg = get_config()
    assert isinstance(cfg, MosaicConfig)
    assert cfg.seed == 20261209
    assert cfg.synth.history_weeks == 104
    assert len(cfg.synth.events) == 5  # ADR 0012 adds the M-PESA price shock


def test_get_config_is_cached() -> None:
    assert get_config() is get_config()


def _write(tmp_path: Path, data: dict[str, object]) -> Path:
    path = tmp_path / "mosaic.yaml"
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    return path


def test_unknown_top_level_key_fails(tmp_path: Path) -> None:
    data = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    data["surprise"] = 1
    with pytest.raises(ValidationError):
        load_config(_write(tmp_path, data))


def test_unknown_nested_key_fails(tmp_path: Path) -> None:
    data = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    data["dp"]["datasets"]["presence_weekly"]["surprise"] = 1
    with pytest.raises(ValidationError):
        load_config(_write(tmp_path, data))


@pytest.mark.parametrize(
    ("name", "epsilon", "contributions", "annual_cap", "cadence"),
    [
        ("presence_weekly", 0.25, 1, 13.0, "weekly"),
        ("od_monthly", 0.5, 4, 6.0, "monthly"),
        ("mpesa_index_weekly", 0.05, 20, 2.6, "weekly"),
        ("mpesa_category_weekly", 0.10, 20, 5.2, "weekly"),
        ("mpesa_bands_monthly", 0.10, 40, 1.2, "monthly"),
    ],
)
def test_dp_datasets_have_02_section2_fields(
    name: str, epsilon: float, contributions: int, annual_cap: float, cadence: str
) -> None:
    ds = get_config().dp.datasets[name]
    assert (ds.epsilon, ds.contributions, ds.annual_cap, ds.cadence) == (
        epsilon,
        contributions,
        annual_cap,
        cadence,
    )


def test_every_mpesa_dataset_keeps_the_publication_lag() -> None:
    mpesa = {n: d for n, d in get_config().dp.datasets.items() if n.startswith("mpesa_")}
    assert len(mpesa) == 3
    assert all(d.lag_weeks == 4 for d in mpesa.values())


def test_total_epsilon_per_line_per_year_is_28() -> None:
    """ADR 0012 §2: presence 13 + OD 6 + M-PESA 9, stated plainly in the UI."""
    caps = {n: d.annual_cap for n, d in get_config().dp.datasets.items()}
    assert sum(caps.values()) == pytest.approx(28.0)
    assert sum(v for n, v in caps.items() if n.startswith("mpesa_")) == pytest.approx(9.0)


def test_economic_notice_is_the_adr_0012_text() -> None:
    assert get_config().economic.notice == (
        "Demo only, synthetic data. A real launch of M-PESA economic indicators would require "
        "consultation with CBK and KNBS, embargo and lag rules, and is market-sensitive."
    )
