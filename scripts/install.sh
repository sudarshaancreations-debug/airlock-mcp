#!/usr/bin/env bash
set -euo pipefail

# macOS / Linux setup script (for Windows, use scripts/install.ps1)
python3 - <<'PY'
import sys
assert sys.version_info >= (3, 11), f"Python 3.11+ required, found {sys.version}"
PY

if [ ! -d ".venv" ]; then
  python3 -m venv .venv
fi

.venv/bin/python -m pip install --upgrade pip
if [[ "$(uname -s)" == "Darwin" ]]; then
  .venv/bin/pip install -e ".[macos,dev]"
else
  .venv/bin/pip install -e ".[dev]"
fi

(cd frontend && npm install && npm run build)
[ -f .env ] || cp .env.example .env

echo "Airlock setup complete. Run: .venv/bin/airlock dev --demo"
