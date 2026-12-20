"""Export YAML macros to Shell, PowerShell, or Raycast script formats."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from backend.macros.schema import MacroScript

ExportFormat = Literal["shell", "powershell", "raycast"]


def export_macro_script(
    macro: MacroScript,
    macro_path: str | Path,
    fmt: ExportFormat = "shell",
) -> str:
    """Render a runnable Shell, PowerShell, or Raycast launcher script for `macro`."""
    resolved = str(macro_path)
    if fmt == "powershell":
        return (
            f"# Airlock Macro: {macro.name}\n"
            f"# Target App: {macro.target_app or 'System'}\n"
            f"airlock replay \"{resolved}\" --dry-run\n"
        )
    if fmt == "raycast":
        return (
            "#!/usr/bin/env bash\n"
            "# Required parameters:\n"
            "# @raycast.schemaVersion 1\n"
            f"# @raycast.title Airlock: {macro.name}\n"
            "# @raycast.mode silent\n"
            "# @raycast.packageName Airlock\n\n"
            f"airlock replay \"{resolved}\" --dry-run\n"
        )
    return (
        "#!/usr/bin/env bash\n"
        "set -euo pipefail\n"
        f"# Airlock Macro: {macro.name} ({macro.target_app or 'System'})\n"
        f"airlock replay \"{resolved}\" --dry-run\n"
    )
