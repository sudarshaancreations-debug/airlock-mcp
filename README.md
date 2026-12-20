# Airlock

**Safety, observability, and deterministic repeatability for macOS computer-use agents.**

Airlock (`airlock-mcp`) is an all-in-one, MIT-licensed macOS agent workbench that bundles [Freefall](https://github.com/walidboulanouar/freefall) (`freefall`) together with a **Luminous Apple Liquid Glass** local dashboard (`airlock`), giving developers and coding agents a safe, inspectable control plane on `127.0.0.1:8787`.

**One repo, one install** — no separate `freefall` download required.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Release v1.0.0](https://img.shields.io/badge/release-v1.0.0-B47B1B.svg)](https://github.com/sudarshaancreations-debug/airlock-mcp/releases/tag/v1.0.0)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/)
[![macOS 14+ Apple Silicon](https://img.shields.io/badge/macOS-14%2B%20Apple%20Silicon-black.svg)](#requirements)

---

## Why Airlock?

Computer-use agents are powerful, but running them locally without guardrails creates three immediate problems:
1. **No hard abort:** Once an agent starts clicking or typing, stopping it mid-run is slow.
2. **Overshared windows:** Exposing your entire desktop via MCP leaks password managers, banking tabs, and system settings.
3. **Opaque latency & brittle replays:** Re-running the same workflow pays full LLM inference latency every time without showing where time or UI targets drifted.

**Airlock** solves all three in a single local-first workbench.

---

## Key Features

| Feature | Route / Command | What It Does |
| :--- | :--- | :--- |
| **Global Emergency Kill-Switch** | `STOP (⌘⇧X)` / `POST /api/emergency-stop` | Shared async `abort_event` checked by `BrainClient`, `MacroRunner`, and `TaskManager`. Halts execution immediately via `Cmd+Shift+X`, `Escape` double-tap, or the persistent header button, logs to SQLite, and broadcasts over `/ws/live`. |
| **App-Scoped MCP Guard** | `/mcp` · `airlock mcp` | Wraps `freefall mcp` with strict window allowlists, default `--exclude-app` protections (`1Password`, `Keychain Access`, `Bitwarden`, `Dashlane`, `LastPass`, `System Settings`, `Apple Wallet`), and an auditable tool-call log. |
| **Visual Click-Target Overlay** | `/replay` | Proportional `16:10` macOS viewport canvas plotting numbered `(x, y)` click reticles connected by dashed paths, synchronized with `ActionTimeline`. |
| **Six-Clock Latency Profiler** | `/replay` · `airlock bench-import` | Parses `freefall replay` and `freefall bench` logs into SQLite, breaking down **Screen Capture**, **Planner Inference**, and **OS Execution** latency with P50/P95 summaries. |
| **Teach-Once Autonomous Task Manager** | `/tasks` | Create a task, teach it step-by-step (`/teach/start` → `/teach/step` → `/teach/finish`) or via `fake:demo`, compile to deterministic YAML (`macros/tasks/`), and run queued tasks gated by `McpGuard` and `abort_event`. |
| **Deterministic Macro Engine** | `/macros` · `airlock record` / `replay` | Saves verified `click`, `type`, `press`, and `wait` steps to YAML. Replays deterministically in milliseconds (`dry_run=True` default) and invokes the LLM planner only when UI drift is detected. |
| **Live Provider & Mode Switcher** | Header Pill · `PUT /api/runtime/config` | Switch providers (`fake:demo`, `ollama:local`, `gemini:live`) and modes (`dry-run`, `background`, `drive`, `guide`) at runtime with a safety confirmation popover before entering `drive`. |
| **Bundled Freefall Core** | `freefall` | Includes `freefall brain`, `freefall mcp`, `freefall replay`, `freefall bench`, and `--provider fake:demo` out of the box. |

---

## Requirements

- **macOS 14+ on Apple Silicon** (Linux/Windows supported for CLI, API, and offline `fake:demo` mode)
- **Python 3.11+** (`uv` or `venv`)
- **Node.js 20+** (for building the Next.js static dashboard)

---

## Quick Start (Single Install)

```bash
git clone https://github.com/sudarshaancreations-debug/airlock-mcp.git
cd airlock-mcp

# 1. Create virtualenv & install Airlock + bundled Freefall
uv venv .venv
source .venv/bin/activate
uv pip install -e ".[dev]"

# 2. Build the Luminous Apple Liquid Glass dashboard
cd frontend && npm install && npm run build && cd ..

# 3. Verify both CLIs are installed
airlock --help
freefall --help

# 4. Launch Airlock locally (serves API, WebSocket, and static UI on 127.0.0.1:8787)
airlock dev --demo
```

Open **http://127.0.0.1:8787** in your browser.

---

## CLI Reference

```bash
# Start local workbench in offline demo mode
airlock dev --demo --port 8787

# Record a Dry-run session into a reusable YAML macro
airlock record --name "open-inbox" --mode dry-run --text "open Mail and focus search"

# Replay a macro deterministically (dry-run by default)
airlock replay macros/examples/demo_search.yaml --dry-run

# Preview or launch the app-scoped MCP wrapper
airlock mcp --allow-app "Safari,Notes" --exclude-app "1Password,Keychain Access"

# Import a freefall bench / replay log
airlock bench-import path/to/bench.log --provider fake:demo
```

*(The `freefall-studio` CLI alias is also preserved for backward compatibility.)*

---

## API Overview (`127.0.0.1:8787`)

- **Safety:** `POST /api/emergency-stop`, `POST /api/emergency-stop/reset`, `GET /api/health`
- **Runtime:** `GET /api/runtime/config`, `PUT /api/runtime/config`, `WS /ws/live`
- **Sessions & Profiler:** `GET /api/sessions`, `GET /api/sessions/{id}`, `POST /api/sessions/demo`, `POST /api/sessions/import`
- **Macros:** `GET /api/macros`, `POST /api/macros/record/{session_id}`, `POST /api/macros/{name}/run`
- **Tasks:** `GET /api/tasks`, `POST /api/tasks`, `DELETE /api/tasks/{id}`, `POST /api/tasks/{id}/teach`, `POST /api/tasks/{id}/teach/start|step|finish`, `POST /api/tasks/{id}/run`, `POST /api/tasks/queue/run`
- **MCP Guard:** `GET /api/mcp/policy`, `PUT /api/mcp/policy`, `GET /api/mcp/audit`

---

## Verification & Offline Testing

All 18 unit and integration tests run 100% offline with mocked streams and zero OS input injection:

```bash
ruff check backend tests
pytest -v
cd frontend && npm run build
```

---

## License

MIT License. See [LICENSE](LICENSE) for details.  
Bundles and complements [walidboulanouar/freefall](https://github.com/walidboulanouar/freefall) (MIT).
