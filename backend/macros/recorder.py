"""Records verified Freefall events or SQLite sessions into deterministic YAML macros."""

from __future__ import annotations

from pathlib import Path

import yaml

from backend.bridge.brain_client import BrainEvent
from backend.macros.schema import FallbackConfig, MacroScript, MacroStep
from backend.profiler.storage import StudioStorage

RECORDABLE_ACTIONS = {"click", "type", "press", "wait"}


class MacroRecorder:
    """Converts `BrainEvent` streams or stored SQLite sessions into YAML macros."""

    def record_events(
        self,
        events: list[BrainEvent],
        name: str,
        mode: str = "dry-run",
        provider: str = "fake:demo",
        description: str = "",
    ) -> MacroScript:
        steps: list[MacroStep] = []
        primary_app: str | None = None

        for event in events:
            if not event.verified or event.action_type not in RECORDABLE_ACTIONS:
                continue
            app_name = event.target_meta.get("app")
            if primary_app is None and app_name:
                primary_app = str(app_name)
            expected_state = {"ui_hash": event.ui_hash} if event.ui_hash else {}
            steps.append(
                MacroStep(
                    id=f"step-{len(steps) + 1}",
                    action=event.action_type,  # type: ignore[arg-type]
                    target=event.target,
                    target_meta=dict(event.target_meta),
                    coordinates=list(event.coordinates) if event.coordinates else None,
                    text=event.text,
                    keys=list(event.keys),
                    expected_state=expected_state,
                )
            )

        return MacroScript(
            name=name,
            description=description or f"Recorded from {provider} ({mode})",
            target_app=primary_app,
            mode=mode,
            fallback=FallbackConfig(enabled=True, provider=provider, max_retries=1),
            steps=steps,
        )

    def record_from_storage(
        self,
        storage: StudioStorage,
        session_id: str,
        name: str,
        description: str = "",
    ) -> MacroScript:
        """Convert an existing SQLite session into a `MacroScript`."""
        session = storage.get_session(session_id)
        if session is None:
            raise ValueError(f"Session '{session_id}' not found")
        rows = storage.get_session_events(session_id)
        steps: list[MacroStep] = []
        primary_app: str | None = None

        for row in rows:
            action = row["action_type"]
            if action not in RECORDABLE_ACTIONS:
                continue
            payload = row.get("payload") or {}
            target_meta = dict(payload.get("target_meta") or {})
            if primary_app is None and target_meta.get("app"):
                primary_app = str(target_meta["app"])
            ui_hash = payload.get("ui_hash")
            steps.append(
                MacroStep(
                    id=f"step-{len(steps) + 1}",
                    action=action,
                    target=row["target"],
                    target_meta=target_meta,
                    coordinates=payload.get("coordinates"),
                    text=payload.get("text"),
                    keys=list(payload.get("keys") or []),
                    expected_state={"ui_hash": ui_hash} if ui_hash else {},
                )
            )

        return MacroScript(
            name=name,
            description=description or f"Recorded from session {session_id}",
            target_app=primary_app,
            mode=session["mode"],
            fallback=FallbackConfig(
                enabled=True, provider=session["provider"], max_retries=1
            ),
            steps=steps,
        )

    def save_yaml(self, macro: MacroScript, output_path: str | Path) -> Path:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = macro.model_dump(exclude_none=True)
        with path.open("w", encoding="utf-8") as f:
            yaml.safe_dump(payload, f, sort_keys=False, allow_unicode=True)
        return path

    def load_yaml(self, path: str | Path) -> MacroScript:
        with Path(path).open("r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        return MacroScript.model_validate(data)
