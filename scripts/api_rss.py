"""Measure API memory after warm-up (P09). Run: `uv run python scripts/api_rss.py`.

Starts the app in this process, makes the typical calls of the demo twice (warm-up, then a
second pass), and prints RSS figures as JSON on the last line. Used by tests/api and docs/perf.md.
"""

import datetime as dt
import json
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

from mosaic.api.main import create_app
from mosaic.api.settings import Settings
from mosaic.config import get_config


def rss_mb(field: str = "VmRSS") -> float:
    """VmRSS = now; VmHWM = this process's peak. (ru_maxrss is not used: on Linux it keeps
    the parent's peak across fork/exec, so a run started from pytest would report pytest.)"""
    for line in Path("/proc/self/status").read_text().splitlines():
        if line.startswith(f"{field}:"):
            return int(line.split()[1]) / 1024
    return float("nan")


CALLS = [
    ("GET", "/api/v1/health", {}),
    ("GET", "/api/v1/geo/counties", {}),
    ("GET", "/api/v1/geo/units", {}),
    ("GET", "/api/v1/releases", {"page": 3}),
    ("GET", "/api/v1/presence", {"week": "2025-08-04"}),
    ("GET", "/api/v1/presence/series", {"unit_id": "U-125"}),
    ("GET", "/api/v1/od", {"month": "2025-08", "top": 50}),
    ("GET", "/api/v1/network", {"week": "2025-08-04"}),
    ("GET", "/api/v1/mpesa", {}),
    ("GET", "/api/v1/mpesa/categories", {"county_code": "23"}),
    ("GET", "/api/v1/mpesa/value-bands", {}),
    ("GET", "/api/v1/mpesa/forecast", {}),
    ("GET", "/api/v1/twin/economic", {}),
    ("GET", "/api/v1/privacy/budget", {}),
    ("GET", "/api/v1/privacy/audit", {"limit": 50}),
    ("GET", "/api/v1/report/national", {}),
]


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        settings = Settings.from_env(runtime_audit_path=Path(tmp) / "audit_runtime.jsonl")
        start = rss_mb()
        with TestClient(create_app(settings)) as client:
            after_import = rss_mb()
            for _ in range(2):
                for method, path, params in CALLS:
                    assert client.request(method, path, params=params).status_code == 200
                # every presence week, to fill the table cache to its limit
                for week in range(get_config().synth.history_weeks):
                    client.get("/api/v1/presence", params={"week": _week(week)})
            warm = rss_mb()
        peak = rss_mb("VmHWM")
    print(
        json.dumps(
            {
                "rss_at_start_mb": round(start, 1),
                "rss_after_app_mb": round(after_import, 1),
                "rss_after_warm_up_mb": round(warm, 1),
                "peak_rss_mb": round(peak, 1),
                "calls_per_pass": len(CALLS) + get_config().synth.history_weeks,
            }
        )
    )


def _week(i: int) -> str:
    start = get_config().synth.history_start_monday
    return (start + dt.timedelta(weeks=i)).isoformat()


if __name__ == "__main__":
    main()
