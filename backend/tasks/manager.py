"""Teach-Once Autonomous Task Manager with Kill-Switch and MCP Guard enforcement."""

from __future__ import annotations

import asyncio
import uuid
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from backend.bridge.brain_client import BrainClient, RunMode
from backend.bridge.mcp_guard import McpGuard
from backend.macros.recorder import MacroRecorder
from backend.macros.runner import MacroRunner
from backend.profiler.storage import StudioStorage


def _utc_iso() -> str:
    return datetime.now(UTC).isoformat()


class TaskManager:
    """Manages teach-once tasks, deterministic macro recording, and queued execution."""

    def __init__(
        self,
        *,
        storage: StudioStorage,
        mcp_guard: McpGuard,
        macros_dir: Path,
        abort_event: asyncio.Event,
        ws_url: str = "ws://127.0.0.1:8765/ws",
    ) -> None:
        self.storage = storage
        self.mcp_guard = mcp_guard
        self.macros_dir = macros_dir
        self.abort_event = abort_event
        self.ws_url = ws_url
        self.recorder = MacroRecorder()

    def create_task(
        self,
        *,
        title: str,
        description: str = "",
        target_app: str = "Notes",
        order_index: int | None = None,
    ) -> dict[str, Any]:
        task_id = f"task-{uuid.uuid4().hex[:8]}"
        return self.storage.create_task(
            task_id=task_id,
            title=title,
            description=description,
            target_app=target_app,
            order_index=order_index,
        )

    async def teach_task(
        self,
        task_id: str,
        *,
        mode: RunMode = "dry-run",
        provider: str = "fake:demo",
    ) -> dict[str, Any]:
        task = self.storage.get_task(task_id)
        if task is None:
            raise KeyError(f"Task '{task_id}' not found")
        if self.abort_event.is_set():
            return (
                self.storage.update_task(
                    task_id, status="halted", error_message="Emergency stop active"
                )
                or task
            )

        self.storage.update_task(task_id, status="recording", clear_error=True)
        client = BrainClient(
            ws_url=self.ws_url,
            provider=provider,
            mode=mode,
            storage=self.storage,
            abort_event=self.abort_event,
        )
        prompt = task.get("description") or task["title"]
        events = [
            ev
            async for ev in client.stream_events(
                session_id=f"teach-{task_id}", prompt_text=prompt
            )
        ]
        if self.abort_event.is_set():
            return (
                self.storage.update_task(
                    task_id, status="halted", error_message="Halted during teaching"
                )
                or task
            )

        macro = self.recorder.record_events(
            events,
            name=task_id,
            mode=mode,
            provider=provider,
            description=task["title"],
        )
        macro_path = self.recorder.save_yaml(
            macro, self.macros_dir / "tasks" / f"task_{task_id}.yaml"
        )
        self.storage.replace_task_steps(
            task_id,
            [
                {
                    "id": s.id,
                    "action_type": s.action,
                    "target": s.target,
                    "payload": {
                        "coordinates": s.coordinates,
                        "text": s.text,
                        "keys": s.keys,
                    },
                    "status": "ready",
                }
                for s in macro.steps
            ],
        )
        return (
            self.storage.update_task(
                task_id, status="ready", macro_path=str(macro_path), clear_error=True
            )
            or task
        )

    def start_teaching(self, task_id: str) -> dict[str, Any]:
        """Put task into `recording` state and clear any prior steps."""
        task = self.storage.get_task(task_id)
        if task is None:
            raise KeyError(f"Task '{task_id}' not found")
        if self.abort_event.is_set():
            return (
                self.storage.update_task(
                    task_id, status="halted", error_message="Emergency stop active"
                )
                or task
            )
        self.storage.replace_task_steps(task_id, [])
        return (
            self.storage.update_task(task_id, status="recording", clear_error=True)
            or task
        )

    def add_teach_step(
        self,
        task_id: str,
        *,
        action_type: str,
        target: str,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Append a single taught step to a task in `recording` state."""
        task = self.storage.get_task(task_id)
        if task is None:
            raise KeyError(f"Task '{task_id}' not found")
        existing = self.storage.get_task_steps(task_id)
        next_steps = [
            {
                "id": s["id"],
                "action_type": s["action_type"],
                "target": s["target"],
                "payload": s["payload"],
                "status": s["status"],
            }
            for s in existing
        ]
        next_steps.append(
            {
                "id": f"step-{len(next_steps) + 1}",
                "action_type": action_type,
                "target": target,
                "payload": payload or {},
                "status": "ready",
            }
        )
        self.storage.replace_task_steps(task_id, next_steps)
        return self.storage.get_task(task_id) or task

    def finish_teaching(
        self,
        task_id: str,
        *,
        mode: RunMode = "dry-run",
        provider: str = "fake:demo",
    ) -> dict[str, Any]:
        """Compile recorded `task_steps` into `macros/tasks/task_<id>.yaml` and mark `ready`."""
        from backend.macros.schema import FallbackConfig, MacroScript, MacroStep

        task = self.storage.get_task(task_id)
        if task is None:
            raise KeyError(f"Task '{task_id}' not found")
        rows = self.storage.get_task_steps(task_id)
        steps: list[MacroStep] = []
        for idx, row in enumerate(rows, start=1):
            p = row.get("payload") or {}
            steps.append(
                MacroStep(
                    id=f"step-{idx}",
                    action=row["action_type"],
                    target=row["target"],
                    target_meta={"app": task["target_app"], "title": row["target"]},
                    coordinates=p.get("coordinates"),
                    text=p.get("text"),
                    keys=list(p.get("keys") or []),
                )
            )
        macro = MacroScript(
            name=f"task_{task_id}",
            description=task["title"],
            target_app=task["target_app"],
            mode=mode,
            fallback=FallbackConfig(enabled=True, provider=provider, max_retries=1),
            steps=steps,
        )
        macro_path = self.recorder.save_yaml(
            macro, self.macros_dir / "tasks" / f"task_{task_id}.yaml"
        )
        return (
            self.storage.update_task(
                task_id, status="ready", macro_path=str(macro_path), clear_error=True
            )
            or task
        )

    async def run_task(
        self,
        task_id: str,
        *,
        dry_run: bool = True,
        fallback_provider: str = "fake:demo",
    ) -> dict[str, Any]:
        task = self.storage.get_task(task_id)
        if task is None:
            raise KeyError(f"Task '{task_id}' not found")

        if self.abort_event.is_set():
            updated = self.storage.update_task(
                task_id,
                status="halted",
                last_run_at=_utc_iso(),
                error_message="Emergency stop active",
            )
            return {"task": updated, "result": None}

        allowed, reason = self.mcp_guard.validate_tool_call(
            "task_run", {"app": task["target_app"], "task_id": task_id}
        )
        if not allowed:
            updated = self.storage.update_task(
                task_id,
                status="failed",
                last_run_at=_utc_iso(),
                error_message=reason or "Blocked by MCP Guard",
            )
            return {"task": updated, "result": None}

        macro_file = Path(task["macro_path"]) if task.get("macro_path") else None
        if macro_file is None or not macro_file.exists():
            updated = self.storage.update_task(
                task_id,
                status="needs_teaching",
                error_message="Task has no taught macro yet",
            )
            return {"task": updated, "result": None}

        self.storage.update_task(task_id, status="running", clear_error=True)
        macro = self.recorder.load_yaml(macro_file)
        client = BrainClient(
            ws_url=self.ws_url,
            provider=fallback_provider,
            mode="dry-run" if dry_run else "drive",
            abort_event=self.abort_event,
        )
        runner = MacroRunner(brain_client=client, abort_event=self.abort_event)
        run_res = await runner.run(macro, dry_run=dry_run)

        if run_res.halted or self.abort_event.is_set():
            next_status = "halted"
            err = "Execution halted by Emergency Stop"
        elif run_res.ok:
            next_status = "completed"
            err = None
        else:
            next_status = "failed"
            err = "Macro execution failed"

        updated = self.storage.update_task(
            task_id,
            status=next_status,
            last_run_at=_utc_iso(),
            error_message=err,
            clear_error=(err is None),
        )
        return {"task": updated, "result": asdict(run_res)}

    async def run_queue(
        self,
        *,
        task_ids: list[str] | None = None,
        dry_run: bool = True,
        fallback_provider: str = "fake:demo",
    ) -> list[dict[str, Any]]:
        all_tasks = self.storage.list_tasks()
        if task_ids is not None:
            id_set = set(task_ids)
            queue = [t for t in all_tasks if t["id"] in id_set]
        else:
            queue = [t for t in all_tasks if t["status"] in {"ready", "completed"}]

        outcomes: list[dict[str, Any]] = []
        for task in queue:
            if self.abort_event.is_set():
                halted_task = self.storage.update_task(
                    task["id"],
                    status="halted",
                    error_message="Queue halted by Emergency Stop",
                )
                outcomes.append({"task": halted_task, "result": None})
                break
            outcome = await self.run_task(
                task["id"], dry_run=dry_run, fallback_provider=fallback_provider
            )
            outcomes.append(outcome)
            if outcome["task"] and outcome["task"]["status"] == "halted":
                break
        return outcomes
