"""FastAPI app + WebSocket hub + static UI mount on 127.0.0.1:8787."""

from __future__ import annotations

import asyncio
import time
import uuid
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend.bridge.brain_client import BrainClient, RunMode
from backend.bridge.mcp_guard import DEFAULT_EXCLUDED_APPS, McpGuard, McpPolicy
from backend.config import get_settings
from backend.macros.exporter import ExportFormat, export_macro_script
from backend.macros.recorder import MacroRecorder
from backend.macros.runner import BrainActionExecutor, MacroRunner
from backend.platform_info import get_platform_info
from backend.profiler.parser import parse_replay_output
from backend.profiler.storage import StudioStorage
from backend.tasks.manager import TaskManager

settings = get_settings()

app = FastAPI(
    title="Airlock",
    version="1.0.0",
    description=(
        "Airlock workbench: observability, visual click-target replay, latency profiling, "
        "teach-once tasks, and app-scoped MCP guardrails for Freefall."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:3000", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class AppState:
    """Shared runtime state for REST and WebSocket endpoints."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        resolved_db = db_path if db_path is not None else settings.db_path
        self.storage = StudioStorage(resolved_db)
        self.abort_event = asyncio.Event()
        saved_policy = self.storage.get_active_mcp_policy()
        if saved_policy:
            policy = McpPolicy(
                allow_apps=saved_policy["allow_apps"],
                exclude_apps=saved_policy["exclude_apps"],
            )
        else:
            policy = McpPolicy(
                allow_apps=[], exclude_apps=list(DEFAULT_EXCLUDED_APPS)
            )
            self.storage.save_mcp_policy(
                allow_apps=policy.allow_apps,
                exclude_apps=policy.exclude_apps,
            )
        self.mcp_guard = McpGuard(policy=policy, storage=self.storage)
        self.recorder = MacroRecorder()
        self.macros_dir = settings.macros_dir
        self.active_mode: RunMode = "dry-run"
        self.active_provider: str = settings.default_provider
        self.demo_mode: bool = False
        self.settings_state: dict[str, Any] = {
            "safety_countdown_s": 5,
            "sensitive_categories": ["send", "delete", "pay", "password", "quit", "close"],
            "pause_on_manual_input": True,
            "pointer_tolerance_px": 24,
            "private_app": "",
            "stt_model": "whisper-local",
            "stt_language": "en",
            "spoken_replies": False,
            "realtime_preview": False,
        }
        self.ws_clients: set[WebSocket] = set()
        self.task_manager = TaskManager(
            storage=self.storage,
            mcp_guard=self.mcp_guard,
            macros_dir=self.macros_dir,
            abort_event=self.abort_event,
            ws_url=settings.brain_ws_url,
        )

    def sync_task_manager(self) -> None:
        self.task_manager.storage = self.storage
        self.task_manager.mcp_guard = self.mcp_guard
        self.task_manager.macros_dir = self.macros_dir
        self.task_manager.abort_event = self.abort_event


state = AppState()


class DemoRunRequest(BaseModel):
    mode: RunMode | None = None
    provider: str | None = None
    text: str = "open Notes and search freefall flightdeck"


class SessionImportRequest(BaseModel):
    session_id: str | None = None
    mode: RunMode = "dry-run"
    provider: str = "fake:demo"
    log_text: str


class RecordMacroRequest(BaseModel):
    name: str
    description: str = ""


class MacroRunRequest(BaseModel):
    dry_run: bool = True
    fallback_provider: str | None = None
    simulate_drift: bool = False


class McpPolicyRequest(BaseModel):
    allow_apps: list[str] = []
    exclude_apps: list[str] = list(DEFAULT_EXCLUDED_APPS)
    redact_titles: bool = True


class RuntimeConfigRequest(BaseModel):
    provider: str
    mode: RunMode


class CreateTaskRequest(BaseModel):
    title: str
    description: str = ""
    target_app: str = "Notes"
    order_index: int | None = None


class TeachTaskRequest(BaseModel):
    mode: RunMode | None = None
    provider: str | None = None


class RunTaskRequest(BaseModel):
    dry_run: bool = True
    fallback_provider: str | None = None


class RunQueueRequest(BaseModel):
    task_ids: list[str] | None = None
    dry_run: bool = True
    fallback_provider: str | None = None


async def _broadcast_event(payload: dict[str, Any]) -> None:
    stale: list[WebSocket] = []
    for ws in list(state.ws_clients):
        try:
            await ws.send_json(payload)
        except Exception:
            stale.append(ws)
    for ws in stale:
        state.ws_clients.discard(ws)


@app.get("/api/health")
async def health() -> dict[str, Any]:
    pinfo = get_platform_info()
    return {
        "status": "halted" if state.abort_event.is_set() else "ok",
        "halted": state.abort_event.is_set(),
        "mode": state.active_mode,
        "provider": state.active_provider,
        "demo_mode": state.demo_mode,
        "platform": pinfo.platform,
        "platform_display": pinfo.display_name,
        "stop_hotkey_label": pinfo.stop_hotkey_label,
        "ptt_hotkey_label": pinfo.ptt_hotkey_label,
        "default_excluded_apps": list(pinfo.default_excluded_apps),
    }


@app.post("/api/emergency-stop")
async def emergency_stop() -> dict[str, Any]:
    state.abort_event.set()
    ts = datetime.now(UTC).isoformat()
    state.storage.record_action_event(
        event_id=f"stop-{uuid.uuid4().hex[:8]}",
        session_id="system-safety",
        action_type="emergency_stop",
        target="Airlock",
        payload={"halted": True, "timestamp": ts},
        status="halted",
        mode=state.active_mode,
        provider=state.active_provider,
        timestamp_ms=int(time.time() * 1000),
    )
    payload = {"type": "emergency_stop", "halted": True, "timestamp": ts}
    await _broadcast_event(payload)
    return payload


@app.post("/api/emergency-stop/reset")
async def reset_emergency_stop() -> dict[str, Any]:
    state.abort_event.clear()
    ts = datetime.now(UTC).isoformat()
    payload = {"type": "emergency_stop_reset", "halted": False, "timestamp": ts}
    await _broadcast_event(payload)
    return payload


@app.get("/api/runtime/config")
async def get_runtime_config() -> dict[str, Any]:
    pinfo = get_platform_info()
    return {
        "provider": state.active_provider,
        "mode": state.active_mode,
        "halted": state.abort_event.is_set(),
        "platform": pinfo.platform,
        "platform_display": pinfo.display_name,
        "stop_hotkey_label": pinfo.stop_hotkey_label,
        "ptt_hotkey_label": pinfo.ptt_hotkey_label,
        "default_excluded_apps": list(pinfo.default_excluded_apps),
    }


@app.put("/api/runtime/config")
async def update_runtime_config(req: RuntimeConfigRequest) -> dict[str, Any]:
    state.active_provider = req.provider
    state.active_mode = req.mode
    payload = {
        "type": "config_updated",
        "provider": state.active_provider,
        "mode": state.active_mode,
    }
    await _broadcast_event(payload)
    return {
        "provider": state.active_provider,
        "mode": state.active_mode,
        "halted": state.abort_event.is_set(),
    }


@app.get("/api/sessions")
async def list_sessions() -> dict[str, Any]:
    return {"sessions": state.storage.list_sessions()}


@app.get("/api/sessions/compare")
async def compare_sessions() -> dict[str, Any]:
    """Aggregate P50/P95 and stage latency averages grouped by provider."""
    sessions = state.storage.list_sessions(limit=100)
    by_provider: dict[str, list[dict[str, Any]]] = {}
    for sess in sessions:
        summary = state.storage.get_latency_summary(sess["id"])
        if summary["event_count"] == 0:
            continue
        by_provider.setdefault(sess["provider"], []).append(summary)

    comparisons: list[dict[str, Any]] = []
    for provider, items in sorted(by_provider.items()):
        n = len(items)
        comparisons.append(
            {
                "provider": provider,
                "sessions": n,
                "avg_capture_ms": round(sum(i["avg_capture_ms"] for i in items) / n, 2),
                "avg_inference_ms": round(
                    sum(i["avg_inference_ms"] for i in items) / n, 2
                ),
                "avg_execution_ms": round(
                    sum(i["avg_execution_ms"] for i in items) / n, 2
                ),
                "avg_p50_ms": round(sum(i["p50_total_ms"] for i in items) / n, 2),
                "avg_p95_ms": round(sum(i["p95_total_ms"] for i in items) / n, 2),
            }
        )
    return {"providers": comparisons}


@app.get("/api/sessions/{session_id}")
async def get_session(session_id: str) -> dict[str, Any]:
    session = state.storage.get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    events = state.storage.get_session_events(session_id)
    summary = state.storage.get_latency_summary(session_id)
    return {"session": session, "summary": summary, "events": events}


@app.post("/api/sessions/import")
async def import_session(req: SessionImportRequest) -> dict[str, Any]:
    frames = parse_replay_output(req.log_text)
    if not frames:
        raise HTTPException(status_code=400, detail="No valid replay/bench frames found")
    sid = req.session_id or f"import-{uuid.uuid4().hex[:8]}"
    for frame in frames:
        state.storage.record_action_event(
            event_id=f"{sid}-{frame.step_index}",
            session_id=sid,
            step_index=frame.step_index,
            action_type=frame.action_type,
            target=frame.target,
            payload={"imported": True},
            capture_ms=frame.capture_ms,
            inference_ms=frame.inference_ms,
            execution_ms=frame.execution_ms,
            status=frame.status,
            mode=req.mode,
            provider=req.provider,
        )
    return {
        "session_id": sid,
        "summary": state.storage.get_latency_summary(sid),
        "events": state.storage.get_session_events(sid),
    }


@app.post("/api/sessions/demo")
async def run_demo_session(req: DemoRunRequest) -> dict[str, Any]:
    if state.abort_event.is_set():
        raise HTTPException(
            status_code=409, detail="Execution halted: reset emergency stop first"
        )
    mode = req.mode or state.active_mode
    provider = req.provider or state.active_provider
    state.active_mode = mode
    state.active_provider = provider
    client = BrainClient(
        ws_url=settings.brain_ws_url,
        provider=provider,
        mode=mode,
        storage=state.storage,
        abort_event=state.abort_event,
    )
    events: list[dict[str, Any]] = []
    async for ev in client.stream_events(prompt_text=req.text):
        dumped = ev.model_dump()
        events.append(dumped)
        await _broadcast_event({"type": "action_event", "event": dumped})
    sid = events[0]["session_id"] if events else "empty"
    return {
        "session_id": sid,
        "private_app": state.settings_state.get("private_app") or None,
        "summary": state.storage.get_latency_summary(sid),
        "events": events,
    }


def _find_macro_file(name: str) -> Path | None:
    if not state.macros_dir.exists():
        return None
    for yaml_file in sorted(state.macros_dir.rglob("*.yaml")):
        macro = state.recorder.load_yaml(yaml_file)
        if macro.name == name or yaml_file.stem == name:
            return yaml_file
    return None


@app.get("/api/macros")
async def list_macros() -> dict[str, Any]:
    items: list[dict[str, Any]] = []
    if state.macros_dir.exists():
        for yaml_file in sorted(state.macros_dir.rglob("*.yaml")):
            macro = state.recorder.load_yaml(yaml_file)
            items.append(
                {
                    "name": macro.name,
                    "path": str(yaml_file),
                    "target_app": macro.target_app,
                    "mode": macro.mode,
                    "step_count": len(macro.steps),
                    "description": macro.description,
                    "steps": [s.model_dump() for s in macro.steps],
                    "yaml": yaml_file.read_text(encoding="utf-8"),
                }
            )
    return {"macros": items}


@app.post("/api/macros/record/{session_id}")
async def record_macro_from_session(
    session_id: str, req: RecordMacroRequest
) -> dict[str, Any]:
    try:
        macro = state.recorder.record_from_storage(
            state.storage, session_id=session_id, name=req.name, description=req.description
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    out_path = state.macros_dir / f"{req.name}.yaml"
    saved = state.recorder.save_yaml(macro, out_path)
    return {"name": macro.name, "path": str(saved), "steps": len(macro.steps)}


@app.get("/api/macros/{name}/export")
async def export_macro_endpoint(name: str, fmt: ExportFormat = "shell") -> dict[str, Any]:
    yaml_path = _find_macro_file(name)
    if yaml_path is None:
        raise HTTPException(status_code=404, detail=f"Macro '{name}' not found")
    macro = state.recorder.load_yaml(yaml_path)
    return {
        "name": macro.name,
        "format": fmt,
        "script": export_macro_script(macro, yaml_path, fmt=fmt),
    }


@app.post("/api/macros/{name}/run")
async def run_macro_by_name(name: str, req: MacroRunRequest) -> dict[str, Any]:
    yaml_path = _find_macro_file(name)
    if yaml_path is None:
        raise HTTPException(status_code=404, detail=f"Macro '{name}' not found")
    macro = state.recorder.load_yaml(yaml_path)
    provider = req.fallback_provider or state.active_provider
    client = BrainClient(
        ws_url=settings.brain_ws_url,
        provider=provider,
        mode="dry-run" if req.dry_run else "drive",
        abort_event=state.abort_event,
    )
    executor = None if req.dry_run else BrainActionExecutor(client)
    runner = MacroRunner(
        brain_client=client, executor=executor, abort_event=state.abort_event
    )

    ui_provider = None
    if req.simulate_drift and macro.steps:
        first_id = macro.steps[0].id

        def _drifted(step: Any) -> dict[str, Any]:
            if step.id == first_id:
                return {
                    "ui_hash": "drifted-ui-hash",
                    "elements": [
                        {
                            "app": macro.target_app or "Notes",
                            "role": "AXTextField",
                            "title": step.target_meta.get("title", "Search"),
                            "bounds": [280, 94, 240, 28],
                        }
                    ],
                }
            return {
                "ui_hash": step.expected_state.get("ui_hash"),
                "elements": [step.target_meta] if step.target_meta else [],
            }

        ui_provider = _drifted

    result = await runner.run(macro, ui_provider=ui_provider, dry_run=req.dry_run)
    payload = asdict(result)
    await _broadcast_event({"type": "macro_run", "result": payload})
    return payload


@app.get("/api/tasks")
async def list_tasks() -> dict[str, Any]:
    state.sync_task_manager()
    return {"tasks": state.storage.list_tasks()}


@app.post("/api/tasks")
async def create_task(req: CreateTaskRequest) -> dict[str, Any]:
    state.sync_task_manager()
    task = state.task_manager.create_task(
        title=req.title,
        description=req.description,
        target_app=req.target_app,
        order_index=req.order_index,
    )
    return {"task": task}


@app.delete("/api/tasks/{task_id}")
async def delete_task(task_id: str) -> dict[str, Any]:
    deleted = state.storage.delete_task(task_id)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Task '{task_id}' not found")
    return {"deleted": True, "task_id": task_id}


@app.post("/api/tasks/{task_id}/teach")
async def teach_task(task_id: str, req: TeachTaskRequest) -> dict[str, Any]:
    state.sync_task_manager()
    try:
        task = await state.task_manager.teach_task(
            task_id,
            mode=req.mode or state.active_mode,
            provider=req.provider or state.active_provider,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    await _broadcast_event({"type": "task_updated", "task": task})
    return {"task": task}


@app.post("/api/tasks/queue/run")
@app.post("/api/tasks/run-queue")
async def run_task_queue(req: RunQueueRequest) -> dict[str, Any]:
    state.sync_task_manager()
    outcomes = await state.task_manager.run_queue(
        task_ids=req.task_ids,
        dry_run=req.dry_run,
        fallback_provider=req.fallback_provider or state.active_provider,
    )
    await _broadcast_event({"type": "task_queue_completed", "count": len(outcomes)})
    return {"outcomes": outcomes}


@app.post("/api/tasks/{task_id}/run")
async def run_task(task_id: str, req: RunTaskRequest) -> dict[str, Any]:
    state.sync_task_manager()
    try:
        outcome = await state.task_manager.run_task(
            task_id,
            dry_run=req.dry_run,
            fallback_provider=req.fallback_provider or state.active_provider,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    await _broadcast_event({"type": "task_updated", "task": outcome["task"]})
    return outcome


class TeachStepRequest(BaseModel):
    action_type: str = "click"
    target: str = "Notes:Search"
    payload: dict[str, Any] = {}


@app.post("/api/tasks/{task_id}/teach/start")
async def start_teach_task(task_id: str) -> dict[str, Any]:
    state.sync_task_manager()
    try:
        task = state.task_manager.start_teaching(task_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    await _broadcast_event({"type": "task_updated", "task": task})
    return {"task": task}


@app.post("/api/tasks/{task_id}/teach/step")
async def add_teach_task_step(task_id: str, req: TeachStepRequest) -> dict[str, Any]:
    state.sync_task_manager()
    try:
        task = state.task_manager.add_teach_step(
            task_id,
            action_type=req.action_type,
            target=req.target,
            payload=req.payload,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    await _broadcast_event({"type": "task_updated", "task": task})
    return {"task": task}


@app.post("/api/tasks/{task_id}/teach/finish")
async def finish_teach_task(task_id: str, req: TeachTaskRequest) -> dict[str, Any]:
    state.sync_task_manager()
    try:
        task = state.task_manager.finish_teaching(
            task_id,
            mode=req.mode or state.active_mode,
            provider=req.provider or state.active_provider,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    await _broadcast_event({"type": "task_updated", "task": task})
    return {"task": task}





@app.get("/api/settings")
async def get_app_settings() -> dict[str, Any]:
    pinfo = get_platform_info()
    return {
        **state.settings_state,
        "platform": pinfo.platform,
        "platform_display": pinfo.display_name,
        "app_notes": state.storage.list_app_notes(),
        "exclude_apps": state.mcp_guard.policy.exclude_apps,
    }


@app.put("/api/settings")
async def update_app_settings(payload: dict[str, Any]) -> dict[str, Any]:
    for key in (
        "safety_countdown_s",
        "sensitive_categories",
        "pause_on_manual_input",
        "pointer_tolerance_px",
        "private_app",
        "stt_model",
        "stt_language",
        "spoken_replies",
        "realtime_preview",
    ):
        if key in payload:
            state.settings_state[key] = payload[key]
    return await get_app_settings()


@app.post("/api/settings/notes")
async def save_app_note(payload: dict[str, Any]) -> dict[str, Any]:
    app_id = str(payload.get("app_id", "")).strip()
    note = str(payload.get("note", "")).strip()
    if not app_id or not note:
        raise HTTPException(status_code=400, detail="app_id and note are required")
    saved = state.storage.upsert_app_note(app_id, note)
    return {"note": saved, "app_notes": state.storage.list_app_notes()}


@app.get("/api/mcp/policy")
async def get_mcp_policy() -> dict[str, Any]:
    return state.mcp_guard.to_dict()


@app.put("/api/mcp/policy")
async def update_mcp_policy(req: McpPolicyRequest) -> dict[str, Any]:
    policy = McpPolicy(
        allow_apps=req.allow_apps,
        exclude_apps=req.exclude_apps,
        redact_titles=req.redact_titles,
    )
    state.storage.save_mcp_policy(
        allow_apps=policy.allow_apps,
        exclude_apps=policy.exclude_apps,
    )
    state.mcp_guard = McpGuard(policy=policy, storage=state.storage)
    state.sync_task_manager()
    return state.mcp_guard.to_dict()


@app.get("/api/mcp/audit")
async def get_mcp_audit() -> dict[str, Any]:
    return {"logs": state.storage.list_mcp_audit_logs()}


@app.websocket("/ws/live")
async def ws_live(websocket: WebSocket) -> None:
    await websocket.accept()
    state.ws_clients.add(websocket)
    try:
        if not state.abort_event.is_set():
            client = BrainClient(
                ws_url=settings.brain_ws_url,
                provider=state.active_provider,
                mode=state.active_mode,
                storage=state.storage,
                abort_event=state.abort_event,
            )
            async for ev in client.stream_events():
                await websocket.send_json(
                    {"type": "action_event", "event": ev.model_dump()}
                )
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        state.ws_clients.discard(websocket)


_STATIC_UI = Path("frontend/out")
if _STATIC_UI.exists():
    app.mount("/", StaticFiles(directory=str(_STATIC_UI), html=True), name="static-ui")
