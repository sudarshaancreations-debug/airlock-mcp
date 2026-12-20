"""Pydantic settings, platformdirs config paths, and CWD untrusted config guard."""

from __future__ import annotations

import os
import tomllib
from pathlib import Path
from typing import Any

from platformdirs import user_config_dir
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class UntrustedConfigError(RuntimeError):
    """Raised when a configuration path resolves inside an untrusted CWD."""


def _is_within(path: Path, parent: Path) -> bool:
    """Case-insensitive on Windows drive letters, strict POSIX otherwise."""
    p_str = os.path.normcase(str(path.resolve()))
    parent_str = os.path.normcase(str(parent.resolve()))
    try:
        Path(p_str).relative_to(Path(parent_str))
        return True
    except ValueError:
        return False


def assert_trusted_config_path(config_path: Path, cwd: Path | None = None) -> Path:
    """Reject reading config files from CWD (`CWD_CONFIG_UNTRUSTED`)."""
    active_cwd = cwd or Path.cwd()
    if _is_within(config_path, active_cwd):
        raise UntrustedConfigError(
            f"CWD_CONFIG_UNTRUSTED: refusing to load config inside CWD ({config_path})"
        )
    return config_path


def resolve_config_file(
    explicit_path: Path | None = None,
    *,
    cwd: Path | None = None,
) -> Path:
    """Resolve `airlock/config.toml` via platformdirs with read-only `freefall` fallback."""
    if explicit_path is not None:
        return assert_trusted_config_path(explicit_path, cwd=cwd)

    airlock_cfg = Path(user_config_dir("airlock")) / "config.toml"
    if airlock_cfg.exists():
        return assert_trusted_config_path(airlock_cfg, cwd=cwd)

    freefall_fallback = Path(user_config_dir("freefall")) / "config.toml"
    if freefall_fallback.exists():
        return assert_trusted_config_path(freefall_fallback, cwd=cwd)

    return airlock_cfg


def load_toml_defaults(config_path: Path | None = None) -> dict[str, Any]:
    """Load TOML defaults if present, guarding against untrusted CWD configs."""
    target = resolve_config_file(config_path)
    if not target.exists():
        return {}
    assert_trusted_config_path(target)
    with target.open("rb") as f:
        return tomllib.load(f)


class StudioSettings(BaseSettings):
    """Runtime settings loaded from environment variables or `.env`."""

    model_config = SettingsConfigDict(
        env_prefix="FREEFALL_STUDIO_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    host: str = Field(default="127.0.0.1")
    port: int = Field(default=8787)
    brain_ws_url: str = Field(default="ws://127.0.0.1:8765/ws")
    data_dir: Path = Field(default_factory=lambda: Path(user_config_dir("airlock")))
    macros_dir: Path = Field(default=Path("macros"))
    default_provider: str = Field(default="ollama:local")
    default_mode: str = Field(default="dry-run")

    @property
    def db_path(self) -> Path:
        return self.data_dir.expanduser() / "studio.db"


def get_settings() -> StudioSettings:
    """Return a freshly loaded `StudioSettings` instance."""
    return StudioSettings()
