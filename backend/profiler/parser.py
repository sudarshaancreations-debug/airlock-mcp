"""Parsers for `freefall replay` and `freefall bench` logs and latency tables."""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field


@dataclass(slots=True)
class ParsedActionEvent:
    """Normalized action event parsed from `freefall replay` or `freefall bench`."""

    step_index: int
    action_type: str
    target: str
    capture_ms: float = 0.0
    inference_ms: float = 0.0
    execution_ms: float = 0.0
    status: str = "ok"

    @property
    def total_ms(self) -> float:
        return round(self.capture_ms + self.inference_ms + self.execution_ms, 2)


@dataclass(slots=True)
class BenchSummary:
    """Aggregated benchmark summary from `freefall bench`."""

    provider: str
    runs: int
    avg_capture_ms: float
    avg_inference_ms: float
    avg_execution_ms: float
    p50_total_ms: float
    p95_total_ms: float
    frames: list[ParsedActionEvent] = field(default_factory=list)

    @property
    def avg_total_ms(self) -> float:
        return round(
            self.avg_capture_ms + self.avg_inference_ms + self.avg_execution_ms, 2
        )


_MS_RE = re.compile(r"([0-9]+(?:\.[0-9]+)?)\s*(?:ms)?", re.IGNORECASE)


def _parse_ms(value: str) -> float:
    match = _MS_RE.search(value.strip())
    return float(match.group(1)) if match else 0.0


def parse_replay_output(text: str) -> list[ParsedActionEvent]:
    """Parse `freefall replay` JSONL or pipe-delimited table output."""
    events: list[ParsedActionEvent] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue

        if stripped.startswith("{"):
            obj = json.loads(stripped)
            events.append(
                ParsedActionEvent(
                    step_index=int(obj.get("step", obj.get("step_index", len(events) + 1))),
                    action_type=str(obj.get("action", obj.get("action_type", "unknown"))),
                    target=str(obj.get("target", "")),
                    capture_ms=float(obj.get("capture_ms", 0.0)),
                    inference_ms=float(
                        obj.get("inference_ms", obj.get("planner_ms", 0.0))
                    ),
                    execution_ms=float(
                        obj.get("execution_ms", obj.get("os_exec_ms", 0.0))
                    ),
                    status=str(obj.get("status", "ok")),
                )
            )
            continue

        if "|" in stripped:
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            if not cells or all(set(c) <= {"-", ":"} for c in cells):
                continue
            if cells[0].lower() in {"step", "#", "frame"}:
                continue
            if len(cells) >= 6 and cells[0].isdigit():
                events.append(
                    ParsedActionEvent(
                        step_index=int(cells[0]),
                        action_type=cells[1],
                        target=cells[2],
                        capture_ms=_parse_ms(cells[3]),
                        inference_ms=_parse_ms(cells[4]),
                        execution_ms=_parse_ms(cells[5]),
                        status=cells[6] if len(cells) > 6 else "ok",
                    )
                )
    return events


def parse_bench_output(text: str, provider: str = "unknown") -> BenchSummary:
    """Parse `freefall bench` output into a `BenchSummary`."""
    frames = parse_replay_output(text)
    if frames:
        n = len(frames)
        totals = sorted(f.total_ms for f in frames)
        p50_idx = min(n - 1, math.floor(0.50 * (n - 1)))
        p95_idx = min(n - 1, math.ceil(0.95 * (n - 1)))
        return BenchSummary(
            provider=provider,
            runs=n,
            avg_capture_ms=round(sum(f.capture_ms for f in frames) / n, 2),
            avg_inference_ms=round(sum(f.inference_ms for f in frames) / n, 2),
            avg_execution_ms=round(sum(f.execution_ms for f in frames) / n, 2),
            p50_total_ms=totals[p50_idx],
            p95_total_ms=totals[p95_idx],
            frames=frames,
        )

    metrics: dict[str, float] = {}
    detected_provider = provider
    runs = 1
    for line in text.splitlines():
        if ":" not in line:
            continue
        key, val = [part.strip() for part in line.split(":", 1)]
        low = key.lower()
        if low == "provider":
            detected_provider = val
        elif low == "runs" and val.isdigit():
            runs = int(val)
        elif low in {"avg_capture_ms", "capture_ms", "capture"}:
            metrics["capture"] = _parse_ms(val)
        elif low in {"avg_inference_ms", "inference_ms", "avg_planner_ms", "planner_ms", "planner"}:
            metrics["inference"] = _parse_ms(val)
        elif low in {"avg_execution_ms", "execution_ms", "avg_os_exec_ms", "os_exec_ms", "exec_ms"}:
            metrics["execution"] = _parse_ms(val)
        elif low in {"p50_total_ms", "p50_ms", "p50"}:
            metrics["p50"] = _parse_ms(val)
        elif low in {"p95_total_ms", "p95_ms", "p95"}:
            metrics["p95"] = _parse_ms(val)

    c = metrics.get("capture", 0.0)
    i = metrics.get("inference", 0.0)
    e = metrics.get("execution", 0.0)
    total = round(c + i + e, 2)
    return BenchSummary(
        provider=detected_provider,
        runs=runs,
        avg_capture_ms=c,
        avg_inference_ms=i,
        avg_execution_ms=e,
        p50_total_ms=metrics.get("p50", total),
        p95_total_ms=metrics.get("p95", total),
    )
