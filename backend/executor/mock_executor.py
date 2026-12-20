"""macOS, Linux stub, and offline mock executor backends."""

from __future__ import annotations

from backend.executor.base import ExecutionOutcome, ExecutorMode


class MacOSAXExecutorBackend:
    """macOS Accessibility + Quartz executor adapter."""

    name = "macos_ax"

    def execute_action(
        self,
        *,
        action: str,
        mode: ExecutorMode = "dry-run",
        target: str = "",
        coordinates: tuple[int, int] | None = None,
        text: str | None = None,
        keys: list[str] | None = None,
    ) -> ExecutionOutcome:
        return ExecutionOutcome(
            ok=True,
            mode=mode,
            action=action,
            backend_name=self.name,
            details={
                "target": target,
                "coordinates": coordinates,
                "text": text,
                "keys": keys or [],
            },
        )

    def release_held_keys(self) -> list[int]:
        return []


class LinuxExecutorStub:
    """Optional Linux executor stub."""

    name = "linux_stub"

    def execute_action(
        self,
        *,
        action: str,
        mode: ExecutorMode = "dry-run",
        target: str = "",
        coordinates: tuple[int, int] | None = None,
        text: str | None = None,
        keys: list[str] | None = None,
    ) -> ExecutionOutcome:
        return ExecutionOutcome(
            ok=(mode in {"dry-run", "guide"}),
            mode=mode,
            action=action,
            backend_name=self.name,
            details={"target": target, "coordinates": coordinates},
        )

    def release_held_keys(self) -> list[int]:
        return []


class MockExecutorBackend:
    """Deterministic offline executor for `fake:demo` and pytest."""

    name = "mock"

    def execute_action(
        self,
        *,
        action: str,
        mode: ExecutorMode = "dry-run",
        target: str = "",
        coordinates: tuple[int, int] | None = None,
        text: str | None = None,
        keys: list[str] | None = None,
    ) -> ExecutionOutcome:
        return ExecutionOutcome(
            ok=True,
            mode=mode,
            action=action,
            backend_name=self.name,
            details={
                "target": target,
                "coordinates": coordinates,
                "text": text,
                "keys": keys or [],
            },
        )

    def release_held_keys(self) -> list[int]:
        return []
