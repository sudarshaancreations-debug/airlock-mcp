"""Offline tests for `BrainClient` WebSocket normalization and `MockDemoStream`."""

from __future__ import annotations

from backend.bridge.brain_client import BrainClient, MockDemoStream
from backend.profiler.storage import StudioStorage


async def test_mock_demo_stream_emits_four_actions_with_coordinates() -> None:
    stream = MockDemoStream(mode="dry-run", provider="fake:demo")
    events = [ev async for ev in stream.events(session_id="sess-mock-1", delay_s=0.0)]
    assert len(events) == 4
    assert [e.action_type for e in events] == ["click", "click", "type", "press"]
    assert events[0].coordinates == (210, 136)
    assert events[1].coordinates == (720, 148)
    assert events[2].text == "freefall flightdeck"
    assert events[3].keys == ["Return"]


async def test_brain_client_persists_coordinates_and_broadcasts(
    isolated_storage: StudioStorage,
) -> None:
    seen: list[str] = []
    client = BrainClient(provider="fake:demo", mode="dry-run", storage=isolated_storage)
    client.subscribe(lambda ev: seen.append(ev.event_id))

    events = [ev async for ev in client.stream_events(session_id="sess-bc-1")]
    assert len(events) == 4
    assert len(seen) == 4

    stored = isolated_storage.get_session_events("sess-bc-1")
    assert len(stored) == 4
    assert stored[0]["action_type"] == "click"
    assert stored[0]["payload"]["x"] == 210
    assert stored[0]["payload"]["y"] == 136
    assert stored[0]["payload"]["viewport"] == {"width": 1440, "height": 900}


def test_normalize_websocket_payload() -> None:
    client = BrainClient(provider="local", mode="background")
    ev = client.normalize_event(
        {
            "action": "click",
            "target": "Safari:URL",
            "coordinates": [420, 64],
            "latency": {"capture_ms": 9.5, "planner_ms": 21.0, "os_exec_ms": 2.5},
        },
        session_id="sess-ws-1",
        step_index=1,
    )
    assert ev.session_id == "sess-ws-1"
    assert ev.action_type == "click"
    assert ev.coordinates == (420, 64)
    assert ev.latency.total_ms == 33.0
