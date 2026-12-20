"""Shared screen capture protocol and frame data structures."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol


@dataclass(slots=True)
class WindowRect:
    """Top-level OS window rectangle in physical or logical coordinates."""

    title: str
    process_name: str
    left: int
    top: int
    width: int
    height: int
    is_foreground: bool = False


@dataclass(slots=True)
class CapturedFrame:
    """Normalized captured frame emitted by a `ScreenCaptureBackend`."""

    width: int
    height: int
    monotonic_ns: int
    delta_hash: str
    changed: bool
    backend_name: str
    dpi_scale: float = 1.0
    masked_rects: list[tuple[int, int, int, int]] = field(default_factory=list)
    cropped_to: tuple[int, int, int, int] | None = None
    png_bytes: bytes = b""


class ScreenCaptureBackend(Protocol):
    """Protocol implemented by macOS, Windows, Linux, and mock capture backends."""

    name: str

    def capture_frame(
        self,
        *,
        exclude_apps: tuple[str, ...] = (),
        private_app: str | None = None,
    ) -> CapturedFrame: ...
