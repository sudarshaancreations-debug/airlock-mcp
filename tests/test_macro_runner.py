"""Offline mocked tests for MacroRecorder, MacroRunner, and FastAPI endpoints."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from backend.bridge.brain_client import BrainClient
from backend.macros.recorder import MacroRecorder
from backend.macros.runner import MacroRunner
from backend.macros.schema import MacroStep
from backend.main import app
from backend.profiler.storage import StudioStorage


async def test_record_from_storage_and_yaml_roundtrip(
    isolated_storage: StudioStorage, tmp_path: Path
) -> None:
    client = BrainClient(provider="fake:demo", mode="dry-run", storage=isolated_storage)
    events = [ev async for ev in client.stream_events(session_id="sess-rec-1")]
    assert len(events) == 4

    recorder = MacroRecorder()
    macro = recorder.record_from_storage(
        isolated_storage, session_id="sess-rec-1", name="notes-search"
    )
    out = recorder.save_yaml(macro, tmp_path / "notes_search.yaml")
    loaded = recorder.load_yaml(out)
    assert loaded.name == "notes-search"
    assert loaded.target_app == "Notes"
    assert [s.action for s in loaded.steps] == ["click", "click", "type", "press"]


async def test_macro_runner_deterministic_replay() -> None:
    recorder = MacroRecorder()
    macro = recorder.load_yaml(Path("macros/examples/demo_search.yaml"))
    runner = MacroRunner(brain_client=BrainClient(provider="fake:demo"))
    result = await runner.run(macro, dry_run=True)

    assert result.ok is True
    assert result.halted is False
    assert result.total_steps == 4
    assert result.fallback_count == 0
    assert all(step.mode_used == "deterministic" for step in result.steps)


async def test_macro_runner_falls_back_only_on_drifted_step() -> None:
    recorder = MacroRecorder()
    macro = recorder.load_yaml(Path("macros/examples/demo_search.yaml"))
    runner = MacroRunner(brain_client=BrainClient(provider="fake:demo"))

    def drifted_ui(step: MacroStep) -> dict:
        if step.id == "step-2":
            return {
                "ui_hash": "notes-search-moved-v2",
                "elements": [
                    {
                        "app": "Notes",
                        "role": "AXTextField",
                        "title": "Search",
                        "bounds": [280, 94, 240, 28],
                    }
                ],
            }
        return {
            "ui_hash": step.expected_state.get("ui_hash"),
            "elements": [step.target_meta] if step.target_meta else [],
        }

    result = await runner.run(macro, ui_provider=drifted_ui, dry_run=True)
    assert result.ok is True
    assert result.fallback_count == 1
    assert result.steps[0].mode_used == "deterministic"
    assert result.steps[1].mode_used == "llm_fallback"
    assert result.steps[1].drifted is True
    assert result.steps[1].details["exec"]["coordinates"] == [400, 108]


def test_fastapi_offline_routes(isolated_storage: StudioStorage) -> None:
    with TestClient(app) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"

        demo = client.post(
            "/api/sessions/demo", json={"mode": "dry-run", "provider": "fake:demo"}
        )
        assert demo.status_code == 200
        sid = demo.json()["session_id"]

        detail = client.get(f"/api/sessions/{sid}")
        assert detail.status_code == 200
        assert len(detail.json()["events"]) == 4

        macros = client.get("/api/macros")
        assert macros.status_code == 200
        assert any(m["name"] == "demo-search" for m in macros.json()["macros"])

        run = client.post(
            "/api/macros/demo-search/run",
            json={"dry_run": True, "simulate_drift": False},
        )
        assert run.status_code == 200
        assert run.json()["ok"] is True
        assert run.json()["fallback_count"] == 0
