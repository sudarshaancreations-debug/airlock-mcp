# Airlock

All-in-one, MIT-licensed macOS agent & **Luminous Apple Liquid Glass** workbench bundling [Freefall](https://github.com/walidboulanouar/freefall) (`freefall`) together with **Airlock** (`airlock` / `freefall-studio`) — visual click-target replay, latency profiling, teach-once autonomous tasks, and app-scoped MCP guardrails.

**One repo, one install:** No separate `freefall` download required.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/)
[![macOS 14+ Apple Silicon](https://img.shields.io/badge/macOS-14%2B%20Apple%20Silicon-black.svg)](#requirements)

## Features

- **Bundled Freefall Core (`freefall`):** Includes `freefall brain`, `freefall mcp`, `freefall replay`, `freefall bench`, and `--provider fake:demo` out of the box.
- **Global Emergency Kill-Switch (`Cmd+Shift+X`):** Persistent matte-crimson `STOP (⌘⇧X)` control (plus `Escape` double-tap) that immediately sets the shared async `abort_event`, halts active `BrainClient` / `MacroRunner` / `TaskManager` execution, logs to SQLite, and broadcasts over `/ws/live`.
- **Visual Click-Target Overlay (`/replay`):** Proportional 16:10 macOS viewport canvas plotting numbered click reticles connected by dashed paths, synchronized with `ActionTimeline` and the Six-Clock Latency Profiler (`Capture`, `Inference`, `OS Exec`, P50/P95).
- **Live Provider & Mode Switcher:** Inline header switcher (`GET/PUT /api/runtime/config`) to toggle providers (`fake:demo`, `ollama:local`, `gemini:live`) and modes (`dry-run`, `background`, `drive`, `guide`) with safety confirmation before entering `drive`.
- **Teach-Once Autonomous Task Manager (`/tasks`):** Record a task once in `dry-run` or `background`, save its deterministic YAML macro, and replay individual tasks or the full queue — gated by both `abort_event` and `McpGuard`.
- **App-Scoped MCP Guard (`/mcp`):** Wraps `freefall mcp` with allowlists, default `--exclude-app` protections (`1Password`, `Keychain Access`, `Bitwarden`, `System Settings`), and an auditable tool-call log.

## Quick Start (Single Install)

```bash
git clone https://github.com/<your-username>/airlock-mcp.git
cd airlock-mcp
uv venv .venv
source .venv/bin/activate
uv pip install -e ".[dev]"
cd frontend && npm install && npm run build && cd ..

# Verify both CLIs are installed
airlock --help
freefall --help

# Start Airlock on http://127.0.0.1:8787
airlock dev --demo
```

## Verification

All tests run 100% offline with mocked streams and zero OS input injection:

```bash
ruff check backend tests
pytest -v
cd frontend && npm run build
```

## License

MIT License. See [LICENSE](LICENSE) for details. Bundles and complements [walidboulanouar/freefall](https://github.com/walidboulanouar/freefall) (MIT).
