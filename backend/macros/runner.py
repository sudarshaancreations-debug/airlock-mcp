"""Deterministic macro runner with LLM planner fallback and global kill-switch."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

from backend.bridge.brain_client import BrainClient
from backend.macros.schema import MacroScript, MacroStep


class ActionExecutor(Protocol):
    """Protocol for executing a resolved macro step."""

    async def execute(
        self, step: MacroStep, dry_run: bool = True
    ) -> dict[str, Any]: ...


class DryRunExecutor:
    """Safe offline executor that simulates actions without OS input injection."""

    async def execute(
        self, step: MacroStep, dry_run: bool = True
    ) -> dict[str, Any]:
        if step.action == "wait":
            await asyncio.sleep(min(step.timeout_ms, 50) / 1000.0)
        return {
            "executed": True,
            "dry_run": dry_run,
            "action": step.action,
            "target": step.target,
            "coordinates": step.coordinates,
            "text": step.text,
            "keys": step.keys,
        }


class BrainActionExecutor:
    """Live executor that forwards macro steps to `freefall brain` when `dry_run=False`."""

    def __init__(self, brain_client: BrainClient) -> None:
        self.brain_client = brain_client

    async def execute(
        self, step: MacroStep, dry_run: bool = True
    ) -> dict[str, Any]:
        if dry_run:
            return await DryRunExecutor().execute(step, dry_run=True)
        if step.action == "wait":
            await asyncio.sleep(min(step.timeout_ms, 5000) / 1000.0)
            return {"executed": True, "dry_run": False, "action": "wait"}
        resp = await self.brain_client.send_command(
            {
                "type": "execute_step",
                "action": step.action,
                "target": step.target,
                "coordinates": step.coordinates,
                "text": step.text,
                "keys": step.keys,
            }
        )
        return {
            "executed": bool(resp.get("ok", True)),
            "dry_run": False,
            "action": step.action,
            "target": step.target,
            "coordinates": step.coordinates,
            "brain_response": resp,
        }


@dataclass(slots=True)
class StepResult:
    """Execution outcome for a single macro step."""

    step_id: str
    action: str
    mode_used: Literal["deterministic", "llm_fallback", "halted"]
    ok: bool
    drifted: bool
    latency_ms: float
    details: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class MacroRunResult:
    """Aggregated outcome of running a `MacroScript`."""

    macro_name: str
    ok: bool
    halted: bool
    total_steps: int
    fallback_count: int
    total_latency_ms: float
    steps: list[StepResult] = field(default_factory=list)


UiSnapshotProvider = Callable[[MacroStep], dict[str, Any]]


def _default_snapshot_provider(step: MacroStep) -> dict[str, Any]:
    return {
        "ui_hash": step.expected_state.get("ui_hash"),
        "elements": [step.target_meta] if step.target_meta else [],
    }


class MacroRunner:
    """Executes YAML macros deterministically with LLM fallback and kill-switch support."""

    def __init__(
        self,
        brain_client: BrainClient | None = None,
        executor: ActionExecutor | None = None,
        abort_event: asyncio.Event | None = None,
    ) -> None:
        self.brain_client = brain_client or BrainClient(provider="fake:demo")
        self.executor: ActionExecutor = executor or DryRunExecutor()
        self.abort_event = abort_event

    def _is_aborted(self) -> bool:
        return self.abort_event is not None and self.abort_event.is_set()

    def _detect_drift(self, step: MacroStep, ui_snapshot: dict[str, Any]) -> bool:
        expected_hash = step.expected_state.get("ui_hash")
        observed_hash = ui_snapshot.get("ui_hash")
        if expected_hash and observed_hash and expected_hash != observed_hash:
            return True

        target_title = step.target_meta.get("title")
        if target_title and "elements" in ui_snapshot:
            elements = ui_snapshot["elements"]
            matched = [e for e in elements if e.get("title") == target_title]
            if not matched:
                return True
            expected_bounds = step.target_meta.get("bounds")
            observed_bounds = matched[0].get("bounds")
            if expected_bounds and observed_bounds and expected_bounds != observed_bounds:
                return True
        return False

    async def run(
        self,
        macro: MacroScript,
        ui_provider: UiSnapshotProvider | None = None,
        dry_run: bool = True,
    ) -> MacroRunResult:
        snapshot_fn = ui_provider or _default_snapshot_provider
        results: list[StepResult] = []
        fallback_count = 0
        all_ok = True
        halted = False
        total_ms = 0.0

        for step in macro.steps:
            if self._is_aborted():
                all_ok = False
                halted = True
                results.append(
                    StepResult(
                        step_id=step.id,
                        action=step.action,
                        mode_used="halted",
                        ok=False,
                        drifted=False,
                        latency_ms=0.0,
                        details={"reason": "Emergency stop active"},
                    )
                )
                break

            t0 = time.perf_counter()
            ui_snapshot = snapshot_fn(step)
            drifted = self._detect_drift(step, ui_snapshot)

            if not drifted:
                exec_info = await self.executor.execute(step, dry_run=dry_run)
                elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
                total_ms += elapsed_ms
                results.append(
                    StepResult(
                        step_id=step.id,
                        action=step.action,
                        mode_used="deterministic",
                        ok=bool(exec_info.get("executed", True)),
                        drifted=False,
                        latency_ms=elapsed_ms,
                        details=exec_info,
                    )
                )
                continue

            if not macro.fallback.enabled:
                elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
                total_ms += elapsed_ms
                all_ok = False
                results.append(
                    StepResult(
                        step_id=step.id,
                        action=step.action,
                        mode_used="deterministic",
                        ok=False,
                        drifted=True,
                        latency_ms=elapsed_ms,
                        details={"error": "UI drift detected and fallback is disabled"},
                    )
                )
                break

            fallback_count += 1
            plan: dict[str, Any] = {"resolved": False}
            retries = max(1, macro.fallback.max_retries)
            for _ in range(retries):
                if self._is_aborted():
                    halted = True
                    break
                plan = await self.brain_client.request_fallback_plan(
                    step.model_dump(), ui_snapshot
                )
                if plan.get("resolved"):
                    break

            if halted or not plan.get("resolved"):
                elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
                total_ms += elapsed_ms
                all_ok = False
                results.append(
                    StepResult(
                        step_id=step.id,
                        action=step.action,
                        mode_used="halted" if halted else "llm_fallback",
                        ok=False,
                        drifted=not halted,
                        latency_ms=elapsed_ms,
                        details={"fallback_plan": plan},
                    )
                )
                break

            updated_step = step.model_copy(
                update={
                    "coordinates": plan.get("coordinates", step.coordinates),
                    "target_meta": plan.get("target_meta", step.target_meta),
                }
            )
            exec_info = await self.executor.execute(updated_step, dry_run=dry_run)
            inference_ms = float(plan.get("inference_ms", 0.0))
            elapsed_ms = round(((time.perf_counter() - t0) * 1000) + inference_ms, 2)
            total_ms += elapsed_ms
            step_ok = bool(exec_info.get("executed", True))
            if not step_ok:
                all_ok = False
            results.append(
                StepResult(
                    step_id=step.id,
                    action=step.action,
                    mode_used="llm_fallback",
                    ok=step_ok,
                    drifted=True,
                    latency_ms=elapsed_ms,
                    details={"fallback_plan": plan, "exec": exec_info},
                )
            )

        return MacroRunResult(
            macro_name=macro.name,
            ok=all_ok,
            halted=halted,
            total_steps=len(macro.steps),
            fallback_count=fallback_count,
            total_latency_ms=round(total_ms, 2),
            steps=results,
        )
