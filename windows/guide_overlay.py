"""Transparent, topmost, click-through Guide overlay for Windows (with cross-platform geometry)."""

from __future__ import annotations

import sys
from dataclasses import dataclass
from typing import Literal

AnnotationKind = Literal["label", "arrow", "circle", "highlight"]

WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOPMOST = 0x00000008
WS_EX_TOOLWINDOW = 0x00000080
GWL_EXSTYLE = -20


@dataclass(frozen=True, slots=True)
class GuideAnnotation:
    """Structured Guide annotation rendered without stealing focus."""

    kind: AnnotationKind
    x: int
    y: int
    width: int = 44
    height: int = 44
    text: str = ""
    color: str = "#D9A44E"


def compute_annotation_box(ann: GuideAnnotation) -> tuple[int, int, int, int]:
    """Compute `(left, top, right, bottom)` bounding box centered on `(x, y)`."""
    half_w = max(8, ann.width // 2)
    half_h = max(8, ann.height // 2)
    return (ann.x - half_w, ann.y - half_h, ann.x + half_w, ann.y + half_h)


def compute_arrow_points(
    ann: GuideAnnotation, offset_x: int = -48, offset_y: int = -48
) -> tuple[int, int, int, int]:
    """Compute `(start_x, start_y, tip_x, tip_y)` for an arrow pointing to `(x, y)`."""
    return (ann.x + offset_x, ann.y + offset_y, ann.x, ann.y)


class WindowsGuideOverlay:
    """Click-through Win32 layered `tkinter` overlay window."""

    def __init__(self, width: int = 1920, height: int = 1080) -> None:
        self.width = width
        self.height = height
        self._root = None
        self._canvas = None

    def _apply_click_through(self, hwnd: int) -> None:
        if sys.platform != "win32":
            return
        import ctypes

        user32 = ctypes.windll.user32
        style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        user32.SetWindowLongW(
            hwnd,
            GWL_EXSTYLE,
            style | WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOPMOST | WS_EX_TOOLWINDOW,
        )

    def show_annotations(self, annotations: list[GuideAnnotation]) -> None:
        """Render Guide annotations on Windows without stealing focus."""
        if sys.platform != "win32":
            return
        import tkinter as tk

        if self._root is None:
            root = tk.Tk()
            root.overrideredirect(True)
            root.attributes("-topmost", True)
            root.attributes("-transparentcolor", "#F5F6F8")
            root.geometry(f"{self.width}x{self.height}+0+0")
            canvas = tk.Canvas(
                root,
                width=self.width,
                height=self.height,
                bg="#F5F6F8",
                highlightthickness=0,
            )
            canvas.pack()
            root.update_idletasks()
            self._apply_click_through(root.winfo_id())
            self._root = root
            self._canvas = canvas

        assert self._canvas is not None
        assert self._root is not None
        self._canvas.delete("all")
        for ann in annotations:
            l, t, r, b = compute_annotation_box(ann)
            if ann.kind == "circle":
                self._canvas.create_oval(l, t, r, b, outline=ann.color, width=3)
            elif ann.kind == "highlight":
                self._canvas.create_rectangle(l, t, r, b, outline=ann.color, width=3)
            elif ann.kind == "arrow":
                sx, sy, tx, ty = compute_arrow_points(ann)
                self._canvas.create_line(
                    sx, sy, tx, ty, fill=ann.color, width=3, arrow=tk.LAST
                )
            if ann.text:
                self._canvas.create_text(
                    ann.x,
                    b + 14,
                    text=ann.text,
                    fill="#1D2129",
                    font=("Segoe UI", 11, "bold"),
                )
        self._root.update()
