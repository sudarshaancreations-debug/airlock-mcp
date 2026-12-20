"""App-scoped MCP wrapper, policy enforcement, and audit logging for `freefall mcp`."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from backend.platform_info import MACOS_EXCLUDED_APPS
from backend.profiler.storage import StudioStorage

DEFAULT_EXCLUDED_APPS: tuple[str, ...] = MACOS_EXCLUDED_APPS + (
    "Credential Manager",
    "CredentialUIBroker.exe",
    "KeePass",
    "KeePassXC.exe",
    "WindowsSecurity.exe",
    "Task Manager",
    "Taskmgr.exe",
)


def _norm_app(name: str) -> str:
    low = name.strip().lower()
    return low[:-4] if low.endswith(".exe") else low


@dataclass(slots=True)
class McpPolicy:
    """Window visibility and action-execution policy for MCP agents."""

    allow_apps: list[str] = field(default_factory=list)
    exclude_apps: list[str] = field(
        default_factory=lambda: list(DEFAULT_EXCLUDED_APPS)
    )
    redact_titles: bool = True

    @classmethod
    def from_csv(
        cls,
        allow_csv: str | None = None,
        exclude_csv: str | None = None,
        include_default_excludes: bool = True,
    ) -> McpPolicy:
        allow = [a.strip() for a in (allow_csv or "").split(",") if a.strip()]
        excludes: list[str] = (
            list(DEFAULT_EXCLUDED_APPS) if include_default_excludes else []
        )
        if exclude_csv:
            for item in exclude_csv.split(","):
                name = item.strip()
                if name and name.lower() not in {e.lower() for e in excludes}:
                    excludes.append(name)
        return cls(allow_apps=allow, exclude_apps=excludes)


class McpGuard:
    """Enforces app allowlists and `--exclude-app` presets around `freefall mcp`."""

    def __init__(
        self,
        policy: McpPolicy | None = None,
        storage: StudioStorage | None = None,
    ) -> None:
        self.policy = policy or McpPolicy()
        self.storage = storage
        self._allow_norm = {_norm_app(a) for a in self.policy.allow_apps}
        self._exclude_norm = {_norm_app(e) for e in self.policy.exclude_apps}

    def is_app_allowed(self, app_name: str | None) -> bool:
        """Return True iff `app_name` is permitted (case-insensitive, ignores `.exe`)."""
        if not app_name:
            return not bool(self._allow_norm)
        norm = _norm_app(app_name)
        if norm in self._exclude_norm:
            return False
        if self._allow_norm and norm not in self._allow_norm:
            return False
        return True

    def filter_windows(self, windows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Filter a window list so disallowed apps are never exposed to agents."""
        visible: list[dict[str, Any]] = []
        for win in windows:
            app = win.get("app") or win.get("owner") or ""
            if self.is_app_allowed(app):
                visible.append(dict(win))
        return visible

    def validate_tool_call(
        self, tool_name: str, arguments: dict[str, Any]
    ) -> tuple[bool, str | None]:
        """Validate an MCP tool call against the active policy and record an audit entry."""
        target_app = (
            arguments.get("app")
            or (arguments.get("target") or {}).get("app")
            or arguments.get("owner")
        )
        allowed = True
        reason: str | None = None

        if target_app and not self.is_app_allowed(str(target_app)):
            allowed = False
            reason = (
                f"Blocked MCP tool '{tool_name}' targeting restricted app '{target_app}'."
            )
        elif not target_app and self._allow_norm:
            allowed = False
            reason = (
                f"Blocked MCP tool '{tool_name}': missing target app while allowlist is active."
            )

        if self.storage is not None:
            self.storage.log_mcp_audit(
                tool_name=tool_name,
                target_app=str(target_app) if target_app else None,
                allowed=allowed,
                reason=reason,
                arguments=arguments,
            )

        return allowed, reason

    def build_freefall_mcp_args(self) -> list[str]:
        """Build the upstream `freefall mcp` CLI invocation with `--exclude-app` flags."""
        args = ["freefall", "mcp"]
        for app in self.policy.exclude_apps:
            args.extend(["--exclude-app", app])
        return args

    def to_dict(self) -> dict[str, Any]:
        return {
            "allow_apps": self.policy.allow_apps,
            "exclude_apps": self.policy.exclude_apps,
            "redact_titles": self.policy.redact_titles,
            "upstream_command": " ".join(self.build_freefall_mcp_args()),
        }
