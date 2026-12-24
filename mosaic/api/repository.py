"""Read-only access to committed releases, geo and artefact files, with LRU caches.

The API never computes anything that needs noise: it reads files written by `make releases`.
"""

from __future__ import annotations

import datetime as dt
import json
import re
from functools import cached_property, lru_cache
from pathlib import Path
from typing import Any

import pandas as pd

from mosaic.api.settings import Settings
from mosaic.calibration.economy import BANDS, CATEGORY, INDEX, CountySeries, load_series
from mosaic.config import get_config

DATASETS = (
    "presence_weekly",
    "od_monthly",
    INDEX,
    CATEGORY,
    BANDS,
    "network_weekly",
)
AUDIT_LOG = "audit.log.jsonl"
LEDGER = "budget_ledger.json"
FACT_ROW = re.compile(r"^\|\s*(F-\d+)\s*\|(.+)\|(.+)\|\s*$")


class Repository:
    def __init__(self, settings: Settings) -> None:
        self.s = settings
        self.table = lru_cache(maxsize=get_config().api.table_cache_size)(self._read_table)

    # --- catalogue ---------------------------------------------------------------------

    @cached_property
    def manifests(self) -> list[dict[str, Any]]:
        out = [
            json.loads(p.read_text(encoding="utf-8"))
            for name in DATASETS
            for p in (self.s.releases_dir / name).glob("*.manifest.json")
        ]
        return sorted(out, key=lambda m: (DATASETS.index(m["dataset"]), m["period_start"]))

    @cached_property
    def by_id(self) -> dict[str, dict[str, Any]]:
        return {m["release_id"]: m for m in self.manifests}

    def of(self, dataset: str) -> list[dict[str, Any]]:
        return [m for m in self.manifests if m["dataset"] == dataset]

    def find(self, dataset: str, day: dt.date) -> dict[str, Any] | None:
        iso = day.isoformat()
        for m in self.of(dataset):
            if m["period_start"] <= iso <= m["period_end"]:
                return m
        return None

    def path(self, release_id: str, fmt: str) -> Path:
        m = self.by_id[release_id]
        return self.s.releases_dir / m["dataset"] / f"{m['period_start']}__{release_id}.{fmt}"

    def _read_table(self, release_id: str) -> pd.DataFrame:
        return pd.read_parquet(self.path(release_id, "parquet"))

    @cached_property
    def presence_all(self) -> pd.DataFrame:
        cols = ["unit_id", "value", "display_value", "ci95_halfwidth"]
        frames = []
        for m in self.of("presence_weekly"):
            df = pd.read_parquet(self.path(m["release_id"], "parquet"), columns=cols)
            frames.append(df.assign(week=m["period_start"], release_id=m["release_id"]))
        return pd.concat(frames, ignore_index=True)

    # --- M-PESA releases as county arrays (ADR 0012); small, so all of them stay in memory --

    @lru_cache(maxsize=3)  # noqa: B019  (one Repository per app)
    def economy(self, dataset: str) -> CountySeries:
        return load_series(dataset, self.s.releases_dir)

    @cached_property
    def economic_forecasts(self) -> pd.DataFrame | None:
        path = self.s.artifacts_dir / "ai" / "economic_forecasts.parquet"
        if not path.exists():
            return None
        df = pd.read_parquet(path)
        df["week"] = df["week"].astype(str)
        return df

    # --- AI artefacts (04), read-only ---------------------------------------------------

    def artifact(self, name: str) -> dict[str, Any] | None:
        return self._artifact(name)

    @lru_cache(maxsize=8)  # noqa: B019  (one Repository per app)
    def _artifact(self, name: str) -> dict[str, Any] | None:
        path = self.s.artifacts_dir / "ai" / name
        if not path.exists():
            return None
        return dict(json.loads(path.read_text(encoding="utf-8")))

    # --- twin calibrations (05 §1), read-only; LRU of 10 counties (05 §6) --------------

    def twin(self, county_code: int) -> dict[str, Any] | None:
        return self._twin(county_code)

    @lru_cache(maxsize=10)  # noqa: B019  (one Repository per app)
    def _twin(self, county_code: int) -> dict[str, Any] | None:
        path = self.s.artifacts_dir / "twin" / f"{county_code}.json"
        if not path.exists():
            return None
        return dict(json.loads(path.read_text(encoding="utf-8")))

    @cached_property
    def twin_index(self) -> list[dict[str, Any]]:
        """One small row per county: read each file once at first use, keep no cohorts."""
        rows = []
        for code in range(1, 48):
            path = self.s.artifacts_dir / "twin" / f"{code}.json"
            if not path.exists():
                rows.append({"county_code": code, "status": "not built"})
                continue
            doc = json.loads(path.read_text(encoding="utf-8"))
            rows.append(
                {
                    "county_code": code,
                    "county_name": doc["meta"]["county_name"],
                    "status": "calibrated",
                    "calibrated_at": doc["meta"]["calibrated_at"],
                    "n_agents": doc["population"]["n_agents"],
                    "n_units": len(doc["units"]),
                    "population": doc["population"]["P_c"],
                    "drought_method": doc["drought"]["method"],
                    "release_ids": doc["meta"]["release_ids"],
                }
            )
        return rows

    @cached_property
    def forecasts(self) -> pd.DataFrame | None:
        path = self.s.artifacts_dir / "ai" / "forecasts.parquet"
        if not path.exists():
            return None
        df = pd.read_parquet(path)
        df["week"] = df["week"].astype(str)
        return df

    # --- reference data ----------------------------------------------------------------

    @cached_property
    def units(self) -> pd.DataFrame:
        cols = ["unit_id", "unit_name", "county_code", "merged"]
        return pd.read_parquet(self.s.geo_dir / "release_units.parquet", columns=cols)

    @cached_property
    def counties(self) -> dict[int, str]:
        u = pd.read_parquet(
            self.s.geo_dir / "units.parquet", columns=["county_code", "county_name"]
        )
        pairs = u.drop_duplicates().sort_values("county_code")
        return {
            int(c): str(n) for c, n in zip(pairs["county_code"], pairs["county_name"], strict=True)
        }

    @lru_cache(maxsize=4)  # noqa: B019  (one Repository per app)
    def geojson(self, name: str) -> dict[str, Any]:
        return dict(json.loads((self.s.geo_dir / name).read_text(encoding="utf-8")))

    @cached_property
    def facts(self) -> list[dict[str, str]]:
        out = []
        for line in self.s.facts_path.read_text(encoding="utf-8").splitlines():
            if m := FACT_ROW.match(line):
                out.append({"id": m[1], "fact": m[2].strip(), "source": m[3].strip()})
        return out

    @cached_property
    def facts_last_verified(self) -> str | None:
        text = self.s.facts_path.read_text(encoding="utf-8")
        m = re.search(r"Last verified:\s*([^(.\n]+)", text)
        return m[1].strip() if m else None

    # --- privacy -----------------------------------------------------------------------

    @cached_property
    def ledger(self) -> dict[str, Any]:
        return dict(json.loads((self.s.releases_dir / LEDGER).read_text(encoding="utf-8")))

    @property
    def committed_audit(self) -> Path:
        return self.s.releases_dir / AUDIT_LOG

    @property
    def public_key_path(self) -> Path:
        return self.s.releases_dir / "audit_pubkey.pem"

    def audit_entries(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for path in (self.committed_audit, self.s.runtime_audit_path):
            if path.exists():
                out += [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]
        return out
