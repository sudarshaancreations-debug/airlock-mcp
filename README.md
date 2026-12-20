# Airlock

**Safety, observability, and deterministic repeatability for macOS & Windows computer-use agents.**

Airlock (`airlock-mcp`) is an all-in-one, MIT-licensed desktop agent workbench that bundles [Freefall](https://github.com/walidboulanouar/freefall) (`freefall`) together with a **Luminous Apple Liquid Glass** local dashboard (`airlock`), giving developers and coding agents a safe, inspectable control plane on `127.0.0.1:8787`.

**One repo, one install** — no separate `freefall` download required.

[![CI](https://github.com/sudarshaancreations-debug/airlock-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/sudarshaancreations-debug/airlock-mcp/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Release v1.1.0](https://img.shields.io/badge/release-v1.1.0-B47B1B.svg)](https://github.com/sudarshaancreations-debug/airlock-mcp/releases/tag/v1.1.0)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/)
[![macOS & Windows](https://img.shields.io/badge/OS-macOS%20%7C%20Windows-black.svg)](#requirements)

---

## What is `fake:demo` Mode?

`fake:demo` is Airlock's **built-in offline simulator provider** (`MockDemoStream`). When `provider` is set to `fake:demo` (or when you launch `airlock dev --demo`):
- **Zero API keys required:** No OpenAI, Gemini, or Ollama keys needed.
- **Zero real mouse/keyboard clicks:** Simulates realistic `click` (with `(x, y)` coordinates), `type`, and `press` events safely in memory.
- **Full end-to-end testing:** Lets you test the Kill-Switch (`⌘⇧X`), Click-Target Overlay, Latency Profiler, Teach-Once Tasks, and Macro Runner on macOS, Windows, or Linux without touching your real desktop.

---

## Key Features

| Feature | Route / Command | What It Does |
| :--- | :--- | :--- |
| **Global Emergency Kill-Switch** | `STOP (⌘⇧X)` / `POST /api/emergency-stop` | Shared async `abort_event` checked by `BrainClient`, `MacroRunner`, and `TaskManager`. Halts execution immediately via `Cmd+Shift+X`, `Escape` double-tap, or the persistent header button, logs to SQLite, and broadcasts over `/ws/live`. |
| **App-Scoped MCP Guard** | `/mcp` · `airlock mcp` | Wraps `freefall mcp` with strict window allowlists, default `--exclude-app` protections for macOS & Windows (`1Password`, `Keychain Access`, `Credential Manager`, `Bitwarden`, `KeePass`, `System Settings`, `Task Manager`), and an auditable tool-call log. |
| **Visual Click-Target Overlay** | `/replay` | Proportional `16:10` viewport canvas plotting numbered `(x, y)` click reticles connected by dashed paths, synchronized with `ActionTimeline`. |
| **Six-Clock Latency Profiler & Compare** | `/replay` · `airlock bench-import` | Parses `freefall replay` and `freefall bench` logs into SQLite, breaking down **Capture**, **Inference**, and **OS Exec** latency with P50/P95 summaries and multi-provider comparison (`/api/sessions/compare`). |
| **Teach-Once Autonomous Task Manager** | `/tasks` | Create a task, teach it step-by-step (`/teach/start` → `/teach/step` → `/teach/finish`) or via `fake:demo`, compile to deterministic YAML (`macros/tasks/`), and run queued tasks gated by `McpGuard` and `abort_event`. |
| **Deterministic Macro Engine & Export** | `/macros` · `airlock record` / `replay` / `export` | Saves verified steps to YAML. Replays deterministically in milliseconds (`dry_run=True` default), supports live `BrainActionExecutor` in `drive` mode, falls back to LLM only on UI drift, and exports to `.sh`, `.ps1`, or Raycast scripts. |
| **Live Provider & Mode Switcher** | Header Pill · `PUT /api/runtime/config` | Switch providers (`fake:demo`, `ollama:local`, `gemini:live`) and modes (`dry-run`, `background`, `drive`, `guide`) at runtime with a safety confirmation popover before entering `drive`. |
| **Bundled Freefall Core** | `freefall` | Includes `freefall brain`, `freefall mcp`, `freefall replay`, `freefall bench`, and `--provider fake:demo` out of the box. |

---

## Requirements

- **macOS 14+** (Apple Silicon & Intel) or **Windows 10/11** (`pyobjc` on macOS, `pywin32` on Windows installed automatically; Linux supported for CLI, API, and `fake:demo` mode)
- **Python 3.11+** (`uv` or `venv`)
- **Node.js 20+** (for building the Next.js static dashboard)

---

## Quick Start

### macOS (Apple Silicon / Intel)

```bash
git clone https://github.com/sudarshaancreations-debug/airlock-mcp.git
cd airlock-mcp
./scripts/install.sh
.venv/bin/airlock dev --demo
```

- Emergency Kill-Switch: **`⌘⇧X`** (or double-`Escape`)
- Optional macOS companion: `macos/`

### Windows 10 / 11 (PowerShell)

```powershell
git clone https://github.com/sudarshaancreations-debug/airlock-mcp.git
cd airlock-mcp
.\scripts\install.ps1
.\.venv\Scripts\airlock.exe dev --demo
```

- Emergency Kill-Switch: **`Ctrl+Shift+X`** (or double-`Escape`)
- Windows System-Tray & Click-Through Guide Overlay: `python windows/tray_app.py`
- Standalone executable build (unsigned preview): `.\windows\build_windows.ps1` → `dist\Airlock\Airlock.exe`

Open **http://127.0.0.1:8787** in your browser. **100% free & open-source (MIT):** bring your own API key (`gemini:live`, `openai`) or run a free local model (`ollama:local`).

---

## CLI Reference

```bash
# Start local workbench in offline fake:demo mode
airlock dev --demo --port 8787

# Record a Dry-run session into a reusable YAML macro
airlock record --name "open-inbox" --mode dry-run --text "open Mail and focus search"

# Replay a macro deterministically (dry-run by default)
airlock replay macros/examples/demo_search.yaml --dry-run

# Export a macro to Shell, PowerShell, or Raycast
airlock export macros/examples/demo_search.yaml --format raycast

# Preview or launch the app-scoped MCP wrapper
airlock mcp --allow-app "Safari,Notes" --exclude-app "1Password,Keychain Access"

# Import a freefall bench / replay log
airlock bench-import path/to/bench.log --provider fake:demo
```

---

## Verification & Offline Testing

All unit and integration tests run 100% offline with mocked streams and zero OS input injection:

```bash
ruff check backend tests
pytest -v
cd frontend && npm run build
```

---

## License

MIT License. See [LICENSE](LICENSE) for details.  
Bundles and complements [walidboulanouar/freefall](https://github.com/walidboulanouar/freefall) (MIT).
