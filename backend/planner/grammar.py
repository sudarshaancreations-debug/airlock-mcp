"""Instant ~1 ms deterministic command grammar without LLM calls."""

from __future__ import annotations

import re
from dataclasses import dataclass

_CLICK_RE = re.compile(r"^click\s+(.+)$", re.IGNORECASE)
_TYPE_RE = re.compile(r"^type\s+(.+)$", re.IGNORECASE)
_PRESS_RE = re.compile(r"^press\s+(.+)$", re.IGNORECASE)
_OPEN_RE = re.compile(r"^open\s+(.+)$", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class ParsedCommand:
    """Fast-path parsed command."""

    action: str
    target: str = ""
    text: str | None = None
    keys: list[str] | None = None


def parse_fast_command(line: str) -> ParsedCommand | None:
    """Parse simple `click`, `type`, `press`, `open`, or `stop` commands in <1 ms."""
    stripped = line.strip()
    if not stripped:
        return None
    if stripped.lower() in {"stop", "abort", "halt"}:
        return ParsedCommand(action="stop", target="Airlock")
    if m := _CLICK_RE.match(stripped):
        return ParsedCommand(action="click", target=m.group(1).strip())
    if m := _TYPE_RE.match(stripped):
        return ParsedCommand(action="type", target="Focused", text=m.group(1).strip())
    if m := _PRESS_RE.match(stripped):
        return ParsedCommand(action="press", target="Focused", keys=[m.group(1).strip()])
    if m := _OPEN_RE.match(stripped):
        return ParsedCommand(action="open", target=m.group(1).strip())
    return None
