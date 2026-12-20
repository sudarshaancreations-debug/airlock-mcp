"""Async WebSocket client for `freefall brain` + offline `MockDemoStream`."""

from __future__ import annotations

import asyncio
import json
import time
import uuid
from collections.abc import AsyncIterator, Callable
from typing import Any, Literal

from pydantic import BaseModel, Field

from backend.profiler.storage import StudioStorage

RunMode = Literal["dry-run", "background", "drive", "guide"]
DEFAULT_VIEWPORT = {"width": 1440, "height": 900}


class StageLatency(BaseModel):
    """Per-stage latency breakdown in milliseconds."""

    capture_ms: float = 0.0
    inference_ms: float = 0.0
    execution_ms: float = 0.0

    @property
    def total_ms(self) -> float:
        return round(self.capture_ms + self.inference_ms + self.execution_ms, 2)


class BrainEvent(BaseModel):
    """Normalized event emitted by `freefall brain` or `MockDemoStream`."""

    event_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    session_id: str
    step_index: int = 1
    timestamp_ms: int = Field(default_factory=lambda: int(time.time() * 1000))
    mode: RunMode = "dry-run"
    provider: str = "fake:demo"
    action_type: str = "observe"
    target: str = "System"
    target_meta: dict[str, Any] = Field(default_factory=dict)
    text: str | None = None
    keys: list[str] = Field(default_factory=list)
    coordinates: tuple[int, int] | None = None
    viewport: dict[str, int] = Field(default_factory=lambda: dict(DEFAULT_VIEWPORT))
    ui_hash: str | None = None
    latency: StageLatency = Field(default_factory=StageLatency)
    status: str = "ok"
    verified: bool = True
    raw: dict[str, Any] = Field(default_factory=dict)


class MockDemoStream:
    """Offline `fake:demo` event generator for deterministic testing without `freefall`."""

    def __init__(self, mode: RunMode = "dry-run", provider: str = "fake:demo") -> None:
        self.mode = mode
        self.provider = provider

    async def events(
        self,
        session_id: str,
        prompt_text: str = "open Notes and search freefall flightdeck",
        delay_s: float = 0.01,
        abort_event: asyncio.Event | None = None,
    ) -> AsyncIterator[BrainEvent]:
        """Yield a realistic 4-step sequence with `(x, y)` click coordinates."""
        demo_sequence = [
            BrainEvent(
                session_id=session_id,
                step_index=1,
                mode=self.mode,
                provider=self.provider,
                action_type="click",
                target="Notes:Sidebar",
                target_meta={
                    "app": "Notes",
                    "role": "AXButton",
                    "title": "All iCloud",
                    "bounds": [120, 120, 180, 32],
                },
                coordinates=(210, 136),
                viewport=dict(DEFAULT_VIEWPORT),
                ui_hash="notes-sidebar-v1",
                latency=StageLatency(capture_ms=13.4, inference_ms=21.2, execution_ms=2.8),
                raw={"prompt": prompt_text, "step": 1},
            ),
            BrainEvent(
                session_id=session_id,
                step_index=2,
                mode=self.mode,
                provider=self.provider,
                action_type="click",
                target="Notes:Search",
                target_meta={
                    "app": "Notes",
                    "role": "AXTextField",
                    "title": "Search",
                    "bounds": [600, 134, 240, 28],
                },
                coordinates=(720, 148),
                viewport=dict(DEFAULT_VIEWPORT),
                ui_hash="notes-search-v1",
                latency=StageLatency(capture_ms=14.2, inference_ms=22.5, execution_ms=3.1),
                raw={"prompt": prompt_text, "step": 2},
            ),
            BrainEvent(
                session_id=session_id,
                step_index=3,
                mode=self.mode,
                provider=self.provider,
                action_type="type",
                target="Notes:Search",
                target_meta={"app": "Notes", "role": "AXTextField", "title": "Search"},
                text="freefall flightdeck",
                viewport=dict(DEFAULT_VIEWPORT),
                ui_hash="notes-search-focused-v1",
                latency=StageLatency(capture_ms=11.8, inference_ms=18.9, execution_ms=4.4),
                raw={"prompt": prompt_text, "step": 3},
            ),
            BrainEvent(
                session_id=session_id,
                step_index=4,
                mode=self.mode,
                provider=self.provider,
                action_type="press",
                target="Notes:Search",
                target_meta={"app": "Notes", "role": "AXTextField", "title": "Search"},
                keys=["Return"],
                viewport=dict(DEFAULT_VIEWPORT),
                ui_hash="notes-search-results-v1",
                latency=StageLatency(capture_ms=10.5, inference_ms=16.1, execution_ms=2.3),
                raw={"prompt": prompt_text, "step": 4},
            ),
        ]
        for ev in demo_sequence:
            if abort_event is not None and abort_event.is_set():
                return
            if delay_s > 0:
                await asyncio.sleep(delay_s)
            if abort_event is not None and abort_event.is_set():
                return
            yield ev


class BrainClient:
    """Connects to `freefall brain` WebSocket, persists to SQLite, and broadcasts."""

    def __init__(
        self,
        ws_url: str = "ws://127.0.0.1:8765/ws",
        provider: str = "fake:demo",
        mode: RunMode = "dry-run",
        storage: StudioStorage | None = None,
        abort_event: asyncio.Event | None = None,
    ) -> None:
        self.ws_url = ws_url
        self.provider = provider
        self.mode = mode
        self.storage = storage
        self.abort_event = abort_event
        self._ws: Any = None
        self._subscribers: list[Callable[[BrainEvent], Any]] = []

    @property
    def is_offline_demo(self) -> bool:
        return self.provider.startswith("fake:")

    def subscribe(self, callback: Callable[[BrainEvent], Any]) -> None:
        self._subscribers.append(callback)

    async def _publish(self, event: BrainEvent) -> None:
        if self.storage is not None:
            coords = list(event.coordinates) if event.coordinates else None
            self.storage.record_action_event(
                event_id=event.event_id,
                session_id=event.session_id,
                step_index=event.step_index,
                timestamp_ms=event.timestamp_ms,
                action_type=event.action_type,
                target=event.target,
                payload={
                    "target_meta": event.target_meta,
                    "text": event.text,
                    "keys": event.keys,
                    "coordinates": coords,
                    "x": coords[0] if coords else None,
                    "y": coords[1] if coords else None,
                    "viewport": event.viewport,
                    "ui_hash": event.ui_hash,
                    "verified": event.verified,
                },
                capture_ms=event.latency.capture_ms,
                inference_ms=event.latency.inference_ms,
                execution_ms=event.latency.execution_ms,
                status=event.status,
                mode=event.mode,
                provider=event.provider,
            )
        for cb in self._subscribers:
            res = cb(event)
            if asyncio.iscoroutine(res):
                await res

    async def connect(self) -> None:
        if self.is_offline_demo:
            return
        import websockets

        self._ws = await websockets.connect(self.ws_url)

    async def close(self) -> None:
        if self._ws is not None:
            await self._ws.close()
            self._ws = None

    async def send_command(self, payload: dict[str, Any]) -> dict[str, Any]:
        if self.abort_event is not None and self.abort_event.is_set():
            return {"ok": False, "aborted": True, "reason": "Emergency stop active"}
        if self.is_offline_demo:
            return {"ok": True, "provider": self.provider, "mode": self.mode, "echo": payload}
        if self._ws is None:
            await self.connect()
        await self._ws.send(json.dumps(payload))
        return json.loads(await self._ws.recv())

    async def request_fallback_plan(
        self, step: dict[str, Any], ui_snapshot: dict[str, Any]
    ) -> dict[str, Any]:
        if self.abort_event is not None and self.abort_event.is_set():
            return {"resolved": False, "reason": "Emergency stop active"}
        if self.is_offline_demo:
            target_title = (step.get("target_meta") or {}).get("title") or step.get("target")
            for elem in ui_snapshot.get("elements", []):
                if target_title and (
                    elem.get("title") == target_title or elem.get("name") == target_title
                ):
                    bounds = elem.get("bounds")
                    if bounds and len(bounds) == 4:
                        cx = int(bounds[0] + bounds[2] / 2)
                        cy = int(bounds[1] + bounds[3] / 2)
                        return {
                            "resolved": True,
                            "action": step.get("action", "click"),
                            "coordinates": [cx, cy],
                            "target_meta": elem,
                            "inference_ms": 18.4,
                            "provider": self.provider,
                        }
            return {
                "resolved": False,
                "reason": "Target not found in offline UI snapshot",
                "inference_ms": 12.0,
                "provider": self.provider,
            }

        return await self.send_command(
            {
                "type": "fallback_plan",
                "provider": self.provider,
                "step": step,
                "ui_snapshot": ui_snapshot,
            }
        )

    async def stream_events(
        self,
        session_id: str | None = None,
        prompt_text: str = "open Notes and search freefall flightdeck",
        limit: int | None = None,
    ) -> AsyncIterator[BrainEvent]:
        if self.abort_event is not None and self.abort_event.is_set():
            return

        sid = session_id or f"sess-{uuid.uuid4().hex[:8]}"

        if self.is_offline_demo:
            demo = MockDemoStream(mode=self.mode, provider=self.provider)
            idx = 0
            async for ev in demo.events(
                session_id=sid,
                prompt_text=prompt_text,
                abort_event=self.abort_event,
            ):
                if limit is not None and idx >= limit:
                    break
                await self._publish(ev)
                yield ev
                idx += 1
            return

        if self._ws is None:
            await self.connect()

        idx = 0
        async for raw_msg in self._ws:
            if self.abort_event is not None and self.abort_event.is_set():
                break
            data = json.loads(raw_msg)
            ev = self.normalize_event(data, session_id=sid, step_index=idx + 1)
            await self._publish(ev)
            yield ev
            idx += 1
            if limit is not None and idx >= limit:
                break

    def normalize_event(
        self, data: dict[str, Any], session_id: str, step_index: int = 1
    ) -> BrainEvent:
        lat = data.get("latency") or {}
        coords = data.get("coordinates")
        if coords is None and "x" in data and "y" in data:
            coords = [data["x"], data["y"]]
        return BrainEvent(
            event_id=str(data.get("event_id") or uuid.uuid4().hex[:12]),
            session_id=str(data.get("session_id") or session_id),
            step_index=int(data.get("step_index", step_index)),
            timestamp_ms=int(data.get("timestamp_ms", int(time.time() * 1000))),
            mode=data.get("mode", self.mode),
            provider=str(data.get("provider") or self.provider),
            action_type=str(data.get("action_type") or data.get("action") or "observe"),
            target=str(data.get("target") or "System"),
            target_meta=dict(data.get("target_meta") or {}),
            text=data.get("text"),
            keys=list(data.get("keys") or []),
            coordinates=(int(coords[0]), int(coords[1])) if coords else None,
            viewport=dict(data.get("viewport") or DEFAULT_VIEWPORT),
            ui_hash=data.get("ui_hash"),
            latency=StageLatency(
                capture_ms=float(lat.get("capture_ms", data.get("capture_ms", 0.0))),
                inference_ms=float(
                    lat.get("inference_ms", lat.get("planner_ms", data.get("inference_ms", 0.0)))
                ),
                execution_ms=float(
                    lat.get("execution_ms", lat.get("os_exec_ms", data.get("execution_ms", 0.0)))
                ),
            ),
            status=str(data.get("status", "ok")),
            verified=bool(data.get("verified", True)),
            raw=data,
        )
