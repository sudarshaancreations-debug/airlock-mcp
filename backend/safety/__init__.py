"""Cross-platform safety gate for shell commands, app exclusions, and kill-switch."""

from backend.safety.gate import (
    DoubleEscTracker,
    SafetyCheckResult,
    SafetyGate,
    check_shell_command,
)

__all__ = [
    "DoubleEscTracker",
    "SafetyCheckResult",
    "SafetyGate",
    "check_shell_command",
]
