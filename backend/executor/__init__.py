"""Cross-platform OS executor auto-selection."""

from __future__ import annotations

from backend.executor.base import ExecutionOutcome, ExecutorBackend, ExecutorMode
from backend.executor.mock_executor import (
    LinuxExecutorStub,
    MacOSAXExecutorBackend,
    MockExecutorBackend,
)
from backend.executor.windows_uia import WindowsUIAExecutorBackend
from backend.platform_info import normalize_platform


def select_executor_backend(
    *,
    provider: str = "fake:demo",
    offline: bool = False,
    platform: str | None = None,
) -> ExecutorBackend:
    """Select `macos_ax`, `windows_uia`, `linux_stub`, or `mock`."""
    if offline or provider.startswith("fake:"):
        return MockExecutorBackend()
    plat = normalize_platform(platform)
    if plat == "darwin":
        return MacOSAXExecutorBackend()
    if plat == "win32":
        return WindowsUIAExecutorBackend()
    return LinuxExecutorStub()


__all__ = [
    "ExecutionOutcome",
    "ExecutorBackend",
    "ExecutorMode",
    "LinuxExecutorStub",
    "MacOSAXExecutorBackend",
    "MockExecutorBackend",
    "WindowsUIAExecutorBackend",
    "select_executor_backend",
]
