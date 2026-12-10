"""04 hard rule: the AI layer and calibration read published releases, seed and geo only."""

from __future__ import annotations

import ast
from pathlib import Path

from mosaic.calibration import inputs

PACKAGE = Path(__file__).resolve().parents[2] / "mosaic"
FORBIDDEN = ("mosaic.synth", "mosaic.dp", "mosaic.releases", "mosaic.api", "mosaic.twin")


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            out.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            out.add(node.module)
    return out


def test_ai_and_calibration_never_import_the_generator_or_engines() -> None:
    files = sorted((PACKAGE / "ai").rglob("*.py")) + sorted((PACKAGE / "calibration").rglob("*.py"))
    assert files
    bad = {
        str(f.relative_to(PACKAGE)): sorted(m for m in _imports(f) if m.startswith(FORBIDDEN))
        for f in files
    }
    assert {k: v for k, v in bad.items() if v} == {}


def test_inputs_point_at_published_folders_only() -> None:
    root = PACKAGE.parent / "data"
    allowed = {root / "releases", root / "geo", root / "seed"}
    for p in inputs.INPUT_DIRS:
        assert p in allowed, p
    assert root / "artifacts" / "ai" == inputs.ARTIFACTS_DIR
