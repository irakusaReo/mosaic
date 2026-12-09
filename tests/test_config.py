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
    assert len(cfg.synth.events) == 4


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
        ("mpesa_index_weekly", 0.25, 20, 13.0, "weekly"),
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


def test_mpesa_is_restricted_with_lag() -> None:
    ds = get_config().dp.datasets["mpesa_index_weekly"]
    assert ds.restricted is True
    assert ds.lag_weeks == 4
