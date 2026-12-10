"""Runtime settings for the API, from MOSAIC_* environment variables (see .env.example)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from mosaic.config import REPO_ROOT, get_config

DATA = REPO_ROOT / "data"


@dataclass(frozen=True)
class Settings:
    releases_dir: Path = DATA / "releases"
    geo_dir: Path = DATA / "geo"
    artifacts_dir: Path = DATA / "artifacts"
    facts_path: Path = REPO_ROOT / "docs" / "VERIFIED_FACTS.md"
    runtime_audit_path: Path = DATA / "runtime" / "audit_runtime.jsonl"
    allowed_origins: tuple[str, ...] = ()
    llm_mode: str = "extractive"
    ollama_base_url: str = ""
    version: str = "0"
    extra: dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_env(cls, **overrides: object) -> Settings:
        cfg = get_config()
        env = os.environ
        origins = list(cfg.api.default_origins)
        for o in env.get("MOSAIC_ALLOWED_ORIGINS", "").split(","):
            if o.strip() and o.strip() not in origins:
                origins.append(o.strip())
        values: dict[str, object] = {
            "allowed_origins": tuple(origins),
            "llm_mode": env.get("MOSAIC_LLM_PROVIDER", cfg.ai.ask.provider_default),
            "ollama_base_url": env.get("MOSAIC_OLLAMA_BASE_URL", cfg.ai.ask.ollama_base_url),
            "version": _version(),
        }
        if "MOSAIC_DATA_DIR" in env:
            base = Path(env["MOSAIC_DATA_DIR"])
            values |= {
                "releases_dir": base / "releases",
                "geo_dir": base / "geo",
                "artifacts_dir": base / "artifacts",
                "runtime_audit_path": base / "runtime" / "audit_runtime.jsonl",
            }
        if "MOSAIC_RUNTIME_AUDIT_PATH" in env:
            values["runtime_audit_path"] = Path(env["MOSAIC_RUNTIME_AUDIT_PATH"])
        values |= overrides
        return cls(**values)  # type: ignore[arg-type]


def _version() -> str:
    from importlib.metadata import PackageNotFoundError, version

    try:
        return version("mosaic")
    except PackageNotFoundError:
        return "0"
