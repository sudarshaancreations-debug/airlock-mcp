"""Shared offline pytest fixtures for Freefall Flightdeck."""

from __future__ import annotations

import asyncio
from collections.abc import Generator
from pathlib import Path

import pytest

from backend.bridge.mcp_guard import DEFAULT_EXCLUDED_APPS, McpGuard, McpPolicy
from backend.main import state
from backend.profiler.storage import StudioStorage


@pytest.fixture()
def isolated_storage(tmp_path: Path) -> Generator[StudioStorage, None, None]:
    """Provide an isolated SQLite database & clean abort_event per test."""
    store = StudioStorage(tmp_path / "test_flightdeck.db")
    prev_storage = state.storage
    prev_guard = state.mcp_guard
    prev_macros_dir = state.macros_dir
    prev_abort = state.abort_event
    prev_provider = state.active_provider
    prev_mode = state.active_mode

    state.storage = store
    state.abort_event = asyncio.Event()
    state.active_provider = "fake:demo"
    state.macros_dir = tmp_path / "macros"
    state.macros_dir.mkdir(parents=True, exist_ok=True)
    # Copy example macro into isolated macros dir for API macro tests
    example_src = Path("macros/examples/demo_search.yaml")
    if example_src.exists():
        ex_dst = state.macros_dir / "examples" / "demo_search.yaml"
        ex_dst.parent.mkdir(parents=True, exist_ok=True)
        ex_dst.write_text(example_src.read_text(encoding="utf-8"), encoding="utf-8")

    state.mcp_guard = McpGuard(
        policy=McpPolicy(allow_apps=[], exclude_apps=list(DEFAULT_EXCLUDED_APPS)),
        storage=store,
    )
    state.sync_task_manager()
    try:
        yield store
    finally:
        store.close()
        state.storage = prev_storage
        state.mcp_guard = prev_guard
        state.macros_dir = prev_macros_dir
        state.abort_event = prev_abort
        state.active_provider = prev_provider
        state.active_mode = prev_mode
        state.sync_task_manager()
