"""Offline tests for `freefall replay`/`bench` parsers and SQLite CRUD."""

from __future__ import annotations

from backend.profiler.parser import parse_bench_output, parse_replay_output
from backend.profiler.storage import StudioStorage


def test_parse_replay_markdown_table() -> None:
    sample = """
    | step | action | target | capture_ms | planner_ms | os_exec_ms | status |
    | --- | --- | --- | --- | --- | --- | --- |
    | 1 | click | Notes:Search | 12.5 ms | 24.0 ms | 3.5 ms | ok |
    | 2 | type | Notes:Search | 10.0 ms | 18.0 ms | 4.0 ms | ok |
    """
    frames = parse_replay_output(sample)
    assert len(frames) == 2
    assert frames[0].step_index == 1
    assert frames[0].action_type == "click"
    assert frames[0].total_ms == 40.0
    assert frames[1].execution_ms == 4.0


def test_parse_bench_jsonl_p50_and_p95() -> None:
    import json

    jsonl = "\n".join(
        [
            json.dumps(
                {
                    "step": 1,
                    "action": "click",
                    "target": "Safari:URL",
                    "capture_ms": 10,
                    "inference_ms": 20,
                    "execution_ms": 5,
                }
            ),
            json.dumps(
                {
                    "step": 2,
                    "action": "type",
                    "target": "Safari:URL",
                    "capture_ms": 14,
                    "inference_ms": 30,
                    "execution_ms": 6,
                }
            ),
        ]
    )
    summary = parse_bench_output(jsonl, provider="fake:demo")
    assert summary.provider == "fake:demo"
    assert summary.runs == 2
    assert summary.avg_capture_ms == 12.0
    assert summary.avg_inference_ms == 25.0
    assert summary.avg_execution_ms == 5.5
    assert summary.p50_total_ms == 35.0
    assert summary.p95_total_ms == 50.0


def test_sqlite_session_crud_and_policy(isolated_storage: StudioStorage) -> None:
    isolated_storage.record_action_event(
        event_id="ev-1",
        session_id="sess-sql-1",
        action_type="click",
        target="Notes:Search",
        payload={"coordinates": [300, 88]},
        capture_ms=10.0,
        inference_ms=20.0,
        execution_ms=5.0,
    )
    sessions = isolated_storage.list_sessions()
    assert len(sessions) == 1
    assert sessions[0]["total_steps"] == 1

    summary = isolated_storage.get_latency_summary("sess-sql-1")
    assert summary["event_count"] == 1
    assert summary["p50_total_ms"] == 35.0
    assert summary["p95_total_ms"] == 35.0

    isolated_storage.save_mcp_policy(
        allow_apps=["Notes"], exclude_apps=["1Password", "Keychain Access"]
    )
    policy = isolated_storage.get_active_mcp_policy()
    assert policy is not None
    assert policy["allow_apps"] == ["Notes"]
