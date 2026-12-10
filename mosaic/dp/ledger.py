"""Privacy budget ledger (02 §5). Pure: (de)serialises JSON text; never touches files.

Epsilon is held as integer milli-epsilon, so 52 x 0.25 is exactly 13.0 and caps are exact.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any

from mosaic.config import MosaicConfig

MILLI = 1000
VERSION = 1


class BudgetExceeded(RuntimeError):
    """A release would push a dataset's yearly spend above its cap."""


def to_milli(epsilon: float) -> int:
    milli = round(epsilon * MILLI)
    if milli < 0 or abs(epsilon * MILLI - milli) > 1e-6:
        raise ValueError(f"epsilon {epsilon} must be >= 0 and a whole number of milli-epsilon")
    return milli


@dataclass
class BudgetLedger:
    """Append-only ledger. Datasets without a cap may only be charged epsilon = 0."""

    caps: Mapping[str, float]
    _entries: list[dict[str, Any]] = field(default_factory=list)

    @classmethod
    def from_config(cls, cfg: MosaicConfig) -> BudgetLedger:
        return cls({name: ds.annual_cap for name, ds in cfg.dp.datasets.items()})

    @property
    def entries(self) -> tuple[Mapping[str, Any], ...]:
        return tuple(MappingProxyType(e) for e in self._entries)

    def spent_milli(self, dataset: str, year: int) -> int:
        return sum(
            to_milli(e["epsilon"])
            for e in self._entries
            if e["dataset"] == dataset and e["year"] == year
        )

    def spent(self, dataset: str, year: int) -> float:
        return self.spent_milli(dataset, year) / MILLI

    def charge(
        self,
        dataset: str,
        year: int,
        epsilon: float,
        release_id: str,
        period_start: str | None = None,
    ) -> None:
        eps_m = to_milli(epsilon)
        if any(e["release_id"] == release_id for e in self._entries):
            raise ValueError(f"duplicate release_id {release_id}")
        if dataset not in self.caps:
            if eps_m != 0:
                raise ValueError(f"{dataset} has no cap, so only epsilon = 0 entries are allowed")
        else:
            cap_m = to_milli(self.caps[dataset])
            spent_m = self.spent_milli(dataset, year)
            if spent_m + eps_m > cap_m:
                raise BudgetExceeded(
                    f"{dataset} {year}: spent {spent_m / MILLI} + {eps_m / MILLI} "
                    f"> cap {cap_m / MILLI}. The budget is spent: `make all` only runs from a "
                    "clean tree. To redraw every release (new DP noise), run `make rebuild-all` "
                    "and commit releases, AI artefacts and twin calibrations together."
                )
        self._entries.append(
            {
                "release_id": release_id,
                "dataset": dataset,
                "period_start": period_start,
                "epsilon": eps_m / MILLI,
                "year": year,
            }
        )

    def to_dict(self) -> dict[str, Any]:
        datasets: dict[str, Any] = {}
        for name, cap in self.caps.items():
            years = sorted({e["year"] for e in self._entries if e["dataset"] == name})
            datasets[name] = {
                "cap": cap,
                "by_year": {
                    str(y): {
                        "spent": self.spent(name, y),
                        "releases": sum(
                            1 for e in self._entries if e["dataset"] == name and e["year"] == y
                        ),
                    }
                    for y in years
                },
            }
        return {
            "version": VERSION,
            "datasets": datasets,
            "entries": [dict(e) for e in self._entries],
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=1, sort_keys=False)

    @classmethod
    def from_json(cls, text: str, expected_caps: Mapping[str, float] | None = None) -> BudgetLedger:
        """Rebuild by replaying every entry, so a stored ledger over its cap fails to load.

        Pass `expected_caps` (from config) so a ledger file cannot quietly raise a cap.
        """
        doc = json.loads(text)
        if doc.get("version") != VERSION:
            raise ValueError(f"unsupported ledger version {doc.get('version')}")
        caps = {name: float(d["cap"]) for name, d in doc["datasets"].items()}
        if expected_caps is not None and caps != dict(expected_caps):
            raise ValueError(f"ledger caps {caps} differ from config {dict(expected_caps)}")
        ledger = cls(caps)
        for e in doc["entries"]:
            ledger.charge(
                e["dataset"],
                int(e["year"]),
                float(e["epsilon"]),
                e["release_id"],
                e.get("period_start"),
            )
        return ledger
