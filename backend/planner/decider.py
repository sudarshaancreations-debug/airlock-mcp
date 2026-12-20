"""Step completion & risk decider (`done | risky | stale | continue`)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

DecisionKind = Literal["done", "risky", "stale", "continue"]

SENSITIVE_KEYWORDS = ("send", "delete", "pay", "password", "quit", "close")


@dataclass(frozen=True, slots=True)
class DeciderResult:
    """Decision outcome for a planner step."""

    decision: DecisionKind
    reason: str
    sensitive_category: str | None = None


def decide_step(
    *,
    action: str,
    target: str = "",
    goal_met: bool = False,
    ui_drifted: bool = False,
) -> DeciderResult:
    """Evaluate step safety and progress using offline deterministic rules."""
    if goal_met:
        return DeciderResult(decision="done", reason="Goal satisfied")
    combined = f"{action} {target}".lower()
    for kw in SENSITIVE_KEYWORDS:
        if kw in combined:
            return DeciderResult(
                decision="risky",
                reason=f"Sensitive action category '{kw}' requires confirmation",
                sensitive_category=kw,
            )
    if ui_drifted:
        return DeciderResult(decision="stale", reason="UI snapshot drifted from expected hash")
    return DeciderResult(decision="continue", reason="Safe to proceed")
