"""Pydantic settings and default filesystem paths for Freefall Studio."""

from __future__ import annotations

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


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
    data_dir: Path = Field(default=Path("~/.freefall-studio").expanduser())
    macros_dir: Path = Field(default=Path("macros"))
    default_provider: str = Field(default="fake:demo")
    default_mode: str = Field(default="dry-run")

    @property
    def db_path(self) -> Path:
        return self.data_dir.expanduser() / "studio.db"


def get_settings() -> StudioSettings:
    """Return a freshly loaded `StudioSettings` instance."""
    return StudioSettings()
