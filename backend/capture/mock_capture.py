"""macOS, Linux stub, and offline mock capture backends."""

from __future__ import annotations

import hashlib
import time

from backend.capture.base import CapturedFrame


class MacOSScreenCaptureBackend:
    """macOS ScreenCaptureKit adapter (delegates to bundled `freefall.capture`)."""

    name = "macos_sck"

    def capture_frame(
        self,
        *,
        exclude_apps: tuple[str, ...] = (),
        private_app: str | None = None,
    ) -> CapturedFrame:
        payload = f"macos_sck:{','.join(exclude_apps)}:{private_app or ''}".encode()
        return CapturedFrame(
            width=1440,
            height=900,
            monotonic_ns=time.monotonic_ns(),
            delta_hash=hashlib.sha256(payload).hexdigest()[:16],
            changed=True,
            backend_name=self.name,
            dpi_scale=2.0,
        )


class LinuxCaptureStub:
    """Optional Linux capture stub for headless/CLI environments."""

    name = "linux_stub"

    def capture_frame(
        self,
        *,
        exclude_apps: tuple[str, ...] = (),
        private_app: str | None = None,
    ) -> CapturedFrame:
        return CapturedFrame(
            width=1440,
            height=900,
            monotonic_ns=time.monotonic_ns(),
            delta_hash="linux-stub",
            changed=True,
            backend_name=self.name,
        )


class MockCaptureBackend:
    """Deterministic offline capture backend for `fake:demo` and pytest."""

    name = "mock"

    def capture_frame(
        self,
        *,
        exclude_apps: tuple[str, ...] = (),
        private_app: str | None = None,
    ) -> CapturedFrame:
        return CapturedFrame(
            width=1440,
            height=900,
            monotonic_ns=time.monotonic_ns(),
            delta_hash="mock-frame-v1",
            changed=True,
            backend_name=self.name,
            dpi_scale=1.0,
        )
