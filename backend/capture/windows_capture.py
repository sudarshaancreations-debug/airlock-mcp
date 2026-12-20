"""Real Windows 10/11 screen capture backend (dxcam -> mss fallback, DPI, masking)."""

from __future__ import annotations

import hashlib
import sys
import time
from typing import Any

from backend.capture.base import CapturedFrame, WindowRect


def _norm_proc(name: str) -> str:
    low = name.strip().lower()
    return low[:-4] if low.endswith(".exe") else low


def scale_rect_for_dpi(
    rect: tuple[int, int, int, int], dpi_scale: float
) -> tuple[int, int, int, int]:
    """Scale a logical `(left, top, width, height)` rect to physical pixels."""
    left, top, width, height = rect
    return (
        round(left * dpi_scale),
        round(top * dpi_scale),
        max(1, round(width * dpi_scale)),
        max(1, round(height * dpi_scale)),
    )


def compute_mask_rects(
    windows: list[WindowRect],
    exclude_apps: tuple[str, ...] = (),
    dpi_scale: float = 1.0,
) -> list[tuple[int, int, int, int]]:
    """Return physical `(left, top, width, height)` boxes for excluded windows."""
    excluded = {_norm_proc(app) for app in exclude_apps if app.strip()}
    if not excluded:
        return []
    rects: list[tuple[int, int, int, int]] = []
    for win in windows:
        if _norm_proc(win.process_name) in excluded and win.width > 0 and win.height > 0:
            rects.append(
                scale_rect_for_dpi((win.left, win.top, win.width, win.height), dpi_scale)
            )
    return rects


def compute_private_crop_rect(
    windows: list[WindowRect],
    private_app: str,
    screen_bounds: tuple[int, int, int, int] = (0, 0, 1920, 1080),
    dpi_scale: float = 1.0,
) -> tuple[int, int, int, int] | None:
    """Return clamped physical crop bounds for `private_app`'s foreground/visible window."""
    target = _norm_proc(private_app)
    matches = [w for w in windows if _norm_proc(w.process_name) == target]
    if not matches:
        return None
    fg = next((w for w in matches if w.is_foreground), matches[0])
    sl, st, sw, sh = screen_bounds
    left, top, width, height = scale_rect_for_dpi(
        (fg.left, fg.top, fg.width, fg.height), dpi_scale
    )
    clamped_l = max(sl, left)
    clamped_t = max(st, top)
    clamped_r = min(sl + sw, left + width)
    clamped_b = min(st + sh, top + height)
    if clamped_r <= clamped_l or clamped_b <= clamped_t:
        return None
    return (clamped_l, clamped_t, clamped_r - clamped_l, clamped_b - clamped_t)


def ensure_dpi_awareness() -> float:
    """Enable Per-Monitor V2 DPI awareness on Windows and return primary scale factor."""
    if sys.platform != "win32":
        return 1.0
    import ctypes

    user32 = ctypes.windll.user32
    try:
        # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = -4
        user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except Exception:
        try:
            user32.SetProcessDPIAware()
        except Exception:
            pass
    try:
        dpi = user32.GetDpiForSystem()
        return round(float(dpi) / 96.0, 2) if dpi else 1.0
    except Exception:
        return 1.0


def enumerate_windows_win32() -> list[WindowRect]:
    """Enumerate visible top-level Windows via Win32 `EnumWindows`."""
    if sys.platform != "win32":
        return []
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    fg_hwnd = user32.GetForegroundWindow()
    results: list[WindowRect] = []

    try:
        import psutil
    except ImportError:
        psutil = None  # type: ignore[assignment]

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def _enum_cb(hwnd: int, _lparam: int) -> bool:
        if not user32.IsWindowVisible(hwnd):
            return True
        rect = wintypes.RECT()
        if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return True
        w = rect.right - rect.left
        h = rect.bottom - rect.top
        if w <= 0 or h <= 0:
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        proc_name = f"pid:{pid.value}"
        if psutil is not None:
            try:
                proc_name = psutil.Process(pid.value).name()
            except Exception:
                pass
        results.append(
            WindowRect(
                title=buf.value,
                process_name=proc_name,
                left=rect.left,
                top=rect.top,
                width=w,
                height=h,
                is_foreground=(hwnd == fg_hwnd),
            )
        )
        return True

    user32.EnumWindows(_enum_cb, 0)
    return results


class WindowsScreenCaptureBackend:
    """Windows screen capture using `dxcam` (primary) with `mss` fallback."""

    name = "windows_capture"

    def __init__(self) -> None:
        self._last_hash: str | None = None
        self._camera: Any = None

    def _grab_raw_image(self) -> tuple[Any, str]:
        try:
            import dxcam
            from PIL import Image

            if self._camera is None:
                self._camera = dxcam.create(output_color="RGB")
            frame = self._camera.grab()
            if frame is not None:
                return Image.fromarray(frame), "dxcam"
        except Exception:
            pass

        import mss
        from PIL import Image

        with mss.mss() as sct:
            mon = sct.monitors[0]
            shot = sct.grab(mon)
            img = Image.frombytes("RGB", shot.size, shot.rgb)
            return img, "mss"

    def capture_frame(
        self,
        *,
        exclude_apps: tuple[str, ...] = (),
        private_app: str | None = None,
    ) -> CapturedFrame:
        from io import BytesIO

        from PIL import ImageDraw

        dpi_scale = ensure_dpi_awareness()
        img, source = self._grab_raw_image()
        windows = enumerate_windows_win32()
        masked = compute_mask_rects(windows, exclude_apps=exclude_apps)
        if masked:
            draw = ImageDraw.Draw(img)
            for left, top, width, height in masked:
                draw.rectangle([left, top, left + width, top + height], fill=(245, 246, 248))

        cropped_to: tuple[int, int, int, int] | None = None
        if private_app:
            crop_rect = compute_private_crop_rect(
                windows,
                private_app,
                screen_bounds=(0, 0, img.width, img.height),
            )
            if crop_rect is not None:
                cl, ct, cw, ch = crop_rect
                img = img.crop((cl, ct, cl + cw, ct + ch))
                cropped_to = crop_rect

        buf = BytesIO()
        img.save(buf, format="PNG")
        png_bytes = buf.getvalue()
        digest = hashlib.sha256(png_bytes).hexdigest()[:16]
        changed = digest != self._last_hash
        self._last_hash = digest
        return CapturedFrame(
            width=img.width,
            height=img.height,
            monotonic_ns=time.monotonic_ns(),
            delta_hash=digest,
            changed=changed,
            backend_name=f"{self.name}:{source}",
            dpi_scale=dpi_scale,
            masked_rects=masked,
            cropped_to=cropped_to,
            png_bytes=png_bytes,
        )
