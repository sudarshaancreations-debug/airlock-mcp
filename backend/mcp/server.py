"""App-scoped 9-tool MCP server (stdio + Bearer-authenticated HTTP on 127.0.0.1:8766)."""

from __future__ import annotations

import asyncio
import hmac
import os
from typing import Any

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

from backend.bridge.mcp_guard import McpGuard
from backend.planner.decider import decide_step
from backend.profiler.storage import StudioStorage

LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}

MCP_TOOLS: tuple[dict[str, Any], ...] = (
    {"name": "freefall_observe", "description": "Observe current window state (app-scoped)."},
    {"name": "freefall_run_task", "description": "Run a taught Airlock task by ID."},
    {"name": "freefall_task_status", "description": "Inspect status and steps of a task."},
    {"name": "freefall_tasks", "description": "List all tasks in Airlock TaskManager."},
    {"name": "freefall_act", "description": "Execute a guarded UI action (respects Kill-Switch)."},
    {"name": "freefall_decide", "description": "Evaluate step completion & risk."},
    {"name": "freefall_point", "description": "Highlight a target coordinate or Guide reticle."},
    {"name": "freefall_stop", "description": "Trigger Emergency Stop kill-switch."},
    {
        "name": "freefall_set_mode",
        "description": "Switch runtime mode (dry-run|background|drive|guide).",
    },
)


def validate_mcp_bind_host(host: str, *, allow_remote: bool = False) -> str:
    """Refuse non-loopback `--host` unless `allow_remote=True`."""
    if not allow_remote and host.strip().lower() not in LOOPBACK_HOSTS:
        raise ValueError(
            f"Refusing non-loopback MCP HTTP host '{host}' without explicit override."
        )
    return host


def get_expected_mcp_token() -> str | None:
    """Read `FREEFALL_MCP_TOKEN` or `AIRLOCK_MCP_TOKEN` from environment."""
    return os.environ.get("FREEFALL_MCP_TOKEN") or os.environ.get("AIRLOCK_MCP_TOKEN")


class AirlockMcpServer:
    """Executes all 9 MCP tools through `McpGuard` and `abort_event`."""

    def __init__(
        self,
        *,
        guard: McpGuard,
        storage: StudioStorage,
        abort_event: asyncio.Event,
    ) -> None:
        self.guard = guard
        self.storage = storage
        self.abort_event = abort_event
        self.mode = "dry-run"

    def list_tools(self) -> list[dict[str, Any]]:
        return list(MCP_TOOLS)

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        args = arguments or {}
        if name not in {t["name"] for t in MCP_TOOLS}:
            raise KeyError(f"Unknown MCP tool '{name}'")

        allowed, reason = self.guard.validate_tool_call(name, args)
        if not allowed:
            return {"ok": False, "blocked": True, "error": reason}

        if name == "freefall_stop":
            self.abort_event.set()
            return {"ok": True, "halted": True}

        if name == "freefall_act":
            if self.abort_event.is_set():
                return {"ok": False, "halted": True, "error": "Emergency stop active"}
            return {
                "ok": True,
                "mode": self.mode,
                "action": args.get("action", "click"),
                "target": args.get("target", ""),
            }

        if name == "freefall_observe":
            windows = list(args.get("windows") or [])
            return {"ok": True, "windows": self.guard.filter_windows(windows)}

        if name == "freefall_tasks":
            return {"ok": True, "tasks": self.storage.list_tasks()}

        if name == "freefall_task_status":
            tid = str(args.get("task_id", ""))
            task = self.storage.get_task(tid)
            return {"ok": task is not None, "task": task}

        if name == "freefall_run_task":
            if self.abort_event.is_set():
                return {"ok": False, "halted": True, "error": "Emergency stop active"}
            tid = str(args.get("task_id", ""))
            return {"ok": True, "task_id": tid, "queued": True}

        if name == "freefall_decide":
            dec = decide_step(
                action=str(args.get("action", "click")),
                target=str(args.get("target", "")),
                goal_met=bool(args.get("goal_met", False)),
                ui_drifted=bool(args.get("ui_drifted", False)),
            )
            return {"ok": True, "decision": dec.decision, "reason": dec.reason}

        if name == "freefall_point":
            return {
                "ok": True,
                "x": args.get("x", 0),
                "y": args.get("y", 0),
                "label": args.get("label", ""),
            }

        if name == "freefall_set_mode":
            self.mode = str(args.get("mode", "dry-run"))
            return {"ok": True, "mode": self.mode}

        return {"ok": True}


class JsonRpcRequest(BaseModel):
    jsonrpc: str = "2.0"
    id: int | str | None = 1
    method: str
    params: dict[str, Any] = {}


def create_mcp_http_app(server: AirlockMcpServer) -> FastAPI:
    """Create the Bearer-authenticated MCP HTTP FastAPI app."""
    mcp_app = FastAPI(title="Airlock MCP HTTP", version="1.2.0")

    def _require_bearer(authorization: str | None) -> None:
        expected = get_expected_mcp_token()
        if not expected:
            return
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Missing Bearer token")
        provided = authorization.removeprefix("Bearer ").strip()
        if not hmac.compare_digest(provided, expected):
            raise HTTPException(status_code=401, detail="Invalid Bearer token")

    @mcp_app.get("/tools")
    async def list_tools_http(
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        _require_bearer(authorization)
        return {"tools": server.list_tools()}

    @mcp_app.post("/mcp")
    async def mcp_rpc(
        req: JsonRpcRequest,
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        _require_bearer(authorization)
        if req.method == "tools/list":
            return {"jsonrpc": "2.0", "id": req.id, "result": {"tools": server.list_tools()}}
        if req.method == "tools/call":
            tool_name = str(req.params.get("name", ""))
            tool_args = dict(req.params.get("arguments") or {})
            try:
                res = server.call_tool(tool_name, tool_args)
            except KeyError as exc:
                raise HTTPException(status_code=404, detail=str(exc)) from exc
            return {"jsonrpc": "2.0", "id": req.id, "result": res}
        raise HTTPException(status_code=400, detail=f"Unsupported method '{req.method}'")

    return mcp_app
