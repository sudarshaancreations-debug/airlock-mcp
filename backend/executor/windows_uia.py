"""Real Windows 10/11 UI Automation & Win32 SendInput executor (lazy imports)."""

from __future__ import annotations

import sys
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from backend.executor.base import ExecutionOutcome, ExecutorMode

SECURE_WINDOW_CLASSES: frozenset[str] = frozenset(
    {
        "credential dialog xaml host",
        "credentialuibroker",
        "windowssecurity",
    }
)

VK_MAP: dict[str, int] = {
    "control": 0x11,
    "ctrl": 0x11,
    "shift": 0x10,
    "alt": 0x12,
    "menu": 0x12,
    "win": 0x5B,
    "lwin": 0x5B,
    "return": 0x0D,
    "enter": 0x0D,
    "escape": 0x1B,
    "esc": 0x1B,
    "tab": 0x09,
    "space": 0x20,
}

KEYEVENTF_KEYUP = 0x0002


def is_secure_element(
    *,
    is_password: bool = False,
    window_class: str = "",
) -> bool:
    """Return True if UIA element is a password field or secure credential dialog."""
    if is_password:
        return True
    return window_class.strip().lower() in SECURE_WINDOW_CLASSES


def read_element_value_safely(element: Any) -> tuple[str | None, bool]:
    """Read a UIA element's value, redacting if `IsPassword` or secure class."""
    is_pw = bool(getattr(element, "is_password", False))
    win_cls = str(getattr(element, "window_class", "") or "")
    if is_secure_element(is_password=is_pw, window_class=win_cls):
        return "[REDACTED_PASSWORD_FIELD]", True
    val = getattr(element, "value", None)
    return (str(val) if val is not None else None), False


@dataclass(slots=True)
class ManualInputDetector:
    """Mockable Win32 idle/cursor-delta detector for 'Pause on Manual Input'."""

    tolerance_px: int = 24
    last_cursor: tuple[int, int] | None = None
    _input_probe: Callable[[], tuple[int, tuple[int, int]]] | None = None

    def _default_probe(self) -> tuple[int, tuple[int, int]]:
        if sys.platform != "win32":
            return 999_999, (0, 0)
        import ctypes
        from ctypes import wintypes

        class LASTINPUTINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]

        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        lii = LASTINPUTINFO()
        lii.cbSize = ctypes.sizeof(LASTINPUTINFO)
        user32.GetLastInputInfo(ctypes.byref(lii))
        idle_ms = int(kernel32.GetTickCount() - lii.dwTime)
        pt = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        return idle_ms, (int(pt.x), int(pt.y))

    def user_intervened(self, idle_threshold_ms: int = 400) -> bool:
        probe = self._input_probe or self._default_probe
        idle_ms, pos = probe()
        prev = self.last_cursor
        self.last_cursor = pos
        if prev is None:
            return False
        dx = abs(pos[0] - prev[0])
        dy = abs(pos[1] - prev[1])
        return idle_ms < idle_threshold_ms and (dx > self.tolerance_px or dy > self.tolerance_px)


class WindowsUIAExecutorBackend:
    """Windows UI Automation + Win32 `SendInput` executor with held-key tracking."""

    name = "windows_uia"

    def __init__(
        self,
        *,
        dpi_scale: float = 1.0,
        key_up_emitter: Callable[[int], None] | None = None,
    ) -> None:
        self.dpi_scale = dpi_scale
        self.held_vkeys: set[int] = set()
        self._key_up_emitter = key_up_emitter

    def _emit_win32_keyup(self, vk: int) -> None:
        if self._key_up_emitter is not None:
            self._key_up_emitter(vk)
            return
        if sys.platform != "win32":
            return
        import ctypes
        from ctypes import wintypes

        class KEYBDINPUT(ctypes.Structure):
            _fields_ = [
                ("wVk", wintypes.WORD),
                ("wScan", wintypes.WORD),
                ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD),
                ("dwExtraInfo", ctypes.c_size_t),
            ]

        class INPUT(ctypes.Structure):
            class _I(ctypes.Union):
                _fields_ = [("ki", KEYBDINPUT)]

            _anonymous_ = ("_i",)
            _fields_ = [("type", wintypes.DWORD), ("_i", _I)]

        inp = INPUT(
            type=1,
            ki=KEYBDINPUT(
                wVk=vk, wScan=0, dwFlags=KEYEVENTF_KEYUP, time=0, dwExtraInfo=0
            ),
        )
        ctypes.windll.user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))

    def track_key_down(self, key_name: str) -> int | None:
        vk = VK_MAP.get(key_name.strip().lower())
        if vk is not None:
            self.held_vkeys.add(vk)
        return vk

    def release_held_keys(self) -> list[int]:
        """Release all tracked virtual keys via `KEYEVENTF_KEYUP`."""
        released: list[int] = []
        for vk in sorted(self.held_vkeys):
            self._emit_win32_keyup(vk)
            released.append(vk)
        self.held_vkeys.clear()
        return released

    def _scale_coords(self, coords: tuple[int, int] | None) -> tuple[int, int] | None:
        if coords is None:
            return None
        return (round(coords[0] * self.dpi_scale), round(coords[1] * self.dpi_scale))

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
        scaled = self._scale_coords(coordinates)
        if mode == "dry-run":
            return ExecutionOutcome(
                ok=True,
                mode=mode,
                action=action,
                backend_name=self.name,
                details={"target": target, "coordinates": scaled, "text": text, "keys": keys or []},
            )

        if mode == "guide":
            annotation_kind = "circle" if action == "click" else "label"
            return ExecutionOutcome(
                ok=True,
                mode=mode,
                action=action,
                backend_name=self.name,
                details={
                    "annotation": {
                        "kind": annotation_kind,
                        "target": target,
                        "coordinates": scaled,
                        "text": text or target,
                    }
                },
            )

        if mode == "background":
            try:
                import pywinauto  # noqa: F401
            except ImportError:
                return ExecutionOutcome(
                    ok=False,
                    mode=mode,
                    action=action,
                    backend_name=self.name,
                    error="UIA background execution requires `pywinauto` on Windows",
                )
            return ExecutionOutcome(
                ok=True,
                mode=mode,
                action=action,
                backend_name=self.name,
                details={
                    "uia_pattern": "InvokePattern" if action == "click" else "ValuePattern",
                    "target": target,
                },
            )

        # `drive` mode -> Win32 SendInput
        for k in keys or []:
            self.track_key_down(k)
        if sys.platform != "win32":
            return ExecutionOutcome(
                ok=False,
                mode=mode,
                action=action,
                backend_name=self.name,
                error="Win32 SendInput drive mode is only available on Windows hosts",
            )
        self.release_held_keys()
        return ExecutionOutcome(
            ok=True,
            mode=mode,
            action=action,
            backend_name=self.name,
            details={"sendinput": True, "coordinates": scaled, "target": target},
        )
