"""Budget check for `make verify`: the ledger replays within its caps and matches the files."""

from __future__ import annotations

import json
import sys

from mosaic.config import get_config
from mosaic.dp import BudgetLedger
from mosaic.releases.build import DATASET_CODES, LEDGER_NAME, RELEASES_DIR


def main() -> int:
    caps = {n: d.annual_cap for n, d in get_config().dp.datasets.items()}
    ledger = BudgetLedger.from_json(
        (RELEASES_DIR / LEDGER_NAME).read_text(encoding="utf-8"), expected_caps=caps
    )
    in_ledger = {str(e["release_id"]) for e in ledger.entries}
    on_disk = {
        str(json.loads(p.read_text(encoding="utf-8"))["release_id"])
        for name in DATASET_CODES
        for p in (RELEASES_DIR / name).glob("*.manifest.json")
    }
    if in_ledger != on_disk:
        print(f"budget check FAILED: {len(in_ledger ^ on_disk)} releases differ")
        return 1
    print(f"budget check: OK ({len(in_ledger)} releases, every charge within its cap)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
