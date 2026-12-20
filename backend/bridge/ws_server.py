"""Local Brain WebSocket server (`ws://127.0.0.1:8765/v1/session`)."""

from __future__ import annotations

import json
from typing import Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

brain_ws_app = FastAPI(title="Airlock Brain WS", version="1.2.0")


@brain_ws_app.websocket("/v1/session")
async def session_ws(websocket: WebSocket) -> None:
    await websocket.accept()
    try:
        while True:
            raw = await websocket.receive_text()
            data: dict[str, Any] = json.loads(raw)
            await websocket.send_json({"ok": True, "echo": data})
    except WebSocketDisconnect:
        return
