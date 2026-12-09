"""Shared pytest plugins."""

# sim_idx_values: the only fixture that loads sims.parquet (leak scanner sim_idx check)
pytest_plugins = ["mosaic.releases.testing"]
