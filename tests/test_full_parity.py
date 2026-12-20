"""Offline parity tests for 9-tool MCP HTTP auth, planner, voice, providers, and 6-clocks."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.bridge.mcp_guard import McpGuard
from backend.main import app
from backend.mcp.server import (
    MCP_TOOLS,
    AirlockMcpServer,
    create_mcp_http_app,
    validate_mcp_bind_host,
)
from backend.planner import decide_step, dispatch_streaming_lines, parse_fast_command
from backend.profiler.storage import StudioStorage
from backend.providers import SUPPORTED_PROVIDERS, check_codex_cli_available, parse_provider_id
from backend.voice.stt import TTSConfig, build_realtime_frame, synthesize_reply, transcribe_stream


def test_mcp_9_tools_and_bearer_auth(
    isolated_storage: StudioStorage, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FREEFALL_MCP_TOKEN", "test-secret-token")
    abort_ev = asyncio.Event()
    guard = McpGuard(storage=isolated_storage)
    srv = AirlockMcpServer(guard=guard, storage=isolated_storage, abort_event=abort_ev)
    assert len(srv.list_tools()) == 9
    assert {t["name"] for t in MCP_TOOLS} == {
        "freefall_observe",
        "freefall_run_task",
        "freefall_task_status",
        "freefall_tasks",
        "freefall_act",
        "freefall_decide",
        "freefall_point",
        "freefall_stop",
        "freefall_set_mode",
    }

    with pytest.raises(ValueError):
        validate_mcp_bind_host("0.0.0.0")
    assert validate_mcp_bind_host("127.0.0.1") == "127.0.0.1"

    http_app = create_mcp_http_app(srv)
    with TestClient(http_app) as client:
        assert client.get("/tools").status_code == 401
        assert (
            client.get("/tools", headers={"Authorization": "Bearer wrong"}).status_code
            == 401
        )
        ok_tools = client.get(
            "/tools", headers={"Authorization": "Bearer test-secret-token"}
        )
        assert ok_tools.status_code == 200
        assert len(ok_tools.json()["tools"]) == 9

        rpc_list = client.post(
            "/mcp",
            headers={"Authorization": "Bearer test-secret-token"},
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
        )
        assert rpc_list.status_code == 200
        assert len(rpc_list.json()["result"]["tools"]) == 9

        # Restricted app blocked by McpGuard
        blocked = client.post(
            "/mcp",
            headers={"Authorization": "Bearer test-secret-token"},
            json={
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {"name": "freefall_act", "arguments": {"app": "1Password"}},
            },
        )
        assert blocked.status_code == 200
        assert blocked.json()["result"]["blocked"] is True

        # freefall_stop triggers abort_event
        stop = client.post(
            "/mcp",
            headers={"Authorization": "Bearer test-secret-token"},
            json={
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "freefall_stop", "arguments": {}},
            },
        )
        assert stop.json()["result"]["halted"] is True
        assert abort_ev.is_set()


async def test_grammar_streaming_and_decider() -> None:
    cmd = parse_fast_command("click Notes:Search")
    assert cmd is not None and cmd.action == "click" and cmd.target == "Notes:Search"

    abort_ev = asyncio.Event()
    dispatched = await dispatch_streaming_lines(
        ["click A", "stop", "click B"], abort_event=abort_ev
    )
    assert len(dispatched) == 1
    assert abort_ev.is_set()

    assert decide_step(action="click", goal_met=True).decision == "done"
    assert decide_step(action="click", target="delete file").decision == "risky"
    assert decide_step(action="click", ui_drifted=True).decision == "stale"
    assert decide_step(action="click", target="Search").decision == "continue"


async def test_voice_stt_tts_and_providers() -> None:
    chunks = await transcribe_stream(b"\x00\x00", model="mock", offline=True)
    assert len(chunks) == 2
    assert chunks[0].is_final is False and chunks[1].is_final is True
    assert synthesize_reply("hello", TTSConfig(enabled=False)) is False
    assert build_realtime_frame()["preview"] is True

    assert len(SUPPORTED_PROVIDERS) >= 9
    assert parse_provider_id("ollama:local").local is True
    assert isinstance(check_codex_cli_available(), bool)


def test_six_clocks_redacted_jsonl_and_settings_api(
    isolated_storage: StudioStorage, tmp_path: Path
) -> None:
    isolated_storage.record_action_event(
        event_id="ev-sec-1",
        session_id="sess-sec-1",
        action_type="type",
        target="Login:Password",
        payload={"text": "my-secret-pw", "is_password": True, "token": "abc"},
        capture_ms=10.0,
        inference_ms=20.0,
        execution_ms=5.0,
    )
    summary = isolated_storage.get_latency_summary("sess-sec-1")
    for key in (
        "avg_observation_ms",
        "avg_transport_ms",
        "avg_inference_ms",
        "avg_dispatch_ms",
        "avg_app_response_ms",
        "avg_feedback_ms",
    ):
        assert key in summary

    jsonl_path = isolated_storage.export_session_jsonl(
        "sess-sec-1", runs_dir=tmp_path / "runs"
    )
    data = json.loads(jsonl_path.read_text(encoding="utf-8").splitlines()[0])
    assert data["payload"]["text"] == "[REDACTED]"
    assert data["payload"]["token"] == "[REDACTED]"

    with TestClient(app) as client:
        s = client.get("/api/settings")
        assert s.status_code == 200
        assert "safety_countdown_s" in s.json()

        n = client.post(
            "/api/settings/notes",
            json={"app_id": "msedge.exe", "note": "Prefer Cmd+L for URL bar"},
        )
        assert n.status_code == 200
        assert any(item["app_id"] == "msedge.exe" for item in n.json()["app_notes"])
