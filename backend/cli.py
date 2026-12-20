"""Typer CLI for Freefall Studio (`freefall-studio`)."""

from __future__ import annotations

import asyncio
import json
import subprocess
from dataclasses import asdict
from pathlib import Path

import typer
import uvicorn

from backend.bridge.brain_client import BrainClient
from backend.bridge.mcp_guard import McpGuard, McpPolicy
from backend.config import get_settings
from backend.macros.recorder import MacroRecorder
from backend.macros.runner import MacroRunner
from backend.main import state
from backend.profiler.parser import parse_bench_output

app = typer.Typer(
    name="airlock",
    help="Airlock CLI: local workbench, macro recorder, profiler, and app-scoped MCP guard.",
)


@app.command()
def dev(
    demo: bool = typer.Option(False, "--demo", help="Enable offline MockDemoStream mode."),
    port: int = typer.Option(8787, "--port", help="Backend port on 127.0.0.1."),
) -> None:
    """Start the Airlock FastAPI + WebSocket server on 127.0.0.1."""
    settings = get_settings()
    state.demo_mode = demo or settings.default_provider.startswith("fake:")
    typer.echo(f"Airlock backend: http://127.0.0.1:{port}")
    typer.echo("Airlock frontend: http://127.0.0.1:3000")
    uvicorn.run("backend.main:app", host="127.0.0.1", port=port, reload=False)


@app.command()
def record(
    name: str = typer.Option(..., "--name", help="Macro name."),
    mode: str = typer.Option("dry-run", "--mode", help="dry-run | background | drive"),
    text: str = typer.Option(
        "open Notes and search freefall studio", "--text", help="Prompt text."
    ),
    provider: str = typer.Option("fake:demo", "--provider", help="Brain provider."),
    output: Path | None = typer.Option(None, "--output", help="Output YAML path."),
) -> None:
    """Record verified events from `freefall brain` (or `fake:demo`) into a YAML macro."""

    async def _run() -> Path:
        client = BrainClient(
            provider=provider,
            mode=mode,  # type: ignore[arg-type]
            storage=state.storage,
        )
        events = [ev async for ev in client.stream_events(prompt_text=text)]
        recorder = MacroRecorder()
        macro = recorder.record_events(events, name=name, mode=mode, provider=provider)
        out_path = output or (Path("macros") / f"{name}.yaml")
        return recorder.save_yaml(macro, out_path)

    saved = asyncio.run(_run())
    typer.echo(f"Saved macro to {saved}")


@app.command()
def replay(
    macro_path: Path = typer.Argument(..., help="Path to YAML macro."),
    dry_run: bool = typer.Option(True, "--dry-run/--live", help="Simulate without OS input."),
    fallback_provider: str = typer.Option(
        "fake:demo", "--fallback-provider", help="Planner provider for UI drift fallback."
    ),
) -> None:
    """Replay a YAML macro deterministically with LLM fallback on UI drift."""
    recorder = MacroRecorder()
    macro = recorder.load_yaml(macro_path)
    client = BrainClient(provider=fallback_provider)
    runner = MacroRunner(brain_client=client)
    result = asyncio.run(runner.run(macro, dry_run=dry_run))
    typer.echo(json.dumps(asdict(result), indent=2))
    if not result.ok:
        raise typer.Exit(code=1)


@app.command()
def mcp(
    allow_app: str = typer.Option("", "--allow-app", help="Comma-separated allowed apps."),
    exclude_app: str = typer.Option("", "--exclude-app", help="Comma-separated excluded apps."),
    live: bool = typer.Option(False, "--live", help="Spawn upstream `freefall mcp` subprocess."),
) -> None:
    """Launch or preview the app-scoped `freefall mcp` policy wrapper."""
    policy = McpPolicy.from_csv(allow_csv=allow_app, exclude_csv=exclude_app)
    guard = McpGuard(policy=policy, storage=state.storage)
    typer.echo(json.dumps(guard.to_dict(), indent=2))
    if live:
        subprocess.run(guard.build_freefall_mcp_args(), check=True)


@app.command("bench-import")
def bench_import(
    logfile: Path = typer.Argument(..., help="Path to `freefall replay` or `freefall bench` log."),
    provider: str = typer.Option("fake:demo", "--provider", help="Provider label."),
) -> None:
    """Import a `freefall replay` or `freefall bench` log into SQLite."""
    text = logfile.read_text(encoding="utf-8")
    summary = parse_bench_output(text, provider=provider)
    typer.echo(
        json.dumps(
            {
                "provider": summary.provider,
                "runs": summary.runs,
                "avg_capture_ms": summary.avg_capture_ms,
                "avg_inference_ms": summary.avg_inference_ms,
                "avg_execution_ms": summary.avg_execution_ms,
                "p50_total_ms": summary.p50_total_ms,
                "p95_total_ms": summary.p95_total_ms,
            },
            indent=2,
        )
    )


@app.command()
def export(
    macro_path: Path = typer.Argument(..., help="Path to YAML macro."),
    fmt: str = typer.Option("shell", "--format", help="shell | powershell | raycast"),
    output: Path | None = typer.Option(None, "--output", help="Optional output script path."),
) -> None:
    """Export a YAML macro to a Shell, PowerShell, or Raycast script."""
    from backend.macros.exporter import export_macro_script

    recorder = MacroRecorder()
    macro = recorder.load_yaml(macro_path)
    script = export_macro_script(macro, macro_path, fmt=fmt)  # type: ignore[arg-type]
    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(script, encoding="utf-8")
        typer.echo(f"Exported {fmt} script to {output}")
    else:
        typer.echo(script)


if __name__ == "__main__":
    app()
