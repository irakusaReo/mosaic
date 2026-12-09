"""Privacy boundaries (CLAUDE.md §4, 08 Gate 0)."""

import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "mosaic"
FORBIDDEN = "raw_synthetic"
# Only these may mention the raw path: the generator, the release engine, and config.
ALLOWED = ("synth", "releases", "config.py")


def find_raw_mentions(package: Path) -> list[Path]:
    """Python files under `package` that mention raw_synthetic outside the allowed places."""
    hits = []
    for path in sorted(package.rglob("*.py")):
        rel = path.relative_to(package)
        if rel.parts[0] in ALLOWED:
            continue
        if FORBIDDEN in path.read_text(encoding="utf-8"):
            hits.append(rel)
    return hits


def test_scanner_flags_a_mention_outside_allowed_modules(tmp_path: Path) -> None:
    (tmp_path / "ai").mkdir()
    (tmp_path / "ai" / "leak.py").write_text('P = "data/raw_synthetic/sims.parquet"\n')
    (tmp_path / "synth").mkdir()
    (tmp_path / "synth" / "ok.py").write_text('P = "data/raw_synthetic"\n')
    (tmp_path / "config.py").write_text('P = "data/raw_synthetic"\n')
    assert find_raw_mentions(tmp_path) == [Path("ai/leak.py")]


def test_raw_synthetic_only_in_allowed_modules() -> None:
    assert find_raw_mentions(PACKAGE) == []


def test_import_linter_contracts_hold() -> None:
    exe = shutil.which("lint-imports")
    assert exe, "lint-imports not on PATH; run `uv sync`"
    result = subprocess.run(
        [exe, "--no-cache", str(ROOT / ".importlinter")],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
