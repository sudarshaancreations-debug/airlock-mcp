"""Offline tests for Flightdeck upgrades: Kill-Switch, Runtime Config, and Task Manager."""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.main import app, state
from backend.profiler.storage import StudioStorage


def test_emergency_stop_and_reset(isolated_storage: StudioStorage) -> None:
    with TestClient(app) as client:
        stop_res = client.post("/api/emergency-stop")
        assert stop_res.status_code == 200
        assert stop_res.json()["halted"] is True
        assert state.abort_event.is_set()

        # Demo stream must reject while halted
        blocked_demo = client.post("/api/sessions/demo", json={"mode": "dry-run"})
        assert blocked_demo.status_code == 409

        # Reset clears abort_event
        reset_res = client.post("/api/emergency-stop/reset")
        assert reset_res.status_code == 200
        assert reset_res.json()["halted"] is False
        assert not state.abort_event.is_set()


def test_runtime_config_switcher(isolated_storage: StudioStorage) -> None:
    with TestClient(app) as client:
        initial = client.get("/api/runtime/config")
        assert initial.status_code == 200
        assert initial.json()["provider"] == "fake:demo"

        updated = client.put(
            "/api/runtime/config",
            json={"provider": "ollama:local", "mode": "background"},
        )
        assert updated.status_code == 200
        assert updated.json()["provider"] == "ollama:local"
        assert updated.json()["mode"] == "background"


def test_teach_once_task_manager_and_mcp_guard(
    isolated_storage: StudioStorage,
) -> None:
    with TestClient(app) as client:
        created = client.post(
            "/api/tasks",
            json={
                "title": "Search quarterly goals in Notes",
                "target_app": "Notes",
            },
        )
        assert created.status_code == 200
        task = created.json()["task"]
        assert task["status"] == "needs_teaching"

        taught = client.post(f"/api/tasks/{task['id']}/teach", json={})
        assert taught.status_code == 200
        assert taught.json()["task"]["status"] == "ready"
        assert len(taught.json()["task"]["steps"]) == 4

        ran = client.post(f"/api/tasks/{task['id']}/run", json={"dry_run": True})
        assert ran.status_code == 200
        assert ran.json()["task"]["status"] == "completed"
        assert ran.json()["result"]["ok"] is True

        # Queue execution respects Emergency Stop
        client.post("/api/emergency-stop")
        halted_queue = client.post("/api/tasks/run-queue", json={"dry_run": True})
        assert halted_queue.status_code == 200
        assert halted_queue.json()["outcomes"][0]["task"]["status"] == "halted"
        client.post("/api/emergency-stop/reset")

        # Restricted app (1Password) is blocked by McpGuard when running a task
        restricted = client.post(
            "/api/tasks",
            json={"title": "Open vault", "target_app": "1Password"},
        ).json()["task"]
        client.post(f"/api/tasks/{restricted['id']}/teach", json={})
        blocked = client.post(
            f"/api/tasks/{restricted['id']}/run", json={"dry_run": True}
        )
        assert blocked.status_code == 200
        assert blocked.json()["task"]["status"] == "failed"
        assert "1Password" in blocked.json()["task"]["error_message"]


def test_bundled_freefall_package_is_importable() -> None:
    import freefall
    from freefall import cli

    assert hasattr(freefall, "__file__")
    assert callable(cli.main)


def test_step_by_step_teaching_and_queue_run(
    isolated_storage: StudioStorage,
) -> None:
    with TestClient(app) as client:
        task = client.post(
            "/api/tasks",
            json={"title": "Manual teach test", "target_app": "Notes"},
        ).json()["task"]

        s1 = client.post(f"/api/tasks/{task['id']}/teach/start")
        assert s1.status_code == 200
        assert s1.json()["task"]["status"] == "recording"

        s2 = client.post(
            f"/api/tasks/{task['id']}/teach/step",
            json={
                "action_type": "click",
                "target": "Notes:Search",
                "payload": {"coordinates": [720, 148]},
            },
        )
        assert s2.status_code == 200
        assert len(s2.json()["task"]["steps"]) == 1

        s3 = client.post(f"/api/tasks/{task['id']}/teach/finish", json={})
        assert s3.status_code == 200
        assert s3.json()["task"]["status"] == "ready"
        assert "task_" in s3.json()["task"]["macro_path"]

        q = client.post("/api/tasks/queue/run", json={"dry_run": True})
        assert q.status_code == 200
        assert q.json()["outcomes"][0]["task"]["status"] == "completed"


async def test_brain_action_executor_and_export_and_compare(
    isolated_storage: StudioStorage,
) -> None:
    from pathlib import Path

    from backend.bridge.brain_client import BrainClient
    from backend.macros.recorder import MacroRecorder
    from backend.macros.runner import BrainActionExecutor, MacroRunner

    recorder = MacroRecorder()
    macro = recorder.load_yaml(Path("macros/examples/demo_search.yaml"))
    client_brain = BrainClient(provider="fake:demo")
    runner = MacroRunner(
        brain_client=client_brain, executor=BrainActionExecutor(client_brain)
    )
    res = await runner.run(macro, dry_run=False)
    assert res.ok is True
    assert res.steps[0].details["dry_run"] is False

    with TestClient(app) as client:
        client.post("/api/sessions/demo", json={"mode": "dry-run"})
        cmp_res = client.get("/api/sessions/compare")
        assert cmp_res.status_code == 200
        assert cmp_res.json()["providers"][0]["provider"] == "fake:demo"

        exp_sh = client.get("/api/macros/demo-search/export?fmt=shell")
        assert exp_sh.status_code == 200
        assert "airlock replay" in exp_sh.json()["script"]

        exp_ps1 = client.get("/api/macros/demo-search/export?fmt=powershell")
        assert exp_ps1.status_code == 200
        assert "Airlock Macro" in exp_ps1.json()["script"]

        exp_rc = client.get("/api/macros/demo-search/export?fmt=raycast")
        assert exp_rc.status_code == 200
        assert "@raycast.title" in exp_rc.json()["script"]
