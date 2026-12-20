"""Offline unit tests for app-scoped MCP policy guardrails and audit logs."""

from __future__ import annotations

from backend.bridge.mcp_guard import McpGuard, McpPolicy
from backend.profiler.storage import StudioStorage


def test_default_excludes_always_block_1password(
    isolated_storage: StudioStorage,
) -> None:
    guard = McpGuard(storage=isolated_storage)
    assert guard.is_app_allowed("Notes") is True
    assert guard.is_app_allowed("1Password") is False
    assert guard.is_app_allowed("Keychain Access") is False

    allowed, reason = guard.validate_tool_call(
        "click", {"app": "1Password", "x": 100, "y": 200}
    )
    assert allowed is False
    assert reason is not None and "1Password" in reason

    logs = isolated_storage.list_mcp_audit_logs()
    assert len(logs) == 1
    assert logs[0]["allowed"] is False
    assert logs[0]["target_app"] == "1Password"


def test_allowlist_and_exclude_precedence() -> None:
    policy = McpPolicy.from_csv(allow_csv="Safari,Notes,1Password")
    guard = McpGuard(policy=policy)

    assert guard.is_app_allowed("Safari") is True
    assert guard.is_app_allowed("Notes") is True
    assert guard.is_app_allowed("Mail") is False
    assert guard.is_app_allowed("1Password") is False


def test_filter_windows_and_build_args() -> None:
    policy = McpPolicy.from_csv(allow_csv="Safari,Notes")
    guard = McpGuard(policy=policy)

    windows = [
        {"id": 1, "app": "Safari", "title": "Docs"},
        {"id": 2, "app": "1Password", "title": "Vault"},
        {"id": 3, "app": "Terminal", "title": "zsh"},
    ]
    visible = guard.filter_windows(windows)
    assert [w["app"] for w in visible] == ["Safari"]
    assert guard.build_freefall_mcp_args()[:2] == ["freefall", "mcp"]
    assert "--exclude-app" in guard.build_freefall_mcp_args()
