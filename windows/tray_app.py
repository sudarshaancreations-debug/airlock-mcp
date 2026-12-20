"""Windows system-tray companion for Airlock (lazy pystray + PIL imports)."""

from __future__ import annotations

from typing import Literal

TrayStatus = Literal["listening", "working", "paused", "halted", "done"]

STATUS_COLORS: dict[TrayStatus, str] = {
    "listening": "#D9A44E",  # Warm Amber Gold
    "working": "#D9A44E",
    "paused": "#6B7280",     # Muted Silver
    "halted": "#C83A32",     # Matte Crimson
    "done": "#1D2129",       # Primary Slate
}


class AirlockTrayCompanion:
    """Lightweight Windows tray companion connected to Airlock (`127.0.0.1:8787`)."""

    def __init__(
        self,
        api_base: str = "http://127.0.0.1:8787",
        brain_ws_url: str = "ws://127.0.0.1:8765/v1/session",
    ) -> None:
        self.api_base = api_base
        self.brain_ws_url = brain_ws_url
        self.status: TrayStatus = "listening"
        self.mode: str = "dry-run"

    def _build_icon_image(self, status: TrayStatus):
        from PIL import Image, ImageDraw

        img = Image.new("RGBA", (64, 64), (245, 246, 248, 255))
        draw = ImageDraw.Draw(img)
        draw.ellipse((6, 6, 58, 58), fill=(255, 255, 255, 240), outline=(29, 33, 41, 40), width=2)
        dot_color = STATUS_COLORS.get(status, "#D9A44E")
        draw.ellipse((20, 20, 44, 44), fill=dot_color)
        return img

    def _post(self, path: str, payload: dict | None = None) -> None:
        import httpx

        with httpx.Client(trust_env=False, timeout=5.0) as client:
            client.post(f"{self.api_base}{path}", json=payload or {})

    def _put_mode(self, mode: str) -> None:
        import httpx

        self.mode = mode
        with httpx.Client(trust_env=False, timeout=5.0) as client:
            cfg = client.get(f"{self.api_base}/api/runtime/config").json()
            client.put(
                f"{self.api_base}/api/runtime/config",
                json={"provider": cfg.get("provider", "fake:demo"), "mode": mode},
            )

    def run(self) -> None:
        """Start the `pystray` system-tray menu loop on Windows."""
        import webbrowser

        import pystray

        menu = pystray.Menu(
            pystray.MenuItem("Open Dashboard", lambda: webbrowser.open(self.api_base)),
            pystray.MenuItem(
                "Mode",
                pystray.Menu(
                    pystray.MenuItem("dry-run", lambda: self._put_mode("dry-run")),
                    pystray.MenuItem("background", lambda: self._put_mode("background")),
                    pystray.MenuItem("drive", lambda: self._put_mode("drive")),
                    pystray.MenuItem("guide", lambda: self._put_mode("guide")),
                ),
            ),
            pystray.MenuItem(
                "Push-to-Talk (Ctrl+Space)",
                lambda: self._post("/api/sessions/demo", {"mode": self.mode}),
            ),
            pystray.MenuItem(
                "Emergency STOP (Ctrl+Shift+X)",
                lambda: self._post("/api/emergency-stop"),
            ),
            pystray.MenuItem("Reset Stop", lambda: self._post("/api/emergency-stop/reset")),
            pystray.MenuItem("Quit", lambda icon: icon.stop()),
        )
        icon = pystray.Icon(
            "airlock",
            self._build_icon_image(self.status),
            "Airlock",
            menu,
        )
        icon.run()


if __name__ == "__main__":
    AirlockTrayCompanion().run()
