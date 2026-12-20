"""Hard-blocked POSIX + Windows PowerShell/CMD safety gate and double-Esc tracker."""

from __future__ import annotations

import re
import time
from dataclasses import dataclass

from backend.platform_info import get_platform_info

_BLOCKED_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    # POSIX destructive rules
    ("posix_sudo", re.compile(r"\bsudo\b", re.IGNORECASE)),
    (
        "posix_rm_rf",
        re.compile(
            r"\brm\s+-[a-zA-Z]*r[a-zA-Z]*f|\brm\s+-[a-zA-Z]*f[a-zA-Z]*r",
            re.IGNORECASE,
        ),
    ),
    ("posix_mkfs", re.compile(r"\bmkfs(\.[a-z0-9]+)?\b", re.IGNORECASE)),
    ("posix_dd", re.compile(r"\bdd\s+if=", re.IGNORECASE)),
    # Windows PowerShell & CMD destructive rules
    (
        "win_remove_item_recurse_force",
        re.compile(
            r"\b(remove-item|ri)\b.*(-recurse|-r)\b.*(-force|-fo)\b"
            r"|\b(remove-item|ri)\b.*(-force|-fo)\b.*(-recurse|-r)\b",
            re.IGNORECASE,
        ),
    ),
    ("win_format_volume", re.compile(r"\bformat-volume\b", re.IGNORECASE)),
    ("win_diskpart", re.compile(r"\bdiskpart\b", re.IGNORECASE)),
    ("win_bcdedit", re.compile(r"\bbcdedit\b", re.IGNORECASE)),
    ("win_cipher_wipe", re.compile(r"\bcipher\s+/w:", re.IGNORECASE)),
    ("win_reg_delete_hive", re.compile(r"\breg\s+delete\s+(hklm|hkcr)\b", re.IGNORECASE)),
    ("win_cmd_del_force", re.compile(r"\bdel\s+(/f|/s|/q|\s)+", re.IGNORECASE)),
    ("win_cmd_rd_force", re.compile(r"\b(rd|rmdir)\s+/s\s+/q\b", re.IGNORECASE)),
    (
        "win_iex_web_pipe",
        re.compile(
            r"\b(invoke-webrequest|iwr|curl)\b.*\|\s*(invoke-expression|iex)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "win_exec_policy_bypass",
        re.compile(r"\bset-executionpolicy\s+bypass\b", re.IGNORECASE),
    ),
)


@dataclass(frozen=True, slots=True)
class SafetyCheckResult:
    """Outcome of checking a command or action against `SafetyGate`."""

    allowed: bool
    rule: str | None = None
    reason: str | None = None


def check_shell_command(command: str) -> SafetyCheckResult:
    """Block destructive POSIX and Windows PowerShell/CMD shell patterns."""
    # Check del /f /s /q specifically so normal `del file.txt` isn't over-blocked
    for rule_name, pattern in _BLOCKED_PATTERNS:
        if rule_name == "win_cmd_del_force":
            low = command.lower()
            if re.search(r"\bdel\b", low) and all(
                flag in low for flag in ("/f", "/s", "/q")
            ):
                return SafetyCheckResult(
                    allowed=False,
                    rule=rule_name,
                    reason=f"Blocked by safety gate rule '{rule_name}'",
                )
            continue
        if pattern.search(command):
            return SafetyCheckResult(
                allowed=False,
                rule=rule_name,
                reason=f"Blocked by safety gate rule '{rule_name}'",
            )
    return SafetyCheckResult(allowed=True)


class DoubleEscTracker:
    """Detects double-Escape within 1.0 second to trigger Emergency Stop."""

    def __init__(self, window_s: float = 1.0) -> None:
        self.window_s = window_s
        self._last_esc_ts: float | None = None

    def record_escape(self, now: float | None = None) -> bool:
        ts = now if now is not None else time.monotonic()
        if self._last_esc_ts is not None and (ts - self._last_esc_ts) <= self.window_s:
            self._last_esc_ts = None
            return True
        self._last_esc_ts = ts
        return False


class SafetyGate:
    """Combined command, app-exclusion, and kill-switch safety gate."""

    def __init__(self, platform: str | None = None) -> None:
        self.platform_info = get_platform_info(platform)
        self.esc_tracker = DoubleEscTracker()

    def check_command(self, command: str) -> SafetyCheckResult:
        return check_shell_command(command)
