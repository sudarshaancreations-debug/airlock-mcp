"""Line-by-line streaming command dispatcher checking `abort_event` between lines."""

from __future__ import annotations

import asyncio
from collections.abc import Iterable

from backend.planner.grammar import ParsedCommand, parse_fast_command


async def dispatch_streaming_lines(
    lines: Iterable[str],
    *,
    abort_event: asyncio.Event | None = None,
) -> list[ParsedCommand]:
    """Parse and dispatch lines sequentially, halting immediately on `abort_event`."""
    dispatched: list[ParsedCommand] = []
    for line in lines:
        if abort_event is not None and abort_event.is_set():
            break
        cmd = parse_fast_command(line)
        if cmd is not None:
            if cmd.action == "stop" and abort_event is not None:
                abort_event.set()
                break
            dispatched.append(cmd)
        await asyncio.sleep(0)
    return dispatched
