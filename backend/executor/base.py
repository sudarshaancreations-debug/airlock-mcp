"""Shared OS executor protocol and result structures."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

ExecutorMode = Literal["dry-run", "background", "drive", "guide"]


@dataclass(slots=True)
class ExecutionOutcome:
    """Result of executing a single UI action on the target OS."""

    ok: bool
    mode: ExecutorMode
    action: str
    backend_name: str
    details: dict[str, Any] = field(default_factory=dict)
    redacted: bool = False
    error: str | None = None


class ExecutorBackend(Protocol):
    """Protocol for macOS, Windows, Linux, and mock OS executors."""

    name: str

    def execute_action(
        self,
        *,
        action: str,
        mode: ExecutorMode = "dry-run",
        target: str = "",
        coordinates: tuple[int, int] | None = None,
        text: str | None = None,
        keys: list[str] | None = None,
    ) -> ExecutionOutcome: ...

    def release_held_keys(self) -> list[int]: ...
