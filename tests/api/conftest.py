"""API test fixtures: the real committed releases, a temporary runtime audit log."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from mosaic.api.main import create_app
from mosaic.api.settings import Settings


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings.from_env(runtime_audit_path=tmp_path / "runtime" / "audit_runtime.jsonl")


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as c:
        yield c
