"""Test helpers that touch the raw synthetic world (allowed only in mosaic.releases).

`sim_idx_values` is a pytest fixture: the leak scanner's sim_idx overlap check loads
sims.parquet here and nowhere else. It skips when the raw world has not been built (CI).
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pyarrow.parquet as pq
import pytest

from mosaic.releases.build import RAW_DIR


def load_sim_idx() -> np.ndarray[Any, Any] | None:
    path = RAW_DIR / "sims.parquet"
    if not path.exists():
        return None
    return pq.read_table(path, columns=["sim_idx"]).column(0).to_numpy()


@pytest.fixture(scope="session")
def sim_idx_values() -> np.ndarray[Any, Any]:
    ids = load_sim_idx()
    if ids is None:
        pytest.skip("raw synthetic world not built (run `make synth`)")
    return ids
