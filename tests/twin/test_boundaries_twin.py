"""Privacy boundary (CLAUDE.md §4): the twin reads releases, AI artefacts, geo and config only."""

from __future__ import annotations

import ast
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[2] / "mosaic"
FORBIDDEN = ("mosaic.synth", "mosaic.dp", "mosaic.releases", "mosaic.api")


def _imports(path: Path) -> set[str]:
    out: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            out.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            out.add(node.module)
    return out


def test_twin_never_imports_the_generator_or_engines() -> None:
    files = sorted((PACKAGE / "twin").rglob("*.py"))
    assert len(files) >= 3
    bad = {f.name: sorted(m for m in _imports(f) if m.startswith(FORBIDDEN)) for f in files}
    assert {k: v for k, v in bad.items() if v} == {}
    for f in files:
        assert "raw_synthetic" not in f.read_text(encoding="utf-8"), f


def test_runtime_model_needs_no_geospatial_stack() -> None:
    mods = _imports(PACKAGE / "twin" / "model.py")
    assert not {m for m in mods if m.split(".")[0] in ("shapely", "geopandas", "pyproj")}
