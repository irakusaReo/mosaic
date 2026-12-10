"""P19 decision 3: the private audit key never reaches stdout unless explicitly exported, and
never sits in a tracked file."""

from __future__ import annotations

import re
import stat
import subprocess
from pathlib import Path

import pytest

from mosaic import audit
from mosaic.cli import main
from mosaic.config import REPO_ROOT


@pytest.fixture
def keypaths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    priv, pub = tmp_path / ".keys" / "audit_ed25519", tmp_path / "audit_pubkey.pem"
    monkeypatch.setattr(audit, "PRIVATE_KEY_PATH", priv)
    monkeypatch.setattr(audit, "PUBLIC_KEY_PATH", pub)
    monkeypatch.delenv(audit.KEY_ENV, raising=False)
    return priv, pub


def test_keygen_prints_only_the_public_key_path(
    keypaths: tuple[Path, Path], capsys: pytest.CaptureFixture[str]
) -> None:
    priv, pub = keypaths
    assert main(["audit", "keygen"]) == 0
    out = capsys.readouterr().out
    secret = priv.read_text().strip()
    assert secret not in out and secret.rstrip("=") not in out
    assert str(pub) in out
    assert stat.S_IMODE(priv.stat().st_mode) == 0o600


def test_export_key_needs_the_explicit_flag(
    keypaths: tuple[Path, Path], capsys: pytest.CaptureFixture[str]
) -> None:
    priv, _ = keypaths
    main(["audit", "keygen"])
    capsys.readouterr()
    assert main(["audit", "export-key"]) != 0
    assert priv.read_text().strip() not in capsys.readouterr().out
    assert main(["audit", "export-key", "--base64"]) == 0
    assert capsys.readouterr().out.strip() == priv.read_text().strip()


PEM_PRIVATE = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")
ENV_ASSIGN = re.compile(rf"{audit.KEY_ENV}\s*[=:]\s*['\"]?[A-Za-z0-9+/]{{40,}}={{0,2}}")


def test_no_private_key_in_tracked_files() -> None:
    files = subprocess.run(
        ["git", "ls-files", "-z"], cwd=REPO_ROOT, capture_output=True, check=True
    ).stdout.split(b"\0")
    local = REPO_ROOT / ".keys" / "audit_ed25519"
    secret = local.read_text().strip() if local.exists() else None
    bad = []
    for name in filter(None, files):
        path = REPO_ROOT / name.decode()
        if not path.is_file():
            continue
        text = path.read_bytes().decode("utf-8", "replace")
        if (
            PEM_PRIVATE.search(text)
            or ENV_ASSIGN.search(text)
            or (secret and (secret in text or secret.rstrip("=") in text))
        ):
            bad.append(path.name)
    assert bad == []
