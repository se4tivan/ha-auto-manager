#!/usr/bin/env bash
# Start the backend with a local virtual environment.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
cd "$PROJECT_ROOT"

if [[ ! -x ".venv/bin/python" ]]; then
  echo "Creating .venv with Python 3.12..."
  python3.12 -m venv .venv
  .venv/bin/pip install --upgrade pip
  .venv/bin/pip install -e ".[dev]"
fi

if [[ -f ".env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source ".env"
  set +a
fi

cd "$PROJECT_ROOT/backend"
exec "$PROJECT_ROOT/.venv/bin/python" -m app.cli serve --host "${AUTO_MANAGER_HOST:-127.0.0.1}" --port "${AUTO_MANAGER_PORT:-8650}" "$@"
