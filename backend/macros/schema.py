"""Strict Pydantic models for Freefall Studio YAML macros."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

MacroAction = Literal["click", "type", "press", "wait"]


class FallbackConfig(BaseModel):
    """LLM planner fallback rules when UI drift is detected."""

    enabled: bool = True
    provider: str = "fake:demo"
    max_retries: int = 1


class MacroStep(BaseModel):
    """Single deterministic UI action in a Freefall Studio macro."""

    id: str
    action: MacroAction
    target: str = "System"
    target_meta: dict[str, Any] = Field(default_factory=dict)
    coordinates: list[int] | None = None
    text: str | None = None
    keys: list[str] = Field(default_factory=list)
    expected_state: dict[str, Any] = Field(default_factory=dict)
    timeout_ms: int = 5000


class MacroScript(BaseModel):
    """YAML-serializable macro definition."""

    name: str
    version: int = 1
    description: str = ""
    created_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    target_app: str | None = None
    mode: str = "dry-run"
    fallback: FallbackConfig = Field(default_factory=FallbackConfig)
    steps: list[MacroStep] = Field(default_factory=list)
