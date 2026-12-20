"""Cross-platform screen capture auto-selection."""

from __future__ import annotations

from backend.capture.base import CapturedFrame, ScreenCaptureBackend, WindowRect
from backend.capture.mock_capture import (
    LinuxCaptureStub,
    MacOSScreenCaptureBackend,
    MockCaptureBackend,
)
from backend.capture.windows_capture import WindowsScreenCaptureBackend
from backend.platform_info import normalize_platform


def select_capture_backend(
    *,
    provider: str = "fake:demo",
    offline: bool = False,
    platform: str | None = None,
) -> ScreenCaptureBackend:
    """Select `macos_sck`, `windows_capture`, `linux_stub`, or `mock`."""
    if offline or provider.startswith("fake:"):
        return MockCaptureBackend()
    plat = normalize_platform(platform)
    if plat == "darwin":
        return MacOSScreenCaptureBackend()
    if plat == "win32":
        return WindowsScreenCaptureBackend()
    return LinuxCaptureStub()


__all__ = [
    "CapturedFrame",
    "LinuxCaptureStub",
    "MacOSScreenCaptureBackend",
    "MockCaptureBackend",
    "ScreenCaptureBackend",
    "WindowRect",
    "WindowsScreenCaptureBackend",
    "select_capture_backend",
]
